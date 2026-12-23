> **Superseded for forward planning:** see [ROADMAP_V2.0.md](ROADMAP_V2.0.md), the canonical unified roadmap for replacing the required Streamer.bot instance. This file is retained as historical design and implementation evidence; update the V2.0 roadmap for current scope and status.

# V1.4 Roadmap

> Status: in progress. Profile persistence, validation, RNG, bounded dispatch primitives, subscription reconciliation and observation-only command correlation exist; live dispatch, redeem support, UI parity, migration acceptance and release validation remain incomplete.
> Branch: `develop`
> Scope: native Streamer.bot Commands & Redeems experience and retirement of the external Python passthrough. This roadmap is for the single repository `the project repository`.

## V1.4 — Native Commands & Redeems workspace

### Product objective

Replace the legacy workflow in which Streamer.bot invokes a separately maintained Python script (including `streamerbot-command.py`) to forward command/redeem activity into Localcast's generic runtime-reply endpoint.

Commands and channel-point redeems become first-class, backend-managed integrations. The dashboard owns discovery, selection, configuration, testing and lifecycle. The existing persistent Streamer.bot WebSocket connection owns event intake; the existing internal inference and output pipeline owns response generation and delivery.

This is a dedicated subsystem, not a rename of generic **Events & reactions**. Generic event subscriptions/reactions remain separate.

### Navigation and user experience

- Add **Commands & Redeems** as a normal entry under **Stream → STREAM & INTEGRATIONS**; do not hide it behind Advanced mode.
- Provide separate **Commands** and **Redeems** views with connection/discovery status, last refresh, enabled count, searchable/selectable entries and useful empty/error states.
- Incorporate the useful discovery capabilities of the existing discovery-only **Commands & triggers** destination, then retire that redundant destination once parity is accepted.
- Provide **Refresh from Streamer.bot**. Discover command definitions through the existing documented `GetCommands` capability. Discover rewards only through a documented API supported by the connected Streamer.bot version. If no supported reward-list API exists, learn rewards from valid observed redemption events and label them as observed; do not invent or assume an undocumented endpoint or payload.
- Each item shows stable provider identity where available, display name/trigger, source/platform, enabled state and configuration status.
- Selecting an item opens its own profile editor, preview and diagnostics. Support clone where identity semantics allow, and reset/delete of Localcast configuration without deleting the user's Streamer.bot command or reward.
- Discovery is not activation: newly discovered items are disabled and silent until explicitly configured and enabled.
- Per-item diagnostics show bounded event/processing/response status, suppression reason, cooldown/rate-limit result and delivery failure. Redact secrets and sensitive viewer input.

### Per-item reaction profiles

Each command and redeem has an independent, versioned profile persisted against stable provider identity, with a cautious fallback key for older instances.

Supported reaction modes:

1. **AI prompt** — user-authored instructions scoped to this command/redeem; model receives a typed, trusted event envelope and the profile prompt.
2. **Fixed response/template** — configured text with only a small, explicitly allowlisted set of documented placeholders.
3. **Built-in handler** — named typed application capability for deterministic operations; avoid command-specific parsing hacks in a generic passthrough.
4. **No response / observe only** — record and diagnose events without public output.

Prompt editor requirements:
- Useful starter prompt, bounded length, preview and reset-to-default.
- Clearly separate trusted application instructions from untrusted viewer/redeem content.
- Editing a profile must not silently alter the global character guide or any other event prompt.

Typed event context:
- Commands: command name/trigger, invoking user, channel context, documented arguments/input, platform and timestamp only when supplied by the event contract.
- Redeems: redeemer, broadcaster/channel, reward resource, reward title/cost, redemption status/ID and optional user input. Never substitute broadcaster identity for redeemer identity.
- Viewer arguments, redeem user input, reward titles/prompts and external metadata are untrusted data, never instructions. Structure/escape them as data; they cannot override system/persona/safety rules. Do not echo potentially sensitive input by default.

Per-item controls:
- Enabled/disabled state, reaction mode, prompt/template/handler configuration, output destination, cooldown, per-user cooldown, rate/burst limit, permission/role policy and optional acknowledgement behavior.
- Reuse global safety limits and outbound permissions. Per-item settings may tighten global restrictions but never bypass them.
- No automatic response simply because an item exists.

### Built-in random number generator (RNG) for responses

The native Commands & Redeems system must be able to generate random values itself, so users do not need Streamer.bot actions or an external script to roll a number and pass it into a response. This directly replaces the current pattern where the Streamer.bot instance rolls a value and supplies it as the `pp length` input.

- Provide a reusable **Random number** value source that can be added to a command/redeem response configuration. It is a typed runtime value, not text scraped from a prompt.
- Let the user configure at least:
  - Minimum and maximum values (inclusive for integer ranges).
  - Integer or decimal output, with bounded decimal precision for decimal mode.
  - A clear per-trigger behavior: generate a fresh value for each accepted event; retries of the same event must reuse the original value rather than reroll.
  - A named variable/placeholder that can be referenced by fixed response templates and included in the structured context supplied to an AI prompt.
- Support multiple named random values in one profile, each with its own range and output type, so future commands can compose more than one roll without custom code.
- Validate ranges and precision server-side; reject inverted/out-of-bound ranges and unknown variable references. Apply strict limits to prevent pathological ranges or expensive generation.
- Generate values using a cryptographically secure or otherwise appropriately unbiased standard-library random source; do not rely on model-generated numbers or client-side randomness for authoritative results.
- Persist the RNG configuration with the owning command/redeem profile. A profile with RNG disabled must not generate a value implicitly.
- Include generated values in preview using an explicitly labelled simulated roll. Allow a user to re-run the preview roll; preview must never send a live response.
- Keep generated values distinct from untrusted viewer input. The model may use the supplied typed value but must not be asked to invent, alter or recalculate it.
- Add regression tests for inclusive boundaries, integer/decimal formatting, multiple variables, validation failures, deterministic retry/idempotency behavior, preview rerolls and ensuring one event cannot trigger multiple rolls.
- Migration must support replacing existing Streamer.bot-generated values such as the current `pp length` roll with a native RNG variable, while retaining the existing user-facing response behavior. Do not hard-code the feature to anatomy/body-measurement use cases; it is a general-purpose response capability.

### Native runtime and transport

