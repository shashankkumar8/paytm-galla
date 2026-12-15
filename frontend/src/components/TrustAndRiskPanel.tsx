import React, { useEffect, useState } from "react";
import {
  analyzeWhatsAppBill,
  eraseDpdpOptional,
  exerciseCoolingOffExit,
  fetchAuditIntegrity,
  fetchDpdp,
  fetchSignedDlgDisclosure,
  fetchMerkleProof,
  runAdversarialDrills,
  runIsolatedBenchmark,
  runStressTest,
  updateDpdpConsent,
  uploadCustomMerchantCsv,
} from "../lib/api";
import { verifyMerkleProofOffline } from "../lib/merkleVerify";

type Dict = Record<string, any>;
const inr = (v: unknown) => `₹${Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

interface Props {
  merchantId: string;
  openingCash: number;
  loanId?: string;
  onMerchantAdded: (merchantId: string) => void;
}

export const TrustAndRiskPanel: React.FC<Props> = ({ merchantId, openingCash, loanId, onMerchantAdded }) => {
  const [dpdp, setDpdp] = useState<Dict | null>(null);
  const [audit, setAudit] = useState<Dict | null>(null);
  const [dlg, setDlg] = useState<Dict | null>(null);
  const [stress, setStress] = useState<Dict | null>(null);
  const [adversarial, setAdversarial] = useState<Dict | null>(null);
  const [benchmark, setBenchmark] = useState<Dict | null>(null);
  const [ingest, setIngest] = useState<Dict | null>(null);
  const [waText, setWaText] = useState("Bhai Sharma ji, MPD-2026-9012 ka Rs 1,62,000 2026-12-19 tak bhej dena, 4 din mein doge toh 2% cash discount milega, GSTIN 07AABCM4821K1ZH");
  const [waResult, setWaResult] = useState<Dict | null>(null);
  const [proofStatus, setProofStatus] = useState("");
  const [coolingOff, setCoolingOff] = useState<Dict | null>(null);
  const [shock, setShock] = useState(-30);
  const [inflation, setInflation] = useState(15);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const refresh = async () => {
    const [d, a, k] = await Promise.all([fetchDpdp(), fetchAuditIntegrity(), fetchSignedDlgDisclosure()]);
    setDpdp(d); setAudit(a); setDlg(k);
  };

  useEffect(() => { refresh().catch((e) => setError(e instanceof Error ? e.message : "Governance data could not be loaded.")); }, [merchantId]);

  const run = async (key: string, action: () => Promise<void>) => {
    setBusy(key); setError(""); setMessage("");
    try { await action(); }
    catch (e) { setError(e instanceof Error ? e.message : `${key} failed.`); }
    finally { setBusy(""); }
  };

  const consents = (dpdp?.consents || {}) as Record<string, Dict>;
  const auditIntegrity = (audit?.integrity || {}) as Dict;
  const dlgPayload = (dlg?.payload || {}) as Dict;

  return <div className="space-y-5">
    {error && <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">{error}</div>}
    {message && <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800">{message}</div>}

    <section className="g-card p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Data onboarding</p><h3 className="mt-1 text-base font-extrabold text-[#173252]">Bring merchant evidence into the workflow</h3><p className="mt-1 text-[11px] text-slate-500">Upload a daily settlement-history CSV or parse a buyer/supplier bill shared as a Hinglish text message.</p></div><span className="rounded-full bg-slate-100 px-3 py-1 text-[9px] font-extrabold text-slate-600">LOCAL DEMO INPUTS</span></div>
      <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-100 p-4"><p className="text-xs font-extrabold text-[#1b385a]">Merchant history CSV</p><p className="mt-1 text-[10px] leading-5 text-slate-500">The backend validates the file, builds a demo merchant profile and applies cold-start conservatism when history is limited.</p><label className="mt-4 flex min-h-24 cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50 px-3 text-center hover:border-sky-400"><input type="file" accept=".csv,text/csv" className="sr-only" onChange={async (e) => { const f=e.target.files?.[0]; e.currentTarget.value=""; if(!f)return; await run("csv",async()=>{ const r=await uploadCustomMerchantCsv({file:f,shopName:f.name.replace(/\.csv$/i,"").replace(/_/g," "),segment:"KIRANA_WHOLESALE",tenureMonths:8}); setIngest(r); const mid=String(r.merchant?.merchant_id||""); setMessage(`Merchant data loaded${mid?` as ${mid}`:""}.`); if(mid)onMerchantAdded(mid); }); }} /><span className="text-xs font-bold text-[#1b385a]">Choose a CSV file</span><span className="mt-1 text-[9px] text-slate-400">The selected file is sent to the local demo API.</span></label>{ingest?.merchant && <p className="mt-3 text-[10px] font-semibold text-emerald-700">Loaded: {String(ingest.merchant.shop_name)} · {String(ingest.merchant.history_days)} history days</p>}</div>
        <div className="rounded-xl border border-slate-100 p-4"><p className="text-xs font-extrabold text-[#1b385a]">Hinglish bill / buyer message</p><textarea value={waText} onChange={(e)=>setWaText(e.target.value)} rows={4} className="mt-3 w-full rounded-xl border border-slate-200 bg-slate-50 p-3 text-[11px] leading-5 text-slate-700 outline-none focus:border-sky-400"/><button onClick={()=>run("whatsapp",async()=>setWaResult(await analyzeWhatsAppBill(merchantId,openingCash,waText)))} disabled={busy!==""||!waText.trim()} className="mt-3 rounded-lg bg-[#062B69] px-4 py-2.5 text-[10px] font-bold text-white disabled:opacity-50">{busy==="whatsapp"?"Parsing…":"Parse text bill"}</button>{waResult && <div className="mt-3 rounded-lg bg-emerald-50 p-3 text-[10px] text-emerald-800"><b>Parsed successfully</b><p className="mt-1">Invoice: {String(waResult.invoice?.invoice_no||"-")} · amount: {inr(waResult.invoice?.amount_inr)} · duplicate: {String(waResult.invoice?.deduplication?.duplicate_detected)}</p></div>}</div>
      </div>
    </section>

    <section className="g-card p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Consent & data governance</p><h3 className="mt-1 text-base font-extrabold text-[#173252]">Explicit purpose controls</h3><p className="mt-1 text-[11px] text-slate-500">Demo consent state is in-memory. These controls demonstrate the UX and receipt flow, not legal certification.</p></div><button onClick={()=>run("refresh",refresh)} disabled={busy!==""} className="rounded-lg border border-slate-200 px-3 py-2 text-[10px] font-bold text-slate-600">Refresh status</button></div>
      <div className="mt-4 grid grid-cols-1 gap-2">{Object.entries(consents).map(([key,item])=><div key={key} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-100 px-3.5 py-3"><div className="min-w-0 flex-1"><p className="text-[11px] font-bold text-[#1b385a]">{String(item.label)}</p><p className="mt-1 font-mono text-[9px] text-slate-400">{key} · receipt {String(item.receipt_id||"-")}</p></div><button onClick={()=>run(`consent-${key}`,async()=>{await updateDpdpConsent(key,!item.granted);await refresh();})} disabled={busy!==""} className={`rounded-lg px-3 py-2 text-[10px] font-extrabold ${item.granted?"bg-emerald-50 text-emerald-700":"bg-slate-100 text-slate-600"}`}>{item.granted?"Granted · Revoke":"Not granted · Grant"}</button></div>)}</div>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-3.5"><div><p className="text-[10px] font-bold text-slate-700">Optional-fixture erasure preview</p><p className="mt-1 text-[9px] text-slate-500">Shows what the demo would clear. It does not delete real uploaded files or statutory records.</p></div><button onClick={()=>run("erase",async()=>{const r=await eraseDpdpOptional();setMessage(String(r.operation_status||"Erasure preview completed."));await refresh();})} disabled={busy!==""} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-[10px] font-bold text-slate-700">Preview erasure</button></div>
      {dpdp && <p className="mt-3 text-[9px] text-slate-400">Storage: {String(dpdp.data_localization_region)} · {String(dpdp.operation_scope)}</p>}
    </section>

    <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
      <section className="g-card p-5"><p className="text-[10px] font-extrabold uppercase tracking-[.15em] text-sky-700">Model risk lab</p><h3 className="mt-1 text-base font-extrabold text-[#173252]">Stress the cashflow and underwriting assumptions</h3><div className="mt-4 space-y-4"><div><div className="flex justify-between text-[10px] font-bold text-slate-600"><label htmlFor="demand-shock">Demand shock</label><b>{shock}%</b></div><input id="demand-shock" type="range" min={-50} max={20} step={5} value={shock} onChange={(e)=>setShock(Number(e.target.value))} className="mt-2 w-full accent-sky-600"/></div><div><div className="flex justify-between text-[10px] font-bold text-slate-600"><label htmlFor="inflation-shock">Supplier inflation</label><b>{inflation}%</b></div><input id="inflation-shock" type="range" min={0} max={30} step={5} value={inflation} onChange={(e)=>setInflation(Number(e.target.value))} className="mt-2 w-full accent-sky-600"/></div><button onClick={()=>run("stress",async()=>setStress(await runStressTest(shock,inflation,0)))} disabled={busy!==""} className="rounded-lg bg-[#062B69] px-4 py-2.5 text-[10px] font-bold text-white">{busy==="stress"?"Running…":"Run portfolio stress test"}</button></div>
        {stress && <div className="mt-4 grid grid-cols-2 gap-2"><div className="rounded-xl bg-slate-50 p-3"><p className="g-mini-label">Optimized expected loss</p><p className="mt-1 text-base font-extrabold text-[#173252]">{Number(stress.optimized_expected_loss_pct||0).toFixed(2)}%</p></div><div className="rounded-xl bg-slate-50 p-3"><p className="g-mini-label">Synthetic guardrail</p><p className="mt-1 text-base font-extrabold text-[#173252]">{String(stress.loss_guardrail_passed?"PASS":"REVIEW")}</p></div><p className="col-span-2 text-[9px] leading-4 text-slate-400">This is a synthetic portfolio stress scenario, not regulatory DLG compliance or lender model approval.</p></div>}
      </section>

      <section className="g-card p-5"><p className="text-[10px] font-extrabold uppercase tracking-[.15em] text-sky-700">Audit integrity</p><h3 className="mt-1 text-base font-extrabold text-[#173252]">Verify the latest evidence proof</h3><div className="mt-4 flex items-center justify-between rounded-xl bg-slate-50 p-3"><div><p className="text-[10px] text-slate-500">Ledger status</p><p className="mt-1 text-sm font-extrabold text-[#173252]">{auditIntegrity.valid?"Integrity verified":"Not yet verified"}</p></div><div className="text-right"><p className="text-[10px] text-slate-500">Events</p><p className="mt-1 text-sm font-extrabold text-[#173252]">{Number(auditIntegrity.total_events||0)}</p></div></div><button onClick={()=>run("proof",async()=>{const list=(audit?.recent_events||[]) as Dict[];if(!list.length){setProofStatus("No ledger events are available yet.");return;}const proof=await fetchMerkleProof(Number(list[0].event_id));const result=await verifyMerkleProofOffline(proof.leaf_hash,proof.proof_path,proof.merkle_root);setProofStatus(result.valid?`Verified in browser Web Crypto · event #${String(list[0].event_id)} · root ${result.computedRoot.slice(0,20)}…`:"Proof verification failed.");})} disabled={busy!==""} className="mt-3 rounded-lg border border-slate-200 px-3 py-2.5 text-[10px] font-bold text-slate-700">{busy==="proof"?"Verifying…":"Verify latest proof offline"}</button>{proofStatus&&<p className="mt-3 rounded-lg bg-emerald-50 p-3 text-[10px] font-semibold text-emerald-800">{proofStatus}</p>}
      </section>
    </div>

    <section className="g-card p-5"><div className="flex flex-wrap items-center justify-between gap-3"><div><p className="text-[10px] font-extrabold uppercase tracking-[.15em] text-sky-700">Adversarial and performance checks</p><h3 className="mt-1 text-base font-extrabold text-[#173252]">Test the system, not only the happy path</h3></div><div className="flex flex-wrap gap-2"><button onClick={()=>run("adversarial",async()=>setAdversarial(await runAdversarialDrills()))} disabled={busy!==""} className="rounded-lg border border-slate-200 px-3 py-2 text-[10px] font-bold text-slate-700">{busy==="adversarial"?"Testing…":"Run adversarial drills"}</button><button onClick={()=>run("benchmark",async()=>setBenchmark(await runIsolatedBenchmark(500)))} disabled={busy!==""} className="rounded-lg bg-[#062B69] px-3 py-2 text-[10px] font-bold text-white">{busy==="benchmark"?"Benchmarking…":"Run 500-request benchmark"}</button></div></div>
      {adversarial && <pre className="mt-3 max-h-48 overflow-auto rounded-xl bg-slate-50 p-3 text-[9px] text-slate-600">{JSON.stringify(adversarial,null,2)}</pre>}
      {benchmark && <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">{Object.entries(benchmark).filter(([k,v])=>typeof v==="number"||typeof v==="string").slice(0,4).map(([k,v])=><div key={k} className="rounded-xl bg-slate-50 p-3"><p className="text-[9px] font-bold uppercase text-slate-400">{k.replace(/_/g," ")}</p><p className="mt-1 text-sm font-extrabold text-[#173252]">{String(v)}</p></div>)}</div>}
      {dlgPayload && <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-100 p-3.5"><div><p className="text-[10px] font-bold text-[#1b385a]">Signed portfolio scenario disclosure</p><p className="mt-1 text-[9px] text-slate-500">{String(dlgPayload.dlg_set_id)} · {String(dlg?.signature_algorithm)} · synthetic scenario</p></div><span className="font-mono text-[9px] text-slate-400">SHA-256 {String(dlg?.payload_sha256||"").slice(0,18)}…</span></div>}
    </section>

    {loanId && <section className="g-card p-5"><p className="text-[10px] font-extrabold uppercase tracking-[.15em] text-sky-700">Cooling-off journey preview</p><h3 className="mt-1 text-sm font-extrabold text-[#173252]">Exercise a sample exit calculation</h3><p className="mt-1 text-[10px] text-slate-500">This is a payoff calculation preview for the selected sandbox loan ID, not a lender servicing action.</p><button onClick={()=>run("cooling",async()=>setCoolingOff(await exerciseCoolingOffExit(loanId,1)))} disabled={busy!==""} className="mt-3 rounded-lg border border-slate-200 px-3 py-2 text-[10px] font-bold text-slate-700">Preview cooling-off exit</button>{coolingOff&&<pre className="mt-3 overflow-auto rounded-lg bg-slate-50 p-3 text-[9px] text-slate-600">{JSON.stringify(coolingOff,null,2)}</pre>}</section>}
  </div>;
};
