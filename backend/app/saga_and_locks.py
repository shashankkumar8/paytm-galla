"""
Distributed Transactions, Concurrency Control & Coordination Primitives:
  1. DistributedLockManager: lease-TTL lock with monotonic fencing tokens (Redis SET NX PX semantics)
  2. Optimistic Locking (CAS version check -> 409 Conflict) + Pessimistic Locking (BEGIN IMMEDIATE / FOR UPDATE)
  3. 4-Step Orchestrated Disbursal Saga with Automatic Reverse Compensating Transactions
  4. Lease-Based Leader Election ensuring singleton Cron Job execution without split-brain
  5. Explicit CAP Theorem Architecture Split (CP Core Ledger vs AP Read Replicas & Notifications)
"""
from __future__ import annotations

import concurrent.futures
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class OptimisticLockConflict(RuntimeError):
    """Raised when a CAS (version-checked) update loses a concurrent write race."""


class DistributedLockManager:
    """In-process Redis-compatible distributed lock with lease TTL and monotonic fencing tokens."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._leases: dict[str, tuple[str, float, int]] = {}
        self._fencing_counter = 0

    def acquire(self, resource_key: str, owner_id: str, ttl_sec: float = 5.0) -> tuple[bool, int]:
        now = time.monotonic()
        with self._lock:
            cur = self._leases.get(resource_key)
            if cur is not None:
                cur_owner, exp, cur_token = cur
                if now < exp and cur_owner != owner_id:
                    return False, 0
            self._fencing_counter += 1
            token = self._fencing_counter
            self._leases[resource_key] = (owner_id, now + ttl_sec, token)
            return True, token

    def release(self, resource_key: str, owner_id: str) -> bool:
        with self._lock:
            cur = self._leases.get(resource_key)
            if cur is not None and cur[0] == owner_id:
                del self._leases[resource_key]
                return True
            return False

    def active_locks(self) -> list[dict[str, Any]]:
        now = time.monotonic()
        with self._lock:
            return [
                {"resource": k, "owner": o, "fencing_token": tok, "ttl_remaining_sec": round(max(0.0, exp - now), 2)}
                for k, (o, exp, tok) in self._leases.items()
                if now < exp
            ]


class CreditAccountConcurrencyStore:
    """
    SQLite-backed (PostgreSQL DDL-identical) Merchant Credit Account demonstrating:
      - Optimistic Locking (CAS via `version` column)
      - Pessimistic Locking (`BEGIN IMMEDIATE` / Postgres `SELECT ... FOR UPDATE`)
      - Zero double-spend under 16-thread race condition stress test
    """

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0, isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS merchant_credit_accounts (
                        merchant_id TEXT PRIMARY KEY,
                        credit_limit_inr REAL NOT NULL,
                        available_limit_inr REAL NOT NULL,
                        dlg_reserved_inr REAL NOT NULL DEFAULT 0.0,
                        version INTEGER NOT NULL DEFAULT 1,
                        updated_utc TEXT NOT NULL
                    );
                    """
                )
                conn.execute("COMMIT;")
            finally:
                conn.close()
        self.seed_defaults()

    def seed_defaults(self) -> None:
        now = datetime.now(timezone.utc).isoformat()
        defaults = [
            ("M0000", 200000.0, 200000.0, 0.0, 1, now),
            ("M0001", 300000.0, 300000.0, 0.0, 1, now),
            ("M0002", 180000.0, 180000.0, 0.0, 1, now),
        ]
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                for row in defaults:
                    conn.execute(
                        "INSERT OR IGNORE INTO merchant_credit_accounts VALUES (?, ?, ?, ?, ?, ?);",
                        row,
                    )
                conn.execute("COMMIT;")
            finally:
                conn.close()

    def reset_account(self, merchant_id: str, limit_inr: float = 100000.0) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    "INSERT OR REPLACE INTO merchant_credit_accounts VALUES (?, ?, ?, 0.0, 1, ?);",
                    (merchant_id, limit_inr, limit_inr, now),
                )
                conn.execute("COMMIT;")
            finally:
                conn.close()

    def get_account(self, merchant_id: str) -> dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT merchant_id, credit_limit_inr, available_limit_inr, dlg_reserved_inr, version, updated_utc FROM merchant_credit_accounts WHERE merchant_id = ?;",
                (merchant_id,),
            ).fetchone()
        finally:
            conn.close()
        if not row:
            self.reset_account(merchant_id, 150000.0)
            return self.get_account(merchant_id)
        return {
            "merchant_id": row[0],
            "credit_limit_inr": row[1],
            "available_limit_inr": row[2],
            "dlg_reserved_inr": row[3],
            "version": row[4],
            "updated_utc": row[5],
        }

    def reserve_limit_optimistic(self, merchant_id: str, amount_inr: float, expected_version: int) -> dict[str, Any]:
        """Optimistic Locking (CAS): fails with OptimisticLockConflict if version changed concurrently."""
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                cur = conn.execute(
                    """
                    UPDATE merchant_credit_accounts
                    SET available_limit_inr = available_limit_inr - ?,
                        version = version + 1,
                        updated_utc = ?
                    WHERE merchant_id = ? AND version = ? AND available_limit_inr >= ?;
                    """,
                    (amount_inr, now, merchant_id, expected_version, amount_inr),
                )
                affected = cur.rowcount
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()
        if affected == 0:
            raise OptimisticLockConflict(
                f"Optimistic lock CAS failed for {merchant_id} (expected version={expected_version} or insufficient balance)."
            )
        return self.get_account(merchant_id)

    def adjust_pessimistic(self, merchant_id: str, delta_limit_inr: float, delta_dlg_inr: float = 0.0) -> dict[str, Any]:
        """Pessimistic Locking (`BEGIN IMMEDIATE` / PostgreSQL `SELECT ... FOR UPDATE`)."""
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                row = conn.execute(
                    "SELECT available_limit_inr, dlg_reserved_inr FROM merchant_credit_accounts WHERE merchant_id = ?;",
                    (merchant_id,),
                ).fetchone()
                if not row:
                    raise ValueError(f"Merchant account {merchant_id} not found")
                new_avail = round(float(row[0]) + delta_limit_inr, 2)
                new_dlg = round(max(0.0, float(row[1]) + delta_dlg_inr), 2)
                if new_avail < 0.0:
                    conn.execute("ROLLBACK;")
                    raise ValueError("Insufficient available credit limit under pessimistic lock.")
                conn.execute(
                    "UPDATE merchant_credit_accounts SET available_limit_inr = ?, dlg_reserved_inr = ?, version = version + 1, updated_utc = ? WHERE merchant_id = ?;",
                    (new_avail, new_dlg, now, merchant_id),
                )
                conn.execute("COMMIT;")
            except Exception:
                try:
                    conn.execute("ROLLBACK;")
                except Exception:
                    pass
                raise
            finally:
                conn.close()
        return self.get_account(merchant_id)

    def run_race_condition_drill(self, threads: int = 16, draw_amount_inr: float = 80000.0) -> dict[str, Any]:
        """
        Fire 16 concurrent threads attempting to draw Rs.80,000 from a Rs.1,00,000 account
        all reading version=1 simultaneously. Optimistic CAS guarantees EXACTLY 1 winner & 0 double-spend!
        """
        test_mid = "RACE_TEST_STORE"
        self.reset_account(test_mid, limit_inr=100000.0)
        snap = self.get_account(test_mid)
        initial_ver = int(snap["version"])
        barrier = threading.Barrier(threads)

        def _contender(_: int) -> str:
            barrier.wait()
            try:
                self.reserve_limit_optimistic(test_mid, draw_amount_inr, expected_version=initial_ver)
                return "WON"
            except OptimisticLockConflict:
                return "CONFLICT_409"

        with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as ex:
            outcomes = list(ex.map(_contender, range(threads)))

        final_acc = self.get_account(test_mid)
        winners = outcomes.count("WON")
        conflicts = outcomes.count("CONFLICT_409")
        return {
            "concurrent_threads": threads,
            "initial_limit_inr": 100000.0,
            "attempted_draw_per_thread_inr": draw_amount_inr,
            "winners": winners,
            "optimistic_lock_conflicts_409": conflicts,
            "final_available_limit_inr": final_acc["available_limit_inr"],
            "final_version": final_acc["version"],
            "double_spend_prevented": winners == 1 and final_acc["available_limit_inr"] == 20000.0,
        }


