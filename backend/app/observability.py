"""
Production Observability, Request-ID Propagation & Security Headers Middleware.

Provides:
  - Thread-safe MetricsRegistry tracking total requests, 4xx/5xx error counts,
    per-route request counts, cumulative/average latency, and Prometheus v0.0.4 export.
  - attach_production_middleware(app) adding X-Request-ID, X-Process-Time-Ms,
    security headers (nosniff, DENY, Referrer-Policy), and non-leaking 500 JSON envelope.
"""
from __future__ import annotations

import threading
import time
import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


class MetricsRegistry:
    """Thread-safe HTTP request and latency registry with Prometheus exposition."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.total_requests: int = 0
        self.errors_4xx: int = 0
        self.errors_5xx: int = 0
        self.cumulative_latency_ms: float = 0.0
        self.route_counts: dict[str, int] = {}

    def record(self, route: str, status_code: int, latency_ms: float) -> None:
        with self._lock:
            self.total_requests += 1
            if 400 <= status_code < 500:
                self.errors_4xx += 1
            elif status_code >= 500:
                self.errors_5xx += 1
            self.cumulative_latency_ms += max(0.0, latency_ms)
            self.route_counts[route] = self.route_counts.get(route, 0) + 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            avg_ms = (
                round(self.cumulative_latency_ms / self.total_requests, 3)
                if self.total_requests > 0
                else 0.0
            )
            return {
                "total_requests": self.total_requests,
                "errors_4xx": self.errors_4xx,
                "errors_5xx": self.errors_5xx,
                "cumulative_latency_ms": round(self.cumulative_latency_ms, 3),
                "avg_ms": avg_ms,
                "route_counts": dict(self.route_counts),
            }

    def render_prometheus_text(self) -> str:
        snap = self.snapshot()
        lines = [
            "# HELP galla_http_requests_total Total HTTP requests processed by Paytm Galla API",
            "# TYPE galla_http_requests_total counter",
            f'galla_http_requests_total {snap["total_requests"]}',
            "# HELP galla_http_errors_4xx_total Total HTTP 4xx client errors",
            "# TYPE galla_http_errors_4xx_total counter",
            f'galla_http_errors_4xx_total {snap["errors_4xx"]}',
            "# HELP galla_http_errors_5xx_total Total HTTP 5xx server errors",
            "# TYPE galla_http_errors_5xx_total counter",
            f'galla_http_errors_5xx_total {snap["errors_5xx"]}',
            "# HELP galla_http_request_latency_ms_avg Average HTTP request latency in milliseconds",
            "# TYPE galla_http_request_latency_ms_avg gauge",
            f'galla_http_request_latency_ms_avg {snap["avg_ms"]}',
            "# HELP galla_http_route_requests_total HTTP requests partitioned by route template",
            "# TYPE galla_http_route_requests_total counter",
        ]
        for route, count in sorted(snap["route_counts"].items()):
            escaped = route.replace("\\", "\\\\").replace('"', '\\"')
            lines.append(f'galla_http_route_requests_total{{route="{escaped}"}} {count}')
        return "\n".join(lines) + "\n"


def attach_production_middleware(
    app: FastAPI, registry: MetricsRegistry | None = None
) -> MetricsRegistry:
    """Attach Request-ID propagation, latency timing, security headers, and safe 500 handler."""
    metrics = registry or MetricsRegistry()

    @app.middleware("http")
    async def _production_observability_middleware(request: Request, call_next: Any) -> Any:
        incoming_req_id = request.headers.get("X-Request-ID", "").strip()
        request_id = incoming_req_id if incoming_req_id else f"req_{uuid.uuid4().hex[:12]}"
        t0 = time.perf_counter()
        route_obj = request.scope.get("route")
        route_label = getattr(route_obj, "path", None) or request.url.path

        try:
            response = await call_next(request)
        except Exception:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            route_obj = request.scope.get("route")
            route_label = getattr(route_obj, "path", None) or request.url.path
            metrics.record(route_label, 500, elapsed_ms)
            err_resp = JSONResponse(
                status_code=500,
                content={
                    "error": "INTERNAL_SERVER_ERROR",
                    "detail": "An unexpected internal error occurred.",
                    "request_id": request_id,
                },
            )
            err_resp.headers["X-Request-ID"] = request_id
            err_resp.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.3f}"
            for hk, hv in SECURITY_HEADERS.items():
                err_resp.headers[hk] = hv
            return err_resp

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        route_obj = request.scope.get("route")
        route_label = getattr(route_obj, "path", None) or request.url.path
        metrics.record(route_label, response.status_code, elapsed_ms)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.3f}"
        for hk, hv in SECURITY_HEADERS.items():
            response.headers[hk] = hv
        return response

    return metrics
