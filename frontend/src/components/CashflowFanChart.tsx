import React from "react";

interface ForecastDay {
  date: string;
  day_offset: number;
  p10_inflow_inr: number;
  p50_inflow_inr: number;
  p90_inflow_inr: number;
  payable_due_inr: number;
  projected_p10_balance_inr: number;
  projected_p50_balance_inr: number;
  scenario_p10_balance_inr?: number;
  scenario_p50_balance_inr?: number;
}

interface Props {
  days: ForecastDay[];
  cliffDate: string | null;
  stackedCount: number;
}

export const CashflowFanChart: React.FC<Props> = ({ days, cliffDate, stackedCount }) => {
  if (!days || days.length === 0) return null;
  const W = 700;
  const H = 250;
  const padL = 66;
  const padR = 20;
  const padT = 22;
  const padB = 34;

  const isScenario = days.some((d) => typeof d.scenario_p10_balance_inr === "number");
  const p10Value = (d: ForecastDay) => isScenario ? (d.scenario_p10_balance_inr ?? d.projected_p10_balance_inr) : d.projected_p10_balance_inr;
  const p50Value = (d: ForecastDay) => isScenario ? (d.scenario_p50_balance_inr ?? d.projected_p50_balance_inr) : d.projected_p50_balance_inr;
  const vals = days.flatMap((d) => [p10Value(d), p50Value(d), 0]);
  const rawMin = Math.min(...vals);
  const rawMax = Math.max(...vals, 25000);
  const rawSpan = Math.max(rawMax - rawMin, 1);
  const minV = rawMin - rawSpan * 0.08;
  const maxV = rawMax + rawSpan * 0.08;
  const span = Math.max(maxV - minV, 1);

  const xAt = (i: number) => padL + (i / Math.max(days.length - 1, 1)) * (W - padL - padR);
  const yAt = (v: number) => padT + ((maxV - v) / span) * (H - padT - padB);

  const p50Points = days.map((d, i) => `${xAt(i).toFixed(1)},${yAt(p50Value(d)).toFixed(1)}`).join(" ");
  const p10Points = days.map((d, i) => `${xAt(i).toFixed(1)},${yAt(p10Value(d)).toFixed(1)}`).join(" ");
  const bandPolygon = [
    ...days.map((d, i) => `${xAt(i).toFixed(1)},${yAt(p50Value(d)).toFixed(1)}`),
    ...days.slice().reverse().map((d, ri) => `${xAt(days.length - 1 - ri).toFixed(1)},${yAt(p10Value(d)).toFixed(1)}`),
  ].join(" ");

  const zeroY = yAt(0);
  const cliffIdx = cliffDate ? days.findIndex((d) => d.date === cliffDate) : -1;

  return (
    <div className="rounded-2xl bg-white border border-slate-200 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-[#002970]">
            {isScenario ? "Recovery scenario cashflow" : "14-day cashflow trajectory"} ({stackedCount} scheduled obligation{stackedCount > 1 ? "s" : ""})
          </p>
          <p className="text-[11px] text-slate-500">
            {isScenario ? "Hypothetical recovery is layered over the unchanged baseline; it is not a confirmed receipt." : "P10 cautious and P50 median model paths. These are planning estimates, not bank balances."}
          </p>
        </div>
        <div className="flex items-center gap-3 text-[11px] font-semibold">
          <span className="inline-flex items-center gap-1 text-[#002970]">
            <span className="w-2.5 h-2.5 rounded-full bg-[#002970]" /> {isScenario ? "P50 Scenario" : "P50 Median"}
          </span>
          <span className="inline-flex items-center gap-1 text-[#D92D20]">
            <span className="w-2.5 h-2.5 rounded-full bg-[#D92D20]" /> {isScenario ? "P10 Scenario" : "P10 Conservative Floor"}
          </span>
        </div>
      </div>

      <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-60 bg-[#F8FAFC] rounded-xl border border-slate-200">
        <line x1={padL} y1={zeroY} x2={W - padR} y2={zeroY} stroke="#D92D20" strokeDasharray="4 4" strokeWidth={1.2} />
        <text x={padL - 8} y={zeroY + 4} textAnchor="end" fontSize="10" fontWeight="700" fill="#D92D20">
          Rs.0
        </text>
        <polygon points={bandPolygon} fill="#00BAF2" opacity={0.14} />
        <polyline fill="none" stroke="#002970" strokeWidth={2.5} points={p50Points} />
        <polyline fill="none" stroke="#D92D20" strokeWidth={2.2} strokeDasharray="5 3" points={p10Points} />

        {cliffIdx >= 0 && (
          <g>
            <line x1={xAt(cliffIdx)} y1={padT} x2={xAt(cliffIdx)} y2={H - padB} stroke="#D92D20" strokeWidth={2} />
            <rect x={Math.min(W - 144, xAt(cliffIdx) + 6)} y={padT + 4} width={132} height={22} rx={6} fill="#D92D20" />
            <text
              x={Math.min(W - 144, xAt(cliffIdx) + 6) + 66}
              y={padT + 19}
              textAnchor="middle"
              fontSize="10"
              fontWeight="700"
              fill="#FFFFFF"
            >
              CLIFF: {cliffDate}
            </text>
          </g>
        )}

        {days.map((d, i) =>
          i % 2 === 0 ? (
            <text
              key={d.date}
              x={xAt(i)}
              y={H - 12}
              textAnchor="middle"
              fontSize="9.5"
              fill="#475569"
              fontFamily="ui-monospace, monospace"
            >
              {d.date.slice(5)}
            </text>
          ) : null
        )}
      </svg>
    </div>
  );
};
