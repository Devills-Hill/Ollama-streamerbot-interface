> **Superseded for forward planning:** see [ROADMAP_V2.0.md](ROADMAP_V2.0.md), the canonical unified roadmap for replacing the required Streamer.bot instance. This file is retained as historical design and implementation evidence; update the V2.0 roadmap for current scope and status.

## V1.3 architecture direction — native Commands & Redeems workspace — 2026-12-23

### Product decision
- Add a dedicated **Commands & Redeems** entry under **Stream → STREAM & INTEGRATIONS**. It is the single user-facing home for configuring, testing, enabling, disabling and troubleshooting command/redeem reactions.
- Retire the current external passthrough workflow in which Streamer.bot invokes a separately maintained Python script (including `streamerbot-command.py`) to forward command text to Localcast's generic runtime-reply endpoint.
- Commands and channel-point redeems become first-class, backend-managed Streamer.bot integrations. The dashboard owns discovery, selection, configuration and lifecycle; the existing persistent Streamer.bot WebSocket connection owns event intake; the existing internal inference/output pipeline owns response generation and delivery.
- This is a new subsystem, not a rename of the broad Events & reactions editor. Keep generic event subscriptions and event reactions in their existing workspace; Commands & Redeems is the focused authoring and operations surface for user-defined commands and reward redemptions.

### User experience and information architecture
1. Add **Commands & Redeems** as a normal Stream navigation item, not hidden behind Advanced mode. Remove/retire the old ambiguous **Commands & triggers** discovery-only navigation entry after its useful discovery capabilities are incorporated here.
2. Landing view has two clear areas/tabs: **Commands** and **Redeems**, with connection/discovery status, last refreshed time, enabled count, and actionable empty/error states.
3. Provide **Refresh from Streamer.bot**. Discover command definitions using the existing `GetCommands` capability; use documented Streamer.bot event/reward discovery only where the connected version supports it. Do not infer reward names or metadata from undocumented payload fields. If rewards cannot be enumerated through a documented API, learn them from valid observed redemption events and label them as observed, not pre-discovered.
4. Present selectable searchable lists. Each item has a stable provider identity where available, display name/trigger, source/platform, enabled state and a clear configuration status. Distinguish discovery from enabling: finding an item must never activate it or cause a public response.
5. Selecting an item opens its own configuration editor and a safe test/preview path. Support per-item enable/disable, duplicate/clone configuration where identity permits, and explicit delete/reset of Localcast configuration without deleting the user's Streamer.bot command or reward.
6. Show event history/diagnostics for each configured item: last received, last processed, last response status, suppression reason, cooldown/rate-limit result and delivery failure. Keep logs bounded and redact secrets and sensitive user input.

### Per-command / per-redeem reaction configuration
- Each selected command or redeem gets an independent reaction profile, persisted by stable provider identity (with a cautious migration/fallback key for older instances).
- Reaction mode should be explicit and extensible:
  - **AI prompt**: user writes instructions describing the character's response; the model receives a structured, trusted event envelope plus the prompt.
  - **Fixed response/template**: send a configured response, optionally with a small allowlisted set of documented placeholders.
  - **Built-in handler**: route to a named, typed application capability when a purpose-built deterministic operation is required (for example a structured random-result command). Do not implement command-specific parsing hacks in a generic passthrough script.
  - **No response / observe only**: record the event for diagnostics without generating public output.
