"""Durable runtime primitives for the Galla prototype.

SQLite is the zero-configuration local mode. PostgreSQL is selected with DATABASE_URL.
Redis is an optional shared cache/lease/pub-sub layer selected with REDIS_URL.
The adapters expose the same behavior so the demo is useful without cloud credentials.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from typing import Any

from sqlalchemy import BigInteger, Column, Integer, MetaData, String, Table, Text, create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import QueuePool

metadata = MetaData()

idempotency_records = Table(
    "galla_idempotency_records", metadata,
    Column("idempotency_key", String(180), primary_key=True),
    Column("request_hash", String(64), nullable=False),
    Column("state", String(24), nullable=False),
    Column("response_json", Text),
    Column("created_at", BigInteger, nullable=False),
    Column("updated_at", BigInteger, nullable=False),
)

outbox_messages = Table(
    "galla_outbox_messages", metadata,
    Column("message_id", String(48), primary_key=True),
    Column("topic", String(160), nullable=False),
    Column("payload_json", Text, nullable=False),
    Column("status", String(24), nullable=False),
    Column("attempts", Integer, nullable=False, default=0),
    Column("available_at", BigInteger, nullable=False),
    Column("created_at", BigInteger, nullable=False),
    Column("updated_at", BigInteger, nullable=False),
    Column("last_error", Text),
)

inbox_receipts = Table(
    "galla_inbox_receipts", metadata,
    Column("provider", String(48), primary_key=True),
    Column("provider_event_id", String(200), primary_key=True),
    Column("body_sha256", String(64), nullable=False),
    Column("received_at", BigInteger, nullable=False),
)

loan_artifacts = Table(
    "galla_loan_artifacts", metadata,
    Column("loan_id", String(80), primary_key=True),
    Column("pdf_bytes", Text, nullable=False),
    Column("signed_bundle_json", Text, nullable=False),
    Column("created_at", BigInteger, nullable=False),
)

whatsapp_consents = Table(
    "galla_whatsapp_consents", metadata,
    Column("phone_e164", String(24), primary_key=True),
    Column("purpose", String(80), primary_key=True),
    Column("consent_reference", String(180), nullable=False),
    Column("active", Integer, nullable=False),
    Column("source", String(80), nullable=False),
    Column("updated_at", BigInteger, nullable=False),
)


class RuntimeStore:
    """Database-backed idempotency, transactional outbox, webhook inbox and KFS artifact store."""

    def __init__(self, database_url: str, read_replica_url: str | None = None, pool_size: int = 8) -> None:
        self.database_url = self._normalize_url(database_url)
        self.read_replica_url = self._normalize_url(read_replica_url) if read_replica_url else None
        connect_args = {"check_same_thread": False, "timeout": 30} if self.database_url.startswith("sqlite:") else {}
        self.engine: Engine = create_engine(
            self.database_url,
            pool_pre_ping=True,
            pool_size=pool_size if not self.database_url.startswith("sqlite:") else 5,
            max_overflow=pool_size if not self.database_url.startswith("sqlite:") else 0,
            pool_timeout=10,
            connect_args=connect_args,
            future=True,
        )
        self.read_engine: Engine | None = None
        if self.read_replica_url:
            replica_args = {"check_same_thread": False, "timeout": 10} if self.read_replica_url.startswith("sqlite:") else {}
            self.read_engine = create_engine(
                self.read_replica_url, pool_pre_ping=True, pool_size=4,
                max_overflow=4, pool_timeout=5, connect_args=replica_args, future=True,
            )
        metadata.create_all(self.engine)
        self._ensure_indexes()

    @staticmethod
    def _normalize_url(url: str) -> str:
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://"):]
        if url.startswith("postgresql://") and "+" not in url.split(":", 1)[0]:
            return "postgresql+psycopg://" + url[len("postgresql://"):]
        return url

    def _ensure_indexes(self) -> None:
        with self.engine.begin() as conn:
            conn.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_galla_outbox_status_available "
                "ON galla_outbox_messages (status, available_at, created_at)"
            ))

    @property
    def dialect(self) -> str:
        return self.engine.dialect.name

    def claim_idempotency(self, key: str, request_hash: str, lease_seconds: int = 180) -> dict[str, Any]:
        """Atomically claim a request or return replay / conflict / in-progress state."""
        now = int(time.time())
        with self.engine.begin() as conn:
            ins = conn.execute(text(
                "INSERT INTO galla_idempotency_records "
                "(idempotency_key, request_hash, state, response_json, created_at, updated_at) "
                "VALUES (:key, :hash, 'PROCESSING', NULL, :now, :now) ON CONFLICT (idempotency_key) DO NOTHING"
            ), {"key": key, "hash": request_hash, "now": now})
            if ins.rowcount == 1:
                return {"status": "CLAIMED"}
            lock_suffix = " FOR UPDATE" if self.dialect == "postgresql" else ""
            row = conn.execute(text(
                "SELECT request_hash, state, response_json, updated_at "
                "FROM galla_idempotency_records WHERE idempotency_key=:key" + lock_suffix
            ), {"key": key}).mappings().first()
            if row is None:
                return {"status": "RETRY"}
            if row["request_hash"] != request_hash:
                return {"status": "CONFLICT"}
            if row["state"] == "COMPLETED" and row["response_json"]:
                return {"status": "REPLAY", "response": json.loads(row["response_json"])}
            if now - int(row["updated_at"]) > lease_seconds:
                # A stale PROCESSING claim is surfaced for explicit reconciliation. Do not
                # silently retry a payment whose downstream outcome may be unknown.
                return {"status": "STALE_PROCESSING", "age_seconds": now - int(row["updated_at"])}
            return {"status": "IN_PROGRESS"}

    def complete_idempotency(self, key: str, response: dict[str, Any]) -> None:
        now = int(time.time())
        payload = json.dumps(response, separators=(",", ":"), default=str)
        with self.engine.begin() as conn:
            conn.execute(text(
                "UPDATE galla_idempotency_records SET state='COMPLETED', response_json=:response, updated_at=:now "
                "WHERE idempotency_key=:key"
            ), {"key": key, "response": payload, "now": now})

    def enqueue_outbox(self, topic: str, payload: dict[str, Any], message_id: str | None = None) -> dict[str, Any]:
        now = int(time.time())
        msg_id = message_id or f"OUT-{uuid.uuid4().hex.upper()}"
        payload_json = json.dumps(payload, separators=(",", ":"), default=str)
        with self.engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO galla_outbox_messages "
                "(message_id, topic, payload_json, status, attempts, available_at, created_at, updated_at, last_error) "
                "VALUES (:id, :topic, :payload, 'QUEUED', 0, :now, :now, :now, NULL) "
                "ON CONFLICT (message_id) DO NOTHING"
            ), {"id": msg_id, "topic": topic, "payload": payload_json, "now": now})
        return {"message_id": msg_id, "topic": topic, "status": "QUEUED"}

    def claim_outbox(self, limit: int = 20, lease_seconds: int = 30) -> list[dict[str, Any]]:
        now = int(time.time())
        claimed: list[dict[str, Any]] = []
        with self.engine.begin() as conn:
            # Requeue timed-out leases left PROCESSING by a crashed worker. Downstream
            # consumers must still be idempotent because delivery is at-least-once.
            conn.execute(text(
                "UPDATE galla_outbox_messages SET status='QUEUED', available_at=:now "
                "WHERE status='PROCESSING' AND updated_at <= :stale_before"
            ), {"now": now, "stale_before": now - max(5, lease_seconds)})
            lock = " FOR UPDATE SKIP LOCKED" if self.dialect == "postgresql" else ""
            rows = conn.execute(text(
                "SELECT message_id, topic, payload_json, attempts FROM galla_outbox_messages "
                "WHERE status='QUEUED' AND available_at <= :now "
                "ORDER BY created_at LIMIT :limit" + lock
            ), {"now": now, "limit": limit}).mappings().all()
            for row in rows:
                conn.execute(text(
                    "UPDATE galla_outbox_messages SET status='PROCESSING', attempts=attempts+1, updated_at=:now "
                    "WHERE message_id=:id AND status='QUEUED'"
                ), {"now": now, "id": row["message_id"]})
                claimed.append({
                    "message_id": row["message_id"], "topic": row["topic"],
                    "payload": json.loads(row["payload_json"]), "attempts": int(row["attempts"]) + 1,
                })
        return claimed

    def finish_outbox(self, message_id: str) -> None:
        with self.engine.begin() as conn:
            conn.execute(text(
                "UPDATE galla_outbox_messages SET status='DONE', updated_at=:now, last_error=NULL "
                "WHERE message_id=:id"
            ), {"now": int(time.time()), "id": message_id})

    def retry_outbox(self, message_id: str, error: str, max_attempts: int = 5) -> str:
        now = int(time.time())
        with self.engine.begin() as conn:
            row = conn.execute(text(
                "SELECT attempts FROM galla_outbox_messages WHERE message_id=:id"
            ), {"id": message_id}).first()
            if row is None:
                return "MISSING"
            attempts = int(row[0])
            if attempts >= max_attempts:
                state = "DEAD"
                available = now
            else:
                state = "QUEUED"
                available = now + min(300, 2 ** attempts)
            conn.execute(text(
                "UPDATE galla_outbox_messages SET status=:state, available_at=:available, updated_at=:now, last_error=:err "
                "WHERE message_id=:id"
            ), {"state": state, "available": available, "now": now, "err": error[:1000], "id": message_id})
            return state

    def record_inbox(self, provider: str, event_id: str, raw_body: bytes) -> bool:
        now = int(time.time())
        digest = hashlib.sha256(raw_body).hexdigest()
        with self.engine.begin() as conn:
            result = conn.execute(text(
                "INSERT INTO galla_inbox_receipts (provider, provider_event_id, body_sha256, received_at) "
                "VALUES (:provider, :event_id, :digest, :now) ON CONFLICT (provider, provider_event_id) DO NOTHING"
            ), {"provider": provider, "event_id": event_id, "digest": digest, "now": now})
            return result.rowcount == 1

    def save_loan_artifact(self, loan_id: str, pdf_bytes: bytes, signed_bundle: dict[str, Any]) -> None:
        # Base64 keeps the same portable text column across SQLite and PostgreSQL.
        import base64
        now = int(time.time())
        with self.engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO galla_loan_artifacts (loan_id, pdf_bytes, signed_bundle_json, created_at) "
                "VALUES (:id, :pdf, :signed, :now) ON CONFLICT (loan_id) DO UPDATE SET "
                "pdf_bytes=excluded.pdf_bytes, signed_bundle_json=excluded.signed_bundle_json"
            ), {"id": loan_id, "pdf": base64.b64encode(pdf_bytes).decode("ascii"),
                "signed": json.dumps(signed_bundle, separators=(",", ":"), default=str), "now": now})

    def get_loan_pdf(self, loan_id: str) -> bytes | None:
        import base64
        with self.engine.connect() as conn:
            row = conn.execute(text(
                "SELECT pdf_bytes FROM galla_loan_artifacts WHERE loan_id=:id"
            ), {"id": loan_id}).first()
        return base64.b64decode(row[0]) if row else None

    def reset_demo_state(self) -> None:
        with self.engine.begin() as conn:
            for table_name in ("galla_idempotency_records", "galla_outbox_messages", "galla_inbox_receipts", "galla_loan_artifacts"):
                conn.execute(text(f"DELETE FROM {table_name}"))

    def record_whatsapp_consent(
        self, phone_e164: str, purpose: str, consent_reference: str, active: bool, source: str
    ) -> None:
        """Store consent attested by a trusted partner integration, not by a browser client."""
        now = int(time.time())
        with self.engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO galla_whatsapp_consents "
                "(phone_e164, purpose, consent_reference, active, source, updated_at) "
                "VALUES (:phone, :purpose, :reference, :active, :source, :now) "
                "ON CONFLICT (phone_e164, purpose) DO UPDATE SET "
                "consent_reference=excluded.consent_reference, active=excluded.active, "
                "source=excluded.source, updated_at=excluded.updated_at"
            ), {
                "phone": phone_e164, "purpose": purpose, "reference": consent_reference,
                "active": 1 if active else 0, "source": source, "now": now,
            })

    def has_whatsapp_consent(self, phone_e164: str, purpose: str, consent_reference: str) -> bool:
        with self.engine.connect() as conn:
            row = conn.execute(text(
                "SELECT active, consent_reference FROM galla_whatsapp_consents "
                "WHERE phone_e164=:phone AND purpose=:purpose"
            ), {"phone": phone_e164, "purpose": purpose}).mappings().first()
        return bool(row and row["active"] == 1 and row["consent_reference"] == consent_reference)

    def snapshot(self) -> dict[str, Any]:
        pool = self.engine.pool
        details: dict[str, Any] = {
            "backend": self.dialect,
            "persistent": True,
            "read_replica_configured": self.read_engine is not None,
            "primary_pool_size": getattr(pool, "size", lambda: None)(),
            "primary_pool_checked_out": getattr(pool, "checkedout", lambda: None)(),
        }
        with self.engine.connect() as conn:
            for status in ("QUEUED", "PROCESSING", "DONE", "DEAD"):
                count = conn.execute(text(
                    "SELECT COUNT(*) FROM galla_outbox_messages WHERE status=:status"
                ), {"status": status}).scalar_one()
                details[f"outbox_{status.lower()}"] = int(count)
        if self.read_engine is not None:
            try:
                with self.read_engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                details["read_replica_health"] = "REACHABLE"
            except Exception:
                details["read_replica_health"] = "UNAVAILABLE"
        else:
            details["read_replica_health"] = "NOT_CONFIGURED"
        return details


class HybridCache:
    """Redis shared cache with a bounded process-local TTL fallback for offline demos."""

    def __init__(self, redis_url: str | None = None, maxsize: int = 512, ttl_seconds: int = 20) -> None:
        self.redis_url = redis_url or ""
        self.ttl_seconds = ttl_seconds
        self.client = None
        if self.redis_url:
            try:
                import redis
                self.client = redis.Redis.from_url(self.redis_url, decode_responses=True, socket_connect_timeout=0.3, socket_timeout=0.3)
            except Exception:
                self.client = None
        from .resilience_and_messaging import TTLLRUCache
        self.local = TTLLRUCache(maxsize=maxsize, default_ttl_sec=float(ttl_seconds))
        self.redis_errors = 0

    def get_json(self, key: str) -> Any | None:
        if self.client is not None:
            try:
                raw = self.client.get(key)
                if raw is not None:
                    return json.loads(raw)
            except Exception:
                self.redis_errors += 1
        return self.local.get(key)

    def set_json(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        ttl = ttl_seconds or self.ttl_seconds
        if self.client is not None:
            try:
                self.client.setex(key, ttl, json.dumps(value, separators=(",", ":"), default=str))
            except Exception:
                self.redis_errors += 1
        self.local.set(key, value, ttl_sec=float(ttl))

    def invalidate(self, key: str) -> None:
        if self.client is not None:
            try:
                self.client.delete(key)
            except Exception:
                self.redis_errors += 1
        self.local.invalidate(key)

    def publish(self, channel: str, payload: dict[str, Any]) -> bool:
        if self.client is None:
            return False
        try:
            self.client.publish(channel, json.dumps(payload, separators=(",", ":"), default=str))
            return True
        except Exception:
            self.redis_errors += 1
            return False

    def acquire_lease(self, name: str, ttl_ms: int = 15_000) -> dict[str, Any] | None:
        if self.client is None:
            return None
        token = uuid.uuid4().hex
        lock_key = f"galla:lease:{name}"
        try:
            if not self.client.set(lock_key, token, nx=True, px=ttl_ms):
                return None
            fence = int(self.client.incr(f"galla:fence:{name}"))
            return {"name": name, "token": token, "fencing_token": fence, "lock_key": lock_key}
        except Exception:
            self.redis_errors += 1
            return None

    def release_lease(self, lease: dict[str, Any]) -> bool:
        if self.client is None:
            return False
        script = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end"
        try:
            return bool(self.client.eval(script, 1, lease["lock_key"], lease["token"]))
        except Exception:
            self.redis_errors += 1
            return False

    def get(self, key: str) -> Any | None:
        return self.get_json(key)

    def set(self, key: str, value: Any, ttl_sec: float | None = None) -> None:
        self.set_json(key, value, int(ttl_sec) if ttl_sec is not None else None)

    def clear(self) -> None:
        self.local.clear()
        if self.client is not None:
            try:
                # Never FLUSHDB: invalidate only the Galla namespace known to this app.
                keys = list(self.client.scan_iter(match="galla:cache:*", count=200))
                if keys:
                    self.client.delete(*keys)
            except Exception:
                self.redis_errors += 1

    def stats(self) -> dict[str, Any]:
        return self.local.stats()

    def snapshot(self) -> dict[str, Any]:
        redis_status = "NOT_CONFIGURED" if not self.redis_url else "UNREACHABLE"
        if self.client is not None:
            try:
                self.client.ping()
                redis_status = "CONNECTED"
            except Exception:
                self.redis_errors += 1
        return {"redis_status": redis_status, "redis_errors": self.redis_errors, "local_fallback": self.local.stats()}
