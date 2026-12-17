# Galla v8 - edge-case and abuse test matrix

This matrix defines prototype acceptance behaviour. It does not claim that every listed production-grade security test has already been executed.

| Area | Scenario | Expected behaviour |
|---|---|---|
| Settlement import | Empty file | Reject with actionable error |
| Settlement import | Missing required column | Reject and list required fields |
| Settlement import | Invalid date or amount | Reject offending file; no partial merchant update |
| Settlement import | Negative/NaN/infinite value | Reject; reversals need typed events in a future adapter |
| Settlement import | Duplicate day rows | Aggregate same-day rows deterministically |
| Settlement import | Missing calendar date | Reject; do not assume missing day equals zero sales |
| Settlement import | Fewer than seven dates | Reject insufficient history |
| Opening cash | Missing | Withhold safe-to-spend and cash-gap conclusions |
| Opening cash | Negative or non-finite | Reject |
| Forecast | Less than 14/28 days of history | Mark cold-start/developing history and surface caveat |
| Forecast | Model bundle unavailable | Fail clearly or rebuild approved synthetic bundle; never fabricate a lender decision |
| Forecast | Out-of-range optional features | Reject input |
| Forecast | Demand-shock scenario | Apply to scenario only; preserve baseline |
| Receivables | OPEN invoice | Outstanding = amount minus paid amount |
| Receivables | PART_PAID invoice | Only unpaid remainder is shown |
| Receivables | PAID invoice | Excluded from recoverable amount |
| Receivables | DISPUTED invoice | Excluded from recoverable amount and flagged |
| Receivables | Duplicate buyer/invoice identity | Reject file with row details |
| Receivables | Invalid due date / amount / paid amount | Reject |
| Receivables | Future-dated invoice or overdue invoice | Preserve date facts; display due status consistently |
| Receivables | Re-upload same merchant ledger | Atomically replace current snapshot; no duplicate rows |
| Receivables | Another merchant requests ledger | Enforce merchant boundary |
| Scenario | Recovery exceeds open balance | Reject or cap as per API validation; never silently create cash |
| Scenario | Recovery day outside 1–14 | Reject |
| Scenario | Run what-if | Baseline, payment truth and ledger status remain unchanged |
| Reminder | No verified VPA/payment channel | Draft reminder only; do not invent URI or send message |
| Reminder | Message preview | Clearly state not sent |
| Actions | Duplicate idempotency key, same payload | Return same action |
| Actions | Same key, different payload | Conflict; do not overwrite |
| Actions | Stale expected version | Reject transition |
| Actions | Illegal status transition | Reject |
| Actions | Mark COMPLETED | Store operator assertion; do not mark invoice paid |
| PDF | Missing opening cash | PDF says cash gap not assessed and readiness incomplete |
| PDF | Export request | Real PDF generated with assumptions/source modes/limitations |
| Privacy | Consent revoked in future adapter | Stop further processing/sharing for that purpose; apply retention rules |
| Privacy | Unauthorised merchant/user | Deny access and log security event |
| Integration | Missing partner data permission | Adapter remains disabled |
| Integration | Duplicate/late settlement event | Idempotent ingestion and reconciliation required before production |
| Model risk | Low confidence / thin history | Show limitation; do not present a certain funding need |
| Model risk | Drift / poor calibration | Pause assisted recommendations and return to conservative manual review |
| Model risk | Model unavailable | Deterministic validation and manual workflow continue where safe |
| Abuse | Formula injection in CSV | Treat fields as data; neutralise on exports |
| Abuse | Oversized file | Enforce file/row limits |
| Abuse | Malformed PDF/image | Reject safely; no crash or partial state corruption |

## Release gate

Critical merchant isolation, opening-cash gating, ledger separation, scenario non-mutation and action versioning must pass. Any production partner integration requires independent security, privacy, legal and lender review. A green synthetic test suite is not evidence of real-world forecast accuracy.