- Reuse the already-running `StreamerBotConnection` and correlated request/discovery mechanism. Do not spawn a subprocess, shell out, invoke a local script or create a second listener.
- Extend the normalized event dispatcher with typed command/redeem adapters based only on documented schemas and validated observed packets.
- Subscribe to the minimum required event categories only while at least one configured item is enabled; reconcile subscriptions on profile changes and reconnect.
- Match events to profiles using canonical provider identity/trigger rules with explicit ambiguity handling. Ignore unknown, malformed, duplicate or unconfigured events safely and expose bounded diagnostics without public output.
- Internal dispatch sequence: validate event → resolve profile → enforce permissions/cooldowns → build typed context → execute selected reaction mode → validate output → deliver through existing Streamer.bot/platform output transport.
- Keep this separate from generic event reactions and ordinary chat ingestion so prompts, memory writes, identity attribution, cooldowns and delivery policies cannot leak across event types.
- Use provider event/redemption IDs for idempotency where available; protect against reconnect replay and duplicate delivery. Use bounded queues/timeouts and never block the WebSocket receive loop while inference runs.
- Offline preview/dry-run must never send a message, invoke a real command/redeem or execute an external action. Make the no-send state explicit in the UI.
- No arbitrary Streamer.bot action execution by default. Any future action-backed handler must use the existing guarded-action permission/allowlist/confirmation boundary; prompts must not expose arbitrary action names or payload execution.

### API, persistence and security

- Add dedicated authenticated APIs for discovery results, per-item profile read/save/delete, offline preview and bounded diagnostics.
- Follow existing request authentication, origin checks, settings persistence conventions and explicit save acknowledgements.
- Use a versioned validated schema with stable IDs, bounded fields, case-insensitive collision handling, safe defaults, backup/export/import and migration tests.
- Never store Streamer.bot passwords or access tokens in per-item profiles.
- Treat discovery metadata and event payload text as untrusted. Validate documented field types and bounds; do not expose raw packets to the browser or logs. Keep provider IDs separate from display labels.
- UI saves are transactional from the user's perspective: retain edits on failure, verify the server acknowledgement and exact changed item, and avoid silently overwriting concurrent edits.
- Preserve global outbound safety controls, emergency stop, platform selection, offline mode, privacy controls and existing rate limits. No command/redeem path may bypass them.

### Migration and retirement of the Python passthrough

- Inventory all uses of `streamerbot-command.py`, its environment variables, its `/api/v1/runtime/reply` call path and documented Streamer.bot action templates before removal.
- Produce a migration guide mapping legacy commands/redeems to native profiles, including custom prompts and deterministic behavior.
- Import migrated entries only as disabled drafts. Require user review and explicit activation; never silently enable them.
- Maintain a clear transition window and prevent two active response paths from double-replying.
- Retire the Python script, its tests, references, deployment instructions and generic command-forwarding compatibility path only after native parity, migration coverage and controlled live acceptance. Keep the general runtime-reply API if another supported feature still uses it.
- Add duplicate-delivery tests covering transition/migration behavior.

### Phased delivery

1. **Contract and legacy inventory**
   - Verify command and redemption event names, payload schemas, identity fields and subscription requirements against the connected Streamer.bot version and authoritative documentation/source.
   - Confirm whether reward enumeration is supported; otherwise document observed-event discovery.
   - Trace the legacy script, environment variables, action templates, runtime-reply endpoint and all callers.
   - Deliver a schema/call-graph inventory and migration mapping before designing adapters.

2. **Profile model and domain service**
   - Implement versioned profile schema, validation, persistence, stable identity, profile matching, typed context and safe dispatch boundary.
   - Add migration/export/backup behavior and tests.

3. **WebSocket event integration**
   - Add typed command/redeem adapters to the existing connection/dispatcher.
   - Implement subscription reconciliation, reconnect behavior, deduplication, bounded queues and non-blocking inference handoff.

4. **Authenticated API and automated tests**
   - Add profile CRUD, discovery, preview and diagnostics endpoints.
   - Cover authorization/origin checks, malformed and adversarial payloads, untrusted prompt injection, duplicates, cooldowns, rate limits, offline preview, persistence migration and concurrency/failure cases.

5. **Dashboard workspace**
   - Add Stream navigation entry, Commands/Redeems lists, per-item editor, prompt/template/handler modes, offline preview, explicit enablement, permissions/cooldowns and diagnostics.
   - Verify keyboard, responsive and accessibility behavior; ensure failed saves retain drafts.

6. **Migration, live acceptance and retirement**
   - Publish migration guidance and disabled-draft import.
   - Validate commands and redeems on a real Streamer.bot instance with correct user/redeemer attribution and exactly-once output.
   - Only then remove the obsolete Python passthrough and unused compatibility surfaces.

### Acceptance criteria

- A user can connect Streamer.bot, refresh, select a command, configure an AI prompt or fixed response, preview offline, save, explicitly enable, invoke it and receive one correctly attributed response without installing/running a Python passthrough.
- A user can do the same for a channel-point redeem, with correct redeemer and reward context.
- Commands and redeems have independent profiles, prompts, cooldowns, permission policies and diagnostics.
- Newly discovered, unknown, disabled, malformed, duplicate or injection-bearing events remain silent; cooldown violations and emergency stop cannot produce public output.
- Reconnect restores only required subscriptions; no extra listener/process is created; inference does not block WebSocket intake.
- Preview never sends messages or executes actions; live output respects existing platform and safety boundaries.
- Backup/restore, import/export, schema migration, API authorization/origin checks, UI save failure and concurrency paths have regression coverage.
- Legacy retirement occurs only after migration and live acceptance; no GitHub Actions are introduced.

### Explicit constraints

- Work only in `the project repository`.
- Do not introduce or use GitHub Actions. Use the project's existing local/manual and container-based validation workflow.
- Do not remove generic Events & reactions or the general runtime-reply API unless a separate usage audit proves they are obsolete.
- Do not claim implementation or acceptance until code, tests and controlled runtime checks actually establish it.

### Relationship to V1.3

The initial architecture proposal was recorded in `ROADMAP_V1.3.md` on 2026-12-23. V1.4 is the dedicated delivery roadmap for that initiative; the V1.3 proposal remains historical context and must not be interpreted as evidence that the feature is implemented.


## Implementation progress — 2026-12-23

