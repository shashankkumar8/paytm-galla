/// <reference types="vite/client" />
export const API_BASE = import.meta.env.VITE_API_BASE ?? "";

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/api/v1/health`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchMerchants() {
  const res = await fetch(`${API_BASE}/api/v1/merchants`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchFixtureFile(filename: string, mime = "application/pdf"): Promise<File> {
  const res = await fetch(`${API_BASE}/api/v1/fixtures/${encodeURIComponent(filename)}`);
  if (!res.ok) throw new Error(await res.text());
  const blob = await res.blob();
  return new File([blob], filename, { type: mime });
}

export async function uploadCustomMerchantCsv(params: {
  file: File;
  shopName: string;
  segment: string;
  tenureMonths: number;
}) {
  const fd = new FormData();
  fd.append("file", params.file);
  fd.append("shop_name", params.shopName);
  fd.append("segment", params.segment);
  fd.append("tenure_months", String(params.tenureMonths));
  const res = await fetch(`${API_BASE}/api/v1/galla/upload-merchant-csv`, { method: "POST", body: fd });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function analyzeInvoiceAndCliff(params: {
  merchantId: string;
  openingCash: number;
  demandShockPct: number;
  stackWithExisting: boolean;
  file: File;
}) {
  const fd = new FormData();
  fd.append("merchant_id", params.merchantId);
  fd.append("opening_cash_inr", String(params.openingCash));
  fd.append("demand_shock_pct", String(params.demandShockPct));
  fd.append("stack_with_existing", String(params.stackWithExisting));
  fd.append("file", params.file);
  const res = await fetch(`${API_BASE}/api/v1/galla/analyze-invoice-and-cliff`, { method: "POST", body: fd });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function disburseToSupplier(payload: Record<string, unknown>, idempotencyKey: string) {
  const res = await fetch(`${API_BASE}/api/v1/galla/disburse`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Idempotency-Key": idempotencyKey },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function exerciseCoolingOffExit(loanId: string, daysHeld = 1) {
  const res = await fetch(`${API_BASE}/api/v1/galla/cooling-off-exit/${encodeURIComponent(loanId)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ days_held: daysHeld }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchMdrArbitrage(merchantId: string, monthlyGmv: number) {
  const res = await fetch(`${API_BASE}/api/v1/galla/mdr-arbitrage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ merchant_id: merchantId, monthly_large_p2m_gmv_inr: monthlyGmv, avg_large_ticket_inr: 3500, supplier_cash_discount_pct: 2.0 }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function runStressTest(demandShockPct: number, inflationPct: number, p2mBoostPct: number) {
  const res = await fetch(`${API_BASE}/api/v1/galla/stress-test`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ demand_shock_pct: demandShockPct, supplier_inflation_pct: inflationPct, p2m_migration_boost_pct: p2mBoostPct }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function runIsolatedBenchmark(totalRequests = 500) {
  const res = await fetch(`${API_BASE}/api/v1/galla/run-benchmark?total_requests=${totalRequests}`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchSignedDlgDisclosure() {
  const res = await fetch(`${API_BASE}/api/v1/galla/dlg-disclosure`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchAuditIntegrity() {
  const res = await fetch(`${API_BASE}/api/v1/galla/audit/integrity`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchMerkleProof(eventId: number) {
  const res = await fetch(`${API_BASE}/api/v1/galla/audit/merkle-proof/${eventId}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchDpdp() {
  const res = await fetch(`${API_BASE}/api/v1/galla/dpdp`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function updateDpdpConsent(scope: string, granted: boolean) {
  const res = await fetch(`${API_BASE}/api/v1/galla/dpdp/consent`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scope, granted }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function eraseDpdpOptional() {
  const res = await fetch(`${API_BASE}/api/v1/galla/dpdp/erase-optional`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function resetAllState() {
  await fetch(`${API_BASE}/api/v1/galla/reset`, { method: "POST" });
}

export async function analyzeWhatsAppBill(merchantId: string, openingCash: number, messageText: string) {
  const res = await fetch(`${API_BASE}/api/v1/galla/analyze-whatsapp-bill`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ merchant_id: merchantId, opening_cash_inr: openingCash, message_text: messageText }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function runAdversarialDrills() {
  const res = await fetch(`${API_BASE}/api/v1/galla/adversarial-drills`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchCounterpartyCadence(merchantId: string) {
  const res = await fetch(`${API_BASE}/api/v1/galla/cadence/${encodeURIComponent(merchantId)}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchAutopilotMandate() {
  const res = await fetch(`${API_BASE}/api/v1/galla/autopilot/mandate`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export function getAutopilotStreamUrl(merchantId: string): string {
  return `${API_BASE}/api/v1/galla/autopilot/stream?merchant_id=${encodeURIComponent(merchantId)}`;
}

export async function updateAutopilotMandate(payload: {
  enabled: boolean;
  max_single_disbursal_inr: number;
  min_net_arbitrage_profit_inr: number;
  max_flex_edi_sweep_pct: number;
}) {
  const res = await fetch(`${API_BASE}/api/v1/galla/autopilot/mandate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function simulateSplitSettlement(payload: {
  merchant_id: string;
  daily_customer_inflow_inr: number;
  active_loan_outstanding_inr: number;
  flex_sweep_pct: number;
  partner_bank: string;
}) {
  const res = await fetch(`${API_BASE}/api/v1/galla/split-settlement`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchCollectBeforeCredit(merchantId: string, gapInr = 64884) {
  const res = await fetch(`${API_BASE}/api/v1/galla/collect-before-credit/${encodeURIComponent(merchantId)}?working_capital_gap_inr=${gapInr}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchUliPacket(merchantId: string, drawdownInr = 64000) {
  const res = await fetch(`${API_BASE}/api/v1/galla/uli-packet/${encodeURIComponent(merchantId)}?drawdown_inr=${drawdownInr}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function checkNpciPurpose(supplierMcc: string, gstinValid = true) {
  const res = await fetch(`${API_BASE}/api/v1/galla/npci-purpose-check`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ supplier_mcc: supplierMcc, sanctioned_purpose: "WORKING_CAPITAL_INVENTORY", supplier_gstin_valid: gstinValid }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchSysOverview(merchantId: string) {
  const res = await fetch(`${API_BASE}/api/v1/sys/overview?merchant_id=${encodeURIComponent(merchantId)}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function runSagaDemo(merchantId: string, simulateFailure: boolean) {
  const res = await fetch(`${API_BASE}/api/v1/sys/saga/execute`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ merchant_id: merchantId, drawdown_inr: 45000, supplier_gstin: "07AABCM4821K1ZH", simulate_step3_bank_failure: simulateFailure }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function runRaceDrill(threads = 16) {
  const res = await fetch(`${API_BASE}/api/v1/sys/concurrency/race-drill?threads=${threads}`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function runDbNPlusOneBench() {
  const res = await fetch(`${API_BASE}/api/v1/sys/db/n-plus-one-benchmark`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function runCircuitAndDlqDrill() {
  const res = await fetch(`${API_BASE}/api/v1/sys/resilience/circuit-and-dlq-drill`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function republishDlqMessage(messageId: string) {
  const res = await fetch(`${API_BASE}/api/v1/sys/dlq/republish/${encodeURIComponent(messageId)}`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function previewMetaWaTemplate() {
  const res = await fetch(`${API_BASE}/api/v1/integrations/whatsapp/preview-template`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ to_e164: "919876543210", template_name: "paytm_galla_collect_before_credit", buyer_name: "City Clinic", amount_inr: 38000, days_overdue: 5 }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function sendMetaWaTemplate() {
  const res = await fetch(`${API_BASE}/api/v1/integrations/whatsapp/send-template`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ to_e164: "919876543210", template_name: "paytm_galla_collect_before_credit", buyer_name: "City Clinic", amount_inr: 38000, days_overdue: 5 }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function simulateSignedWebhooks() {
  const res = await fetch(`${API_BASE}/api/v1/sys/webhooks/simulate-signed-roundtrip`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function triggerLeaderCron(jobId: string) {
  const res = await fetch(`${API_BASE}/api/v1/sys/cron/trigger/${encodeURIComponent(jobId)}`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function runAutopilotCycle(merchantId: string) {
  const res = await fetch(`${API_BASE}/api/v1/galla/autopilot/execute-cycle?merchant_id=${encodeURIComponent(merchantId)}`, { method: "POST" });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
