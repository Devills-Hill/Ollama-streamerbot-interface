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
| `file-io/file-exists` | Check a selected or manually entered file path; write a configurable boolean result variable (default `fileExists`). | `file.exists` performs a sandboxed regular-file check beneath the runtime-owned `data/action-files` root and writes an execution-local boolean. Arbitrary host paths and symlink escapes are rejected. |
| `file-io/folder-exists` | Check a selected or manually entered directory path; write a configurable boolean result variable (default `folderExists`). | `folder.exists` performs a sandboxed directory check beneath the runtime-owned `data/action-files` root and writes an execution-local boolean. Arbitrary host paths and symlink escapes are rejected. |
| `file-io/read-lines-from-file` | Read all lines into indexed variables; emit `lineCount` and `fileFound`; optional percent-variable parsing and per-line auto-typing. | `file.read_lines` reads bounded UTF-8 lines from the sandbox into an execution-local array and also emits `<variable_name>0`, `<variable_name>1`, etc. for each line, while retaining configurable `fileFound`/`lineCount` metadata. Optional `%name%` parsing resolves against the current execution's scalar variables/arguments; opt-in auto-typing recognizes strict booleans, integers and decimal numbers. Exact upstream defaults and coercion edge cases remain open. |
| `file-io/read-random-line-from-file` | Select a configurable count of random lines; emit line values and original zero-based line numbers; optional interpolation/auto-typing and `fileFound`. | `file.read_random_line` selects a configurable count (1–100) of distinct bounded UTF-8 lines without replacement. The aggregate result remains scalar for count one and becomes an ordered array for larger counts; indexed `<variable_name>0...N` outputs are also emitted, with matching `<variable_name>Number0...N` zero-based source indices. A separate indices array and configurable `fileFound` metadata are retained. Offline replay admits this operation and supplies the invocation-scoped seeded RNG; production uses a cryptographic source. Exact upstream random-selection semantics remain unverified. Optional interpolation/auto-typing are supported; exact upstream random-selection semantics remain unverified. |
| `file-io/read-specific-line-from-file` | Read a one-based selected line into a named variable; optional interpolation/auto-typing and `fileFound`. | `file.read_line` reads a bounded one-based line into an execution-local variable (default `line`), with opt-in interpolation/auto-typing and configurable `fileFound` metadata. Missing files set the flag false; existing files set it true even when the requested line is out of range. The line number defaults to 1. Sandboxed paths only. |
| `file-io/write-to-file` | Write interpolated text to a selected/manual path; append or overwrite. | `file.write` performs bounded UTF-8 replace/append inside the sandbox using atomic publication. It interpolates the shared `${variable}` syntax against invocation-local arguments/variables by default, with an explicit `interpolate=false` literal-content option. Interpolation is applied before the 1 MB encoded-output limit. Not offline-safe. Path-component symlink races and cross-process append coordination remain documented limitations. |

**Security and correctness requirements:**
- Restrict paths to an explicit configured workspace/root; reject traversal, symlink escapes and device/special files. The current resolver rejects existing symlink components, but check/use races still require descriptor-relative filesystem operations.
- Bound file size, line count, line length, encoding and total output-variable count before allocation.
- Define atomic overwrite, append concurrency, newline and encoding semantics.
- Make variable parsing/auto-typing explicit opt-ins with deterministic rules; never silently execute inline code.
- Record filesystem capability use in the execution audit and provide clear unsupported/permission-denied outcomes.

## File-tail management

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `file-tail/set-file-tail-state` | Select a configured file-tail instance and set Enabled/Disabled/Toggle. | Native `file.tail` trigger resources are watched by the runtime-owned bounded sandboxed scheduler; `action.set_file_tail_state` atomically enables/disables/toggles one trigger. Native analogue only; exact upstream file-tail resource selection/serialization and runtime acceptance remain open. |

Implemented native lifecycle: the watcher is a dedicated runtime-owned scheduler, not an ordinary action worker. It uses sandbox-relative paths, bounded polling and line buffering, rotation/truncation handling, stop-aware queue submission, atomic trigger-state mutation and diagnostics. Descriptor-relative traversal now pins the action-files root and opens each directory/file component with no-follow semantics; fstat and reads operate on the same opened file descriptor, closing the prior hostile-process path check/use race. Exact upstream selector parity and runtime acceptance remain open.