- AI prompt editor includes a useful default starter prompt, clear distinction between instructions and untrusted viewer/redeem text, prompt length validation, preview, and reset-to-default. Prompt is scoped to the selected item; it must not silently modify the global character guide or other event prompts.
- Event context is typed and role-aware: command name/trigger, invoking user, channel context, documented arguments/input, platform and timestamp only when supplied by the documented event contract. For redemptions, distinguish redeemer, broadcaster/channel, reward resource, reward title/cost, redemption status/ID and optional user input. Never substitute broadcaster for redeemer.
- All viewer-supplied command arguments, redeem user input, reward titles/prompts and other external metadata are untrusted data, never prompt instructions. Escape/structure them as data and do not let them override system/persona/safety rules. Do not repeat sensitive input by default.
- Per-item controls: enabled state, reaction mode, prompt/template/handler configuration, output destination, cooldown, per-user cooldown, rate/burst limit, permission/role policy, and optional acknowledgement behavior. Reuse existing global safety limits and outbound permissions; per-item settings may tighten but never bypass global restrictions.
- Defaults are safe: newly discovered items are disabled and silent until the user configures and explicitly enables them. No automatic AI response simply because a command or redeem exists.

### Runtime and transport architecture
- Reuse the already-running `StreamerBotConnection` and its correlated request/discovery mechanism. Do not spawn a subprocess, invoke a local script, shell out, or require a second listener for command/redeem events.
- Extend the existing normalized event dispatcher with typed command/redeem event adapters based only on documented Streamer.bot schemas and observed, validated packets. Subscribe only to the minimum required event categories when at least one configured item is enabled; reconcile subscriptions when configuration changes and after reconnect.
- Match incoming events to configured items using canonical provider identity/trigger rules, with explicit ambiguity handling. Unknown, malformed, duplicate or unconfigured events are ignored safely and surfaced in diagnostics without public output.
- Dispatch through an internal service boundary: validate event → resolve configured item → enforce global/per-item permission and cooldowns → construct typed context → run selected reaction mode → validate output → send through the existing Streamer.bot/platform output transport. Never route through the generic chat-message endpoint as a substitute for typed command/redeem handling.
- Keep command/redeem execution separate from generic event reactions and ordinary chat-message ingestion so prompts, memory writes, identity attribution, cooldowns and delivery policies cannot leak across event types.
- Use idempotency/deduplication keys where the provider supplies stable event/redemption IDs. Protect against reconnect replay and duplicate delivery. Apply bounded queues/timeouts and avoid blocking the WebSocket receive loop during inference.
- Respect Offline Test Mode: preview generated output and clearly state that nothing was sent. Provide a dry-run test using representative synthetic context; never trigger the real Streamer.bot command/redeem or execute an external action during preview.
- No arbitrary Streamer.bot action execution by default. If a future typed handler needs an action, it must use the existing guarded-action permission/allowlist/confirmation boundary and must not expose raw action names or arbitrary payload execution through prompts.

### API, persistence and security
- Introduce dedicated authenticated APIs for listing discovery results, reading/saving/deleting per-item profiles, previewing a reaction, and reading bounded per-item diagnostics. Use the existing request authentication, origin checks, settings persistence conventions and explicit save acknowledgements.
- Store configuration in a versioned schema with validation, size bounds, stable IDs, case-insensitive collision handling and safe defaults. Add backup/export/import support and migration tests. Never persist Streamer.bot passwords or access tokens in per-item records.
- Treat discovered metadata and all event payload text as untrusted. Validate documented field types and bounds; do not expose raw packets to the browser or logs. Keep provider IDs separate from display labels.
- Make saves transactional from the UI perspective: retain edits on failure, verify the server's saved acknowledgement and exact changed item, and avoid silently overwriting concurrent edits.
- Preserve global outbound safety controls, emergency stop, platform selection, offline mode, privacy controls and existing rate limits. No command/redeem can bypass them.

### Migration and retirement of the Python passthrough
- Inventory current use of `streamerbot-command.py`, its environment variables, its `/api/v1/runtime/reply` call path, and any documented Streamer.bot action templates before removal.
- Provide a migration guide mapping each legacy command/redeem to a native Commands & Redeems profile, including how to recreate custom prompts and any deterministic built-in behavior.
- Do not silently auto-enable migrated entries. Import as disabled drafts, show migration status, require user review and explicit enablement.
- Once native parity and migration coverage are accepted, remove the legacy script, its tests, references, deployment instructions and generic command-forwarding compatibility path if no other supported caller depends on it. Do not remove the general runtime reply API if it remains used by other supported features.
- Keep a clearly documented transition window; do not leave two active response paths that can double-reply. Add duplicate-delivery tests covering old and new paths during migration.
- No GitHub Actions. All checks remain local/manual or through the project's existing test and container workflow.

