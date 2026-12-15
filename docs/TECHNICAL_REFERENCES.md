# Technical and policy references

Reference snapshot reviewed for this prototype on **16 December 2026**. Re-check the latest versions and legal interpretation before implementation or a partner pilot.

## Paytm merchant context

- Paytm Q2 FY27 official results and KPI materials: https://ir.paytm.com/financial-results/ (see the relevant Q2 FY27 shareholder communication and KPI table). Public GMV and subscription-merchant counts are company-level context only; they do not establish the share of merchants who have borrowed or are eligible for Galla.

## RBI digital lending

- Reserve Bank of India, *Digital Lending Directions, 2025*: https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12848&Mode=0
- Cooling-off requirements, lender policy, KFS contents, direct-to-beneficiary disbursal, and the role of the regulated entity must be interpreted against the current Directions and subsequent RBI clarifications. The sample KFS included here is not a statutory KFS.

## UPI / NPCI

- NPCI's official UPI product and circular resources: https://www.npci.org.in/what-we-do/upi/product-overview
- The prototype uses MDR only as a configurable scenario input. Confirm the current circular, merchant category, ticket band and exemptions before quoting an MDR to a merchant. Do not encourage merchants to avoid compliant merchant QR acceptance.

## Meta WhatsApp Cloud API

- Meta Graph API changelog: https://developers.facebook.com/docs/graph-api/changelog/
- WhatsApp Cloud API documentation: https://developers.facebook.com/docs/whatsapp/cloud-api/
- This repository retains `v26.0` as the requested compatibility target. Meta's changelog lists a newer `v27.0` release as of this reference snapshot. Before live integration, confirm the supported version, deprecation schedule, template schema and permissions; configure `META_GRAPH_API_VERSION` accordingly.

## Upstash QStash

- Publishing messages: https://upstash.com/docs/qstash/api-reference/publish
- Signing keys and request verification: https://upstash.com/docs/qstash/howto/signature
- QStash signs delivered callbacks. The local helper that creates a signature-shaped test fixture is for unit tests only; production callbacks must use the actual provider signature header and configured current/next signing keys.

## Research context

- CADENCE paper, arXiv:2610.38084: https://arxiv.org/abs/2610.38084. This project uses a transparent recurrence/absence heuristic inspired by the problem framing; it does **not** implement the paper's model or claim its results.
- The prototype's cryptographic mandate is an Ed25519-signed demo policy payload. It is not a regulated payment authorization token and is not represented as being derived from an unrelated autonomous-agent commerce paper.
