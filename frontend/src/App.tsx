import React, { useCallback, useEffect, useState } from "react";
import { PaytmGallaLogo } from "./components/PaytmGallaLogo";
import { CashflowFanChart } from "./components/CashflowFanChart";
import { AutopilotDaemonPanel } from "./components/AutopilotDaemonPanel";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { SplitSettlementAndMdrPanel } from "./components/SplitSettlementAndMdrPanel";
import { SystemsArchitectureLab } from "./components/SystemsArchitectureLab";
import { playSoundboxConfirmChime } from "./lib/audio";
import { verifyMerkleProofOffline } from "./lib/merkleVerify";
import {
  API_BASE,
  analyzeInvoiceAndCliff,
  analyzeWhatsAppBill,
  disburseToSupplier,
  eraseDpdpOptional,
  exerciseCoolingOffExit,
  fetchAuditIntegrity,
  fetchDpdp,
  fetchFixtureFile,
  fetchHealth,
  fetchMerchants,
  fetchMerkleProof,
  fetchSignedDlgDisclosure,
  resetAllState,
  runAdversarialDrills,
  runIsolatedBenchmark,
  runStressTest,
  updateDpdpConsent,
  uploadCustomMerchantCsv,
} from "./lib/api";

type Tab = "AUTOPILOT" | "BILLS" | "SETTLEMENT" | "RISK_LAB" | "SYS_LAB";

