## 2026-12-27 — EventSub reconnect old-socket generation fence
- Captured the old session owner when replacement welcome begins and pass that identity into best-effort old-socket frame handling. Retired old sockets can no longer admit notifications after replacement generation takes ownership. Added deterministic handoff regression; tests not executed.

## 2026-12-27 — EventSub notification admission generation fence
- Serialize the final notification admission boundary with session replacement so retired socket readers cannot mutate deduplication state, counters, callbacks or persisted history after handoff. Added a deterministic stale-generation regression; tests not executed.

## 2026-12-27 — EventSub notification admission generation fence
- Serialize the final notification admission boundary with session replacement so retired socket readers cannot mutate deduplication state, counters, callbacks or persisted history after handoff. Added a deterministic stale-generation regression; tests not executed.