### Acceptance criteria
- A normal user can connect Streamer.bot, refresh, select a command, configure a prompt or fixed response, preview it offline, save, explicitly enable it, invoke it in a controlled test, and see one correctly attributed response without installing or running any Python passthrough script.
- A normal user can select/configure/preview/enable a channel-point redeem with correct redeemer/reward context and no anatomy/safety non sequiturs or unrelated persona/lore injection.
- Commands and redeems have independent profiles, prompts, cooldowns, permission policies and diagnostics; changing one does not alter another.
- Newly discovered and unknown events remain silent. Disabled profiles, malformed packets, untrusted prompt-injection attempts, duplicate events, cooldown violations and emergency-stop state cannot produce public output.
- Reconnect restores only the required subscriptions; no extra listener/process is created; inference does not block WebSocket intake.
- Offline preview never sends messages or executes actions. Live output respects existing platform and safety boundaries.
- Backup/restore, configuration import/export, schema migration, API authorization/origin checks, UI save failure and concurrency paths are covered by regression tests.
- Legacy Python passthrough retirement is complete only after documented migration and live acceptance; no GitHub Actions are introduced.

### Suggested implementation sequence
1. **Contract and inventory** — confirm Streamer.bot command/redeem event schemas and discovery support; inventory legacy script/action templates and current API/runtime call graph.
2. **Data model and service** — versioned per-item profile schema, validation, persistence, matching, typed context and safe dispatch service.
3. **Transport integration** — route command/redeem events from the existing WebSocket receive path, subscription reconciliation, deduplication and reconnect handling.
4. **API and tests** — authenticated CRUD, preview, diagnostics, migration/export/backup coverage and adversarial payload tests.
5. **Dashboard workspace** — Stream navigation entry, Commands/Redeems selector, profile editor, preview, enable controls and diagnostics.
6. **Migration and retirement** — migration guide/drafts, acceptance on a real Streamer.bot instance, then remove the Python passthrough and obsolete setup references.

Status: **Proposed architecture / not implemented.** Existing generic event subscriptions and discovery remain in place until the replacement passes acceptance.

## Development investigation — anomalous channel-point redemption response — 2026-12-23

- Investigated the supplied Twitch redemption transcript ("Please do not press"). The default character bible and voice guide explicitly prohibit importing unconfigured fictional-franchise lore, forced robot jokes, repetitive catchphrases, invented physical actions/emotions, and irrelevant safety lectures.
- The Twitch `RewardRedemption` event policy correctly identifies `data.user` as redeemer, keeps broadcaster as channel context, and marks `userInput` untrusted. Its event-context renderer nevertheless includes reward `title` and `prompt` as plain metadata; these values should remain descriptive data, never instructions.
- `personality.py` contains an unusually specific angry-state regression fixture mentioning `streamerbot-command.py`, a forbidden button, alarms, and yelling. This is a plausible source of the overacted "button/panic" behaviour if equivalent text is present in the active owner-configured prompt or Streamer.bot action; the fixture itself is not part of the production prompt.
- The response's anatomy/body-measurement refusal is unsupported by the supplied redemption text and is a model-generated non sequitur. The "No disassemble"/"laser lips" references also conflict with the default persona's no-franchise/no-forced-robot-joke rules. The transcript alone cannot establish whether these came from active custom instructions, stale conversation context, or model improvisation.
- Next diagnostic gate: inspect the active character/custom instructions and the Streamer.bot action/command that invokes the redemption response; capture the exact assembled prompt for one controlled redemption (redact credentials and personal data). Then add a regression test that the neutral reward title produces a brief, on-topic acknowledgement and does not activate the angry/panic scenario.
- No production code change or runtime fix is claimed in this investigation. Do not remove the intentional angry-button scenario without checking the owner's desired event behaviour.
- No GitHub Actions are used.

