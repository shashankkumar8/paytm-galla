# Paytm Galla Autopilot (v5.0) - Distributed Merchant Cash-Flow & Treasury OS

**Paytm Build for India AI Hackathon 2026 | Team Aliens (Shashank Tomar & Shashank Kumar)**

Engineered end-to-end as a production distributed systems architecture (not a prototype clone):

## Distributed Systems & Production Engineering Implemented
- **Reverse Proxy, API Gateway & Load Balancing:** `infra/nginx/api_gateway.conf` (`least_conn` upstream across `galla-api-1`/`galla-api-2`, token-bucket `limit_req_zone`, WebSocket upgrade, unbuffered SSE).
- **Docker, Kubernetes, Service Discovery & CI/CD:** Multi-stage non-root `Dockerfile`s, `docker-compose.yml` (Nginx + 2 API nodes + Postgres Primary/Replica + Redis), `infra/k8s/deployment-service-hpa.yaml` (Deployment + ClusterIP DNS Service Discovery + HPA 3->20 pods + Monthly RBI DLG CronJob), and `.github/workflows/ci.yml`.
- **Caching & Resilience (`resilience_and_messaging.py`):** Thread-safe TTL+LRU read-through cache, 3-state Circuit Breaker (`CLOSED/OPEN/HALF_OPEN`), bounded timeouts + retries + exponential backoff, Event-Driven Pub/Sub `EventBus`, and Durable Message Queue with Dead Letter Queue (DLQ) & republish.
- **Distributed Transactions, Concurrency & Coordination (`saga_and_locks.py`):** 4-Step Orchestrated Disbursal Saga with automatic reverse compensation (`C2 -> C1`), Optimistic CAS locking (`version` -> 409 Conflict), Pessimistic locking (`BEGIN IMMEDIATE` / Postgres `SELECT ... FOR UPDATE`), Distributed Locks with monotonic fencing tokens, Lease-Based Leader Election for singleton Cron Jobs, and explicit CP/AP CAP Theorem split.
- **Database Engineering (`db_architecture.py` & `infra/postgres/01_schema_partitioning_indexes.sql`):** Connection pooling, Primary/Read-Replica eventual consistency lag tracking, 4-shard consistent-hash routing, declarative monthly range partitioning, composite B-Tree indexing (`EXPLAIN QUERY PLAN`), and live N+1 (51 queries) vs. Optimized Batch JOIN (1 query) benchmark.
- **Real-Time & External Integrations (`webhooks_qstash_meta.py` & `galla_api.py`):** Bidirectional WebSockets (`/ws/galla/telemetry`), Server-Sent Events (`/api/v1/galla/autopilot/stream`), Meta WhatsApp Cloud API Graph API v26.0 Utility Templates + `X-Hub-Signature-256` HMAC-SHA256 webhook verification, and Upstash QStash `Upstash-Signature` + exponential retry/DLQ headers.

## Quick Start (Windows PowerShell)
```powershell
# Terminal 1: installs deps, runs all 52/52 tests, boots FastAPI (<200ms cached load)
.\start_backend.ps1

# Terminal 2: installs npm deps, runs strict tsc + vite build, boots UI on :5173
.\start_frontend.ps1
```

Or boot the full distributed stack with Docker:
```bash
docker compose up --build
```