export default function App() {
  const [tab, setTab] = useState<Tab>("AUTOPILOT");
  const [health, setHealth] = useState<Record<string, unknown> | null>(null);
  const [merchants, setMerchants] = useState<Array<Record<string, unknown>>>([]);
  const [selectedId, setSelectedId] = useState("M0000");
  const [openingCash, setOpeningCash] = useState(55000);

  const [analysis, setAnalysis] = useState<Record<string, unknown> | null>(null);
  const [lastFile, setLastFile] = useState<File | null>(null);
  const [stackMode, setStackMode] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [waInput, setWaInput] = useState(
    "Bhai Sharma ji, MPD-2026-9012 ka Rs 1,62,000 2026-12-19 tak bhej dena, 4 din mein doge toh 2% cash discount milega, GSTIN 07AABCM4821K1ZH"
  );

  const [disbursalRes, setDisbursalRes] = useState<Record<string, unknown> | null>(null);
  const [coolingOffRes, setCoolingOffRes] = useState<Record<string, unknown> | null>(null);

  // Risk & DLG Lab
  const [demandShock, setDemandShock] = useState(-30);
  const [inflationShock, setInflationShock] = useState(15);
  const [p2mBoost, setP2mBoost] = useState(0);
  const [stressRes, setStressRes] = useState<Record<string, unknown> | null>(null);
  const [dlgDisclosure, setDlgDisclosure] = useState<Record<string, unknown> | null>(null);
  const [benchmarkRes, setBenchmarkRes] = useState<Record<string, unknown> | null>(null);
  const [drillsRes, setDrillsRes] = useState<Record<string, unknown> | null>(null);
  const [merkleStatus, setMerkleStatus] = useState("");

  // Paytm Executive P&L Rollup Calculator sliders
  const [adoptionPct, setAdoptionPct] = useState(12);
  const [monthlyTurnInr, setMonthlyTurnInr] = useState(110000);

  // Drawers
  const [dpdpOpen, setDpdpOpen] = useState(false);
  const [dpdpData, setDpdpData] = useState<Record<string, unknown> | null>(null);
  const [presenterOpen, setPresenterOpen] = useState(false);

  const loadCore = useCallback(async () => {
    try {
      const [h, m, st, dlg] = await Promise.all([
        fetchHealth(),
        fetchMerchants(),
        runStressTest(-30, 15, 0),
        fetchSignedDlgDisclosure(),
      ]);
      setHealth(h);
      setMerchants(m);
      setStressRes(st);
      setDlgDisclosure(dlg);
      setErrorMsg("");
    } catch {
      setErrorMsg("Backend offline. Run .\start_backend.ps1 to boot FastAPI on port 8000.");
    }
  }, []);

  useEffect(() => {
    loadCore();
  }, [loadCore]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === "s") {
        e.preventDefault();
        setPresenterOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const activeMerchant = merchants.find((m) => String(m.merchant_id) === selectedId) || merchants[0];
  const activeUw = activeMerchant?.underwriting_summary as Record<string, unknown> | undefined;

  const runInvoiceAnalysis = async (file: File, stack = stackMode) => {
    setLoading(true);
    setErrorMsg("");
    setLastFile(file);
    try {
      const res = await analyzeInvoiceAndCliff({
        merchantId: selectedId,
        openingCash,
        demandShockPct: 0,
        stackWithExisting: stack,
        file,
      });
      setAnalysis(res);
      setDisbursalRes(null);
      setCoolingOffRes(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to parse GST PDF");
    } finally {
      setLoading(false);
    }
  };

  const handleUploadCustomCsv = async (file: File) => {
    setLoading(true);
    setErrorMsg("");
    try {
      const res = await uploadCustomMerchantCsv({
        file,
        shopName: file.name.replace(/\.csv$/i, "").replace(/_/g, " "),
        segment: "KIRANA_WHOLESALE",
        tenureMonths: 8,
      });
      await loadCore();
      setSelectedId(String(res.merchant.merchant_id));
      setOpeningCash(Number(res.merchant.opening_cash || 40000));
      setAnalysis(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "CSV upload failed");
    } finally {
      setLoading(false);
    }
  };

  const handleDisburseOffer = async (offer: Record<string, unknown>) => {
    if (!inv) return;
    setLoading(true);
    setErrorMsg("");
    try {
      const idemKey = `disb-${selectedId}-${String(inv.invoice_no)}-${String(offer.lender_re_name)}`;
      const res = await disburseToSupplier(
        {
          merchant_id: selectedId,
          lender_re_name: offer.lender_re_name,
          supplier_name: inv.supplier_name,
          supplier_gstin: inv.supplier_gstin,
          supplier_bank_beneficiary: inv.supplier_bank_beneficiary,
          invoice_no: inv.invoice_no,
          sanctioned_drawdown_inr: offer.sanctioned_drawdown_inr,
          tenor_days: offer.tenor_days,
          interest_rate_pa_pct: offer.interest_rate_pa_pct,
          processing_fee_inr: offer.processing_fee_inr,
          interest_cost_inr: offer.interest_cost_inr,
          total_credit_cost_inr: offer.total_credit_cost_inr,
          kfs_all_in_apr_pct: offer.kfs_all_in_apr_pct,
          cooling_off_period_days: offer.cooling_off_period_days,
          optimal_flex_sweep_pct: offer.optimal_flex_sweep_pct,
          early_discount_savings_inr: offer.early_discount_savings_inr,
          net_merchant_profit_inr: offer.net_merchant_profit_inr,
        },
        idemKey
      );
      setDisbursalRes(res);
      playSoundboxConfirmChime();
      setDlgDisclosure(await fetchSignedDlgDisclosure());
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Disbursal failed");
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyLatestMerkleOffline = async () => {
    const info = await fetchAuditIntegrity();
    const recent = (info.recent_events as Array<Record<string, unknown>>) || [];
    if (!recent.length) {
      setMerkleStatus("No ledger events yet. Run Autopilot or parse a bill first.");
      return;
    }
    const evId = Number(recent[0].event_id);
    const proof = await fetchMerkleProof(evId);
    const check = await verifyMerkleProofOffline(proof.leaf_hash, proof.proof_path, proof.merkle_root);
    setMerkleStatus(
      check.valid
        ? `VERIFIED OFFLINE IN BROWSER WEB CRYPTO (Event #${evId}, Depth=${proof.proof_path.length}, Root=${check.computedRoot.slice(0, 18)}...)`
        : "MERKLE PROOF FAILED"
    );
  };

  const fMetrics = health?.forecaster_metrics as Record<string, unknown> | undefined;
  const uMetrics = health?.underwriter_metrics as Record<string, unknown> | undefined;
  const modelBench = uMetrics?.model_benchmark as Record<string, unknown> | undefined;
  const inv = analysis?.invoice as Record<string, unknown> | undefined;
  const cliff = analysis?.cashflow_cliff as Record<string, unknown> | undefined;
  const offersObj = analysis?.rbi_para6_offers as Record<string, unknown> | undefined;
  const offers = (offersObj?.rbi_para6_unbiased_marketplace_offers as Array<Record<string, unknown>>) || [];
  const shield = analysis?.slow_day_shield_comparison as Record<string, unknown> | undefined;
  const telemetry = analysis?.telemetry as Record<string, unknown> | undefined;
  const dlgPayload = dlgDisclosure?.payload as Record<string, unknown> | undefined;

  // Paytm P&L Rollup Math (anchored to Q2 FY27 1.64 Cr Soundboxes -> 38L addressable >=Rs.1.5L/mo stores)
  const activeCreditStores = Math.round(3800000 * (adoptionPct / 100));
  const annualDisbursedCr = Math.round((activeCreditStores * monthlyTurnInr * 12) / 1e7);
  const paytmDistRevCr = Math.round(annualDisbursedCr * 0.025);

  return (
    <div className="min-h-screen bg-[#F5F7FA] text-[#102A43] flex flex-col">
      {/* AUTHENTIC PAYTM FOR BUSINESS NAVBAR - ZERO DEMO BARS */}
      <header className="sticky top-0 z-30 h-16 bg-white border-b border-slate-200 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
        <div className="max-w-6xl mx-auto h-full px-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6">
            <PaytmGallaLogo />
            <nav className="hidden md:flex items-center gap-1.5">
              {([
                ["AUTOPILOT", "Overview & Autopilot"],
                ["BILLS", "Supplier Bills & Credit"],
                ["SETTLEMENT", "Split Settlement & MDR"],
                ["RISK_LAB", "Risk & DLG Lab"],
                ["SYS_LAB", "Systems & Infra"],
              ] as Array<[Tab, string]>).map(([k, label]) => (
                <button
                  key={k}
                  type="button"
                  onClick={() => setTab(k)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                    tab === k ? "bg-[#EEF7FD] text-[#002970]" : "text-slate-600 hover:text-[#002970]"
                  }`}
                >
                  {label}
                </button>
              ))}
            </nav>
          </div>

          <div className="flex items-center gap-2.5">
            <select
              value={selectedId}
              onChange={(e) => {
                const id = e.target.value;
                setSelectedId(id);
                const found = merchants.find((m) => String(m.merchant_id) === id);
                if (found) setOpeningCash(Number(found.opening_cash || 55000));
                setAnalysis(null);
                setDisbursalRes(null);
              }}
              className="rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-bold text-[#002970]"
            >
              {merchants.map((m) => (
                <option key={String(m.merchant_id)} value={String(m.merchant_id)}>
                  {String(m.shop_name)}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={async () => {
                setDpdpOpen(true);
                setDpdpData(await fetchDpdp());
              }}
              className="px-3.5 py-1.5 rounded-full bg-[#002970] text-white text-xs font-bold hover:bg-[#001F54]"
            >
              DPDP Vault
            </button>
          </div>
        </div>
      </header>

      {/* MOBILE / NARROW-VIEWPORT TAB STRIP (125%-150% ZOOM SAFE) */}
      <div className="md:hidden bg-white border-b border-slate-200 px-4 py-2 overflow-x-auto">
        <div className="flex items-center gap-1.5 min-w-max">
          {([
            ["AUTOPILOT", "Overview & Autopilot"],
            ["BILLS", "Supplier Bills & Credit"],
            ["SETTLEMENT", "Split Settlement & MDR"],
            ["RISK_LAB", "Risk & DLG Lab"],
            ["SYS_LAB", "Systems & Infra"],
          ] as Array<[Tab, string]>).map(([k, label]) => (
            <button
              key={k}
              type="button"
              onClick={() => setTab(k)}
              className={`px-3 py-1.5 rounded-lg text-xs font-bold whitespace-nowrap transition ${
                tab === k ? "bg-[#EEF7FD] text-[#002970]" : "text-slate-600 hover:text-[#002970]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <ErrorBoundary>
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 py-6 space-y-5">
        {errorMsg && (
          <div className="rounded-xl bg-red-50 border border-red-200 px-4 py-3 text-xs font-bold text-[#D92D20]">
            {errorMsg}
          </div>
        )}

        {/* TAB 1: OVERVIEW & AUTOPILOT (Zero Clutter, Immediate USP!) */}
        {tab === "AUTOPILOT" && activeMerchant && (
          <div className="space-y-5">
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="rounded-2xl bg-white border border-slate-200 p-4">
                <p className="text-[11px] font-bold uppercase text-slate-500">Opening Soundbox Cash</p>
                <div className="mt-1 flex items-center gap-1">
                  <span className="text-lg font-extrabold text-[#002970]">Rs.</span>
                  <input
                    type="number"
                    value={openingCash}
                    onChange={(e) => setOpeningCash(Math.max(0, Number(e.target.value)))}
                    className="w-28 text-xl font-extrabold text-[#002970] border-b border-slate-300 focus:outline-none"
                  />
                </div>
              </div>
              <div className="rounded-2xl bg-white border border-slate-200 p-4">
                <p className="text-[11px] font-bold uppercase text-slate-500">Aaj Ka Safe-to-Spend</p>
                <p className={`mt-1 text-2xl font-extrabold font-mono ${cliff?.cliff_detected ? "text-[#D92D20]" : "text-[#00B976]"}`}>
                  Rs.{Number(cliff ? cliff.safe_to_spend_today_inr : activeMerchant.baseline_safe_to_spend_inr).toLocaleString("en-IN")}
                </p>
              </div>
              <div className="rounded-2xl bg-white border border-slate-200 p-4">
                <p className="text-[11px] font-bold uppercase text-slate-500">
                  Pre-Approved Line {Boolean(activeUw?.cold_start_cap_applied) ? "(Cold-Start 50%)" : ""}
                </p>
                <p className="mt-1 text-2xl font-extrabold font-mono text-[#002970]">
                  Rs.{Number(activeUw?.pre_approved_limit_inr || 0).toLocaleString("en-IN")}
                </p>
              </div>
              <div className="rounded-2xl bg-white border border-slate-200 p-4">
                <p className="text-[11px] font-bold uppercase text-slate-500">Verified Paytm P2M Share</p>
                <p className="mt-1 text-2xl font-extrabold font-mono text-[#0284C7]">
                  {(Number(activeMerchant.p2m_share || 0) * 100).toFixed(1)}%
                </p>
              </div>
            </div>

            {Boolean(analysis?.soundbox_morning_brief || activeMerchant.soundbox_morning_brief) && (
              <div className="rounded-2xl bg-[#EEF7FD] border border-[#BAE6FD] px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-start gap-3">
                  <span className="mt-0.5 px-2.5 py-1 rounded-lg bg-[#002970] text-white font-mono text-[10px] font-extrabold uppercase">
                    AI Soundbox Brief
                  </span>
                  <p className="text-xs sm:text-sm font-semibold text-[#002970]">
                    {String(((analysis?.soundbox_morning_brief || activeMerchant.soundbox_morning_brief) as Record<string, unknown>).hinglish_brief)}
                  </p>
                </div>
                <span className="text-[11px] font-mono font-bold text-[#0284C7]">1.64 Cr Counter OS</span>
              </div>
            )}

            <AutopilotDaemonPanel merchantId={selectedId} onExecuted={loadCore} />
          </div>
        )}

        {/* TAB 2: SUPPLIER BILLS, 14-DAY CONFORMAL CLIFF & RBI PARA 6 CREDIT */}
        {tab === "BILLS" && activeMerchant && (
          <div className="space-y-5">
            <div className="rounded-2xl bg-white border border-slate-200 p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-[#0284C7]">Real Raw Artifact Ingestion (PDF / Hinglish WhatsApp / Custom CSV)</p>
                  <h2 className="text-base font-extrabold text-[#002970]">Wholesale GST Invoice Forensics &amp; Cash-Discount Hunter</h2>
                </div>
                {telemetry && (
                  <span className="font-mono text-[11px] font-bold px-2.5 py-1 rounded-full bg-emerald-50 text-[#065F46] border border-emerald-200">
                    Parse {String(telemetry.pdf_parse_ms)}ms | ML {String(telemetry.ml_inference_ms)}ms | LLM Calls: 0
                  </span>
                )}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
                <div className="md:col-span-8 rounded-xl bg-[#F5F7FA] border border-dashed border-slate-300 p-4 space-y-3">
                  <div className="flex flex-wrap items-center gap-3">
                    <input
                      type="file"
                      accept="application/pdf"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) runInvoiceAnalysis(f);
                      }}
                      className="text-xs text-slate-600 file:mr-3 file:py-2 file:px-3.5 file:rounded-xl file:border-0 file:bg-[#002970] file:text-white file:font-bold"
                    />
                    <label className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                      <input type="checkbox" checked={stackMode} onChange={(e) => setStackMode(e.target.checked)} />
                      Stack multiple invoices
                    </label>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" disabled={loading} onClick={async () => runInvoiceAnalysis(await fetchFixtureFile("01_metro_pharma_gst_invoice.pdf"))} className="px-3 py-1.5 rounded-lg bg-[#00BAF2] text-white text-xs font-bold">
                      Metro Pharma PDF (Rs.1.69L, 2% Disc)
                    </button>
                    <button type="button" disabled={loading} onClick={async () => runInvoiceAnalysis(await fetchFixtureFile("02_apex_electronics_gst_invoice.pdf"))} className="px-3 py-1.5 rounded-lg bg-white text-[#002970] text-xs font-bold border border-slate-300">
                      Apex Electronics PDF (Rs.1.89L)
                    </button>
                    <button type="button" disabled={loading || !lastFile} onClick={() => lastFile && runInvoiceAnalysis(lastFile, false)} className="px-3 py-1.5 rounded-lg bg-red-50 text-[#D92D20] text-xs font-bold border border-red-200 disabled:opacity-40">
                      Re-Upload Same PDF (SHA-256 Block)
                    </button>
                  </div>
                </div>

                <div className="md:col-span-4 rounded-xl bg-[#F8FAFC] border border-slate-200 p-4 space-y-2">
                  <p className="text-xs font-bold text-[#002970]">Upload Custom Shop CSV</p>
                  <p className="text-[11px] text-slate-500">Supports 14-day cold-start stores with automatic 50% cap.</p>
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) handleUploadCustomCsv(f);
                    }}
                    className="block w-full text-xs text-slate-600 file:mr-2 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:bg-[#EEF7FD] file:text-[#002970] file:font-bold"
                  />
                </div>
              </div>

              <div className="rounded-xl bg-[#F8FAFC] border border-slate-200 p-3.5 flex flex-col sm:flex-row gap-2.5 items-stretch sm:items-center">
                <input
                  value={waInput}
                  onChange={(e) => setWaInput(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-[#102A43]"
                />
                <button
                  type="button"
                  disabled={loading}
                  onClick={async () => {
                    setLoading(true);
                    setErrorMsg("");
                    try {
                      setAnalysis(await analyzeWhatsAppBill(selectedId, openingCash, waInput));
                      setDisbursalRes(null);
                      setCoolingOffRes(null);
                    } catch (err) {
                      setErrorMsg(err instanceof Error ? err.message : "WhatsApp parse failed");
                    } finally {
                      setLoading(false);
                    }
                  }}
                  className="px-4 py-2 rounded-lg bg-[#002970] text-white text-xs font-bold whitespace-nowrap"
                >
                  Parse Hinglish WhatsApp Bill
                </button>
              </div>

              {inv && (
                <div className={`rounded-xl border p-4 text-xs grid grid-cols-1 md:grid-cols-4 gap-3 ${
                  (inv.deduplication as Record<string, unknown>)?.duplicate_detected ? "bg-red-50 border-red-300" : "bg-[#F8FAFC] border-slate-200"
                }`}>
                  <div>
                    <p className="text-slate-500 font-semibold">Supplier &amp; Mod-36 GSTIN</p>
                    <p className="font-bold text-[#002970] mt-0.5">{String(inv.supplier_name)}</p>
                    <p className={`font-mono text-[11px] font-bold ${(inv.gstin_validation as Record<string, unknown>)?.valid_mod36_checksum ? "text-[#0F766E]" : "text-[#D92D20]"}`}>
                      {String(inv.supplier_gstin)} ({(inv.gstin_validation as Record<string, unknown>)?.valid_mod36_checksum ? "Mod-36 OK" : "MOD-36 INVALID"})
                    </p>
                  </div>
                  <div>
                    <p className="text-slate-500 font-semibold">Invoice Total &amp; Due Date</p>
                    <p className="font-mono font-extrabold text-sm text-[#002970] mt-0.5">Rs.{Number(inv.amount_inr).toLocaleString("en-IN")}</p>
                    <p className="font-mono text-[11px] text-slate-600">Due: {String(inv.due_date)}</p>
                  </div>
                  <div>
                    <p className="text-slate-500 font-semibold">Early Cash-Discount Savings</p>
                    <p className="font-mono font-extrabold text-sm text-[#00B976] mt-0.5">
                      Rs.{Number(inv.early_payment_savings_inr).toLocaleString("en-IN")} ({String(inv.early_payment_discount_pct)}%)
                    </p>
                    <p className="text-[11px] text-slate-600">Within {String(inv.early_payment_window_days)} days</p>
                  </div>
                  <div>
                    <p className="text-slate-500 font-semibold">SHA-256 Duplicate Guard</p>
                    <p className={`font-extrabold mt-0.5 ${(inv.deduplication as Record<string, unknown>)?.duplicate_detected ? "text-[#D92D20]" : "text-[#0F766E]"}`}>
                      {String((inv.deduplication as Record<string, unknown>)?.reason)}
                    </p>
                  </div>
                </div>
              )}
            </div>

            {cliff && (
              <CashflowFanChart
                days={(cliff.forecast_14d as Array<{
                  date: string; day_offset: number; p10_inflow_inr: number; p50_inflow_inr: number;
                  p90_inflow_inr: number; payable_due_inr: number; projected_p10_balance_inr: number; projected_p50_balance_inr: number;
                }>) || []}
                cliffDate={(cliff.cliff_date as string) || null}
                stackedCount={Number(cliff.stacked_invoice_count || 1)}
              />
            )}

            {disbursalRes && (
              <div className="rounded-2xl bg-emerald-50 border-2 border-emerald-300 p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-xs font-extrabold uppercase text-[#065F46]">Direct-to-Supplier End-Use Disbursal Executed (Zero LSP Pool)</p>
                    <h3 className="text-base font-extrabold text-[#002970]">
                      Loan {String((disbursalRes.disbursal as Record<string, unknown>).loan_id)} · Rs.
                      {Number((disbursalRes.disbursal as Record<string, unknown>).sanctioned_drawdown_inr).toLocaleString("en-IN")} paid to{" "}
                      {String((disbursalRes.disbursal as Record<string, unknown>).supplier_name)}
                    </h3>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <a href={`${API_BASE}${String(disbursalRes.kfs_pdf_url)}`} target="_blank" rel="noreferrer" className="px-4 py-2 rounded-xl bg-[#002970] text-white text-xs font-bold">
                      Download Signed RBI KFS PDF
                    </a>
                    <button
                      type="button"
                      onClick={async () => {
                        const lid = String((disbursalRes.disbursal as Record<string, unknown>).loan_id);
                        setCoolingOffRes(await exerciseCoolingOffExit(lid, 1));
                        setDlgDisclosure(await fetchSignedDlgDisclosure());
                      }}
                      className="px-4 py-2 rounded-xl bg-white border border-slate-300 text-[#002970] text-xs font-bold"
                    >
                      Exercise 3-Day Penalty-Free Cooling-Off Exit
                    </button>
                  </div>
                </div>
                {coolingOffRes && (
                  <p className="text-xs font-bold text-[#065F46] bg-white rounded-lg border border-emerald-200 p-3">
                    Cooling-Off Exit Confirmed (Rs.0 Penalty): 1-day pro-rata interest = Rs.
                    {String((coolingOffRes.cooling_off_calculation as Record<string, unknown>).proportionate_interest_inr)} | Total Exit Payoff = Rs.
                    {Number((coolingOffRes.cooling_off_calculation as Record<string, unknown>).total_exit_payoff_inr).toLocaleString("en-IN")}
                  </p>
                )}
              </div>
            )}

            {offers.length > 0 && (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                <div className="lg:col-span-7 rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-base font-extrabold text-[#002970]">RBI Para 6 Unbiased Multi-Lender KFS Marketplace</h3>
                    <span className="font-mono text-xs font-bold text-[#D92D20] bg-red-50 px-2.5 py-1 rounded-lg border border-red-200">
                      Gap: Rs.{Number(cliff?.working_capital_gap_inr || 0).toLocaleString("en-IN")}
                    </span>
                  </div>
                  <div className="space-y-2.5">
                    {offers.map((o) => (
                      <div key={String(o.lender_re_name)} className="rounded-xl border border-slate-200 p-3.5 flex flex-wrap items-center justify-between gap-3">
                        <div>
                          <p className="text-sm font-bold text-[#002970]">{String(o.lender_re_name)}</p>
                          <p className="text-[11px] text-slate-600 font-mono">
                            KFS APR: {String(o.kfs_all_in_apr_pct)}% | Flex-EDI: {String(o.optimal_flex_sweep_pct)}% | Cooling-Off: {String(o.cooling_off_period_days)}d
                          </p>
                        </div>
                        <div className="flex items-center gap-3">
                          <div className="text-right">
                            <p className="text-[11px] text-slate-500">14d Cost: Rs.{Number(o.total_credit_cost_inr).toLocaleString("en-IN")}</p>
                            <p className={`font-mono text-sm font-extrabold ${Number(o.net_merchant_profit_inr) >= 0 ? "text-[#00B976]" : "text-slate-700"}`}>
                              Net: {Number(o.net_merchant_profit_inr) >= 0 ? "+" : ""}Rs.{Number(o.net_merchant_profit_inr).toLocaleString("en-IN")}
                            </p>
                          </div>
                          <button
                            type="button"
                            disabled={loading || !Boolean(inv?.direct_to_supplier_disbursal_eligible)}
                            onClick={() => handleDisburseOffer(o)}
                            className="px-3.5 py-2 rounded-xl bg-[#00BAF2] hover:bg-[#00A2D6] text-white text-xs font-bold disabled:opacity-40"
                          >
                            Pay Supplier
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {shield && (
                  <div className="lg:col-span-5 rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
                    <h3 className="text-base font-extrabold text-[#002970]">Flex-EDI Slow-Day Shield vs. Rigid Flat EDI</h3>
                    <div className="max-h-56 overflow-y-auto rounded-xl border border-slate-200">
                      <table className="w-full text-xs">
                        <thead className="bg-[#002970] text-white">
                          <tr>
                            <th className="p-2 text-left">Day</th>
                            <th className="p-2 text-right">Sales</th>
                            <th className="p-2 text-right">Rigid EDI</th>
                            <th className="p-2 text-right">Galla Flex</th>
                          </tr>
                        </thead>
                        <tbody>
                          {((shield.schedule_preview as Array<Record<string, unknown>>) || []).slice(0, 8).map((row) => (
                            <tr key={String(row.day)} className={`border-t border-slate-200 ${row.slow_day_shield_active ? "bg-emerald-50 font-bold" : ""}`}>
                              <td className="p-2 font-mono">D{String(row.day)}</td>
                              <td className="p-2 text-right font-mono">Rs.{Number(row.daily_sales_inr).toLocaleString("en-IN")}</td>
                              <td className="p-2 text-right font-mono text-[#D92D20]">Rs.{Number(row.rigid_edi_deducted_inr).toLocaleString("en-IN")}</td>
                              <td className="p-2 text-right font-mono text-[#00B976]">
                                {row.slow_day_shield_active ? "Rs.0 (SHIELDED)" : `Rs.${Number(row.flex_sweep_deducted_inr).toLocaleString("en-IN")}`}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* TAB 5: DISTRIBUTED SYSTEMS & INFRASTRUCTURE LAB */}
        {tab === "SYS_LAB" && <SystemsArchitectureLab merchantId={selectedId} />}

        {/* TAB 3: SPLIT SETTLEMENT, NPCI MDR ARBITRAGE & ULI GATEWAY */}
        {tab === "SETTLEMENT" && <SplitSettlementAndMdrPanel merchantId={selectedId} />}

        {/* TAB 4: PRINCIPAL ENGINEER RISK, DLG & PAYTM P&L LAB */}
        {tab === "RISK_LAB" && (
          <div className="space-y-5">
            {/* Paytm Annual P&L Rollup Calculator */}
            <div className="rounded-2xl bg-[#002970] text-white p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-[#7DD3FC]">Paytm Q2 FY27 Boardroom P&amp;L Rollup (1.64 Cr Soundboxes · 38L Addressable)</p>
                  <h2 className="text-lg font-extrabold">Illustrative 12-24 Month Capital-Light Distribution Upside</h2>
                </div>
                <span className="font-mono text-xs px-2.5 py-1 rounded-full bg-white/10">Zero New NBFC Licence</span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-center">
                <div className="md:col-span-6 space-y-3 text-xs">
                  <div>
                    <div className="flex justify-between font-bold">
                      <span>Eligible Storefront Adoption (of 38L &gt;= Rs.1.5L/mo Soundboxes)</span>
                      <span className="font-mono text-[#7DD3FC]">{adoptionPct}%</span>
                    </div>
                    <input type="range" min={5} max={20} step={1} value={adoptionPct} onChange={(e) => setAdoptionPct(Number(e.target.value))} className="w-full" />
                  </div>
                  <div>
                    <div className="flex justify-between font-bold">
                      <span>Avg Monthly Invoice Credit Turn per Store</span>
                      <span className="font-mono text-[#7DD3FC]">Rs.{monthlyTurnInr.toLocaleString("en-IN")}</span>
                    </div>
                    <input type="range" min={60000} max={200000} step={10000} value={monthlyTurnInr} onChange={(e) => setMonthlyTurnInr(Number(e.target.value))} className="w-full" />
                  </div>
                </div>
                <div className="md:col-span-6 grid grid-cols-3 gap-3 text-center">
                  <div className="rounded-xl bg-white/10 p-3">
                    <p className="text-[10px] uppercase text-sky-200">Active Credit Stores</p>
                    <p className="font-mono text-lg font-extrabold">{(activeCreditStores / 1e5).toFixed(2)} L</p>
                  </div>
                  <div className="rounded-xl bg-white/10 p-3">
                    <p className="text-[10px] uppercase text-sky-200">Annual Disbursed</p>
                    <p className="font-mono text-lg font-extrabold">Rs.{annualDisbursedCr.toLocaleString("en-IN")} Cr</p>
                  </div>
                  <div className="rounded-xl bg-[#00B976] p-3">
                    <p className="text-[10px] uppercase text-emerald-50">Paytm Take (~2.5%)</p>
                    <p className="font-mono text-lg font-extrabold">Rs.{paytmDistRevCr.toLocaleString("en-IN")} Cr/yr</p>
                  </div>
                </div>
              </div>
            </div>

            {/* Walk-Forward Scorecard */}
            <div className="rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-base font-extrabold text-[#002970]">Chronological Backtest Scorecard (108,000 Merchant-Days)</h3>
                <span className="font-mono text-xs px-2.5 py-1 rounded-full bg-[#EEF7FD] text-[#002970] font-bold">
                  Cached Boot: {String(health?.boot_load_ms || "-")}ms
                </span>
              </div>
              <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
                <div className="rounded-xl bg-[#F5F7FA] border border-slate-200 p-3">
                  <p className="text-[10px] font-bold uppercase text-slate-500">TCP Coverage</p>
                  <p className="font-mono text-lg font-extrabold text-[#002970]">{(Number(fMetrics?.tcp_calibrated_coverage || 0) * 100).toFixed(2)}%</p>
                </div>
                <div className="rounded-xl bg-[#F5F7FA] border border-slate-200 p-3">
                  <p className="text-[10px] font-bold uppercase text-slate-500">Blended ROC-AUC</p>
                  <p className="font-mono text-lg font-extrabold text-[#002970]">{String(uMetrics?.underwriting_roc_auc || "-")}</p>
                </div>
                <div className="rounded-xl bg-[#F5F7FA] border border-slate-200 p-3">
                  <p className="text-[10px] font-bold uppercase text-slate-500">KS-Statistic</p>
                  <p className="font-mono text-lg font-extrabold text-[#002970]">{String(uMetrics?.ks_statistic || "-")}</p>
                </div>
                <div className="rounded-xl bg-[#F5F7FA] border border-slate-200 p-3">
                  <p className="text-[10px] font-bold uppercase text-slate-500">Brier / ECE</p>
                  <p className="font-mono text-sm font-extrabold text-[#002970] mt-1">{String(uMetrics?.brier_score || "-")} / {String(uMetrics?.expected_calibration_error || "-")}</p>
                </div>
                <div className="rounded-xl bg-[#F5F7FA] border border-slate-200 p-3">
                  <p className="text-[10px] font-bold uppercase text-slate-500">GBDT vs Logistic</p>
                  <p className="font-mono text-xs font-extrabold text-[#002970] mt-1">{String(modelBench?.calibrated_gbdt_roc_auc || "-")} / {String(modelBench?.logistic_baseline_roc_auc || "-")}</p>
                </div>
                <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3">
                  <p className="text-[10px] font-bold uppercase text-[#065F46]">Portfolio EL</p>
                  <p className="font-mono text-lg font-extrabold text-[#00B976]">{String(uMetrics?.portfolio_expected_loss_pct || "-")}%</p>
                </div>
              </div>
            </div>

            {/* Macro Stress Test + Attributions */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              <div className="lg:col-span-6 rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
                <h3 className="text-base font-extrabold text-[#002970]">Live Portfolio Macro Stress-Test (&lt;5% DLG)</h3>
                <div className="space-y-2.5 text-xs">
                  <div>
                    <div className="flex justify-between font-bold"><span>Demand Shock</span><span className="font-mono text-[#D92D20]">{demandShock}%</span></div>
                    <input type="range" min={-35} max={10} step={5} value={demandShock} onChange={async (e) => { const v = Number(e.target.value); setDemandShock(v); setStressRes(await runStressTest(v, inflationShock, p2mBoost)); }} className="w-full" />
                  </div>
                  <div>
                    <div className="flex justify-between font-bold"><span>Supplier Inflation</span><span className="font-mono text-[#002970]">+{inflationShock}%</span></div>
                    <input type="range" min={0} max={20} step={5} value={inflationShock} onChange={async (e) => { const v = Number(e.target.value); setInflationShock(v); setStressRes(await runStressTest(demandShock, v, p2mBoost)); }} className="w-full" />
                  </div>
                  <div>
                    <div className="flex justify-between font-bold"><span>P2M MDR Migration Boost</span><span className="font-mono text-[#00B976]">+{p2mBoost}%</span></div>
                    <input type="range" min={0} max={30} step={5} value={p2mBoost} onChange={async (e) => { const v = Number(e.target.value); setP2mBoost(v); setStressRes(await runStressTest(demandShock, inflationShock, v)); }} className="w-full" />
                  </div>
                </div>
                {stressRes && (
                  <div className="grid grid-cols-2 gap-3 pt-1">
                    <div className="rounded-xl bg-red-50 border border-red-200 p-3.5">
                      <p className="text-[10px] font-bold uppercase text-[#D92D20]">Naive Static EL</p>
                      <p className="font-mono text-2xl font-extrabold text-[#D92D20]">{String(stressRes.naive_static_el_pct)}%</p>
                    </div>
                    <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3.5">
                      <p className="text-[10px] font-bold uppercase text-[#065F46]">Galla Optimized EL</p>
                      <p className="font-mono text-2xl font-extrabold text-[#00B976]">{String(stressRes.optimized_expected_loss_pct)}%</p>
                    </div>
                  </div>
                )}
              </div>

              <div className="lg:col-span-6 rounded-2xl bg-white border border-slate-200 p-5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <h3 className="text-base font-extrabold text-[#002970]">Exact Additive Cash-Flow PD Attributions</h3>
                  <span className="font-mono text-[11px] text-slate-500">err={String(activeUw?.additivity_check_error ?? 0)}</span>
                </div>
                {((activeUw?.exact_feature_attributions as Array<Record<string, unknown>>) || []).map((drv) => (
                  <div key={String(drv.feature)} className="text-xs space-y-1">
                    <div className="flex justify-between">
                      <span className="font-semibold text-slate-700">{String(drv.label)}</span>
                      <span className="font-mono font-bold text-[#002970]">
                        {Number(drv.log_odds_impact) >= 0 ? "+" : ""}{Number(drv.log_odds_impact).toFixed(3)}
                      </span>
                    </div>
                    <div className="h-2 bg-slate-200 rounded-full overflow-hidden">
                      <div className={`h-full ${Number(drv.log_odds_impact) > 0 ? "bg-[#D92D20]" : "bg-[#00B976]"}`} style={{ width: `${Math.min(100, Math.abs(Number(drv.log_odds_impact)) * 35)}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Systems Proof Wall: 5 Adversarial Drills + 500-Req Bench + Offline Merkle + Para 23 Disclosure */}
            <div className="rounded-2xl bg-white border border-slate-200 p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-base font-extrabold text-[#002970]">Google &amp; Paytm Systems Verification Wall</h3>
                {dlgPayload && (
                  <button
                    type="button"
                    onClick={() => {
                      const blob = new Blob([JSON.stringify(dlgDisclosure, null, 2)], { type: "application/json" });
                      const url = URL.createObjectURL(blob);
                      const a = document.createElement("a");
                      a.href = url;
                      a.download = "rbi_para23_monthly_dlg_disclosure_signed.json";
                      a.click();
                      URL.revokeObjectURL(url);
                    }}
                    className="text-xs font-bold text-[#0284C7] hover:underline"
                  >
                    Download Signed RBI Para 23 Monthly DLG JSON ({String(dlgPayload.dlg_set_id)})
                  </button>
                )}
              </div>
              <div className="flex flex-wrap gap-2.5">
                <button type="button" onClick={async () => setDrillsRes(await runAdversarialDrills())} className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-bold">
                  Run 5 Live Adversarial Fault-Injection Drills
                </button>
                <button type="button" onClick={async () => setBenchmarkRes(await runIsolatedBenchmark(500))} className="px-4 py-2 rounded-xl bg-[#002970] text-white text-xs font-bold">
                  Run Isolated 500-Req Benchmark
                </button>
                <button type="button" onClick={handleVerifyLatestMerkleOffline} className="px-4 py-2 rounded-xl bg-[#00BAF2] text-white text-xs font-bold">
                  Verify Latest SQLite WAL Event Offline (Web Crypto Merkle)
                </button>
              </div>
              {drillsRes && (
                <div className="grid grid-cols-1 md:grid-cols-5 gap-2.5">
                  {((drillsRes.drills as Array<Record<string, unknown>>) || []).map((d) => (
                    <div key={String(d.drill_id)} className={`rounded-xl border p-3 text-xs ${d.passed ? "bg-emerald-50 border-emerald-200" : "bg-red-50 border-red-200"}`}>
                      <div className="flex items-center justify-between font-mono text-[10px] font-extrabold">
                        <span className={d.passed ? "text-[#065F46]" : "text-[#D92D20]"}>{d.passed ? "PASS" : "FAIL"}</span>
                        <span className="text-slate-500">{String(d.latency_ms)}ms</span>
                      </div>
                      <p className="font-bold text-[#002970] mt-1 leading-tight">{String(d.drill_id)}</p>
                      <p className="text-[11px] text-slate-600 mt-1">{String(d.observed)}</p>
                    </div>
                  ))}
                </div>
              )}
              {benchmarkRes && (
                <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-3 font-mono text-xs font-bold text-[#065F46]">
                  500-Req Benchmark: p50={String(benchmarkRes.p50_ms)}ms | p95={String(benchmarkRes.p95_ms)}ms | p99={String(benchmarkRes.p99_ms)}ms | {String(benchmarkRes.throughput_rps)} RPS | zero_state_pollution={String((benchmarkRes.isolation_proof as Record<string, unknown>)?.zero_state_pollution)}
                </div>
              )}
              {merkleStatus && (
                <div className="rounded-xl bg-[#EEF7FD] border border-[#BAE6FD] px-4 py-3 font-mono text-xs font-bold text-[#002970]">
                  {merkleStatus}
                </div>
              )}
            </div>
          </div>
        )}
      </main>
      </ErrorBoundary>

      <footer className="bg-white border-t border-slate-200 mt-8">
        <div className="max-w-6xl mx-auto px-4 py-4 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-500">
          <span>Paytm for Business | Galla Autopilot · Multi-Bank Rails (@pthdfc/@ptaxis/@ptsbi/@ptyes) · RBI DLD 2025 &amp; ULI Ready</span>
          <button type="button" onClick={() => setPresenterOpen(true)} className="text-slate-400 hover:text-slate-700 font-mono text-[11px]">
            Sandbox Controls
          </button>
        </div>
        <div className="h-2 w-full bg-[#00BAF2]" />
      </footer>

      {/* DPDP CONSENT VAULT */}
      {dpdpOpen && dpdpData && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex justify-end">
          <div className="w-full max-w-md bg-white h-full shadow-2xl p-5 overflow-y-auto space-y-4">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <div>
                <p className="text-xs font-bold text-[#0284C7]">DPDP Act &amp; RBI DLD 2025 Data Vault</p>
                <h3 className="text-base font-extrabold text-[#002970]">{String(dpdpData.data_localization_region)}</h3>
              </div>
              <button type="button" onClick={() => setDpdpOpen(false)} className="text-xs font-bold text-slate-500">Close</button>
            </div>
            {Object.entries((dpdpData.consents as Record<string, Record<string, unknown>>) || {}).map(([scope, c]) => (
              <label key={scope} className="flex items-start justify-between gap-3 rounded-xl border border-slate-200 p-3 text-xs">
                <div>
                  <p className="font-bold text-[#002970]">{String(c.label)}</p>
                  <p className="font-mono text-[10px] text-slate-500 mt-0.5">Receipt: {String(c.receipt_id)}</p>
                </div>
                <input type="checkbox" checked={Boolean(c.granted)} onChange={async (e) => setDpdpData(await updateDpdpConsent(scope, e.target.checked))} />
              </label>
            ))}
            <button type="button" onClick={async () => setDpdpData(await eraseDpdpOptional())} className="w-full py-2.5 rounded-xl bg-[#002970] text-white text-xs font-bold">
              Erase Raw Uploaded Invoice PDFs (Retains Statutory RBI KFS/DLG Hashes)
            </button>
            <pre className="rounded-xl bg-[#F5F7FA] border border-slate-200 p-3 font-mono text-[11px] overflow-x-auto">
              {JSON.stringify(dpdpData.storage_tiers, null, 2)}
            </pre>
          </div>
        </div>
      )}

      {/* HIDDEN PRESENTER DRAWER (Ctrl+Shift+S) */}
      {presenterOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex justify-end">
          <div className="w-full max-w-sm bg-white h-full shadow-2xl p-5 overflow-y-auto space-y-4">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <div>
                <p className="text-[11px] font-bold uppercase text-[#0284C7]">Hidden Presenter Controls</p>
                <h3 className="text-sm font-extrabold text-[#002970]">Paytm Galla Sandbox (Ctrl+Shift+S)</h3>
              </div>
              <button type="button" onClick={() => setPresenterOpen(false)} className="text-xs font-bold text-slate-500">Close</button>
            </div>
            <div className="space-y-2 text-xs">
              <p className="font-bold text-slate-700">Download Real Test Artifacts</p>
              {[
                ["01_metro_pharma_gst_invoice.pdf", "01. Metro Pharma GST PDF (Rs.1.69L, 2% Disc)"],
                ["02_apex_electronics_gst_invoice.pdf", "02. Apex Electronics GST PDF (Rs.1.89L)"],
                ["03_bharat_kirana_wholesale_invoice.pdf", "03. Bharat Kirana GST PDF (Rs.1.33L, 2.5% Disc)"],
                ["merchant_04_coldstart_18day_sample.csv", "04. Custom 18-Day Cold-Start Shop CSV"],
              ].map(([fn, label]) => (
                <a key={fn} href={`${API_BASE}/api/v1/fixtures/${fn}`} download={fn} className="block font-semibold text-[#0284C7] hover:underline py-0.5">
                  {label}
                </a>
              ))}
            </div>
            <button
              type="button"
              onClick={async () => {
                await resetAllState();
                setAnalysis(null);
                setDisbursalRes(null);
                setCoolingOffRes(null);
                await loadCore();
                setPresenterOpen(false);
              }}
              className="w-full py-2.5 rounded-xl bg-slate-900 text-white text-xs font-bold"
            >
              Reset Deduplicator, Mandate, DLG Tracker &amp; SQLite WAL Ledger
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
