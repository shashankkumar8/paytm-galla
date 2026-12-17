import React, { useEffect, useState } from "react";
import { API_BASE } from "../lib/api";

type Dict = Record<string, any>;
const inr = (v: unknown) => `₹${Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

interface Props {
  reminder: Dict | null;
  zeroDebtWin: Dict | null;
  decision: Dict | null;
  slowDayShield: Dict | null;
  onCopy: (text: string, label: string) => void;
}

export const ZeroDebtAndReminderCard: React.FC<Props> = ({
  reminder,
  zeroDebtWin,
  decision,
  slowDayShield,
  onCopy,
}) => {
  const [draft, setDraft] = useState("");
  const [approvedPreview, setApprovedPreview] = useState(false);

  useEffect(() => {
    setDraft(String(reminder?.draft_message || ""));
    setApprovedPreview(false);
  }, [reminder?.draft_message, reminder?.buyer_name, reminder?.days_overdue]);

  const winType = String(zeroDebtWin?.win_type || "");
  const isBlockedGuard =
    winType === "NON_COMPLIANT_DLG_BLOCKED" ||
    winType === "FRAUD_OR_COLLUSION_BLOCKED" ||
    winType === "LOW_VALUE_LOAN_BLOCKED";

  return (
    <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
      {/* Left: Relationship-Safe Buyer Reminder */}
      <section className="g-card p-5 space-y-3.5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">
              Relationship-Safe Buyer Reminder (0% First)
            </p>
            <h3 className="mt-1 text-base font-extrabold text-[#173252]">
              {reminder ? `${String(reminder.buyer_name)} · ${inr(reminder.amount_inr)}` : "All Buyers On Schedule"}
            </h3>
          </div>
          {reminder && (
            <span className="rounded-full bg-amber-50 px-2.5 py-1 text-[9px] font-extrabold text-amber-800 ring-1 ring-inset ring-amber-200">
              {String(reminder.tone_label)}
            </span>
          )}
        </div>

        {reminder ? (
          <>
            <p className="rounded-xl bg-slate-50 border border-slate-200/80 px-3 py-2 text-[11px] leading-5 text-slate-600">
              {String(reminder.cadence_respect_note)}
            </p>
            <textarea
              aria-label="Editable relationship-safe buyer reminder"
              rows={3}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white p-3 text-xs leading-5 text-[#173252] outline-none focus:border-sky-400"
            />
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[10px] font-semibold text-slate-500">
                Merchant approval required · Draft preview only (not sent)
              </span>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setApprovedPreview(true);
                    onCopy(draft, "Polite buyer reminder");
                  }}
                  className="rounded-xl bg-[#062B69] px-3.5 py-2 text-[11px] font-bold text-white hover:bg-[#0A3B87]"
                >
                  {approvedPreview ? "Approved & Copied" : "Approve & Copy Draft"}
                </button>
                <button
                  type="button"
                  onClick={() => onCopy(String(reminder.upi_uri_preview || ""), "UPI payment preview")}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-[11px] font-bold text-[#173252] hover:bg-slate-50"
                >
                  Copy UPI Preview
                </button>
              </div>
            </div>
          </>
        ) : (
          <p className="text-xs text-slate-500 py-4">No overdue recurring buyer inflow detected in this scenario.</p>
        )}
      </section>

      {/* Right: Zero-Debt Win / Guard Receipt Card */}
      <section className={`g-card p-5 space-y-3.5 border ${isBlockedGuard ? "border-rose-200 bg-rose-50/30" : "border-emerald-200 bg-emerald-50/30"}`}>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className={`text-[10px] font-extrabold uppercase tracking-[.16em] ${isBlockedGuard ? "text-rose-700" : "text-emerald-700"}`}>
              {String(zeroDebtWin?.badge || "ZERO-DEBT WIN RECEIPT")}
            </p>
            <h3 className="mt-1 text-base font-extrabold text-[#173252]">
              {String(zeroDebtWin?.headline || "Merchant Liquidity Protected")}
            </h3>
          </div>
          <span className={`rounded-full px-2.5 py-1 text-[9px] font-extrabold ring-1 ring-inset ${
            isBlockedGuard
              ? "bg-rose-100 text-rose-800 ring-rose-200"
              : "bg-emerald-100 text-emerald-800 ring-emerald-200"
          }`}>
            {isBlockedGuard ? "BLOCKED SAFELY" : "ZERO-DEBT WIN"}
          </span>
        </div>

        <p className="text-xs leading-5 text-slate-700">
          {String(zeroDebtWin?.merchant_takeaway || "Galla evaluated recovery options and policy guardrails before recommending credit.")}
        </p>

        <div className="grid grid-cols-3 gap-2.5 text-center">
          <div className="rounded-xl bg-white border border-slate-200/80 p-2.5">
            <span className="block text-[9px] font-bold uppercase text-slate-500">
              {isBlockedGuard ? "Blocked Exposure" : "Debt Avoided"}
            </span>
            <b className="mt-1 block font-mono text-sm text-[#173252]">
              {inr(zeroDebtWin?.debt_avoided_or_blocked_inr)}
            </b>
          </div>
          <div className="rounded-xl bg-white border border-slate-200/80 p-2.5">
            <span className="block text-[9px] font-bold uppercase text-slate-500">Est. Cost Saved</span>
            <b className="mt-1 block font-mono text-sm text-emerald-700">
              {inr(zeroDebtWin?.estimated_interest_saved_inr)}
            </b>
          </div>
          <div className="rounded-xl bg-white border border-slate-200/80 p-2.5">
            <span className="block text-[9px] font-bold uppercase text-slate-500">Slow-Day Shield</span>
            <b className="mt-1 block font-mono text-sm text-sky-800">
              {Number(slowDayShield?.flex_slow_days_shielded || 0)}d @ Rs.0
            </b>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[10px] text-slate-500">
          <span>Sandbox simulation receipt · No real funds moved</span>
          {Boolean(decision?.kfs_pdf_url) && (
            <a
              href={`${API_BASE}${String(decision?.kfs_pdf_url)}`}
              target="_blank"
              rel="noreferrer"
              className="font-extrabold text-[#062B69] underline"
            >
              Download Signed KFS Preview PDF
            </a>
          )}
        </div>
      </section>
    </div>
  );
};
