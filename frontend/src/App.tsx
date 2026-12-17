import React, { useCallback, useEffect, useMemo, useState } from "react";
import { AutopilotDaemonPanel } from "./components/AutopilotDaemonPanel";
import { CashflowFanChart } from "./components/CashflowFanChart";
import { SplitSettlementAndMdrPanel } from "./components/SplitSettlementAndMdrPanel";
import { SystemsArchitectureLab } from "./components/SystemsArchitectureLab";
import { TrustAndRiskPanel } from "./components/TrustAndRiskPanel";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { V7GuardrailsPanel } from "./components/V7GuardrailsPanel";
import { OnGroundShieldPanel } from "./components/OnGroundShieldPanel";
import { SoundboxMunimCard } from "./components/SoundboxMunimCard";
import { PipelineRunnerCard } from "./components/PipelineRunnerCard";
import { ScenarioSimulatorBar, ScenarioPresetItem } from "./components/ScenarioSimulatorBar";
import { ZeroDebtAndReminderCard } from "./components/ZeroDebtAndReminderCard";
import { JudgeInspectorDrawer } from "./components/JudgeInspectorDrawer";
import { CashflowPlanPage } from "./components/CashflowPlanPage";
import {
  API_BASE,
  analyzeInvoiceAndCliff,
  disburseToSupplier,
  fetchCollectBeforeCredit,
  fetchCounterpartyCadence,
  fetchFixtureFile,
  fetchHealth,
  fetchMerchants,
  runAutopilotCycle,
  fetchV9Scenarios,
  simulateV9Scenario,
  exportV9ReadinessSummary,
} from "./lib/api";

type Page = "overview" | "plan" | "collections" | "invoices" | "settlement" | "automation" | "engineering" | "governance";
type Dict = Record<string, any>;

const money = (value: unknown, compact = false) => {
  const n = Number(value || 0);
  return new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: compact ? 1 : 0,
    notation: compact ? "compact" : "standard",
  }).format(Number.isFinite(n) ? n : 0);
};

const prettyDate = (value?: string | null) => {
  if (!value) return "Date pending";
  const d = new Date(`${value}T00:00:00`);
  return Number.isNaN(d.getTime()) ? value : d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
};

function Icon({ name, size = 18 }: { name: string; size?: number }) {
  const common = { width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  const paths: Record<string, React.ReactNode> = {
    grid: <><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></>,
    wallet: <><rect x="3" y="6" width="18" height="14" rx="2"/><path d="M3 9h18M16 14h2"/><path d="M6 6V4.8A1.8 1.8 0 0 1 7.8 3H19"/></>,
    file: <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h8"/></>,
    repeat: <><path d="m17 2 4 4-4 4"/><path d="M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4"/><path d="M21 13v2a3 3 0 0 1-3 3H3"/></>,
    sliders: <><path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3"/><path d="M2 14h4M10 8h4M18 16h4"/></>,
    activity: <><path d="M3 12h4l3-8 4 16 3-8h4"/></>,
    shield: <><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/></>,
    arrow: <><path d="M5 12h14M13 6l6 6-6 6"/></>,
    arrowUp: <><path d="M12 19V5M6 11l6-6 6 6"/></>,
    arrowDown: <><path d="M12 5v14M18 13l-6 6-6-6"/></>,
    check: <path d="m5 12 4 4L19 6"/>,
    alert: <><path d="M10.3 3.9 2.4 17.5A2 2 0 0 0 4.1 20h15.8a2 2 0 0 0 1.7-2.5L13.7 3.9a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17h.01"/></>,
    copy: <><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/></>,
    upload: <><path d="M12 16V4M7 9l5-5 5 5"/><path d="M4 20h16"/></>,
    external: <><path d="M14 3h7v7M10 14 21 3"/><path d="M19 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h6"/></>,
    clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
    zap: <path d="m13 2-3 9h7l-6 11 2-9H6l7-11Z"/>,
    menu: <><path d="M4 6h16M4 12h16M4 18h16"/></>,
    close: <><path d="m18 6-12 12M6 6l12 12"/></>,
    bell: <><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/></>,
    spark: <><path d="m12 3 1.6 6.4L20 11l-6.4 1.6L12 19l-1.6-6.4L4 11l6.4-1.6L12 3Z"/><path d="m19 16 .7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7L19 16Z"/></>,
  };
  return <svg {...common} aria-hidden="true">{paths[name] || paths.activity}</svg>;
}

function Pill({ children, tone = "slate" }: { children: React.ReactNode; tone?: "slate" | "green" | "amber" | "red" | "blue" }) {
  const styles = {
    slate: "bg-slate-100 text-slate-600 ring-slate-200",
    green: "bg-emerald-50 text-emerald-700 ring-emerald-200",
    amber: "bg-amber-50 text-amber-800 ring-amber-200",
    red: "bg-rose-50 text-rose-700 ring-rose-200",
    blue: "bg-sky-50 text-sky-700 ring-sky-200",
  };
  return <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-bold tracking-wide ring-1 ring-inset ${styles[tone]}`}>{children}</span>;
}

function Button({ children, onClick, variant = "primary", disabled = false, icon, className = "" }: {
  children: React.ReactNode; onClick?: () => void; variant?: "primary" | "secondary" | "quiet" | "danger"; disabled?: boolean; icon?: string; className?: string;
}) {
  const styles = {
    primary: "bg-[#062B69] text-white shadow-[0_6px_16px_rgba(6,43,105,.14)] hover:bg-[#0A3B87] disabled:bg-slate-300 disabled:shadow-none",
    secondary: "bg-white text-[#15345F] ring-1 ring-inset ring-slate-200 hover:bg-slate-50 disabled:text-slate-300",
    quiet: "bg-transparent text-slate-600 hover:bg-slate-100 disabled:text-slate-300",
    danger: "bg-rose-600 text-white hover:bg-rose-700 disabled:bg-slate-300",
  };
  return <button type="button" onClick={onClick} disabled={disabled} className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold transition disabled:cursor-not-allowed ${styles[variant]} ${className}`}>{icon && <Icon name={icon} size={15}/>} {children}</button>;
}

function SectionHeading({ eyebrow, title, detail, right }: { eyebrow?: string; title: string; detail?: string; right?: React.ReactNode }) {
  return <div className="mb-5 flex flex-wrap items-end justify-between gap-3"><div>{eyebrow && <p className="mb-1.5 text-[10px] font-extrabold uppercase tracking-[.18em] text-sky-700">{eyebrow}</p>}<h2 className="text-xl font-extrabold tracking-tight text-[#122B4D]">{title}</h2>{detail && <p className="mt-1 text-xs text-slate-500">{detail}</p>}</div>{right}</div>;
}