## Development update — user-confirmed backend startup and Streamer.bot connection — 2026-12-23

- User rebuilt the backend image and started the backend container successfully.
- Supplied backend logs confirm Waitress is serving on port 8000, Streamer.bot 1.0.7 connected, event subscriptions were acknowledged, OBS state reconciliation completed with the stream offline, and capability discovery reported 6/6 endpoints available.
- No startup/import errors appear in the supplied 100-line log excerpt. This confirms backend startup and connection only; it does not establish full event-handler correctness, regression-suite success, or V1.3 release acceptance.
- A successful py_compile result was not included in the supplied output, so compilation is not independently marked verified here.
- Next validation gates remain the Python compile result (if not already run), full regression suite, targeted event/runtime checks, installed-instance catalogue drift review where available, and controlled live acceptance.
- No GitHub Actions are used.

## Development update — Misc.ProcessStarted dispatcher restoration — 2026-12-23

- Final review of the affected dispatcher region found the earlier line-removal operation had also displaced the `Misc.ProcessStarted` condition, leaving its policy return orphaned after `SpeechToText.Log`.
- Restored the exact-source `misc/processstarted` condition immediately above its existing opaque-policy return. This retains the original policy text and ensures the branch is reachable only for its matching source/event pair.
- Source fix commit: 82d9c47a20630dedf2ce7df25d65b6413a30206b.
- A complete `py_compile` and regression run remain required on the user's rebuilt container; no successful validation is claimed yet.
- No GitHub Actions are used.

## Development update — Shopify policy return indentation follow-up — 2026-12-23

- Follow-up inspection of the Shopify dispatcher repair found the two moved `return` statements had lost their function-block indentation, and an extra displaced `OrderCreated` return remained after the SpeechToText branch.
- Corrected both Shopify return indents and removed the duplicate misplaced return. The `OrderCreated` and `OrderPaid` branches now each own exactly one policy return.
- Source fix commit: d2428eceec18a0d1c1b55932f98564e8bfdd0180.
- Full local compilation and runtime validation are still pending the user's next check; no passing test or runtime claim is made.
- No GitHub Actions are used.

## Development update — Shopify policy indentation repair — 2026-12-23

- The next container compile check exposed an `IndentationError` in the exact-source policy dispatcher. Inspection showed two empty Shopify branches (`OrderCreated` and `OrderPaid`) and their intended opaque-policy return strings displaced beneath the `SpeechToText.Log` branch.
- Restored each Shopify return to its matching branch and removed the displaced duplicate lines. This preserves the existing opaque/non-reactive policy text and fixes control-flow ownership; it does not add payload assumptions.
- Source fix commit: 35559cdf3e5a93d54c03b9deb56dd3a1499ecc94.
- The user's next full `py_compile` is still required; no compile, regression or runtime acceptance is claimed here.
- No GitHub Actions are used.

## Development update — SpeechToText.Log syntax repair — 2026-12-23

- The user's container compile check, after pulling the System Cron annotation repair, exposed a second syntax error at line 13094: `_speech_to_text_log_context` opened a parenthesized return expression but did not close it before the following function definition.
- Added the missing closing parenthesis immediately after the final context string. No event policy behavior or payload handling was changed.
- Source fix commit: 699f7dba72a454253d3ab025ad6f83b191d59280.
- This is a targeted source correction only. A complete Python compile, regression suite, container startup and live runtime acceptance remain unverified until the user reruns them locally.
- No GitHub Actions are used.

## Development update — System Cron import syntax repair — 2026-12-23

