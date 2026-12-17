"""
Production Observability, Token-Bucket Rate Limiting & Security Headers for Paytm Galla v7.0.
"""
from __future__ import annotations

import collections
import os
import threading
import time
import uuid
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from fastapi import FastAPI


class TokenBucketRateLimiter:
    """Thread-safe per-client token-bucket rate limiter protecting hot endpoints against floods."""

    def __init__(self, rate_per_sec: float = 40.0, burst: float = 80.0) -> None:
        self.rate_per_sec = rate_per_sec
        self.burst = burst
        self._lock = threading.Lock()
        self._buckets: dict[str, tuple[float, float]] = {}

    def allow(self, client_key: str) -> tuple[bool, float]:
        now = time.monotonic()
        with self._lock:
            tokens, last = self._buckets.get(client_key, (self.burst, now))
            refilled = min(self.burst, tokens + (now - last) * self.rate_per_sec)
            if refilled >= 1.0:
                self._buckets[client_key] = (refilled - 1.0, now)
                return True, 0.0
            self._buckets[client_key] = (refilled, now)
            retry_after = max(0.1, (1.0 - refilled) / max(self.rate_per_sec, 0.1))
            return False, round(retry_after, 2)


class MetricsRegistry:
    """Thread-safe Prometheus text exposition registry."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.total_requests = 0
        self.total_4xx = 0
        self.total_5xx = 0
        self.total_rate_limited = 0
        self.total_latency_ms = 0.0
        self.by_route: dict[str, int] = collections.defaultdict(int)

    def record(self, path: str, status_code: int, latency_ms: float) -> None:
        with self._lock:
            self.total_requests += 1
            self.total_latency_ms += latency_ms
            self.by_route[path] += 1
            if status_code == 429:
                self.total_rate_limited += 1
            if 400 <= status_code < 500:
                self.total_4xx += 1
            elif status_code >= 500:
                self.total_5xx += 1

    def render_prometheus_text(self) -> str:
        with self._lock:
            avg_ms = (self.total_latency_ms / self.total_requests) if self.total_requests else 0.0
            lines = [
                "# HELP galla_http_requests_total Total HTTP requests handled by Paytm Galla API",
                "# TYPE galla_http_requests_total counter",
                f"galla_http_requests_total {self.total_requests}",
                "# HELP galla_http_errors_4xx_total Total 4xx responses",
                "# TYPE galla_http_errors_4xx_total counter",
                f"galla_http_errors_4xx_total {self.total_4xx}",
                "# HELP galla_http_errors_5xx_total Total 5xx responses",
                "# TYPE galla_http_errors_5xx_total counter",
                f"galla_http_errors_5xx_total {self.total_5xx}",
                "# HELP galla_http_rate_limited_total Total HTTP 429 responses",
                "# TYPE galla_http_rate_limited_total counter",
                f"galla_http_rate_limited_total {self.total_rate_limited}",
                "# HELP galla_http_request_duration_ms_avg Average HTTP request latency (ms)",
                "# TYPE galla_http_request_duration_ms_avg gauge",
                f"galla_http_request_duration_ms_avg {avg_ms:.3f}",
            ]
            for route, cnt in sorted(self.by_route.items())[:30]:
                safe = route.replace('"', "")
                lines.append(f'galla_route_requests_total{{path="{safe}"}} {cnt}')
            return "\n".join(lines) + "\n"


def attach_production_middleware(app: "FastAPI", registry: MetricsRegistry) -> None:
    from fastapi import Request
    from fastapi.responses import JSONResponse, Response

    rps = float(os.getenv("GALLA_RATE_LIMIT_RPS", "100"))
    burst = float(os.getenv("GALLA_RATE_LIMIT_BURST", "250"))
    limiter = TokenBucketRateLimiter(rate_per_sec=rps, burst=burst)
    exempt = {"/api/v1/health", "/api/v1/ready", "/metrics"}

    @app.middleware("http")
    async def _production_middleware(request: Request, call_next: Any) -> Response:
        req_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:12]}"
        path = request.url.path
        disable_rl = os.getenv("GALLA_DISABLE_RATE_LIMIT", "0") == "1" or os.getenv("APP_ENV", "").lower() in ("test", "testing")
        client_ip = request.client.host if request.client else "local"
        if not disable_rl and client_ip != "testclient" and path.startswith("/api/") and path not in exempt:
            allowed, retry_after = limiter.allow(client_ip)
            if not allowed:
                registry.record(path, 429, 0.1)
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded (token bucket). Retry shortly.", "request_id": req_id},
                    headers={"Retry-After": str(retry_after), "X-Request-ID": req_id},
                )
        t0 = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        registry.record(path, response.status_code, elapsed_ms)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response
