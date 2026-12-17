import React, { useEffect, useState } from "react";
import {
  API_BASE,
  fetchSysOverview,
  republishDlqMessage,
  runCircuitAndDlqDrill,
  runDbNPlusOneBench,
  runRaceDrill,
  runSagaDemo,
  previewMetaWaTemplate,
  simulateSignedWebhooks,
  triggerLeaderCron,
} from "../lib/api";

interface Props {
  merchantId: string;
}

export const SystemsArchitectureLab: React.FC<Props> = ({ merchantId }) => {
  const [sys, setSys] = useState<Record<string, unknown> | null>(null);
  const [wsTick, setWsTick] = useState<Record<string, unknown> | null>(null);
  const [sagaRes, setSagaRes] = useState<Record<string, unknown> | null>(null);
  const [raceRes, setRaceRes] = useState<Record<string, unknown> | null>(null);
  const [dbRes, setDbRes] = useState<Record<string, unknown> | null>(null);
  const [cbRes, setCbRes] = useState<Record<string, unknown> | null>(null);
  const [waRes, setWaRes] = useState<Record<string, unknown> | null>(null);
  const [whRes, setWhRes] = useState<Record<string, unknown> | null>(null);
  const [cronMsg, setCronMsg] = useState("");

  const refresh = async () => {
    try {
      setSys(await fetchSysOverview(merchantId));
    } catch {
      // ignore offline
    }
  };

  useEffect(() => {
    refresh();
    const wsOrigin = API_BASE
      ? API_BASE.replace(/^http/, "ws")
      : `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}`;
    const wsUrl = `${wsOrigin}/ws/galla/telemetry`;
    const ws = new WebSocket(wsUrl);
    ws.onmessage = (ev) => {
      try {
        setWsTick(JSON.parse(ev.data));
      } catch {
        // ignore
      }
    };
    return () => ws.close();
  }, [merchantId]);

  const leader = sys?.leader_and_cap as Record<string, unknown> | undefined;
  const cache = sys?.cache as Record<string, unknown> | undefined;
  const shard = sys?.shard_route as Record<string, unknown> | undefined;
  const dlqSnap = sys?.message_queue_dlq as Record<string, unknown> | undefined;
  const dlqItems = (dlqSnap?.dlq_messages as Array<Record<string, unknown>>) || [];

  return (
    <div className="space-y-5">
      {/* Cluster, WebSocket, Leader Election, CAP & Shard Header */}
      <div className="rounded-2xl bg-[#002970] text-white p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-[#7DD3FC]">
              Distributed Systems Engineering Console (Nginx LB · Docker · K8s HPA · Postgres Primary/Replica · Redis Locks)
            </p>
            <h2 className="text-lg font-extrabold">Interactive Fault-Tolerance, Concurrency, Saga &amp; Webhook Labs</h2>
          </div>
          <span className="font-mono text-xs px-3 py-1 rounded-full bg-emerald-500/20 border border-emerald-300/40 text-emerald-200 font-bold">
            WebSocket Live {wsTick ? `Tick #${String(wsTick.tick)}` : "Connecting..."}
          </span>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-5 gap-2.5 text-xs">
          <div className="rounded-xl bg-white/10 p-3">
            <p className="text-[10px] uppercase text-sky-200">Demo Leader Election</p>
            <p className="font-mono font-extrabold mt-0.5">{leader?.is_leader ? `LEADER (${String(leader.node_id)})` : "FOLLOWER"}</p>
          </div>
          <div className="rounded-xl bg-white/10 p-3">
            <p className="text-[10px] uppercase text-sky-200">Consistent Hash Shard</p>
            <p className="font-mono font-extrabold mt-0.5">{String(shard?.shard_id || "pg_shard_00")}</p>
          </div>
          <div className="rounded-xl bg-white/10 p-3">
            <p className="text-[10px] uppercase text-sky-200">Monthly Partition</p>
            <p className="font-mono font-extrabold mt-0.5 text-[11px]">{String(shard?.range_partition || "p_2026_12")}</p>
          </div>
          <div className="rounded-xl bg-white/10 p-3">
            <p className="text-[10px] uppercase text-sky-200">TTL+LRU Cache Hit Rate</p>
            <p className="font-mono font-extrabold mt-0.5">{String(cache?.hit_rate_pct ?? 0)}%</p>
          </div>
          <div className="rounded-xl bg-white/10 p-3">
            <p className="text-[10px] uppercase text-sky-200">CAP Architecture</p>
            <p className="font-mono font-extrabold mt-0.5 text-[11px]">CP Ledger / AP Replica</p>
          </div>
        </div>
      </div>

      {/* Row 1: Distributed Transaction Saga Rollback + 16-Thread Race Condition Proof */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-6 rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
          <p className="text-xs font-extrabold uppercase text-[#0284C7]">Distributed Transaction + Compensating Saga + Fencing Lock</p>
          <h3 className="text-base font-extrabold text-[#002970]">4-Step Sandbox Saga (Inject Simulated Partner Timeout)</h3>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={async () => {
                setSagaRes(await runSagaDemo(merchantId, true));
                await refresh();
              }}
              className="px-3.5 py-2 rounded-xl bg-[#D92D20] text-white text-xs font-bold"
            >
              Inject Step-3 Bank Timeout (Watch C2 -&gt; C1 Rollback)
            </button>
            <button
              type="button"
              onClick={async () => {
                setSagaRes(await runSagaDemo(merchantId, false));
                await refresh();
              }}
              className="px-3.5 py-2 rounded-xl bg-[#002970] text-white text-xs font-bold"
            >
              Run Happy-Path Saga Commit
            </button>
          </div>
          {sagaRes && (
            <div className="space-y-1.5 text-xs">
              <p className="font-mono font-extrabold text-[#002970]">
                {String(sagaRes.status)} | Fencing Token #{String(sagaRes.fencing_token)} | Zero Balance Leak: {String(sagaRes.zero_balance_leak)}
              </p>
              {((sagaRes.steps as Array<Record<string, unknown>>) || []).map((st, idx) => (
                <div key={idx} className={`rounded-lg border px-3 py-1.5 font-mono text-[11px] flex justify-between ${
                  st.status === "FAILED" ? "bg-red-50 border-red-200 text-[#D92D20]" : st.status === "COMPENSATED" ? "bg-amber-50 border-amber-200 text-amber-900" : "bg-emerald-50 border-emerald-200 text-[#065F46]"
                }`}>
                  <span>{String(st.step)}</span>
                  <span className="font-bold">{String(st.status)}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-6 rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
          <p className="text-xs font-extrabold uppercase text-[#0284C7]">Optimistic CAS Locking vs. Race Conditions</p>
          <h3 className="text-base font-extrabold text-[#002970]">16-Thread Concurrent Double-Spend Stress Test</h3>
          <p className="text-xs text-slate-600">
            Fires 16 synchronized threads simultaneously trying to draw Rs.80,000 from a Rs.1,00,000 limit at version=1.
          </p>
          <button
            type="button"
            onClick={async () => {
              setRaceRes(await runRaceDrill(16));
              await refresh();
            }}
            className="px-4 py-2 rounded-xl bg-[#00BAF2] text-white text-xs font-bold"
          >
            Fire 16 Concurrent Threads Now
          </button>
          {raceRes && (
            <div className="rounded-xl bg-emerald-50 border border-emerald-300 p-3.5 font-mono text-xs text-[#065F46] space-y-1">
              <p className="font-extrabold">DOUBLE-SPEND PREVENTED: {String(raceRes.double_spend_prevented)}</p>
              <p>Winners: {String(raceRes.winners)} / 16 | Optimistic 409 Conflicts Rejected: {String(raceRes.optimistic_lock_conflicts_409)}</p>
              <p>Final Available Limit: Rs.{Number(raceRes.final_available_limit_inr).toLocaleString("en-IN")} (Version {String(raceRes.final_version)})</p>
            </div>
          )}
        </div>
      </div>

      {/* Row 2: Database Indexing + N+1 Proof & Circuit Breaker + QStash DLQ */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-6 rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
          <p className="text-xs font-extrabold uppercase text-[#0284C7]">Query Optimization · B-Tree Indexing · Connection Pool · Read Replica</p>
          <h3 className="text-base font-extrabold text-[#002970]">SQLite Query Lab: N+1 vs. Indexed Batch JOIN + EXPLAIN</h3>
          <button type="button" onClick={async () => { setDbRes(await runDbNPlusOneBench()); await refresh(); }} className="px-4 py-2 rounded-xl bg-[#002970] text-white text-xs font-bold">
            Run Local N+1 vs. Indexed Batch Benchmark
          </button>
          {dbRes && (
            <div className="space-y-2 text-xs font-mono">
              <div className="grid grid-cols-2 gap-2.5">
                <div className="rounded-xl bg-red-50 border border-red-200 p-3">
                  <p className="text-[10px] font-bold text-[#D92D20]">NAIVE N+1 QUERIES</p>
                  <p className="text-base font-extrabold text-[#D92D20]">{String((dbRes.naive_n_plus_one as Record<string, unknown>).sql_queries_executed)} SQL calls ({String((dbRes.naive_n_plus_one as Record<string, unknown>).latency_ms)}ms)</p>
                </div>
                <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3">
                  <p className="text-[10px] font-bold text-[#065F46]">OPTIMIZED INDEXED JOIN</p>
                  <p className="text-base font-extrabold text-[#00B976]">{String((dbRes.optimized_indexed_batch as Record<string, unknown>).sql_queries_executed)} SQL call ({String((dbRes.optimized_indexed_batch as Record<string, unknown>).latency_ms)}ms)</p>
                </div>
              </div>
              <p className="rounded-lg bg-[#F8FAFC] border border-slate-200 p-2.5 text-[11px] text-[#002970]">
                EXPLAIN: {JSON.stringify(dbRes.index_explain_query_plan)}
              </p>
            </div>
          )}
        </div>

        <div className="lg:col-span-6 rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
          <p className="text-xs font-extrabold uppercase text-[#0284C7]">Circuit Breaker · Retries · Exponential Backoff · Dead Letter Queue (DLQ)</p>
          <h3 className="text-base font-extrabold text-[#002970]">Trip Simulated RE Circuit &amp; Route Exhausted Event to DLQ</h3>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={async () => { setCbRes(await runCircuitAndDlqDrill()); await refresh(); }} className="px-3.5 py-2 rounded-xl bg-slate-900 text-white text-xs font-bold">
              Trip Partner RE Circuit &amp; Push to DLQ
            </button>
            {dlqItems.length > 0 && (
              <button
                type="button"
                onClick={async () => {
                  await republishDlqMessage(String(dlqItems[0].message_id));
                  await refresh();
                }}
                className="px-3.5 py-2 rounded-xl bg-[#00B976] text-white text-xs font-bold"
              >
                Republish &amp; Recover DLQ ({dlqItems.length})
              </button>
            )}
          </div>
          {cbRes && (
            <pre className="rounded-xl bg-[#F8FAFC] border border-slate-200 p-3 font-mono text-[10.5px] overflow-x-auto max-h-40">
              {JSON.stringify(cbRes.circuit_breaker_snapshot, null, 2)}
            </pre>
          )}
        </div>
      </div>

      {/* Row 3: Meta Graph API v27.0 Template Adapter + QStash Signed JWT + Leader Cron */}
      <div className="rounded-2xl bg-white border border-slate-200 p-5 space-y-3">
        <p className="text-xs font-extrabold uppercase text-[#0284C7]">Meta WhatsApp Cloud API v27.0 · Upstash QStash Signed JWT · Leader-Elected Cron Jobs</p>
        <div className="flex flex-wrap gap-2.5">
          <button type="button" onClick={async () => setWaRes(await previewMetaWaTemplate())} className="px-3.5 py-2 rounded-xl bg-[#002970] text-white text-xs font-bold">
            Preview WhatsApp Utility Template (No Send)
          </button>
          <button type="button" onClick={async () => setWhRes(await simulateSignedWebhooks())} className="px-3.5 py-2 rounded-xl bg-[#00BAF2] text-white text-xs font-bold">
            Verify Meta HMAC &amp; QStash JWT (Valid vs. Tampered)
          </button>
          <button
            type="button"
            onClick={async () => {
              const r = await triggerLeaderCron("CRON_MORNING_SOUNDBOX_BRIEF");
              setCronMsg(`Leader ${String(r.leader_node)} (Term #${String(r.term)}) executed ${String(r.job?.job_id)} (runs=${String(r.job?.runs)})`);
              await refresh();
            }}
            className="px-3.5 py-2 rounded-xl bg-[#EEF7FD] text-[#002970] border border-[#BAE6FD] text-xs font-bold"
          >
            Trigger Leader-Elected Cron Job
          </button>
        </div>
        {cronMsg && <p className="font-mono text-xs font-bold text-[#065F46] bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2">{cronMsg}</p>}
        {whRes && (
          <div className="rounded-xl bg-[#EEF7FD] border border-[#BAE6FD] p-3 font-mono text-xs text-[#002970]">
            Meta X-Hub-Signature-256: valid={String(whRes.meta_hmac_valid_body)}, tampered={String(whRes.meta_hmac_tampered_body)} | QStash Upstash-Signature JWT: valid={String(whRes.qstash_jwt_valid_body)}, tampered={String(whRes.qstash_jwt_tampered_body)}
          </div>
        )}
        {waRes && (
          <pre className="rounded-xl bg-[#F8FAFC] border border-slate-200 p-3 font-mono text-[10.5px] overflow-x-auto max-h-44">
            {JSON.stringify(waRes, null, 2)}
          </pre>
        )}
      </div>
    </div>
  );
};
