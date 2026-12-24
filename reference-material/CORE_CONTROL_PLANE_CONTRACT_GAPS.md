# Core action, argument, queue and command contract gaps

**Reference snapshot:** user-supplied `streambot.web-main.zip`, reviewed 2026-12-23.  
**Repository baseline:** `develop`, reviewed 2026-12-24.  
**Scope:** 15 Core sub-action documentation pages covering action state, sub-action state/weight, argument assignment, queue controls and command state/listing.

This is a documentation-to-native capability comparison. It does not imply these operations should all be implemented as sub-actions; several are administrative control-plane operations and require explicit authorization and audit semantics.

## Action state and group controls

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `actions/get-action-state` | Select one action; writes boolean `actionState`. | No verified native sub-action, query operation or documented result-variable contract. Definitions carry enabled state, but this alone is not equivalent to the reference operation. |
| `actions/get-action-group-state` | Group selector; emits tri-state `actionGroupState` (0 disabled, 1 enabled, 2 mixed) and enabled/disabled action-ID lists. | No native action-group model or equivalent aggregate state/list result contract identified. |
| `actions/set-action-state` | Select action; Enabled/Disabled/Toggle, default Enabled. | Native definitions have an enabled flag, but no verified sub-action implementing the reference selector, toggle semantics or runtime-safe state mutation. |
| `actions/set-action-group-state` | Select group; Enabled/Disabled/Toggle all actions in the group. | No native action-group data model or group-wide mutation contract identified. |
| `actions/set-sub-action-state` | Select parent action and sub-action; Enabled/Disabled/Toggle. | Native steps have an enabled flag, but no verified runtime sub-action for selecting and mutating another saved step. |
| `actions/set-sub-action-weight` | Select parent and sub-action; numeric relative selection weight, applicable to random groups. | Native step definitions have a weight field and random group configuration, but no verified control operation for changing a saved step's weight at runtime. |

## Argument assignment

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `arguments/set-argument` | Name/value text inputs; optional Auto Type (default true); expands existing variables and inline functions; assigns a custom argument for following sub-actions. | Native `variable.set` writes to the variable scope, not the argument stack. Native argument scopes are read/stacked for invocation context; no equivalent writable argument mutation or Auto Type/interpolation contract was identified. Treat as unsupported, not as an alias for `variable.set`. |

## Queue controls

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `action-queues/clear-action-queue` | Select one queue or All; removes all pending actions. | Scheduler supports per-job cancellation, but no verified atomic clear-pending-by-queue/all operation. Cancelling individual jobs is not equivalent to an atomic clear operation. |
| `action-queues/set-action-queue-blocking-state` | Select queue; Enabled/Disabled/Toggle blocking state. | No equivalent blocking-state field or native operation identified. Queue capacity and worker policies are not a blocking toggle. |
| `action-queues/set-action-queue-pause-state` | Select queue or All; Pause/Resume; optional Clear pending (default false). | Scheduler exposes per-queue `pause(queue_id)` and `resume(queue_id)`. No verified All-queues operation or atomic pause-plus-clear operation is exposed as a sub-action. This is a partial low-level capability only. |

## Command controls and discovery

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `commands/get-command-state` | Select command; emits boolean `commandState`. | No native command registry/state-query contract identified. |
| `commands/get-command-group-state` | Emits tri-state `commandGroupState` and enabled/disabled command dictionaries. | No native command-group model or aggregate state/result contract identified. |
| `commands/get-commands` | Group filter (All default), destination variable, Include All, Only Has Permission, Ignore Aliases; emits comma-separated string and List. | No native command catalogue with equivalent inclusion, permission, alias or dual-output semantics identified. |
| `commands/set-command-state` | Select command and modify enabled state. | No native command registry or state mutation contract identified. |
| `commands/set-command-group-state` | Select command group and modify enabled state. | No native command-group model or group mutation contract identified. |

## Design and safety findings

1. **Separate control plane from action execution.** Mutating another action, saved step, queue or command catalogue should not be exposed as an ordinary unprivileged workflow primitive by default.
2. **Require explicit authorization.** Any future state mutation needs an authenticated operator boundary, capability checks, audit records, stable IDs and concurrency-safe persistence.
3. **Define toggle semantics atomically.** A read-then-write toggle can race with another operator. Group operations need a single snapshot/transaction and explicit handling of mixed initial state.
4. **Preserve execution snapshots.** Mutating a saved definition must not silently alter an already queued immutable invocation snapshot.
5. **Do not conflate arguments and variables.** Native argument stacks and variable scopes have different lifetime and lookup semantics. A variable setter is not a compatible replacement for Set Argument.
6. **Queue pause is only a partial primitive.** The current scheduler's per-queue pause/resume API does not provide the reference's All selection or Clear option. Queue blocking is a separate, currently unrepresented behavior.
7. **Command catalogue is not established.** Do not infer native command support from chat-command trigger types; trigger matching is not the same as a manageable command registry.

## Summary

- Reference pages reviewed in this slice: **15**.
- Exact behavioral matches identified: **0**.
- Partial low-level capability: per-queue pause/resume only.
- Other operations: no verified equivalent contract identified.
- This is not a recommendation to implement all 15. Each item requires product-scope, security and lifecycle review before implementation.

No runtime code changed and no tests were run. The reference ZIP is a historical snapshot, not the current repository checkout.
