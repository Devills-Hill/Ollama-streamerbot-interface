# Core sub-action contract gap review — initial native analogues

**Reference snapshot:** user-supplied `streambot.web-main.zip`, reviewed 2026-12-23.  
**Repository baseline:** `develop` at 2026-12-24.  
**Scope:** five Core documentation entries previously mapped to broad native analogues in `CORE_SUBACTION_PARITY.md`.

This document extracts the documented inputs/outputs from the original Markdown pages and compares them with the current native definition/executor contract. It is deliberately conservative: no entry is declared compatible.

## 1. Run Action

**Source:** `docs/streamerbot/3.api/1.sub-actions/core/actions/run-action.md`

Documented parameters:
- `Action` — required action selector.
- `Run Action Immediately` — boolean, default `true`; inline execution when enabled, independent queue when disabled.

Documented behavior:
- The invoked action can populate variables that become available to the calling action.

Native analogue:
- `action.run` accepts `action_id` and optional JSON `arguments`.
- The executor resolves the current definition, requires the nested action and its options to be enabled, creates a child context and executes through the same engine.
- `run_immediately` defaults to `true`. When false, the nested definition snapshot is admitted to its configured native queue and the caller continues without waiting. The asynchronous invocation uses a child context and does not publish later variable writes into the caller.
- Inline mode returns child-local variables only after successful completion; inherited caller variables are not redundantly copied.
- No verified action-selector import mapping is present in the reference metadata reviewed here.

**Disposition:** both documented execution modes now have native analogues. Exact imported source-selector serialization, queue selection parity, and upstream variable-collision semantics remain open.

## 2. Delay

**Source:** `docs/streamerbot/3.api/1.sub-actions/core/delay.md`

Documented parameters:
- `Delay` — required numeric duration.
- `Random` — checkbox to select a random delay.
- `To` — checkbox/upper bound used when Random is selected.
- The page references the `Wait` C# method and declares no output variables.

Native analogue:
- `delay` accepts an integer `milliseconds` minimum from 0 through 3,600,000 and optional `random=true` plus an integer `to_milliseconds` upper bound. Random selection is inclusive at both endpoints.
- The executor waits in short cancellation-aware intervals and respects the action execution deadline.
- The editor exposes the random toggle and upper bound; fixed-delay definitions remain backward compatible.

**Disposition:** functional native analogue for fixed and random integer-millisecond delays; fractional duration, imported source-field mapping and exact timing behavior remain unverified.

## 3. Get Random Number

**Source:** `docs/streamerbot/3.api/1.sub-actions/core/logic/get-random-number.md`

Documented parameters:
- `Type` — selector defaulting to `Between`; documented choices are inclusive integer Between and Next Float (0..1).
- `Between` — range control used for the integer mode.

Documented outputs:
- `randomNumber` — integer output for Between.
- `randomFloat` — float output for Next Float.
- `randomPercent` — integer percentage representation for Next Float.
- The page references `Between` and `NextDouble` C# methods.

Native analogue:
- `random.number` supports `mode=between` with bounded inclusive integer `minimum`/`maximum`, and `mode=float` using a cryptographically-backed source in the half-open interval [0, 1).
- Integer mode writes both `randomNumber` and `random_number`; float mode writes `randomFloat` and `randomPercent` (rounded integer percentage). An optional configured variable receives the selected value.
- The editor now exposes both modes and hides integer bounds for float mode.

**Disposition:** functional native analogue for both documented modes; exact imported source-field mapping, default range and percentage-rounding compatibility remain open.

## 4. If / Else

**Source:** `docs/streamerbot/3.api/1.sub-actions/core/logic/if-else.md`

Documented parameters:
- `Input` — required parsed input; documentation describes argument, persisted-global and inline-function expansion.
- `Operator` — required; default `Equals`. Documented operators include equals/not-equals, contains, regex match, less/greater than, does-not-exist, case-insensitive equals/not-equals, and null-or-empty.
- `Auto Type` — boolean, default `true`, controlling automatic type interpretation.
- `Value` — required parsed comparison value.

Documented outputs:
- Regex mode can expose `match.count`, indexed `match[<index>]`, and named capture-group arguments.

Native analogue:
- `condition` selects a value from either the native variable scope or argument scope by explicit `source` and `name`.
- Supported operators include equality, inequality, contains, ordered comparison, string prefix/suffix, empty/non-empty, the explicit `null_or_empty` alias matching the documented If/Else operator, exists/not-exists, membership, truthy/falsy.
- It executes explicit true and optional false child sequences.
- The native condition now supports an `auto_type` option (default true): strict boolean/integer/decimal text values are converted before comparison; disabling it compares scalar values as text. It does not implement documented regex captures, persisted-global/inline-function parsing or the documented `%...%` interpolation grammar. Case-insensitive comparison is available through the native `equals_ignore_case` and `not_equals_ignore_case` operators, but imported field mapping remains open.
- Missing values for most operators fail the step; only exists/not-exists have explicit missing-key semantics.

