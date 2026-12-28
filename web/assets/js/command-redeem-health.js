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
  root.replaceChildren(fragment);
 }
 function validate(payload) {
  const data = payload && payload.runtime && payload.runtime.command_redeem_dispatch;
  if (!data || typeof data !== "object" || Array.isArray(data)) return null;
  const counts = ["worker_count", "queue_depth", "queue_capacity", "queue_dropped",
   "worker_error_count", "tracked_profiles"];
  if (!counts.every(key => validCount(data[key]) !== null) ||
      !["worker_health", "worker_status", "history_status", "dedupe_status"]
       .every(key => typeof data[key] === "string" && data[key].length <= 80) ||
      !Array.isArray(data.profiles) || data.profiles.length > 2000) return null;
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
  } catch (error) {
   render("Unavailable", null);
  } finally {
   inFlight = false;
  }
 }
 return Object.freeze({ refresh });
})();
