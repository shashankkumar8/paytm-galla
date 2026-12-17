import React, { useEffect, useState } from "react";
import {
  checkDlgFacility,
  evalVersionedMdr,
  fetchPaytmImpactSim,
  runAntiCollusionTest,
  runFourTruthDemo,
} from "../lib/api";

type Dict = Record<string, any>;
const inr = (v: unknown) => `₹${Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

export const V7GuardrailsPanel: React.FC<{ merchantId: string }> = ({ merchantId }) => {
  const [dlgOut, setDlgOut] = useState<Dict | null>(null);
  const [truthOut, setTruthOut] = useState<Dict | null>(null);
  const [collusionOut, setCollusionOut] = useState<Dict | null>(null);
  const [mdrCur, setMdrCur] = useState<Dict | null>(null);
  const [mdrProp, setMdrProp] = useState<Dict | null>(null);

  // Interactive Paytm Adaptation Impact Simulator (assumption-labelled!)
  const [addressableStores, setAddressableStores] = useState(1000000);
  const [adoptionPct, setAdoptionPct] = useState(10);
  const [monthlyTurn, setMonthlyTurn] = useState(85000);
  const [dlgBpsSaved, setDlgBpsSaved] = useState(60);
  const [impact, setImpact] = useState<Dict | null>(null);

  useEffect(() => {
    Promise.all([
      checkDlgFacility("CLOSED_END_INVOICE_DRAWDOWN", 4.5),
      runFourTruthDemo(),
      runAntiCollusionTest(0, 190000),
      evalVersionedMdr(5000, "CURRENT_ZERO_MDR"),
      evalVersionedMdr(5000, "PROPOSED_SEP2026_0_4_PCT"),
      fetchPaytmImpactSim({
        addressable_stores: addressableStores,
        adoption_pct: adoptionPct,
        avg_monthly_invoice_draw_inr: monthlyTurn,
        partner_dist_take_rate_pct: 2.0,
        dlg_loss_reduction_bps: dlgBpsSaved,
      }),
    ])
      .then(([d, t, c, m1, m2, im]) => {
        setDlgOut(d);
        setTruthOut(t);
        setCollusionOut(c);
        setMdrCur(m1);
        setMdrProp(m2);
        setImpact(im);
      })
      .catch(() => {});
  }, [merchantId]);

  const recalcImpact = async (stores = addressableStores, pct = adoptionPct, turn = monthlyTurn, bps = dlgBpsSaved) => {
    setAddressableStores(stores);
    setAdoptionPct(pct);
    setMonthlyTurn(turn);
    setDlgBpsSaved(bps);
    setImpact(
      await fetchPaytmImpactSim({
        addressable_stores: stores,
        adoption_pct: pct,
        avg_monthly_invoice_draw_inr: turn,
        partner_dist_take_rate_pct: 2.0,
        dlg_loss_reduction_bps: bps,
      })
    );
  };

  return (
    <div className="space-y-5">
      {/* Visual Fintech Product Guard Cards */}
      <section className="g-card p-5 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">
              v8.0 Regulatory, Fraud &amp; Truth-Domain Guards
            </p>
            <h3 className="mt-1 text-lg font-extrabold text-[#173252]">
              Built-In Compliance &amp; Risk Controls (Interactive, Visual)
            </h3>
          </div>
          <span className="rounded-full bg-emerald-50 px-3 py-1 text-[9px] font-extrabold text-emerald-700 ring-1 ring-inset ring-emerald-200">
            DETERMINISTIC · 0 LLM
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          {/* Card 1: RBI Para 20(i) Revolving vs Closed-End DLG */}
          <div className="rounded-xl border border-slate-200 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <p className="text-xs font-extrabold text-[#173252]">RBI DLD 2025 Para 20(i) DLG</p>
              <span className={`rounded-full px-2 py-0.5 text-[9px] font-extrabold ${dlgOut?.compliant ? "bg-emerald-100 text-emerald-800" : "bg-rose-100 text-rose-800"}`}>
                {dlgOut?.compliant ? "ALLOWED" : "BLOCKED"}
              </span>
            </div>
            <p className="text-[11px] leading-4 text-slate-600">
              {dlgOut?.compliant
                ? "Discrete closed-end invoice drawdown within 5% frozen DLG cap & 120d SLA."
                : String((dlgOut?.violations || [])[0] || "Revolving credit DLG prohibited.")}
            </p>
            <div className="flex gap-2">
              <button type="button" onClick={async () => setDlgOut(await checkDlgFacility("REVOLVING_CREDIT_LINE", 5.0))} className="flex-1 rounded-lg bg-rose-50 px-2.5 py-1.5 text-[10px] font-bold text-rose-700 border border-rose-200">
                Revolving 5%
              </button>
              <button type="button" onClick={async () => setDlgOut(await checkDlgFacility("CLOSED_END_INVOICE_DRAWDOWN", 4.5))} className="flex-1 rounded-lg bg-emerald-50 px-2.5 py-1.5 text-[10px] font-bold text-emerald-800 border border-emerald-200">
                Closed-End 4.5%
              </button>
            </div>
          </div>

          {/* Card 2: 3-Signal Anti-Collusion Shell-GSTIN Shield */}
          <div className="rounded-xl border border-slate-200 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <p className="text-xs font-extrabold text-[#173252]">Shell-GSTIN Collusion Shield</p>
              <span className={`rounded-full px-2 py-0.5 text-[9px] font-extrabold ${collusionOut?.autopay_allowed ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-900"}`}>
                {collusionOut?.autopay_allowed ? "VERIFIED" : "KYB HOLD"}
              </span>
            </div>
            <p className="text-[11px] leading-4 text-slate-600">
              {String(collusionOut?.decision || "")}: ticket ratio {String(collusionOut?.historical_ticket_ratio || 0)}x · cadence established={String(collusionOut?.cadence_established)}.
            </p>
            <div className="flex gap-2">
              <button type="button" onClick={async () => setCollusionOut(await runAntiCollusionTest(0, 190000))} className="flex-1 rounded-lg bg-amber-50 px-2.5 py-1.5 text-[10px] font-bold text-amber-800 border border-amber-200">
                New Shell (0 txns)
              </button>
              <button type="button" onClick={async () => setCollusionOut(await runAntiCollusionTest(5, 168000))} className="flex-1 rounded-lg bg-emerald-50 px-2.5 py-1.5 text-[10px] font-bold text-emerald-800 border border-emerald-200">
                Repeat (5 txns)
              </button>
            </div>
          </div>

          {/* Card 3: Versioned NPCI UPI MDR (Honest Deferred Default) */}
          <div className="rounded-xl border border-slate-200 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <p className="text-xs font-extrabold text-[#173252]">Versioned UPI MDR (Rs.5,000)</p>
              <span className="rounded-full bg-sky-100 px-2 py-0.5 text-[9px] font-extrabold text-sky-800">
                NO SURCHARGE
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2 text-[10px]">
              <div className="rounded-lg bg-slate-50 p-2">
                <span className="block text-[8px] font-bold uppercase text-slate-500">Current (Deferred)</span>
                <b className="font-mono text-sm text-[#173252]">{inr(mdrCur?.mdr_inr)}</b>
              </div>
              <div className="rounded-lg bg-sky-50 p-2">
                <span className="block text-[8px] font-bold uppercase text-sky-700">If 0.4% Notified</span>
                <b className="font-mono text-sm text-sky-900">{inr(mdrProp?.mdr_inr)}</b>
              </div>
            </div>
            <p className="text-[10px] leading-4 text-slate-500">
              Oct 15 rollout deferred Oct 13, 2026; Galla ROI relies on supplier discounts, not MDR.
            </p>
          </div>
        </div>

        {/* Visual 4-Truth Reconciliation Table */}
        {truthOut && (
          <div className="rounded-xl border border-slate-200 overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-2 bg-slate-50 px-4 py-2.5 border-b border-slate-200">
              <p className="text-[11px] font-extrabold uppercase tracking-wider text-[#173252]">
                Four Separated Truth Domains (Silent Soundbox != Failed Payment)
              </p>
              <div className="flex gap-3 text-[10px] font-mono font-bold">
                <span className="text-emerald-700">Spendable UTR: {inr(truthOut.spendable_treasury_cash_inr)}</span>
                <span className="text-amber-700">Excluded Unsettled: {inr(truthOut.unsettled_excluded_from_credit_basis_inr)}</span>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="g-table">
                <thead>
                  <tr>
                    <th>Txn Ref</th>
                    <th>Amount</th>
                    <th>Payment Truth</th>
                    <th>Soundbox Ack</th>
                    <th>Settlement Truth</th>
                    <th>Spendable?</th>
                    <th>Guidance</th>
                  </tr>
                </thead>
                <tbody>
                  {((truthOut.rows || []) as Dict[]).map((r) => (
                    <tr key={String(r.txn_ref)}>
                      <td className="font-mono font-bold text-[#173252]">{String(r.txn_ref)}</td>
                      <td className="font-mono">{inr(r.amount_inr)}</td>
                      <td>
                        <span className={`rounded-full px-2 py-0.5 text-[9px] font-extrabold ${r.payment_truth === "SUCCESS" ? "bg-emerald-100 text-emerald-800" : "bg-rose-100 text-rose-800"}`}>
                          {String(r.payment_truth)}
                        </span>
                      </td>
                      <td>{r.device_soundbox_ack ? "ACK" : "SILENT"}</td>
                      <td className="font-mono">{String(r.settlement_truth)}</td>
                      <td className="font-bold">{r.spendable_today ? "YES" : "NO"}</td>
                      <td className="text-[10px]">{String(r.guidance).replace(/_/g, " ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>

      {/* Interactive Paytm Adaptation Rollout Economics Calculator (Explicit Assumptions!) */}
      {impact && (
        <section className="rounded-2xl bg-[#071d3d] p-5 text-white sm:p-6 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-200">
                Illustrative Adaptation Calculator · Assumptions Only (Replace With Paytm Pilot Telemetry)
              </p>
              <h3 className="mt-1 text-lg font-extrabold">
                How Paytm Compounds Capital-Light FS Distribution &amp; Protects DLG Margins
              </h3>
            </div>
            <span className="rounded-full bg-white/10 px-3 py-1 text-[9px] font-extrabold text-sky-100">
              ZERO NEW LICENCES
            </span>
          </div>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1.1fr_.9fr] items-center">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-[11px]">
              <label className="space-y-1">
                <span className="flex justify-between"><span>Eligible Stores</span><b>{(addressableStores / 1e5).toFixed(0)}L</b></span>
                <input type="range" min={200000} max={3800000} step={200000} value={addressableStores} onChange={(e) => recalcImpact(Number(e.target.value), adoptionPct, monthlyTurn, dlgBpsSaved)} className="w-full accent-cyan-300" />
              </label>
              <label className="space-y-1">
                <span className="flex justify-between"><span>Opt-In Adoption</span><b>{adoptionPct}%</b></span>
                <input type="range" min={2} max={20} step={1} value={adoptionPct} onChange={(e) => recalcImpact(addressableStores, Number(e.target.value), monthlyTurn, dlgBpsSaved)} className="w-full accent-cyan-300" />
              </label>
              <label className="space-y-1">
                <span className="flex justify-between"><span>Avg Monthly Draw</span><b>{inr(monthlyTurn)}</b></span>
                <input type="range" min={40000} max={180000} step={5000} value={monthlyTurn} onChange={(e) => recalcImpact(addressableStores, adoptionPct, Number(e.target.value), dlgBpsSaved)} className="w-full accent-cyan-300" />
              </label>
              <label className="space-y-1">
                <span className="flex justify-between"><span>Modeled DLG Saved</span><b>{dlgBpsSaved} bps</b></span>
                <input type="range" min={0} max={150} step={10} value={dlgBpsSaved} onChange={(e) => recalcImpact(addressableStores, adoptionPct, monthlyTurn, Number(e.target.value))} className="w-full accent-cyan-300" />
              </label>
            </div>
            <div className="grid grid-cols-2 gap-2.5 text-center">
              <div className="rounded-xl bg-white/10 p-3">
                <p className="text-[9px] uppercase text-sky-200">Active Stores</p>
                <p className="mt-1 font-mono text-lg font-extrabold">{(Number(impact.outputs.active_merchants) / 1e5).toFixed(2)}L</p>
              </div>
              <div className="rounded-xl bg-white/10 p-3">
                <p className="text-[9px] uppercase text-sky-200">Annual Invoice Flow</p>
                <p className="mt-1 font-mono text-lg font-extrabold">₹{Number(impact.outputs.annual_closed_end_invoice_throughput_cr).toLocaleString("en-IN")} Cr</p>
              </div>
              <div className="rounded-xl bg-white/10 p-3">
                <p className="text-[9px] uppercase text-sky-200">Modeled Dist. Take (2%)</p>
                <p className="mt-1 font-mono text-lg font-extrabold">₹{Number(impact.outputs.illustrative_annual_fs_distribution_revenue_cr).toLocaleString("en-IN")} Cr</p>
              </div>
              <div className="rounded-xl bg-emerald-500 p-3">
                <p className="text-[9px] uppercase text-emerald-50">DLG Margin Saved</p>
                <p className="mt-1 font-mono text-lg font-extrabold">₹{Number(impact.outputs.illustrative_annual_dlg_loss_savings_cr).toLocaleString("en-IN")} Cr</p>
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
};
