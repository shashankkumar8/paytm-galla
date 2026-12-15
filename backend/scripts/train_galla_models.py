"""Train & persist Paytm Galla v3.0 Quantile TCP Forecaster + Calibrated GBDT Underwriter."""
from __future__ import annotations

import json
import platform
import sys
import time
from pathlib import Path

import joblib
import sklearn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.cashflow_forecaster import TemporalConformalCashflowForecaster, generate_merchant_panel
from app.underwriting_optimizer import CashFlowUnderwriter


def train_and_save() -> dict:
    t0 = time.perf_counter()
    panel_df, meta_df = generate_merchant_panel(n_merchants=600, n_days=180, seed=42)

    forecaster = TemporalConformalCashflowForecaster(alpha=0.20)
    f_metrics = forecaster.fit_and_evaluate(panel_df)

    underwriter = CashFlowUnderwriter()
    u_metrics = underwriter.fit_and_evaluate(meta_df)

    models_dir = ROOT / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    bundle_path = models_dir / "galla_v3_bundle.joblib"
    joblib.dump(
        {
            "forecaster": forecaster,
            "underwriter": underwriter,
            "forecaster_metrics": f_metrics,
            "underwriter_metrics": u_metrics,
            "meta_df": meta_df,
            "demo_histories": {
                mid: panel_df[panel_df["merchant_id"] == mid].copy()
                for mid in ["M0000", "M0001", "M0002"]
            },
            "bundle_schema_version": 2,
            "runtime_versions": {
                "python": platform.python_version(),
                "scikit_learn": sklearn.__version__,
                "joblib": joblib.__version__,
            },
        },
        bundle_path,
        compress=3,
    )
    elapsed = round(time.perf_counter() - t0, 2)
    report = {
        "train_seconds": elapsed,
        "bundle_size_kb": round(bundle_path.stat().st_size / 1024.0, 1),
        "forecaster_metrics": f_metrics,
        "underwriter_metrics": u_metrics,
    }
    (models_dir / "calibration_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    train_and_save()
