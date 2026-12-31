/* Native Twitch transport and recovery health panel with a bounded operator retry control. */
window.LocalCastTwitchHealth = (() => {
 let inFlight = false;
 let refreshRequested = false;
 let lastRefresh = 0;
 const refreshIntervalMs = 15000;
 const count = value => Number.isSafeInteger(value) && value >= 0 ? value : null;
 function formatRecoveryTime(value) {
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0) return "Unknown";
  const date = new Date(value * 1000);
  return Number.isNaN(date.getTime()) ? "Unknown" : date.toLocaleString();
 }
 function formatRecoveryDuration(value) {
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0 || value > 3600000) return "Unknown";
  return value >= 1000 ? (value / 1000).toFixed(2) + " s" : Math.round(value) + " ms";
 }
 function render(status, health, api) {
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
  const retryOutcomeLabels = {
   idle: "Idle", admitted: "Admitted", backpressured: "Backpressured",
   callback_error: "Callback error", terminal_rejection: "Terminal rejection"
  };
  const retryOutcome = retryOutcomeLabels[admission.retry_last_outcome] || "Unknown";
  const recovery = health.recovery_summary || {};
  const deliveryRecovery = health.redemption_delivery_recovery || null;
  const chatCooldown = health.chat_delivery_cooldown && typeof health.chat_delivery_cooldown === "object"
   ? health.chat_delivery_cooldown : {};
  const chatCooldownActive = chatCooldown.active === true;
  const chatCooldownRemaining = typeof chatCooldown.remaining_seconds === "number" &&
   Number.isFinite(chatCooldown.remaining_seconds) && chatCooldown.remaining_seconds >= 0 &&
   chatCooldown.remaining_seconds <= 86400
   ? Math.ceil(chatCooldown.remaining_seconds) + "s remaining" : "Unknown";
  const rows = [
   ["Chat delivery cooldown", chatCooldownActive ? "Active · " + chatCooldownRemaining : "Inactive"],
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
   ["EventSub retry attempts", count(admission.retry_attempts)],
   ["EventSub retry admissions", count(admission.retry_admitted)],
   ["EventSub last admission outcome", retryOutcome],
   ["EventSub last retry attempt", formatRecoveryTime(admission.retry_last_attempt_at)],
   ["EventSub last retry success", formatRecoveryTime(admission.retry_last_success_at)],
   ["EventSub pending batch size", count(admission.pending_admission_batch_size)],
   ["Notifications rejected", count(admission.rejected)],
   ["Callback errors", count(admission.callback_errors)],
   ["Pending notifications", count(admission.pending_admissions)],
   ["Admission overflow", count(admission.pending_admission_overflow)],
   ["Delivery storage", admission.storage_status]
  ];
  const revocations = Array.isArray(health.subscription_revocations)
   ? health.subscription_revocations.slice(-16) : [];
  rows.push(["Recent subscription revocations", revocations.length]);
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
  if (deliveryRecovery) {
   [
    ["Pending redemption deliveries", count(deliveryRecovery.pending)],
    ["Recovered on latest attempt", count(deliveryRecovery.recovered)],
    ["Recovery failures", count(deliveryRecovery.failed)],
    ["Last recovery attempt", deliveryRecovery.last_attempt_at || "Never"],
    ["Last successful recovery", deliveryRecovery.last_success_at || "Never"],
    ["Failure categories", Object.entries(deliveryRecovery.failure_types || {})
     .map(([name, total]) => name + ": " + total).join(", ") || "None"]
   ].forEach(([label, value]) => {
    const row = document.createElement("div");
    row.className = "live-dashboard-audit-item";
    const name = document.createElement("span");
    name.className = "live-dashboard-audit-category";
    name.textContent = label;
    const detail = document.createElement("strong");
    detail.textContent = String(value === null ? "Unknown" : value).slice(0, 120);
    row.append(name, detail);
    fragment.appendChild(row);
   });
   if (typeof api === "function" && deliveryRecovery.pending > 0) {
    const controls = document.createElement("div");
    controls.className = "dashboard-twitch-recovery-controls";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button button-secondary";
    button.textContent = "Retry pending redemption deliveries";
    const message = document.createElement("p");
    message.className = "configuration-overview-muted";
    message.setAttribute("role", "status");
    button.addEventListener("click", async () => {
     button.disabled = true;
     button.textContent = "Retrying…";
     message.textContent = "";
     try {
      const result = await api("/api/v1/commands-redeems/redemptions", {
       method: "POST", body: JSON.stringify({ action: "retry_recovery" }), timeoutMs: 10000
      });
      const snapshot = result && result.recovery;
      if (!result || result.retried !== true || !snapshot ||
          (snapshot.pending !== null && !Number.isSafeInteger(snapshot.pending)) ||
          !Number.isSafeInteger(snapshot.failed) || !Number.isSafeInteger(snapshot.recovered)) {
       throw new Error("Invalid recovery response");
      }
      const pendingLabel = snapshot.pending === null ? "an unknown number of" : snapshot.pending;
      message.textContent = snapshot.failed
       ? "Retry completed with " + snapshot.failed + " failure(s); " + pendingLabel + " delivery(ies) remain pending."
       : "Retry completed; " + pendingLabel + " delivery(ies) remain pending.";
      button.textContent = "Retry complete";
      void refresh(api, true);
     } catch (error) {
      message.textContent = "Could not retry pending redemption deliveries. Check the runtime connection.";
      button.textContent = "Retry pending redemption deliveries";
      button.disabled = false;
     }
    });
    controls.append(button, message);
    fragment.appendChild(controls);
   }
  }
  const historyStorage = health.recovery_history_storage || { status: "unknown", configured: false };
  [
   ["Recovery history storage", historyStorage.status],
   ["Recovery history persistence", historyStorage.configured ? "Configured" : "Not configured"],
   ["Recovery history retry", historyStorage.retry_pending ? "Retry pending" : "No retry pending"],
   ["Recovery history dirty", historyStorage.dirty ? "Unsaved changes" : "Synchronized"],
   ["Recovery history write failures", count(historyStorage.failures)]
  ].forEach(([label, value]) => {
   const row = document.createElement("div");
   row.className = "live-dashboard-audit-item";
   const name = document.createElement("span");
   name.className = "live-dashboard-audit-category";
   name.textContent = label;
   const detail = document.createElement("strong");
   detail.textContent = String(value);
   row.append(name, detail);
   fragment.appendChild(row);
  });
  const recoveryWorker = health.subscription_recovery_worker || { errors: 0, last_error: "" };
  [
   ["Optional recovery worker errors", count(recoveryWorker.errors)],
   ["Last optional recovery worker error", recoveryWorker.last_error || "None"]
  ].forEach(([label, value]) => {
   const row = document.createElement("div");
   row.className = "live-dashboard-audit-item";
   const name = document.createElement("span");
   name.className = "live-dashboard-audit-category";
   name.textContent = label;
   const detail = document.createElement("strong");
   detail.textContent = String(value === null ? "Unknown" : value).slice(0, 80);
   row.append(name, detail);
   fragment.appendChild(row);
  });
  const recoveryDetail = health.subscription_recovery_detail || {};
  const retryCounts = recoveryDetail.retry_status_counts || {};
  const outcomes = recoveryDetail.recent_outcomes || {};
  [
   ["Optional retries running", count(retryCounts.running)],
   ["Optional retries blocked", count(retryCounts.blocked)],
   ["Optional retries exhausted", count(retryCounts.exhausted)],
   ["Recent recovered subscriptions", count(outcomes.recovered)],
   ["Recent failed subscriptions", count(outcomes.failed)],
   ["Required chat last outcome", recoveryDetail.required_last?.outcome || "none"],
   ["Required chat last attempt", formatRecoveryTime(recoveryDetail.required_last?.at)],
   ["Required chat attempt duration", formatRecoveryDuration(recoveryDetail.required_last?.duration_ms)],
   ["Optional subscription last outcome", recoveryDetail.optional_last?.outcome || "none"],
   ["Optional subscription last attempt", formatRecoveryTime(recoveryDetail.optional_last?.at)],
   ["Optional subscription attempt duration", formatRecoveryDuration(recoveryDetail.optional_last?.duration_ms)]
  ].forEach(([label, value]) => {
   const row = document.createElement("div");
   row.className = "live-dashboard-audit-item";
   const name = document.createElement("span");
   name.className = "live-dashboard-audit-category";
   name.textContent = label;
   const detail = document.createElement("strong");
   detail.textContent = String(value);
   row.append(name, detail);
   fragment.appendChild(row);
  });
  if (revocations.length) {
   const heading = document.createElement("h4");
   heading.textContent = "Recent EventSub subscription revocations";
   fragment.appendChild(heading);
   revocations.forEach(item => {
    const row = document.createElement("div");
    row.className = "live-dashboard-audit-item";
    const name = document.createElement("span");
    name.className = "live-dashboard-audit-category";
    name.textContent = item.family + " · " + item.type;
    const detail = document.createElement("strong");
    const guidance = {
     reauthorize_account: "Reconnect Twitch account",
     restore_subscription_access: "Restore subscription access",
     restore_moderator_access: "Restore moderator access",
     update_subscription_version: "Update subscription version",
     automatic_retry: "Automatic retry scheduled",
     manual_review: "Manual review required"
    };
    const retry = item.retry && typeof item.retry === "object" ? item.retry : {};
    const retryStatus = ["idle", "scheduled", "manual_pending", "running", "blocked",
     "exhausted", "stopped", "unknown"].includes(retry.status) ? retry.status : "unknown";
    const retryAttempts = Number.isSafeInteger(retry.attempts) && retry.attempts >= 0
     ? retry.attempts : 0;
    const retryLast = retry.last && typeof retry.last === "object" &&
     ["none", "recovered", "failed", "blocked"].includes(retry.last.outcome)
     ? retry.last.outcome : "none";
    const retryLabel = {
     idle: "Not queued", scheduled: "Scheduled", manual_pending: "Queued",
     running: "Running", blocked: "Blocked", exhausted: "Attempts exhausted",
     stopped: "Stopped", unknown: "State unavailable"
    };
    detail.textContent = item.resolved === true
     ? item.status + " · Resolved · subscription restored"
     : item.status + " · " +
      (guidance[item.recovery_action] || guidance.manual_review) +
      " · " + retryLabel[retryStatus] + " · attempts " + retryAttempts +
      (retryLast !== "none" ? " · last " + retryLast : "");
    row.append(name, detail);
    fragment.appendChild(row);
   });
  }
  const perEvent = recoveryDetail.by_event_type || [];
  if (perEvent.length) {
   const heading = document.createElement("h4");
   heading.textContent = "Per-event subscription recovery";
   fragment.appendChild(heading);
   perEvent.forEach(item => {
    const row = document.createElement("div");
    row.className = "live-dashboard-audit-item";
    const name = document.createElement("span");
    name.className = "live-dashboard-audit-category";
    name.textContent = item.family + " · " + item.event_type;
    const detail = document.createElement("strong");
    detail.textContent = item.status + " · attempt " + item.attempts +
     (item.last ? " · last " + item.last.outcome : "");
    row.append(name, detail);
    fragment.appendChild(row);
   });
  }
  const subscriptionRecovery = health.subscription_recovery || {};
  if (typeof api === "function" &&
      (subscriptionRecovery.optional_unavailable > 0 ||
       subscriptionRecovery.required_chat_status === "unavailable")) {
   const controls = document.createElement("div");
   controls.className = "dashboard-twitch-recovery-controls";
   const statusMessage = document.createElement("p");
   statusMessage.className = "configuration-overview-muted";
   statusMessage.setAttribute("role", "status");
   const addRecoveryButton = (label, body, disabled = false) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button button-secondary";
    button.textContent = label;
    button.disabled = disabled;
    button.addEventListener("click", async () => {
     if (button.disabled) return;
     button.disabled = true;
     const original = label;
     button.textContent = "Scheduling…";
     statusMessage.textContent = "";
     try {
      const result = await api("/api/v1/twitch/eventsub/retry", {
       method: "POST", body: JSON.stringify(body), timeoutMs: 10000
      });
      const retry = result && result.retry;
      if (!retry || !Number.isSafeInteger(retry.scheduled) || retry.scheduled < 0 ||
          !Array.isArray(retry.event_types) || retry.event_types.length > 64 ||
          typeof retry.reason !== "string") throw new Error("Invalid retry response");
      statusMessage.textContent = retry.scheduled
       ? "Recovery scheduled for " + retry.scheduled + " subscription(s)."
       : "No recovery scheduled: " + retry.reason;
      button.textContent = retry.scheduled ? "Scheduled" : original;
      if (!retry.scheduled) button.disabled = false;
      if (retry.scheduled) void refresh(api, true);
     } catch (error) {
      statusMessage.textContent = error && error.status === 409
       ? "The EventSub session is not ready, or recovery is already queued."
       : "Could not schedule subscription recovery. Check Twitch connection health.";
      button.textContent = original;
      button.disabled = false;
     }
    });
    controls.appendChild(button);
   };
   if (subscriptionRecovery.optional_unavailable > 0) {
    const optionalRetryQueued = count(subscriptionRecovery.optional_retry_queued) || 0;
    const allOptionalRetriesActive = optionalRetryQueued >= subscriptionRecovery.optional_unavailable;
    addRecoveryButton(
     allOptionalRetriesActive
      ? "All unavailable optional subscriptions already queued"
      : "Retry unavailable optional subscriptions",
     {}, allOptionalRetriesActive
    );
    revocations.filter(item => item.resolved !== true && item.family !== "required" &&
     typeof item.family === "string" && typeof item.type === "string" &&
     ["authorization_revoked", "user_removed", "moderator_removed", "version_removed"].includes(item.status)
    ).forEach(item => {
     const retryStatus = item.retry && typeof item.retry === "object" ? item.retry.status : "unknown";
     const retryActive = ["scheduled", "manual_pending", "running"].includes(retryStatus);
     const retryLabel = retryStatus === "running" ? "Retry running · " + item.type
      : retryStatus === "manual_pending" ? "Retry queued · " + item.type
       : "Retry scheduled · " + item.type;
     addRecoveryButton(
      retryActive ? retryLabel : "Retry " + item.type,
      { family: item.family, event_type: item.type },
      retryActive
     );
    });
   }
   if (subscriptionRecovery.required_chat_status === "unavailable") {
    const requiredRetryStatus = subscriptionRecovery.required_retry_status;
    const requiredRetryActive = ["scheduled", "manual_pending", "running"].includes(requiredRetryStatus);
    const requiredRetryLabel = requiredRetryStatus === "running"
     ? "Required chat recovery running…"
     : requiredRetryStatus === "manual_pending"
      ? "Required chat recovery already queued"
      : "Required chat recovery scheduled";
    addRecoveryButton(
     requiredRetryActive ? requiredRetryLabel : "Retry required chat subscription",
     { required_chat: true }, requiredRetryActive
    );
   }
   controls.appendChild(statusMessage);
   fragment.appendChild(controls);
  }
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
  const subscriptionRecovery = health.subscription_recovery;
  if (subscriptionRecovery !== undefined && (!subscriptionRecovery ||
      typeof subscriptionRecovery !== "object" ||
      !["enabled", "unavailable", "unknown"].includes(subscriptionRecovery.required_chat_status) ||
      count(subscriptionRecovery.optional_unavailable) === null ||
      count(subscriptionRecovery.optional_retry_queued) === null ||
      !["idle", "scheduled", "manual_pending", "running", "blocked", "exhausted", "stopped", "unknown"].includes(subscriptionRecovery.required_retry_status))) return null;
  if (health.subscription_revocations !== undefined &&
      (!Array.isArray(health.subscription_revocations) || health.subscription_revocations.length > 16 ||
       !health.subscription_revocations.every(item => item && typeof item === "object" &&
        typeof item.family === "string" && item.family.length <= 80 &&
        typeof item.type === "string" && item.type.length <= 160 &&
        typeof item.status === "string" && item.status.length <= 40 &&
        (item.resolved === undefined || typeof item.resolved === "boolean") &&
        (item.resolved_at === undefined || item.resolved_at === null ||
         (typeof item.resolved_at === "number" && Number.isFinite(item.resolved_at) && item.resolved_at >= 0)) &&
        ["reauthorize_account", "restore_subscription_access", "restore_moderator_access",
         "update_subscription_version", "automatic_retry", "manual_review"].includes(item.recovery_action) &&
        item.retry && typeof item.retry === "object" &&
        ["idle", "scheduled", "manual_pending", "running", "blocked", "exhausted", "stopped", "unknown"].includes(item.retry.status) &&
        Number.isSafeInteger(item.retry.attempts) && item.retry.attempts >= 0 &&
        item.retry.last && typeof item.retry.last === "object" &&
        ["none", "recovered", "failed", "blocked"].includes(item.retry.last.outcome)))) return null;
  const recoveryWorker = health.subscription_recovery_worker;
  if (recoveryWorker !== undefined && (!recoveryWorker ||
      typeof recoveryWorker !== "object" || Array.isArray(recoveryWorker) ||
      count(recoveryWorker.errors) === null ||
      typeof recoveryWorker.last_error !== "string" ||
      recoveryWorker.last_error.length > 80 ||
      (recoveryWorker.last_error !== "" &&
       !/^[A-Za-z0-9_]+$/.test(recoveryWorker.last_error)))) return null;
  const recoveryDetail = health.subscription_recovery_detail;
  const retryStatuses = ["scheduled", "manual_pending", "running", "blocked", "exhausted", "stopped"];
  if (recoveryDetail !== undefined) {
   if (!recoveryDetail || typeof recoveryDetail !== "object" || Array.isArray(recoveryDetail) ||
       !recoveryDetail.retry_status_counts || typeof recoveryDetail.retry_status_counts !== "object" ||
       !recoveryDetail.recent_outcomes || typeof recoveryDetail.recent_outcomes !== "object" ||
       !retryStatuses.every(key => count(recoveryDetail.retry_status_counts[key]) !== null) ||
       !["recovered", "failed", "blocked"].every(key => count(recoveryDetail.recent_outcomes[key]) !== null)) return null;
   for (const key of ["required_last", "optional_last"]) {
    const item = recoveryDetail[key];
    if (!item || typeof item !== "object" || Array.isArray(item) ||
        !["none", "recovered", "failed", "blocked"].includes(item.outcome) ||
        !(item.at === null || (typeof item.at === "number" && Number.isFinite(item.at) && item.at >= 0)) ||
        !(item.duration_ms === null || (typeof item.duration_ms === "number" &&
          Number.isFinite(item.duration_ms) && item.duration_ms >= 0 && item.duration_ms <= 3600000))) return null;
   }
   if (recoveryDetail.by_event_type !== undefined) {
    const validStatuses = ["scheduled", "manual_pending", "running", "blocked", "exhausted", "stopped", "unknown"];
    const validOutcomes = ["none", "recovered", "failed", "blocked"];
    const validEvents = Array.isArray(recoveryDetail.by_event_type) &&
     recoveryDetail.by_event_type.length <= 64 &&
     recoveryDetail.by_event_type.every(item => {
      if (!item || typeof item !== "object" || Array.isArray(item) ||
          typeof item.family !== "string" || item.family.length > 80 ||
          typeof item.event_type !== "string" || item.event_type.length > 160 ||
          !validStatuses.includes(item.status) || count(item.attempts) === null) return false;
      if (item.last === undefined) return true;
      const last = item.last;
      return !!last && typeof last === "object" && !Array.isArray(last) &&
       validOutcomes.includes(last.outcome) &&
       (last.at === null || (typeof last.at === "number" && Number.isFinite(last.at) && last.at >= 0)) &&
       (last.duration_ms === null || (typeof last.duration_ms === "number" &&
        Number.isFinite(last.duration_ms) && last.duration_ms >= 0 && last.duration_ms <= 3600000));
     });
    if (!validEvents) return null;
   }
  }
  const chatCooldown = health.chat_delivery_cooldown;
  if (chatCooldown !== undefined && (!chatCooldown ||
      typeof chatCooldown !== "object" || Array.isArray(chatCooldown) ||
      typeof chatCooldown.active !== "boolean" ||
      typeof chatCooldown.remaining_seconds !== "number" ||
      !Number.isFinite(chatCooldown.remaining_seconds) ||
      chatCooldown.remaining_seconds < 0 || chatCooldown.remaining_seconds > 86400)) return null;
  const historyStorage = health.recovery_history_storage;
  if (historyStorage !== undefined && (!historyStorage || typeof historyStorage !== "object" ||
      !["ready", "healthy", "degraded", "unknown"].includes(historyStorage.status) ||
      typeof historyStorage.configured !== "boolean" ||
      typeof historyStorage.dirty !== "boolean" ||
      typeof historyStorage.retry_pending !== "boolean" ||
      count(historyStorage.failures) === null)) return null;
  const recovery = health.recovery_summary;
  if (recovery !== undefined && (!recovery || typeof recovery !== "object" ||
      !["healthy", "degraded", "waiting", "syncing", "stopping", "stopped", "unavailable"].includes(recovery.state) ||
      !Array.isArray(recovery.issues) || recovery.issues.length > 8 ||
      !recovery.issues.every(item => ["overflow_recovery", "pending_delivery_recovery"].includes(item)))) return null;
  if (!transport || typeof transport !== "object" || typeof transport.state !== "string" ||
      !reconciliation || typeof reconciliation !== "object" || typeof reconciliation.state !== "string" ||
      !admission || typeof admission !== "object") return null;
  const keys = ["admitted", "rejected", "callback_errors", "pending_admissions", "pending_admission_overflow",
   "retry_attempts", "retry_admitted", "pending_admission_batch_size"];
  if (!keys.every(key => count(admission[key]) !== null) ||
      !["idle", "admitted", "backpressured", "callback_error", "unknown"].includes(admission.retry_last_outcome) ||
      !["retry_last_attempt_at", "retry_last_success_at"].every(key =>
       admission[key] === null || (typeof admission[key] === "number" &&
        Number.isFinite(admission[key]) && admission[key] >= 0)) ||
      count(reconciliation.consecutive_failures) === null) return null;
  const deliveryRecovery = health.redemption_delivery_recovery;
  if (deliveryRecovery !== undefined && (!deliveryRecovery || typeof deliveryRecovery !== "object" ||
      (deliveryRecovery.pending !== null && count(deliveryRecovery.pending) === null) ||
      count(deliveryRecovery.recovered) === null || count(deliveryRecovery.failed) === null ||
      !["last_attempt_at", "last_success_at", "last_error"].every(key =>
       deliveryRecovery[key] === null || typeof deliveryRecovery[key] === "string") ||
      !deliveryRecovery.failure_types || typeof deliveryRecovery.failure_types !== "object" ||
      Array.isArray(deliveryRecovery.failure_types) ||
      Object.keys(deliveryRecovery.failure_types).length > 16 ||
      !Object.entries(deliveryRecovery.failure_types).every(([key, value]) =>
       typeof key === "string" && key.length <= 64 && count(value) !== null))) return null;
  return { transport, reconciliation, admission, recovery_summary: recovery,
   redemption_delivery_recovery: deliveryRecovery,
   subscription_recovery: subscriptionRecovery, subscription_recovery_detail: recoveryDetail,
   subscription_recovery_worker: recoveryWorker,
   chat_delivery_cooldown: health.chat_delivery_cooldown,
   subscription_revocations: health.subscription_revocations,
   recovery_history_storage: historyStorage };
 }
 async function refresh(api, force = false) {
  if (inFlight) {
   if (force) refreshRequested = true;
   return;
  }
  if (!force && Date.now() - lastRefresh < refreshIntervalMs) return;
  inFlight = true;
  lastRefresh = Date.now();
  try {
   const payload = await api("/api/v1/runtime", { feedback: false, timeoutMs: 8000 });
   const health = validate(payload);
   if (health) render("Available", health, api);
   else render("Unavailable", null);
  } catch (error) {
   render("Unavailable", null);
  } finally {
   inFlight = false;
   if (refreshRequested) {
    refreshRequested = false;
    window.setTimeout(() => { void refresh(api, true); }, 250);
   }
  }
 }
 return Object.freeze({ refresh });
})();