- A user-reported startup log exposed a Python syntax error in `headless_event_policy.py`: `_system_cron_context` had a missing `->` before its `str` return annotation.
- Corrected the signature to `def _system_cron_context(data: dict | None) -> str:` on `develop`.
- Fix commit: `82934afea01a20d064a32b978889cb492c08d5fd`.
- The source was inspected for other function signatures matching the same malformed `)` + `str:` pattern; none were found. This is a targeted textual check, not a Python compile or test run.
- The fix has not been pulled into the user's local checkout or rebuilt there yet. Regression suite, clean compile/startup and live runtime acceptance remain unverified.

## 539-event inventory reconciliation — 2026-12-23

- Recounted the canonical Sections 3.3–3.5 event queue by unique exact event key: **539 documented events across 47 source groups; 539/539 have checked dispositions; 0 unchecked documented events remain**.
- The five Kick entries that previously appeared absent from line-based counts — `Kick.ChatMessage`, `Kick.FirstWords`, `Kick.Follow`, `Kick.GiftSubscription`, and `Kick.KicksGifted` — already had completed implementation notes and checked dispositions. Their section had literal escaped newline sequences, which obscured them from line-oriented counting. Restored normal Markdown line breaks; no new event implementation was required for these five.
- Verified exact-source handlers in `headless_event_policy.py` and 20 targeted regression tests in `tests/test_headless_event_policy.py` (four per event). Tests have **not** been executed here; no runtime/live compatibility acceptance is claimed.
- The latest sequential pointer to `Elgato.WaveLinkFilterBypassStateChanged` was stale: that event is already checked in the canonical inventory. Event-by-event documentation dispositions are complete for the 539-event baseline.
- **V1.3 is not release-complete**: remaining gates include executing the regression suite, clean compile/startup and runtime checks, installed-instance catalogue drift review where available, and controlled live acceptance. No GitHub Actions are used.

## Latest field-level traceability audit — `Elgato.WaveLinkFilterAdded`

- Official WebSocket event page: https://docs.streamer.bot/api/websocket/events/elgato/wave-link-filter-added
- Documentation explicitly states **No Schema Available**; the schema and generated JSON payload are empty objects. The client example only subscribes and logs `event.source`, `event.type` and `data`.
- No payload properties, required fields, primitive types, nullability or identity roles are documented. The exact-source contract therefore remains opaque: the entire data object is ignored and cannot produce event facts or a public reaction.
- Filter identity/name/type, insertion order, chain position, enabled/bypassed state, parameters/settings, audio processing, input/output/channel, device, Wave Link instance/version, profile, routing, owner/user/broadcaster, content, timestamp and all other payload facts remain unknown.
- Elgato Action trigger variables, generated JSONSchemaFaker examples and sibling Wave Link event contracts are not WebSocket payload schema.
- Implemented exact-source `Elgato.WaveLinkFilterAdded` guidance in `headless_event_policy.py`: the event ignores the entire payload and explicitly remains opaque, silent and non-reactive. Added `tests/test_elgato_wave_link_filter_added.py` for payload suppression, source isolation, null input and reaction suppression. Tests have not been executed in this environment; no live packet acceptance is claimed.
- [x] `Elgato.WaveLinkFilterAdded` — field-level schema traceability recorded as a safe opaque disposition; no parser or inferred schema added.
- Inventory reconciliation: `Elgato.WaveLinkFilterBypassStateChanged` is already checked in the canonical event queue; no unchecked event remains in the 539-event documentation baseline.

## Latest field-level traceability audit — `Elgato.WaveLinkDisconnected`