## Global variables

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `globals/clear-non-persisted-globals` | Clear all temporary non-user global variables. | `global.clear_non_persisted` clears only temporary application globals; persisted and user-scoped values are preserved. Native analogue only. |
| `globals/clear-non-persisted-user-globals` | Clear all temporary user-scoped global variables. | `global.clear_non_persisted_user` clears temporary user globals only; persisted values are preserved. User identity is platform + broadcaster account + immutable actor ID. Native analogue only. |
| `globals/global-get` | Select source and persisted mode; read named global; assign to a local destination argument; optionally create missing global with a default. | `global.get` reads application/user and persisted/ephemeral scopes into an execution variable, exposes an optional found flag and can atomically create a missing value with a default. Native analogue only; exact upstream argument destination and parsing semantics remain unverified. |
| `globals/global-set` | Create/update a global with destination scope and persisted mode; Value/Increment/Decrement modes; increment/decrement default to one; parse invocation arguments. | `global.set` atomically sets/increments/decrements application or user globals in persisted or ephemeral storage. Persisted writes use a versioned, bounded, permission-checked, cross-process locked and atomically published document; ephemeral values are memory-only. Native analogue only. |

**State-model requirements before implementation:**
- Define distinct application-global, user-global, persisted and ephemeral scopes; document ownership, key normalization and lifetime.
- Define user identity and tenant/channel isolation. Never allow one user's key to leak into another user's context.
- Specify atomic increment/decrement, default creation, deletion/clear behavior and restart recovery.
- Persist through a bounded, versioned store with atomic writes and concurrency control; avoid treating invocation variables as a global backing store.
- Expose only explicit scope capabilities to workflows and audit writes/clears.

## Global-variable state model and safety boundary

**2026-12-25 persisted key canonicalization — implemented, untested:** persisted application and user-global maps are now loaded through a strict canonical-name validator. Whitespace-normalized aliases and duplicate canonical names are rejected rather than silently collapsed by a dictionary comprehension. The store's own writer already emits trimmed canonical names. No tests or runtime checks were run; malformed-document recovery acceptance remains open.


**2026-12-25 ephemeral read allocation correction — implemented, untested:** a missing read of a non-persisted user global now returns (False, None) without creating an empty user namespace. Previously, distinct viewers could exhaust the 10,000 in-memory scope cap by probing absent names. A namespace is now allocated only when a read explicitly requests create_if_missing=True or a write occurs; the capacity check precedes allocation. No tests or runtime checks were run; viewer-churn acceptance remains open.


- Application globals and user globals are separate namespaces; user identity is the tuple `(platform, broadcaster account_id, immutable actor_id)`. Missing identity fails closed; login/display labels are never identity fallbacks.
- Persisted and ephemeral storage are separate. Persisted values survive restart; ephemeral application/user values exist only for the lifetime of the runtime store. Clear operations affect only their named ephemeral namespace.
- Values are JSON-compatible, finite and at most 32 KiB each; the persisted document is versioned and capped at 4 MiB. Names are case-sensitive and bounded to 64 characters.
- Persisted mutations use an OS lock plus process-local lock, strict document validation, owner-only file permissions, atomic replace, file fsync and directory fsync. This is not a credential vault.
- Global writes/clears are shared side effects and are intentionally not classified offline-safe. Exact upstream argument parsing and serialized parity remain unverified.

## Remaining unsupported categories

Arbitrary C# execution and file-tail lifecycle remain unsupported because they require a separate sandbox/host-capability boundary. The four global-variable operations now have bounded native analogues, not exact upstream compatibility.

- Reference pages reviewed: **13**.
- Exact behavioral matches: **0**; native analogues: **4**; unsupported categories remain documented.
- No tests, builds, compilation, browser or runtime checks were run per owner direction.


**2026-12-26 user-global event identity:** `global.variable.changed` emitted by native user-scoped `global.set` now includes the validated provider/platform/account/actor tuple. The trigger action context exposes it as `globalVariableUserIdentity`; delete and ephemeral-clear events already carry the equivalent identity metadata. This identity is sourced only from the shared validated `actor_identity` contract. No tests/builds/compilation were run.
