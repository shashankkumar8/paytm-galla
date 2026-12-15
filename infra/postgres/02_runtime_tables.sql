-- Transactional runtime tables used by RuntimeStore (PostgreSQL primary).
CREATE TABLE IF NOT EXISTS galla_idempotency_records (
    idempotency_key VARCHAR(180) PRIMARY KEY,
    request_hash CHAR(64) NOT NULL,
    state VARCHAR(24) NOT NULL,
    response_json TEXT,
    created_at BIGINT NOT NULL,
    updated_at BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS galla_outbox_messages (
    message_id VARCHAR(48) PRIMARY KEY,
    topic VARCHAR(160) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(24) NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    available_at BIGINT NOT NULL,
    created_at BIGINT NOT NULL,
    updated_at BIGINT NOT NULL,
    last_error TEXT
);
CREATE INDEX IF NOT EXISTS ix_galla_outbox_status_available
    ON galla_outbox_messages (status, available_at, created_at);

CREATE TABLE IF NOT EXISTS galla_inbox_receipts (
    provider VARCHAR(48) NOT NULL,
    provider_event_id VARCHAR(200) NOT NULL,
    body_sha256 CHAR(64) NOT NULL,
    received_at BIGINT NOT NULL,
    PRIMARY KEY (provider, provider_event_id)
);

CREATE TABLE IF NOT EXISTS galla_loan_artifacts (
    loan_id VARCHAR(80) PRIMARY KEY,
    pdf_bytes TEXT NOT NULL,
    signed_bundle_json TEXT NOT NULL,
    created_at BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS galla_whatsapp_consents (
  phone_e164 VARCHAR(24) NOT NULL,
  purpose VARCHAR(80) NOT NULL,
  consent_reference VARCHAR(180) NOT NULL,
  active INTEGER NOT NULL,
  source VARCHAR(80) NOT NULL,
  updated_at BIGINT NOT NULL,
  PRIMARY KEY (phone_e164, purpose)
);
