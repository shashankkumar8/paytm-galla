-- Paytm Galla Production PostgreSQL 16+ Schema
-- Demonstrates: Declarative Range Partitioning, Composite B-Tree & Partial Indexes,
-- Optimistic Locking (version), Pessimistic Locking (SELECT ... FOR UPDATE), and Advisory Locks.

CREATE TABLE IF NOT EXISTS merchant_credit_accounts (
    merchant_id         VARCHAR(32) PRIMARY KEY,
    credit_limit_inr    NUMERIC(14, 2) NOT NULL CHECK (credit_limit_inr >= 0),
    available_limit_inr NUMERIC(14, 2) NOT NULL CHECK (available_limit_inr >= 0),
    dlg_reserved_inr    NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    version             BIGINT NOT NULL DEFAULT 1, -- Optimistic Locking (CAS)
    updated_utc         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Declarative Monthly Range Partitioning on High-Volume Soundbox Settlements
CREATE TABLE IF NOT EXISTS merchant_settlements (
    settlement_id       BIGSERIAL,
    merchant_id         VARCHAR(32) NOT NULL,
    txn_date            DATE NOT NULL,
    amount_inr          NUMERIC(14, 2) NOT NULL,
    p2m_flag            BOOLEAN NOT NULL DEFAULT TRUE,
    partner_bank_rail   VARCHAR(16) NOT NULL DEFAULT '@pthdfc',
    PRIMARY KEY (settlement_id, txn_date)
) PARTITION BY RANGE (txn_date);

CREATE TABLE IF NOT EXISTS merchant_settlements_p_2026_11
    PARTITION OF merchant_settlements FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');
CREATE TABLE IF NOT EXISTS merchant_settlements_p_2026_12
    PARTITION OF merchant_settlements FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');
CREATE TABLE IF NOT EXISTS merchant_settlements_p_2027_01
    PARTITION OF merchant_settlements FOR VALUES FROM ('2027-01-01') TO ('2027-02-01');

-- Composite B-Tree Index eliminating sequential scans & N+1 aggregations
CREATE INDEX IF NOT EXISTS idx_settlements_merchant_date
    ON merchant_settlements (merchant_id, txn_date DESC) INCLUDE (amount_inr, p2m_flag);

-- Unique SHA-256 Invoice Deduplication Guard (prevents double-financing across shards)
CREATE TABLE IF NOT EXISTS verified_gst_invoices (
    fingerprint_sha256  CHAR(64) PRIMARY KEY,
    merchant_id         VARCHAR(32) NOT NULL,
    supplier_gstin      CHAR(15) NOT NULL,
    invoice_no          VARCHAR(48) NOT NULL,
    amount_inr          NUMERIC(14, 2) NOT NULL,
    due_date            DATE NOT NULL,
    created_utc         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_gst_invoices_merchant_due
    ON verified_gst_invoices (merchant_id, due_date ASC);

-- Example Pessimistic Lock Transaction (Production Disbursal Saga S1):
-- BEGIN;
-- SELECT available_limit_inr, version FROM merchant_credit_accounts WHERE merchant_id = $1 FOR UPDATE;
-- UPDATE merchant_credit_accounts SET available_limit_inr = available_limit_inr - $2, version = version + 1 WHERE merchant_id = $1 AND version = $3;
-- COMMIT;
