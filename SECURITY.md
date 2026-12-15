# Security policy and release boundaries

## Safe use

- Use synthetic fixtures only. Do not upload real customer statements, invoices, phone numbers, bank details, credentials or lender data to this demo.
- Keep `.env`, API tokens, Meta credentials, QStash signing keys, database URLs and Ed25519 private keys out of source control.
- In production mode the API requires a supplied signing key and integration/cron secrets. Use a secret manager or KMS/HSM; do not use local development fallback keys.
- Outbound WhatsApp is dry-run by default. A live send additionally requires integration-service authentication and an active, partner-attested collection-reminder consent receipt stored in the primary database. This prototype does not establish a consumer consent source by itself.
- Supplier disbursal remains sandbox-only. No real transfer, lender sanction or repayment sweep is performed.

## Before a pilot

Complete a threat model, privacy/data-flow review, SAST/DAST, dependency and container scanning, penetration test, API authorization review, key lifecycle plan, access logging, incident response, backup/restore test, DR exercise, fraud/AML assessment, model validation/fairness review and operational runbooks. Replace process-local demo stores with durable, shared, audited services and implement maker-checker approval where required.

## Reporting

For a security issue in a private or partner deployment, contact the deployment owner through its approved security reporting channel. Do not disclose vulnerabilities or secrets publicly.
