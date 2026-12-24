# Core file, global-variable and custom-code contract gaps

**Reference snapshot:** user-supplied `streambot.web-main.zip`, reviewed 2026-12-23.  
**Repository baseline:** `develop`, reviewed 2026-12-24.  
**Scope:** 13 Core sub-action pages covering custom C# execution, file/folder operations, file tails and global variables.

## Custom C# execution

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `csharp/execute-csharp-code` | Compile and execute user-authored C#; optional precompile/delayed startup compilation; boolean Execute result normally stops the action when false; optional result-variable mode changes continuation semantics. | No arbitrary-code executor or C# runtime exists in the native action allowlist/executor registry. The native execution engine intentionally isolates execution from process and host control. Unsupported. |
| `csharp/execute-csharp-method` | Invoke a named method exposed by another configured C# sub-action; optional UI-thread dispatch; same boolean stop/continue and result-variable behavior. | No shared C# assembly/method registry, method invocation boundary or UI-thread execution service exists. Unsupported. |

**Security disposition:** arbitrary code execution and UI-thread access are privileged host capabilities, not ordinary workflow steps. Any future extension requires a separately designed sandbox/process boundary, explicit operator consent, resource limits, capability grants, audit trail and lifecycle isolation. Do not emulate this using Python `eval`, `exec` or subprocess shortcuts.

## File and folder operations

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `file-io/file-exists` | Check a selected or manually entered file path; write a configurable boolean result variable (default `fileExists`). | No native filesystem-query sub-action or scoped path capability identified. Unsupported. |
| `file-io/folder-exists` | Check a selected or manually entered directory path; write a configurable boolean result variable (default `folderExists`). | No native filesystem-query sub-action or scoped path capability identified. Unsupported. |
| `file-io/read-lines-from-file` | Read all lines into indexed variables; emit `lineCount` and `fileFound`; optional percent-variable parsing and per-line auto-typing. | No native file reader step or equivalent indexed result contract. Unsupported. |
| `file-io/read-random-line-from-file` | Select a configurable count of random lines; emit line values and original zero-based line numbers; optional interpolation/auto-typing and `fileFound`. | Native `random.number` selects an integer only; it is not a file-selection operation and provides none of the file result contract. Unsupported. |
| `file-io/read-specific-line-from-file` | Read a one-based selected line into a named variable; optional interpolation/auto-typing and `fileFound`. | No native bounded file reader or matching line-number/result semantics identified. Unsupported. |
| `file-io/write-to-file` | Write interpolated text to a selected/manual path; append or overwrite. | No native file-write executor or explicit filesystem permission model identified. Unsupported. |

**Security and correctness requirements before implementation:**
- Restrict paths to an explicit configured workspace/root; reject traversal, symlink escapes and device/special files.
- Bound file size, line count, line length, encoding and total output-variable count before allocation.
- Define atomic overwrite, append concurrency, newline and encoding semantics.
- Make variable parsing/auto-typing explicit opt-ins with deterministic rules; never silently execute inline code.
- Record filesystem capability use in the execution audit and provide clear unsupported/permission-denied outcomes.

## File-tail management

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `file-tail/set-file-tail-state` | Select a configured file-tail instance and set Enabled/Disabled/Toggle. | No native file-tail registry, watcher lifecycle or state mutation API identified. Unsupported. |

A future implementation needs a bounded watcher service, path authorization, resource limits, restart/reload semantics and atomic toggle behavior. It should not be approximated by polling from an ordinary action worker.

## Global variables

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `globals/clear-non-persisted-globals` | Clear all temporary non-user global variables. | Native `ExecutionVariableScope` is invocation-local with parent inheritance; it is not an application-wide global store. No equivalent global clear operation identified. |
| `globals/clear-non-persisted-user-globals` | Clear all temporary user-scoped global variables. | No persistent user-global identity/store or scoped clear operation identified. Unsupported. |
| `globals/global-get` | Select source and persisted mode; read named global; assign to a local destination argument; optionally create missing global with a default. | Native `ExecutionArgumentStack` is read-only and invocation-scoped; `ExecutionVariableScope` is mutable but action-scoped. Neither implements persistent/non-persistent global storage, user/global source selection or get-with-default creation. Unsupported. |
| `globals/global-set` | Create/update a global with destination scope and persisted mode; Value/Increment/Decrement modes; increment/decrement default to one; parse invocation arguments. | Native `variable.set` and `variable.increment` mutate only the current execution variable scope. They are not global persistence or cross-invocation state. Unsupported. |

**State-model requirements before implementation:**
- Define distinct application-global, user-global, persisted and ephemeral scopes; document ownership, key normalization and lifetime.
- Define user identity and tenant/channel isolation. Never allow one user's key to leak into another user's context.
- Specify atomic increment/decrement, default creation, deletion/clear behavior and restart recovery.
- Persist through a bounded, versioned store with atomic writes and concurrency control; avoid treating invocation variables as a global backing store.
- Expose only explicit scope capabilities to workflows and audit writes/clears.

## Summary

- Reference pages reviewed in this slice: **13**.
- Exact behavioral matches identified: **0**.
- Partial native matches: **0**.
- Unsupported categories: arbitrary C# execution, file/folder I/O, file-tail lifecycle and cross-invocation global state.
- These gaps are not a mandate to implement unsafe or out-of-scope capabilities. They are explicit compatibility and product-scope decisions.

No runtime code changed and no tests were run. The ZIP is a historical reference snapshot, not the current repository checkout.
