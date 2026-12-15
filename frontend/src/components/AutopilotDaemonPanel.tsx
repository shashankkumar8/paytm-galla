import React, { useEffect, useRef, useState } from "react";
import {
  API_BASE,
  fetchAutopilotMandate,
  fetchCollectBeforeCredit,
  fetchCounterpartyCadence,
  getAutopilotStreamUrl,
  updateAutopilotMandate,
} from "../lib/api";

interface Props {
  merchantId: string;
  onExecuted?: () => void;
}

export const AutopilotDaemonPanel: React.FC<Props> = ({ merchantId, onExecuted }) => {
  const [cadence, setCadence] = useState<Record<string, unknown> | null>(null);
  const [mandate, setMandate] = useState<Record<string, unknown> | null>(null);
  const [collectFirst, setCollectFirst] = useState<Record<string, unknown> | null>(null);
  const [events, setEvents] = useState<Array<Record<string, unknown>>>([]);
  const [running, setRunning] = useState(false);
  const [nudgeSent, setNudgeSent] = useState(false);

  // Interactive Mandate Bounds (judges can mutate live and watch Autopilot react!)
  const [enabled, setEnabled] = useState(true);
  const [minProfit, setMinProfit] = useState(1000);
  const [maxAutoPay, setMaxAutoPay] = useState(200000);
  const [maxSweep, setMaxSweep] = useState(12);
  const [saving, setSaving] = useState(false);

  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    const load = async () => {
      try {
        const [c, m, cbc] = await Promise.all([
          fetchCounterpartyCadence(merchantId),
          fetchAutopilotMandate(),
          fetchCollectBeforeCredit(merchantId, 64884),
        ]);
        setCadence(c);
        setMandate(m);
        setCollectFirst(cbc);
        const mp = (m?.signed_mandate as Record<string, unknown>)?.payload as Record<string, unknown> | undefined;
        if (mp) {
          setEnabled(Boolean(mp.enabled));
          setMinProfit(Number(mp.min_net_arbitrage_profit_inr || 1000));
          setMaxAutoPay(Number(mp.max_single_disbursal_inr || 200000));
          setMaxSweep(Number(mp.max_flex_edi_sweep_pct || 12));
        }
      } catch {
        // Offline handled gracefully
      }
    };
    load();
    return () => {
      esRef.current?.close();
    };
  }, [merchantId]);

  const applyMandate = async () => {
    setSaving(true);
    try {
      const updated = await updateAutopilotMandate({
        enabled,
        max_single_disbursal_inr: maxAutoPay,
        min_net_arbitrage_profit_inr: minProfit,
        max_flex_edi_sweep_pct: maxSweep,
      });
      setMandate({ ...mandate, signed_mandate: updated.signed_mandate });
    } finally {
      setSaving(false);
    }
  };

  const startAutopilotStream = () => {
    esRef.current?.close();
    setEvents([]);
    setRunning(true);
    const es = new EventSource(getAutopilotStreamUrl(merchantId));
    esRef.current = es;
    es.onmessage = (ev) => {
      try {
        const parsed = JSON.parse(ev.data);
        setEvents((prev) => [...prev, parsed]);
      } catch {
        // ignore
      }
    };
    es.onerror = () => {
      es.close();
      setRunning(false);
      onExecuted?.();
    };
  };

  const mPayload = (mandate?.signed_mandate as Record<string, unknown>)?.payload as Record<string, unknown> | undefined;
  const streams = (cadence?.streams as Array<Record<string, unknown>>) || [];

  return (
    <div className="space-y-5">
      {/* Collect-Before-Credit Zero-Interest Trust Banner */}
      {Boolean(collectFirst?.overdue_found) && (
        <div className="rounded-2xl bg-amber-50 border border-amber-300 p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1 max-w-2xl">
            <p className="text-[11px] font-extrabold uppercase tracking-wider text-amber-900">
              Collect-Before-Credit · Recovery-First Policy
            </p>
            <p className="text-xs sm:text-sm font-bold text-[#102A43]">
              {String(collectFirst?.overdue_buyer)} is {String(collectFirst?.days_overdue)} days overdue on Rs.
              {Number(collectFirst?.recoverable_inflow_inr).toLocaleString("en-IN")}. If this receivable is collected, the modelled funding gap could fall from Rs.
              {Number(collectFirst?.gap_before_recovery_inr).toLocaleString("en-IN")} down to Rs.
              {Number(collectFirst?.gap_after_recovery_inr).toLocaleString("en-IN")}!
            </p>
          </div>
          <button
            type="button"
            onClick={() => setNudgeSent(true)}
            className="px-4 py-2 rounded-xl bg-[#002970] text-white text-xs font-bold whitespace-nowrap"
          >
            {nudgeSent ? "Reminder Draft Preview Ready" : "Preview Buyer Reminder Draft"}
          </button>
        </div>
      )}
      {nudgeSent && Boolean(collectFirst?.overdue_found) && (
        <div className="rounded-xl border border-sky-200 bg-sky-50 p-4 text-xs text-slate-700 space-y-2">
          <p className="font-extrabold text-sky-900">Reminder preview only - nothing has been sent and no payment has been verified.</p>
          <p>{String(collectFirst?.whatsapp_polite_nudge_hi || "No reminder draft is available for this stream.")}</p>
          <p className="font-mono break-all text-[11px]">{String(collectFirst?.upi_payment_uri_preview || "No payment URI preview available.")}</p>
        </div>
      )}

      <div className="rounded-2xl bg-white border border-slate-200 shadow-sm p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-200">
          <div>
            <p className="text-xs font-extrabold uppercase tracking-wider text-[#0284C7]">
              Mandate-Scoped Treasury Decision Workflow · Sandbox
            </p>
            <h2 className="text-base font-extrabold text-[#002970]">
              Galla Autopilot: Evidence-First Supplier Payment Decisioning
            </h2>
          </div>
          <button
            type="button"
            onClick={startAutopilotStream}
            className="px-4 py-2.5 rounded-xl bg-[#00BAF2] hover:bg-[#00A2D6] text-white text-xs font-bold whitespace-nowrap"
          >
            {running ? "Sandbox Workflow Running..." : "Run 3-Case Sandbox Walkthrough"}
          </button>
        </div>

        {/* Interactive Scoped Mandate Controls (Live Edit -> Watch Autopilot Flip!) */}
        <div className="rounded-xl bg-[#F8FAFC] border border-slate-200 p-4 grid grid-cols-1 md:grid-cols-12 gap-3 items-end text-xs">
          <div className="md:col-span-2">
            <label className="flex items-center gap-2 font-bold text-[#002970]">
              <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />
              Decision Workflow Enabled
            </label>
            <p className="font-mono text-[10px] text-slate-500 mt-1">{String(mPayload?.mandate_id || "MND-SIGNED")}</p>
          </div>
          <div className="md:col-span-3">
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Max Single Auto-Pay (Rs.)</label>
            <input
              type="number"
              value={maxAutoPay}
              onChange={(e) => setMaxAutoPay(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono font-bold text-[#002970]"
            />
          </div>
          <div className="md:col-span-3">
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Min Net Profit Floor (Rs.)</label>
            <input
              type="number"
              value={minProfit}
              onChange={(e) => setMinProfit(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono font-bold text-[#00B976]"
            />
          </div>
          <div className="md:col-span-2">
            <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Max Flex-EDI (%)</label>
            <input
              type="number"
              value={maxSweep}
              min={5}
              max={15}
              onChange={(e) => setMaxSweep(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono font-bold text-[#002970]"
            />
          </div>
          <div className="md:col-span-2">
            <button
              type="button"
              disabled={saving}
              onClick={applyMandate}
              className="w-full py-2 rounded-lg bg-[#002970] text-white font-bold hover:bg-[#001F54]"
            >
              {saving ? "Signing..." : "Re-Sign Mandate"}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-6 rounded-xl border border-slate-200 overflow-hidden">
            <div className="bg-[#F8FAFC] px-3.5 py-2 border-b border-slate-200 flex items-center justify-between">
              <span className="text-[11px] font-extrabold uppercase text-[#002970]">CADENCE Counterparty Streams (Synthetic Demo Data)</span>
              <span className="font-mono text-[10px] font-bold text-[#D92D20]">
                Synthetic Missing-Inflow Estimate: Rs.{Number(cadence?.missing_expected_inflow_risk_inr || 0).toLocaleString("en-IN")}
              </span>
            </div>
            <div className="divide-y divide-slate-200 text-xs">
              {streams.map((s) => (
                <div key={String(s.counterparty)} className="px-3.5 py-2.5 flex items-center justify-between gap-2">
                  <div>
                    <p className="font-bold text-[#002970]">{String(s.counterparty)}</p>
                    <p className="font-mono text-[11px] text-slate-500">
                      {String(s.direction)} · Every {String(s.cadence_days_mean)}d · Avg Rs.{Number(s.avg_amount_inr).toLocaleString("en-IN")}
                    </p>
                  </div>
                  <span className={`font-mono text-[10px] font-extrabold px-2 py-1 rounded-md ${
                    s.status === "MISSING_EXPECTED_INFLOW"
                      ? "bg-red-100 text-[#D92D20]"
                      : s.status === "UPCOMING_RECURRING_OBLIGATION"
                      ? "bg-amber-100 text-amber-900"
                      : "bg-emerald-100 text-[#065F46]"
                  }`}>
                    {s.status === "MISSING_EXPECTED_INFLOW"
                      ? `OVERDUE ${String(s.days_overdue)}d (P=${String(s.p_absent_or_churn)})`
                      : String(s.status)}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="lg:col-span-6 rounded-xl border border-slate-200 bg-[#F8FAFC] p-3.5 space-y-2">
            <p className="text-[11px] font-extrabold uppercase text-[#002970]">Sandbox Decision Trace (FastAPI SSE)</p>
            {events.length === 0 ? (
              <p className="text-xs text-slate-500 py-8 text-center">
                Try editing Min Net Profit Floor (e.g. Rs.5,000 -&gt; Re-Sign Mandate) or click Run 3-Case Sandbox Walkthrough to watch the 6-gate backend execute or abort live!
              </p>
            ) : (
              <div className="space-y-2">
                {events.map((ev) => (
                  <div
                    key={String(ev.step)}
                    className={`rounded-lg border px-3 py-2 text-xs ${
                      ev.severity === "SUCCESS"
                        ? "bg-emerald-50 border-emerald-300 text-[#065F46]"
                        : ev.severity === "BLOCKED"
                        ? "bg-red-50 border-red-200 text-[#991B1B]"
                        : ev.severity === "AMBER"
                        ? "bg-amber-50 border-amber-200 text-amber-950"
                        : "bg-white border-slate-200 text-[#002970]"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-extrabold text-[11px]">
                        [{String(ev.stage)}] {String(ev.title)}
                      </span>
                      {Boolean(ev.latency_ms) && <span className="font-mono text-[10px]">{String(ev.latency_ms)}ms</span>}
                    </div>
                    <p className="text-[11px] mt-0.5 opacity-90">{String(ev.detail)}</p>
                    {Boolean(ev.kfs_pdf_url) && (
                      <a
                        href={`${API_BASE}${String(ev.kfs_pdf_url)}`}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-block mt-1 font-bold underline text-[#002970] text-[11px]"
                      >
                        Open Generated KFS Preview PDF
                      </a>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