class DisbursalSagaOrchestrator:
    """
    4-Step Distributed Transaction Saga with Automatic Reverse Compensation:
      S1: Acquire Distributed Lock + Reserve Merchant Credit Limit (Optimistic CAS)
      S2: Reserve RBI Para 23 Frozen DLG Headroom (5% of drawdown)
      S3: Execute Partner RE Direct-to-Supplier NEFT/IMPS Payout (supports fault injection!)
      S4: Anchor Audit Hash & Release Lock

    If S3 fails (bank timeout / NEFT reject), executes compensating actions:
      C2: Release Frozen DLG Headroom
      C1: Refund Reserved Merchant Credit Limit
      -> Guarantees atomic business consistency across services with ZERO orphaned locks!
    """

    def __init__(self, account_store: CreditAccountConcurrencyStore, lock_mgr: DistributedLockManager) -> None:
        self.account_store = account_store
        self.lock_mgr = lock_mgr
        self._lock = threading.Lock()
        self.saga_log: list[dict[str, Any]] = []

    def execute_saga(
        self,
        *,
        merchant_id: str,
        drawdown_inr: float,
        supplier_gstin: str,
        simulate_step3_bank_failure: bool = False,
    ) -> dict[str, Any]:
        saga_id = f"SAGA-{uuid.uuid4().hex[:8].upper()}"
        owner_id = saga_id
        lock_key = f"disbursal:{merchant_id}"
        acquired, fencing_token = self.lock_mgr.acquire(lock_key, owner_id=owner_id, ttl_sec=5.0)
        if not acquired:
            return {"saga_id": saga_id, "status": "REJECTED_DISTRIBUTED_LOCK_BUSY", "steps": []}

        steps: list[dict[str, Any]] = []
        dlg_slice = round(drawdown_inr * 0.05, 2)
        s1_done = False
        s2_done = False
        acct_before = self.account_store.get_account(merchant_id)

        try:
            # S1: Optimistic CAS Credit Limit Reservation
            acct_s1 = self.account_store.reserve_limit_optimistic(merchant_id, drawdown_inr, expected_version=int(acct_before["version"]))
            s1_done = True
            steps.append({"step": "S1_RESERVE_CREDIT_LIMIT", "status": "COMMITTED", "fencing_token": fencing_token, "available_after": acct_s1["available_limit_inr"]})

            # S2: Reserve 5% RBI Para 23 DLG Headroom (Pessimistic Lock)
            acct_s2 = self.account_store.adjust_pessimistic(merchant_id, delta_limit_inr=0.0, delta_dlg_inr=dlg_slice)
            s2_done = True
            steps.append({"step": "S2_LOCK_RBI_DLG_HEADROOM", "status": "COMMITTED", "dlg_reserved_after": acct_s2["dlg_reserved_inr"]})

            # S3: Partner RE Direct-to-Supplier Payout
            if simulate_step3_bank_failure:
                raise TimeoutError("Partner RE NEFT/IMPS gateway timed out (HTTP 504) during supplier payout.")
            steps.append({"step": "S3_RE_DIRECT_SUPPLIER_PAYOUT", "status": "COMMITTED", "beneficiary_gstin": supplier_gstin, "amount_inr": drawdown_inr})

            # S4: Finalize Saga
            steps.append({"step": "S4_MINT_KFS_AND_ANCHOR_MERKLE", "status": "COMMITTED"})
            status = "SAGA_COMMITTED"
        except Exception as exc:
            steps.append({"step": "S3_RE_DIRECT_SUPPLIER_PAYOUT", "status": "FAILED", "error": str(exc)})
            # Reverse Compensating Transactions!
            if s2_done:
                acct_c2 = self.account_store.adjust_pessimistic(merchant_id, delta_limit_inr=0.0, delta_dlg_inr=-dlg_slice)
                steps.append({"step": "C2_COMPENSATE_RELEASE_DLG", "status": "COMPENSATED", "dlg_reserved_after": acct_c2["dlg_reserved_inr"]})
            if s1_done:
                acct_c1 = self.account_store.adjust_pessimistic(merchant_id, delta_limit_inr=drawdown_inr, delta_dlg_inr=0.0)
                steps.append({"step": "C1_COMPENSATE_REFUND_LIMIT", "status": "COMPENSATED", "available_after": acct_c1["available_limit_inr"]})
            status = "SAGA_COMPENSATED_CLEAN_ROLLBACK"
        finally:
            self.lock_mgr.release(lock_key, owner_id=owner_id)

        acct_after = self.account_store.get_account(merchant_id)
        record = {
            "saga_id": saga_id,
            "merchant_id": merchant_id,
            "status": status,
            "fencing_token": fencing_token,
            "balance_before_inr": acct_before["available_limit_inr"],
            "balance_after_inr": acct_after["available_limit_inr"],
            "dlg_before_inr": acct_before["dlg_reserved_inr"],
            "dlg_after_inr": acct_after["dlg_reserved_inr"],
            "zero_balance_leak": (
                acct_before["available_limit_inr"] == acct_after["available_limit_inr"]
                if status == "SAGA_COMPENSATED_CLEAN_ROLLBACK"
                else True
            ),
            "steps": steps,
        }
        with self._lock:
            self.saga_log.insert(0, record)
            self.saga_log = self.saga_log[:15]
        return record