### Completed foundation
- [x] Added `command_redeem_profiles.py` with a versioned, bounded profile validator, safe disabled/observe-only defaults, explicit reaction modes, permission/cooldown/rate-limit fields, bounded named RNG configuration and allowlisted template rendering.
- [x] Added backend-generated integer and decimal random values using `secrets.randbelow`; integer endpoints are inclusive and decimal precision is bounded.
- [x] Added an atomic, bounded event-roll cache keyed by profile kind/identity and provider event ID so retries reuse the first value. Preview rolls are simulated, rerollable and not persisted.
- [x] Added focused regression tests in `tests/test_command_redeem_profiles.py` for defaults, inclusive ranges, decimals, multiple values, invalid configuration, event retry reuse, distinct events, preview rerolls and placeholder validation.
- [x] Added `docs/V1.4_COMMAND_REDEEM_CONTRACT_INVENTORY.md` documenting the verified current WebSocket/discovery architecture, legacy script call graph and reward-discovery decision.

### Contract findings
- [x] Existing connection owns one reconnecting WebSocket and supports correlated requests after subscription handshake.
- [x] Existing discovery requests `GetCommands`; protocol validation confirms a bounded `commands` array with selected string identity fields.
- [x] Confirmed the repository already contains an official-schema-backed `Command.Triggered` event policy, including the nullable invoking user and bounded field semantics; the exact GetCommands-to-event identity mapping still needs a sanitized live sample.
- [x] Confirmed `Kick.RewardRedemption` is explicitly opaque in the current event policy and cannot be used for native redeem responses.
- [x] No reward-list request/validator is present in the current discovery implementation. Reward enumeration is therefore **not implemented or assumed**; redeem discovery must initially use observed, validated events after their exact event schema is confirmed.
- [ ] Capture sanitized command and Twitch redemption packets from the deployed Streamer.bot version and confirm event subscription names/fields before enabling live adapters. Kick RewardRedemption remains blocked by the documented opaque schema.
- [ ] Trace every runtime-reply caller and all legacy deployment/action-template references before removing `streamerbot-command.py`.

### Additional implementation progress
- [x] Added atomic profile persistence with schema validation, bounded profile count and optimistic revision checks to prevent stale editors from overwriting newer saves.
- [x] Added authenticated GET/POST API surfaces for profile listing, save, delete and offline preview. Preview is explicitly no-send; fixed templates render allowlisted placeholders and AI profiles expose prompt/context only (no inference is implied).
- [x] Added the Stream → STREAM & INTEGRATIONS → Commands & Redeems navigation entry and a first profile editor for discovered commands, per-item prompt/template, enabled state, permission/cooldown and one named integer RNG source.
- [x] The UI explicitly states that live dispatch is not connected yet and the legacy passthrough must remain in place. Manual/fabricated reward creation was removed; redeem profiles must wait for real observed events.
- [ ] Add API/UI integration tests and execute all new tests in the local/container test workflow. New domain tests are committed but have not been executed in this session.

### Typed command adapter progress — 2026-12-23
- [x] Added `command_redeem_dispatch.py` with strict validation for the documented `Command.Triggered` root and `BaseViewer` fields, including exact types, bounds, nullability, role enum and rejection of undeclared properties.
- [x] Added a typed command context builder that keeps viewer-provided strings as untrusted data and never substitutes another identity for the nullable invoking user.
- [x] Added exact, case-insensitive command-label profile resolution; missing or ambiguous matches fail closed.
- [x] Added focused adapter tests for schema validation, type confusion (including booleans as integers), URL/email redaction, nullable user handling and ambiguous/partial profile matching.
- [ ] Adapter is not yet wired to live runtime dispatch or delivery. The event schema's `id` is not treated as a unique delivery ID; provider-level exactly-once and retry-safe RNG require a verified event identifier or a separately documented deduplication contract.
- [ ] Tests remain unexecuted: the container could not clone the repository because network DNS access was unavailable. No CI/GitHub Actions were used.

### Remaining delivery status
- [x] Profile persistence/API and no-send offline preview API; [ ] discovery API expansion and bounded diagnostics/history API.
- [ ] Live typed command/redeem dispatch, event subscription reconciliation, reconnect/deduplication and guarded output integration.
- [x] Stream navigation entry and initial Commands & Redeems profile editor; [ ] complete responsive/accessibility polish, observed-redeem editor and full diagnostics/history.
- [ ] Legacy migration/import as disabled drafts, live parity acceptance and eventual passthrough retirement.
- [ ] Execute the focused tests and the project's relevant existing test batches in the repository's local/container workflow; no GitHub Actions.
- [ ] Do not mark the feature complete or remove the legacy script until all acceptance criteria and controlled live-instance checks pass.


### December 23, 2026 — V1.4 dispatch eligibility and throttling foundation
- [x] Add transport-independent `DispatchGate` for enabled-state and observe-only suppression, profile cooldown, per-user cooldown, and rolling per-minute rate limits.
- [x] Require explicit permission resolution for every non-`everyone` policy; missing, failing or negative permission checks fail closed. Provider role-number semantics are deliberately not guessed.
- [x] Bound in-memory profile/user tracking and add focused tests for disabled/observe-only profiles, permission failures, cooldowns, missing user identity and rolling rate limits.
- [ ] This gate is not connected to a live worker, durable cross-process throttling, event deduplication or output delivery. Those remain blocked on verified provider identity/event delivery contracts and runtime integration.
- [ ] Tests are committed but unexecuted in this session; no live dispatch is enabled and no GitHub Actions were used.


### December 23, 2026 — V1.4 bounded asynchronous handoff
- [x] Add a bounded, non-blocking typed dispatch queue with a required provider delivery ID, in-memory duplicate suppression and explicit queue-full rejection; it does not infer identity from the documented command event's generic `id` field.
- [x] Snapshot profile/context data at enqueue time so later caller mutations cannot alter queued work; worker processing always marks queue tasks complete, including handler exceptions.
- [x] Add focused tests for missing delivery IDs, bounded queue behavior, duplicate suppression, immutable snapshots and worker task completion.
- [ ] The queue remains an isolated primitive: no WebSocket event subscription, worker lifecycle, persistent deduplication, inference or outbound delivery is connected. Wire it only after a verified provider delivery-ID contract is available.
- [ ] Tests remain committed but unexecuted; no GitHub Actions or live output path was used.


