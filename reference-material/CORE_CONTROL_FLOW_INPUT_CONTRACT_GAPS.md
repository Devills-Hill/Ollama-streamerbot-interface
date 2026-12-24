# Core control-flow, input and annotation contract gaps

**Reference snapshot:** user-supplied `streambot.web-main.zip`, reviewed 2026-12-23.  
**Repository baseline:** `develop`, reconciled 2026-12-24.  
**Scope:** 7 Core sub-action pages: Break, Get Input, Loop Break, Loop Continue, Switch, While and Comment.

## Current native disposition

| Reference entry | Current native disposition | Remaining parity gap |
|---|---|---|
| `logic/break` | `logic.break` stops the current action successfully and records remaining executable work as skipped. | Native analogue only; upstream serialization and exact propagation contract unverified. |
| `logic/loop-break` | `logic.loop-break` exits the nearest lexical While frame and continues the parent sequence. | Native analogue only; upstream serialization/flow propagation unverified. |
| `logic/loop-continue` | `logic.loop-continue` skips the remainder of the current iteration and re-evaluates the nearest While condition. | Native analogue only; upstream serialization/flow propagation unverified. |
| `logic/switch` | `logic.switch` reads a variable/argument and selects the first exact type-sensitive `logic.case`; optional `logic.default` runs only when no case matches. | Native analogue only; upstream auto-type, multiple-value case syntax, coercion and serialization remain unverified. |
| `logic/while` | `logic.while` re-evaluates a bounded variable/argument comparison, with shared step/deadline/cancellation budgets and nested loop controls. | Native analogue only; upstream auto-type and exact comparison contract remain unverified. |
| `logic/get-input` | `input.get` pauses the current bounded action worker for an authenticated dashboard response; supports text, finite number, boolean and choice values, execution-local output/success variables, timeout, cancellation, dismissal and operator-disconnect handling. | Native analogue only; exact upstream fields, output naming and cancellation semantics remain unverified. Secret/password input is intentionally not exposed until secret-variable/history handling is specified. |
| `misc/comment` | `comment` is persisted editor annotation metadata, omitted from runtime execution budgets, progress and execution history. | Native analogue only; optional Color and exact upstream serialized shape remain unsupported/unverified. |

## Switch schema and editor contract

- Switch source is explicitly `variable` or `argument`; missing values fail closed.
- Cases are ordered and accept JSON scalar values only; equality is type-sensitive.
- Duplicate values of the same JSON type are rejected.
- At most one default branch is allowed, and it must be last.
- Only case/default containers may be direct Switch children; orphan branch steps are rejected.
- Only the selected branch executes. Other branches and their descendants are recorded as skipped.
- Branches support normal nested action steps and are preserved by editor duplication and reusable-set operations.
- Offline-safe classification recursively validates every Switch branch and nested While body; external side effects remain disallowed.

## Comment annotation contract

Comment text is bounded to 2,000 characters and editable in the Actions workspace. It remains in persisted definitions and import/export data but is not executable work: it does not consume the shared step budget, emit progress or create completed/skipped history records. It never writes to logs, chat or external systems. Upstream optional Color is not yet mapped.

## Remaining requirements

Interactive Get Input is the only one of these seven entries without a native functional analogue. It must not be emulated with a blocking console read or an indefinitely blocked queue worker. Implement it only with a bounded, authenticated operator prompt workflow that can complete, cancel, expire or fail on operator disconnect while safely returning `success` and a typed output value.

## Summary

- Reference pages reviewed: **7**.
- Native analogues implemented: **7** (Break, Get Input, Loop Break, Loop Continue, Switch, While, Comment).
- No native mapping: **0** within this seven-entry slice.
- Exact upstream serialized/behavioral parity established: **0**.
- Tests and runtime/browser acceptance remain separate gates and are not claimed as passed.
