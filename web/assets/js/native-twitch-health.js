/* Read-only native Twitch transport and recovery worker health panel. */
window.LocalCastTwitchHealth = (() => {
 let inFlight = false;
 let lastRefresh = 0;
 const refreshIntervalMs = 15000;
 const count = value => Number.isSafeInteger(value) && value >= 0 ? value : null;
 function render(status, health) {
  const statusNode = document.getElementById("dashboard-twitch-runtime-status");
  const root = document.getElementById("dashboard-twitch-runtime-list");
  if (!statusNode || !root) return;
  statusNode.textContent = status;
  const fragment = document.createDocumentFragment();
  if (!health) {
   const empty = document.createElement("p");
   empty.className = "configuration-overview-muted";
   empty.textContent = "Native Twitch runtime health is unavailable. Check the provider connection and runtime status.";
   fragment.appendChild(empty);
   root.replaceChildren(fragment);
   return;
  }
  const transport = health.transport;
  const reconciliation = health.redemption_reconciliation;
  const admission = health.notification_admission;
  const recovery = health.recovery_summary || {};
  const rows = [
   ["EventSub transport", transport.state],
   ["Redemption worker", reconciliation.state],
   ["Recovery issues", Array.isArray(recovery.issues) && recovery.issues.length
    ? recovery.issues.join(", ") : "None reported"],
   ["Reconciliation failures", count(reconciliation.consecutive_failures)],
   ["Last successful Helix scan", typeof recovery.last_successful_run === "string"
    ? recovery.last_successful_run : "Unknown"],
   ["Next recovery attempt", typeof recovery.next_run_at === "string"
    ? recovery.next_run_at : "Not scheduled"],
   ["Notifications admitted", count(admission.admitted)],
   ["Notifications rejected", count(admission.rejected)],
   ["Callback errors", count(admission.callback_errors)],
   ["Pending notifications", count(admission.pending_admissions)],
   ["Admission overflow", count(admission.pending_admission_overflow)],
   ["Delivery storage", admission.storage_status]
  ];
  rows.forEach(([label, value]) => {
   const row = document.createElement("div");
   row.className = "live-dashboard-audit-item";
   const name = document.createElement("span");
   name.className = "live-dashboard-audit-category";
   name.textContent = label;
   const detail = document.createElement("strong");
   detail.textContent = value === null || value === undefined || value === "" ? "Unknown" : String(value).slice(0, 80);
   row.append(name, detail);
   fragment.appendChild(row);
  });
  if (recovery.state === "degraded" || (Array.isArray(recovery.issues) && recovery.issues.length)) {
   const warning = document.createElement("p");
   warning.className = "configuration-overview-muted";
   warning.setAttribute("role", "status");
   warning.textContent = "Twitch recovery is degraded. Check the recovery issue counters and next attempt time above; incomplete scans remain eligible for supervised continuation.";
   fragment.appendChild(warning);
  }
  const result = reconciliation.last_result;
  if (result && typeof result === "object" && !Array.isArray(result)) {
   const detail = document.createElement("p");
   detail.className = "configuration-overview-muted";
   const reason = typeof result.error === "string" ? result.error :
    typeof result.reason === "string" ? result.reason : "";
   detail.textContent = reason ? "Latest worker result: " + reason.slice(0, 80) : "Latest worker cycle completed; detailed payloads are intentionally hidden.";
   fragment.appendChild(detail);
  }
  root.replaceChildren(fragment);
 }
 function validate(payload) {
  const health = payload && payload.runtime && payload.runtime.native_twitch;
  if (!health || typeof health !== "object" || Array.isArray(health)) return null;
  const transport = health.transport;
  const reconciliation = health.redemption_reconciliation;
  const admission = health.notification_admission;
  const recovery = health.recovery_summary;
  if (recovery !== undefined && (!recovery || typeof recovery !== "object" ||
      !["healthy", "degraded", "stopping", "stopped", "unavailable"].includes(recovery.state) ||
      !Array.isArray(recovery.issues) || recovery.issues.length > 8 ||
      !recovery.issues.every(item => ["overflow_recovery", "pending_delivery_recovery"].includes(item)))) return null;
  if (!transport || typeof transport !== "object" || typeof transport.state !== "string" ||
      !reconciliation || typeof reconciliation !== "object" || typeof reconciliation.state !== "string" ||
      !admission || typeof admission !== "object") return null;
  const keys = ["admitted", "rejected", "callback_errors", "pending_admissions", "pending_admission_overflow"];
  if (!keys.every(key => count(admission[key]) !== null) ||
      count(reconciliation.consecutive_failures) === null) return null;
  return { transport, reconciliation, admission };
 }
 async function refresh(api) {
  if (inFlight || Date.now() - lastRefresh < refreshIntervalMs) return;
  inFlight = true;
  lastRefresh = Date.now();
  try {
   const payload = await api("/api/v1/runtime", { feedback: false, timeoutMs: 8000 });
   const health = validate(payload);
   if (health) render("Available", health);
   else render("Unavailable", null);
  } catch (error) {
   render("Unavailable", null);
  } finally {
   inFlight = false;
  }
 }
 return Object.freeze({ refresh });
})();