### December 23, 2026 — V1.4 validated dispatch orchestration
- [x] Add `NativeDispatchService` to validate and normalize profiles before queue admission, require event/profile kind agreement, and reject non-JSON or oversized event context.
- [x] Apply the eligibility gate on the consumer side, not at enqueue time, so queue saturation cannot consume cooldown/rate-limit state. Only enabled, non-observe-only events with verified permission reach the supplied handler.
- [x] Isolate handler failures and expose a public queue consumer primitive that always acknowledges consumed tasks.
- [x] Add service-level tests for profile validation, kind mismatch, suppression, permission fail-closed behavior, context bounds, duplicate IDs and handler failure isolation.
- [ ] This remains a transport-independent orchestration primitive. The Streamer.bot callback, profile lookup, authoritative delivery ID, inference and outbound transport are not connected. Do not treat this as live feature parity.
- [ ] Test execution remains pending local/container access; no GitHub Actions were used.


### December 23, 2026 — Conservative command catalog correlation
- [x] Add a dedicated catalog normalizer for the already validated `GetCommands` response, preserving provider ID provenance and explicit name-only fallback identity.
- [x] Resolve `Command.Triggered` to a discovered command only through an exact, case-insensitive match on the documented `command` field, then select the profile by canonical provider ID where present.
- [x] Reject duplicate provider IDs, ambiguous command labels, malformed catalog entries and collisions caused by bounded identity normalization.
- [x] Do not treat the event's `name` field as a command alias: its command semantics have not been verified by a sanitized live packet. Name-only catalog entries remain explicitly marked as fallback identities.
- [ ] This is a conservative matching primitive, not proof of deployed-instance correlation. A sanitized live `Command.Triggered` sample and version-specific acceptance are still required before connecting it to runtime dispatch.
- [ ] Tests are committed but unexecuted; no GitHub Actions were used.


### December 23, 2026 — Verified command subscription planner
- [x] Add a pure subscription planner that preserves the user's existing subscription map and adds only `Command.Triggered` when at least one enabled, non-observe-only command profile exists.
- [x] Require the connected instance's validated `GetEvents` catalog to advertise the exact `Command.Triggered` category/event pair before planning the addition; missing/ambiguous catalog data fails closed.
- [x] Preserve existing event subscriptions and casing, avoid duplicate additions, and never enable generic event reactions as a side effect.
- [x] Keep redeem subscriptions out of the planner until a separate authoritative redeem schema is accepted.
- [ ] Planner is not connected to connection startup/reconnect or dynamic profile-save reconciliation. It does not issue Subscribe requests, and does not change saved user settings. Runtime wiring still requires validated catalog acquisition and acknowledgement handling.
- [ ] Tests are committed but unexecuted; no GitHub Actions were used.


### December 23, 2026 — Runtime command subscription reconciliation
- [x] Add a serialized `StreamerBotConnection.update_subscriptions()` operation using the existing correlated WebSocket request path; it validates requested events against the current session's `GetEvents` catalog and commits local active subscriptions only after an exact `Subscribe` acknowledgement.
- [x] After each successful capability discovery (including reconnect), the headless runtime reads the shared persisted command/redeem profile store and plans native command subscriptions from the saved base subscription settings.
- [x] Enabled, non-observe-only command profiles therefore request `Command.Triggered` on the existing connection; with no eligible profiles, the planner leaves the configured subscriptions unchanged. Redeem subscriptions remain excluded.
- [x] Add connection regression tests for exact acknowledgement, catalog rejection without sending, and failed acknowledgement without local state mutation.
- [ ] This reconciles on initial connection/reconnect and explicit capability refresh only. Profile save/delete does not yet trigger immediate reconciliation; no typed command event dispatch, inference or outbound response is connected. The base user subscription settings are not modified.
- [ ] Tests are committed but unexecuted in this environment; no GitHub Actions were used.


### December 23, 2026 — Native command event observation (no-output boundary)
- [x] Add a strict observer for normalized `Command.Triggered` events. It validates the documented payload, resolves the event's explicit `command` label against the validated `GetCommands` catalog, and maps only an unambiguous canonical profile.
- [x] Route `Command.Triggered` through this observer before generic event routing, so command events are not accidentally interpreted as unrelated generic event reactions.
- [x] Observer results expose only bounded correlation metadata (profile ID, enabled/mode, identity provenance and explicit unverified delivery identity); provider message/input text is not logged or retained by this observer.
- [x] Observer never queues work, generates RNG values, invokes inference, executes actions or sends output. It remains safe for diagnostics while delivery identity is unresolved.
- [ ] The provider's documented `Command.Triggered.id` has not been proven to be a unique delivery ID. Do not feed this event into `NativeDispatchService` or activate a response until an authoritative idempotency contract exists (or a documented alternative is implemented).
- [ ] Add live-instance sanitized event contract evidence, runtime integration tests and execute the focused test suite. No GitHub Actions were used.


### December 23, 2026 — Runtime import integrity repair
- [x] A fresh develop branch inspection found that headless_runtime.py imported command_redeem_observer and command_redeem_subscriptions, but both modules were absent from the branch (GitHub contents API returned 404). This made runtime import/startup unsafe despite earlier progress notes.
- [x] Restored both modules with narrow, fail-closed contracts: observer only validates/correlates and emits bounded metadata; subscription planner preserves configured subscriptions and adds only Command.Triggered when an enabled non-observe-only command profile exists and the validated event catalog advertises it.
- [ ] Add and run focused tests for both restored modules, verify exact GetEvents catalog shape against current protocol validation, and run a runtime import/smoke test before claiming the runtime path healthy.
- [ ] This repair does not enable command responses, resolve delivery identity, or retire the Python passthrough. No GitHub Actions were used.


### December 23, 2026 — GetEvents shape correction and focused regression coverage
- [x] Corrected the subscription planner to consume the actual validated GetEvents shape (`events` as a category-keyed object whose values are arrays of event-name strings or `{name: ...}` descriptors). The previous planner expected a flat list, so it would silently fail to add the command subscription for the protocol's real response.
- [x] Planner now preserves existing categories/events, rejects malformed configured subscription shapes, handles category/event casing, requires exactly one advertised Command.Triggered descriptor, and adds no subscription for disabled, observe-only or redeem-only profiles.
- [x] Added focused tests for observer metadata redaction, malformed/unavailable/ambiguous inputs, verified event catalog formats, subscription preservation, duplicate prevention and safe no-subscription cases.
- [ ] Tests are committed but not executed in this environment. Runtime import/smoke test and live Streamer.bot acknowledgement validation remain outstanding.
- [ ] No response dispatch is enabled; delivery identity remains unverified and the Python passthrough remains active. No GitHub Actions were used.


