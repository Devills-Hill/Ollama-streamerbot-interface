/* Read-only operational view of the Commands & Redeems dispatch workers. */
window.LocalCastCommandRedeemHealth = (() => {
 let inFlight = false;
 let lastRefresh = 0;
 const refreshIntervalMs = 15000;
 const validCount = value => Number.isSafeInteger(value) && value >= 0 ? value : null;
 function render(status, snapshot) {
  const statusNode = document.getElementById("dashboard-command-redeem-health-status");
  const root = document.getElementById("dashboard-command-redeem-health-list");
  if (!statusNode || !root) return;
  statusNode.textContent = status;
  const fragment = document.createDocumentFragment();
  if (!snapshot) {
   const empty = document.createElement("p");
   empty.className = "configuration-overview-muted";
   empty.textContent = "Command and redemption dispatch health is unavailable. Check the companion runtime and configured provider connection.";
   fragment.appendChild(empty);
   root.replaceChildren(fragment);
   return;
  }
  const rows = [
   ["Worker health", snapshot.worker_health],
   ["Worker status", snapshot.worker_status],
   ["Active workers", validCount(snapshot.worker_count)],
   ["Queued events", validCount(snapshot.queue_depth)],
   ["Queue capacity", validCount(snapshot.queue_capacity)],
   ["Dropped events", validCount(snapshot.queue_dropped)],
   ["Worker errors", validCount(snapshot.worker_error_count)],
   ["Tracked profiles", validCount(snapshot.tracked_profiles)],
   ["History persistence", snapshot.history_status],
   ["Dedupe persistence", snapshot.dedupe_status]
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
  if (snapshot.worker_last_error_type) {
   const note = document.createElement("p");
   note.className = "configuration-overview-muted";
   note.textContent = "Latest worker error: " + String(snapshot.worker_last_error_type).slice(0, 80);
   fragment.appendChild(note);
  }
  const profilesTitle = document.createElement("h4");
  profilesTitle.textContent = "Recent profile outcomes";
  fragment.appendChild(profilesTitle);
  const recentProfiles = snapshot.profiles
   .filter(profile => profile && typeof profile === "object" &&
    (profile.last_outcome !== "never" || validCount(profile.failed) > 0))
   .sort((left, right) => (right.last_seen_at || 0) - (left.last_seen_at || 0))
   .slice(0, 8);
  if (!recentProfiles.length) {
   const empty = document.createElement("p");
   empty.className = "configuration-overview-muted";
   empty.textContent = "No command or redemption dispatch outcomes recorded yet.";
   fragment.appendChild(empty);
  }
  recentProfiles.forEach(profile => {
   const card = document.createElement("div");
   card.className = "live-dashboard-audit-item";
   const details = document.createElement("div");
   const title = document.createElement("strong");
   title.textContent = (profile.kind === "redeem" ? "Redeem" : "Command") +
    " · " + String(profile.profile_id).slice(0, 80);
   const outcome = document.createElement("p");
   outcome.className = "configuration-overview-muted";
   outcome.textContent = "Last outcome: " + String(profile.last_outcome).slice(0, 80) +
    " · Failed: " + validCount(profile.failed);
   details.append(title, outcome);
   card.appendChild(details);
   if (profile.last_outcome === "output_blocked" &&
       typeof profile.last_provider_retry_after_seconds === "number" &&
       Number.isFinite(profile.last_provider_retry_after_seconds) &&
       profile.last_provider_retry_after_seconds >= 0 &&
       profile.last_provider_retry_after_seconds <= 86400) {
    const retryDelay = document.createElement("p");
    retryDelay.className = "configuration-overview-muted";
    retryDelay.textContent = "Provider requested a retry wait of " +
     Math.ceil(profile.last_provider_retry_after_seconds) + "s. This is advisory; no automatic retry is scheduled.";
    card.appendChild(retryDelay);
   }
   if (typeof profile.last_outcome_guidance === "string" && profile.last_outcome_guidance) {
    const guidance = document.createElement("p");
    guidance.className = "configuration-overview-muted";
    guidance.textContent = profile.last_outcome_guidance.slice(0, 320);
    card.appendChild(guidance);
   }
   if (["safe_after_repair", "manual_review", "not_applicable"].includes(profile.retry_safety)) {
    const safety = document.createElement("p");
    safety.className = "configuration-overview-muted";
    safety.textContent = profile.retry_safety === "safe_after_repair"
     ? "Retry guidance: safe only after repairing the reported pre-delivery issue."
     : profile.retry_safety === "manual_review"
      ? "Retry guidance: manual review required; verify provider history before retrying."
      : "Retry guidance: no retry action indicated.";
    card.appendChild(safety);
   }
   fragment.appendChild(card);
  });
  const retryTitle = document.createElement("h4");
  retryTitle.textContent = "Eligible safe recovery";
  fragment.appendChild(retryTitle);
  const retryRoot = document.createElement("div");
  retryRoot.id = "dashboard-command-redeem-safe-retries";
  retryRoot.setAttribute("aria-live", "polite");
  retryRoot.textContent = "Checking eligible recoveries…";
  fragment.appendChild(retryRoot);
  root.replaceChildren(fragment);
 }
 async function loadSafeRetries(api) {
  const target = document.getElementById("dashboard-command-redeem-safe-retries");
  if (!target) return;
  try {
   const result = await api("/api/v1/commands-redeems/safe-retries", { feedback: false, timeoutMs: 8000 });
   if (!result || typeof result.available !== "boolean" || !Array.isArray(result.items) ||
       result.items.length > 100 || !result.items.every(item => item &&
        typeof item.provider_event_id === "string" && item.provider_event_id.length <= 256 &&
        ["command", "redeem"].includes(item.kind) &&
        typeof item.profile_id === "string" && item.profile_id.length <= 200 &&
        typeof item.display_name === "string" && item.display_name.length <= 100 &&
        validCount(item.expires_in_seconds) !== null &&
        ["pre_delivery_failure", "rng_failed", "rng_unavailable"].includes(item.reason))) throw new Error("Invalid recovery response");
   const fragment = document.createDocumentFragment();
   if (!result.items.length) {
    const empty = document.createElement("p");
    empty.className = "configuration-overview-muted";
    empty.textContent = result.available ? "No deliveries are currently eligible for safe recovery." :
     "Dispatch runtime is not active.";
    fragment.appendChild(empty);
   }
   result.items.forEach(item => {
    const row = document.createElement("div");
    row.className = "live-dashboard-audit-item";
    const detail = document.createElement("span");
    detail.textContent = (item.kind === "redeem" ? "Redeem" : "Command") + " · " +
     (item.display_name || item.profile_id) + " · " + ({rng_failed:"Random-value storage failed",rng_unavailable:"Random-value store unavailable",pre_delivery_failure:"Failed before output handler"}[item.reason] || "Pre-delivery failure") + " · expires in " + item.expires_in_seconds + "s";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button button-secondary";
    button.textContent = "Retry safely";
    button.addEventListener("click", async () => {
     if (button.disabled) return;
     button.disabled = true;
     button.textContent = "Queueing…";
     try {
      const response = await api("/api/v1/commands-redeems/retry-safe-delivery", {
       method: "POST", body: JSON.stringify({ provider_event_id: item.provider_event_id }),
       timeoutMs: 10000
      });
      button.textContent = response.accepted ? "Queued" : "Not queued";
      await loadSafeRetries(api);
     } catch (error) {
      button.disabled = false;
      button.textContent = "Retry safely";
      const message = document.createElement("p");
      message.className = "configuration-overview-muted";
      message.textContent = error && error.status === 409
       ? "This recovery is no longer eligible. Refresh the dashboard."
       : "Recovery request failed. Check runtime health before trying again.";
      row.appendChild(message);
     }
    });
    row.append(detail, button);
    fragment.appendChild(row);
   });
   target.replaceChildren(fragment);
  } catch (error) {
   target.textContent = "Eligible recovery list unavailable.";
  }
 }
 function validate(payload) {
  const data = payload && payload.runtime && payload.runtime.command_redeem_dispatch;
  if (!data || typeof data !== "object" || Array.isArray(data)) return null;
  const counts = ["worker_count", "queue_depth", "queue_capacity", "queue_dropped",
   "worker_error_count", "tracked_profiles"];
  if (!counts.every(key => validCount(data[key]) !== null) ||
      !["worker_health", "worker_status", "history_status", "dedupe_status"]
       .every(key => typeof data[key] === "string" && data[key].length <= 80) ||
      !Array.isArray(data.profiles) || data.profiles.length > 2000 ||
      !data.profiles.every(profile => profile && typeof profile === "object" &&
       ["command", "redeem"].includes(profile.kind) &&
       typeof profile.profile_id === "string" && profile.profile_id.length <= 200 &&
       typeof profile.last_outcome === "string" && profile.last_outcome.length <= 80 &&
       (profile.last_seen_at === null ||
        (typeof profile.last_seen_at === "number" && Number.isFinite(profile.last_seen_at))) &&
       (profile.last_outcome_guidance === undefined ||
        (typeof profile.last_outcome_guidance === "string" && profile.last_outcome_guidance.length <= 500)) &&
       (profile.retry_safety === undefined ||
        ["safe_after_repair", "manual_review", "not_applicable"].includes(profile.retry_safety)) &&
       (profile.last_provider_retry_after_seconds === undefined ||
        profile.last_provider_retry_after_seconds === null ||
        (typeof profile.last_provider_retry_after_seconds === "number" &&
         Number.isFinite(profile.last_provider_retry_after_seconds) &&
         profile.last_provider_retry_after_seconds >= 0 &&
         profile.last_provider_retry_after_seconds <= 86400)) &&
       ["admitted", "dispatched", "output_blocked", "suppressed", "failed"]
        .every(key => validCount(profile[key]) !== null))) return null;
  return data;
 }
 async function refresh(api) {
  if (inFlight || Date.now() - lastRefresh < refreshIntervalMs) return;
  inFlight = true;
  lastRefresh = Date.now();
  try {
   const payload = await api("/api/v1/runtime", { feedback: false, timeoutMs: 8000 });
   const snapshot = validate(payload);
   render(snapshot ? "Available" : "Unavailable", snapshot);
   await loadSafeRetries(api);
  } catch (error) {
   render("Unavailable", null);
  } finally {
   inFlight = false;
  }
 }
 return Object.freeze({ refresh });
})();
