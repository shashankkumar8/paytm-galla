import React, { useCallback, useEffect, useMemo, useState } from "react";
import { CashflowFanChart } from "./CashflowFanChart";
import {
  createCashflowAction,
  downloadPartnerReadinessPdf,
  fetchCashflowActions,
  fetchCashflowPlan,
  transitionCashflowAction,
  uploadReceivableLedger,
} from "../lib/api";

type Dict = Record<string, any>;

const inr = (value: unknown) => `₹${Number(value || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
const dateLabel = (value: unknown) => {
  if (!value) return "Not projected";
  if (value === "TODAY") return "Today";
  const parsed = new Date(`${String(value)}T00:00:00`);
  return Number.isNaN(parsed.getTime()) ? String(value) : parsed.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
};

interface Props {
  merchantId: string;
  shopName?: string;
  onOpenCollections: () => void;
  onOpenInvoices: () => void;
  onOpenData: () => void;
}

export const CashflowPlanPage: React.FC<Props> = ({ merchantId, shopName, onOpenCollections, onOpenInvoices, onOpenData }) => {
  const [plan, setPlan] = useState<Dict | null>(null);
  const [actions, setActions] = useState<Dict[]>([]);
  const [buffer, setBuffer] = useState(15000);
  const [shock, setShock] = useState(0);
  const [recovery, setRecovery] = useState(0);
  const [recoveryDay, setRecoveryDay] = useState(1);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [exporting, setExporting] = useState(false);
  const [ledgerUploading, setLedgerUploading] = useState(false);

  const load = useCallback(async (overrides?: { recovery?: number; day?: number }) => {
    setBusy("plan");
    setError("");
    try {
      const [nextPlan, actionResult] = await Promise.all([
        fetchCashflowPlan({
          merchantId,
          minimumCashBufferInr: buffer,
          demandShockPct: shock,
          scenarioRecoveryInr: overrides?.recovery ?? recovery,
          scenarioRecoveryDay: overrides?.day ?? recoveryDay,
        }),
        fetchCashflowActions(merchantId),
      ]);
      setPlan(nextPlan);
      setActions(actionResult.actions || []);
      if ((overrides?.recovery ?? recovery) === 0 && Number(nextPlan.recovery_scenario?.recovery_amount_inr || 0) > 0) {
        setRecovery(Number(nextPlan.recovery_scenario.recovery_amount_inr));
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "The cashflow plan could not be loaded.");
    } finally {
      setBusy("");
    }
  }, [merchantId, buffer, shock, recovery, recoveryDay]);

  useEffect(() => {
    setPlan(null);
    setRecovery(0);
    setRecoveryDay(1);
    load({ recovery: 0, day: 1 });
    // Initial load is intentionally keyed to merchant selection; scenario changes use the Run button.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [merchantId]);

  const refreshActions = async () => {
    const result = await fetchCashflowActions(merchantId);
    setActions(result.actions || []);
  };

  const overdueItems = (plan?.receivables?.items || []) as Dict[];
  const obligations = (plan?.upcoming_obligations?.items || []) as Dict[];
  const scenario = (plan?.recovery_scenario || {}) as Dict;
  const baseline = (plan?.baseline || {}) as Dict;
  const recommendation = (plan?.recommendation || {}) as Dict;
  const dataQuality = (plan?.data_quality || {}) as Dict;
  const scenarioDays = (scenario.forecast_14d || plan?.forecast_14d || []) as Dict[];
  const maxRecovery = Number(plan?.receivables?.overdue_amount_ceiling_inr || 0);
  const hasOpeningCash = Boolean(plan?.inputs?.opening_cash_provided);
  const activeActions = useMemo(() => actions.filter((action) => action.status !== "COMPLETED" && action.status !== "CANCELLED"), [actions]);
  const importedLedger = plan?.receivables?.source === "MERCHANT_UPLOADED_RECEIVABLE_LEDGER";

  const importLedger = async (file: File) => {
    setLedgerUploading(true);
    setError("");
    setNotice("");
    try {
      const result = await uploadReceivableLedger(merchantId, file);
      const summary = result.summary || {};
      setNotice(`Imported ${Number(summary.rows_received || 0)} invoice rows. ${Number(summary.overdue_invoice_count || 0)} are overdue. They remain unverified until matched to receipts.`);
      setRecovery(0);
      await load({ recovery: 0, day: recoveryDay });
    } catch (e) {
      setError(e instanceof Error ? e.message : "The receivables ledger could not be imported.");
    } finally {
      setLedgerUploading(false);
    }
  };

  const createAction = async (type: string, title: string, description: string) => {
    setBusy(`create-${type}`);
    setError("");
    setNotice("");
    try {
      const idempotencyKey = typeof crypto !== "undefined" && "randomUUID" in crypto
        ? crypto.randomUUID()
        : `galla-${merchantId}-${type}-${Date.now()}`;
      const result = await createCashflowAction({
        merchant_id: merchantId,
        action_type: type,
        title,
        description,
        payload: {
          recommendation_code: recommendation.code,
          baseline_gap_inr: baseline.working_capital_gap_inr,
          scenario_gap_inr: scenario.scenario_gap_inr,
          overdue_amount_ceiling_inr: maxRecovery,
          receivable_invoice_refs: overdueItems.map((item) => ({ buyer_name: item.counterparty, invoice_no: item.invoice_no || null, days_overdue: item.days_overdue || null, verification_status: item.verification_status || "DEMO_SIGNAL" })),
          disclaimer: "Task tracking only. No message sent, payment verified, credit sanctioned or funds moved.",
        },
        idempotency_key: idempotencyKey,
      });
      await refreshActions();
      setNotice(`Task created: ${result.action?.action_id || "action recorded"}. No external message was sent.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The task could not be created.");
    } finally {
      setBusy("");
    }
  };

  const moveAction = async (action: Dict, toStatus: string) => {
    setBusy(`action-${action.action_id}`);
    setError("");
    setNotice("");
    try {
      const note = toStatus === "COMPLETED"
        ? "Merchant/operator confirms the follow-up task was completed outside Galla. This does not verify that money was received."
        : "Task picked up by the merchant/operator for follow-up.";
      await transitionCashflowAction(String(action.action_id), {
        expected_version: Number(action.version),
        to_status: toStatus,
        actor: "MERCHANT_WORKSPACE",
        note,
      });
      await refreshActions();
      setNotice(`Task moved to ${toStatus.replace(/_/g, " ")}. Payment status remains unchanged.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The task status could not be updated.");
    } finally {
      setBusy("");
    }
  };

  const runScenario = async () => {
    await load({ recovery, day: recoveryDay });
    setNotice("Scenario recalculated. It remains hypothetical until an authorised receipt is reconciled.");
  };

  const exportReadinessBrief = async () => {
    setExporting(true);
    setError("");
    try {
      const blob = await downloadPartnerReadinessPdf({
        merchantId, minimumCashBufferInr: buffer, demandShockPct: shock,
        scenarioRecoveryInr: recovery, scenarioRecoveryDay: recoveryDay,
      });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `galla-readiness-${merchantId.toLowerCase()}.pdf`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setNotice("Readiness brief generated. It contains planning evidence only, not a lender offer or approval.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "The readiness brief could not be generated.");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="space-y-5">
      {error && <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">{error}</div>}
      {notice && <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800">{notice}</div>}

      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[10px] font-extrabold uppercase tracking-[.18em] text-sky-700">14-day cashflow decision plan</p>
          <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-[#102B50]">Make the next cash decision with evidence.</h1>
          <p className="mt-1 text-xs text-slate-500">{shopName || plan?.merchant?.shop_name || "Merchant"} · Recover first, reforecast, then prepare a lender review only if a gap remains.</p>
        </div>
        <button type="button" onClick={() => load()} disabled={busy === "plan"} className="rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-bold text-[#16345C] hover:bg-slate-50 disabled:opacity-50">
          {busy === "plan" ? "Refreshing…" : "Refresh plan"}
        </button>
      </div>

      {!plan && busy === "plan" && <div className="g-card p-8 text-center text-sm text-slate-500">Building the cashflow plan from merchant history and scheduled obligations…</div>}

      {plan && <>
        <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <div className="g-card p-4"><p className="g-mini-label">Safe to spend today</p><p className="mt-2 text-2xl font-extrabold text-[#173252]">{hasOpeningCash ? inr(baseline.safe_to_spend_today_inr) : "Input needed"}</p><p className="mt-1 text-[10px] text-slate-500">{hasOpeningCash ? "After protecting your selected reserve" : "Current available bank/settled cash is unknown"}</p></div>
          <div className="g-card p-4"><p className="g-mini-label">Cautious-path cash gap</p><p className={`mt-2 text-2xl font-extrabold ${!hasOpeningCash ? "text-amber-700" : Number(baseline.working_capital_gap_inr) > 0 ? "text-rose-700" : "text-emerald-700"}`}>{hasOpeningCash ? inr(baseline.working_capital_gap_inr) : "Not assessed"}</p><p className="mt-1 text-[10px] text-slate-500">{hasOpeningCash ? `P10 inflow path · ${dateLabel(baseline.cliff_date)}` : "No cash-shortfall conclusion without opening cash"}</p></div>
          <div className="g-card p-4"><p className="g-mini-label">Overdue buyer amount ceiling</p><p className="mt-2 text-2xl font-extrabold text-amber-700">{inr(maxRecovery)}</p><p className="mt-1 text-[10px] text-slate-500">Unverified receivables, not cash</p></div>
          <div className="g-card p-4"><p className="g-mini-label">Selected recovery scenario</p><p className="mt-2 text-2xl font-extrabold text-emerald-700">{hasOpeningCash ? inr(scenario.scenario_gap_inr) : "Not available"}</p><p className="mt-1 text-[10px] text-slate-500">{hasOpeningCash ? "Residual gap if assumed receipt arrives" : "Add opening cash to run a scenario"}</p></div>
        </section>

        {!hasOpeningCash && <section className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-950"><b>Decision paused: opening cash is missing.</b> Settlement history cannot reveal the current bank/settled balance. Enter a verified available balance in Data onboarding; until then Galla deliberately withholds safe-to-spend and borrowing-gap conclusions. <button type="button" onClick={onOpenData} className="ml-1 font-extrabold underline">Open data onboarding</button>.</section>}

        <section className="g-card p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Galla's next best action</p><h2 className="mt-1 text-lg font-extrabold text-[#173252]">{recommendation.title || "Review your cashflow"}</h2><p className="mt-1 max-w-3xl text-xs leading-5 text-slate-600">{recommendation.reason}</p></div>
            <span className={`rounded-full px-3 py-1.5 text-[9px] font-extrabold ${recommendation.code === "HOLD_STEADY" ? "bg-emerald-50 text-emerald-700" : recommendation.code === "COLLECT_BEFORE_CREDIT" ? "bg-amber-50 text-amber-800" : "bg-sky-50 text-sky-700"}`}>{String(recommendation.code || "PLAN_READY").replace(/_/g, " ")}</span>
          </div>
          <div className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-3">
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-4"><p className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">01 · Recover</p><p className="mt-2 text-sm font-bold text-[#193452]">Follow up on money already owed</p><p className="mt-1 text-[10px] leading-5 text-slate-500">Prepare a respectful reminder. Galla does not send it or assume the buyer has paid.</p><button type="button" onClick={onOpenCollections} className="mt-3 text-[10px] font-extrabold text-sky-700">Open receivables →</button></div>
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-4"><p className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">02 · Verify</p><p className="mt-2 text-sm font-bold text-[#193452]">Confirm bills and due dates</p><p className="mt-1 text-[10px] leading-5 text-slate-500">Check the supplier, invoice, due date and discount terms before treating an outflow as fixed.</p><button type="button" onClick={onOpenInvoices} className="mt-3 text-[10px] font-extrabold text-sky-700">Open supplier bills →</button></div>
            <div className="rounded-xl border border-slate-100 bg-slate-50 p-4"><p className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">03 · Prepare</p><p className="mt-2 text-sm font-bold text-[#193452]">Prepare lender review if needed</p><p className="mt-1 text-[10px] leading-5 text-slate-500">If a verified gap remains, prepare evidence for an authorised lender. This is not approval or a quote.</p><button type="button" onClick={() => createAction("PARTNER_REVIEW_PREPARATION", "Prepare partner-lender review pack", "Review the remaining cash gap, verified invoice evidence and available merchant records with an authorised regulated lender.")} disabled={busy !== "" || !hasOpeningCash || Number(scenario.scenario_gap_inr) <= 0} className="mt-3 text-[10px] font-extrabold text-sky-700 disabled:opacity-40">Create preparation task →</button></div>
          </div>
        </section>

        {hasOpeningCash && <section className="g-card p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">What-if studio</p><h2 className="mt-1 text-lg font-extrabold text-[#173252]">What changes if a buyer pays?</h2><p className="mt-1 text-xs text-slate-500">Change assumptions and recompute the forecast without changing baseline cash or any ledger status.</p></div><span className="rounded-full bg-amber-50 px-3 py-1.5 text-[9px] font-extrabold text-amber-800">SCENARIO ONLY</span></div>
          <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2">
            <div>
              <div className="flex items-center justify-between gap-3"><label htmlFor="galla-recovery" className="text-xs font-bold text-[#193452]">Assumed buyer receipt</label><b className="text-sm text-emerald-700">{inr(recovery)}</b></div>
              <input id="galla-recovery" type="range" min={0} max={Math.max(1, Math.round(maxRecovery))} step={Math.max(1, Math.round(maxRecovery / 100) || 1)} value={Math.min(recovery, Math.max(1, Math.round(maxRecovery)))} onChange={(e) => setRecovery(Number(e.target.value))} disabled={maxRecovery <= 0} className="mt-3 w-full accent-emerald-600" />
              <div className="mt-1 flex justify-between text-[9px] text-slate-400"><span>₹0</span><span>{inr(maxRecovery)}</span></div>
            </div>
            <div>
              <div className="flex items-center justify-between gap-3"><label htmlFor="galla-recovery-day" className="text-xs font-bold text-[#193452]">Assumed receipt timing</label><b className="text-sm text-[#173252]">Day {recoveryDay}</b></div>
              <input id="galla-recovery-day" type="range" min={1} max={14} step={1} value={recoveryDay} onChange={(e) => setRecoveryDay(Number(e.target.value))} className="mt-3 w-full accent-sky-700" />
              <div className="mt-1 flex justify-between text-[9px] text-slate-400"><span>Tomorrow</span><span>Within 14 days</span></div>
            </div>
            <div>
              <div className="flex items-center justify-between gap-3"><label htmlFor="galla-buffer" className="text-xs font-bold text-[#193452]">Minimum cash reserve</label><b className="text-sm text-[#173252]">{inr(buffer)}</b></div>
              <input id="galla-buffer" type="range" min={0} max={100000} step={2500} value={buffer} onChange={(e) => setBuffer(Number(e.target.value))} className="mt-3 w-full accent-sky-700" />
              <p className="mt-1 text-[9px] text-slate-400">Planning preference set by the user; not a lender or RBI threshold.</p>
            </div>
            <div>
              <div className="flex items-center justify-between gap-3"><label htmlFor="galla-shock" className="text-xs font-bold text-[#193452]">Sales/inflow stress</label><b className="text-sm text-[#173252]">{shock}%</b></div>
              <input id="galla-shock" type="range" min={-60} max={20} step={5} value={shock} onChange={(e) => setShock(Number(e.target.value))} className="mt-3 w-full accent-amber-600" />
              <p className="mt-1 text-[9px] text-slate-400">A stress assumption, not an AI prediction of future macro conditions.</p>
            </div>
          </div>
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-4"><div><p className="text-xs font-extrabold text-[#193452]">Scenario residual gap</p><p className="mt-1 text-[10px] text-slate-500">{inr(scenario.scenario_gap_inr)} if {inr(recovery)} arrives on day {recoveryDay}.</p></div><button type="button" onClick={runScenario} disabled={busy === "plan"} className="rounded-xl bg-[#062B69] px-4 py-2.5 text-xs font-bold text-white hover:bg-[#0A3B87] disabled:opacity-50">{busy === "plan" ? "Recalculating…" : "Recalculate scenario"}</button></div>
          <p className="mt-3 text-[10px] leading-5 text-slate-500">A receivable is excluded from the baseline until an authorised source confirms the incoming payment. The scenario is not a promise that the buyer will pay.</p>
        </section>}

        {hasOpeningCash ? <section className="g-card p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-3"><div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">14-day forecast</p><h2 className="mt-1 text-lg font-extrabold text-[#173252]">Your cautious and expected cash paths</h2></div><span className="rounded-full bg-slate-100 px-3 py-1 text-[9px] font-bold text-slate-600">{dataQuality.history_days} history days · {String(dataQuality.depth || "UNKNOWN").replace(/_/g, " ")}</span></div>
          <div className="mt-4"><CashflowFanChart days={scenarioDays as any} cliffDate={scenario.scenario_cliff_date || null} stackedCount={Number(plan.inputs?.scheduled_outflow_count || 0)} /></div>
          <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2"><div className="rounded-xl bg-slate-50 p-3"><p className="text-[9px] font-bold uppercase tracking-wider text-slate-500">Model</p><p className="mt-1 text-xs font-bold text-[#193452]">{String(plan.model?.name || "Quantile forecast")}</p><p className="mt-1 text-[9px] leading-4 text-slate-500">P10 / P50 / P90 projections. P90 is an upside path, not spendable cash.</p></div><div className="rounded-xl bg-slate-50 p-3"><p className="text-[9px] font-bold uppercase tracking-wider text-slate-500">Data limitation</p><p className="mt-1 text-xs font-bold text-[#193452]">{String(dataQuality.training_data_provenance || "Demo model")}</p><p className="mt-1 text-[9px] leading-4 text-slate-500">Validation is on synthetic chronological holdout data; Paytm production validation has not been performed.</p></div></div>
        </section> : <section className="g-card p-5 sm:p-6"><h2 className="text-base font-extrabold text-[#173252]">Forecast preview paused</h2><p className="mt-2 text-xs leading-5 text-slate-500">Galla needs a current verified available balance before turning settlement history and scheduled obligations into projected cash balances. Your imported transaction history is retained; no zero-balance assumption is used to trigger a credit recommendation.</p></section>}

        <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
          <section className="g-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-2"><div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Buyer receivables</p><h2 className="mt-1 text-base font-extrabold text-[#173252]">Money that may already be owed</h2></div><button type="button" onClick={onOpenCollections} className="text-[10px] font-extrabold text-sky-700">Open desk →</button></div>
            <div className="mt-3 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-3"><div className="flex flex-wrap items-center justify-between gap-2"><div><p className="text-[11px] font-bold text-[#193452]">Import a separate buyer invoice ledger</p><p className="mt-1 text-[9px] text-slate-500">CSV columns: buyer_name, invoice_no, due_date, amount_inr; optional invoice_date, paid_amount_inr, status. Max 5,000 rows.</p><a className="mt-1 inline-block text-[9px] font-bold text-sky-700 underline" href="/api/v1/fixtures/sample_buyer_receivables.csv" download>Download sample CSV template</a></div><label className={`cursor-pointer rounded-lg bg-[#062B69] px-3 py-2 text-[10px] font-bold text-white ${ledgerUploading ? "opacity-50" : ""}`}><input type="file" accept=".csv,text/csv" className="sr-only" disabled={ledgerUploading} onChange={(e) => { const file = e.currentTarget.files?.[0]; e.currentTarget.value = ""; if (file) void importLedger(file); }}/>{ledgerUploading ? "Importing…" : "Upload buyer ledger"}</label></div><p className="mt-2 text-[9px] text-slate-400">{importedLedger ? "Source: merchant-uploaded ledger · balances remain unverified until receipt reconciliation." : "A settlement-history CSV is not a buyer ledger and cannot prove a receivable."}</p></div>
            <p className="mt-3 text-[9px] leading-4 text-slate-400">{String(plan.receivables?.note || "Buyer ledger has not been supplied.")}</p>
            {overdueItems.length ? <div className="mt-4 space-y-2">{overdueItems.map((item, index) => <div key={`${item.counterparty}-${index}`} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-100 bg-amber-50/60 p-3"><div className="min-w-0"><p className="text-xs font-bold text-[#193452]">{String(item.counterparty)}</p><p className="mt-1 text-[10px] text-slate-500">{Number(item.days_overdue)} day(s) overdue · {String(item.invoice_no || "recurring pattern")}</p><p className="mt-1 text-[9px] text-amber-700">{String(item.verification_status || "DEMO_SIGNAL").replace(/_/g, " ")}</p></div><b className="text-sm text-amber-800">{inr(item.avg_amount_inr)}</b></div>)}</div> : <p className="mt-4 rounded-xl bg-slate-50 p-4 text-xs text-slate-500">No overdue open invoice is present in the selected source. Import a separate buyer ledger to review actual merchant-entered invoice records.</p>}
            <button type="button" onClick={() => createAction("COLLECTION_FOLLOW_UP", "Follow up on overdue buyer receivable", "Review the buyer ledger and prepare a respectful reminder through a merchant-approved channel. Verify receipt only against an authorised payment record.")} disabled={!overdueItems.length || busy !== ""} className="mt-4 w-full rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-bold text-[#173252] hover:bg-slate-50 disabled:opacity-40">{busy === "create-COLLECTION_FOLLOW_UP" ? "Creating task…" : "Create buyer follow-up task"}</button>
          </section>

          <section className="g-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-2"><div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Supplier commitments</p><h2 className="mt-1 text-base font-extrabold text-[#173252]">Outflows coming due</h2></div><button type="button" onClick={onOpenInvoices} className="text-[10px] font-extrabold text-sky-700">Review bills →</button></div>
            {obligations.length ? <div className="mt-4 space-y-2">{obligations.map((item, index) => <div key={`${item.counterparty}-${index}`} className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 p-3"><div><p className="text-xs font-bold text-[#193452]">{String(item.counterparty)}</p><p className="mt-1 text-[10px] text-slate-500">Expected in {Number(item.days_until_expected)} day(s) · cadence-derived</p></div><b className="text-sm text-[#173252]">{inr(item.avg_amount_inr)}</b></div>)}</div> : <p className="mt-4 rounded-xl bg-slate-50 p-4 text-xs text-slate-500">No recurring outflow is due in the next seven days in the available sample.</p>}
            <button type="button" onClick={() => createAction("INVOICE_VERIFICATION", "Verify upcoming supplier obligations", "Review supplier invoices, due dates, duplicate checks and any early-payment terms before treating amounts as fixed commitments.")} disabled={busy !== ""} className="mt-4 w-full rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-bold text-[#173252] hover:bg-slate-50 disabled:opacity-40">{busy === "create-INVOICE_VERIFICATION" ? "Creating task…" : "Create invoice verification task"}</button>
          </section>
        </div>

        <section className="g-card p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-3"><div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Operational follow-through</p><h2 className="mt-1 text-lg font-extrabold text-[#173252]">Your action tracker</h2><p className="mt-1 text-xs text-slate-500">Tasks persist in the backend and have versioned status transitions.</p></div><span className="rounded-full bg-slate-100 px-3 py-1.5 text-[9px] font-extrabold text-slate-600">{activeActions.length} OPEN TASKS</span></div>
          {actions.length ? <div className="mt-4 space-y-2">{actions.map((action) => <div key={String(action.action_id)} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-100 p-3.5"><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><p className="text-xs font-bold text-[#193452]">{String(action.title)}</p><span className="rounded-full bg-slate-100 px-2 py-1 text-[8px] font-extrabold text-slate-600">{String(action.status).replace(/_/g, " ")}</span></div><p className="mt-1 text-[10px] leading-4 text-slate-500">{String(action.description)}</p><p className="mt-1 font-mono text-[9px] text-slate-400">{String(action.action_id)} · v{Number(action.version)}</p></div><div className="flex gap-2">{action.status === "OPEN" && <button type="button" onClick={() => moveAction(action, "IN_PROGRESS")} disabled={busy !== ""} className="rounded-lg border border-slate-200 px-3 py-2 text-[9px] font-bold text-[#173252] disabled:opacity-40">Start</button>}{action.status === "IN_PROGRESS" && <button type="button" onClick={() => moveAction(action, "COMPLETED")} disabled={busy !== ""} className="rounded-lg bg-emerald-700 px-3 py-2 text-[9px] font-bold text-white disabled:opacity-40">Complete task</button>}</div></div>)}</div> : <p className="mt-4 rounded-xl bg-slate-50 p-4 text-xs text-slate-500">No tasks yet. Create a buyer follow-up or invoice review task above.</p>}
          <p className="mt-4 text-[9px] leading-5 text-slate-400">Completing a task records that the follow-up work was done. It does not mean a buyer paid, a bank settled funds, a lender approved credit or a message was sent.</p>
        </section>

        <section className="g-card p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Partner handoff preparation</p><h2 className="mt-1 text-lg font-extrabold text-[#173252]">Create a source-labelled readiness brief</h2><p className="mt-1 max-w-2xl text-xs leading-5 text-slate-500">Export the forecast, obligations, unverified receivable notes, assumptions and model limitations as a PDF for merchant review. A regulated lender must independently assess any application.</p></div>
            <button type="button" onClick={exportReadinessBrief} disabled={exporting || busy === "plan"} className="rounded-xl bg-[#062B69] px-4 py-3 text-xs font-bold text-white hover:bg-[#0A3B87] disabled:opacity-50">{exporting ? "Preparing PDF…" : "Download readiness brief"}</button>
          </div>
          <p className="mt-3 text-[9px] leading-5 text-slate-400">No lender API is connected. This PDF is not a credit application, sanction, offer, statutory KFS or payment instruction.</p>
        </section>
      </>}
    </div>
  );
};
