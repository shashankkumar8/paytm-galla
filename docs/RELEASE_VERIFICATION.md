# Release verification - v6.1.0 merchant experience package

## Checks completed in the packaging environment

| Check | Result | Scope |
|---|---|---|
| Python compile check | PASS | `python -m compileall -q app tests` |
| Backend automated suite | PASS - 58 tests | `python -m pytest -q` from `backend/` |
| Main merchant journey API smoke | PASS - 10/10 | Health v6.1, merchant list, cadence, collect-before-credit, autopilot three-case cycle, settlement simulation, fixture retrieval, invoice/cashflow analysis, sandbox supplier instruction and same-key idempotent replay |
| Governance and operations API smoke | PASS - 18/18 | System overview, DPDP and audit reads, signed disclosure, stress test, Hinglish bill parse, safe WhatsApp payload preview, signed webhook roundtrip, leader cron demo, race drill, N+1 benchmark, circuit/DLQ drill, saga compensation and SSE stream, plus core reads |
| WhatsApp safety | PASS | Safe preview returned `real_message_sent=false`; no Meta API request was made. Live send remains protected by service authentication and partner-attested opt-in |
| Compose/Kubernetes/CI YAML syntax | PASS - 7 files | Parsed with PyYAML |
| Secret scan | PASS | No private-key block or obvious live API token pattern found in source files |
| Frontend TS/TSX syntax transpilation | PASS - 11 files | All source files passed the globally installed TypeScript transpilation parser |
| Auxiliary frontend type check | PASS with local React declarations | Strict null checking and module/JSX resolution; this is not a substitute for the real `@types/react` production check |
| Frontend production build | NOT RUN | npm registry DNS resolution failed (`EAI_AGAIN`); dependencies were not available in this environment. Run `npm install` then `npm run build` in a networked development environment |
| Docker image build / Compose runtime | NOT RUN | Docker CLI/daemon unavailable in this environment |
| Kubernetes deployment | NOT RUN | `kubectl` unavailable; manifests were syntax-checked only |

## Important interpretation

Passing unit tests and API smoke checks do not prove production readiness. The test data is synthetic. No Paytm production API, Soundbox telemetry, Split Settlements rail, RBIH ULI endpoint, regulated lender, bank transfer, Meta live-send account or QStash account was connected during verification. The WhatsApp payload preview is deliberately non-delivering; the live send route requires configured service authentication, a recorded partner-attested opt-in receipt and Meta credentials.

The Docker Compose topology and Kubernetes manifests are included as implementation scaffolds and configuration references. The local Compose definition includes a frontend, Nginx gateway, two API nodes, a worker, PostgreSQL primary/physical standby and Redis, but it was not container-built or exercised here. A real deployment still requires container build/run verification, secret provisioning, production PostgreSQL/Redis operations, shared durable storage for remaining local demo stores, observability, load testing, penetration testing, disaster recovery and partner certification.

The browser code was syntax-checked and type-checked against temporary React declarations. All three sector merchant profiles (pharmacy, electronics and kirana) were also exercised through their distinct cadence and three-case autopilot flows. The safe WhatsApp template preview was verified to return `real_message_sent=false`. The actual Vite production bundle was not built. This release should be treated as a judge-ready local prototype source package, not a production-approved Paytm integration.
