import React from "react";

export interface ScenarioPresetItem {
  id: string;
  label: string;
  short_tag: string;
  description: string;
}

const DEFAULT_PRESETS: ScenarioPresetItem[] = [
  { id: "NORMAL_CYCLE", label: "Normal Cycle", short_tag: "Baseline", description: "Regular inflows with 1 overdue B2B buyer and verified repeat supplier." },
  { id: "FESTIVAL_SURGE_40", label: "Festival Surge +40%", short_tag: "+40% Sales", description: "Festive inflows expand Safe-to-Spend and reduce borrowing." },
  { id: "MONSOON_BANDH_SLUMP_35", label: "Monsoon / Bandh -35%", short_tag: "-35% Slump", description: "Slow-day drop triggers Slow-Day Shield (Rs.0 sweep, Rs.0 penalty)." },
  { id: "B2B_BUYER_7DAY_DELAY", label: "Buyer 7-Day Delay", short_tag: "+7d Late", description: "Escalates relationship-safe reminder for 0% cash recovery first." },
  { id: "FAKE_COUSIN_GSTIN_COLLUSION", label: "Fake Cousin GSTIN", short_tag: "Collusion", description: "Unestablished supplier history triggers G7 Anti-Collusion hold." },
  { id: "REVOLVING_DLG_TOGGLE", label: "Revolving DLG", short_tag: "RBI Block", description: "Tests RBI DLD 2025 prohibition of DLG on revolving credit." },
];

interface Props {
  activeScenarioId: string;
  busy: boolean;
  presets?: ScenarioPresetItem[];
  onSelect: (scenarioId: string) => void;
  onOpenInspector: () => void;
  onExportMarkdown: () => void;
}

export const ScenarioSimulatorBar: React.FC<Props> = ({
  activeScenarioId,
  busy,
  presets,
  onSelect,
  onOpenInspector,
  onExportMarkdown,
}) => {
  const list = presets && presets.length ? presets : DEFAULT_PRESETS;
  const current = list.find((p) => p.id === activeScenarioId) || list[0];

  return (
    <section className="g-card p-4 sm:p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-sky-700">
            Live Festival, Slump &amp; Policy Stress Simulator
          </p>
          <p className="mt-0.5 text-xs text-slate-600">{current.description}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onExportMarkdown}
            disabled={busy}
            className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-[11px] font-bold text-[#173252] hover:bg-slate-50 disabled:opacity-50"
          >
            Export Summary (.md)
          </button>
          <button
            type="button"
            onClick={onOpenInspector}
            className="rounded-xl bg-[#071d3d] px-3 py-1.5 text-[11px] font-bold text-white hover:bg-[#0c3163]"
          >
            Judge / Risk Inspector
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
        {list.map((item) => {
          const active = item.id === activeScenarioId;
          const isAlert = item.id === "FAKE_COUSIN_GSTIN_COLLUSION" || item.id === "REVOLVING_DLG_TOGGLE";
          const cls = active
            ? isAlert
              ? "border-rose-500 bg-rose-50 text-rose-900 ring-1 ring-rose-300"
              : "border-[#062B69] bg-[#062B69] text-white"
            : "border-slate-200 bg-slate-50/70 text-[#173252] hover:border-sky-300 hover:bg-white";
          return (
            <button
              key={item.id}
              type="button"
              disabled={busy}
              onClick={() => onSelect(item.id)}
              className={`rounded-xl border px-3 py-2 text-left transition disabled:opacity-60 ${cls}`}
            >
              <span className={`block text-[9px] font-extrabold uppercase tracking-wider ${active && !isAlert ? "text-sky-200" : isAlert ? "text-rose-700" : "text-slate-500"}`}>
                {item.short_tag}
              </span>
              <span className="mt-0.5 block text-[11px] font-extrabold leading-tight">
                {item.label}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
};
