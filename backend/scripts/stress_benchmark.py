"""Standalone 500-Request Single-Thread Hot-Path Benchmark (Zero State Pollution)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.backtest_engine import run_isolated_underwriting_benchmark


def main() -> None:
    bundle = joblib.load(ROOT / "models" / "galla_v3_bundle.joblib")
    uw = bundle["underwriter"]
    sample = bundle["meta_df"].iloc[0].to_dict()
    res = run_isolated_underwriting_benchmark(uw, sample, lambda: 0, total_requests=500)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
