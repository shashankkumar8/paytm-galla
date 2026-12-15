"""Transactional-outbox worker. Runs as a separate process from the HTTP API."""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any

from .persistence import RuntimeStore


def _publish_to_qstash(topic: str, payload: dict[str, Any]) -> dict[str, Any]:
    token = os.getenv("QSTASH_TOKEN", "").strip()
    destination = os.getenv("QSTASH_DESTINATION_URL", "").strip()
    if not token or not destination:
        # Local deterministic hand-off: the outbox row still exercises durable queue state.
        return {"mode": "LOCAL_SIMULATION", "delivered": True, "topic": topic}

    endpoint = "https://qstash.upstash.io/v2/publish/" + destination
    body = json.dumps({"topic": topic, "payload": payload}, separators=(",", ":")).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Upstash-Retries": os.getenv("QSTASH_RETRIES", "3"),
            "Upstash-Retry-Delay": "pow(2, retried) * 1000",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=4.0) as response:
            response_body = response.read().decode("utf-8", errors="replace")
            return {"mode": "QSTASH", "delivered": 200 <= response.status < 300, "status": response.status, "response": response_body[:2000]}
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"QStash publish returned HTTP {exc.code}: {exc.read().decode(errors='replace')[:1000]}") from exc
    except (TimeoutError, urllib.error.URLError) as exc:
        raise RuntimeError(f"QStash publish failed: {exc}") from exc


def run_worker(once: bool = False, poll_seconds: float = 1.0) -> None:
    database_url = os.getenv("DATABASE_URL", "sqlite:///./.local/galla_runtime.db")
    replica_url = os.getenv("READ_REPLICA_URL")
    store = RuntimeStore(database_url, replica_url, pool_size=int(os.getenv("DB_POOL_SIZE", "4")))
    worker_id = os.getenv("WORKER_ID", f"galla-worker-{os.getpid()}")
    print(f"Galla outbox worker ready: {worker_id} ({store.dialect})", flush=True)
    while True:
        messages = store.claim_outbox(limit=25)
        if not messages:
            if once:
                return
            time.sleep(poll_seconds)
            continue
        for message in messages:
            try:
                result = _publish_to_qstash(message["topic"], message["payload"])
                if not result.get("delivered"):
                    raise RuntimeError(str(result))
                store.finish_outbox(message["message_id"])
                print(f"OUTBOX_DONE {message['message_id']} {result['mode']}", flush=True)
            except Exception as exc:
                state = store.retry_outbox(message["message_id"], str(exc), max_attempts=5)
                print(f"OUTBOX_{state} {message['message_id']} {exc}", file=sys.stderr, flush=True)
        if once:
            return


if __name__ == "__main__":
    run_worker(once="--once" in sys.argv)
