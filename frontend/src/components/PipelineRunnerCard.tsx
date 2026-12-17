import React, { useState } from "react";
import { API_BASE, runUnifiedPipeline } from "../lib/api";

type Dict = Record<string, any>;
const inr = (v: unknown) => `₹${Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

interface Props {
  merchantId: string;
  openingCash: number;
  language: "hinglish" | "english";
}

export const PipelineRunnerCard: React.FC<Props> = ({ merchantId, openingCash, language }) => {
  const [res, setRes] = useState<Dict | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [facilityMode, setFacilityMode] = useState<"CLOSED_END_INVOICE_DRAWDOWN" | "REVOLVING_CREDIT_LINE">("CLOSED_END_INVOICE_DRAWDOWN");

  const run = async (mode = facilityMode) => {
    setBusy(true);
    setErr("");
    setFacilityMode(mode);
    try {
      const out = await runUnifiedPipeline({
        merchant_id: merchantId,
        opening_cash_inr: openingCash,
        facility_type: mode,
        requested_dlg_cover_pct: 4.5,
        mdr_policy_mode: "CURRENT_ZERO_MDR",
        language,
      });
      setRes(out);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Pipeline execution failed.");
    } finally {
      setBusy(false);
    }
  };

  const wf = res?.liquidity_waterfall as Dict | undefined;
  const stages = (res?.stages || []) as Dict[];
  const dec = res?.decision as Dict | undefined;

  return (
    <section className="g-card p-5 sm:p-6 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">
            End-to-End 8-Stage Treasury Pipeline (0 LLM Calls)
          </p>
          <h3 className="mt-1 text-lg font-extrabold text-[#173252]">
            {language === "hinglish" ? "Ek Click Mein Poori Audit-Ready Pipeline" : "One-Click Invoice-to-Ledger Execution Pipeline"}
          </h3>
          <p className="mt-1 text-xs text-slate-500">
            Separates 4 truth domains, runs CADENCE + 14-day conformal forecast + Collect-Before-Credit netting + 8-gate Anti-Collusion &amp; RBI Para 20(i) checks.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => run("CLOSED_END_INVOICE_DRAWDOWN")}
            className="rounded-xl bg-[#062B69] px-4 py-2.5 text-xs font-bold text-white hover:bg-[#0A3B87] disabled:opacity-50"
          >
            {busy && facilityMode === "CLOSED_END_INVOICE_DRAWDOWN" ? "Running 8 Stages..." : "Run Closed-End Pipeline"}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => run("REVOLVING_CREDIT_LINE")}
            className="rounded-xl bg-rose-50 px-3.5 py-2.5 text-xs font-bold text-rose-700 ring-1 ring-inset ring-rose-200 hover:bg-rose-100 disabled:opacity-50"
          >
            Test Revolving DLG Block
          </button>
        </div>
      </div>

      {err && <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800">{err}</div>}

      {res && wf && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-2.5 md:grid-cols-5">
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-[9px] font-bold uppercase text-slate-500">Gap Before Recovery</p>
              <p className="mt-1 font-mono text-base font-extrabold text-[#173252]">{inr(wf.gap_before_recovery_inr)}</p>
            </div>
            <div className="rounded-xl bg-amber-50 p-3">
              <p className="text-[9px] font-bold uppercase text-amber-800">Recoverable (0%)</p>
              <p className="mt-1 font-mono text-base font-extrabold text-amber-900">-{inr(wf.recoverable_buyer_cash_inr)}</p>
            </div>
            <div className="rounded-xl bg-sky-50 p-3">
              <p className="text-[9px] font-bold uppercase text-sky-800">Residual Gap</p>
              <p className="mt-1 font-mono text-base font-extrabold text-sky-900">{inr(wf.residual_gap_after_recovery_inr)}</p>
            </div>
            <div className="rounded-xl bg-emerald-50 p-3">
              <p className="text-[9px] font-bold uppercase text-emerald-800">Borrowing Avoided</p>
              <p className="mt-1 font-mono text-base font-extrabold text-emerald-800">{inr(wf.borrowing_avoided_inr)}</p>
            </div>
            <div className="rounded-xl bg-[#071d3d] p-3 text-white">
              <p className="text-[9px] font-bold uppercase text-sky-200">Total Pipeline Time</p>
              <p className="mt-1 font-mono text-base font-extrabold">{String(res.total_pipeline_ms)} ms</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {stages.map((st) => {
              const cls =
                st.status === "PASS" ? "border-emerald-200 bg-emerald-50/50" :
                st.status === "BLOCKED" ? "border-rose-200 bg-rose-50/60" :
                st.status === "ALERT" ? "border-amber-200 bg-amber-50/50" : "border-slate-200 bg-slate-50";
              const pill =
                st.status === "PASS" ? "bg-emerald-100 text-emerald-800" :
                st.status === "BLOCKED" ? "bg-rose-100 text-rose-800" :
                st.status === "ALERT" ? "bg-amber-100 text-amber-900" : "bg-slate-200 text-slate-700";
              return (
                <div key={String(st.id)} className={`rounded-xl border p-3 ${cls}`}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] font-extrabold text-slate-500">0{String(st.stage)} · {String(st.latency_ms)}ms</span>
                    <span className={`rounded-full px-2 py-0.5 text-[9px] font-extrabold ${pill}`}>{String(st.status)}</span>
                  </div>
                  <p className="mt-1.5 text-[11px] font-extrabold text-[#173252]">{String(st.id).replace(/_/g, " ")}</p>
                  <p className="mt-1 text-[10px] leading-4 text-slate-600">{String(st.summary)}</p>
                </div>
              );
            })}
          </div>

          {dec && (
            <div className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border p-3.5 text-xs ${
              dec.sandbox_decision_passed ? "border-emerald-300 bg-emerald-50 text-emerald-900" : "border-rose-300 bg-rose-50 text-rose-900"
            }`}>
              <div>
                <p className="font-mono font-extrabold">{String(dec.decision)}</p>
                <p className="mt-0.5 text-[11px]">{String(dec.reason)}</p>
              </div>
              {Boolean(dec.kfs_pdf_url) && (
                <a
                  href={`${API_BASE}${String(dec.kfs_pdf_url)}`}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded-xl bg-[#071d3d] px-3.5 py-2 text-[11px] font-bold text-white hover:bg-[#0c3163]"
                >
                  Download Signed KFS Preview PDF
                </a>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
};
