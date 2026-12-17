import React, { useEffect, useRef, useState } from "react";
import { fetchHoldLienPack, fetchHygieneAudit, fetchSection58Tracker } from "../lib/api";

type Dict = Record<string, any>;
const inr = (v: unknown) => `₹${Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

export const OnGroundShieldPanel: React.FC<{ merchantId: string; openingCash: number }> = ({ merchantId, openingCash }) => {
  const [hygiene, setHygiene] = useState<Dict | null>(null);
  const [sec58, setSec58] = useState<Dict | null>(null);
  const [holdPack, setHoldPack] = useState<Dict | null>(null);
  const [cashPct, setCashPct] = useState(3.5);
  const [spoofAudio, setSpoofAudio] = useState(false);
  const [showChecklist, setShowChecklist] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const sec58Seq = useRef(0);
  const holdSeq = useRef(0);

  const loadSec58 = async (pct: number) => {
    setCashPct(pct);
    const seq = ++sec58Seq.current;
    const total = 25000000;
    const cash = Math.round(total * (pct / 100));
    const dig = total - cash;
    try {
      const res = await fetchSection58Tracker({ annual_digital_receipts_inr: dig, annual_cash_receipts_inr: cash });
      if (seq === sec58Seq.current) {
        setSec58(res);
        setErr(null);
      }
    } catch (e) {
      if (seq === sec58Seq.current) {
        setErr(e instanceof Error ? e.message : "Could not evaluate Section 58 tracker.");
      }
    }
  };

  const loadHold = async (spoof: boolean) => {
    setSpoofAudio(spoof);
    const seq = ++holdSeq.current;
    try {
      const res = await fetchHoldLienPack({
        settled_bank_cash_inr: openingCash || 55000,
        aggregator_review_hold_inr: 18000,
        cyber_cell_lien_inr: 12000,
        soundbox_audio_played: spoof,
        switch_utr_confirmed: !spoof,
      });
      if (seq === holdSeq.current) {
        setHoldPack(res);
        setErr(null);
      }
    } catch (e) {
      if (seq === holdSeq.current) {
        setErr(e instanceof Error ? e.message : "Could not load Hold & Lien protection check.");
      }
    }
  };

  useEffect(() => {
    let alive = true;
    fetchHygieneAudit(merchantId, "GOODS")
      .then((res) => {
        if (alive) {
          setHygiene(res);
          setErr(null);
        }
      })
      .catch((e) => {
        if (alive) setErr(e instanceof Error ? e.message : "Could not load commingled UPI hygiene audit.");
      });
    loadSec58(3.5);
    loadHold(false);
    return () => {
      alive = false;
    };
  }, [merchantId, openingCash]);

  const checklist = (holdPack?.release_pack_72h_checklist || []) as Array<{ item: string; owner: string; purpose: string }>;

  return (
    <section className="g-card p-5 sm:p-6 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">
            Stage 0 Pre-Underwriting Hygiene · Commingling, Section 58 Tax &amp; Hold/Lien Guard
          </p>
          <h3 className="mt-1 text-lg font-extrabold text-[#173252]">
            Keep Shopkeepers on Digital UPI &amp; Keep Underwriting Clean
          </h3>
        </div>
        <span className="rounded-full bg-amber-50 px-2.5 py-1 text-[9px] font-extrabold text-amber-800 ring-1 ring-inset ring-amber-200">
          SYNTHETIC PREVIEW · NOT TAX/LEGAL ADVICE
        </span>
      </div>

      {err && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs font-semibold text-amber-900">
          Ground-truth preview warning: {err}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {!hygiene && !err && (
          <div className="rounded-xl border border-slate-200 p-4 space-y-2.5 animate-pulse">
            <div className="h-4 w-40 rounded bg-slate-200" />
            <div className="grid grid-cols-2 gap-2"><div className="h-12 rounded-lg bg-slate-100" /><div className="h-12 rounded-lg bg-slate-100" /></div>
            <div className="h-10 rounded bg-slate-100" />
          </div>
        )}
        {/* 1. Mixed Account / False GST Panic Shield */}
        {hygiene && (
          <div className="rounded-xl border border-slate-200 p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <p className="text-xs font-extrabold text-[#173252]">Commingling &amp; GST Cleaner</p>
              <span className={`rounded-full px-2 py-0.5 text-[9px] font-extrabold ${hygiene.false_gst_panic_prevented ? "bg-emerald-100 text-emerald-800" : "bg-sky-100 text-sky-800"}`}>
                {hygiene.false_gst_panic_prevented ? "FALSE PANIC STOPPED" : "CLEANED"}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2 text-[10px]">
              <div className="rounded-lg bg-rose-50 p-2">
                <span className="block text-[8px] font-bold uppercase text-rose-700">Raw UPI Credits</span>
                <b className="font-mono text-xs text-rose-900">{inr(hygiene.raw_total_upi_credits_inr)}</b>
              </div>
              <div className="rounded-lg bg-emerald-50 p-2">
                <span className="block text-[8px] font-bold uppercase text-emerald-700">Clean Credit Sales</span>
                <b className="font-mono text-xs text-emerald-900">{inr(hygiene.clean_underwriting_revenue_inr)}</b>
              </div>
            </div>
            <p className="text-[10px] leading-4 text-slate-600">
              Stripped <b>{inr(hygiene.non_turnover_commingled_noise_inr)}</b> in family ({inr(hygiene.buckets?.PERSONAL_FAMILY_TRANSFER)}) / self / refund noise. GST supply turnover: <b>{inr(hygiene.gst_supply_turnover_inr)}</b> (includes held sale) vs {inr(hygiene.gst_registration_threshold_inr)} limit.
            </p>
          </div>
        )}

        {!sec58 && !err && (
          <div className="rounded-xl border border-slate-200 p-4 space-y-2.5 animate-pulse">
            <div className="h-4 w-36 rounded bg-slate-200" />
            <div className="h-10 rounded bg-slate-100" />
            <div className="h-10 rounded bg-slate-100" />
          </div>
        )}
        {/* 2. Income Tax Act 2025 Section 58 Digital Bonus Tracker */}
        {sec58 && (
          <div className="rounded-xl border border-slate-200 p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <p className="text-xs font-extrabold text-[#173252]">IT Act 2025 Sec 58 Bonus</p>
              <span className={`rounded-full px-2 py-0.5 text-[9px] font-extrabold ${sec58.qualifies_for_3cr_ceiling && sec58.within_presumptive_ceiling ? "bg-emerald-100 text-emerald-800" : "bg-rose-100 text-rose-800"}`}>
                {sec58.status === "EXCEEDS_3CR_PRESUMPTIVE_CEILING"
                  ? "OVER ₹3Cr AUDIT"
                  : sec58.qualifies_for_3cr_ceiling
                  ? "6% / ₹3Cr OK"
                  : "DROPPED TO ₹2Cr"}
              </span>
            </div>
            <label className="block text-[10px] font-bold text-slate-600">
              <span className="flex justify-between"><span>Cash + Bearer Share (≤5% rule)</span><b>{cashPct.toFixed(1)}%</b></span>
              <input type="range" min={1} max={8} step={0.5} value={cashPct} onChange={(e) => loadSec58(Number(e.target.value))} className="mt-1 w-full accent-sky-600" />
            </label>
            <p className="text-[10px] leading-4 text-slate-600">
              Digital share <b>{String(sec58.digital_share_pct)}%</b> · Est. tax saved at 6% vs 8%: <b className="text-emerald-700">{inr(sec58.estimated_annual_tax_saved_inr)}/yr</b> (Advance tax due 15 Mar 2027).
            </p>
          </div>
        )}

        {!holdPack && !err && (
          <div className="rounded-xl border border-slate-200 p-4 space-y-2.5 animate-pulse">
            <div className="h-4 w-44 rounded bg-slate-200" />
            <div className="h-12 rounded bg-slate-100" />
            <div className="h-9 rounded-lg bg-slate-100" />
          </div>
        )}
        {/* 3. Five-Truth Hold/Lien & Counterfeit Audio Guard */}
        {holdPack && (
          <div className="rounded-xl border border-slate-200 p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <p className="text-xs font-extrabold text-[#173252]">Hold, Cyber Lien &amp; Audio Guard</p>
              <span className={`rounded-full px-2 py-0.5 text-[9px] font-extrabold ${holdPack.counterfeit_soundbox_audio_suspected || holdPack.encumbrance_exceeds_balance ? "bg-rose-100 text-rose-800" : "bg-amber-100 text-amber-900"}`}>
                {holdPack.counterfeit_soundbox_audio_suspected
                  ? "SPOOF AUDIO ALERT"
                  : holdPack.encumbrance_exceeds_balance
                  ? `SHORTFALL ${inr(holdPack.lien_shortfall_inr)}`
                  : `${inr(holdPack.total_encumbered_inr)} LOCKED`}
              </span>
            </div>
            <p className="text-[10px] leading-4 text-slate-600">
              True spendable cash: <b className="text-[#173252]">{inr(holdPack.truly_spendable_cash_inr)}</b> (excludes {inr(holdPack.aggregator_review_hold_inr)} PA hold + {inr(holdPack.cyber_cell_lien_inr)} cyber lien).
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => loadHold(!spoofAudio)}
                className="flex-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-[10px] font-bold text-[#173252] hover:bg-slate-100"
              >
                {spoofAudio ? "Restore UTR" : "Test Audio Spoof"}
              </button>
              <button
                type="button"
                onClick={() => setShowChecklist((v) => !v)}
                className="flex-1 rounded-lg bg-[#071d3d] px-2.5 py-1.5 text-[10px] font-bold text-white hover:bg-[#0c3163]"
              >
                {showChecklist ? "Hide Pack" : `Inspect 72h Pack (${checklist.length})`}
              </button>
            </div>
          </div>
        )}
      </div>

      {showChecklist && checklist.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-[10px] font-extrabold uppercase tracking-wider text-[#173252]">
              72-Hour Bona-Fide Merchant Release Evidence Pack ({checklist.length} Items)
            </p>
            <span className="text-[10px] text-slate-500">{String(holdPack?.legal_note || "")}</span>
          </div>
          <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
            {checklist.map((c, idx) => (
              <div key={`${c.item}-${idx}`} className="rounded-lg border border-slate-200 bg-white p-2.5 text-[10px]">
                <div className="flex items-center justify-between gap-2">
                  <b className="text-[#173252]">{c.item}</b>
                  <span className="rounded bg-sky-50 px-1.5 py-0.5 text-[9px] font-bold text-sky-800">{c.owner}</span>
                </div>
                <p className="mt-1 text-slate-600">{c.purpose}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
};
