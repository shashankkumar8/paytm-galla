import React, { useEffect, useState } from "react";
import { checkNpciPurpose, fetchMdrArbitrage, fetchUliPacket, simulateSplitSettlement } from "../lib/api";

interface Props { merchantId: string; }
type Dict = Record<string, any>;
const inr = (v: unknown) => `₹${Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

export const SplitSettlementAndMdrPanel: React.FC<Props> = ({ merchantId }) => {
  const [dailyInflow, setDailyInflow] = useState(24000);
  const [flexSweep, setFlexSweep] = useState(8);
  const [partnerBank, setPartnerBank] = useState("HDFC");
  const [splitRes, setSplitRes] = useState<Dict | null>(null);
  const [monthlyP2mGmv, setMonthlyP2mGmv] = useState(350000);
  const [mdrRes, setMdrRes] = useState<Dict | null>(null);
  const [selectedMcc, setSelectedMcc] = useState("5122");
  const [purposeRes, setPurposeRes] = useState<Dict | null>(null);
  const [uliPacket, setUliPacket] = useState<Dict | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const runSplit = async (inflow = dailyInflow, sweep = flexSweep, bank = partnerBank) => {
    setBusy(true); setError("");
    try {
      const result = await simulateSplitSettlement({ merchant_id: merchantId, daily_customer_inflow_inr: inflow, active_loan_outstanding_inr: 64000, flex_sweep_pct: sweep, partner_bank: bank });
      setSplitRes(result);
    } catch (e) { setError(e instanceof Error ? e.message : "Settlement simulation failed."); }
    finally { setBusy(false); }
  };

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const [sp, mdr, purpose, uli] = await Promise.all([
          simulateSplitSettlement({ merchant_id: merchantId, daily_customer_inflow_inr: dailyInflow, active_loan_outstanding_inr: 64000, flex_sweep_pct: flexSweep, partner_bank: partnerBank }),
          fetchMdrArbitrage(merchantId, monthlyP2mGmv),
          checkNpciPurpose(selectedMcc, true),
          fetchUliPacket(merchantId, 64000),
        ]);
        if (!alive) return;
        setSplitRes(sp); setMdrRes(mdr); setPurposeRes(purpose); setUliPacket(uli);
      } catch (e) { if (alive) setError(e instanceof Error ? e.message : "Could not load settlement simulations."); }
    };
    load();
    return () => { alive = false; };
  }, [merchantId]);

  const splits = (splitRes?.splits || []) as Dict[];

  return <div className="space-y-5">
    {error && <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">{error}</div>}
    <section className="g-card overflow-hidden">
      <div className="border-b border-slate-100 px-5 py-4 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Settlement integration design</p><h3 className="mt-1 text-base font-extrabold text-[#173252]">Model how collections could be allocated</h3><p className="mt-1 max-w-3xl text-[11px] leading-5 text-slate-500">This lab uses a local policy simulator. It does not call Paytm Split Settlement or change any merchant settlement instruction.</p></div>
          <span className="rounded-full bg-amber-50 px-3 py-1.5 text-[9px] font-extrabold tracking-wider text-amber-800 ring-1 ring-inset ring-amber-200">SANDBOX ONLY</span>
        </div>
      </div>
      <div className="grid grid-cols-1 gap-5 p-5 lg:grid-cols-[1fr_360px] lg:p-6">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-3"><label className="text-xs font-bold text-[#1a3659]" htmlFor="daily-inflow">Illustrative daily customer collections</label><strong className="text-lg font-extrabold text-[#173252]">{inr(dailyInflow)}</strong></div>
          <input id="daily-inflow" type="range" min={1500} max={45000} step={500} value={dailyInflow} onChange={(e) => setDailyInflow(Number(e.target.value))} className="mt-4 w-full accent-sky-600"/>
          <div className="mt-1 flex justify-between text-[9px] text-slate-400"><span>₹1,500 slow day</span><span>₹45,000 strong day</span></div>
          <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div><label htmlFor="flex-sweep" className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">Hypothetical reserve rate</label><div className="mt-2 flex items-center gap-3"><input id="flex-sweep" type="range" min={0} max={15} step={1} value={flexSweep} onChange={(e) => setFlexSweep(Number(e.target.value))} className="w-full accent-sky-600"/><b className="w-10 text-right text-sm text-[#173252]">{flexSweep}%</b></div></div>
            <div><label htmlFor="partner-bank" className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">Illustrative destination</label><select id="partner-bank" value={partnerBank} onChange={(e) => setPartnerBank(e.target.value)} className="mt-2 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-[#173252]"><option>HDFC</option><option>AXIS</option><option>SBI</option><option>YES</option></select></div>
          </div>
          <div className="mt-5 flex flex-wrap gap-2"><button onClick={() => { setDailyInflow(3200); runSplit(3200); }} className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[10px] font-bold text-amber-800">Use slow-day scenario · ₹3,200</button><button onClick={() => { setDailyInflow(28500); runSplit(28500); }} className="rounded-lg border border-sky-200 bg-sky-50 px-3 py-2 text-[10px] font-bold text-sky-800">Use strong-day scenario · ₹28,500</button><button onClick={() => runSplit()} disabled={busy} className="rounded-lg bg-[#062B69] px-4 py-2 text-[10px] font-bold text-white disabled:opacity-50">{busy ? "Calculating…" : "Run allocation simulation"}</button></div>
        </div>
        <div className="rounded-xl bg-[#F5F8FC] p-4">
          <p className="text-[10px] font-extrabold uppercase tracking-[.14em] text-slate-500">Simulation result</p>
          {splitRes ? <>
            <div className="mt-3 flex items-center justify-between"><span className="text-[11px] text-slate-500">Available for merchant</span><b className="text-base text-[#173252]">{inr(splits[0]?.amount_inr)}</b></div>
            <div className="mt-3 flex items-center justify-between"><span className="text-[11px] text-slate-500">Illustrative reserve</span><b className="text-sm text-[#173252]">{inr(splits[1]?.amount_inr)}</b></div>
            <div className={`mt-4 rounded-xl p-3 ${splitRes.slow_day_shield_triggered ? "bg-emerald-50 text-emerald-800" : "bg-white text-slate-700"}`}><p className="text-[10px] font-extrabold uppercase tracking-wider">{splitRes.slow_day_shield_triggered ? "Slow-day guard engaged" : "Normal simulation state"}</p><p className="mt-1 text-[11px] leading-5">{splitRes.slow_day_shield_triggered ? "The demo policy sets the reserve to zero for this modeled low-inflow day." : `The model applies a ${flexSweep}% illustrative reserve to the selected inflow.`}</p><p className="mt-2 text-[10px] font-semibold">Penalty modeled: {inr(splitRes.bounce_penalty_inr)} · Rail connected: No</p></div>
          </> : <p className="mt-4 text-xs text-slate-500">Run the simulation to see how the proposed policy behaves.</p>}
        </div>
      </div>
    </section>

    <section className="g-card p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Paytm product-fit boundary</p><h3 className="mt-1 text-base font-extrabold text-[#173252]">Use Split Settlement for allocation and reconciliation-not as an assumed loan-sweep API</h3></div><span className="rounded-full bg-emerald-50 px-3 py-1.5 text-[9px] font-extrabold tracking-wider text-emerald-700 ring-1 ring-inset ring-emerald-200">DOCUMENTED CAPABILITY</span></div>
      <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3"><div className="rounded-xl border border-slate-100 p-3.5"><p className="text-xs font-extrabold text-[#1b385a]">Linked account onboarding</p><p className="mt-1 text-[10px] leading-5 text-slate-500">Use approved vendor or linked-account IDs after required onboarding and verification.</p></div><div className="rounded-xl border border-slate-100 p-3.5"><p className="text-xs font-extrabold text-[#1b385a]">Per-order allocation</p><p className="mt-1 text-[10px] leading-5 text-slate-500">Pass the approved amount or percentage split with the eligible transaction request.</p></div><div className="rounded-xl border border-slate-100 p-3.5"><p className="text-xs font-extrabold text-[#1b385a]">Vendor reconciliation</p><p className="mt-1 text-[10px] leading-5 text-slate-500">Reconcile the resulting payout and vendor settlement records against source transactions.</p></div></div>
      <p className="mt-4 rounded-xl bg-slate-50 px-3.5 py-3 text-[10px] leading-5 text-slate-600">Galla's collection-linked repayment reserve is a separate product hypothesis. It requires a reviewed settlement and regulated-lender contract; the official Split Settlement capability must not be represented as a generic loan repayment sweep.</p>
    </section>

    <section className="rounded-2xl bg-[#08264e] p-5 text-white sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-4"><div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-200">Payment-cost transparency</p><h3 className="mt-1 text-lg font-extrabold">Show the economics. Never encourage QR avoidance.</h3><p className="mt-1 max-w-2xl text-[11px] leading-5 text-sky-100/70">A counterfactual calculator compares a configurable fee assumption with a supplier discount. It does not show observed causality or guaranteed credit uplift.</p></div><span className="rounded-full bg-amber-50 px-3 py-1.5 text-[9px] font-extrabold tracking-wider text-amber-800">SCENARIO ONLY</span></div>
      <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-[1fr_1fr]">
        <div><div className="flex justify-between text-[10px] font-bold text-sky-100"><label htmlFor="p2m-gmv">Monthly qualifying P2M volume assumption</label><b>{inr(monthlyP2mGmv)}</b></div><input id="p2m-gmv" type="range" min={150000} max={800000} step={50000} value={monthlyP2mGmv} onChange={async (e) => { const v = Number(e.target.value); setMonthlyP2mGmv(v); try { setMdrRes(await fetchMdrArbitrage(merchantId, v)); } catch (err) { setError(err instanceof Error ? err.message : "MDR scenario failed."); } }} className="mt-3 w-full accent-cyan-300"/><p className="mt-2 text-[9px] text-sky-100/55">The backend scenario currently applies its configured assumptions. Verify current charges and eligibility with Paytm before using commercially.</p></div>
        {mdrRes && <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">{[{l:"Modeled fee",v:inr(mdrRes.monthly_mdr_cost_inr)},{l:"Discount value",v:inr(mdrRes.captured_supplier_discount_inr)},{l:"Scenario net",v:inr(mdrRes.net_monthly_merchant_gain_inr)},{l:"Scenario ROI",v:`${Number(mdrRes.mdr_to_discount_roi_multiple || 0).toFixed(2)}×`}].map((x) => <div key={x.l} className="rounded-xl bg-white/10 p-3"><p className="text-[9px] font-bold uppercase tracking-wider text-sky-100/60">{x.l}</p><p className="mt-2 text-sm font-extrabold text-white">{x.v}</p></div>)}</div>}
      </div>
    </section>

    <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
      <section className="g-card p-5"><p className="text-[10px] font-extrabold uppercase tracking-[.15em] text-sky-700">Configurable lender policy</p><h3 className="mt-1 text-base font-extrabold text-[#173252]">Supplier end-use policy check</h3><p className="mt-1 text-[10px] leading-5 text-slate-500">This is a demo lender allowlist-not a universal NPCI rule.</p><div className="mt-4 flex flex-wrap gap-2">{[["5122","Pharma wholesale"],["5411","Grocery / kirana"],["7995","Gaming / personal"]].map(([mcc,label]) => <button key={mcc} onClick={async () => { setSelectedMcc(mcc); setPurposeRes(await checkNpciPurpose(mcc,true)); }} className={`rounded-lg border px-3 py-2 text-[10px] font-bold ${selectedMcc===mcc?"border-sky-500 bg-sky-50 text-sky-800":"border-slate-200 bg-white text-slate-600"}`}>{mcc} · {label}</button>)}</div>{purposeRes && <div className={`mt-4 rounded-xl p-3 text-[11px] ${purposeRes.purpose_tag_compliant?"bg-emerald-50 text-emerald-800":"bg-rose-50 text-rose-800"}`}><b>{purposeRes.purpose_tag_compliant?"PASSES DEMO LENDER POLICY":"BLOCKED BY DEMO LENDER POLICY"}</b><p className="mt-1">{String(purposeRes.rejection_reason || purposeRes.mcc_description || "Policy result returned by backend.")}</p></div>}</section>
      <section className="g-card p-5"><p className="text-[10px] font-extrabold uppercase tracking-[.15em] text-sky-700">Future partner interface · not connected</p><h3 className="mt-1 text-base font-extrabold text-[#173252]">Consent-scoped ULI package preview</h3><div className="mt-3 rounded-xl bg-slate-50 p-3"><div className="flex items-center justify-between"><span className="text-[10px] text-slate-500">Integration status</span><b className="text-[10px] text-amber-700">{String(uliPacket?.integration_status || "NOT CONNECTED")}</b></div><p className="mt-2 text-[10px] leading-5 text-slate-500">No RBIH ULI call or external data-source check is executed by this prototype.</p><p className="mt-2 break-all font-mono text-[9px] text-slate-400">Request: {String(uliPacket?.uli_request_id || "Not generated")}</p></div></section>
    </div>
  </div>;
};