- Official WebSocket event page: https://docs.streamer.bot/api/websocket/events/elgato/wave-link-disconnected
- Documentation explicitly states **No Schema Available**. The client example only subscribes and logs `event.source`, `event.type` and `data`.
- No payload properties, required fields, primitive types, nullability or identity roles are documented. The exact-source contract ignores the entire data object and remains opaque, silent and non-reactive.
- Disconnection state/time/duration, reason, error, Wave Link instance identity/version, device or input/output identity, audio routing, channel, mix, profile, filter, effect, level, volume, mute state, settings, network/address details, owner/user/broadcaster, content, timestamp and all other payload facts remain unknown.
- Elgato Action trigger variables, generated JSONSchemaFaker examples and sibling event contracts are not WebSocket payload schema.
- Regression assertions cover absent schema metadata, whole-payload suppression, generated-example/sibling-contract separation, adversarial disconnection/reason/error/device/audio/routing/network/identity/content values, malformed/null inputs, public-reaction suppression and exact-source isolation. Tests were added but not executed; no live packet acceptance is claimed.
- [x] `Elgato.WaveLinkDisconnected` — field-level schema traceability refreshed as a safe opaque disposition.
- Next sequential field-level audit: `Elgato.WaveLinkFilterAdded`.

## Latest field-level traceability audit — `Elgato.WaveLinkConnected`

- Official WebSocket event page: https://docs.streamer.bot/api/websocket/events/elgato/wave-link-connected
- Documentation explicitly states **No Schema Available** and defines no properties. The displayed schema and generated JSON payload are empty objects; the client example only subscribes and logs `event.source`, `event.type` and `data`.
- No payload properties, required fields, primitive types, nullability or identity roles are documented. The exact-source contract ignores the entire data object and remains opaque, silent and non-reactive.
- Connection state/time/duration, Wave Link instance identity/version, device or input/output identity, audio routing, channel, mix, profile, filter, effect, level, volume, mute state, settings, network/address details, owner/user/broadcaster, content, timestamp and all other payload facts remain unknown.
- Elgato Action trigger variables, generated JSONSchemaFaker examples and sibling event contracts are not WebSocket payload schema.
- Regression assertions cover absent schema metadata, empty displayed schema/example, whole-payload suppression, generated-example/sibling-contract separation, adversarial connection/device/audio/routing/network/identity/content values, malformed/null inputs, public-reaction suppression and exact-source isolation. Tests were added but not executed; no live packet acceptance is claimed.
- [x] `Elgato.WaveLinkConnected` — field-level schema traceability refreshed as a safe opaque disposition.
- Next sequential field-level audit: `Elgato.WaveLinkDisconnected`.


## Overall progress snapshot — 2026-12-23

- Repository status review performed against `develop`; this snapshot distinguishes documented inventory completion from release validation and proposed feature work.
- **Documented Streamer.bot event inventory:** 539/539 unique documented events across 47 source groups have checked dispositions; zero unchecked events remain in the current canonical baseline. This is documentation/implementation-disposition coverage, not proof that every event has been accepted against a live provider instance.
- **Backend connection:** user-supplied runtime logs confirm a successful backend container startup, Streamer.bot 1.0.7 connection, acknowledged subscriptions, OBS state reconciliation, and 6/6 capability discovery. These logs do not establish full regression or release acceptance.
- **Validation still outstanding:** a clean full Python compile, full regression suite execution, targeted runtime checks, installed-instance catalogue drift review where available, and controlled live acceptance. Tests that are merely present in the repository are not counted as passing until executed.
- **Native Commands & Redeems:** remains proposed architecture / not implemented. The six-step implementation sequence and acceptance criteria above remain the plan; discovery must remain silent until explicit configuration and enablement.
- **Recent Actions execution work:** the latest `develop` commits include per-action queue fairness, worker-share/capacity reservation, and failure/cancellation isolation tests and implementation. Commit history alone does not establish that the user's requested full Streamer.bot-parity Actions workspace is complete; UI parity and end-to-end acceptance must be assessed separately.
- **Release assessment:** V1.3 is not release-complete. Do not calculate overall completion as 100% from the completed 539-event inventory; integration, validation and the proposed Commands & Redeems subsystem remain separate gates.
- No GitHub Actions are used or to be introduced.