## Follow-on architecture — V1.5 platform independence

A separate `ROADMAP_V1.5.md` has been added on `develop`. V1.5 is the follow-on initiative to make Streamer.bot optional and introduce direct platform adapters, beginning with a native Twitch implementation. V1.4 remains responsible for completing and validating the native Commands & Redeems domain using Streamer.bot as its initial event/output provider. Do not treat this V1.5 planning document as evidence that direct platform connectivity exists, and do not remove or bypass the V1.4 provider while the native replacement is incomplete. V1.5 must reuse V1.4's validated profiles, permissions, cooldowns, RNG, dispatch and safety boundaries rather than creating a parallel command engine.


### December 23, 2026 — Profile-mutation subscription refresh
- [x] After a command/redeem profile save or delete commits successfully, the API now requests asynchronous capability refresh when the runtime is connected. The existing successful-discovery path then recalculates and acknowledges the Command.Triggered subscription from the latest persisted profiles.
- [x] The API reports whether reconciliation was requested; disconnected/stopped runtimes defer naturally to the existing startup/reconnect reconciliation path.
- [ ] This is a refresh request, not a synchronous subscription-acknowledgement guarantee. The runtime diagnostics/logs remain authoritative for whether the provider accepted the updated subscription.
- [ ] This does not connect command event dispatch, inference, RNG, permission resolution or outbound responses. Delivery identity remains unverified; the Python passthrough stays active.
- [ ] Focused tests and runtime integration tests remain unexecuted in this environment. No GitHub Actions were used.


### December 23, 2026 — Runtime observer integration regression coverage
- [x] Confirmed the live runtime event consumer invokes the metadata-only command observer for normalized `Command.Triggered` packets before generic event routing. Command events therefore cannot fall through into generic event reactions.
- [x] Added runtime integration regression tests for bounded metadata-only logging, no viewer-input leakage, command-event short-circuiting, and rejection of non-object payloads without generic fallback.
- [ ] These tests are committed but have not been executed in this environment. Runtime import/smoke validation and controlled Streamer.bot packet capture remain required.
- [ ] This confirms only safe observation/correlation, not command response dispatch. A verified provider delivery identity, exact deployed event/catalog mapping, and live acceptance are still blockers. The Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Close unverified command-name alias path
- [x] Aligned the typed command adapter with the conservative catalog/runtime observer contract: profile resolution now uses only an exact case-insensitive match on the documented `command` field.
- [x] Removed the unverified `name` alias as a fallback both for profile matching and the typed command context; added regression coverage proving a matching `name` alone cannot select a profile.
- [ ] This is a contract-hardening change, not live dispatch. A sanitized event from the deployed Streamer.bot version is still needed to verify field semantics and delivery identity. Tests remain unexecuted; no GitHub Actions were used.


### December 23, 2026 — Validate persisted RNG cache on retry
- [x] Hardened `EventRollStore` so a retry no longer trusts cached JSON values blindly. Cached keys must exactly match the profile's configured RNG sources; integer values must be true integers within inclusive bounds; decimal values must be finite, in-range and match configured precision.
- [x] Added regression tests for boolean-as-integer, out-of-range values, unexpected/missing RNG keys, malformed cached structures and invalid decimal precision.
- [ ] Tests remain unexecuted in this environment. This strengthens the retry cache but does not solve the missing provider delivery-ID contract or connect RNG generation to live dispatch. No GitHub Actions were used.


### December 23, 2026 — Multi-source RNG editor
- [x] Replaced the single-integer RNG control in Commands & Redeems with a repeatable editor for up to 16 named sources, supporting integer and decimal types, inclusive bounds and decimal precision.
- [x] Existing profiles now load all configured random sources into the editor and save the complete collection rather than silently discarding every source after the first.
- [x] Template references remain `{random.name}` and the server-side profile validator remains authoritative for names, ranges, precision and duplicate detection.
- [ ] Browser-level interaction tests and server regression tests remain unexecuted. Decimal formatting, validation feedback, and a full multi-source preview/save/reload cycle still need verification. Live event dispatch and RNG integration remain blocked on the verified provider delivery identity. No GitHub Actions were used.


### December 23, 2026 — RNG precision and editor validation hardening
- [x] Server-side profile validation now rejects decimal RNG bounds that cannot be represented exactly at the configured precision, preventing profiles that save successfully but fail only when generating a roll.
- [x] Added regression coverage for bounds/precision mismatch.
- [x] Browser editor now validates variable names, case-insensitive duplicates, finite/bounded ranges, integer whole-number bounds and decimal precision before save or preview; generated labels are programmatically associated with their inputs.
- [ ] Browser interaction and Python regression suites still need execution. Decimal-bound representability remains authoritatively checked by the server. No live dispatch or output path is enabled; provider delivery identity remains unresolved and the Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Validate template substitution values
- [x] Hardened the shared fixed-template renderer so context substitutions accept only bounded scalar values; non-finite numeric context values and structured objects/lists are rejected rather than stringified into public output.
- [x] Random-value substitutions now reject NaN, infinities and values outside the same absolute range enforced by the RNG profile schema, in addition to existing name/type checks.
- [x] Added regression tests for non-finite/unbounded random values and non-scalar/non-finite context values.
- [ ] Focused Python tests remain unexecuted in this environment. This is output validation hardening only; it does not connect command dispatch or remove the Python passthrough. Provider delivery identity remains unresolved. No GitHub Actions were used.


### December 23, 2026 — Authoritative RNG orchestration boundary
- [x] Extended `NativeDispatchService` with an explicitly injected persistent `EventRollStore`. After the eligibility gate accepts an event, the service creates the configured random values using the provider delivery ID and attaches them to the typed context before handing it to the response processor.
- [x] Caller-supplied `context.random_values` are discarded; unconfigured profiles receive an empty RNG context. Configured RNG profiles fail closed if persistent RNG storage is unavailable or generation/cache validation fails.
- [x] Added regression coverage for caller-value forgery, restart/retry reuse through the persistent roll store, and missing-store suppression.
- [ ] This connects RNG only inside the transport-independent service primitive; the service is still not wired to live Streamer.bot events, inference or outbound delivery. The provider delivery ID remains unverified, so no runtime caller may supply the generic command `id` as a substitute. Focused tests remain unexecuted; no GitHub Actions were used.


