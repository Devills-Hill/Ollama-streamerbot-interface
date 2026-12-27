## 2026-12-27 — EventSub notification admission generation fence
- Serialize the final notification admission boundary with session replacement so retired socket readers cannot mutate deduplication state, counters, callbacks or persisted history after handoff. Added a deterministic stale-generation regression; tests not executed.

## 2026-12-27 — EventSub notification admission generation fence
- Serialize the final notification admission boundary with session replacement so retired socket readers cannot mutate deduplication state, counters, callbacks or persisted history after handoff. Added a deterministic stale-generation regression; tests not executed.