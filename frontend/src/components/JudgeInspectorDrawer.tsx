import React, { useState } from "react";
import { API_BASE, fetchAuditIntegrity, fetchMerkleProof } from "../lib/api";
import { verifyMerkleProofOffline } from "../lib/merkleVerify";

type Dict = Record<string, any>;
const inr = (v: unknown) => `₹${Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

interface Props {
  open: boolean;
  onClose: () => void;
  simData: Dict | null;
  onExportJson: () => void;
  onExportMarkdown: () => void;
}

export const JudgeInspectorDrawer: React.FC<Props> = ({
  open,
  onClose,
  simData,
  onExportJson,
  onExportMarkdown,
}) => {
  const [merkleMsg, setMerkleMsg] = useState("");
  const [verifying, setVerifying] = useState(false);

  if (!open) return null;

  const ji = (simData?.judge_inspector || {}) as Dict;
  const fc = (ji.forecaster_calibration || {}) as Dict;
  const uw = (ji.underwriter_calibration || {}) as Dict;
  const gates = (ji.policy_gates || []) as Dict[];
  const audit = (ji.audit_integrity || {}) as Dict;
  const pipe = (simData?.pipeline || {}) as Dict;
  const stages = (pipe.stages || []) as Dict[];
  const truthRows = ((pipe.four_truth || {}).rows || []) as Dict[];

  const verifyLatestOffline = async () => {
    setVerifying(true);
    try {
      const integ = await fetchAuditIntegrity();
      const recent = (integ.recent_events || []) as Dict[];
      if (!recent.length) {
        setMerkleMsg("No audit ledger rows yet. Run any scenario first.");
        return;
      }
      const evId = Number(recent[0].event_id);
      const proof = await fetchMerkleProof(evId);
      const check = await verifyMerkleProofOffline(proof.leaf_hash, proof.proof_path, proof.merkle_root);
      setMerkleMsg(
        check.valid
          ? `VERIFIED IN BROWSER WEB CRYPTO (Event #${evId}, Proof Depth=${proof.proof_path.length}, Root=${check.computedRoot.slice(0, 18)}...)`
          : "Merkle verification failed."
      );
    } catch (e) {
      setMerkleMsg(e instanceof Error ? e.message : "Could not verify Merkle proof.");
    } finally {
      setVerifying(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[90] flex justify-end bg-slate-950/50 backdrop-blur-[2px]" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <aside className="h-full w-full max-w-2xl overflow-y-auto bg-white shadow-2xl border-l border-slate-200 flex flex-col" role="dialog" aria-modal="true" aria-label="Judge and Risk Inspector">
        <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-slate-200 bg-[#071d3d] px-5 py-4 text-white">
          <div>
            <p className="text-[10px] font-extrabold uppercase tracking-[.16em] text-[#7DD3FC]">
              Judge / Risk Inspector · Under-the-Hood Telemetry
            </p>
            <h2 className="mt-0.5 text-base font-extrabold">
              Scenario: {String(simData?.scenario?.label || "Normal Cycle")} · Synthetic Sandbox
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg bg-white/10 px-3 py-1.5 text-xs font-bold text-white hover:bg-white/20"
          >
            Close
          </button>
        </div>

        <div className="flex-1 space-y-5 p-5 text-xs">
          {/* Export Strip */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sky-200 bg-sky-50/70 p-3.5">
            <div>
              <p className="font-extrabold text-[#071d3d]">One-Click Risk &amp; Readiness Summary</p>
              <p className="text-[11px] text-slate-600">Includes scenario trace, calibration stats, Merkle root &amp; sandbox notice.</p>
            </div>
            <div className="flex gap-2">
              <button type="button" onClick={onExportMarkdown} className="rounded-lg bg-[#071d3d] px-3 py-1.5 text-[11px] font-bold text-white">
                Download .md
              </button>
              <button type="button" onClick={onExportJson} className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-[11px] font-bold text-[#071d3d]">
                Download .json
              </button>
              <a
                href={`${API_BASE}/api/v1/galla/partner-readiness/${encodeURIComponent(String(pipe.merchant_id || "M0000"))}.pdf`}
                target="_blank"
                rel="noreferrer"
                className="rounded-lg bg-emerald-700 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-emerald-800"
              >
                Partner Brief PDF
              </a>
            </div>
          </div>

          {/* Calibration Metrics */}
          <div className="space-y-2">
            <p className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">
              Synthetic Model Calibration (Zero LLM on Scoring Path)
            </p>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-2.5">
                <span className="block text-[9px] font-bold uppercase text-slate-500">TCP Coverage</span>
                <b className="font-mono text-sm text-[#071d3d]">{(Number(fc.tcp_calibrated_coverage || 0) * 100).toFixed(2)}%</b>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-2.5">
                <span className="block text-[9px] font-bold uppercase text-slate-500">ROC-AUC</span>
                <b className="font-mono text-sm text-[#071d3d]">{String(uw.underwriting_roc_auc ?? "-")}</b>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-2.5">
                <span className="block text-[9px] font-bold uppercase text-slate-500">KS Stat</span>
                <b className="font-mono text-sm text-[#071d3d]">{String(uw.ks_statistic ?? "-")}</b>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-2.5">
                <span className="block text-[9px] font-bold uppercase text-slate-500">Brier / ECE</span>
                <b className="font-mono text-xs text-[#071d3d]">{String(uw.brier_score ?? "-")} / {String(uw.expected_calibration_error ?? "-")}</b>
              </div>
              <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-2.5">
                <span className="block text-[9px] font-bold uppercase text-emerald-700">Baseline EL</span>
                <b className="font-mono text-sm text-emerald-800">{String(uw.portfolio_expected_loss_pct ?? "-")}%</b>
              </div>
            </div>
            {Boolean(uw.model_benchmark?.small_sample_regularization_note) && (
              <p className="rounded-lg bg-slate-50 border border-slate-200 px-3 py-2 text-[10px] leading-4 text-slate-600">
                <b className="text-[#071d3d]">Cal-Selected Blend ({Math.round(Number(uw.model_benchmark.gbdt_blend_weight || 0.2) * 100)}% GBDT / {Math.round(Number(uw.model_benchmark.linear_blend_weight || 0.8) * 100)}% Linear):</b>{" "}
                {String(uw.model_benchmark.small_sample_regularization_note)}
              </p>
            )}
          </div>

          {/* 8 Policy Gates Trace */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <p className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">
                8-Gate Deterministic Policy Trace (G1 - G8)
              </p>
              <span className="font-mono text-[10px] font-bold text-slate-500">
                Pipeline: {String(pipe.total_pipeline_ms ?? "-")}ms · LLM: {String(pipe.llm_calls_used ?? 0)}
              </span>
            </div>
            <div className="space-y-1.5">
              {gates.map((g) => (
                <div
                  key={String(g.gate)}
                  className={`flex items-start justify-between gap-3 rounded-lg border px-3 py-2 font-mono text-[11px] ${
                    g.passed ? "border-emerald-200 bg-emerald-50/50 text-emerald-900" : "border-rose-200 bg-rose-50 text-rose-900"
                  }`}
                >
                  <div>
                    <p className="font-extrabold">{String(g.gate)}</p>
                    <p className="text-[10px] opacity-85">{String(g.detail)}</p>
                  </div>
                  <span className="shrink-0 font-extrabold">{g.passed ? "PASS" : "BLOCKED"}</span>
                </div>
              ))}
            </div>
          </div>

          {/* 4-Truth Reconciliation Table */}
          {truthRows.length > 0 && (
            <div className="space-y-2">
              <p className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">
                Four-Truth Separation (Payment / Soundbox / UTR Settlement)
              </p>
              <div className="overflow-x-auto rounded-xl border border-slate-200">
                <table className="g-table">
                  <thead>
                    <tr>
                      <th>Ref</th>
                      <th>Amount</th>
                      <th>Payment</th>
                      <th>Soundbox</th>
                      <th>Settlement</th>
                      <th>Spendable</th>
                    </tr>
                  </thead>
                  <tbody>
                    {truthRows.map((r) => (
                      <tr key={String(r.txn_ref)}>
                        <td className="font-mono font-bold text-[#173252]">{String(r.txn_ref)}</td>
                        <td className="font-mono">{inr(r.amount_inr)}</td>
                        <td>{String(r.payment_truth)}</td>
                        <td>{r.device_soundbox_ack ? "ACK" : "SILENT"}</td>
                        <td className="font-mono">{String(r.settlement_truth)}</td>
                        <td className="font-bold">{r.spendable_today ? "YES" : "NO"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Pipeline Stages Timing */}
          {stages.length > 0 && (
            <div className="space-y-2">
              <p className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">
                8-Stage Execution Timing
              </p>
              <div className="grid grid-cols-2 gap-1.5">
                {stages.map((st) => (
                  <div key={String(st.id)} className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-mono text-[10px]">
                    <div className="flex justify-between font-bold text-[#173252]">
                      <span>0{String(st.stage)} {String(st.id)}</span>
                      <span>{String(st.latency_ms)}ms</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Cryptographic Audit & Offline Merkle Proof */}
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-extrabold text-[#173252]">SQLite WAL SHA-256 Merkle Audit &amp; DPDP</p>
                <p className="font-mono text-[10px] text-slate-500">
                  Valid={String(audit.valid)} · Events={String(audit.total_events || 0)} · Root={String(audit.merkle_root || "").slice(0, 20)}...
                </p>
              </div>
              <button
                type="button"
                disabled={verifying}
                onClick={verifyLatestOffline}
                className="rounded-lg bg-[#00BAF2] px-3 py-1.5 text-[11px] font-bold text-[#071d3d] hover:bg-sky-300"
              >
                {verifying ? "Verifying..." : "Verify Merkle Offline"}
              </button>
            </div>
            {merkleMsg && (
              <p className="rounded-lg bg-emerald-50 border border-emerald-200 px-3 py-2 font-mono text-[10px] font-bold text-emerald-800">
                {merkleMsg}
              </p>
            )}
          </div>
        </div>
      </aside>
    </div>
  );
};
