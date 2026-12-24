# Reference execution engine review

Reviewed against the user-supplied reference archive on 2026-12-23. This is an architectural audit, not a claim that the reference runtime has complete feature parity.

## What the inspected code actually does

### ActionExecutionEngine

Source: `src/Streambot.Web.Domain/Execution/ActionExecutionEngine.cs`

- Builds a unique executor registry keyed by documentation key.
- Orders sub-actions by configured order, preserving original list order as a tie-breaker.
- Skips disabled sub-actions.
- Executes enabled sub-actions sequentially.
- Stops the action with an `UnsupportedSubAction` result when no executor exists for a documentation key.
- Converts executor exceptions into a failed execution result, while allowing requested cancellation to propagate.
- The source XML summary explicitly says it does not schedule queues, create nested-action contexts, or interpret loop semantics.

### SubActionSequenceRunner

Source: `src/Streambot.Web.Domain/Execution/SubActionSequenceRunner.cs`

- Runs an explicitly supplied ordered sequence.
- Distinguishes action, nested-branch and loop-body boundaries.
- Returns explicit statuses for completion, action stop, loop exit, iteration continue and unsupported control flow.
- A loop owner is responsible for rerunning the body and reevaluating its condition.

### CoreControlFlowExecutors

Source: `src/Streambot.Web.Domain/Execution/CoreControlFlowExecutors.cs`

The reviewed factory registers only:
- `logic/break`
- `logic/loop-break`
- `logic/loop-continue`

This is not evidence that the broader Core catalogue is executable.

### Variables and arguments

Sources:
- `src/Streambot.Web.Domain/Variables/ExecutionArgumentStack.cs`
- `src/Streambot.Web.Domain/Variables/ExecutionVariableContext.cs`

The argument stack retains CLR objects and rejects duplicate exact keys on initial insertion. The execution variable context distinguishes a missing key from a present JSON-null value and also rejects duplicate exact names. Both source files explicitly state that upstream case-sensitivity and collision semantics are not yet established. They do not define full variable precedence, scope inheritance, or mutation semantics.

### Definition model

Source: `src/Streambot.Web.Domain/Definitions/AutomationDefinitions.cs`

The internal records represent actions, ordered sub-actions, triggers and queues. The source explicitly says this model is not the upstream import/export schema. Documentation keys are traceability references, not verified serialized IDs. Queue settings and additional data remain opaque rather than guessing scheduling dimensions.

## What this means for our implementation

1. Do not copy the sequential runner and label it complete. It is a useful baseline only.
2. Build an execution contract around explicit statuses, cancellation, bounded execution, per-step records and deterministic ordering.
3. Treat nested branches and loops as owners of child-sequence execution, with bounded depth/iteration/time limits.
4. Define variable scopes and precedence from verified behavior before promising compatibility. Keep event data, execution arguments, local variables and persistent/global variables distinct.
5. Keep queue scheduling separate from sequence execution. Define blocking/non-blocking behavior, fairness, concurrency limits, pause/resume and cancellation explicitly.
6. Unsupported sub-actions must fail closed with an inspectable result; never silently no-op or pretend success.
7. Use catalogue documentation keys as stable references only after validating their identity and schema. Keep provider-specific actions capability-gated.
8. Keep execution disabled until global safety interlocks, permissions, cancellation, queue bounds, durable history and regression coverage exist.

## Recommended native implementation sequence

1. Define execution context, result/status, cancellation and step-record contracts.
2. Implement a deterministic sequential executor for the currently supported safe Core actions.
3. Add nested group/branch execution with bounded depth and explicit control-flow outcomes.
4. Add scoped variables and argument interpolation only after scope semantics are specified.
5. Add queues and pending inspection as a separate scheduler.
6. Add history, retry/requeue policy and persistence.
7. Add provider-specific action adapters behind capability and permission checks.
8. Compare behavior against documented reference examples and controlled fixtures; do not infer undocumented details.
