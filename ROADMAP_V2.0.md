## 2026-12-27 — Native Twitch shoutout action
- Added a guarded `twitch.shoutout.create` action executor with explicit broadcaster/moderator/target identities, cancellation/deadline/authorization rechecks at the provider boundary, and ambiguous-outcome handling that prevents unsafe automatic retries. Provider transport remains injected by the application runtime.

## 2026-12-27 — EventSub reconnect old-socket generation fence
- Captured the old session owner when replacement welcome begins and pass that identity into best-effort old-socket frame handling. Retired old sockets can no longer admit notifications after replacement generation takes ownership. Added deterministic handoff regression; tests not executed.

## 2026-12-27 — EventSub notification admission generation fence
- Serialize the final notification admission boundary with session replacement so retired socket readers cannot mutate deduplication state, counters, callbacks or persisted history after handoff. Added a deterministic stale-generation regression; tests not executed.

## 2026-12-27 — EventSub notification admission generation fence
- Serialize the final notification admission boundary with session replacement so retired socket readers cannot mutate deduplication state, counters, callbacks or persisted history after handoff. Added a deterministic stale-generation regression; tests not executed.