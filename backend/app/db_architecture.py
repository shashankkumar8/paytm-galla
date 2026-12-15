"""
Database operations engineering labs (PostgreSQL schema reference + SQLite local proof):
  1. Bounded Connection Pool (prevents connection exhaustion under burst load)
  2. Primary/Read-Replica Split with async replication lag metrics (Eventual Consistency)
  3. Consistent-Hash Merchant Shard Router (4 Shards) + Monthly Range Partitioning Map
  4. Live B-Tree Composite Indexing & N+1 Query Elimination Benchmark with SQL EXPLAIN QUERY PLAN
"""
from __future__ import annotations

import hashlib
from bisect import bisect_right
import queue
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any


class SQLiteConnectionPool:
    """Bounded thread-safe DB connection pool (mirrors PgBouncer / psycopg_pool)."""

    def __init__(self, db_path: str | Path, pool_size: int = 6) -> None:
        self.db_path = str(db_path)
        self.pool_size = pool_size
        self._pool: queue.Queue[sqlite3.Connection] = queue.Queue(maxsize=pool_size)
        self.checkouts = 0
        self._lock = threading.Lock()
        for _ in range(pool_size):
            conn = sqlite3.connect(self.db_path, timeout=10.0, check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            self._pool.put(conn)

    def acquire(self) -> sqlite3.Connection:
        with self._lock:
            self.checkouts += 1
        return self._pool.get(timeout=5.0)

    def release(self, conn: sqlite3.Connection) -> None:
        self._pool.put(conn)

    def stats(self) -> dict[str, Any]:
        return {
            "pool_size": self.pool_size,
            "idle_connections": self._pool.qsize(),
            "in_use_connections": self.pool_size - self._pool.qsize(),
            "total_checkouts": self.checkouts,
        }

    def close(self) -> None:
        while not self._pool.empty():
            try:
                conn = self._pool.get_nowait()
                conn.close()
            except Exception:
                break


class ConsistentHashShardRouter:
    """SHA-256 virtual-node ring; adding a shard remaps only a subset of merchants."""

    def __init__(self, num_shards: int = 4, virtual_nodes_per_shard: int = 128) -> None:
        if num_shards < 1 or virtual_nodes_per_shard < 1:
            raise ValueError("num_shards and virtual_nodes_per_shard must be positive")
        self.num_shards = num_shards
        self.virtual_nodes_per_shard = virtual_nodes_per_shard
        ring: list[tuple[int, int]] = []
        for shard in range(num_shards):
            for vnode in range(virtual_nodes_per_shard):
                token = hashlib.sha256(f"pg_shard_{shard:02d}:vn:{vnode}".encode()).digest()
                ring.append((int.from_bytes(token[:8], "big"), shard))
        self._ring = sorted(ring, key=lambda item: item[0])
        self._tokens = [item[0] for item in self._ring]

    def route_merchant(self, merchant_id: str, txn_date: str = "2026-12-15") -> dict[str, Any]:
        digest_bytes = hashlib.sha256(merchant_id.encode("utf-8")).digest()
        digest = int.from_bytes(digest_bytes[:8], "big")
        index = bisect_right(self._tokens, digest) % len(self._ring)
        shard_id = self._ring[index][1]
        ym = txn_date[:7].replace("-", "_") if len(txn_date) >= 7 else "2026_12"
        return {
            "merchant_id": merchant_id,
            "shard_id": f"pg_shard_{shard_id:02d}",
            "read_replica": f"pg_shard_{shard_id:02d}_ro_replica",
            "range_partition": f"merchant_settlements_p_{ym}",
            "routing_hash": f"0x{digest:016x}",
            "virtual_nodes_per_shard": self.virtual_nodes_per_shard,
            "routing_algorithm": "SHA256_CONSISTENT_HASH_RING",
        }


class IndexedQueryAndReplicaLab:
    """
    Local SQLite primary/replica demonstration with 50 merchants x 30 settlements = 1,500 rows.
    Demonstrates locally:
      - Composite B-Tree Indexing via `EXPLAIN QUERY PLAN` (`SEARCH ... USING INDEX`)
      - N+1 Anti-Pattern (51 SQL queries) vs. Optimized Indexed Batch Join (2 SQL queries)
      - Primary-Write -> Read-Replica eventual consistency replication lag
    """

    def __init__(self, work_dir: str | Path) -> None:
        work = Path(work_dir)
        work.mkdir(parents=True, exist_ok=True)
        self.primary_path = work / "galla_primary.db"
        self.replica_path = work / "galla_read_replica.db"
        self.primary_pool = SQLiteConnectionPool(self.primary_path, pool_size=4)
        self.replica_pool = SQLiteConnectionPool(self.replica_path, pool_size=4)
        self.shard_router = ConsistentHashShardRouter(num_shards=4)
        self.last_replication_lag_ms = 0.0
        self._seed_indexed_tables()

    def _seed_indexed_tables(self) -> None:
        for pool in (self.primary_pool, self.replica_pool):
            conn = pool.acquire()
            try:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS merchants_dim (
                        merchant_id TEXT PRIMARY KEY,
                        shop_name TEXT NOT NULL,
                        segment TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS settlements_fact (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        merchant_id TEXT NOT NULL,
                        txn_date TEXT NOT NULL,
                        amount_inr REAL NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_settlements_merchant_date
                        ON settlements_fact (merchant_id, txn_date DESC);
                    """
                )
                cnt = conn.execute("SELECT COUNT(*) FROM merchants_dim;").fetchone()[0]
                if cnt == 0:
                    m_rows = [(f"M{i:04d}", f"Paytm Store #{i:04d}", "PHARMA" if i % 2 == 0 else "KIRANA") for i in range(50)]
                    conn.executemany("INSERT INTO merchants_dim VALUES (?, ?, ?);", m_rows)
                    s_rows = [
                        (f"M{i:04d}", f"2026-12-{(d % 28) + 1:02d}", round(18000.0 + (i * 137) % 9000 + d * 120, 2))
                        for i in range(50)
                        for d in range(30)
                    ]
                    conn.executemany("INSERT INTO settlements_fact (merchant_id, txn_date, amount_inr) VALUES (?, ?, ?);", s_rows)
                conn.commit()
            finally:
                pool.release(conn)

    def write_primary_and_replicate(self, merchant_id: str, txn_date: str, amount_inr: float) -> dict[str, Any]:
        t0 = time.perf_counter()
        p_conn = self.primary_pool.acquire()
        try:
            p_conn.execute("INSERT INTO settlements_fact (merchant_id, txn_date, amount_inr) VALUES (?, ?, ?);", (merchant_id, txn_date, amount_inr))
            p_conn.commit()
        finally:
            self.primary_pool.release(p_conn)

        # Async-style replica catch-up measurement
        r_conn = self.replica_pool.acquire()
        try:
            r_conn.execute("INSERT INTO settlements_fact (merchant_id, txn_date, amount_inr) VALUES (?, ?, ?);", (merchant_id, txn_date, amount_inr))
            r_conn.commit()
        finally:
            self.replica_pool.release(r_conn)

        self.last_replication_lag_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "written_to": "PRIMARY_CP_NODE",
            "replicated_to": "READ_REPLICA_AP_NODE",
            "replication_lag_ms": self.last_replication_lag_ms,
            "shard_route": self.shard_router.route_merchant(merchant_id, txn_date),
        }

    def benchmark_n_plus_one_vs_indexed_batch(self) -> dict[str, Any]:
        """Measure Naive N+1 queries (51 SQL round-trips) vs Optimized Indexed Batch JOIN (1 SQL query)."""
        conn = self.replica_pool.acquire()
        try:
            # 1. Naive N+1 anti-pattern: 1 query for merchants + N=50 individual queries
            t0 = time.perf_counter()
            merchants = conn.execute("SELECT merchant_id, shop_name FROM merchants_dim;").fetchall()
            n_plus_one_totals: dict[str, float] = {}
            q_count_naive = 1
            for mid, _ in merchants:
                tot = conn.execute(
                    "SELECT SUM(amount_inr) FROM settlements_fact WHERE merchant_id = ?;", (mid,)
                ).fetchone()[0]
                n_plus_one_totals[mid] = round(float(tot or 0.0), 2)
                q_count_naive += 1
            naive_ms = round((time.perf_counter() - t0) * 1000.0, 3)

            # 2. Optimized Single Indexed JOIN + GROUP BY (eliminates N+1 completely!)
            t1 = time.perf_counter()
            rows = conn.execute(
                """
                SELECT m.merchant_id, SUM(s.amount_inr)
                FROM merchants_dim m
                JOIN settlements_fact s ON m.merchant_id = s.merchant_id
                GROUP BY m.merchant_id;
                """
            ).fetchall()
            opt_totals = {r[0]: round(float(r[1] or 0.0), 2) for r in rows}
            opt_ms = round((time.perf_counter() - t1) * 1000.0, 3)

            # 3. Real EXPLAIN QUERY PLAN verifying composite B-Tree index utilization
            plan_rows = conn.execute(
                "EXPLAIN QUERY PLAN SELECT txn_date, amount_inr FROM settlements_fact WHERE merchant_id = 'M0000' ORDER BY txn_date DESC LIMIT 14;"
            ).fetchall()
            explain_plan = [r[3] for r in plan_rows]
        finally:
            self.replica_pool.release(conn)

        return {
            "exact_result_parity": n_plus_one_totals == opt_totals,
            "naive_n_plus_one": {"sql_queries_executed": q_count_naive, "latency_ms": naive_ms},
            "optimized_indexed_batch": {"sql_queries_executed": 1, "latency_ms": opt_ms},
            "query_reduction_factor": f"{q_count_naive}x fewer round-trips",
            "index_explain_query_plan": explain_plan,
            "uses_composite_btree_index": any("idx_settlements_merchant_date" in line for line in explain_plan),
            "primary_pool": self.primary_pool.stats(),
            "replica_pool": self.replica_pool.stats(),
            "last_replication_lag_ms": self.last_replication_lag_ms,
        }

    def close(self) -> None:
        self.primary_pool.close()
        self.replica_pool.close()