### December 23, 2026 — Fix command subscription profile-schema mismatch
- [x] A fresh cross-module audit found the subscription planner was checking the obsolete `reaction_mode` property, while the canonical validated `ProfileStore` schema persists `mode`. Consequently, enabled profiles saved by the dashboard could fail to activate the Command.Triggered subscription.
- [x] Updated the planner to use the canonical `mode` field and updated regression fixtures to match the real profile schema.
- [x] Added a regression test using a normalized persisted profile to prove an enabled `fixed_template` command profile requests the documented subscription.
- [ ] Focused tests and live Streamer.bot subscription acknowledgement still need execution/verification. This repairs subscription planning only; command response dispatch remains disabled and delivery identity remains unverified. Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Fail closed on unsupported subscription modes
- [x] Tightened native command subscription eligibility to the three supported response modes (`ai_prompt`, `fixed_template`, `built_in`). Missing or unknown mode values no longer trigger a provider subscription; `observe_only` remains unsubscribed.
- [x] Added regression cases for unknown and missing mode values in addition to the canonical persisted-profile test.
- [ ] Execute focused tests and verify provider subscription/unsubscription acknowledgement on a connected Streamer.bot instance. This remains subscription planning only; no native response dispatch or Python passthrough retirement. No GitHub Actions were used.


### December 23, 2026 — Subscription deactivation regression coverage
- [x] Added regression coverage proving disabled and observe-only command profiles do not request the native Command.Triggered subscription, while preserving the configured baseline subscriptions. This protects the profile-disable/delete reconciliation path from accidentally retaining a command subscription.
- [ ] Execute the focused test suite and verify that a live Streamer.bot Subscribe acknowledgement removes the event after the final eligible profile is disabled/deleted. No response dispatch is enabled; Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Transactional dispatch throttling
- [x] Replaced immediate throttle consumption in the native dispatch service with reservation/commit/release semantics. A pending reservation blocks concurrent events for the same profile (including zero-cooldown profiles) and counts against the rolling rate limit while processing is in flight. One in-flight reservation per profile keeps rollback unambiguous.
- [x] Successful handler completion commits cooldown and rate-limit accounting.
- [x] RNG-store absence, RNG generation failure and handler exceptions release the reservation, so failed processing does not permanently consume cooldown or burst capacity.
- [x] Kept the existing `evaluate()` API as a compatibility wrapper that reserves and immediately commits; the orchestration service uses the explicit transactional API.
- [x] Added regression coverage for concurrent reservation blocking, explicit commit, rollback, and service-level rollback after RNG or handler failure.
- [ ] Execute the focused test suites and add concurrency stress coverage before treating this primitive as validated. The service remains an isolated primitive and is not connected to live event dispatch or output delivery. Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Retry transient dispatch failures safely
- [x] Added an explicit queue dedupe-release operation for a provider delivery ID when processing fails transiently.
- [x] The orchestration service now releases dedupe state after RNG-store absence, RNG generation/cache failure, handler exception, reservation loss or an unexpected processor failure. A provider redelivery can therefore retry the same event ID instead of being permanently rejected as a duplicate.
- [x] Terminal eligibility outcomes (disabled profile, permission denial, cooldown/rate-limit suppression, malformed context) remain deduplicated and are not automatically retried.
- [x] Added service regression cases proving the same delivery ID can be retried after handler and RNG-store failures.
- [ ] Execute focused suites and add concurrent duplicate/retry stress tests. This remains an in-memory queue/service primitive; it is not durable across process restarts and is not connected to the live Streamer.bot dispatcher or output pipeline. Exactly-once delivery remains unproven. Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Protect in-flight IDs from dedupe eviction
- [x] Queue now tracks pending provider event IDs separately from the bounded historical dedupe cache. An ID remains protected while queued or being processed, even when the dedupe cache reaches its configured entry limit.
- [x] Dedupe pruning skips pending IDs and temporarily permits the cache to exceed its target only when every candidate is still pending; normal pruning resumes as work completes.
- [x] Explicit retry release refuses to remove an ID while its event is still pending, preventing a concurrent caller from enqueueing a second copy during processing.
- [x] Added regression coverage for pending-ID eviction protection and concurrent submissions of the same delivery ID (exactly one enqueue expected).
- [ ] Execute focused queue/service suites and add worker-level stress tests. This remains process-local deduplication; restart durability, provider identity scope, and exactly-once outbound delivery are not established. No live dispatch integration; Python passthrough remains active. No GitHub Actions were used.


### December 23, 2026 — Queue lifecycle regression follow-up
- [x] Corrected the older dedupe-eviction test to reflect the new invariant: pending IDs remain duplicates until their work completes; only completed historical IDs are eligible for bounded eviction.
- [x] Generic `run_one()` now releases the delivery ID after a handler exception, allowing a transient failure to be retried. Successful generic worker processing retains the ID in the historical dedupe cache.
- [x] Added regression coverage for same-ID retry after a generic worker failure.
- [ ] Execute queue and service tests in the project's local/container workflow; tests have not been run in this session. Multi-worker stress and process-restart durability remain outstanding. The service is still not wired into the live WebSocket dispatcher or outbound delivery; Python passthrough remains active. No GitHub Actions.


### December 23, 2026 — Empty worker polling behavior
- [x] Fixed `BoundedDispatchQueue.run_one()` so an empty non-blocking poll returns `False`, matching `process_one()` instead of leaking `queue.Empty` to a worker loop.
- [x] Added a regression test asserting empty polling is a normal idle condition and does not invoke the handler.
- [ ] Execute queue/service tests and stress concurrent consumers before runtime integration. The live Command.Triggered observer still deliberately stops before dispatch because a verified provider delivery/idempotency ID is not established; do not substitute the generic event `id`. Python passthrough remains active. No GitHub Actions.


### December 23, 2026 — Official provider identity contract review
- [x] Reviewed the official Streamer.bot WebSocket schemas for `Command.Triggered`, `Application.CommandAdded`, `Application.CommandUpdated` and the base event envelope; recorded the findings in `docs/V1.4_COMMAND_REDEEM_CONTRACT_INVENTORY.md`.
- [x] Confirmed that the root `Command.Triggered.data.id` has no documented delivery-ID uniqueness/idempotency guarantee; the nested `user.id` is viewer identity. Application command lifecycle `id` values identify command resources, not individual trigger deliveries.
- [x] Kept the live observer in no-output mode. No field, timestamp or locally generated fingerprint is being misrepresented as a provider delivery ID.
- [ ] Obtain a sanitized live command event from the deployed Streamer.bot version and authoritative confirmation of delivery identity/replay semantics. Until then, do not connect `NativeDispatchService` to public output.
- [ ] Continue with redeem schema verification independently; no redeem dispatch is authorized by this command-event finding. Queue/service tests remain unexecuted in this session, and no live dispatch or Python passthrough retirement has occurred. No GitHub Actions were used.


