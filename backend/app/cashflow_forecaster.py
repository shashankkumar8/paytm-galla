"""
Probabilistic 14-Day Merchant Cash-Flow Cliff Forecaster:
  - Quantile Gradient Boosted Trees (P10, P50, P90) via HistGradientBoostingRegressor
  - Temporal Conformal Prediction (TCP, arXiv:2507.05470v1, Jul 2025) finite-sample calibration
  - 600-merchant x 180-day (108,000 merchant-day) chronological Soundbox/EDC settlement panel
  - Real Custom Merchant CSV Upload parser + Cold-Start (14-28 day thin-history) prior blending
"""
from __future__ import annotations

import io
import math
import hashlib
from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

SEGMENTS = [
    ("PHARMA_RETAIL", 18500.0, 0.22, 1.08),
    ("ELECTRONICS_DEALER", 42000.0, 0.34, 1.25),
    ("KIRANA_WHOLESALE", 26000.0, 0.20, 1.15),
    ("APPAREL_RETAIL", 21000.0, 0.31, 1.32),
]

SEGMENT_NAME_TO_IDX = {name: i for i, (name, _, _, _) in enumerate(SEGMENTS)}

FEATURE_COLS = [
    "lag_1", "lag_7", "roll_mean_7", "roll_std_7", "roll_mean_28",
    "dow_sin", "dow_cos", "is_weekend", "is_salary_week", "is_festival_week",
    "p2m_share", "avg_ticket_inr", "refund_rate", "seg_idx",
]


def pinball_loss(y_true: np.ndarray, y_pred: np.ndarray, q: float) -> float:
    err = y_true - y_pred
    return float(np.mean(np.maximum(q * err, (q - 1.0) * err)))


