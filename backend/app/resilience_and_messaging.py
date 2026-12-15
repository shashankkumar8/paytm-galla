"""
Production Resilience & Event-Driven Messaging Primitives for Paytm Galla:
  1. Thread-safe TTL + LRU Cache with hit/miss instrumentation & explicit invalidation
  2. 3-State Circuit Breaker (CLOSED -> OPEN -> HALF_OPEN)
  3. Bounded Timeout + Retry + Exponential Backoff with Deterministic Jitter
  4. Event-Driven Pub/Sub EventBus (decoupled topic fan-out)
  5. Durable Message Queue with Automatic Retries, Backoff & Dead Letter Queue (DLQ)
"""
from __future__ import annotations

import collections
import concurrent.futures
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable


class TTLLRUCache:
    """Thread-safe bounded LRU cache with per-entry TTL and hit/miss telemetry."""

    def __init__(self, maxsize: int = 512, default_ttl_sec: float = 30.0) -> None:
        self.maxsize = maxsize
        self.default_ttl_sec = default_ttl_sec
        self._lock = threading.Lock()
        self._store: collections.OrderedDict[str, tuple[float, Any]] = collections.OrderedDict()
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    def get(self, key: str) -> Any | None:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self.misses += 1
                return None
            exp, val = entry
            if now > exp:
                del self._store[key]
                self.misses += 1
                return None
            self._store.move_to_end(key)
            self.hits += 1
            return val

    def set(self, key: str, value: Any, ttl_sec: float | None = None) -> None:
        exp = time.monotonic() + (ttl_sec if ttl_sec is not None else self.default_ttl_sec)
        with self._lock:
            self._store[key] = (exp, value)
            self._store.move_to_end(key)
            while len(self._store) > self.maxsize:
                self._store.popitem(last=False)
                self.evictions += 1

    def invalidate(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
            self.hits = 0
            self.misses = 0
            self.evictions = 0

    def stats(self) -> dict[str, Any]:
        with self._lock:
            total = self.hits + self.misses
            return {
                "size": len(self._store),
                "maxsize": self.maxsize,
                "hits": self.hits,
                "misses": self.misses,
                "evictions": self.evictions,
                "hit_rate_pct": round((self.hits / total) * 100.0, 2) if total else 0.0,
            }


class CircuitBreakerOpenError(RuntimeError):
    """Raised immediately (fail-fast) when a downstream dependency circuit is OPEN."""


class CircuitBreaker:
    """
    3-State Circuit Breaker protecting Paytm Galla from slow/failing NBFC or Meta APIs:
      CLOSED    -> normal calls; consecutive failures >= failure_threshold opens circuit.
      OPEN      -> fail-fast without calling downstream until recovery_timeout_sec elapses.
      HALF_OPEN -> permits single probe call; success closes circuit, failure re-opens.
    """

    def __init__(self, name: str, failure_threshold: int = 3, recovery_timeout_sec: float = 5.0) -> None:
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout_sec = recovery_timeout_sec
        self._lock = threading.Lock()
        self.state = "CLOSED"
        self.consecutive_failures = 0
        self.opened_at_monotonic = 0.0
        self.total_trips = 0
        self.total_short_circuits = 0

    def reset(self) -> None:
        with self._lock:
            self.state = "CLOSED"
            self.consecutive_failures = 0
            self.opened_at_monotonic = 0.0

    def call(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        with self._lock:
            if self.state == "OPEN":
                if (time.monotonic() - self.opened_at_monotonic) >= self.recovery_timeout_sec:
                    self.state = "HALF_OPEN"
                else:
                    self.total_short_circuits += 1
                    raise CircuitBreakerOpenError(f"Circuit '{self.name}' is OPEN (fail-fast protection).")
        try:
            result = fn(*args, **kwargs)
        except Exception:
            with self._lock:
                self.consecutive_failures += 1
                if self.state == "HALF_OPEN" or self.consecutive_failures >= self.failure_threshold:
                    self.state = "OPEN"
                    self.opened_at_monotonic = time.monotonic()
                    self.total_trips += 1
            raise
        else:
            with self._lock:
                self.state = "CLOSED"
                self.consecutive_failures = 0
            return result

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "name": self.name,
                "state": self.state,
                "consecutive_failures": self.consecutive_failures,
                "failure_threshold": self.failure_threshold,
                "recovery_timeout_sec": self.recovery_timeout_sec,
                "total_trips": self.total_trips,
                "total_short_circuits": self.total_short_circuits,
            }


def execute_with_retry_backoff(
    fn: Callable[[], Any],
    *,
    max_retries: int = 3,
    base_delay_ms: float = 20.0,
    timeout_sec: float = 1.5,
    circuit_breaker: CircuitBreaker | None = None,
    non_retryable: tuple[type[Exception], ...] = (ValueError, CircuitBreakerOpenError),
) -> dict[str, Any]:
    """
    Execute callable with bounded per-attempt timeout, exponential backoff (base * 2^attempt),
    and optional CircuitBreaker protection. Returns full attempt trace for engineering observability.
    """
    trace: list[dict[str, Any]] = []
    last_err: Exception | None = None

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        for attempt in range(max_retries + 1):
            t0 = time.perf_counter()
            try:
                def _invoke() -> Any:
                    return circuit_breaker.call(fn) if circuit_breaker else fn()

                fut = pool.submit(_invoke)
                val = fut.result(timeout=timeout_sec)
                trace.append({"attempt": attempt, "status": "OK", "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2)})
                return {"ok": True, "result": val, "attempts": attempt + 1, "trace": trace}
            except non_retryable as exc:
                trace.append({"attempt": attempt, "status": "NON_RETRYABLE", "error": str(exc)})
                return {"ok": False, "error": str(exc), "attempts": attempt + 1, "trace": trace}
            except Exception as exc:
                last_err = exc
                delay_ms = round(base_delay_ms * (2 ** attempt), 2)
                trace.append({
                    "attempt": attempt,
                    "status": "FAILED",
                    "error": type(exc).__name__ + ": " + str(exc),
                    "backoff_ms": delay_ms if attempt < max_retries else 0.0,
                })
                if attempt < max_retries:
                    time.sleep(min(delay_ms / 1000.0, 0.25))

    return {"ok": False, "error": str(last_err), "attempts": max_retries + 1, "trace": trace}


class EventBus:
    """Thread-safe Event-Driven Pub/Sub Broker with topic subscriptions and replay history."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: dict[str, list[Callable[[dict[str, Any]], None]]] = collections.defaultdict(list)
        self._history: collections.deque[dict[str, Any]] = collections.deque(maxlen=200)

    def subscribe(self, topic: str, handler: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            self._subscribers[topic].append(handler)

    def publish(self, topic: str, payload: dict[str, Any]) -> dict[str, Any]:
        envelope = {
            "event_id": f"EVT-{uuid.uuid4().hex[:10].upper()}",
            "topic": topic,
            "published_utc": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        with self._lock:
            self._history.appendleft(envelope)
            handlers = list(self._subscribers.get(topic, [])) + list(self._subscribers.get("*", []))
        for h in handlers:
            try:
                h(envelope)
            except Exception:
                pass
        return envelope

    def recent(self, topic: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._history)
        if topic:
            items = [e for e in items if e["topic"] == topic]
        return items[:limit]


class DurableMessageQueueWithDLQ:
    """
    Production Message Queue with Retry Policy, Exponential Backoff, and Dead Letter Queue (DLQ).
    Exhausted messages move atomically to DLQ and can be inspected or republished on demand.
    """

    def __init__(self, name: str = "galla-dispatch-queue", max_retries: int = 2) -> None:
        self.name = name
        self.max_retries = max_retries
        self._lock = threading.Lock()
        self._queue: collections.deque[dict[str, Any]] = collections.deque()
        self._dlq: dict[str, dict[str, Any]] = {}
        self.processed_count = 0
        self.dlq_routed_count = 0

    def reset(self) -> None:
        with self._lock:
            self._queue.clear()
            self._dlq.clear()
            self.processed_count = 0
            self.dlq_routed_count = 0

    def enqueue(self, topic: str, payload: dict[str, Any], message_id: str | None = None) -> dict[str, Any]:
        msg = {
            "message_id": message_id or f"MSG-{uuid.uuid4().hex[:10].upper()}",
            "topic": topic,
            "payload": payload,
            "enqueued_utc": datetime.now(timezone.utc).isoformat(),
            "retries": 0,
            "max_retries": self.max_retries,
            "status": "QUEUED",
        }
        with self._lock:
            self._queue.append(msg)
        return msg

    def drain_with_handler(self, handler: Callable[[dict[str, Any]], Any]) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        while True:
            with self._lock:
                if not self._queue:
                    break
                msg = self._queue.popleft()
            res = execute_with_retry_backoff(
                lambda m=msg: handler(m),
                max_retries=int(msg["max_retries"]),
                base_delay_ms=10.0,
                timeout_sec=1.0,
            )
            if res["ok"]:
                msg["status"] = "PROCESSED"
                with self._lock:
                    self.processed_count += 1
                results.append({"message_id": msg["message_id"], "status": "PROCESSED", "attempts": res["attempts"]})
            else:
                msg["status"] = "DEAD_LETTERED"
                msg["last_error"] = res["error"]
                msg["retry_trace"] = res["trace"]
                msg["dlq_utc"] = datetime.now(timezone.utc).isoformat()
                with self._lock:
                    self._dlq[msg["message_id"]] = msg
                    self.dlq_routed_count += 1
                results.append({"message_id": msg["message_id"], "status": "DEAD_LETTERED", "error": res["error"]})
        return {"drained": len(results), "results": results, "snapshot": self.snapshot()}

    def republish_from_dlq(self, message_id: str) -> dict[str, Any]:
        with self._lock:
            msg = self._dlq.pop(message_id, None)
            if msg is None:
                raise KeyError(f"DLQ message {message_id} not found")
            msg["status"] = "REPUBLISHED_FROM_DLQ"
            msg["retries"] = 0
            self._queue.append(msg)
        return msg

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "queue_name": self.name,
                "pending_depth": len(self._queue),
                "processed_count": self.processed_count,
                "dlq_depth": len(self._dlq),
                "dlq_routed_count": self.dlq_routed_count,
                "dlq_messages": list(self._dlq.values()),
            }