function MetricCard({ label, value, note, icon, tone = "blue" }: { label: string; value: string; note: string; icon: string; tone?: "blue" | "green" | "amber" | "red" }) {
  const tones = { blue: "bg-sky-50 text-sky-700", green: "bg-emerald-50 text-emerald-700", amber: "bg-amber-50 text-amber-700", red: "bg-rose-50 text-rose-700" };
  return <div className="g-card p-4"><div className="flex items-start justify-between gap-3"><p className="text-[10px] font-extrabold uppercase tracking-[.13em] text-slate-500">{label}</p><span className={`flex h-8 w-8 items-center justify-center rounded-xl ${tones[tone]}`}><Icon name={icon} size={16}/></span></div><p className="mt-3 text-[25px] font-extrabold tracking-tight text-[#112B4F]">{value}</p><p className="mt-1 text-[11px] text-slate-500">{note}</p></div>;
}

export default function App() {
  const [page, setPage] = useState<Page>("overview");
  const [mobileNav, setMobileNav] = useState(false);
  const [health, setHealth] = useState<Dict | null>(null);
  const [merchants, setMerchants] = useState<Dict[]>([]);
  const [selectedId, setSelectedId] = useState("M0000");
  const [cadence, setCadence] = useState<Dict | null>(null);
  const [collect, setCollect] = useState<Dict | null>(null);
  const [analysis, setAnalysis] = useState<Dict | null>(null);
  const [cycle, setCycle] = useState<Dict | null>(null);
  const [instruction, setInstruction] = useState<Dict | null>(null);
  const [openingCash, setOpeningCash] = useState(55000);
  const [loading, setLoading] = useState(false);
  const [cycleRunning, setCycleRunning] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reminderOpen, setReminderOpen] = useState(false);
  const [reminderText, setReminderText] = useState("");
  const [selectedOffer, setSelectedOffer] = useState(0);
  const [uploadName, setUploadName] = useState("");
  const [language, setLanguage] = useState<"hinglish" | "english">("hinglish");
  const [scenarioPresets, setScenarioPresets] = useState<ScenarioPresetItem[]>([]);
  const [activeScenarioId, setActiveScenarioId] = useState("NORMAL_CYCLE");
  const [simData, setSimData] = useState<Dict | null>(null);
  const [simBusy, setSimBusy] = useState(false);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [legalOpen, setLegalOpen] = useState(false);

  const loadDashboard = useCallback(async (merchantId = selectedId) => {
    try {
      const [h, allMerchants] = await Promise.all([fetchHealth(), fetchMerchants()]);
      setHealth(h);
      setMerchants(allMerchants);
      const active = allMerchants.find((m: Dict) => String(m.merchant_id) === merchantId) || allMerchants[0];
      if (active) {
        const mid = String(active.merchant_id);
        setSelectedId(mid);
        setOpeningCash(Number(active.opening_cash || 0));
        const [c, cb] = await Promise.all([fetchCounterpartyCadence(mid), fetchCollectBeforeCredit(mid)]);
        setCadence(c);
        setCollect(cb);
      }
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not connect to the Galla API. Start the backend and retry.");
      setHealth(null);
    }
  }, [selectedId]);

  const runScenarioSim = useCallback(async (mid: string, scId: string, lang: "hinglish" | "english", cash?: number) => {
    setSimBusy(true);
    try {
      const res = await simulateV9Scenario({
        merchant_id: mid,
        scenario_id: scId,
        opening_cash_inr: cash,
        mdr_policy_mode: "CURRENT_ZERO_MDR",
        language: lang,
      });
      setSimData(res);
    } catch {
      // Offline handled by primary health banner
    } finally {
      setSimBusy(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard("M0000");
    fetchV9Scenarios().then((r) => setScenarioPresets(r.scenarios || [])).catch(() => {});
  }, []);

  useEffect(() => {
    if (selectedId) {
      runScenarioSim(selectedId, activeScenarioId, language);
    }
  }, [selectedId, activeScenarioId, language, runScenarioSim]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === "j") {
        e.preventDefault();
        setInspectorOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const triggerReadinessExport = async (kind: "md" | "json") => {
    try {
      const exp = await exportV9ReadinessSummary({
        merchant_id: selectedId,
        scenario_id: activeScenarioId,
        opening_cash_inr: openingCash,
        mdr_policy_mode: "CURRENT_ZERO_MDR",
        language,
      });
      const content = kind === "md" ? String(exp.summary_markdown) : JSON.stringify(exp.summary_json, null, 2);
      const mime = kind === "md" ? "text/markdown;charset=utf-8" : "application/json;charset=utf-8";
      const fname = kind === "md" ? String(exp.filename_md) : String(exp.filename_json);
      const blob = new Blob([content], { type: mime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = fname;
      a.click();
      URL.revokeObjectURL(url);
      setNotice(`Exported ${fname} (synthetic/sandbox simulation summary).`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not export readiness summary.");
    }
  };

  const activeMerchant = useMemo(() => merchants.find((m) => String(m.merchant_id) === selectedId) || merchants[0], [merchants, selectedId]);
  const streams = (cadence?.streams || []) as Dict[];
  const overdueStream = streams.find((s) => s.status === "MISSING_EXPECTED_INFLOW");
  const upcomingStream = streams.find((s) => s.status === "UPCOMING_RECURRING_OBLIGATION");
  const invoice = analysis?.invoice as Dict | undefined;
  const cashflow = analysis?.cashflow_cliff as Dict | undefined;
  const offerScenarios = ((analysis?.illustrative_lender_offers as Dict)?.illustrative_lender_offer_scenarios || []) as Dict[];
  const selectedOfferData = offerScenarios[selectedOffer] || offerScenarios[0];
  const forecastDays = (cashflow?.forecast_14d || []) as Dict[];
  const apiOnline = Boolean(health?.status === "OK");

  const runInvoice = async (file: File) => {
    setLoading(true); setError(""); setInstruction(null); setUploadName(file.name);
    try {
      const result = await analyzeInvoiceAndCliff({ merchantId: selectedId, openingCash, demandShockPct: 0, stackWithExisting: false, file });
      setAnalysis(result); setSelectedOffer(0); setNotice("Invoice evidence processed and cashflow decision refreshed."); setPage("invoices");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Invoice analysis failed. Check the file and retry.");
    } finally { setLoading(false); }
  };

  const loadSampleInvoice = async () => {
    setLoading(true); setError("");
    try {
      const file = await fetchFixtureFile(String(activeMerchant?.default_invoice || "01_metro_pharma_gst_invoice.pdf"));
      await runInvoice(file);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load the bundled sample invoice.");
      setLoading(false);
    }
  };

  const runDecisionCycle = async () => {
    setCycleRunning(true); setError(""); setNotice("");
    try {
      const result = await runAutopilotCycle(selectedId);
      setCycle(result);
      setNotice("Decision cycle completed. Review the three outcomes below.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Decision cycle did not complete.");
    } finally { setCycleRunning(false); }
  };

  const prepareReminder = () => {
    const message = String(collect?.whatsapp_polite_nudge_hi || "Your recurring invoice appears overdue. Please review the pending payment.");
    setReminderText(message);
    setReminderOpen(true);
  };

  const copyText = async (text: string, label: string) => {
    try { await navigator.clipboard.writeText(text); setNotice(`${label} copied to clipboard.`); }
    catch { setNotice("Clipboard access was blocked by the browser. Select and copy the text manually."); }
  };

  const createSandboxInstruction = async () => {
    if (!invoice || !selectedOfferData) return;
    setLoading(true); setError("");
    try {
      const idem = `galla-${selectedId}-${String(invoice.invoice_no)}-${Date.now()}`;
      const result = await disburseToSupplier({
        merchant_id: selectedId,
        lender_re_name: selectedOfferData.lender_re_name,
        supplier_name: invoice.supplier_name,
        supplier_gstin: invoice.supplier_gstin,
        supplier_bank_beneficiary: invoice.supplier_bank_beneficiary,
        invoice_no: invoice.invoice_no,
        sanctioned_drawdown_inr: selectedOfferData.sanctioned_drawdown_inr,
        tenor_days: selectedOfferData.tenor_days,
        interest_rate_pa_pct: selectedOfferData.interest_rate_pa_pct,
        processing_fee_inr: selectedOfferData.processing_fee_inr,
        interest_cost_inr: selectedOfferData.interest_cost_inr,
        total_credit_cost_inr: selectedOfferData.total_credit_cost_inr,
        kfs_all_in_apr_pct: selectedOfferData.kfs_all_in_apr_pct,
        cooling_off_period_days: selectedOfferData.cooling_off_period_days,
        optimal_flex_sweep_pct: selectedOfferData.optimal_flex_sweep_pct,
        early_discount_savings_inr: selectedOfferData.early_discount_savings_inr,
        net_merchant_profit_inr: selectedOfferData.net_merchant_profit_inr,
      }, idem);
      setInstruction(result); setNotice("Sandbox supplier instruction created. No funds were moved.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not create sandbox instruction."); }
    finally { setLoading(false); }
  };

  const onMerchantChange = async (id: string) => {
    setSelectedId(id); setAnalysis(null); setCycle(null); setInstruction(null); setReminderOpen(false);
    await loadDashboard(id);
  };

  const pageMeta: Record<Page, { title: string; subtitle: string }> = {
    overview: { title: "Merchant command centre", subtitle: "A clear view of cash, collections and the next best action." },
    plan: { title: "Cashflow plan & receivables", subtitle: "Separate baseline cash, buyer open-invoice ledger, recovery what-ifs, actions and partner readiness PDF." },
    collections: { title: "Collections desk", subtitle: "Recover money already earned before recommending new credit." },
    invoices: { title: "Supplier bills & decisions", subtitle: "Turn invoice evidence into an explainable cashflow and funding decision." },
    settlement: { title: "Settlement protection", subtitle: "Test how a flexible collection-linked sweep behaves on strong and slow days." },
    automation: { title: "Autopilot & mandate", subtitle: "Bound every decision with a merchant-approved mandate and auditable policy gates." },
    engineering: { title: "Reliability workbench", subtitle: "Inspect fault handling, concurrency protection, event delivery and runtime topology." },
    governance: { title: "Risk & governance", subtitle: "Bring in merchant evidence, manage purpose controls and verify decision integrity." },
  };

  const navItems: Array<{ id: Page; label: string; icon: string; group: string }> = [
    { id: "overview", label: "Overview", icon: "grid", group: "CORE DEMO" },
    { id: "invoices", label: "Supplier bills", icon: "file", group: "CORE DEMO" },
    { id: "plan", label: "Cashflow plan", icon: "activity", group: "MERCHANT TOOLS" },
    { id: "collections", label: "Collections", icon: "wallet", group: "MERCHANT TOOLS" },
    { id: "settlement", label: "Settlement guard", icon: "repeat", group: "MERCHANT TOOLS" },
    { id: "automation", label: "Autopilot & mandate", icon: "sliders", group: "OPS & RISK LABS" },
    { id: "engineering", label: "Engineering", icon: "activity", group: "OPS & RISK LABS" },
    { id: "governance", label: "Risk & governance", icon: "shield", group: "OPS & RISK LABS" },
  ];

  const choosePage = (p: Page) => { setPage(p); setMobileNav(false); };

  return (
    <ErrorBoundary>
    <div className="g-shell min-h-screen bg-[#F4F7FB] text-[#152B49]">
      <aside className={`g-sidebar ${mobileNav ? "g-sidebar-open" : ""}`}>
        <div className="flex items-center justify-between px-5 pt-6 pb-7">
          <div className="g-brand"><span className="g-brand-mark">g.</span><span><b>galla</b><small>MERCHANT TREASURY OS</small></span></div>
          <button className="lg:hidden text-white/70" onClick={() => setMobileNav(false)} aria-label="Close navigation"><Icon name="close"/></button>
        </div>
        <div className="px-4 pb-4"><div className="g-workspace-pill"><span className="g-status-dot"/> DEMO WORKSPACE <span className="ml-auto text-white/40">v9.0</span></div></div>
        <nav className="px-3">
          {(["CORE DEMO", "MERCHANT TOOLS", "OPS & RISK LABS"] as const).map((group) => <div key={group} className="mb-5">
            <p className="px-3 pb-2 text-[9px] font-extrabold tracking-[.2em] text-slate-500">{group}</p>
            {navItems.filter((n) => n.group === group).map((item) => <button key={item.id} onClick={() => choosePage(item.id)} className={`g-nav-item ${page === item.id ? "g-nav-active" : ""}`}><Icon name={item.icon}/><span>{item.label}</span>{item.id === "collections" && overdueStream && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-amber-400"/>}</button>)}
          </div>)}
        </nav>
        <div className="mt-auto px-4 pb-5">
          <div className="g-sidebar-note"><div className="flex items-center gap-2 text-xs font-bold text-white"><Icon name="shield" size={15}/> Built for controlled finance</div><p>Decision support and payment previews only. No customer funds move in this prototype.</p></div>
          <div className="mt-4 flex items-center justify-between px-2 text-[10px] text-slate-500"><span>GALLA PROTOTYPE</span><span>BUILD 9.0.0</span></div>
        </div>
      </aside>

      <div className="g-main min-h-screen">
        <header className="g-topbar">
          <div className="flex min-w-0 items-center gap-3">
            <button className="lg:hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100" onClick={() => setMobileNav(true)} aria-label="Open navigation"><Icon name="menu"/></button>
            <div className="min-w-0"><div className="flex items-center gap-2"><p className="truncate text-sm font-extrabold text-[#172E4F]">{pageMeta[page].title}</p><span className="hidden sm:inline-flex"><Pill tone="amber">SANDBOX</Pill></span></div><p className="hidden truncate text-[11px] text-slate-500 sm:block">{pageMeta[page].subtitle}</p></div>
          </div>
          <div className="flex items-center gap-2.5">
            <div className={`hidden items-center gap-2 rounded-full px-3 py-2 text-[10px] font-bold sm:flex ${apiOnline ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}><span className={`h-1.5 w-1.5 rounded-full ${apiOnline ? "bg-emerald-500" : "bg-rose-500"}`}/>{apiOnline ? "API CONNECTED" : "API OFFLINE"}</div>
            <button type="button" onClick={() => setInspectorOpen(true)} className="hidden md:inline-flex items-center gap-1.5 rounded-full bg-[#071d3d] px-3 py-1.5 text-[10px] font-extrabold text-white hover:bg-[#0c3163]">Judge Inspector</button>
            <button type="button" onClick={() => setLanguage((v) => v === "hinglish" ? "english" : "hinglish")} className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-[10px] font-extrabold text-[#071d3d] hover:bg-slate-100">{language === "hinglish" ? "Hinglish" : "English"}</button>
            <select aria-label="Select merchant" value={selectedId} onChange={(e) => onMerchantChange(e.target.value)} className="g-merchant-select">
              {merchants.map((m) => <option key={String(m.merchant_id)} value={String(m.merchant_id)}>{String(m.shop_name)}</option>)}
            </select>
            <div className="g-avatar" title="Demo merchant workspace">S</div>
          </div>
        </header>

        <main className="mx-auto max-w-[1440px] px-4 py-5 sm:px-6 lg:px-8 lg:py-7">
          {error && <div className="mb-4 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800"><Icon name="alert" size={16}/><span>{error}</span><button onClick={() => loadDashboard(selectedId)} className="ml-auto font-bold underline">Retry</button></div>}
          {notice && <div className="mb-4 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800"><Icon name="check" size={15}/>{notice}<button onClick={() => setNotice("")} className="ml-auto text-emerald-700">Dismiss</button></div>}

          {page === "overview" && <div className="space-y-5">
            <div className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-[10px] font-extrabold uppercase tracking-[.2em] text-sky-700">{new Date().toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" })} · MERCHANT VIEW</p><h1 className="mt-1 text-[26px] font-extrabold tracking-tight text-[#102B50]">Good to see you, {String(activeMerchant?.shop_name || "merchant").split(" (")[0]}.</h1><p className="mt-1 text-xs text-slate-500">Here is what needs attention before your next supplier payment.</p></div><div className="flex gap-2"><Button variant="secondary" icon="file" onClick={() => choosePage("invoices")}>Review supplier bill</Button><Button icon="zap" onClick={runDecisionCycle} disabled={!apiOnline || cycleRunning}>{cycleRunning ? "Running decision cycle…" : "Run Galla decision cycle"}</Button></div></div>

            <section className="g-hero-grid">
              <div className="g-hero-main">
                <div className="relative z-10 max-w-[610px]">
                  <div className="mb-4 flex flex-wrap items-center gap-2"><span className="g-hero-kicker"><span className="h-1.5 w-1.5 rounded-full bg-[#6EE7C1]"/> RECOVERY-FIRST RECOMMENDATION</span><span className="text-[10px] text-white/50">Synthetic merchant scenario</span></div>
                  <p className="text-xs font-semibold text-sky-100/75">You may be able to reduce the funding gap without borrowing first.</p>
                  <div className="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-1"><span className="text-[42px] font-extrabold tracking-[-.05em] text-white sm:text-[52px]">{money(collect?.recoverable_inflow_inr || overdueStream?.avg_amount_inr || 0)}</span><span className="text-sm font-bold text-[#8FE8D1]">recoverable buyer cash</span></div>
                  <div className="mt-2 flex flex-wrap gap-4 text-[11px] text-sky-100/80"><span className="inline-flex items-center gap-1.5"><Icon name="clock" size={13}/>{Number(collect?.days_overdue || overdueStream?.days_overdue || 0)} days overdue</span><span className="inline-flex items-center gap-1.5"><Icon name="wallet" size={13}/>{String(collect?.overdue_buyer || overdueStream?.counterparty || "Recurring buyer")}</span></div>
                  <div className="mt-6 flex flex-wrap gap-2"><Button onClick={() => { prepareReminder(); choosePage("collections"); }} className="!bg-[#B8F4E6] !text-[#053B4D] hover:!bg-white" icon="arrow">Prepare collection reminder</Button><Button variant="quiet" className="!text-white hover:!bg-white/10" onClick={() => choosePage("collections")}>View recovery plan</Button></div>
                </div>
                <div className="g-hero-orbit" aria-hidden="true"><div className="g-orbit-ring g-orbit-one"/><div className="g-orbit-ring g-orbit-two"/><div className="g-orbit-core"><span>₹</span><small>GALLA</small></div></div>
                <div className="absolute bottom-0 right-0 h-32 w-52 rounded-full bg-sky-400/10 blur-3xl"/>
              </div>
              <div className="g-hero-side">
                <div className="flex items-center justify-between"><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-slate-500">Next obligation</p><Pill tone="amber">Upcoming</Pill></div>
                <p className="mt-5 text-[26px] font-extrabold tracking-tight text-[#152F50]">{money(upcomingStream?.avg_amount_inr || 0)}</p>
                <p className="mt-1 text-xs font-bold text-slate-700">{String(upcomingStream?.counterparty || "Supplier payment")}</p>
                <div className="mt-4 flex items-center gap-2 text-[11px] text-slate-500"><Icon name="clock" size={14}/>{Math.max(0, Number(upcomingStream?.days_until_expected || 0))} days until expected</div>
                <div className="mt-5 border-t border-slate-100 pt-4"><p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Galla's sequence</p><div className="mt-3 space-y-2.5"><div className="flex items-center gap-2 text-[11px]"><span className="g-step-dot g-step-done"><Icon name="check" size={11}/></span><span className="font-semibold text-slate-700">Find money already owed</span></div><div className="flex items-center gap-2 text-[11px]"><span className="g-step-dot g-step-next">2</span><span className="font-semibold text-slate-700">Verify supplier evidence</span></div><div className="flex items-center gap-2 text-[11px]"><span className="g-step-dot">3</span><span className="text-slate-500">Compare cost before credit</span></div></div></div>
              </div>
            </section>

            <ScenarioSimulatorBar
              activeScenarioId={activeScenarioId}
              busy={simBusy}
              presets={scenarioPresets}
              onSelect={(id) => setActiveScenarioId(id)}
              onOpenInspector={() => setInspectorOpen(true)}
              onExportMarkdown={() => triggerReadinessExport("md")}
            />

            <div className="grid grid-cols-1 gap-3.5 md:grid-cols-3">
              <MetricCard
                label="Safe-to-Spend Today"
                value={money(simData?.pipeline?.cashflow_cliff?.safe_to_spend_today_inr ?? activeMerchant?.baseline_safe_to_spend_inr)}
                note={`After upcoming supplier bill · Scenario: ${String(simData?.scenario?.label || "Normal Cycle")}`}
                icon="wallet"
                tone={Number(simData?.pipeline?.cashflow_cliff?.safe_to_spend_today_inr ?? 1) <= 5000 ? "red" : "green"}
              />
              <MetricCard
                label="Overdue Buyer Cash (0% First)"
                value={money(simData?.pipeline?.liquidity_waterfall?.recoverable_buyer_cash_inr ?? collect?.recoverable_inflow_inr ?? 0)}
                note={simData?.relationship_safe_reminder ? `${String(simData.relationship_safe_reminder.buyer_name)} · ${String(simData.relationship_safe_reminder.days_overdue)}d late` : "All recurring buyers on schedule"}
                icon="clock"
                tone="amber"
              />
              <MetricCard
                label="Net Supplier Discount vs. Cost"
                value={
                  simData?.pipeline?.decision?.sandbox_decision_passed
                    ? `+${money(simData?.pipeline?.liquidity_waterfall?.modeled_net_profit_inr)}`
                    : String(simData?.zero_debt_win?.badge || "Protected")
                }
                note={
                  simData?.pipeline?.decision?.sandbox_decision_passed
                    ? `Discount ${money(simData?.pipeline?.liquidity_waterfall?.potential_discount_savings_inr)} vs cost ${money(simData?.pipeline?.decision?.disbursal?.total_credit_cost_inr)}`
                    : String(simData?.zero_debt_win?.headline || "No unnecessary credit taken")
                }
                icon="arrowDown"
                tone={simData?.pipeline?.decision?.sandbox_decision_passed ? "green" : "blue"}
              />
            </div>

            <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1.25fr_.75fr]">
              <section className="g-card p-5 sm:p-6">
                <SectionHeading eyebrow="Decision workflow" title="One merchant problem. A controlled sequence." detail="Each stage reads from the backend and creates evidence for the next." right={<Pill tone={apiOnline ? "green" : "red"}>{apiOnline ? "API HEALTHY" : "API DISCONNECTED"}</Pill>}/>
                <div className="g-workflow-grid">
                  {[{n:"01",t:"Recover",d:"Detect the missing buyer inflow and prepare a verified-channel reminder.",state:collect?.overdue_found ? "ACTION AVAILABLE" : "CLEAR",tone:collect?.overdue_found ? "amber" : "green",ico:"wallet"},{n:"02",t:"Forecast",d:"Project P10 / P50 cash positions against the invoice due date.",state:analysis ? "ANALYSIS READY" : "RUN WHEN BILL ADDED",tone:analysis ? "green" : "slate",ico:"activity"},{n:"03",t:"Optimize",d:"Compare supplier discount with lender cost and merchant mandate limits.",state:analysis ? "SCENARIOS READY" : "AWAITING EVIDENCE",tone:analysis ? "blue" : "slate",ico:"sliders"},{n:"04",t:"Control",d:"Create a sandbox payment instruction only after explicit operator approval.",state:instruction ? "PREVIEW CREATED" : "NO EXECUTION",tone:instruction ? "green" : "slate",ico:"shield"}].map((item) => <div key={item.n} className="g-workflow-step"><div className="flex items-center justify-between"><span className="g-step-number">{item.n}</span><Pill tone={item.tone as any}>{item.state}</Pill></div><div className="mt-4 flex items-center gap-2.5"><span className="g-workflow-icon"><Icon name={item.ico} size={16}/></span><h3 className="text-sm font-extrabold text-[#183456]">{item.t}</h3></div><p className="mt-2 text-[11px] leading-5 text-slate-500">{item.d}</p></div>)}
                </div>
                <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#F5F8FC] p-3.5"><div><p className="text-xs font-bold text-[#183456]">Start with evidence, not an application form.</p><p className="mt-1 text-[10px] text-slate-500">The sample GST invoice is bundled and can be analysed locally.</p></div><Button onClick={loadSampleInvoice} disabled={loading || !apiOnline} icon="file">{loading ? "Analysing…" : "Analyse sample supplier bill"}</Button></div>
              </section>

              <section className="g-card p-5 sm:p-6">
                <SectionHeading eyebrow="Attention queue" title="What needs a decision" detail="Ranked by cash impact and time sensitivity."/>
                <div className="space-y-3">
                  <div className="g-attention-row"><span className="g-attention-icon bg-amber-50 text-amber-700"><Icon name="clock"/></span><div className="min-w-0 flex-1"><p className="truncate text-xs font-bold text-[#193452]">{String(collect?.overdue_buyer || "Recurring buyer")}</p><p className="mt-1 text-[10px] text-slate-500">Buyer inflow · {Number(collect?.days_overdue || 0)} days overdue</p></div><strong className="text-xs text-amber-700">{money(collect?.recoverable_inflow_inr)}</strong></div>
                  <div className="g-attention-row"><span className="g-attention-icon bg-sky-50 text-sky-700"><Icon name="file"/></span><div className="min-w-0 flex-1"><p className="truncate text-xs font-bold text-[#193452]">Supplier invoice evidence</p><p className="mt-1 text-[10px] text-slate-500">{invoice ? `${String(invoice.invoice_no)} · due ${prettyDate(invoice.due_date)}` : "Not analysed in this session"}</p></div><button onClick={() => choosePage("invoices")} className="text-[10px] font-extrabold text-sky-700">{invoice ? "Review" : "Add bill"}</button></div>
                  <div className="g-attention-row"><span className="g-attention-icon bg-emerald-50 text-emerald-700"><Icon name="shield"/></span><div className="min-w-0 flex-1"><p className="truncate text-xs font-bold text-[#193452]">Mandate & approval boundary</p><p className="mt-1 text-[10px] text-slate-500">Merchant-scoped policy · explicit confirmation</p></div><button onClick={() => choosePage("automation")} className="text-[10px] font-extrabold text-sky-700">Inspect</button></div>
                </div>
                <div className="mt-5 rounded-xl border border-slate-100 bg-slate-50 p-3.5"><div className="flex items-center justify-between"><p className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">Decision cycle</p><span className="text-[10px] text-slate-400">3 backend cases</span></div><p className="mt-2 text-xs font-bold text-[#193452]">See why Galla proceeds, blocks duplicates and rejects invalid supplier evidence.</p><Button onClick={runDecisionCycle} disabled={cycleRunning || !apiOnline} className="mt-3 w-full" icon="zap">{cycleRunning ? "Executing backend workflow…" : "Run 3-case decision cycle"}</Button></div>
              </section>
            </div>

            <SoundboxMunimCard
              merchantId={selectedId}
              language={language}
              liveSoundbox={simData?.pipeline?.soundbox_dual_display}
              liveWaterfall={simData?.pipeline?.liquidity_waterfall}
              liveMunim={simData?.pipeline?.munim}
              onAction={(p) => choosePage(p)}
            />
            <ZeroDebtAndReminderCard
              reminder={simData?.relationship_safe_reminder || null}
              zeroDebtWin={simData?.zero_debt_win || null}
              decision={simData?.pipeline?.decision || null}
              slowDayShield={simData?.slow_day_shield || null}
              onCopy={copyText}
            />
            {cycle && <CycleResults cycle={cycle}/>}
            {analysis && <section className="g-card p-5"><SectionHeading eyebrow="Latest forecast" title="14-day cash trajectory" detail="Invoice-backed scenario from the forecasting API." right={<Button variant="secondary" onClick={() => choosePage("invoices")}>Open analysis</Button>}/><CashflowFanChart days={forecastDays as any} cliffDate={cashflow?.cliff_date || null} stackedCount={Number(cashflow?.stacked_invoice_count || 1)}/></section>}
            <div className="flex flex-wrap items-center justify-between gap-2 px-1 text-[10px] text-slate-400"><span>Galla is an independent prototype concept; not an official Paytm service.</span><span>Demo data · no real settlement, lending or payment execution</span></div>
          </div>}

          {page === "plan" && <CashflowPlanPage merchantId={selectedId} shopName={String(activeMerchant?.shop_name || "")} onOpenCollections={() => choosePage("collections")} onOpenInvoices={() => choosePage("invoices")} onOpenData={() => choosePage("governance")}/>}

          {page === "collections" && <div className="space-y-5">
            <SectionHeading eyebrow="Recovery before credit" title="Turn a missing inflow into an action" detail="Detect recurring buyer payments that have not arrived. Prepare a message for an approved channel; do not assume a reminder was sent or money was received." right={<Pill tone="amber">PREVIEW ONLY</Pill>}/>
            <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1fr_360px]">
              <section className="g-card overflow-hidden">
                <div className="border-b border-slate-100 bg-[#FBFCFE] px-5 py-4"><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Missing expected inflow</p><div className="mt-2 flex flex-wrap items-end justify-between gap-3"><div><h3 className="text-lg font-extrabold text-[#142F51]">{String(collect?.overdue_buyer || overdueStream?.counterparty || "No overdue counterparty")}</h3><p className="mt-1 text-xs text-slate-500">Recurring B2B inflow · cadence heuristic · synthetic history</p></div><p className="text-[28px] font-extrabold tracking-tight text-[#142F51]">{money(collect?.recoverable_inflow_inr)}</p></div></div>
                <div className="grid grid-cols-2 gap-3 p-5 sm:grid-cols-4"><div><p className="g-mini-label">Days overdue</p><p className="g-mini-value">{Number(collect?.days_overdue || 0)} days</p></div><div><p className="g-mini-label">Before recovery gap</p><p className="g-mini-value">{money(collect?.gap_before_recovery_inr)}</p></div><div><p className="g-mini-label">After recovery gap</p><p className="g-mini-value">{money(collect?.gap_after_recovery_inr)}</p></div><div><p className="g-mini-label">Loan avoided?</p><p className="g-mini-value">{collect?.loan_completely_avoided ? "Potentially" : "Not fully"}</p></div></div>
                <div className="mx-5 mb-5 rounded-xl border border-emerald-100 bg-emerald-50/70 p-4"><div className="flex items-start gap-3"><span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white text-emerald-700"><Icon name="spark"/></span><div><p className="text-xs font-extrabold text-emerald-900">Recovery-first recommendation</p><p className="mt-1 text-xs leading-5 text-emerald-900/80">A successful collection could reduce the modeled funding gap by {money(collect?.recoverable_inflow_inr)}. The gap may remain; Galla must recalculate after a verified payment event.</p></div></div></div>
                <div className="flex flex-wrap gap-2 border-t border-slate-100 px-5 py-4"><Button onClick={prepareReminder} icon="file">Prepare buyer reminder</Button><Button variant="secondary" onClick={() => copyText(String(collect?.upi_payment_uri_preview || ""), "Payment URI preview")} icon="copy">Copy payment URI preview</Button></div>
              </section>
              <section className="g-card p-5"><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-slate-500">Payment reference</p><h3 className="mt-2 text-sm font-extrabold text-[#193452]">UPI payment URI preview</h3><div className="mt-3 break-all rounded-xl bg-slate-50 p-3 font-mono text-[10px] leading-5 text-slate-600">{String(collect?.upi_payment_uri_preview || "No URI preview available")}</div><div className="mt-4 space-y-2 text-[10px] leading-5 text-slate-500"><p><b className="text-slate-700">Not verified:</b> the recipient VPA and amount have not been validated by a payment rail.</p><p><b className="text-slate-700">Not sent:</b> no WhatsApp template or payment request was dispatched by this screen.</p><p><b className="text-slate-700">Not received:</b> only a verified partner callback should update settlement status.</p></div></section>
            </div>
            <section className="g-card p-5"><SectionHeading eyebrow="Counterparty monitor" title="Observed recurring streams" detail="The backend marks expected inflows and outflows independently."/><div className="overflow-x-auto"><table className="g-table"><thead><tr><th>Counterparty</th><th>Direction</th><th>Typical amount</th><th>Cadence</th><th>Status</th></tr></thead><tbody>{streams.map((s, i) => <tr key={`${s.counterparty}-${i}`}><td className="font-bold text-[#1B3658]">{String(s.counterparty)}</td><td>{String(s.direction)}</td><td>{money(s.avg_amount_inr)}</td><td>Every {String(s.cadence_days_mean)} days</td><td><Pill tone={s.status === "MISSING_EXPECTED_INFLOW" ? "amber" : "green"}>{String(s.status).replace(/_/g, " ")}</Pill></td></tr>)}</tbody></table></div></section>
          </div>}

          {page === "invoices" && <div className="space-y-5">
            <SectionHeading eyebrow="Evidence-led supplier finance" title="Understand the bill before choosing finance" detail="Extract the invoice, validate the supplier identity, forecast the due-date cash position and compare any illustrative credit cost." right={analysis && <Pill tone="green">ANALYSIS READY</Pill>}/>
            <section className="g-card p-5 sm:p-6"><div className="grid grid-cols-1 gap-5 lg:grid-cols-[1fr_320px]">
              <div><p className="text-xs font-extrabold text-[#193452]">Add a supplier invoice</p><p className="mt-1 text-[11px] text-slate-500">PDF is parsed by the backend. CSV merchant history is available in the demo API separately.</p><label className="g-dropzone mt-4"><input type="file" accept="application/pdf,.pdf" className="sr-only" onChange={(e) => { const f = e.target.files?.[0]; if (f) runInvoice(f); e.currentTarget.value = ""; }}/><span className="g-upload-icon"><Icon name="upload" size={22}/></span><span className="text-sm font-bold text-[#193452]">Drop a GST invoice here or browse files</span><span className="text-[10px] text-slate-500">PDF · local demo processing · max file size enforced by API</span></label><div className="mt-3 flex flex-wrap items-center gap-2"><Button onClick={loadSampleInvoice} disabled={loading || !apiOnline} icon="spark">{loading ? "Processing invoice…" : "Load demo pharmacy invoice"}</Button><span className="text-[10px] text-slate-400">Bundled fixture · synthetic supplier data</span></div>{uploadName && <p className="mt-3 text-[10px] font-semibold text-slate-500">Most recent file: {uploadName}</p>}</div>
              <div className="rounded-xl bg-[#F6F8FC] p-4"><p className="text-[10px] font-extrabold uppercase tracking-[.15em] text-slate-500">What the pipeline checks</p><div className="mt-3 space-y-3">{[{t:"GSTIN format + checksum",d:"Indian GSTIN Mod-36 validation"},{t:"Duplicate financing",d:"SHA-256 invoice fingerprint"},{t:"Cash cliff",d:"14-day P10 / P50 projection"},{t:"Net benefit",d:"Discount less total credit cost"}].map((x, i) => <div key={x.t} className="flex gap-2.5"><span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-white text-[10px] font-extrabold text-sky-700">{i + 1}</span><div><p className="text-[11px] font-bold text-[#203B5D]">{x.t}</p><p className="mt-0.5 text-[10px] text-slate-500">{x.d}</p></div></div>)}</div></div>
            </div></section>
            {analysis && invoice && <>
              <section className="g-card p-5"><div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-[10px] font-extrabold uppercase tracking-[.15em] text-sky-700">Extracted supplier document</p><h3 className="mt-1 text-lg font-extrabold text-[#173252]">{String(invoice.supplier_name)}</h3><p className="mt-1 text-[11px] text-slate-500">Invoice {String(invoice.invoice_no)} · dated {prettyDate(invoice.invoice_date)} · due {prettyDate(invoice.due_date)}</p></div><Pill tone={invoice.gstin_validation?.fully_valid && !invoice.deduplication?.duplicate_detected ? "green" : "red"}>{invoice.deduplication?.duplicate_detected ? "DUPLICATE INVOICE" : invoice.gstin_validation?.fully_valid ? "GSTIN CHECK PASSED" : "VERIFY SUPPLIER"}</Pill></div>
                <div className="mt-5 grid grid-cols-2 gap-4 md:grid-cols-5"><div><p className="g-mini-label">Invoice total</p><p className="g-mini-value">{money(invoice.amount_inr)}</p></div><div><p className="g-mini-label">Supplier GSTIN</p><p className="g-mini-value text-xs">{String(invoice.supplier_gstin)}</p></div><div><p className="g-mini-label">Discount window</p><p className="g-mini-value">{Number(invoice.early_payment_window_days)} days</p></div><div><p className="g-mini-label">Cash discount</p><p className="g-mini-value text-emerald-700">{money(invoice.early_payment_savings_inr)}</p></div><div><p className="g-mini-label">Due in</p><p className="g-mini-value">{Number(invoice.days_until_due)} days</p></div></div>
              </section>
              <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1.1fr_.9fr]"><section className="g-card p-5"><SectionHeading eyebrow="Cashflow forecast" title="The bill creates a future cash gap" detail="Forecast band reflects uncertainty; it is not a guaranteed bank balance."/><div className="grid grid-cols-2 gap-3"><div className="rounded-xl bg-rose-50 p-3"><p className="g-mini-label !text-rose-700">Modeled working-capital gap</p><p className="mt-1 text-xl font-extrabold text-rose-800">{money(cashflow?.working_capital_gap_inr)}</p></div><div className="rounded-xl bg-slate-50 p-3"><p className="g-mini-label">Safe-to-spend today</p><p className="mt-1 text-xl font-extrabold text-[#173252]">{money(cashflow?.safe_to_spend_today_inr)}</p></div></div><div className="mt-4"><CashflowFanChart days={forecastDays as any} cliffDate={cashflow?.cliff_date || null} stackedCount={Number(cashflow?.stacked_invoice_count || 1)}/></div></section>
                <section className="g-card p-5"><SectionHeading eyebrow="Funding economics" title="Compare the cost, not just the limit" detail="Illustrative lender scenarios generated from synthetic underwriting inputs."/><div className="space-y-2">{offerScenarios.map((o, i) => <button key={String(o.lender_re_name)} onClick={() => setSelectedOffer(i)} className={`g-offer-row w-full text-left ${selectedOffer === i ? "g-offer-selected" : ""}`}><div className="flex items-center justify-between gap-2"><span className="text-xs font-extrabold text-[#183555]">{String(o.lender_re_name)}</span><span className={`h-4 w-4 rounded-full border flex items-center justify-center ${selectedOffer === i ? "border-sky-600" : "border-slate-300"}`}>{selectedOffer === i && <span className="h-2 w-2 rounded-full bg-sky-600"/>}</span></div><div className="mt-2 grid grid-cols-3 gap-2"><div><p className="g-mini-label">Credit cost</p><p className="text-xs font-bold text-slate-700">{money(o.total_credit_cost_inr)}</p></div><div><p className="g-mini-label">Discount saved</p><p className="text-xs font-bold text-emerald-700">{money(o.early_discount_savings_inr)}</p></div><div><p className="g-mini-label">Net benefit</p><p className={`text-xs font-extrabold ${Number(o.net_merchant_profit_inr) > 0 ? "text-emerald-700" : "text-rose-700"}`}>{money(o.net_merchant_profit_inr)}</p></div></div></button>)}</div>
                  {selectedOfferData && <div className="mt-4 rounded-xl bg-[#F2F7FC] p-3.5"><div className="flex items-center justify-between"><p className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">Selected scenario</p><Pill tone="blue">ILLUSTRATIVE</Pill></div><div className="mt-2 flex items-end justify-between"><div><p className="text-[10px] text-slate-500">Modeled drawdown</p><p className="text-lg font-extrabold text-[#173252]">{money(selectedOfferData.sanctioned_drawdown_inr)}</p></div><div className="text-right"><p className="text-[10px] text-slate-500">All-in APR (scenario)</p><p className="text-sm font-extrabold text-[#173252]">{Number(selectedOfferData.kfs_all_in_apr_pct).toFixed(2)}%</p></div></div><Button onClick={createSandboxInstruction} disabled={loading || invoice.deduplication?.duplicate_detected || !invoice.gstin_validation?.fully_valid} className="mt-3 w-full" icon="shield">{loading ? "Creating preview…" : "Create sandbox supplier instruction"}</Button><p className="mt-2 text-[9px] leading-4 text-slate-500">This creates a demo instruction and KFS data preview only. It is not lender sanction, a statutory KFS or a payment transfer.</p></div>}
                </section></div>
              {instruction && <section className="g-card border-emerald-200 p-5"><div className="flex flex-wrap items-center justify-between gap-3"><div><Pill tone="green">SANDBOX INSTRUCTION CREATED</Pill><h3 className="mt-2 text-base font-extrabold text-[#173252]">{String(instruction.loan_id || instruction.disbursal?.loan_id || "Instruction recorded")}</h3><p className="mt-1 text-xs text-slate-500">{String(instruction.status || instruction.disbursal?.status || "Created")}</p></div><div className="flex flex-wrap items-center gap-3"><div className="text-right"><p className="text-[10px] text-slate-500">Real funds moved</p><p className="text-sm font-extrabold text-emerald-700">No</p></div>{Boolean(instruction.kfs_pdf_url) && <a href={`${API_BASE}${String(instruction.kfs_pdf_url)}`} target="_blank" rel="noreferrer" className="rounded-xl bg-[#071d3d] px-3.5 py-2 text-[11px] font-bold text-white hover:bg-[#0c3163]">Download KFS Preview PDF</a>}</div></div><p className="mt-3 text-xs text-slate-600">{String(instruction.next_step || instruction.disbursal?.next_step || "A regulated lender must approve and execute through its contracted payment rail.")}</p></section>}
            </>}
          </div>}

          {page === "settlement" && <div className="space-y-5"><SectionHeading eyebrow="Merchant protection" title="Repayment should adapt to real collections" detail="Explore a partner-bank settlement allocation and compare a rigid instalment with a flexible collection-linked sweep."/><SplitSettlementAndMdrPanel merchantId={selectedId}/></div>}
          {page === "automation" && <div className="space-y-5"><SectionHeading eyebrow="Merchant-controlled automation" title="A mandate is a boundary, not a blank cheque" detail="Change the amount, profit and settlement-sweep limits; then run a transparent 3-case decision workflow."/><PipelineRunnerCard merchantId={selectedId} openingCash={openingCash} language={language}/><AutopilotDaemonPanel merchantId={selectedId} onExecuted={() => loadDashboard(selectedId)}/></div>}
          {page === "engineering" && <div className="space-y-5"><SectionHeading eyebrow="Production engineering evidence" title="Reliability is part of the product" detail="Explore the operational controls that protect money movement: idempotency, retries, compensating actions, concurrency and signed callbacks."/><SystemsArchitectureLab merchantId={selectedId}/></div>}
          {page === "governance" && <div className="space-y-5"><SectionHeading eyebrow="Trust, risk and data operations" title="Make the controls visible and testable" detail="Upload merchant evidence, inspect purpose-specific consent, stress the model and verify the local audit proof."/><OnGroundShieldPanel merchantId={selectedId} openingCash={openingCash}/><V7GuardrailsPanel merchantId={selectedId}/><TrustAndRiskPanel merchantId={selectedId} openingCash={openingCash} loanId={String(instruction?.loan_id || instruction?.disbursal?.loan_id || "")} onMerchantAdded={(mid) => loadDashboard(mid)}/></div>}

          <footer className="mt-8 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200/80 py-4 text-[10px] text-slate-400"><span>Galla · Evidence-first merchant treasury prototype</span><span className="flex items-center gap-3"><span>Sandbox only · No real funds moved</span><button type="button" onClick={() => setLegalOpen(true)} className="font-bold text-sky-700 underline hover:text-[#071d3d]">Regulatory, DPDP &amp; Sandbox Policy</button></span></footer>
        </main>
      </div>

      {reminderOpen && <div className="g-modal-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) setReminderOpen(false); }}><div className="g-modal" role="dialog" aria-modal="true" aria-labelledby="reminder-title"><div className="flex items-start justify-between gap-3"><div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Collection draft · not sent</p><h3 id="reminder-title" className="mt-1 text-lg font-extrabold text-[#173252]">Buyer payment reminder</h3></div><button onClick={() => setReminderOpen(false)} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"><Icon name="close"/></button></div><p className="mt-4 text-xs leading-5 text-slate-500">Review the wording before using an approved, consented communication channel. No message is sent from this preview.</p><textarea value={reminderText} onChange={(e) => setReminderText(e.target.value)} rows={5} className="mt-4 w-full resize-y rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs leading-5 text-slate-700 outline-none focus:border-sky-400 focus:ring-2 focus:ring-sky-100"/><div className="mt-4 flex flex-wrap justify-end gap-2"><Button variant="secondary" onClick={() => setReminderOpen(false)}>Close</Button><Button icon="copy" onClick={() => copyText(reminderText, "Reminder draft")}>Copy draft</Button></div></div></div>}
      {legalOpen && (
        <div className="g-modal-backdrop" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) setLegalOpen(false); }}>
          <div className="g-modal max-w-xl" role="dialog" aria-modal="true" aria-labelledby="legal-policy-title">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Regulatory, Privacy &amp; Prototype Disclosure</p>
                <h3 id="legal-policy-title" className="mt-1 text-lg font-extrabold text-[#173252]">Paytm Galla Autopilot v9.0.0 Policy Boundary</h3>
              </div>
              <button type="button" onClick={() => setLegalOpen(false)} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" aria-label="Close policy dialog"><Icon name="close"/></button>
            </div>
            <div className="mt-4 space-y-2.5 text-xs leading-5 text-slate-600">
              <p><b className="text-[#173252]">Sandbox Status:</b> Independent hackathon prototype using synthetic merchant histories, sample GST invoices, and sandbox adapters. No real funds, lender sanctions, bank transfers, RBIH ULI calls, or live WhatsApp messages are executed.</p>
              <p><b className="text-[#173252]">RBI Digital Lending Directions 2025:</b> Contracted Regulated Entities (REs) own KYC, underwriting, sanction, statutory KFS, and direct fund flows. DLG is strictly prohibited on revolving credit lines and capped at 5% on discrete closed-end portfolios.</p>
              <p><b className="text-[#173252]">DPDP Act &amp; Rules 2025:</b> Granular purpose-specific consent, data minimization, and erasure previews are built proactively ahead of the May 13, 2027 substantive commencement tranche.</p>
              <p><b className="text-[#173252]">Tax &amp; Legal Disclaimer:</b> Section 58 presumptive tax tracking, GST commingling separation, and 72-hour hold/lien release checklists are deterministic educational previews only and do not constitute CA tax or legal advice.</p>
            </div>
            <div className="mt-5 flex justify-end">
              <Button variant="primary" onClick={() => setLegalOpen(false)}>Understood</Button>
            </div>
          </div>
        </div>
      )}

      <JudgeInspectorDrawer
        open={inspectorOpen}
        onClose={() => setInspectorOpen(false)}
        simData={simData}
        onExportJson={() => triggerReadinessExport("json")}
        onExportMarkdown={() => triggerReadinessExport("md")}
      />
    </div>
    </ErrorBoundary>
  );
}

function CycleResults({ cycle }: { cycle: Dict }) {
  const events = (cycle.sandbox_events || []) as Dict[];
  const cadence = cycle.cadence_early_warning as Dict | undefined;
  return <section className="g-card p-5 sm:p-6"><div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">Live backend response</p><h3 className="mt-1 text-lg font-extrabold text-[#173252]">Decision cycle results</h3><p className="mt-1 text-xs text-slate-500">The API evaluated a passing case, a duplicate replay and an invalid supplier case.</p></div><Pill tone="green">{events.length} CASES RETURNED</Pill></div><div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">{events.map((event, i) => { const pass = Boolean(event.sandbox_decision_passed); const duplicate = String(event.decision || "").includes("DUPLICATE"); return <div key={`${event.decision}-${i}`} className={`rounded-xl border p-4 ${pass ? "border-emerald-200 bg-emerald-50/60" : "border-amber-200 bg-amber-50/60"}`}><div className="flex items-center justify-between"><span className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">CASE 0{i + 1}</span><Pill tone={pass ? "green" : "amber"}>{pass ? "POLICY PASS" : duplicate ? "DUPLICATE BLOCKED" : "POLICY BLOCKED"}</Pill></div><p className="mt-3 text-xs font-extrabold text-[#183555]">{String(event.decision || "Decision returned").replace(/_/g, " ")}</p><p className="mt-2 text-[11px] leading-5 text-slate-600">{String(event.reason || "No reason supplied")}</p><div className="mt-3 border-t border-slate-200/70 pt-2 text-[10px] text-slate-500">{event.latency_ms !== undefined ? `${Number(event.latency_ms).toFixed(2)} ms` : "Backend event"} · {event.financial_execution_performed ? "financial execution" : "no financial execution"}</div></div>; })}</div><div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-50 px-3.5 py-3"><span className="text-[11px] text-slate-600">Recurring streams monitored: <b>{Number(cadence?.streams_monitored || 0)}</b> · Missing inflow risk (heuristic): <b>{money(cadence?.missing_expected_inflow_risk_inr)}</b></span><Pill tone="amber">SANDBOX ONLY · NO FUNDS MOVED</Pill></div></section>;
}