def generate_merchant_panel(
    n_merchants: int = 600, n_days: int = 180, seed: int = 42
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Chronological Indian Soundbox/EDC merchant settlement panel with non-linear risk regimes."""
    rng = np.random.default_rng(seed)
    start_day = date(2026, 6, 18)
    dates = [start_day + timedelta(days=i) for i in range(n_days)]
    dow = np.array([d.weekday() for d in dates])
    dom = np.array([d.day for d in dates])
    is_weekend = (dow >= 5).astype(float)
    is_salary = (dom <= 7).astype(float)
    is_festival = np.array([1.0 if (115 <= i <= 145) else 0.0 for i in range(n_days)])

    meta_rows: list[dict[str, Any]] = []
    panel_chunks: list[pd.DataFrame] = []

    for m_id in range(n_merchants):
        seg_idx = m_id % len(SEGMENTS)
        seg_name, base_rev, base_vol, wknd_mult = SEGMENTS[seg_idx]
        scale = float(rng.lognormal(mean=0.0, sigma=0.35))
        daily_base = base_rev * scale
        trend_slope = float(rng.normal(0.0005, 0.0019))
        p2m_share = float(np.clip(rng.beta(5.0, 2.5), 0.25, 0.96))
        avg_ticket = float(np.clip(rng.lognormal(math.log(680.0 if seg_idx != 1 else 3400.0), 0.45), 120.0, 12000.0))
        refund_rate = float(np.clip(rng.beta(1.5, 45.0), 0.002, 0.14))
        tenure_months = int(rng.integers(4, 54))
        active_days_ratio = float(np.clip(rng.beta(14.0, 1.8), 0.60, 0.99))

        t_idx = np.arange(n_days, dtype=float)
        mult = (
            (1.0 + trend_slope * t_idx)
            * np.where(is_weekend > 0, wknd_mult, 0.95)
            * np.where(is_salary > 0, 1.14, 0.98)
            * np.where(is_festival > 0, 1.24, 1.00)
        )
        noise = rng.lognormal(mean=-0.5 * (base_vol ** 2), sigma=base_vol, size=n_days)
        shock_mask = rng.random(n_days) < 0.04
        shocks = np.where(shock_mask, rng.uniform(0.18, 0.42, size=n_days), 1.0)
        sales = np.maximum(250.0, daily_base * mult * noise * shocks)

        vol_cv = float(np.std(sales[-60:]) / max(np.mean(sales[-60:]), 1.0))
        recent_slope = float((np.mean(sales[-30:]) - np.mean(sales[-90:-30])) / max(np.mean(sales[-90:-30]), 1.0))

        # Include realistic non-linear interaction (high volatility + negative trend compounds risk!)
        interaction = 14.0 * max(0.0, vol_cv - 0.36) * max(0.0, -recent_slope)
        logit_pd = (
            -3.05
            + 12.5 * (vol_cv - 0.34)
            - 11.0 * recent_slope
            + 38.0 * (refund_rate - 0.032)
            - 4.8 * (p2m_share - 0.66)
            - 0.095 * (tenure_months - 24.0)
            + 13.5 * (0.88 - active_days_ratio)
            + interaction
        )
        true_pd = 1.0 / (1.0 + math.exp(-max(-15.0, min(15.0, logit_pd))))
        defaulted_90d = int(rng.random() < true_pd)

        meta_rows.append({
            "merchant_id": f"M{m_id:04d}",
            "segment": seg_name,
            "seg_idx": seg_idx,
            "tenure_months": tenure_months,
            "p2m_share": round(p2m_share, 4),
            "avg_ticket_inr": round(avg_ticket, 2),
            "refund_rate": round(refund_rate, 4),
            "active_days_ratio": round(active_days_ratio, 4),
            "daily_mean_60d": round(float(np.mean(sales[-60:])), 2),
            "daily_std_60d": round(float(np.std(sales[-60:])), 2),
            "vol_cv_60d": round(vol_cv, 4),
            "weekday_floor_p10": round(float(np.percentile(sales[-60:], 10)), 2),
            "trend_30v60": round(recent_slope, 4),
            "history_days": n_days,
            "cold_start_mode": False,
            "true_pd": round(true_pd, 4),
            "defaulted_90d": defaulted_90d,
        })

        s = pd.Series(sales)
        df_m = pd.DataFrame({
            "merchant_id": f"M{m_id:04d}",
            "day_idx": np.arange(n_days),
            "txn_date": [d.isoformat() for d in dates],
            "settlement_inr": np.round(sales, 2),
            "lag_1": s.shift(1),
            "lag_7": s.shift(7),
            "roll_mean_7": s.shift(1).rolling(7).mean(),
            "roll_std_7": s.shift(1).rolling(7).std(),
            "roll_mean_28": s.shift(1).rolling(28).mean(),
            "dow_sin": np.sin(2.0 * np.pi * dow / 7.0),
            "dow_cos": np.cos(2.0 * np.pi * dow / 7.0),
            "is_weekend": is_weekend,
            "is_salary_week": is_salary,
            "is_festival_week": is_festival,
            "p2m_share": p2m_share,
            "avg_ticket_inr": avg_ticket,
            "refund_rate": refund_rate,
            "seg_idx": float(seg_idx),
        })
        panel_chunks.append(df_m.iloc[28:].reset_index(drop=True))

    return pd.concat(panel_chunks, ignore_index=True), pd.DataFrame(meta_rows)


def parse_uploaded_merchant_csv(
    csv_bytes: bytes,
    *,
    shop_name: str,
    segment: str = "KIRANA_WHOLESALE",
    tenure_months: int = 12,
    opening_cash_inr: float | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Ingest ANY real custom merchant settlement CSV (requires txn_date, settlement_inr).
    Automatically handles Cold-Start merchants (<28 days history) with conservative priors!
    """
    if not isinstance(csv_bytes, (bytes, bytearray)) or not csv_bytes:
        raise ValueError("CSV is empty.")
    if len(csv_bytes) > 5 * 1024 * 1024:
        raise ValueError("CSV exceeds the 5 MB prototype upload limit.")
    try:
        df = pd.read_csv(io.BytesIO(csv_bytes))
    except Exception as exc:
        raise ValueError("CSV could not be read. Export it as UTF-8 CSV and retry.") from exc
    required = {"txn_date", "settlement_inr"}
    if not required.issubset(set(df.columns)):
        raise ValueError(f"CSV must include columns {sorted(required)}. Found: {sorted(df.columns)}")
    if len(df) > 3660:
        raise ValueError("CSV contains more than 3,660 rows. Upload a maximum of ten years of daily data.")

    df = df.copy()
    parsed_dates = pd.to_datetime(df["txn_date"], errors="coerce")
    parsed_amounts = pd.to_numeric(df["settlement_inr"], errors="coerce")
    invalid_rows = int((parsed_dates.isna() | parsed_amounts.isna()).sum())
    if invalid_rows:
        raise ValueError(f"CSV has {invalid_rows} row(s) with invalid dates or settlement amounts. Correct them and upload again.")
    if not np.isfinite(parsed_amounts.to_numpy(dtype=np.float64)).all():
        raise ValueError("Settlement amounts must be finite numeric values.")
    if bool((parsed_amounts < 0).any()):
        raise ValueError("Negative settlement values are not accepted. Upload reversals/refunds in separate, typed event data.")

    df["txn_date"] = parsed_dates.dt.strftime("%Y-%m-%d")
    df["settlement_inr"] = parsed_amounts.astype(float)
    # Multiple rows on the same day are consolidated; daily gaps are not silently
    # imputed as zero because a missing export day is not proof of zero sales.
    aggregations: dict[str, str] = {"settlement_inr": "sum"}
    for optional in ("p2m_share", "avg_ticket_inr", "refund_rate"):
        if optional in df.columns:
            aggregations[optional] = "last"
    df = df.groupby("txn_date", as_index=False).agg(aggregations).sort_values("txn_date").reset_index(drop=True)
    if len(df) < 7:
        raise ValueError("Merchant CSV must contain at least 7 distinct daily settlement dates.")
    first_date = date.fromisoformat(str(df["txn_date"].iloc[0]))
    last_date = date.fromisoformat(str(df["txn_date"].iloc[-1]))
    span_days = (last_date - first_date).days + 1
    if span_days != len(df):
        raise ValueError("Daily history has missing calendar dates. Fill missing dates from the source export; Galla will not assume a missing day means zero sales.")

    if segment not in SEGMENT_NAME_TO_IDX:
        raise ValueError(f"Unsupported merchant segment '{segment}'. Choose one of: {', '.join(SEGMENT_NAME_TO_IDX)}")
    seg = segment
    seg_idx = SEGMENT_NAME_TO_IDX[seg]
    p2m_share = float(df["p2m_share"].iloc[-1]) if "p2m_share" in df.columns else 0.74
    avg_ticket = float(df["avg_ticket_inr"].iloc[-1]) if "avg_ticket_inr" in df.columns else 1250.0
    refund_rate = float(df["refund_rate"].iloc[-1]) if "refund_rate" in df.columns else 0.022
    if not (0.0 <= p2m_share <= 1.0 and avg_ticket > 0.0 and 0.0 <= refund_rate <= 1.0):
        raise ValueError("Optional p2m_share, avg_ticket_inr or refund_rate values are outside their valid ranges.")
    if opening_cash_inr is not None and (not math.isfinite(float(opening_cash_inr)) or float(opening_cash_inr) < 0):
        raise ValueError("opening_cash_inr must be a finite non-negative balance entered by the merchant.")

    df["p2m_share"] = p2m_share
    df["avg_ticket_inr"] = avg_ticket
    df["refund_rate"] = refund_rate
    df["seg_idx"] = float(seg_idx)

    sales = df["settlement_inr"].to_numpy(dtype=np.float64)
    n_days = span_days
    cold_start = n_days < 28

    window = sales[-60:] if n_days >= 60 else sales
    mean_60 = float(np.mean(window))
    std_60 = float(np.std(window))
    vol_cv = std_60 / max(mean_60, 1.0)
    p10_floor = float(np.percentile(window, 10))
    if n_days >= 60:
        trend = float((np.mean(sales[-30:]) - np.mean(sales[-60:-30])) / max(np.mean(sales[-60:-30]), 1.0))
    elif n_days >= 14:
        half = n_days // 2
        trend = float((np.mean(sales[half:]) - np.mean(sales[:half])) / max(np.mean(sales[:half]), 1.0))
    else:
        trend = 0.0

    # Active days ratio based on calendar span
    span_days = max(1, (date.fromisoformat(df["txn_date"].iloc[-1]) - date.fromisoformat(df["txn_date"].iloc[0])).days + 1)
    active_ratio = min(0.99, max(0.55, float(np.sum(sales > 200.0)) / span_days))

    meta = {
        "merchant_id": "CUSTOM_" + hashlib.sha256((shop_name.strip().casefold() + "|" + df.to_csv(index=False)).encode("utf-8")).hexdigest()[:12].upper(),
        "shop_name": shop_name.strip()[:100] or "Custom Uploaded Store",
        "city": "Live Uploaded CSV",
        "segment": seg,
        "seg_idx": seg_idx,
        "tenure_months": max(1, int(tenure_months)),
        "p2m_share": round(p2m_share, 4),
        "avg_ticket_inr": round(avg_ticket, 2),
        "refund_rate": round(refund_rate, 4),
        "active_days_ratio": round(active_ratio, 4),
        "daily_mean_60d": round(mean_60, 2),
        "daily_std_60d": round(std_60, 2),
        "vol_cv_60d": round(vol_cv, 4),
        "weekday_floor_p10": round(p10_floor, 2),
        "trend_30v60": round(trend, 4),
        "history_days": n_days,
        "cold_start_mode": cold_start,
        "opening_cash": round(float(opening_cash_inr or 0.0), 2),
        "opening_cash_provided": opening_cash_inr is not None,
        "opening_cash_note": "Merchant-entered opening cash; verify it against the current bank/settlement balance before taking action." if opening_cash_inr is not None else "Opening cash was not present in the settlement CSV. Enter a verified available balance before using safe-to-spend guidance.",
    }
    return df, meta


class TemporalConformalCashflowForecaster:
    """Quantile GBDT (P10/P50/P90) + Temporal Conformal Prediction (TCP) calibration."""

    def __init__(self, alpha: float = 0.20) -> None:
        self.alpha = alpha
        self.models: dict[str, HistGradientBoostingRegressor] = {}
        self.c_low = 0.0
        self.c_high = 0.0
        self.metrics: dict[str, Any] = {}

    def fit_and_evaluate(self, panel_df: pd.DataFrame) -> dict[str, Any]:
        train_df = panel_df[panel_df["day_idx"] < 130]
        calib_df = panel_df[(panel_df["day_idx"] >= 130) & (panel_df["day_idx"] < 155)]
        test_df = panel_df[panel_df["day_idx"] >= 155]

        X_tr = train_df[FEATURE_COLS].to_numpy(dtype=np.float64)
        y_tr = (train_df["settlement_inr"] / np.maximum(train_df["roll_mean_28"], 1.0)).to_numpy(dtype=np.float64)

        X_cal = calib_df[FEATURE_COLS].to_numpy(dtype=np.float64)
        y_cal_ratio = (calib_df["settlement_inr"] / np.maximum(calib_df["roll_mean_28"], 1.0)).to_numpy(dtype=np.float64)

        X_te = test_df[FEATURE_COLS].to_numpy(dtype=np.float64)
        y_te_inr = test_df["settlement_inr"].to_numpy(dtype=np.float64)
        base_te = np.maximum(test_df["roll_mean_28"].to_numpy(dtype=np.float64), 1.0)

        for name, q in [("p10", 0.10), ("p50", 0.50), ("p90", 0.90)]:
            reg = HistGradientBoostingRegressor(
                loss="quantile", quantile=q, max_iter=120, max_depth=6, learning_rate=0.07, random_state=42
            )
            reg.fit(X_tr, y_tr)
            self.models[name] = reg

        q10_cal = self.models["p10"].predict(X_cal)
        q90_cal = self.models["p90"].predict(X_cal)
        self.c_low = float(np.quantile(q10_cal - y_cal_ratio, 1.0 - self.alpha / 2.0))
        self.c_high = float(np.quantile(y_cal_ratio - q90_cal, 1.0 - self.alpha / 2.0))

        raw_p10 = self.models["p10"].predict(X_te)
        raw_p50 = self.models["p50"].predict(X_te)
        raw_p90 = self.models["p90"].predict(X_te)

        cal_p10_inr = np.maximum(0.0, (raw_p10 - self.c_low) * base_te)
        cal_p50_inr = np.maximum(0.0, raw_p50 * base_te)
        cal_p90_inr = np.maximum(cal_p50_inr, (raw_p90 + self.c_high) * base_te)

        raw_cov = float(np.mean((y_te_inr >= raw_p10 * base_te) & (y_te_inr <= raw_p90 * base_te)))
        tcp_cov = float(np.mean((y_te_inr >= cal_p10_inr) & (y_te_inr <= cal_p90_inr)))

        self.metrics = {
            "total_panel_rows": int(len(panel_df)),
            "train_rows": int(len(train_df)),
            "calib_rows": int(len(calib_df)),
            "test_rows": int(len(test_df)),
            "target_coverage": round(1.0 - self.alpha, 3),
            "raw_quantile_coverage": round(raw_cov, 4),
            "tcp_calibrated_coverage": round(tcp_cov, 4),
            "pinball_loss_p10_inr": round(pinball_loss(y_te_inr, cal_p10_inr, 0.10), 2),
            "pinball_loss_p50_inr": round(pinball_loss(y_te_inr, cal_p50_inr, 0.50), 2),
            "pinball_loss_p90_inr": round(pinball_loss(y_te_inr, cal_p90_inr, 0.90), 2),
            "tcp_c_low_ratio": round(self.c_low, 4),
            "tcp_c_high_ratio": round(self.c_high, 4),
        }
        return self.metrics

    def forecast_14_days_and_cliff(
        self,
        history_df: pd.DataFrame,
        opening_cash_inr: float,
        scheduled_invoices: list[dict[str, Any]],
        demand_shock_pct: float = 0.0,
        minimum_cash_buffer_inr: float = 0.0,
    ) -> dict[str, Any]:
        """Supports single or multi-invoice stacking + cold-start conservatism.

        The minimum cash buffer is a merchant-configured planning input, not a
        regulatory threshold or lender affordability determination.
        """
        if not math.isfinite(float(opening_cash_inr)) or float(opening_cash_inr) < 0:
            raise ValueError("opening_cash_inr must be a finite non-negative value")
        if not math.isfinite(float(minimum_cash_buffer_inr)) or float(minimum_cash_buffer_inr) < 0:
            raise ValueError("minimum_cash_buffer_inr must be a finite non-negative value")
        if not math.isfinite(float(demand_shock_pct)) or not (-80.0 <= float(demand_shock_pct) <= 100.0):
            raise ValueError("demand_shock_pct must be between -80 and 100")
        if history_df.empty or "txn_date" not in history_df or "settlement_inr" not in history_df:
            raise ValueError("history_df must contain non-empty txn_date and settlement_inr columns")
        df = history_df.sort_values("txn_date").reset_index(drop=True)
        hist = df["settlement_inr"].to_numpy(dtype=np.float64).tolist()
        cold_start = len(hist) < 28
        last_date = date.fromisoformat(str(df["txn_date"].iloc[-1]))
        p2m_share = float(df["p2m_share"].iloc[-1]) if "p2m_share" in df else 0.72
        avg_ticket = float(df["avg_ticket_inr"].iloc[-1]) if "avg_ticket_inr" in df else 1200.0
        refund_rate = float(df["refund_rate"].iloc[-1]) if "refund_rate" in df else 0.02
        seg_idx = float(df["seg_idx"].iloc[-1]) if "seg_idx" in df else 0.0

        inv_by_day: dict[str, float] = {}
        for inv in scheduled_invoices:
            due = inv.get("due_date")
            if due:
                amount = float(inv.get("amount_inr", 0.0))
                if not math.isfinite(amount) or amount < 0:
                    raise ValueError("scheduled invoice amounts must be finite and non-negative")
                try:
                    date.fromisoformat(str(due))
                except ValueError as exc:
                    raise ValueError(f"Invalid scheduled invoice due_date: {due}") from exc
                inv_by_day[str(due)] = inv_by_day.get(str(due), 0.0) + amount

        # Cold-start merchants get an additional 10% conservative P10 haircut until 28 days accumulate
        cold_haircut = 0.90 if cold_start else 1.00
        shock_mult = max(0.35, 1.0 + demand_shock_pct / 100.0)

        forecast_days: list[dict[str, Any]] = []
        cum_p10_balance = float(opening_cash_inr)
        cum_p50_balance = float(opening_cash_inr)
        initial_shortfall = max(0.0, float(minimum_cash_buffer_inr) - float(opening_cash_inr))
        max_shortfall_inr = initial_shortfall
        cliff_date: str | None = "TODAY" if initial_shortfall > 0.0 else None
        minimum_p10_balance_inr = float(opening_cash_inr)

        for step in range(1, 15):
            fdate = last_date + timedelta(days=step)
            f_iso = fdate.isoformat()
            dow = fdate.weekday()
            lag_1 = hist[-1]
            lag_7 = hist[-7] if len(hist) >= 7 else hist[-1]
            rm7 = float(np.mean(hist[-7:]))
            rs7 = float(np.std(hist[-7:]))
            rm28 = float(np.mean(hist[-28:]))

            x = np.array([[
                lag_1, lag_7, rm7, rs7, rm28,
                math.sin(2.0 * math.pi * dow / 7.0),
                math.cos(2.0 * math.pi * dow / 7.0),
                1.0 if dow >= 5 else 0.0,
                1.0 if fdate.day <= 7 else 0.0,
                0.0,
                p2m_share, avg_ticket, refund_rate, seg_idx,
            ]], dtype=np.float64)

            p10 = max(0.0, (float(self.models["p10"].predict(x)[0]) - self.c_low) * rm28 * shock_mult * cold_haircut)
            p50 = max(p10, float(self.models["p50"].predict(x)[0]) * rm28 * shock_mult)
            p90 = max(p50, (float(self.models["p90"].predict(x)[0]) + self.c_high) * rm28 * shock_mult)

            due_outflow = inv_by_day.get(f_iso, 0.0)
            cum_p10_balance = cum_p10_balance + p10 - due_outflow
            cum_p50_balance = cum_p50_balance + p50 - due_outflow
            # P90 is displayed as an upside planning path only; it is never spendable cash.
            cum_p90_balance = (cum_p90_balance if step > 1 else float(opening_cash_inr)) + p90 - due_outflow
            minimum_p10_balance_inr = min(minimum_p10_balance_inr, cum_p10_balance)

            shortfall = max(0.0, float(minimum_cash_buffer_inr) - cum_p10_balance)
            if shortfall > 0.0:
                max_shortfall_inr = max(max_shortfall_inr, shortfall)
                if cliff_date is None:
                    cliff_date = f_iso

            hist.append(p50)
            forecast_days.append({
                "date": f_iso,
                "day_offset": step,
                "p10_inflow_inr": round(p10, 2),
                "p50_inflow_inr": round(p50, 2),
                "p90_inflow_inr": round(p90, 2),
                "payable_due_inr": round(due_outflow, 2),
                "projected_p10_balance_inr": round(cum_p10_balance, 2),
                "projected_p50_balance_inr": round(cum_p50_balance, 2),
                "projected_p90_balance_inr": round(cum_p90_balance, 2),
            })

        min_7d_balance = min(d["projected_p10_balance_inr"] for d in forecast_days[:7])
        safe_to_spend_today = round(max(0.0, min(opening_cash_inr, min_7d_balance) - float(minimum_cash_buffer_inr)), 2)

        return {
            "opening_cash_inr": round(opening_cash_inr, 2),
            "minimum_cash_buffer_inr": round(float(minimum_cash_buffer_inr), 2),
            "minimum_p10_balance_inr": round(minimum_p10_balance_inr, 2),
            "demand_shock_pct": demand_shock_pct,
            "cold_start_conservatism_applied": cold_start,
            "stacked_invoice_count": len(scheduled_invoices),
            "total_scheduled_payables_inr": round(sum(float(i.get("amount_inr", 0.0)) for i in scheduled_invoices), 2),
            "cliff_detected": max_shortfall_inr > 0.0,
            "cliff_date": cliff_date,
            "working_capital_gap_inr": round(max_shortfall_inr, 2),
            "safe_to_spend_today_inr": safe_to_spend_today,
            "status_band": "RED_CLIFF" if max_shortfall_inr > 0 else ("AMBER_TIGHT" if safe_to_spend_today < 15000 else "GREEN_HEALTHY"),
            "forecast_14d": forecast_days,
        }
