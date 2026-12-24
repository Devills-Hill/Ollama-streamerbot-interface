# Core control-flow, input and annotation contract gaps

**Reference snapshot:** user-supplied `streambot.web-main.zip`, reviewed 2026-12-23.  
**Repository baseline:** `develop`, reviewed 2026-12-24.  
**Scope:** 7 Core sub-action pages: Break, Get Input, Loop Break, Loop Continue, Switch, While and Comment.

## Control flow

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `logic/break` | Stop execution of the current action entirely. | The execution engine supports completion, failure, cancellation, timeout and unsupported outcomes, but no dedicated successful early-termination signal. Returning cancellation would incorrectly classify a deliberate Break as cancelled. Unsupported. |
| `logic/loop-break` | Exit only the current loop, then continue the remaining action steps. | Native execution has bounded nested group/condition traversal but no loop construct or loop-control signal. Unsupported. |
| `logic/loop-continue` | Skip the remainder of the current loop iteration and begin the next iteration. | No loop frame, iteration lifecycle or continue signal exists. Unsupported. |
| `logic/switch` | Evaluate a parsed input; optionally auto-type; execute only the first matching case, otherwise the default case. Cases can contain multiple matching values. | Native `condition` supports explicit true/false branches and typed comparisons, while `group` supports sequential/random children. Neither provides ordered multi-case matching, first-match/default semantics or switch-specific auto-typing. Unsupported as a switch contract. |
| `logic/while` | Re-evaluate Input against Value using Equals, Not Equals, Less Than or Greater Than; optional Auto Type and Ignore Case; execute children repeatedly while true. | Native groups execute their child list once (sequentially or random selection). There is no repeated condition evaluation, loop budget, iteration progress contract or loop-control signal. Unsupported. |

### Control-flow design requirements

1. Introduce explicit internal flow outcomes (continue, break-action, break-loop, continue-loop) rather than overloading cancellation, failure or success.
2. Define lexical loop frames so nested loops target the nearest active loop; reject break/continue outside a loop deterministically.
3. Re-evaluate While conditions against the live execution context on each iteration. Enforce global step, iteration, deadline and cancellation budgets.
4. Define Switch case ordering, type coercion, equality rules, multiple-value behavior and default handling in the versioned schema.
5. Preserve execution history/progress records for skipped branches and loop iterations without allowing unbounded record growth.
6. Ensure child groups and nested actions propagate flow signals only to their documented boundary.

## Interactive input

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `logic/get-input` | Display a dialog with Title, Prompt and optional Original Text; write the response to a configurable output variable (default `inputResult`); emit boolean `success`; optional Auto Type Output defaults false. OK produces success true; cancel/close produces false. | No interactive input broker, browser/operator prompt channel, timeout/cancellation contract or typed output assignment exists in the native execution service. Unsupported. |

Interactive input is a host/UI capability, not a blocking console read. Any future implementation needs a defined operator-facing UI, authorization, cancellation, timeout, disconnect handling, secret-input policy and a bounded response size. It must not block a scheduler worker indefinitely.

## Editor annotation

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `misc/comment` | Add a non-executable annotation to the sub-action list, with required Comment text and optional Color. | The native step schema has no comment/annotation type. This is editor metadata rather than a runtime executor; adding it should not consume an execution step or appear as an unsupported runtime action. Unsupported in current schema/editor. |

A future annotation representation should be explicitly non-executable, preserved by import/export and excluded from execution budgets, runtime side effects and action history.

## Summary

- Reference pages reviewed in this slice: **7**.
- Exact behavioral matches: **0**.
- Partial native matches: **0**.
- Native sequential/random groups and condition branches provide reusable primitives, but they do not establish Switch/While/Break/Loop Break/Loop Continue parity.
- Interactive input and editor annotations require separate UI/schema capabilities, not fabricated runtime executors.

No runtime code changed and no tests were run. The ZIP is a historical reference snapshot, not the current repository checkout.