**Disposition:** partial conditional-flow analogue. Operator and value-resolution semantics differ materially; no compatibility claim.

## 5. Log

**Source:** `docs/streamerbot/3.api/1.sub-actions/core/misc/log.md`

Documented parameters:
- `Log Level` — required selector, default `Information`; documented values Information, Warning, Debug and Verbose.
- `Message` — required string.

Documented behavior:
- Writes to Streamer.bot log files; Verbose output depends on the configured log level.

Native analogue:
- `log.write` accepts a message and optional level in `verbose`, `debug`, `info`, `warning`, `error`.
- It interpolates native arguments/variables and writes to the application's `native_actions` Python logger. Verbose is registered as Python logging level 5, below DEBUG, so it remains subject to the configured logger/handler thresholds.
- It does not write to Streamer.bot log files; destination and host log-level configuration remain application-specific.

**Disposition:** all five documented level choices have a native analogue; destination/configuration parity is not claimed.

## Cross-cutting conclusion

All five prior mappings remain **partial conceptual analogues only**. In particular, the editor must not present them as imported-compatible implementations. Before claiming parity, the project needs:
1. Explicit source-to-native field mapping with provenance and confidence.
2. Defined behavior for unsupported source options and output variables.
3. Deterministic fixtures for each documented behavior, including boundary and failure cases.
4. A user-visible partial/unsupported status where the native runtime does not implement a documented capability.
5. Controlled acceptance against the reference application's observable behavior where documentation is insufficient.

No implementation behavior was changed by this audit. No tests were run. The ZIP is a historical reference snapshot, not the current repository checkout.


## Sub-action state and weight operations — 2026-12-24

Implemented native Set Sub-Action State and Set Sub-Action Weight operations. Both resolve a stable sub-action ID within a selected parent action, traversing nested children and condition else branches, reject missing or ambiguous IDs, and persist changes under the definition-store lock with one revision increment. State supports Enabled/Disabled/Toggle. Weight is a bounded integer from 1 to 1,000,000 and updates the existing persisted `weight` field used by random groups. Existing queued/running invocations retain their already-selected definition snapshot; subsequent snapshots observe the new values. Exact imported selector mapping, fractional upstream weight handling and in-flight mutation semantics remain unverified.

## Action state operations — 2026-12-24

Implemented native analogues for Get/Set Action State and Get/Set Action Group State. Mutations use the versioned definition store lock and atomic persistence; group toggles invert each member's current effective state. Get Group State returns the documented 0/1/2 aggregate and enabled/disabled action ID lists. Exact imported action/group selector serialization and upstream behavior during already-running invocations remain unverified.

## Run Action — caller-visible variable return (2026-12-24)

The native executor now implements the documented variable-return behavior for successful inline nested execution. After the child action completes, only values written into its local variable scope are merged into the caller's variable scope. Inherited caller values are not redundantly copied, and child argument frames remain isolated. Failed, cancelled or safety-interlock-rejected child executions do not publish partial variable results.

The documented `Run Action Immediately` switch and independent queued invocation mode are still not mapped. Source selector/import serialization and exact collision behavior for returned variables remain open. This increment closes the explicit successful-child-variable visibility gap only; it does not claim full Run Action parity.


## If / Else parsed argument references — 2026-12-24

The native If/Else executor now accepts the percent-wrapped argument/variable token form in the configured input name and as an exact comparison-value reference. The editor explicit source selector remains authoritative for Input (variable vs argument); comparison references use the shared resolver, where variables shadow argument frames. Literal strings containing percent signs are unchanged unless the entire value is one %name% token. Missing comparison references fail the condition rather than silently comparing against empty text.

Persisted-global (~name~) and inline-function ($...$) expansion are deliberately not emulated: the current execution context has no verified persisted-global resolver or safe inline-function evaluator contract. Full Streamer.bot parser and .NET regex parity remain open. No tests/builds/compilation/browser/runtime checks were run by owner direction.


## If / Else persisted-global references — 2026-12-24

The native action service now injects a read-only resolver backed by GlobalVariableStore for persisted application globals. If/Else accepts an exact `~name~` token for its input or comparison value. Lookup is limited to the persisted global scope; user-scoped globals and non-persisted globals are not implicitly exposed. Resolver/storage failures and missing names fail closed. This closes the persisted application-global token gap without introducing arbitrary expression parsing. Inline functions and full Streamer.bot interpolation remain unsupported.


## If / Else embedded parsed comparison tokens — 2026-12-24

The native condition comparison value now interpolates embedded `%name%` and `~name~` references alongside literal text. Argument/variable tokens use the shared resolver (variables shadow arguments); persisted-global tokens use the read-only persisted application-global resolver. Missing or unsupported compound references fail closed. Null resolves to empty text, booleans to lowercase text, and scalar strings/numbers to their textual representation before the existing Auto Type comparison step. This is intentionally not full Streamer.bot parsing: `$inlineFunctions()$` remains unsupported because arbitrary function evaluation is not safe and no verified bounded function allowlist has been established.
