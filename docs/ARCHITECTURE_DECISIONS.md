# Architecture decisions and trade-offs

## 1. Modular monolith first

The pilot is a modular FastAPI application rather than many microservices. This reduces local operational complexity while preserving explicit boundaries for data, events, external adapters, risk decisions and audit evidence. Split services only when independent scaling, failure isolation, team ownership or compliance boundaries justify them.

## 2. Transactional outbox and at-least-once delivery

The application stores an outbound event in PostgreSQL before a worker delivers it. A worker crash after provider acceptance but before marking the row complete can still cause a retry. Therefore delivery is at-least-once, not exactly-once. Each external command needs an idempotency key and each callback an inbox receipt; uncertain money movement must be reconciled with the partner before retry.

## 3. Idempotency and concurrency

The request key is bound to a canonical request-body hash. Same key plus same hash returns the stored response; same key plus different hash returns conflict; in-flight or stale processing is not silently retried. PostgreSQL row locks protect claim/read sequences. Optimistic version checks are appropriate for lower-contention edits; pessimistic locks are appropriate for short critical mutations.

## 4. Saga compensation

A distributed transaction across a lender, Paytm, a bank and a messaging provider cannot be one ACID transaction. The demo saga sequences steps and compensates prior reversible actions when a later step fails. A real transfer cannot be safely compensated by a local rollback: first query the provider's durable status and use its reversal/refund contract.

## 5. Cache and CAP posture

Redis holds non-authoritative cached insights and coordination leases. A small local cache keeps the offline developer mode usable, but local cache state is not shared between API nodes. If Redis is unavailable, cache reads may fall back locally; payment, credit, mandate and idempotency decisions must not rely on stale cache values. During a partition, financial writes fail closed rather than weakening consistency.

## 6. Primary, standby and eventual consistency

PostgreSQL streaming replication is asynchronous. It improves read availability and recovery, but replica lag means a standby read may be stale. Strongly consistent operations use the primary. Production requires tested failover, backup/restore, replication-slot and WAL retention policy, monitoring and a documented recovery-point/recovery-time objective.

## 7. Partitioning and sharding

Time-based range partitioning supports predictable retention and smaller index domains. The consistent-hash ring demonstrates stable shard assignment when a shard is added. The current Compose deployment does not create four independent shard clusters; this is a routing lab, not active data sharding. A real migration requires shard ownership, rebalancing, cross-shard query strategy, uniqueness guarantees and operational tooling.

## 8. Queue leases and DLQ

Workers claim rows with `FOR UPDATE SKIP LOCKED`. A stale `PROCESSING` lease is requeued after its deadline. Delivery may repeat after a crash, so consumers must deduplicate. Repeated failures move the message to `DEAD`; operators need replay controls and a reason, not silent deletion.

## 9. Security boundaries

Meta webhook HMAC signs the raw request body. QStash uses a signed JWT with body digest and callback URL claims. The API verifies both before parsing data. Production also requires TLS termination, strict CORS, rate limits, input validation, secret rotation, least-privilege database roles, audit access controls, logging redaction, abuse monitoring and independent security testing.

## 10. ML governance

The bundled forecaster and risk model are trained on synthetic generated data for demonstration. They are not validated for lending decisions. Before a live pilot, use representative consented data, segment-level and temporal validation, leakage checks, independent validation, calibration monitoring, bias/fairness assessment, explainability review, model versioning, drift monitoring and a human override path.
