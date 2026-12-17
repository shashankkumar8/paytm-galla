# Release Verification - Paytm Galla Autopilot v9.0.0 (Paytm Hackathon Final)

## Verified Metrics Snapshot (`backend/models/calibration_report.json`)

| Metric | Verified Value | Split / Guardrail |
| :--- | :--- | :--- |
| 14-Day Temporal Conformal Coverage | `80.35%` (vs `77.89%` raw) | `15,000` chronological out-of-time synthetic rows (`80.0%` target) |
| Cash-Flow Underwriting ROC-AUC | `0.8794` (`35%` GBDT / `65%` Linear) | Calibration-fold selected weights (`0.8243` GBDT / `0.8913` Linear on 450 synthetic stores) |
| KS-Statistic / Brier / ECE | `0.5921` / `0.1104` / `0.0449` | `150`-store synthetic out-of-sample test split |
| Baseline Portfolio Expected Loss | `2.04%` (down from `12.38%` unfiltered) | Strictly `< 5.0%` synthetic loss guardrail |

## Automated Checks & Build Status

| Check | Status | Scope |
| :--- | :--- | :--- |
| Python AST Syntax Verification | PASS (`30/30`) | All `.py` modules under `backend/app/`, `backend/scripts/`, `backend/tests/` |
| Pure-Python Automated Tests (Build Sandbox) | PASS (`120/120`) | `test_paytm_galla_v3.py` (54/58), `test_cashflow_v8.py` (9/11), `test_v7_apex_guards.py` (10/10), `test_v8_pipeline_and_fixes.py` (14/14), `test_v9_hackathon_final.py` (16/16), `test_v9_ground_truth.py` (17/17) |
| Full Local `pytest` Suite (SQLAlchemy / FastAPI / Fixtures) | RUN LOCALLY (`126` total) | Execute `.\verify_local.ps1` or `pytest -v` in `backend/` to verify the remaining 6 SQLAlchemy/pytest-fixture tests |
| Frontend Relative TS/TSX Imports & Hygiene | PASS (`0` issues) | Zero broken imports, zero unused imports, zero `console.log`, zero em dashes, zero purple gradients, zero auto-TTS |
| Frontend Production Build (`tsc && vite build`) | RUN LOCALLY | Execute `.\verify_local.ps1` or `npm run build` in `frontend/` (sandbox has no npm registry access) |
| FastAPI Route Surface | FROZEN (`69` routes) | REST + SSE + WebSocket + Prometheus `/metrics` + Kubernetes `/api/v1/ready` |

## Explicit Prototype Boundary

Passing automated tests does not certify production readiness. All merchant histories, GST invoice fixtures, tax/lien previews, and KFS PDF previews operate in `SYNTHETIC_SANDBOX_SIMULATION` mode (`real_funds_moved: false`, `real_message_sent: false`). Production rollout requires partner RE onboarding, Paytm-authorized settlement feeds, security/penetration testing, and legal review ahead of the May 13, 2027 DPDP substantive commencement date.