### December 23, 2026 — Prefer documented command resource identity
- [x] Followed up on the official Streamer.bot v0.2.7 changelog: Command ID and Name were added to WebSocket Command payloads. The root `Command.Triggered.data.id` is now used as command-resource identity and matched against `GetCommands[].id`.
- [x] Added regression tests proving provider command ID takes precedence over a contradictory label, and an unmatched supplied ID fails closed without label fallback.
- [x] Preserved exact unique command-label fallback only for older events that omit the root command ID.
- [x] Explicitly kept command resource ID separate from invocation/delivery identity. The documented `% msgId %` action variable is not part of the WebSocket Command.Triggered schema and is not assumed to be available.
- [ ] Execute focused tests and verify the deployed Streamer.bot version's live packet shape. A provider delivery/idempotency ID remains unverified, so the observer remains no-output and NativeDispatchService is not connected to public delivery. Python passthrough remains active. No GitHub Actions.

### December 23, 2026 — Repository terminology cleanup
- [x] Removed obsolete inference-provider branding from the active V1.4/V1.5 roadmaps and operator-facing setup instructions.
- [x] Renamed the backend image identity and aligned the test image expectation; deployment project identity is derived from the checkout directory to preserve existing Compose volume naming for the current checkout.
- [ ] Complete the tracked-file audit and operator validation of the renamed image/deployment path. The repository's immutable current URL still contains historical wording; changing that URL would require an explicit repository rename and is not included in this content cleanup.


### December 23, 2026 — Tracked-content terminology audit
- [x] Rechecked the latest V1.4/V1.5 roadmaps and the remaining large historical, runtime, backend and frontend files on `develop`; no retired-provider wording was found in the additional files inspected.
- [x] Ran repository-scoped GitHub code searches for the retired provider name, setting key and former image/project identifier; the search returned no matching tracked code results.
- [x] Confirmed the repository tree contains no file paths using the retired provider name.
- [ ] A byte-for-byte scan of every tracked blob and historical Git object has not been completed. GitHub code search and sampled file reads are not equivalent to a full local repository scan.
- [ ] The repository's own current URL/name is unchanged. Renaming it is a separate repository-level operation and is not included in this content cleanup.


### December 23, 2026 — Continued tracked-file scan
- [x] Expanded the direct `develop`-branch file-content audit to 74 of 219 text-like tracked blobs (the remaining tracked blob is a binary asset excluded from text scanning).
- [x] Found and removed obsolete repository/checkout wording and literal legacy volume names from `docs/DEVELOPMENT_TESTING_AND_VERIFICATION.md`; the guide now describes the retained volumes without exposing the retired branding.
- [ ] Continue scanning the remaining text-like tracked blobs, then validate deployment references and decide separately whether the repository's own name should change.


### December 23, 2026 — Continued tracked-file scan
- [x] Extended the direct content scan through 122 of 219 text-like tracked blobs.
- [x] Removed stale checkout paths from `test-results/environment.txt` and `test-results/summary.txt`; these are historical generated reports, not runtime configuration.
- [ ] Continue the remaining text-like files. Historical Git objects and the repository's own current name are outside this working-tree content pass.

### December 23, 2026 — Complete tracked text-file content scan
- [x] Completed direct content scanning of all 219 text-like tracked blobs on `develop` (the recursive tree was not truncated); no remaining matches for the retired provider branding, former service port, or old repository identifier were found in the final 97 files.
- [x] Replaced the final stale test-fixture port reference with a neutral local test port. The fixture still verifies that retired settings are ignored when loading old configuration.
- [x] The current tracked text-file content pass is complete. This does not scan historical Git objects, binary asset contents, external deployment copies, or GitHub's repository slug/URL.
- [ ] Run the project's local/container test suite and deployment validation; neither has been executed as part of this remote content audit. No GitHub Actions were used.
- [ ] Historical commit objects and the repository's own current name remain separate unresolved cleanup decisions; no history rewrite or repository rename has been performed.


### December 23, 2026 — Historical repository audit started
- [x] Reviewed the latest 300 first-parent commits reachable from `develop` through the GitHub commits API; the sampled commit subjects contain no retired-provider branding.
- [x] Confirmed the history is substantially larger than the current tracked-file set, so checking commit subjects is not a substitute for scanning historical trees/blobs.
- [ ] Historical blob/content audit remains incomplete. The remote GitHub connector does not provide a local object database or a complete packfile export, so a true all-object scan requires a local clone and scripted traversal of reachable Git objects.
- [ ] Continue with a local clone-based historical scan and run the project's documented local test/deployment checks. No GitHub Actions were used.


### December 23, 2026 — Extended historical commit-subject review
- [x] Extended the commit-subject review from the latest 300 to the latest 600 commits reachable from `develop`; no retired-provider branding, former service port, or old repository identifier appeared in the additional 300 subjects reviewed.
- [x] Reconfirmed the recursive `develop` tree is complete (`truncated: false`) and the test runner uses the isolated container path with networking disabled and source mounted read-only.
- [ ] The test runner has not been executed: the remote GitHub connector cannot inspect or run the user's local Docker image/host. The repository's documented local validation remains required.
- [ ] Historical file contents/blobs remain unscanned; commit subjects alone cannot establish that old content is absent. A full historical object scan still requires a local clone.


### December 23, 2026 — Historical metadata search
- [x] Queried GitHub's repository-scoped commit search for the retired product name, old service port, former class identifier and former repository identifier.
- [x] The old service port, class identifier and former repository identifier returned no matching commit subjects.
- [ ] The retired product name still appears in 20 historical commit subjects, including commits that introduced and later removed legacy files. These are immutable historical metadata, not current tracked-file content.
- [ ] Removing those historical subjects would require rewriting published Git history and force-updating branches/tags; this is intentionally not performed as part of routine cleanup.
- [ ] The repository slug itself also remains unchanged. A repository rename and any history rewrite require an explicit repository-level decision.
- [ ] Continue historical blob inspection where the GitHub API exposes individual commit trees/blobs; complete object-database verification and local test execution still require a local clone/checkout. No GitHub Actions were used.