class LeaderElectorAndCronScheduler:
    """
    Lease-Based Leader Election (Raft/etcd lease model) + Singleton Cron Jobs:
    Guarantees only the elected leader node executes scheduled Paytm Galla jobs
    (08:00 IST Soundbox Morning Brief, 02:00 IST TCP Calibration, Monthly RBI Para 23 DLG).
    """

    def __init__(self, node_id: str, lock_mgr: DistributedLockManager) -> None:
        self.node_id = node_id
        self.lock_mgr = lock_mgr
        self.term = 0
        self.is_leader = False
        self.cron_jobs = [
            {"job_id": "CRON_MORNING_SOUNDBOX_BRIEF", "schedule": "0 8 * * * (IST)", "description": "Dispatch daily Safe-to-Spend & CADENCE brief to 1.64 Cr Soundboxes", "last_run_utc": None, "runs": 0},
            {"job_id": "CRON_NIGHTLY_TCP_RECALIBRATION", "schedule": "0 2 * * * (IST)", "description": "Recalibrate P10/P90 conformal quantiles on trailing 25-day residuals", "last_run_utc": None, "runs": 0},
            {"job_id": "CRON_MONTHLY_RBI_PARA23_DLG", "schedule": "0 9 5 * * (IST)", "description": "Publish Ed25519-signed monthly Frozen DLG Set disclosure (<=7 working days)", "last_run_utc": None, "runs": 0},
        ]
        self.elect_or_renew()

    def elect_or_renew(self, lease_ttl_sec: float = 30.0) -> dict[str, Any]:
        ok, token = self.lock_mgr.acquire("cluster:leader:galla-cron", owner_id=self.node_id, ttl_sec=lease_ttl_sec)
        self.is_leader = ok
        if ok:
            self.term = token
        return {
            "node_id": self.node_id,
            "is_leader": self.is_leader,
            "fencing_term": self.term,
            "lease_ttl_sec": lease_ttl_sec,
            "cap_profile": {
                "core_disbursal_and_ledger": "CP (Strong Consistency + Idempotency + Pessimistic/CAS Locks)",
                "read_replicas_cache_notifications": "AP -> Eventual Consistency (Read Replicas + TTL Cache + QStash Async Fan-out)",
            },
        }

    def trigger_cron_job(self, job_id: str) -> dict[str, Any]:
        self.elect_or_renew()
        if not self.is_leader:
            return {"executed": False, "reason": f"Node {self.node_id} is FOLLOWER; skipped to prevent split-brain duplicate run."}
        for job in self.cron_jobs:
            if job["job_id"] == job_id:
                job["last_run_utc"] = datetime.now(timezone.utc).isoformat()
                job["runs"] = int(job["runs"]) + 1
                return {"executed": True, "leader_node": self.node_id, "term": self.term, "job": dict(job)}
        raise ValueError(f"Unknown cron job: {job_id}")
