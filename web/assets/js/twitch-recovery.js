/* Read-only dashboard view of native Twitch redemption recovery diagnostics. */
window.LocalCastTwitchRecovery = (() => {
 let inFlight = false;
 let lastRefresh = 0;
 const refreshIntervalMs = 15000;
 function render(status, summary) {
  const statusNode = document.getElementById("dashboard-twitch-recovery-status");
  const root = document.getElementById("dashboard-twitch-recovery-list");
  if (!statusNode || !root) return;
  statusNode.textContent = status;
  const fragment = document.createDocumentFragment();
  if (!summary) {
   const empty = document.createElement("p");
   empty.className = "configuration-overview-muted";
   empty.textContent = "No recovery diagnostics are currently available. Check the native Twitch EventSub connection and try again.";
   fragment.appendChild(empty);
   root.replaceChildren(fragment);
   return;
  }
  const totals = document.createElement("p");
  totals.textContent = "Checkpoints: " + summary.checkpoint_count +
   " · Interrupted: " + summary.interrupted_count +
   " · Resumed: " + summary.resumed_count;
  fragment.appendChild(totals);
  if (!summary.rewards.length) {
   const empty = document.createElement("p");
   empty.className = "configuration-overview-muted";
   empty.textContent = "No redemption recovery checkpoints have been recorded.";
   fragment.appendChild(empty);
  }
  summary.rewards.forEach(reward => {
   const row = document.createElement("article");
   row.className = "live-dashboard-audit-item";
   const title = document.createElement("strong");
   title.textContent = "Reward " + reward.reward_id;
   const detail = document.createElement("p");
   detail.className = "configuration-overview-muted";
   detail.textContent = "First seen: " + new Date(reward.first_seen * 1000).toLocaleString() +
    " · Last seen: " + new Date(reward.last_seen * 1000).toLocaleString() +
    " · " + (reward.interrupted ? "Interrupted; awaiting recovery" : "Checkpoint active");
   row.append(title, detail);
   fragment.appendChild(row);
  });
  root.replaceChildren(fragment);
 }
 function validate(payload) {
  if (!payload || typeof payload !== "object" || Array.isArray(payload) ||
      typeof payload.available !== "boolean") return null;
  if (!payload.available) return { available: false };
  const data = payload.redemption_recovery;
  if (!data || typeof data !== "object" || Array.isArray(data) ||
      !["checkpoint_count", "interrupted_count", "resumed_count"].every(key =>
       Number.isSafeInteger(data[key]) && data[key] >= 0) ||
      !Array.isArray(data.rewards) || data.rewards.length > 20) return null;
  const rewards = [];
  for (const reward of data.rewards) {
   if (!reward || typeof reward !== "object" || Array.isArray(reward) ||
       typeof reward.reward_id !== "string" || !reward.reward_id ||
       reward.reward_id.length > 128 ||
       (!Number.isSafeInteger(reward.first_seen) || reward.first_seen < 1) ||
       (!Number.isSafeInteger(reward.last_seen) || reward.last_seen < reward.first_seen) ||
       typeof reward.interrupted !== "boolean") return null;
   rewards.push({
    reward_id: reward.reward_id,
    first_seen: reward.first_seen,
    last_seen: reward.last_seen,
    interrupted: reward.interrupted
   });
  }
  if (data.interrupted_count > data.checkpoint_count ||
      data.resumed_count > data.checkpoint_count) return null;
  return { ...data, rewards };
 }
 async function refresh(api) {
  if (inFlight || Date.now() - lastRefresh < refreshIntervalMs) return;
  inFlight = true;
  lastRefresh = Date.now();
  try {
   const payload = await api("/api/v1/twitch/eventsub/diagnostics", { feedback: false, timeoutMs: 8000 });
   const summary = validate(payload);
   if (summary === null) {
    render("Invalid diagnostics", null);
   } else if (!summary.available) {
    render("EventSub inactive", null);
   } else {
    render("Available", summary);
   }
  } catch (error) {
   render("Unavailable", null);
  } finally {
   inFlight = false;
  }
 }
 return Object.freeze({ refresh });
})();