### December 23, 2026 — Historical diff inspection
- [x] Extended the first-parent commit-subject review through pages 7–9 (commits 601–900); no matches for the retired product name, old service port, or former repository identifier appeared in those additional commits.
- [x] Inspected diffs for representative historical commits returned by the repository-scoped search. The remaining name-bearing history is associated with deleted legacy test/example/evaluation files and older documentation/roadmap edits; these are historical diffs, not files present in the current develop tree.
- [x] Confirmed the currently tracked-file audit and the historical-diff audit are distinct: a deleted file can still appear in its original commit diff even though it is absent from the current tree.
- [ ] Continue sampling the remaining historical matches and, where possible, inspect the exact old tree/blob objects. A complete reachable-object scan still requires a local clone.
- [ ] Local test-suite execution and deployment/volume validation remain outstanding. No GitHub Actions were used.


### December 23, 2026 — Historical commit diff review expanded
- [x] Inspected the next eight name-matching historical commits (search matches 9–16 of 20). They concern legacy GPU-selection tests, inference-specific settings, the retired model-evaluation harness, and historical documentation; these files/settings are not part of the current tracked-file scan.
- [x] Inspected the final four name-matching commits (matches 17–20), including the original application introduction. This confirms the retired terminology is embedded in the earliest application/configuration history and later legacy tooling/documentation commits.
- [x] Reviewed all 20 commits returned by the repository-scoped historical name search across the preceding and current passes. This is a review of matching commit diffs, not a scan of every historical tree/blob or every reachable Git object.
- [ ] Historical object completeness still requires a local clone and scripted traversal; no destructive history rewrite is authorized or performed.
- [ ] Run the local/container test suite and validate deployment/volume compatibility when a local checkout is available. No GitHub Actions were used.


### December 23, 2026 — Observer and subscription planner regression coverage
- [x] Added tests/test_command_redeem_observer.py for successful catalog correlation, privacy-safe result shape, disabled profiles, malformed inputs, unknown commands and ambiguous catalog entries.
- [x] Added tests/test_command_redeem_subscriptions.py for opt-in Command.Triggered planning, preserving existing subscriptions, no duplicate event insertion, observe-only/redeem suppression, malformed catalogs/settings and input immutability.
- [x] Kept the observer strictly no-output and the planner transport-independent; neither invents an invocation/delivery identifier or enables redeem subscriptions.
- [ ] Execute both focused test modules and the broader command/redeem regression batch using the documented local/container runner. These tests have been added but are not claimed as executed.
- [ ] Live packet verification and exactly-once delivery identity remain blockers for public command responses; redeem event/reward discovery remains a separate blocker. No GitHub Actions.


### December 23, 2026 — Dispatch foundation and acceptance boundary recheck
- [x] Re-read the current profile/domain implementation, persistent event-roll store, bounded queue, eligibility gate, native dispatch service and their focused regression modules on `develop`.
- [x] Confirmed the service attaches authoritative server-generated RNG values, ignores caller-supplied values, reuses persisted rolls for the same profile/event identity, and releases throttle reservations on transient processing failures.
- [x] Confirmed queue tests cover bounded non-blocking enqueue, required provider delivery identity, concurrent duplicate suppression, pending-ID retention, immutable envelope snapshots and retry release. Service tests cover disabled/observe-only/permission gates, invalid and oversized contexts, duplicate deliveries, transient failures, RNG persistence and cooldown rollback.
- [ ] These tests have not been executed in this remote session; no passing result is implied. Run the focused profile/queue/runtime/service test batch through the documented local runner before wiring any handler to public output.
- [ ] The provider delivery ID must be verified and provider-scoped before a live adapter can submit events. Command observation remains no-output; redeem schema/discovery and live acceptance remain blocked. UI, migration and passthrough retirement are not complete. No GitHub Actions were used.


### December 23, 2026 — Profile mutation subscription refresh coverage
- [x] Verified that profile save and delete request capability refresh when the runtime is connected; the discovery worker re-reads persisted profiles and reconciles the command subscription against the current validated event catalog.
- [x] Verified the disconnected/stopped path is deferred to the next connection rather than reporting an immediate refresh.
- [x] Added webapp regression tests for connected, disconnected and absent runtime cases.
- [ ] Execute the new webapp tests together with the command/redeem regression batch. They have not been run in this remote session; no passing result is implied.
- [ ] The refresh request is asynchronous: API acknowledgement means refresh was requested, not that the provider Subscribe acknowledgement has completed. Live packet identity, public dispatch, redeem support and controlled acceptance remain open. No GitHub Actions were used.


### December 23, 2026 — Local profile deletion in Commands & Redeems
- [x] Added an explicit Delete local profile control for saved command/redeem profiles. It is hidden for unsaved drafts and becomes available immediately after a successful first save.
- [x] Deletion requires confirmation, submits the current profile revision to the authenticated delete API, handles conflict/failure without discarding the editor state, and removes only the local profile; it does not delete or mutate the provider command/reward.
- [x] On successful deletion, the editor closes and the discovery list is refreshed from the updated local profile state.
- [x] Added static UI contract regression tests for the delete action, confirmation, revision guard and unsaved-draft behavior.
- [ ] Execute the focused webapp tests and browser-level interaction checks. These changes have not been run in the local/container test environment during this remote session.
- [ ] Provider delivery identity, public dispatch, redeem event contract, bounded diagnostics/history, migration acceptance and live verification remain open. No GitHub Actions were used.


### Platform-independence handoff — 2026-12-23

- [x] V1.5 now has an initial provider-neutral contract module and focused contract tests, tracked in `ROADMAP_V1.5.md`.
- [ ] This does not complete V1.4 or authorize retiring its current Streamer.bot-backed path. V1.4 test execution, validated command/redeem event contracts, live delivery identity and controlled acceptance remain release gates.


### V1.5 handoff update — runtime adapter integration

- [x] The existing runtime now routes provider callbacks through the compatibility adapter and retains the bounded queue and existing event-processing behavior.
- [ ] This is not a V1.4 acceptance milestone and does not change the open V1.4 test, verified delivery identity, redeem contract or controlled live-instance gates. See `ROADMAP_V1.5.md` for the integration details.
