import React, { useEffect, useState } from "react";
import { fetchSoundboxPreview } from "../lib/api";

type Dict = Record<string, any>;
const inr = (v: unknown) => `₹${Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

interface Props {
  merchantId: string;
  language: "hinglish" | "english";
  liveSoundbox?: Dict | null;
  liveWaterfall?: Dict | null;
  liveMunim?: Dict | null;
  onAction: (page: "collections" | "invoices") => void;
}

export const SoundboxMunimCard: React.FC<Props> = ({
  merchantId,
  language,
  liveSoundbox,
  liveWaterfall,
  liveMunim,
  onAction,
}) => {
  const [fallbackData, setFallbackData] = useState<Dict | null>(null);

  useEffect(() => {
    if (liveSoundbox && liveWaterfall) return;
    let alive = true;
    fetchSoundboxPreview(merchantId, language)
      .then((res) => { if (alive) setFallbackData(res); })
      .catch(() => { if (alive) setFallbackData(null); });
    return () => { alive = false; };
  }, [merchantId, language, liveSoundbox, liveWaterfall]);

  const sb = (liveSoundbox || fallbackData?.soundbox_dual_display) as Dict | undefined;
  const front = sb?.front_screen as Dict | undefined;
  const wf = (liveWaterfall || fallbackData?.liquidity_waterfall) as Dict | undefined;
  const munim = (liveMunim || fallbackData?.munim) as Dict | undefined;
  const truth = (sb?.truth_separation_panel || {}) as Dict;
  const budget = (sb?.nudge_budget || {}) as Dict;
  if (!sb || !front || !wf) {
    return (
      <section className="g-card p-5 sm:p-6" aria-busy="true" aria-label="Loading Soundbox Munim preview">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-[300px_1fr] items-center animate-pulse">
          <div className="mx-auto w-full max-w-[295px] h-64 rounded-[24px] bg-slate-200" />
          <div className="space-y-3">
            <div className="h-3 w-44 rounded bg-slate-200" />
            <div className="h-6 w-3/4 rounded bg-slate-200" />
            <div className="h-14 w-full rounded-xl bg-slate-100" />
            <div className="grid grid-cols-3 gap-2">
              <div className="h-14 rounded-xl bg-slate-100" />
              <div className="h-14 rounded-xl bg-slate-100" />
              <div className="h-14 rounded-xl bg-slate-100" />
            </div>
          </div>
        </div>
      </section>
    );
  }

  const visible = Math.max(1, Number(front.bank_balance_visible_inr || 1));
  const safe = Math.max(0, Number(front.true_safe_to_spend_p10_inr || 0));
  const safePct = Math.min(100, Math.round((safe / visible) * 100));
  const illusionGap = Number(front.cash_illusion_gap_inr || 0);
  const accentMap: Record<string, string> = {
    AMBER: "bg-amber-400 text-[#071d3d]",
    BLUE: "bg-[#00BAF2] text-[#071d3d]",
    GREEN: "bg-emerald-400 text-[#071d3d]",
  };
  const topCls = accentMap[String(sb.accent_tone || "BLUE")] || accentMap.BLUE;

  return (
    <section className="g-card overflow-hidden p-5 sm:p-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[300px_1fr] items-center">
        {/* Dual-Display AI Soundbox Preview */}
        <div className="mx-auto w-full max-w-[295px] rounded-[24px] bg-[#071d3d] p-3.5 shadow-xl border border-slate-700/60">
          <div className={`rounded-xl px-3 py-1.5 text-center font-mono text-[11px] font-extrabold tracking-wide ${topCls}`}>
            {String(sb.top_strip_status)}
          </div>
          <div className="mt-2.5 rounded-2xl bg-white p-3.5 text-[#102A43] space-y-2.5">
            <div className="flex items-center justify-between text-[9px] font-extrabold uppercase tracking-wider text-slate-500">
              <span>AI Soundbox Munim</span>
              <span className="text-sky-700">{language === "hinglish" ? "HINGLISH" : "EN"}</span>
            </div>
            <p className="text-xs font-extrabold text-[#071d3d] truncate">{String(front.merchant_label)}</p>
            <div className="grid grid-cols-2 gap-2 text-[10px]">
              <div className="rounded-lg bg-slate-50 p-2">
                <span className="block text-[8px] font-bold uppercase text-slate-400">App Balance</span>
                <b className="font-mono text-xs text-slate-700">{inr(front.bank_balance_visible_inr)}</b>
              </div>
              <div className="rounded-lg bg-emerald-50 p-2">
                <span className="block text-[8px] font-bold uppercase text-emerald-700">True Safe</span>
                <b className="font-mono text-xs text-emerald-800">{inr(safe)}</b>
              </div>
            </div>
            <button
              type="button"
              onClick={() => onAction(String(munim?.recommended_action) === "RECOVER_OWN_CASH_FIRST" ? "collections" : "invoices")}
              className="w-full rounded-xl bg-[#071d3d] py-2 text-[10px] font-extrabold text-white hover:bg-[#0c3163]"
            >
              {String(front.primary_cta)}
            </button>
          </div>
          <div className="mt-2.5 flex items-center justify-between px-1 text-[9px] font-bold text-slate-300">
            <span>Nudges: {String(budget.alerts_sent_today ?? munim?.alerts_sent_today ?? 0)}/{String(budget.daily_low_priority_cap ?? 2)} cap</span>
            <span>Opt-in voice only</span>
          </div>
        </div>

        {/* Right: Calm Merchant Explanation + 3-Truth Separation Strip */}
        <div className="space-y-4">
          <div>
            <p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">
              {language === "hinglish" ? "AI Soundbox Munim · Hinglish Voice Preview" : "AI Soundbox Munim · Daily Cash Clarity"}
            </p>
            <h3 className="mt-1 text-lg font-extrabold text-[#102A43]">
              {language === "hinglish"
                ? "Asli Safe-to-Spend dekhein - sirf app balance par bharosa na karein"
                : "See true Safe-to-Spend - not just the app balance"}
            </h3>
            <p className="mt-1.5 rounded-xl bg-[#F6F8FC] border border-slate-200/80 px-3.5 py-2.5 text-xs leading-5 text-slate-700">
              &ldquo;{String(sb.voice_script_opt_in_only)}&rdquo;
            </p>
          </div>

          <div className="space-y-1.5">
            <div className="flex flex-wrap justify-between text-[11px] font-bold text-[#173252]">
              <span>Visible Bank Cash: {inr(visible)}</span>
              <span className="text-rose-700">Needed for Upcoming Bill: {inr(illusionGap)}</span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-rose-100">
              <div className="h-full bg-emerald-500 transition-all" style={{ width: `${safePct}%` }} />
            </div>
          </div>

          {/* Explicit 3-Truth Separation Strip */}
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3 text-[10px]">
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-2.5">
              <span className="block font-extrabold uppercase text-emerald-800">1. Payment Truth</span>
              <p className="mt-0.5 font-semibold text-[#173252]">{String(truth.payment_truth || "Confirmed paid via switch")}</p>
            </div>
            <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-2.5">
              <span className="block font-extrabold uppercase text-amber-800">2. Soundbox Alert Truth</span>
              <p className="mt-0.5 font-semibold text-[#173252]">{String(truth.soundbox_alert_truth || "Silent audio != failed payment")}</p>
            </div>
            <div className="rounded-xl border border-sky-200 bg-sky-50/50 p-2.5">
              <span className="block font-extrabold uppercase text-sky-800">3. Bank Settlement (UTR)</span>
              <p className="mt-0.5 font-semibold text-[#173252]">{String(truth.bank_settlement_truth || "UTR settled vs pending batch")}</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
