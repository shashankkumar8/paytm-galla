import React, { useEffect, useState } from "react";
import { checkNpciPurpose, fetchMdrArbitrage, fetchUliPacket, simulateSplitSettlement } from "../lib/api";

interface Props {
  merchantId: string;
}

export const SplitSettlementAndMdrPanel: React.FC<Props> = ({ merchantId }) => {
  const [dailyInflow, setDailyInflow] = useState(24000);
  const [partnerBank, setPartnerBank] = useState("HDFC");
  const [splitRes, setSplitRes] = useState<Record<string, unknown> | null>(null);

  const [monthlyP2mGmv, setMonthlyP2mGmv] = useState(350000);
  const [mdrRes, setMdrRes] = useState<Record<string, unknown> | null>(null);

  const [selectedMcc, setSelectedMcc] = useState("5122");
  const [purposeRes, setPurposeRes] = useState<Record<string, unknown> | null>(null);
  const [uliPacket, setUliPacket] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    const load = async () => {
      try {
        const [sp, mdr, purp, uli] = await Promise.all([
          simulateSplitSettlement({
            merchant_id: merchantId,
            daily_customer_inflow_inr: dailyInflow,
            active_loan_outstanding_inr: 64000,
            flex_sweep_pct: 8.0,
            partner_bank: partnerBank,
          }),
          fetchMdrArbitrage("M0001", monthlyP2mGmv),
          checkNpciPurpose(selectedMcc, true),
          fetchUliPacket(merchantId, 64000),
        ]);
        setSplitRes(sp);
        setMdrRes(mdr);
        setPurposeRes(purp);
        setUliPacket(uli);
      } catch {
        // Offline handled
      }
    };
    load();
  }, [merchantId]);

  const updateSplit = async (inflow: number, bank: string) => {
    setDailyInflow(inflow);
    setPartnerBank(bank);
    setSplitRes(
      await simulateSplitSettlement({
        merchant_id: merchantId,
        daily_customer_inflow_inr: inflow,
        active_loan_outstanding_inr: 64000,
        flex_sweep_pct: 8.0,
        partner_bank: bank,
      })
    );
  };

  const splits = (splitRes?.splits as Array<Record<string, unknown>>) || [];

  return (
    <div className="space-y-5">
      {/* Paytm Multi-Bank Split Settlement + Slow-Day Shield Live Simulator */}
      <div className="rounded-2xl bg-white border border-slate-200 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-extrabold uppercase tracking-wider text-[#0284C7]">
              Native Paytm Production Rail (business.paytm.com/settlement · Zero PPBL)
            </p>
            <h2 className="text-lg font-extrabold text-[#002970]">
              Paytm Multi-Bank Split Settlements + Flex-EDI Slow-Day Shield
            </h2>
          </div>
          <div className="flex gap-1.5">
            {["HDFC", "AXIS", "SBI", "YES"].map((b) => (
              <button
                key={b}
                type="button"
                onClick={() => updateSplit(dailyInflow, b)}
                className={`px-3 py-1.5 rounded-lg font-mono text-xs font-bold border ${
                  partnerBank === b ? "bg-[#002970] text-white border-[#002970]" : "bg-white text-slate-700 border-slate-300"
                }`}
              >
                @pt{b.toLowerCase()}
              </button>
            ))}
          </div>
        </div>

        <div className="rounded-xl bg-[#F8FAFC] border border-slate-200 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-bold">
            <span>Today&apos;s Customer Soundbox QR Collections (drag below Rs. 7,000 to trigger Monsoon Slow-Day Shield):</span>
            <span className="font-mono text-base text-[#002970]">Rs.{dailyInflow.toLocaleString("en-IN")}</span>
          </div>
          <input
            type="range"
            min={1500}
            max={45000}
            step={500}
            value={dailyInflow}
            onChange={(e) => updateSplit(Number(e.target.value), partnerBank)}
            className="w-full"
          />
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => updateSplit(3200, partnerBank)} className="px-3 py-1 rounded-lg bg-emerald-50 border border-emerald-300 text-[#065F46] text-xs font-bold">
              Simulate Monsoon Slow Day (Rs. 3,200)
            </button>
            <button type="button" onClick={() => updateSplit(28500, partnerBank)} className="px-3 py-1 rounded-lg bg-[#EEF7FD] border border-[#BAE6FD] text-[#002970] text-xs font-bold">
              Simulate Busy Weekend (Rs. 28,500)
            </button>
          </div>
        </div>

        {splitRes && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {splits.map((s) => (
              <div key={String(s.destination)} className="rounded-xl border border-slate-200 p-4 bg-white">
                <p className="text-[10px] font-bold uppercase text-slate-500">{String(s.destination)}</p>
                <p className="font-mono text-2xl font-extrabold text-[#002970] mt-1">
                  Rs.{Number(s.amount_inr).toLocaleString("en-IN")}
                </p>
                <p className="font-mono text-xs text-slate-600">{String(s.share_pct)}% of today&apos;s inflow</p>
              </div>
            ))}
            <div className={`rounded-xl border p-4 ${splitRes.slow_day_shield_triggered ? "bg-emerald-50 border-emerald-300" : "bg-[#F5F7FA] border-slate-200"}`}>
              <p className="text-[10px] font-bold uppercase text-slate-500">Slow-Day Shield Status</p>
              <p className={`text-base font-extrabold mt-1 ${splitRes.slow_day_shield_triggered ? "text-[#065F46]" : "text-[#002970]"}`}>
                {splitRes.slow_day_shield_triggered ? "SHIELD ENGAGED (Rs.0 Sweep, Rs.0 Penalty)" : "NORMAL AUTO-SWEEP (8%)"}
              </p>
              <p className="font-mono text-[11px] text-slate-600 mt-1">
                Cutoff: &lt; Rs.{Number(splitRes.slow_day_shield_cutoff_inr).toLocaleString("en-IN")}
              </p>
            </div>
          </div>
        )}
      </div>

      {/* NPCI Oct 15, 2026 0.4% MDR-to-Credit Arbitrage */}
      {mdrRes && (
        <div className="rounded-2xl bg-gradient-to-r from-[#002970] to-[#003F9A] text-white p-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="max-w-xl">
              <p className="text-xs font-bold uppercase tracking-wider text-[#7DD3FC]">
                NPCI Oct 15, 2026 UPI MDR Framework (0.4% capped at Rs.300 above Rs.2,000; 0% P2PM &lt;= Rs.1L/mo)
              </p>
              <h3 className="text-lg font-extrabold mt-1">
                Staying Transparent on Paytm P2M Pays For Itself {String(mdrRes.mdr_to_discount_roi_multiple)}x Over
              </h3>
              <div className="mt-3 flex items-center gap-3 text-xs">
                <span>Monthly &gt;Rs.2,000 P2M GMV:</span>
                <input
                  type="range"
                  min={150000}
                  max={800000}
                  step={50000}
                  value={monthlyP2mGmv}
                  onChange={async (e) => {
                    const v = Number(e.target.value);
                    setMonthlyP2mGmv(v);
                    setMdrRes(await fetchMdrArbitrage("M0001", v));
                  }}
                  className="w-44"
                />
                <span className="font-mono font-bold">Rs.{monthlyP2mGmv.toLocaleString("en-IN")}</span>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3 text-center">
              <div className="rounded-xl bg-white/10 px-4 py-3">
                <p className="text-[10px] uppercase text-sky-200">Monthly 0.4% MDR</p>
                <p className="font-mono text-base font-extrabold">Rs.{Number(mdrRes.monthly_mdr_cost_inr).toLocaleString("en-IN")}</p>
              </div>
              <div className="rounded-xl bg-white/10 px-4 py-3">
                <p className="text-[10px] uppercase text-sky-200">Limit Unlocked</p>
                <p className="font-mono text-base font-extrabold text-[#7DD3FC]">+Rs.{Number(mdrRes.unlocked_credit_limit_delta_inr).toLocaleString("en-IN")}</p>
              </div>
              <div className="rounded-xl bg-[#00B976] px-4 py-3">
                <p className="text-[10px] uppercase text-emerald-50">Net Monthly Gain</p>
                <p className="font-mono text-base font-extrabold">+Rs.{Number(mdrRes.net_monthly_merchant_gain_inr).toLocaleString("en-IN")}</p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* NPCI Credit Line Purpose-Tagging + RBIH ULI Gateway Adapter */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-6 rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
          <p className="text-xs font-extrabold uppercase text-[#0284C7]">NPCI Sept 18, 2026 Consolidated Circular (Sec 26.8)</p>
          <h3 className="text-base font-extrabold text-[#002970]">Credit Line on UPI Purpose-Tagging Guard</h3>
          <div className="flex flex-wrap gap-2">
            {[
              ["5122", "5122 Pharma Wholesale (Approved)"],
              ["5411", "5411 Kirana Wholesale (Approved)"],
              ["7995", "7995 Gaming / Personal (Blocked)"],
            ].map(([mcc, label]) => (
              <button
                key={mcc}
                type="button"
                onClick={async () => {
                  setSelectedMcc(mcc);
                  setPurposeRes(await checkNpciPurpose(mcc, true));
                }}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold border ${
                  selectedMcc === mcc ? "bg-[#002970] text-white border-[#002970]" : "bg-white text-slate-700 border-slate-300"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
          {purposeRes && (
            <div className={`rounded-xl border p-3.5 text-xs ${purposeRes.purpose_tag_compliant ? "bg-emerald-50 border-emerald-300 text-[#065F46]" : "bg-red-50 border-red-300 text-[#991B1B]"}`}>
              <p className="font-extrabold">
                {purposeRes.purpose_tag_compliant ? "PURPOSE-TAG APPROVED FOR DIRECT SUPPLIER SETTLEMENT" : "END-USE VIOLATION BLOCKED"}
              </p>
              <p className="mt-1">{String(purposeRes.rejection_reason || purposeRes.mcc_description)}</p>
            </div>
          )}
        </div>

        <div className="lg:col-span-6 rounded-2xl bg-white border border-slate-200 p-5 space-y-2">
          <p className="text-xs font-extrabold uppercase text-[#0284C7]">RBIH Unified Lending Interface (138 Live Lenders · 3.05 Cr Nov 2026 Calls)</p>
          <h3 className="text-base font-extrabold text-[#002970]">Standardized ULI Origination Packet (-60% Origination Cost)</h3>
          {uliPacket && (
            <pre className="rounded-xl bg-[#F8FAFC] border border-slate-200 p-3 font-mono text-[10.5px] overflow-x-auto max-h-48">
              {JSON.stringify(uliPacket, null, 2)}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
};
