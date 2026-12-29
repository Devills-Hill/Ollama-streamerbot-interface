### P1 Native Twitch chat reply authorization fail-closed handling — December 29, 2026

- Audited the reply-generation path from mention detection through Ollama generation and native Twitch delivery.
- The initial post-inference Offline Test Mode check previously allowed a settings-provider exception or malformed settings object to escape the reply path. It now records an authorization-blocked delivery diagnostic, records the failed delivery, and suppresses the outbound message.
- Corrected stale-session exits in the reply method to return an empty string consistently rather than an implicit null value.
- Tests have not been executed in this remote GitHub editing session.

### P1 Native Twitch subscriber record validation — December 29, 2026

- Centralized subscriber identity validation before exposing records to action variables, including numeric user IDs, valid logins, safe bounded display names, supported subscription tiers and exact boolean gift flags.
- Bounded reported subscriber totals to a plausible non-negative range and ensured totals cannot be lower than the returned page size.
- Added focused regression coverage for malformed identities, control characters, surrogate code points and integer lookalikes.
- Tests have not been executed in this remote GitHub editing session.

### P1 Native Action pinned-chat result validation — December 29, 2026

- Tightened the pinned-chat lookup contract: its `found` field must be an actual JSON boolean. Python integers `0` and `1` no longer pass through equality with `False` and `True`.
- Added focused regression coverage for booleans, integer lookalikes, strings and malformed result objects.
- Tests have not been executed in this remote GitHub editing session.

### P1 Native Action delivery identity verification — December 29, 2026

- Centralized success validation for native Twitch action side effects. All 15 delivery-result boundaries now require a concrete `DeliveryResult` with both provider and platform equal to Twitch, plus a confirmed `sent` status.
- Foreign-provider/platform responses and malformed results can no longer be reported as successful native actions.
- Added focused regression coverage for valid, foreign-provider, wrong-platform, unknown-status and malformed results. Tests have not been executed in this remote GitHub editing session.

### P1 Native Actions capability inventory correction — December 29, 2026

- Found a false-negative in the executor capability contract: the editor classified every advertised type absent from `SubActionExecutorRegistry` as unsupported, but the action engine interprets structured control-flow types directly and intentionally does not register them as callables.
- This caused valid `group`, `condition`, `logic.switch`, `logic.case`, `logic.default`, `logic.while`, `logic.break`, `logic.loop-break`, `logic.loop-continue`, `flow.stop`, and `comment` steps to be reported as non-executable even though `ActionExecutionEngine` has native handlers for them.
- Corrected `NativeActionService.executor_capabilities()` to report the separate `engine_native_types` inventory and the union `executable_types`; `unsupported_types` and `unsupported_count` are now calculated against the union of registered executors and engine-native operations. `registered_types` remains an accurate report of the callable registry rather than being relabeled.
- Updated the dashboard editor to classify sub-actions using `executable_types`, not only `registered_types`. The editor now also distinguishes an unavailable runtime from a live runtime with unsupported operations, avoiding false warnings while the runtime is offline; the offline API response retains the complete capability response shape.
- Extended `tests/test_action_service.py` to assert the complete engine-native set, executable union, unsupported set arithmetic and count. Added dashboard UI contract coverage for the new capability field, offline behavior, API fallback shape and cache-busted app asset reference.
- Code and regression test changes are committed to `develop`. They have not been executed: the current environment cannot resolve GitHub for a local checkout, and no CI run was associated with the preceding documentation commit. Do not mark the regression or browser editor as verified until the repository test runner and UI workflow are actually run.

### P0 V2.0 critical-path source audit continuation — December 29, 2026

- Re-read the current native-only runtime path and checked the relevant Twitch protocol requirements against the official Twitch developer documentation.
- Implementation map from the current source:
  - EventSub WebSocket protocol, subscription reconciliation, notification validation, reconnect/session fencing and delivery retry state: `twitch_eventsub.py`.
  - Native Twitch provider lifecycle, broadcaster/account ownership, normalized callback admission, durable redemption-delivery recovery and Helix chat sender composition: `twitch_provider_adapter.py`.
  - Runtime startup/rollback, bounded event queue and FIFO overflow, runtime-generation fencing, event routing, addressed-chat inference/reply workers, outbound safety gates and Native Action trigger dispatch: `headless_runtime.py`.
  - Bot OAuth transactions, token validation/refresh and chat scope enforcement: `twitch_user_oauth.py`; chat send contract and ambiguous-delivery handling: `twitch_chat_sender.py`.
  - Commands/Redeems normalized account validation, canonical command identity, broadcaster-scoped redemption identity, durable dedupe, bounded dispatch queue and worker lifecycle: `command_redeem_service.py`, `command_redeem_queue.py`, `command_redeem_dedupe.py`, and `command_redeem_runtime.py`.
  - Native Action definition/execution/trigger/capability implementation: `action_definitions.py`, `action_execution.py`, `action_service.py`, `action_trigger_router.py`, and the capability API in `webapp.py`; dashboard implementation is under `web/`.
  - Container source inclusion and runtime packaging: `Dockerfile`; operator setup and supported native-Twitch architecture: `README.md` and the deployment scripts.
- Source review confirmed the implemented chat subscription contract (`channel.chat.message` v1 with broadcaster and bot IDs), the bot-user `user:read:chat` / `user:write:chat` grant, and the Helix `POST /helix/chat/messages` sender identity/body contract against Twitch's current documentation:
  - https://dev.twitch.tv/docs/eventsub/reference/chat/
  - https://dev.twitch.tv/docs/api/reference/chat/
  - https://dev.twitch.tv/docs/chat/authenticating/
- The inspected runtime preserves bounded FIFO admission, rejects stale connection generations, suppresses the bot's own chat echoes, and separates command/redeem dispatch from addressed-chat inference. Reward execution is keyed by broadcaster plus redemption ID, not the EventSub transport delivery ID. Ambiguous outbound send outcomes are not automatically retried.
- This is a source/documentation audit only. No local checkout or executable project test environment was available in this pass; no tests, browser workflows, Docker build, installation, or live Twitch account/message were exercised. Do not treat this entry as runtime acceptance or completion of the definition of done. Continue with executable regression suites and live acceptance on the operator's configured server.

### P0 Native Twitch EventSub inventory continuity
- The Connections page now caches the last successfully received individual subscription inventory and keeps those event rows visible during temporary runtime snapshot gaps or reconnects. Cached rows are explicitly marked stale and retry controls remain unavailable until a live connected session returns.
- When no prior inventory exists, the page explains that live subscription details have not yet arrived instead of implying the event catalogue was removed.
- UI source updated; browser/runtime verification has not yet been executed.

### Native Actions editor capability feedback — December 29, 2026
- The workflow editor now retrieves the runtime executor capability inventory and labels each unregistered sub-action inline. The warning clarifies that the definition can be saved but execution will stop at that step.
- Capability lookup is asynchronous and cached for the editor session; unavailable capability data does not block editing.
- UI implementation committed; browser/runtime tests have not been executed in this environment.

### P1 Native Action executor capability visibility — December 29, 2026
- Added a runtime capability inventory separating the sub-action types accepted by the persisted definition/editor schema from the types registered with executable native handlers.
- Added authenticated `GET /api/v1/actions/capabilities`; clients can now show unsupported operations explicitly instead of treating a saveable definition as executable. The inventory also reports registered types outside the advertised schema for audit visibility.
- Added a focused service regression for the capability inventory. Tests have not been executed in this environment.

### P1 Commands & Redeems account-isolation regression — December 29, 2026
- Added a focused test proving a saved command or reward profile scoped to one Twitch broadcaster cannot be dispatched by an event targeting another broadcaster. Both paths must reject before queue admission.
- Test added but not executed; no test result is claimed.

### P1 Native Actions and Commands & Redeems audit — December 29, 2026
- Reviewed the normalized Twitch command/reward admission boundary: commands require matching broadcaster/account identity, canonical channel-scoped command identity, verified actor ID/login and bounded role/context data. Reward dispatch uses the stable broadcaster-scoped redemption ID rather than the EventSub delivery ID, preventing duplicate execution on transport redelivery. Reward updates persist status without invoking the reward handler.
- Reviewed Native Action trigger coverage tests: every EventSub event type exported by the Twitch provider is required to map into the normalized trigger vocabulary, and provider-specific triggers reject foreign-provider events.
- Removed a duplicate test import and corrected historical Twitch contract notes that contradicted the current provider/queue/safety-interlock integration.
- Verification: source inspection only. No tests or live side-effect workflows were executed.

### P0 Native Twitch chat authorization decoupling — December 29, 2026
- Split the bot's mandatory chat scopes (user:read:chat, user:write:chat) from the additionally requested follow-event scope (moderator:read:followers). The follow scope remains requested for feature coverage but no longer blocks core chat startup if it is absent.
- Added focused OAuth authorization-scope and provider-startup regression cases. Tests have not been executed in this environment.
- Existing grants that include the follow scope continue to support both chat and follow events.

### P1 Retired-provider settings and integration-guard accuracy — December 29, 2026
- Removed two unused external-provider global-action settings from the persisted Settings schema. Old JSON keys are ignored and are not written back.
- Corrected the retired-integration regression guard: it now rejects actual connection/protocol imports, external provider classes, environment variables, host/port/password/url settings and command-client entrypoints, while allowing native compatibility semantics and disabled legacy profile identifiers that do not communicate with an external process.
- Removed obsolete external-product wording from Native Actions comments without changing execution behaviour.
- Added a focused settings regression. Tests have not been executed in this environment.

### P0 Documentation/runtime contract alignment — December 29, 2026
- Updated the verification guide and native Twitch contract to reflect the current native-only runtime: provider registration, normalized event queueing and outbound safety interlocks are implemented in headless_runtime.py. External Streamer.bot runtime/command-bridge paths are retired.
- Explicitly separated source-verified implementation from controlled live Twitch acceptance. Historical audit/test reports remain evidence for their recorded commits only; they are not current-branch test results.
- Verification status: documentation/source inspection only in this pass. No tests, Docker build or live Twitch checks were executed.

### P0 Native Twitch EventSub failure diagnostics
- Optional subscription failures now preserve the already-sanitized HTTP/status diagnostic category through runtime and dashboard health, rather than collapsing every rejection to `TwitchEventSubError`. Added a focused regression for HTTP 403 visibility; tests have not yet been executed.
- EventSub inventory and subscription creation now attach bounded, non-sensitive failure categories for HTTP rejection, authentication, malformed inventory stages, and response-contract mismatches. Provider response bodies, headers, tokens, and raw URLs remain excluded.
- Added focused regression coverage for HTTP 401 and malformed inventory payloads. Tests have not yet been executed; use the new dashboard diagnostic after refreshing runtime status to identify and correct the underlying Twitch API rejection.

### P1 EventSub frame metadata text validation
- The WebSocket frame parser now rejects control characters and unpaired surrogates in message type, delivery ID, subscription type, and subscription version metadata before routing or exposing unsupported-type telemetry.
- Added focused parser regressions for unsafe metadata and valid notification compatibility. Tests have not yet been executed.

### P1 Twitch OAuth persisted transaction expiry bounds
- Pending OAuth transactions now reject zero, negative, and out-of-range persisted expiry timestamps both during capacity pruning and callback consumption. Corrupt future-dated records can no longer occupy pending capacity indefinitely or be consumed outside the supported timestamp range.
- Added pruning and callback regressions for an expiry beyond the supported maximum. Tests have not yet been executed.

### P1 Twitch OAuth issued-token expiry clock bounds
- Authorization-code exchange and token refresh now validate the clock before calculating persisted token expiry, including reserving room for Twitch's bounded `expires_in`; invalid clocks or timestamps that would overflow the supported range fail as retryable errors rather than leaking conversion errors or attempting invalid persistence.
- Added regression coverage for clock exceptions, non-finite/non-numeric values, booleans, and expiry-range overflow. Tests have not yet been executed.

### P0 external integration guard coverage expansion
- Strengthened the Docker build contract to validate every local `COPY` source, including single-file destinations such as the requirements manifest; the previous check only covered directory-style `/app/` copies. Focused test execution remains pending.
- Extended the retired-integration regression test to scan environment templates, dependency manifests, Compose variants, and additional deployment configuration formats, in addition to active Python, browser, and deployment sources. This closes gaps where stale endpoint variables or optional client dependencies could re-enter a fresh install unnoticed. Focused test execution remains pending.

### P1 Native Action switch skipped-branch budget
- Switch now traverses all unselected branches in one skipped-history pass, sharing a single visit/record budget instead of resetting the limit for every branch.
- Added a 5,000-case switch regression with bounded history assertions. Tests have not yet been executed.

### P1 Native Action safety-check exception propagation
- Runtime authorization callbacks now catch ordinary exceptions only, preserving KeyboardInterrupt/SystemExit propagation instead of silently converting process-control signals into authorization denial. Applied at sequence and While iteration boundaries.
- Added a KeyboardInterrupt regression for the sequence boundary. Tests have not yet been executed.

### P1 Native Action random chooser exception handling
- Random-group chooser failures now catch ordinary exceptions only. Process-control exceptions such as KeyboardInterrupt and SystemExit are no longer swallowed and converted into action failures.
- Added a KeyboardInterrupt propagation regression. Tests have not yet been executed.

### P1 Native Action loop-control frame safety
- Loop Break/Continue now require the active frame to be a mutable dictionary before updating its signal. Malformed caller-supplied frame entries fail closed instead of raising an uncaught TypeError.
- Added malformed-frame loop-control regression coverage. Tests have not yet been executed.

### P1 Native Action random-group traversal budget
- Random groups now send all unselected branches through one skipped-branch traversal, sharing a single visit/record budget. This closes a work-amplification path where many comment-only unselected siblings each received a fresh budget.
- Added a 5,000-branch regression that counts sibling visits and verifies the configured execution bound. Tests have not yet been executed.

### P1 Native Action loop-frame metadata validation
- Sequence execution now checks that the active loop-frame entry is a mapping before reading its signal. Malformed caller-supplied metadata no longer raises an attribute error or interrupts an otherwise valid action.
- Added malformed-frame regression coverage. Tests have not yet been executed.

### P1 Native Action condition skipped-branch work bounds
- Condition/switch branch telemetry now enforces a visit budget in addition to its record budget, preventing comment-only nested branches from bypassing execution limits.
- Added a deeply nested comment-only condition-branch regression. Tests have not yet been executed.

### P1 Native Action loop-control skipped-step offset
- Fixed skipped-step traversal after loop break/continue to begin at the current sequence offset without allocating a sliced copy. This prevents already-executed steps from being incorrectly reported as skipped.
- Added a regression asserting that only the remaining top-level steps are marked skipped after loop control. Tests have not yet been executed.

### P1 Native Action skipped traversal work bounds
- Skipped-branch traversal now avoids copying the remaining top-level step slice and enforces a visit budget as well as a record budget. This bounds comment-only nested branches that otherwise produce no telemetry records.
- Added a deeply nested comment-only regression. Tests have not yet been executed.

### P1 Native Action skipped-branch memory bounds
- Skipped-branch telemetry now uses iterator frames rather than copying all abandoned descendants into temporary lists. The existing record budget is applied during traversal, including both sequence cancellation and condition/switch branch handling.
- Added a 50,000-item flat-branch regression capped at the configured execution budget. Tests have not yet been executed.

### P1 Native Action skipped-branch telemetry bounds
- Condition branches now record skipped descendants iteratively with a strict remaining-step budget, matching the runtime's top-level skipped-branch handling. Deep abandoned branches cannot trigger Python recursion errors or unbounded telemetry allocation.
- Added a 1,200-level nesting regression with a bounded history assertion. Tests have not yet been executed.

### P1 Native Action condition token type guard
- Condition token interpolation now processes only scalar strings and explicit candidate lists. Malformed non-string/non-list values pass to normal condition validation instead of causing an iteration error before the guarded comparison path.
- Added a malformed numeric comparison regression. Tests have not yet been executed.

### P1 Native Action membership token interpolation
- Membership condition candidates now expand the same variable/argument and persisted-global tokens supported by scalar comparisons, before type conversion and matching.
- Added one_of/not_one_of variable-token regressions. Tests have not yet been executed.

### P1 Native Action regex capture freshness
- Each Regex Match now clears capture variables left by the preceding pattern when those captures are absent from the current pattern, preventing stale named/numeric capture data from leaking into later steps.
- Capture tracking is invocation-local for nested actions. Added sequential-pattern and child-scope regressions. Tests have not yet been executed.

### P1 Native Action list Contains auto-type parity
- With automatic typing enabled, list-valued Contains now applies the same scalar auto-type conversion to each text element as it does to scalar comparison values.
- Added numeric, boolean and negative-match regressions. Tests have not yet been executed.

### P1 Native Action list Contains conversion parity
- With automatic typing disabled, list-valued Contains sources now preserve collection semantics while converting scalar elements to the same textual representation used for scalar comparisons.
- Added regression cases for numeric, boolean and null collection elements. Tests have not yet been executed.

### P1 Native Action regex safety enforcement correction
- Corrected over-escaped regex guards in definition validation and execution. Backreferences, lookarounds, atomic/conditional groups and quantified groups are now detected as intended; .NET named-capture forms are normalized correctly. Added regressions for blocked constructs and accepted named captures. Tests have not yet been executed.

### P1 Native Action regex schema/runtime parity
- Regex condition patterns are now checked at definition-validation time against the runtime's safe subset, syntax, and 32-capture limit, preventing invalid or unsupported patterns from being saved. Added focused schema regressions. Tests have not yet been executed.

### P1 Native Action case-insensitive equality schema parity
- Action-definition validation now requires text comparison values for Equals Ignore Case and Not Equals Ignore Case, matching the runtime's strict operand contract. Added schema regressions for numeric, boolean and null comparisons. Tests have not yet been executed.

### P1 Native Action case-insensitive condition schema safeguards
- Action-definition validation now rejects empty comparison values for case-insensitive Contains, Starts With and Ends With, matching runtime behavior and preventing actions that can only fail during execution.
- Added schema regressions for all three operators. Tests have not yet been executed.

### P1 Native Action condition schema parity
- Updated action-definition validation to accept the case-insensitive Contains/Starts With/Ends With and One Of/Not One Of operators already implemented by the runtime.
- Case-insensitive membership lists are capped at 100 entries and require text-only values; added schema regression coverage. Tests have not yet been executed.

### P1 Native Action case-insensitive string condition validation
- Case-insensitive Contains, Starts With and Ends With now reject empty search values instead of treating them as unconditional matches.
- Added focused regression coverage for all three operators; tests have not yet been executed.

### P1 Native Action case-insensitive membership conditions
- Added `one_of_ignore_case` and `not_one_of_ignore_case` for text values and lists of text values, using Unicode case-fold equality.
- Invalid non-text operands fail closed; existing type-sensitive membership operators are unchanged. Added focused regression coverage; tests have not yet been executed.

### P1 Native Action case-insensitive condition operators
- Added Unicode-aware `contains_ignore_case`, `starts_with_ignore_case` and `ends_with_ignore_case` condition operators.
- Reuses original-character case-fold boundary matching so a single `s` cannot match half of `ß`'s `ss` fold; list membership behavior for existing `contains` remains unchanged. Added focused condition regressions; tests have not yet been executed.

### P1 Native Action Unicode case-insensitive text matching parity
- Applied original-character boundary checks to case-insensitive Text Contains, Starts With and Ends With, matching Text Replace's full Unicode case-fold behavior.
- Prevents partial matches inside multi-character folds (for example, matching s against sharp-s), while preserving whole-fold matches. Added focused executor regression coverage; tests have not yet been executed.

### P1 Native Action Unicode case-insensitive replacement parity
- Aligned Text Replace with the execution engine's Unicode case-fold semantics, including multi-character folds such as sharp-s to ss.
- Matches are accepted only at original-character boundaries, preventing partial replacement inside a case-fold expansion; regression coverage includes both behaviors. Tests have not yet been executed.

### P1 Native Action command grammar ASCII parity
- Restricted command prefix parsing and configured aliases to ASCII grammar, matching Twitch command names and preventing Unicode letters or whitespace from being accepted as punctuation prefixes.
- Added regression cases for Unicode letter and whitespace prefixes/separators. Tests have not yet been executed.

### P1 EventSub RFC3339 ASCII digit parity
- Tightened the shared EventSub timestamp lexical validator to ASCII digits, matching RFC3339's ASCII wire format and the Native Action router.
- Added regression coverage for non-ASCII decimal digits in both date components. Tests have not yet been executed.

### P1 Native Action lowercase RFC3339 chronology parity
- Added a shared parser for validated RFC3339 timestamps and applied it to remaining poll, prediction, and goal chronology comparisons.
- These routes previously accepted lowercase `t`/`z` in validation but parsed only uppercase `Z`, causing valid EventSub events to be rejected at runtime.
- Added focused parser regression coverage for lowercase UTC markers and numeric offsets. Tests have not yet been executed.

### P1 Ad Break lowercase RFC3339 timestamp parity
- Fixed chronology parsing after RFC3339 validation so lowercase `t`/`z` timestamps are accepted consistently for `started_at` and both cooldown fields.
- Added an end-to-end Native Action routing regression covering lowercase markers across all three timestamps. Tests have not yet been executed.

### P1 Subscription optional metadata parity
- Aligned Native Action validation with EventSub for optional subscription booleans (`is_free_trial`, `is_prime`, `gifter_is_sub_tenure`).
- Optional gifter identity is now validated as a complete ID/login/display-name tuple; subscriber tenure cannot be true without that identity.
- Corrected resubscription `streak_months` to the normalizer's positive range (1 through cumulative months), rejecting zero and booleans.
- Added regression coverage for malformed optional flags, partial gifter identity, tenure dependency and streak boundaries. Tests have not yet been executed.

### P1 Twitch subscription normalized-payload parity
- Native Action subscription routing now binds broadcaster identity to the envelope account and requires complete broadcaster login/display-name fields.
- Subscriber lifecycle events require a complete user identity matching the envelope actor; anonymous gift events must have no actor, while named gifts require a complete gifter identity.
- Enforces normalized tier values, subscribe/end gift flags, gift count/cumulative bounds, and resubscription message/month fields.
- Added regression coverage for missing identities, actor mismatch, anonymous gift identity and gift-count boundaries. Tests have not yet been executed.

### P1 AutoMod normalized payload completeness
- Native Action routing now requires the common broadcaster, moderator, and user identities plus message ID/body for both AutoMod hold and decision events.
- Hold events require `held_at`, category and level, and reject decision status; decision events require `approved`/`denied` and reject hold-only fields.
- Added regression coverage for missing normalized fields and cross-direction field contamination; hardened malformed status and message text handling. Tests have not yet been executed.

### P1 AutoMod level validation parity
- Raised the Native Action AutoMod level ceiling from 4 to 100, matching EventSub's documented normalized range.
- Hold events now reject missing/malformed category or level values and levels outside 0–100; moderation context projection uses the same range.
- Added upper-bound and invalid-value regression coverage and completed an older hold timestamp fixture. Tests have not yet been executed.

### P1 Native Twitch Follow action projection fix
- Fixed a runtime `NameError` in follow action argument projection: the validated actor flag was computed as `actor_valid` but the projection referenced an undefined `actor_identity_valid` name.
- Added regression coverage asserting broadcaster and follower variables are projected for a valid normalized follow event.
- Tests have not yet been executed.

### P1 Reward Redemption normalized payload parity
- Native Action routing now requires the complete EventSub-normalized redemption identity, broadcaster/redeemer identity, user input, status, timestamp, and reward definition (including prompt).
- Aligned accepted text bounds and reward cost lower bound with the EventSub normalizer; update notifications retain their supported terminal statuses.
- Updated legacy minimal test fixtures and added missing-field coverage for all top-level and nested reward fields. Tests have not yet been executed.

### P1 Shoutout direction-specific payload parity
- Native Action routing now requires all normalized fields for sent and received shoutouts, including participant logins/display names and `started_at`.
- Rejects fields that EventSub normalization forbids for the opposite shoutout direction (sent-only moderator/target/cooldown data on received events, and received-only sender data on sent events).
- Added required-field and cross-direction regression coverage. Tests have not yet been executed.

### P1 Require complete normalized Stream Marker payloads
- Native Action routing now requires marker `id`, `description`, `position_seconds`, and `created_at`, matching the EventSub normalizer's required fields rather than accepting incomplete hand-built events.
- Updated valid routing fixtures and added a regression test for each missing required field. Tests have not yet been executed.

### P1 Stream Marker creator-name Unicode parity follow-up
- Fixed the remaining display-name mismatch: Native Action routing now accepts DEL like EventSub's `_safe_eventsub_text`, while still rejecting C0 controls and unpaired surrogates.
- Added a regression assertion for embedded newline rejection. Tests have not yet been executed.

### P1 RFC3339 timestamp case parity
- Updated the shared Native Action timestamp validator to accept lowercase RFC3339 `t` and `z` markers, matching EventSub's timestamp normalizer.
- Added Stream Marker regression coverage for lowercase UTC and lowercase `t` with numeric offsets. Tests have not yet been executed.

### P1 Complete Stream Marker Unicode text parity
- Extended EventSub's C0-control/unpaired-surrogate text policy to marker IDs and optional creator display names, in addition to descriptions and URLs.
- Corrected the prior Unicode regression fixtures to use the router's actual normalized EventSub event type and broadcaster envelope, and added DEL/surrogate boundary assertions.
- Tests have not yet been executed.

### P1 Stream Marker Unicode text parity
- Aligned Native Action URL and description validation with EventSub's Unicode policy: C0 controls and unpaired UTF-16 surrogates are rejected, while DEL is treated consistently.
- Added regression coverage for DEL and unpaired surrogates. Tests have not yet been executed.

### P1 Stream Marker URL validation parity
- Native Action routing now validates optional Stream Marker URLs using the same HTTPS-only, bounded-length, credential-free, fragment-free, standard-port contract as EventSub normalization.
- Added valid URL and unsafe URL regression cases. Tests have not yet been executed.

### P1 Stream Marker payload and filter validation parity
- Action routing and configured position filters now accept the full Twitch EventSub `position_seconds` range (0 through 2^31−1).
- Stream Marker descriptions now enforce Twitch's 140-character limit and reject control characters.
- Added boundary and malformed-description regression coverage. Tests have not yet been executed.

### P1 Stream Marker filter range parity
- Extended Native Action minimum/maximum position filters to the full Twitch EventSub `position_seconds` range (0 through 2^31−1), matching normalized event payloads.
- Added upper-bound filter regression coverage. Tests have not yet been executed.

### P1 Stream Marker payload-bound parity
- Native Stream Marker Action routing now accepts the full EventSub `position_seconds` range (0 through 2^31−1), rather than imposing an unrelated one-day ceiling.
- Added boundary regression coverage. Tests have not yet been executed.

### P1 Align additional Twitch event timestamps with EventSub normalization
- AutoMod hold, Shoutout, and reward-redemption Action routing now use the shared RFC3339 validator, accepting valid timezone offsets consistently with EventSub normalization.
- Added focused regression cases for offset timestamps. Tests have not yet been executed.

### P1 Align Stream Marker timestamp routing with EventSub normalization
- Native Stream Marker Action matching now uses the shared RFC3339 timestamp validator, accepting valid timezone offsets consistently with EventSub normalization.
- Added timezone-offset regression coverage. Tests have not yet been executed.

### P1 Align moderation event timestamp routing with EventSub normalization
- Ban/unban and Unban Request Action matching now uses the shared RFC3339 validator, accepting valid timezone offsets and rejecting invalid calendar/time values consistently with EventSub normalization.
- Added timezone-offset regression cases. Tests have not yet been executed.

### P1 Align Shield Mode timestamp routing with EventSub normalization
- Native Shield Mode Action matching now uses the shared RFC3339 validator for start/end timestamps, accepting valid timezone offsets and rejecting malformed calendar/time values consistently with EventSub normalization.
- Added offset timestamp regressions for begin and end notifications. Tests have not yet been executed.

### P1 Reject empty Shared Chat participant payloads in Native Actions
- Native Shared Chat routing now rejects an explicitly empty participant list, matching EventSub normalization for begin/update notifications, which requires at least one participant.
- Added a focused regression alongside the 100/101 participant boundary tests. Tests have not yet been executed.

### P1 Align Shared Chat participant bounds with EventSub
- Native Shared Chat routing now accepts up to 100 participants, matching the EventSub normalizer's documented bound instead of incorrectly rejecting otherwise valid sessions above six participants.
- Added boundary regressions for 100 accepted and 101 rejected participants. Tests have not yet been executed.

### P1 Enforce Raid EventSub envelope identity
- Raid actions now require the event channel and account to be the raid destination broadcaster, and the actor to be the source broadcaster. Source-channel and unrelated-channel envelopes are rejected.
- Added regression coverage for the valid EventSub envelope and mismatched channel/account/actor identities. Tests have not yet been executed.

### P1 Enforce Cheer envelope identity consistency
- Cheer routing now verifies the normalized account ID matches the broadcaster, and the event actor ID matches the identified cheerer (or is null for anonymous cheers).
- Added regression coverage for account/actor mismatches. Tests have not yet been executed.

### P1 Align Cheer identity and amount validation with EventSub normalization
- Native Cheer routing now rejects zero-bit events, requires the `is_anonymous` discriminator, and enforces the EventSub identity contract: anonymous cheers expose no user identity, while identified cheers require a valid user ID, login and display name.
- Added regression coverage for anonymous/identified valid payloads, missing discriminator, inconsistent identities and zero bits. Tests have not yet been executed.

### P1 Align Follow timestamp routing with EventSub normalization
- Native Follow routing now requires a valid RFC3339 `followed_at` timestamp and accepts timezone offsets, matching the EventSub normalizer rather than silently accepting missing values or restricting timestamps to UTC `Z`.
- Added router regressions for UTC/offset acceptance and missing, timezone-naive and impossible dates. Test execution remains pending.

### P1 Align Shoutout timestamp routing with EventSub normalization
- Native Shoutout routing now requires the normalized started_at timestamp, accepts RFC3339 timezone offsets (not only UTC Z), and validates optional cooldown timestamps and their chronology. This matches the EventSub normalizer's required start time and cooldown contract.
- Added regressions for offset timestamps, missing/invalid start times, null cooldowns and cooldowns preceding the shoutout. Execution remains pending.

### P1 Validate Prediction top-predictor Twitch login identities
- Prediction end notifications now require each top predictor login to satisfy Twitch's 1–25 character ASCII alphanumeric/underscore login format at both the EventSub normalization and Native Action routing boundaries. This prevents malformed identity data from entering the normalized event stream or matching actions.
- Added focused normalizer and router regressions for invalid logins; execution remains pending.

### P1 Align Charity Action amount ceilings with EventSub normalization
- Native Charity Action routing now accepts the full normalized EventSub amount range (0–10^15) for donation, current and target amounts, rather than imposing a lower 10-billion ceiling that silently discarded otherwise valid notifications. Configured threshold filters retain their narrower intentional bounds.
- Added acceptance at the EventSub maximum and rejection immediately above it. Tests added; execution remains pending.
 
### P1 Apply RFC3339 offset support in Hype Train Native Action routing
- Closed a source/roadmap drift: the Hype Train router still used a UTC-only regular expression even though the shared RFC3339 validator and existing offset regression contract accept timezone offsets. Replaced the duplicate regex with the shared validator for `started_at`, `expires_at` and `cooldown_end_time`.
- Existing offset acceptance regression covers all three fields. Execution remains pending in the remote editing session.

### P1 Validate Goal start timestamps for every lifecycle event
- Fixed a validation gap where `started_at` was required but only parsed for Goal end events. Begin/progress events now also require a valid RFC3339 start timestamp, matching the EventSub normalizer's unconditional timestamp validation. End chronology reuses the already parsed timestamp.
- Added active-event malformed/missing start timestamp regression cases. Tests added; execution remains pending.

### P1 Migrate legacy Poll tests to complete EventSub payload requirements
- Removed outdated expectations that partial Poll begin notifications containing only totals or a single incomplete choice are routable. The EventSub normalizer always emits a complete poll identity, status, timestamps, voting configurations, 2–5 normalized choices and exact totals; these synthetic partial objects must therefore be rejected at the Native Action boundary. Canonical acceptance remains covered by the dedicated Poll EventSub parity tests.
- Tests updated; execution remains pending.

### P1 Correct Poll terminal status parity with Twitch EventSub
- A follow-up source-to-source comparison found the prior `TERMINATED` acceptance was incorrect: the active EventSub normalizer explicitly permits only `COMPLETED` and `ARCHIVED` for Poll end notifications. Reverted the unsupported status and changed the regression test to ensure it is rejected. This keeps the Native Action boundary aligned with the actual ingestion contract.

### P1 Accept all terminal Twitch Poll lifecycle statuses
- Corrected the Native Action router's Poll status contract: EventSub end notifications may be `COMPLETED`, `ARCHIVED`, or `TERMINATED`; the router previously rejected `TERMINATED` despite it being a valid terminal state.
- Added a terminated-end regression case. Tests added; execution remains pending.

### P1 Align Poll and Goal bounds with EventSub normalization
- Tightened Poll filter bounds to the normalizer's 500-million aggregate and 100-million per-choice limits. Goal amounts now match the normalizer's 1-billion limit, and Goal type text accepts the documented 128-character range instead of incorrectly rejecting values above 64 characters. Empty Goal descriptions remain valid.
- Added Goal boundary regression cases and canonical Poll fixtures. Tests added/updated; execution remains pending.

### P1 Poll schema parity and Goal optional-description compatibility
- Completed Poll router/normalizer parity: the action boundary now enforces the exact 2–5 choice EventSub shape, canonical counters and voting structures, consistent totals, lifecycle status/timestamps and nullable end winner semantics. Poll bounds reflect the normalizer's actual limits.
- Preserved the normalizer's valid empty Goal description contract (empty descriptions are permitted by Twitch EventSub); router validation does not impose a stricter non-empty requirement.
- Added canonical Poll fixtures and regression cases. Tests added/updated; execution remains pending.

### P1 Align Poll Native Action validation with real EventSub payloads
- Poll trigger validation now requires the complete normalized EventSub schema: poll identity/title/status, start/deadline timestamps, both voting configurations, 2–5 unique choices with all normalized counters, and an exact total-vote sum. End events require `ended_at` and `winning_vote_id` (nullable), with winner IDs constrained to actual choices. Active events reject end-only fields. Counter bounds now match the normalizer.
- Added canonical payload acceptance plus malformed/inconsistent payload and end-detail regression tests. Tests added; execution is pending.

### P1 Complete Prediction lifecycle and EventSub schema parity
- Follow-up parity fix: Twitch's normalized end payload always contains `winning_outcome_id` (which may legitimately be `null`) and `top_predictors`; the router now accepts a null winner, validates predictor records and requires end-only details only on end events. Prediction point/user filter bounds now match the EventSub normalizer's distinct limits.
- Added regression coverage for nullable winners and invalid winning IDs. Tests added; execution is pending.

### P1 Align Prediction Native Action validation with real EventSub payloads
- Fixed a critical schema mismatch: EventSub emits outcome `color` (`BLUE`/`PINK`), caps outcomes at 10, and uses distinct bounds for user and point counters. The router previously rejected every real normalized prediction because it required a non-existent outcome shape. It now matches the canonical normalized fields and validates prediction identity, title, required start/lock timestamps, lifecycle-specific lock/end timestamps and chronology.
- Replaced unrealistic router fixtures with canonical payloads and added valid/invalid outcome plus lifecycle-ordering regression coverage. Tests added; execution is pending.

### P1 Enforce complete Goal lifecycle payloads at the Native Action boundary
- Goal trigger matching now requires the normalized identity, type, description, amounts and start timestamp. End events must carry an end timestamp that does not precede the start; active events cannot carry an end timestamp. This prevents partial or internally inconsistent goal events from bypassing EventSub normalization.
- Updated legacy synthetic goal fixtures and added completeness and lifecycle chronology regression coverage. Tests added; execution is pending.

### P1 Enforce complete Prediction outcome contracts at the Native Action boundary
- Prediction trigger matching now requires the EventSub outcome list, at least two outcomes, unique non-empty IDs, valid titles, both numeric counters (`channel_points`, `users`) and the exact normalized outcome field set. Previously, missing fields or duplicate IDs could pass the router when no outcome-specific filters were configured.
- Added regression coverage for valid payloads, missing/empty/single outcomes, duplicate IDs, missing counters, boolean counters and unexpected fields. Tests added; execution is pending.

### P1 Validate complete Poll voting payloads at the Native Action boundary
- Poll trigger matching now validates present `bits_voting` and `channel_points_voting` structures, including enabled/amount consistency and exact field shape. Choice vote counters are validated consistently, and paid vote counts cannot exceed total votes. This mirrors EventSub normalization so malformed manually supplied or replayed normalized events cannot bypass the contract.
- Added malformed configuration, impossible vote totals and valid payload regression coverage. Tests added; execution is pending.

### P1 Enforce lifecycle timestamp contracts in Poll, Prediction and Goal triggers
- Native Action trigger matching now validates present lifecycle timestamps with the shared RFC3339 validator for Poll (`started_at`, `ends_at`, `ended_at`), Prediction (`started_at`, `locks_at`, `locked_at`, `ended_at`) and Goal (`started_at`, `ended_at`). This closes a validation gap where malformed normalized events could bypass EventSub normalization. Valid timezone offsets are accepted consistently with Hype Train.
- Added malformed timestamp rejection and offset acceptance tests for all three trigger families. Tests added; execution is pending.

### P1 Accept valid RFC3339 offsets in Hype Train trigger matching
- The Hype Train router previously accepted only UTC `Z` timestamps even though the EventSub normalizer and shared trigger timestamp validator accept timezone offsets. It now uses the shared RFC3339 validator for `started_at`, `expires_at` and `cooldown_end_time`, preventing valid offset-bearing Twitch events from being silently filtered out.
- Added a regression covering all three timestamps with a valid `+01:00` offset. Test added; execution is pending.

### P1 Preserve full RFC3339 fractional precision in redemption ordering
- Python `datetime` truncates fractional seconds beyond microsecond precision. Redemption ordering now separates the timezone-aware whole-second instant from the arbitrary-precision fractional component, preventing distinct Twitch timestamps from being treated as equal during stale-update protection.
- Added nanosecond-ordering, offset-equivalence and trailing-zero regression coverage. Tests added; execution is pending.

### P1 Keep redemption ordering comparisons within RFC3339
- Timestamp ordering now refuses Python ISO-8601 extensions and only compares values that pass the durable store's strict timezone-aware RFC3339 validator. This keeps stale-event and Helix reconciliation decisions aligned with the accepted Twitch wire format.
- Added regression coverage for space/week-date/lowercase/offset-seconds variants and valid fractional-second ordering. Tests added; execution is pending.

### P1 Bind redemption reconciliation records to the configured broadcaster
- Native Helix reconciliation now verifies each returned record's `broadcaster_id` as well as its redemption ID and reward ID before applying any page results. A cross-channel response fails closed and leaves the durable reconciliation checkpoint available for retry.
- Added cross-broadcaster rejection coverage and updated valid reconciliation fixtures. Tests added; execution is pending.

### P1 Enforce RFC3339 in durable redemption status state
- The durable redemption store now validates non-empty timestamps against the same strict RFC3339 shape as incoming Twitch redemption events and status updates. This also rejects malformed historical state at load time instead of allowing Python ISO parser extensions into ordering/reconciliation decisions. Empty legacy timestamps remain supported for existing records.
- Added malformed-wire-format, invalid-calendar-date, valid-offset/fractional-second and corrupt-persisted-state regressions. Tests added; execution is pending.

### P1 Verify broadcaster identity throughout redemption history recovery
- Helix redemption list parsing now preserves the API's `broadcaster_id` in normalized records. Ambiguous-mutation recovery requires that identity to match the configured broadcaster before committing a confirmed status; general history listing remains compatible with existing normalized record consumers.
- Added cross-broadcaster recovery regression coverage and updated existing recovery fixtures. Tests added; execution is pending.

### P1 Bind Helix redemption mutation acknowledgements to broadcaster
- Redemption status PATCH acknowledgements must now echo the configured broadcaster ID in addition to the redemption ID, reward ID and requested status before local state is committed. A response for another broadcaster can no longer be mistaken for a confirmed mutation.
- Added a cross-broadcaster acknowledgement rejection regression and updated valid response fixtures. Test added; execution is pending.

### P1 Enforce Twitch RFC3339 redemption timestamps
- Centralized strict RFC3339 timestamp validation for native reward creation and redemption-status updates. Previously `datetime.fromisoformat` accepted non-RFC3339 extensions (space separators, week dates, lowercase separators, and offsets with seconds) outside Twitch's wire contract.
- Added rejection coverage plus valid fractional-second/offset cases. Tests added; execution is pending.

### P1 Require channel-bound native Twitch chat replies
- The Helix sender now rejects threaded replies unless the reply context explicitly identifies the configured broadcaster channel. A valid parent message ID alone is insufficient context and can no longer be sent under an implicitly selected channel.
- Added a regression proving an unbound reply is rejected before any HTTP request. Test added; execution is pending.

### P1 Keep EventSub transport healthy when activity telemetry fails
- Session keepalives and valid notifications no longer fail the WebSocket worker when the injected activity clock raises or returns a non-finite/invalid value. Activity timestamps are skipped while keepalive processing and notification admission continue normally.
- Added regressions for keepalive and notification clock failures. Tests added; execution is pending.

### P1 Avoid host callbacks for stale EventSub revocations
- Added a preflight check for duplicate delivery IDs and retired session generations before sampling the injected retry clock. A final locked check remains after the callback to protect against concurrent reconnects/replays.
- Duplicate beta-maintenance deliveries no longer invoke host clock code or repeat retry scheduling; regression added. Test added; execution is pending.

### P1 Cover required-chat retry revocation
- Added a focused regression proving user removal for required chat blocks an older scheduled retry while preserving its attempt count. This complements optional-family retry coverage and protects the required chat path from stale automatic retries.
- Test added; execution is pending.

### P1 Prevent stale EventSub retries after access revocation
- A new authorization/removal revocation now blocks any previously scheduled retry for that exact subscription contract. This prevents a stale beta-maintenance or manual retry deadline from triggering API retries after access has been revoked.
- Beta-maintenance revocations explicitly replace blocked retry state with a fresh bounded automatic retry schedule.
- Added regression coverage for both state transitions. Tests added; execution is pending.

### P1 Verify EventSub revocation deduplication across restarts
- Extended the durable audit-history round-trip test to replay the same Twitch message ID after client recreation and assert it remains a single audit record. This verifies duplicate suppression is backed by persisted identity, not only in-memory state.
- Test added; execution is pending.

### P1 Persist EventSub revocation delivery identity
- Extended the durable revocation-history round-trip regression to assert Twitch message IDs survive process recreation and resolution updates. This locks down the identity required for duplicate-delivery suppression across restarts.
- Test added; execution is pending.

### P1 Make EventSub revocation processing idempotent
- Revocation deliveries now retain their Twitch message ID in the bounded durable audit history and ignore duplicate delivery IDs. Replays no longer reset retry scheduling or append duplicate operator-visible history.
- Older persisted records remain compatible; malformed optional message IDs are ignored rather than trusted.
- Added a regression for duplicate delivery preserving retry state. Test added; execution is pending.

### P1 Preserve sibling EventSub capabilities after a single revocation
- Fixed aggregate-only legacy family status handling: revoking one event in a previously enabled multi-event family now retains the known-enabled sibling event states and reports the family as partial instead of incorrectly marking the entire family unavailable.
- Added a regression covering channel subscription event siblings and broadcaster aggregate health. Test added; execution is pending.

### P1 Derive EventSub revocation allowlist from the family index
- Removed the second, manually maintained list of accepted revocation types. The handler now accepts required chat plus keys from the authoritative optional-family reverse index, preventing future event types from being silently omitted or inconsistently classified.
- Added a source contract and an unknown-type safety regression.
- Tests added; execution is pending.

### P1 Centralize EventSub revocation routing
- Replaced the inline revocation-family conditional chain with an explicit reverse index, preserving required-chat revocations on their dedicated path.
- Added an exhaustive contract asserting every optional revocation type maps to the correct aggregate-health family and that the family set matches the authoritative health inventory.
- Tests added; execution is pending.

### P1 Prevent EventSub aggregate-health inventory drift
- Added an AST-backed contract test that extracts every optional family registered by the live `_subscribe` lifecycle and requires an exact match with the aggregate health inventory. This catches future subscription additions that would otherwise be invisible to aggregate health.
- Test added; execution is pending.

### P1 Native Twitch aggregate health covers every optional EventSub family
- Fixed the aggregate broadcaster EventSub health inventory to include chat notifications, stream lifecycle, follows and raids. These optional families were being subscribed and tracked individually but were omitted from aggregate health, allowing the dashboard to report healthy while one of these capabilities was unavailable.
- Added an exact inventory regression test covering all 30 optional EventSub families. Test added; execution is pending.

### P1 EventSub routes enforce Twitch-native trigger boundaries
- Added a catalogue-derived regression contract that walks every declared EventSub event type, resolves the normalized reward-redemption aliases, and verifies every routed trigger is marked Twitch-native. Only the intentionally provider-neutral `chat.message` and `chat.command` trigger contracts are exempt.
- This complements the exhaustive foreign-provider rejection test: newly added EventSub routes can no longer be accidentally omitted from the central provider-boundary catalogue. Test added; execution is pending.

### P1 Exhaustive Native Twitch trigger provider boundary
- Promoted the Twitch-only Native Action trigger catalogue to a module-level immutable contract and added an exhaustive regression test that iterates every Twitch-native trigger type, selects a routed EventSub event, and verifies foreign-provider events are rejected. This closes the gap where the existing hand-picked provider-boundary test could omit newly added trigger types.
- Focused test added; execution is pending.

### P1 Native pay-it-forward trigger enforces Twitch provider identity
- Extended the Twitch-only provider boundary to `channel.subscription.pay_it_forward`, a dedicated trigger routed from native Twitch chat-notification events. It previously could match an identically named event from another provider.
- Added a foreign-provider regression case. Test added; execution is pending.

### P1 Native stream lifecycle triggers enforce Twitch provider identity
- Added `stream.online` and `stream.offline` to the Native Action router's Twitch-only trigger boundary. These EventSub-backed trigger types previously bypassed the provider check, allowing an event from another provider to activate Twitch stream lifecycle Actions if it reused the same event name.
- Added regression coverage for both foreign-provider event types. Test added; execution is pending.

### P1 Native EventSub-to-Action route parity guard
- Added a regression contract that derives every declared EventSub event type from the native EventSub catalogue and requires an explicit entry in the Native Action trigger routing table. New subscription families can no longer be normalized and dispatched by EventSub while silently lacking an Action route. The contract accounts for Twitch reward redemption wire names being normalized to the application's stable internal event names before routing.
- Commits: `3ee250b`, `850960f`. Test added; execution is pending.


### P0 user-facing documentation cleanup
- Removed the retired external integration name and obsolete WebSocket setup wording from the installation and migration guide. Extended the no-external-integration regression contract to include the README so this user-facing terminology cannot silently return. Tests have not been executed in this remote editing session.

### P0 deployment and verification wording cleanup
- Removed the retired external integration name from the offline check runner's coverage notice. The P0 regression guard recursively scans deployment scripts, so even stale test-output wording there would violate its zero-reference contract. This is wording-only; tests have not been executed in this remote editing session.
### P1 EventSub reconciliation metadata validation
- Extended the pure reconciliation planner's condition validation with bounded nesting, node count, object/list sizes, key safety, and scalar string length. Added focused regression cases for oversized and deeply nested conditions; tests have not been executed in this remote editing session.

- Tightened the reconciliation planner's public input boundary: desired event type/version and inventory ID/type/version/status/session metadata now use the same bounded, control-character-safe validation as the live inventory reader.
- Added focused regression cases for control characters and oversized metadata. Tests were added but not executed in this remote editing session.

### P1 EventSub dispatch coverage guard
- Added a companion regression contract that verifies every supported EventSub event family is also recognized by the revocation path, preventing valid subscription revocations from being silently ignored as the catalogue grows. Both dispatch-coverage contracts are committed; they have not been executed in this remote editing session.
- Added a focused regression contract that enumerates the supported native EventSub event-family constants and verifies each is explicitly referenced by the WebSocket notification dispatcher. This guards against adding a subscription/normalizer family without wiring it into live notification dispatch.
- The check was committed but not executed in this remote editing session; exact-HEAD regression acceptance remains pending.

### P0 external integration regression guard
- Found and removed three stale external-provider module paths (`streamerbot_protocol.py`, `streamerbot_connection.py`, `streamerbot_provider_adapter.py`) from the production Dockerfile. Those source files had already been retired, so the stale COPY entries would break fresh image builds. Added a focused Dockerfile COPY-source existence contract; tests remain pending.
- Expanded the regression guard to recursively cover shipped browser JavaScript/HTML/CSS plus nested scripts, deployment manifests, service definitions and the root Dockerfile. The prior focused source audit found the dashboard wording cleanup was the only active frontend hit; compatibility/migration identifiers remain out of scope unless they communicate with the retired external product. Test execution remains pending.
- Added a focused source-level regression test asserting that the active headless runtime, web application, native Twitch adapter and Docker Compose deployment contain no external Streamer.bot references.
- A targeted HEAD audit of those four shipped surfaces found no remaining references. The only remaining repository paths named for the retired product are the notice-only legacy entrypoint and the historical reference audit archive; these are not runtime integrations.
- The full repository-wide reference inventory and accumulated test/clean-startup verification gate remain open. The new test was committed but not executed in this remote editing session.

### Remove obsolete Streamer.bot settings and deployment guidance
- Reconciled the current settings inventory with the standalone native Twitch runtime: legacy connection/event labels now describe native Twitch ownership, guarded action wording refers to native Actions, and obsolete host/port/password deployment instructions explicitly state that no such integration is supported.
- Updated secret guidance to cover Twitch OAuth credentials only; removed instructions to configure or retain Streamer.bot authentication and routing.
- Documentation-only P0 cleanup. Runtime tests were not applicable and were not run.

### Require canonical saved labels during native Twitch command resolution\n- Command dispatch now rejects padded, empty, overlong and control-character saved labels instead of silently trimming malformed profile data into a valid command match. Added focused regression coverage. Tests were not executed in this remote editing session.\n\n### Finish native Twitch runtime terminology and command routing
- Replaced remaining runtime connection diagnostics and lifecycle wording with native Twitch terminology.
- Native chat command messages are excluded from LLM mention/reply routing and remain owned by the Commands & Redeems dispatcher.
- Removed the Streamer.bot-specific PP-check echo detector; retained the structured PP RNG command response path used by the local runtime API.
- Updated the focused runtime test assertion to expect the native Twitch disconnect diagnostic.
- Automated tests and Python compilation were not executed in this remote editing session.

### Remove legacy Streamer.bot runtime execution and lifecycle
- Deleted the obsolete Streamer.bot capability-discovery/retry path, connection lifecycle callback and allowlisted remote-action executor. Native Actions remain the supported action engine.
- Removed legacy Streamer.bot connection/provider fields and shutdown handling from the runtime.
- Replaced remaining outbound connection identity fences with the active native Twitch adapter identity.
- Removed Streamer.bot-specific event deduplication scope; native Twitch events use the common bounded deduplication path.
- Remote edits only; automated tests and Python compilation were not executed.

### Retire legacy provider event and output fallback paths
- Removed the compatibility event normalizer and compatibility event consumer from `headless_runtime.py`; the event worker now dispatches only through the runtime's native event handler.
- Restricted active chat/output adapter selection to `NativeTwitchProviderAdapter`. A stale compatibility adapter can no longer become the selected outbound provider.
- Native Actions and the shared runtime event queue remain intact.
- Remaining legacy capability-discovery and shutdown state references are queued for the next cleanup pass. Tests not executed in this remote editing session.

### Remove unreachable legacy provider startup and correct Native Actions evidence
- Deleted the unreachable Streamer.bot WebSocket startup implementation after the runtime's unconditional native Twitch startup return. The active start path now has no legacy host/port/password resolution or Streamer.bot handshake/subscription startup branch.
- Corrected Native Actions capability evidence to the actual `action_service.py` implementation and `tests/test_action_execution.py` suite.
- Compatibility adapter imports and isolated fallback helpers remain temporarily because residual output/normalization paths still reference their types; removing them requires the next focused runtime refactor. Tests not executed in this remote editing session.

### Correct native Twitch capability implementation evidence
- The native Twitch capability now points to `twitch_provider_adapter.py` and its dedicated adapter tests, rather than the retired `streamerbot_connection.py` transport and tests. Capability support evidence now reflects the actual first-party Twitch implementation.

### Remove external Streamer.bot command discovery and profile identities
- Native Commands/Redeems no longer query the legacy `GetCommands` capability or import the Streamer.bot protocol for subscription validation. Twitch chat commands are treated as native local profiles; reward discovery remains through Twitch Helix.
- Removed the Streamer.bot command identity generator and stopped recognizing legacy `streamerbot:command:...` profile IDs as an active provider. Such stored profiles now resolve as legacy/unscoped and cannot remain enabled without migration.
- Added/updated focused profile regression coverage. Tests were not executed in this remote GitHub editing session.

### Remove legacy Streamer.bot protocol from native event settings
- Extracted bounded event-subscription parsing and category normalization into `native_event_subscriptions.py`; the web runtime no longer imports the external Streamer.bot handshake/event protocol module for native subscription validation.
- Added focused tests for provider-category normalization, case-insensitive merging, malformed/oversized input, and safe lookups. Tests added but not executed in this remote GitHub editing session.

### Remove legacy Streamer.bot network probes from the web runtime
- Removed Streamer.bot host/port environment reads from `webapp.py`; dashboard activity, capabilities, setup, diagnostics and health now receive an explicit inactive integration status instead of opening a TCP connection to a legacy automation host.
- Added a health endpoint regression test that fails if the legacy TCP probe is invoked.
- Tests added but not executed in this remote GitHub editing session. Legacy action/command compatibility surfaces are still present and will be assessed separately rather than deleted blindly.

### Remove Streamer.bot configuration from Docker deployment
- Removed the Streamer.bot host, port and password environment variables from the standalone backend service. Fresh Docker deployments no longer inject legacy automation-host connection settings.
- Added a deployment contract regression test that rejects those variables in the Compose manifest. This is the first P0 deployment cleanup slice; executable integration and stale UI/docs remain to be removed.
- Tests added but not executed in this remote GitHub editing session.

### Align Commands/Redeems eligibility inspection with admission capacity
- Dispatch eligibility inspection now mirrors the reservation gate's bounded profile and per-user state capacity checks. It reports `capacity` when every existing entry is protected by an in-flight reservation, rather than showing a false eligible state immediately before admission is rejected.
- The inspection path remains read-only and still permits admission when a committed/unreserved entry can be evicted. Added focused regression coverage for profile and user capacity. Tests added but not executed in this remote GitHub editing session.

- Native Twitch stream lifecycle routing now accepts the EventSub `stream.offline` stream ID, validates normalized RFC3339 timestamps consistently (including offsets), and projects canonical `stream_id` / `stream_type` fields into Action variables.
- Native Twitch stream lifecycle Actions now enforce EventSub envelope identity parity: the account must match the broadcaster and lifecycle events cannot carry a viewer actor.
## V2.0 PRIORITY RESET — STREAMER.BOT REMOVAL + NATIVE TWITCH FIRST

**This priority order supersedes the historical completion log below.** The V2.0 MVP is now explicitly a standalone application with native Twitch integration. Streamer.bot is not a dependency, runtime, control plane, or supported integration.

### NON-NEGOTIABLE SCOPE — REMOVE THE EXTERNAL PRODUCT, PRESERVE OUR NATIVE REMAKE

**This is a removal of the external Streamer.bot application and its integrations only. It is NOT a removal of the Streamer.bot-style functionality implemented natively in this project.**

**MUST PRESERVE, maintain, and finish as first-party features:**
- Our native Actions system, action editor, action execution engine, queues, and execution history.
- Our native Triggers system and trigger-to-action dispatch.
- Our native Sub-Actions catalogue, validation, execution, and nested/control-flow behavior.
- Our native Commands and Channel Points Redeems systems.
- Our own variables, conditions, data/state handling, event routing, and automation/runtime services.
- The dashboard and creator workflows that manage these native features.
- All native Twitch providers, OAuth, EventSub, chat, event normalization, and Twitch-backed triggers/actions.

**MUST REMOVE:** connections, clients, protocols, APIs, credentials, settings, endpoints, services, containers, deployment requirements, UI workflows, and runtime bridges that communicate with or require a separately installed/running Streamer.bot application.

**DO NOT:** delete, rename away, disable, replace with stubs, or regress any native remake feature merely because it resembles Streamer.bot or historically used Streamer.bot terminology. A reference to an Action, Trigger, Sub-Action, Command, Redeem, queue, variable, condition, or execution engine is not evidence of an external integration. Inspect actual imports, network calls, configuration, runtime wiring, and deployment behavior before classifying code for removal.

**Acceptance rule:** after P0, this application must still provide its own working native automation systems; it must simply operate with zero external Streamer.bot installation or communication. Tests must prove both sides: external integration is absent, and the native remake remains present and operational.

### P0 — Remove all Streamer.bot integration (highest priority; do this first)
- [ ] Inventory every remaining Streamer.bot reference, API/client, connection/configuration path, event/action bridge, UI screen, documentation item, installer/deployment setting, and test fixture.
- [x] Remove Streamer.bot runtime/client dependencies and all connection, authentication, polling, websocket, and compatibility code. Do not retain a fallback or optional integration.
- [x] Replace any functionality still coupled to Streamer.bot with the application's own runtime/native implementation where it is required by the MVP; otherwise remove it cleanly.
- [x] Remove Streamer.bot setup/status controls, settings, environment variables, secrets, health checks, and user-facing terminology.
- [x] Remove obsolete Streamer.bot tests and fixtures; add regression checks proving the shipped runtime and UI do not depend on Streamer.bot.
- [x] Update install/deployment configuration and docs so a fresh install has no Streamer.bot service, container, endpoint, or manual setup requirement.
- [ ] Run focused searches and tests; record any remaining historical references explicitly as migration notes only, not executable integration.

**Exit gate:** no executable Streamer.bot integration, dependency, configuration, UI workflow, deployment requirement, or active test contract remains. The application starts and operates independently.

### P1 — Complete and stabilize native Twitch integration
- [ ] Make Twitch OAuth connect/disconnect/reconnect and credential lifecycle reliable, with clear scopes, secure storage, refresh handling, and actionable failures.
- [ ] Make EventSub connection lifecycle robust: required subscriptions, optional subscription reconciliation, reconnect/resubscribe, duplicate delivery handling, and clean shutdown.
- [ ] Verify native Twitch chat send/reply, rate limits, delivery outcomes, and provider health end to end.
- [ ] Complete the required Twitch event/trigger coverage for the MVP, including chat, follows, subscriptions/gifts, cheers, raids, channel points, moderation/AutoMod, stream/channel lifecycle, and relevant community events supported by the current implementation.
- [ ] Ensure normalized Twitch events flow directly into the native runtime and Native Actions without an external automation host.
- [ ] Add focused contract/integration tests and a bounded live-connection verification procedure; distinguish mocked tests from real Twitch verification.

**Exit gate:** a creator can connect Twitch and receive supported events, execute native triggers/actions, and send chat messages without Streamer.bot or another automation host.

### P2 — Native Actions, Commands and Redeems
- [ ] Finish native action execution, validation, cancellation, queue visibility, and safe failure reporting.
- [ ] Complete command and channel-points redeem workflows using native Twitch events and APIs.
- [ ] Verify trigger-to-action paths end to end, including permissions and broadcaster identity boundaries.

### P3 — Dashboard and creator workflows
- [ ] Prioritize connection onboarding, event/subscription visibility, trigger/action authoring, command/redeem management, and operational diagnostics.
- [ ] Remove stale Streamer.bot language and ensure empty/error/loading states describe the native workflow.

### P4 — Installation, deployment and MVP release
- [ ] Simplify installation to the standalone application and its actual runtime dependencies.
- [ ] Verify clean deployment, upgrades, persistence, backups, and recovery without Streamer.bot.
- [ ] Run the consolidated regression suite at the milestone, fix blockers, and publish concise setup and troubleshooting docs.

### Execution rules
- Work on `develop`; keep `main` stable. Never use GitHub Actions.
- Complete P0 before spending further effort on lower-priority feature polish. Preserve useful native Twitch work; remove only Streamer.bot integration and obsolete coupling.
- After P0, prioritize P1 before expanding secondary integrations or cosmetic dashboard work.
- Batch verification at meaningful milestones. Never describe tests as passed unless they were executed; distinguish source-only checks, mocked tests, container tests, and live Twitch checks.
- Keep this priority section current. The historical implementation log below is retained for traceability and does not override this order.

---

### Enforce RFC3339 command-event timestamps
- Tightened Streamer.bot `FirstMessageTimestamp` validation to the RFC3339 wire format before parsing. ISO-8601 extensions accepted by Python (space separators, week dates, offset seconds, and comma fractions) no longer pass as provider timestamps.
- Retained calendar/time validation and timezone awareness; added focused rejection cases for the non-RFC3339 forms. Tests added but not executed in this remote GitHub editing session.

### Native Commands profile identity validation
- Hardened command-event profile resolution so malformed stored command IDs and labels (oversized values, surrounding whitespace, control characters, or Unicode surrogates) cannot participate in matching. A malformed provider-ID match still fails closed without falling back to a command label.
- Added focused regression coverage for malformed IDs and labels alongside a valid matching profile. Tests added; not executed in this remote GitHub editing session.

### Add historical Twitch session reliability summaries
- EventSub diagnostics now pair complete connected intervals and reconnect/outage intervals from the bounded transition history. They report completed session/outage sample counts, average completed session uptime, average completed outage duration, longest completed outage, and the number of transitions sampled. Open intervals remain represented by the separate live uptime/outage metrics.
- Adapter and provider-registry layers validate the aggregate fields before exposing them through provider health.
- Dashboard health now shows historical averages and outage frequency without including Twitch message content or account identifiers.
- Added EventSub aggregation, adapter projection, registry validation, and dashboard rendering regression coverage. Tests added but not executed in this remote editing session.

### Report live Twitch session uptime and current outage duration
- EventSub diagnostics now calculate current state duration from the latest persisted transition. Connected state exposes session uptime; every non-connected state exposes current outage duration. Invalid or unavailable transition timestamps produce null durations rather than fabricated values.
- Adapter and provider-registry layers validate and forward bounded duration values and the state timestamp.
- Dashboard provider health displays a readable session uptime or current outage duration alongside recent connection transitions.
- Added EventSub duration calculation, adapter projection, provider-registry validation, and dashboard rendering regression tests. Tests added but not executed in this remote editing session.

### Surface persisted EventSub connection reliability in provider health
- Provider adapter now projects the EventSub connection transition history, lifetime transition count, and history-storage state into its bounded diagnostics response. Provider registry forwards only a validated closed-schema subset, rejecting malformed state/category/timestamp records.
- Dashboard provider health shows transition totals, recent recoveries, history-storage status, and the latest connection-state change alongside existing recovery and delivery metrics.
- Added adapter, registry, and dashboard regression coverage. Tests added but not executed in this remote editing session.

### Surface persisted EventSub connection reliability in provider health
- Provider registry now forwards a bounded, closed-schema subset of EventSub connection transitions, lifetime transition count, and history-storage health. It rejects malformed state/category/timestamp records rather than forwarding arbitrary provider diagnostics.
- The provider health dashboard now shows transition totals, recent recoveries, history-storage status, and the latest connection-state change alongside existing recovery and delivery metrics.
- Added provider-registry validation and dashboard source-contract regression coverage. Tests added but not executed in this remote editing session.

### Persist Native Twitch chat delivery metrics across restarts
- The default Native Twitch sender now loads and atomically persists aggregate delivery counters in `twitch-chat-delivery-metrics.json` under the runtime data directory. Writes use a private 0600 temporary file, fsync, and atomic replacement.
- Startup accepts only a bounded regular private file with the exact counter schema, non-negative bounded integers, and a consistent attempts/outcomes total. Missing, malformed, oversized, unsafe-permission or inaccessible storage starts from zero.
- Metrics persistence is best-effort: filesystem errors never change a Twitch delivery result. The adapter passes the runtime data path to the default sender; injected test/custom senders remain untouched.
- Added restart persistence, private file mode, corrupt-store, storage-failure isolation, and adapter path-wiring tests. Tests added but not executed in this remote editing session.

### Track and display Native Twitch chat delivery outcomes
- The Twitch chat sender now counts aggregate attempts and six terminal outcomes: sent, rejected, retryable failure, permanent failure, and unknown. Counters contain no message, account, or user identifiers.
- Adapter diagnostics expose bounded counters; provider registry forwards them only when all counters are non-negative bounded integers and their sum matches attempts.
- Provider health dashboard displays sent, rejected, retryable, failed, and unknown totals alongside the existing cooldown status.
- Added sender, adapter, registry and dashboard regression coverage, including malformed/inconsistent counter rejection. Tests added but not executed in this remote editing session.

### Finish provider-registry cooldown presentation wiring
- Corrected the dashboard source to consume the nested, allowlisted adapter diagnostic rather than an unavailable top-level field; provider registry is the actual source for this panel.
- Ensured cooldown text uses a real line break in the provider health card, and hardened both adapter and registry numeric bounds against arbitrarily large integer values before floating-point checks.
- Added oversized-integer regression cases and an assertion for the rendered line break. Tests added but not executed in this remote editing session.

### Complete Twitch chat cooldown health propagation
- Wired the cooldown from the actual Twitch chat sender through `NativeTwitchProviderAdapter.diagnostics()` and the provider registry's closed diagnostic schema. The provider registry health endpoint is the data source used by the dashboard panel; runtime-only health data alone was insufficient.
- Dashboard now reads the validated nested `adapter_diagnostics.chat_delivery_cooldown` value, showing either ready or a bounded remaining rate-limit delay.
- Added adapter, provider-registry, and dashboard regression coverage, including malformed/non-finite duration rejection. Tests added but not executed in this remote editing session.

### Verify provider cooldown health contract
- Added Native Twitch adapter regression coverage proving active cooldown time is rounded and bounded before entering runtime health, while non-finite timing data fails closed to an inactive zero-duration state.
- Dashboard and adapter coverage now exercise both sides of the rate-limit visibility path. Tests added but not executed in this remote editing session.

### Surface Twitch chat rate-limit cooldown in provider health
- The Native Twitch provider-health panel now displays an explicit chat-delivery state: ready or rate limited with the remaining cooldown in seconds.
- Dashboard rendering accepts only a boolean active flag and finite, bounded cooldown duration (0–24 hours); malformed diagnostics are omitted rather than breaking the wider health panel.
- Added dashboard source-contract coverage for the cooldown display and validation. Tests added but not executed in this remote editing session.

### Improve recovery from repeated Twitch chat rate limits
- When Twitch returns an explicit 429 without a usable `Retry-After` or `Ratelimit-Reset` header, the sender now applies bounded progressive local backoff (1, 2, 4 … up to 60 seconds) instead of repeatedly retrying at a fixed one-second interval.
- A confirmed successful chat acknowledgement resets the fallback backoff, allowing normal recovery after the rate-limit window clears. Provider-supplied valid delays remain authoritative; ambiguous transport outcomes are still never retried automatically.
- Added regression coverage for escalation, bounded-state reset after confirmed delivery, and fresh backoff after recovery. Tests added but not executed in this remote editing session.

### Preserve runtime policy diagnostics without weakening delivery identity checks
- Refined delivery validation to account for the runtime's intentional `provider="runtime"` results when safety, output permissions or provider availability block a send. These failures retain their actionable reason; they can never be mistaken for successful delivery.
- A confirmed `sent` result still requires the provider identity and destination platform to match, preventing a foreign or runtime-generated success from being reported as delivered.
- Added regression coverage for runtime policy failures and mismatched successful provider identity. Tests added but not executed in this remote editing session.

### Tighten Native Actions chat delivery confirmation
- Native `chat.send` and `chat.reply` now require the delivery result provider and platform to match the requested destination before reporting success; mismatched adapter results fail closed.
- Failed deliveries surface the provider's bounded diagnostic detail and explicit rate-limit retry delay in the sub-action failure record, while ambiguous outcomes remain failed and are never automatically resent.
- Added regression coverage for cross-provider delivery identity mismatches and actionable rate-limit diagnostics. Tests added but not executed in this remote editing session.

### Keep failure diagnostics visible after completion
- Recent terminal outcome cards now retain the last sub-action name/state and sanitized step-level error, so a quick failure remains diagnosable after it leaves the active-execution list.
- Added dashboard source-contract assertions for completed-job diagnostics. Tests added but not executed in this remote editing session.

### Expose individual sub-action failure details
- Native action progress now carries an optional bounded error field (240 characters) through the queue snapshot.
- Executor failures publish the safe, sanitized step-level failure message; unsupported and structured control-flow failures also close their progress record with an explicit terminal state.
- Active execution cards display the failing sub-action detail without exposing step configuration or chat arguments.
- Added queue bounds and execution sanitization regression coverage. Tests added but not executed in this remote editing session.

### Preserve provider origin through manual retries
- Explicitly confirmed retries inherit the original job's provider event type, keeping the execution trace intact across failed attempts.
- Regression coverage now asserts the retried job retains its original `channel.chat.message` origin. Tests added but not executed in this remote editing session.

### Trace Native Actions executions to provider events
- Native action queue records now retain the bounded provider event type that admitted each invocation, with strict validation and no chat message contents or delivery identifiers exposed.
- Actions dashboard active executions and recent terminal outcomes display the source event type, making Twitch trigger-to-execution tracing actionable.
- Added queue regression coverage for origin retention and malformed values. Tests added but not executed in this remote editing session.

### Surface Native Actions execution outcomes
- The authenticated queue snapshot API now supports an explicit `include_completed=true|false` query, preserving the lightweight active-only default and rejecting malformed/duplicate flags.
- Native Actions pending panel now displays the 12 most recent retained terminal outcomes alongside active executions, including completed, failed, cancelled, timed-out, unsupported and disabled results.
- Added regression coverage for API authentication/query contract and dashboard outcome rendering. Tests added but not executed in this remote editing session.

### Surface successful Native Actions dispatch in activity
- Headless runtime now records a bounded, content-free activity entry when a normalized provider event successfully admits one or more Native Actions. Empty matches and rejected dispatches do not create misleading activity entries.
- Added regression coverage for admission counts, no-match behavior, and exclusion of private chat text. Tests added but not executed in this remote editing session.

### Validate AutoMod held timestamps
- AutoMod action context now exposes `automodHeldAt` only for valid timezone-aware RFC3339 timestamps; malformed dates and timezone-free values are omitted.
- Added valid UTC/offset/fractional and invalid-date/timezone regression cases. Tests added but not executed in this remote editing session.

### Harden AutoMod action-context status handling
- AutoMod action-context construction now type-checks incoming status before supported-value membership, preventing malformed list/object EventSub values from raising `TypeError`.
- Added regression coverage confirming the event still routes while invalid optional status fields are omitted. Tests added but not executed in this remote editing session.

### Validate Twitch announcement color metadata
- Chat notification action-context construction now checks announcement color is a string before supported-value membership, safely ignoring malformed list/object payload values.
- Added regression coverage asserting the notification still routes and omits the invalid optional color. Tests added but not executed in this remote editing session.

### Harden Twitch notice metadata handling
- Dedicated Pay It Forward trigger matching now type-checks incoming `notice_type` before supported-value membership checks.
- Raid action context now safely normalizes malformed `raid_notice_type` values instead of risking an unhashable-value exception.
- Added malformed Pay It Forward notice regression cases. Tests added but not executed in this remote editing session.

### Reject malformed Guest Star event layouts
- Guest Star settings routing now validates the delivered `group_layout` type before supported-value membership checks, so malformed EventSub payloads fail closed rather than raising `TypeError`.
- Added regression coverage for list/object payload values. Tests added but not executed in this remote editing session.

### Validate Guest Star layout filter types
- Guest Star settings trigger matching now validates `group_layout` is a string before checking its supported values. Malformed list/object filters fail closed instead of raising `TypeError`.
- Added regression coverage for both malformed shapes. Tests added but not executed in this remote editing session.

### Fail closed on malformed Twitch subscription upgrade filters
- Validate the configured `upgrade_type` as a string before set membership. List/dict filter values now safely fail to match instead of raising `TypeError` during trigger routing.
- Added regression cases for list and object values alongside the existing invalid upgrade-type cases. Tests added; not executed in this remote GitHub editing session.

### Tighten Native Twitch follow timestamp validation
- Reused the corrected RFC3339 validator for normalized `channel.follow` events. This rejects malformed/non-RFC3339 timestamps consistently while retaining fractional seconds and timezone offsets.
- Added focused follow-event acceptance and rejection regression cases. Tests added; not executed in this remote GitHub editing session.

### Fix Native Twitch RFC3339 timestamp validation
- Corrected the timestamp pattern so numeric date/time components are matched as digits rather than literal backslash sequences. Native Twitch events with valid timezone-aware timestamps (including fractional seconds and numeric offsets) can now pass adapter validation.
- Expanded the focused shoutout cooldown timestamp regression to cover UTC, fractional-second UTC, and explicit timezone offsets. Tests added; not executed in this remote GitHub editing session.

### Native Actions clipboard shortcuts from row controls
- The categorized Native Actions right-click picker now closes on viewport resize or page scroll and removes both viewport listeners with its existing outside-click cleanup, preventing detached menus and listener leaks.
- Fixed nested bulk duplication so selecting a parent and one of its descendants creates independent copies without accidentally copying the descendant's new duplicate into the parent's clone.
- Native Actions now support Ctrl/Cmd+Z undo, Ctrl/Cmd+Y redo, and Ctrl/Cmd+Shift+Z redo from focused trigger/sub-action rows; text inputs retain native editing shortcuts.
- Extended keyboard copy/cut/paste target resolution to the full trigger and sub-action row, so shortcuts also work when focus is on a row's buttons or other non-editable controls, not only its reorder heading. Text inputs remain excluded.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Native Actions keyboard clipboard workflow
- Added Ctrl/Cmd+C, Ctrl/Cmd+X and Ctrl/Cmd+V for the focused trigger or sub-action row. Nested true/else branch steps resolve to their own sibling collection; paste inserts after the focused row, regenerates IDs through the existing clipboard model, and focuses the new row. Text inputs and editable controls retain their normal browser shortcuts.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Preserve focus after deleting Native Actions triggers
- Removing a trigger now focuses the next trigger, previous trigger, or trigger list when the final trigger is removed.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Preserve focus after deleting Native Actions sub-actions
- Deleting a step now focuses the next sibling, previous sibling, or parent container in that order. Removing the final top-level step moves focus to the sub-action list. Recursive rendering carries parent IDs so empty nested branches retain a useful focus target.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Preserve focus when duplicating Native Actions sub-actions
- Duplicating a sub-action now moves focus to the newly created copy after rerender. This keeps repeated authoring in context and works with regenerated IDs across copied nested branches.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Preserve focus after Native Actions drag-and-drop reordering
- Dragging a sub-action now restores focus to the moved step heading after the editor rerenders, so pointer-based reordering does not strand keyboard focus at the document root.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Preserve focus when moving Native Actions sub-actions
- The sub-action Move up/Move down controls now restore focus to the moved step heading after rerender, matching keyboard-arrow reordering and avoiding focus loss during repeated mouse or keyboard activation.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Add keyboard reordering for Native Actions triggers
- Trigger headings now support ArrowUp and ArrowDown to reorder the selected trigger, matching the sub-action keyboard workflow. Focus returns to the moved trigger after rerender and the supported shortcuts are exposed to assistive technology.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Preserve keyboard focus while reordering Native Actions triggers
- Trigger move-up and move-down controls now restore focus to the same trigger after rerender, using its stable ID. This complements the duplicate-trigger focus improvement and avoids forcing keyboard users to restart navigation after each reorder.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Improve Native Actions trigger duplication workflow
- Duplicating a trigger now restores keyboard focus to the newly created trigger heading after the editor rerenders, matching the sub-action insertion workflow and making repeated keyboard-driven authoring smoother.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Improve Native Actions sub-action insertion workflow
- The add-step handler now retains the created step identity and, after rerendering the editor, moves keyboard focus to that new sub-action's heading. This makes repeated keyboard-driven action authoring continue from the item just inserted rather than losing focus during rerender.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Improve keyboard focus recovery in Native Actions picker
- Pressing Escape in the categorized trigger/sub-action context menu now closes the menu and restores focus to the originating select control. This keeps keyboard navigation in the Actions editor instead of leaving focus on a removed menu element.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Improve Native Actions picker nested-category search
- Fixed right-click trigger/sub-action search so nested category labels are included when deciding whether a top-level category should be shown. Searching for terms such as “Channel Points” now reveals its Twitch category instead of incorrectly showing an empty result.
- Added a focused frontend source-contract regression. Test not executed in this remote GitHub editing session.

### Fix Native Actions context-menu listener lifecycle
- The categorized right-click trigger/sub-action picker now owns a single outside-click listener and removes it whenever the menu closes, including item selection and Escape. Previously each open/close cycle could leave document-level pointer listeners behind until a later outside click, accumulating stale handlers during normal editor use.
- Focused browser tests were not run in this remote GitHub editing session.

### Native Twitch cheer bits in chat Actions
- Chat trigger minimum/maximum bit filters and the `bits` action argument now read Twitch EventSub's nested `cheer.bits` value, while preserving compatibility with existing flat `bits` payloads.
- Added regression coverage for native cheer payloads and legacy compatibility. Tests added; not executed in this remote GitHub editing session.

### Native Twitch first-time chatter trigger compatibility
- Mapped Twitch EventSub's `chatter_is_first_time` field into the Actions `first_message` filter and `firstMessage` action argument, retaining the existing normalized `first_message` field as the preferred compatibility value.
- Added regression tests for EventSub matching, action context, and legacy-field precedence. Tests added; not executed in this remote GitHub editing session.

### Complete Native Twitch chat trigger payload alignment
- Updated the remaining generic chat message filters and command argument context builder to read normalized EventSub `message` payloads, with legacy `text` fallback. This closes two additional paths that could otherwise reject filter matches or omit parsed command variables from action arguments.
- Added regression coverage for message filters and command context. Tests added; not executed in this remote GitHub editing session.

### Fix Native Twitch chat trigger payload handling
- Fixed `chat.command` and `chat.message` length/word filters to consume the canonical normalized EventSub `message` field. Previously these paths read only the legacy `text` field, causing live chat commands to miss and configured message length filters to reject native chat events. Legacy `text` remains supported as a fallback.
- Added regression coverage for native EventSub payloads and legacy command compatibility. Tests added; not executed in this remote GitHub editing session.

### Fix native Twitch chat command action triggers
- Corrected `chat.command` routing to read the canonical normalized Twitch EventSub `message` field. Previously it only read the legacy `text` field, so live Twitch chat commands could never match saved Native Actions despite chat messages arriving. Kept the legacy field as a compatibility fallback.
- Added regressions for canonical EventSub payloads and legacy compatibility. Tests added; not executed in this remote GitHub editing session.

### Make Native Twitch runtime activation visible and remove legacy Streamer.bot navigation
- Removed the inactive optional Streamer.bot action/discovery links from Stream navigation and relabelled the workspace around Twitch and stream events.
- Added Start/Stop chatbot controls and live runtime status directly to the Dashboard, wired to the existing runtime endpoints and state gating. Updated capability/diagnostics copy to describe Native Twitch rather than Streamer.bot.
- Focused browser/backend tests not run in this remote GitHub editing session.

### Repair native settings dashboard metadata
- Removed retired Streamer.bot/platform settings from the Advanced settings help taxonomy and aligned all `next_event` settings to one shared apply description. This restores settings inventory and configuration overview API responses after the standalone Native Twitch migration.
- Added regression coverage for exact supported-setting help classification and consistent event apply metadata. Tests added; not executed in this remote GitHub editing session.

### Make overflow recovery cursor crash-safe at reward boundaries
- Corrected the durable batch cursor to advance only after an individual reward has been scanned/admitted. A Helix/API exception or shutdown during a reward no longer skips that reward after restart; previously completed rewards remain committed so the batch can continue fairly.
- Extended existing admission-failure and mid-page shutdown regressions to assert that the durable cursor remains unchanged. Tests added; not executed in this remote GitHub editing session.

### Persist Twitch redemption overflow rotation across restarts
- Added a dedicated durable last-reward cursor to the redemption status store (schema v6, with v5 and earlier migrations). Overflow recovery sorts reward IDs, resumes after the last committed batch, and persists the next cursor before scanning so repeated process restarts cannot pin recovery to the same first batch.
- Added store restart/migration coverage; the existing adapter regression now verifies subsequent batches wrap fairly. Tests added; not executed in this remote GitHub editing session.

### Prevent Twitch redemption overflow recovery from starving later rewards
- Bounded overflow recovery now rotates its starting reward between passes. Channels with more rewards than the per-run limit no longer repeatedly scan only the first batch; later rewards are reached on subsequent passes while the existing per-reward pagination and safety bounds remain intact.
- Added a regression covering a 25-reward catalog across consecutive 20-reward passes. Test added; not executed in this remote GitHub editing session.

### Prevent redemption recovery starvation
- Failed pending EventSub journal records are now retained but moved behind unattempted records after a recovery failure. This prevents a permanently conflicting early record from starving later deliveries when recovery uses a small bounded batch.
- Added a regression proving a conflicting first record remains pending while the next record is committed on the following pass. Test added; not executed in this remote GitHub editing session.

### Align redemption capability reporting with read-only reconciliation
- Updated native capability detection to report redemption reconciliation as supported when the broadcaster has `channel:read:redemptions`; the read-only worker no longer incorrectly advertises a manage-scope requirement.
- Added a capability regression for a connected read-only grant. Test added; not executed in this remote GitHub editing session.

### Allow read-only grants for redemption reconciliation
- Native redemption reconciliation performs a Helix GET only, so it now requires `channel:read:redemptions` rather than incorrectly requiring both read and manage scopes. Mutation operations continue to enforce their own manage-scope requirements.
- Added an adapter regression using a broadcaster grant with only the read scope and a successful Helix reconciliation response. Test added; not executed in this remote GitHub editing session.

### Align redemption recovery ordering regression with privacy-safe results
- Updated the older recovery-order test to assert the ordered outcome list and verify the raw EventSub delivery ID is absent, matching the already-implemented diagnostics contract.
- Confirmed the runtime file has no direct recovery-result consumer; the status-store API is consumed through its own recovery workflow. Test updated; not executed in this remote GitHub editing session.

### Verify redemption recovery preserves EventSub ordering
- Added a restart/recovery regression where a staged older status update is replayed after a newer terminal state has already committed. Recovery must acknowledge the stale delivery without regressing the stored status or retaining the pending journal entry.
- Test added; not executed in this remote GitHub editing session.

### Bound redemption identities on status updates
- Applied the same broadcaster-scoped 256-character redemption-key limit to status-update events as to initial reward execution, preventing oversized provider IDs from reaching persistence.
- Added a regression proving rejection happens before the status store is called. Test not executed in this remote editing session.

### Validate Twitch command reply identities at admission
- Added a fail-closed regression for malformed EventSub message IDs (control characters, overlong values and non-string values). Invalid reply parents are rejected before command queue admission.
- Test added; not executed in this remote GitHub editing session.

### Verify threaded command delivery at the outbound boundary
- Added a runtime regression that exercises command response delivery and confirms only the first chunk carries the triggering Twitch message ID; follow-up chunks do not reuse the thread parent.
- Test added; not executed in this remote GitHub editing session.

### Thread native Twitch command responses
- Native chat command admission now preserves the triggering EventSub message ID in the validated dispatch context. The first command/redeem response chunk is sent as a Twitch thread reply; later chunks remain ordinary messages to avoid splitting one response across multiple thread roots.
- Added service and runtime regressions for message-ID preservation. Tests added; not executed in this remote GitHub editing session.

### Lock native Twitch reply trigger semantics
- Added policy regressions for EventSub snake_case parent identity, case-insensitive bot-login matching, and direct replies to another viewer when the thread root happens to be the bot. This protects the boundary between direct reply targets and thread metadata.
- Tests added; not executed in this remote GitHub editing session.

### Native Twitch reply-to-bot detection
- Validated optional EventSub reply context and carried parent message/user metadata into the runtime chat envelope. Replies to the configured bot login now use the existing addressed-chat trigger policy, while preserving the original message ID for threaded outbound responses.
- Added EventSub normalization and runtime mapping regressions. Tests added; not executed in this remote GitHub editing session.

### Native Twitch addressed replies use message threads
- Native EventSub chat message IDs now survive normalization and are carried through the addressed-reply queue into the first Helix chat chunk as `reply_parent_message_id`. Subsequent chunks remain normal channel messages to avoid fragmenting a thread. Legacy five-field queued items remain consumable.
- Added focused coverage for reply-parent delivery and message-ID normalization. Tests added; not executed in this remote GitHub editing session.

### Suppress native Twitch bot chat echoes before dispatch
- Headless runtime now compares incoming native Twitch chat actor IDs with the dedicated bot OAuth identity and ignores the bot's own echoed messages before Native Actions and command/redeem admission. Identity lookup failures remain non-blocking for viewer chat. Added a focused regression; tests not executed.

### Fail closed instead of evicting durable delivery claims at capacity
- Durable dedupe no longer evicts the oldest provider delivery fingerprint when its bounded store is full. New claims receive an explicit capacity-exhausted rejection while existing replay-protection claims remain intact; the service reports backpressure without falsely marking the store corrupt/degraded. Updated the former eviction test and added service-level coverage; tests not executed.

### Surface durable dedupe retention exhaustion in readiness
- Persistence readiness now validates the durable dedupe retained/limit counters and warns when the bounded fingerprint store is already full. This makes the point at which the next admission evicts the oldest replay-protection claim visible to operators, rather than reporting healthy dedupe indefinitely. Added focused readiness tests; tests not executed.

### Lock in ambiguous Twitch delivery suppression across process restart
- Added a durable recovery regression for provider outcomes marked `unknown`: the event remains claimed after an ambiguous send and is suppressed by a newly constructed dispatch service using the same dedupe store. This prevents a process restart from turning uncertain external side effects into automatic duplicate sends. Tests added; not executed.

### Resume admitted dispatch backlog after a clean worker stop
- Split worker-generation shutdown state from queue backlog state. Runtime Start now fences only live/draining prior consumer generations, while allowing a cleanly stopped dispatch service to start fresh consumers for already-admitted work. This fixes a deadlock where queued work without active workers made Start permanently reject the very workers needed to drain it. Added focused backlog recovery tests; tests not executed.

### Finalize timed-out command/redeem worker generations before restart
- Added an explicit worker-shutdown-pending signal covering live threads, timed-out draining generations whose threads have since exited, and admitted backlog without consumers. Runtime Start now performs a zero-wait finalization attempt before creating a new worker generation, preventing stale lifecycle state from surfacing later as a partial startup failure. Added focused lifecycle tests; tests not executed.

### Wait for in-flight AI replies before disconnecting Twitch
- Runtime Stop now waits up to three seconds for the shared inference critical section to drain before disconnecting provider transports. The persistent reply worker may outlive Stop/Start, but an already-running generation can no longer lose its chat transport mid-send; a timeout keeps provider registration intact and shutdown pending. Added a focused busy-inference regression; tests not executed.

### Fence restarts when OBS transport shutdown is incomplete
- Native startup rollback now treats an OBS stop failure as an active transport, retaining the native Twitch registration instead of disconnecting it underneath any OBS callback path. Start also checks OBS manager ownership before creating a new session, so an unclosed OBS client cannot be silently replaced. Added a rollback regression; tests not executed.

### Preserve native provider during incomplete startup rollback
- Startup rollback now waits until command/redeem, Action scheduler and event-consumer workers are confirmed stopped before unregistering/disconnecting the native Twitch adapter. If any worker remains live, the adapter and registry entry are retained to prevent transport teardown underneath active work and to fence a fresh Start. Added a live-worker rollback regression; tests not executed.

### Defer provider disconnect until runtime workers exit
- Runtime Stop now retains native Twitch and compatibility provider registrations while command/redeem or Action workers remain active. This prevents tearing down provider transports underneath in-flight handlers; a subsequent Stop retries provider disconnection after worker shutdown completes. Added a live-worker regression; tests not executed.

### Report incomplete command-worker cleanup after native startup rollback
- Startup rollback now checks both the command/redeem worker-stop result and remaining worker count, and verifies that the Action scheduler actually reached its stopped state. Incomplete cleanup is surfaced in runtime diagnostics rather than silently treating rollback as complete; restart remains fenced by live command workers. Added a rollback regression; tests not executed.

### Release completed runtime event-consumer references on Stop
- Runtime shutdown now clears the event-consumer reference once the joined worker is confirmed dead, while retaining live worker references to continue blocking unsafe restarts. Added a focused regression for completed-worker cleanup; tests not executed.

### Make native Twitch startup transactional from OBS initialization
- Moved OBS event transport startup and native adapter construction inside the existing startup rollback boundary. If adapter construction or identity initialization fails after OBS starts, startup now stops OBS and leaves no half-started native provider. Added a focused constructor-failure regression; tests not executed.

### Recognize Twitch invalid_grant error descriptions
- The refresh handler now recognizes invalid_grant when Twitch supplies it in the message/error-description field as well as the structured error field. This fixes a mismatch in the existing invalid-grant regression fixture and ensures revoked refresh credentials are cleared. Added explicit message-field coverage; tests not executed.

### Classify transient Twitch authorization-code exchange failures
- Authorization-code exchange now treats HTTP 408/425/429 and 5xx responses as temporary service failures with a retryable connection message; permanent non-200 responses remain authorization errors. Added rate-limit and server-error regressions that verify response closure and no token persistence. Tests not executed.

## 2026-12-28 — Isolate legacy Streamer.bot screens from standalone runtime
- Moved Streamer.bot guarded-action and command/trigger discovery panels into clearly marked optional-integration references. Their controls are disabled, the navigation labels identify them as inactive, and dashboard code no longer initiates discovery.
- Retired the legacy discovery refresh API with an explicit 410 response while keeping native provider capability reporting internal to the runtime. Updated automatic-start logging to describe Native Twitch.
- Added focused UI/API regressions and an integrated native adapter test covering startup, EventSub chat ingress, command admission and Twitch chat egress. JavaScript and the new Python test source were syntax-checked, but the Python suite has not been executed because this editing session has no repository runtime/network access; live OAuth/chat delivery still requires an authorized running instance.

### Make transient Twitch revocation failures retryable
- Revocation now classifies HTTP 408/425/429 and server errors as transient, and sanitizes transport failures into the same retryable error category. Local tokens remain intact until Twitch confirms revocation. Updated the existing server-error regression and added rate-limit and timeout coverage; tests not executed.

### Fail closed on unreadable successful Twitch refresh responses
- A successful HTTP 200 refresh can rotate Twitch's refresh token before the response is consumed. If the bounded response reader fails (including oversized or interrupted bodies), the client now clears stale local credentials and requires reconnect rather than retaining a potentially invalid refresh token. Added an oversized-success-response regression; tests not executed.

### Preserve Twitch credentials for non-grant HTTP 400 responses
- Refresh handling now parses the bounded error body and clears local credentials only for explicit invalid_grant or Twitch's invalid-refresh-token message. Other HTTP 400 responses retain the current pair and report an application/request configuration error. Added a regression for invalid-client responses; tests not executed.

### Classify Twitch refresh endpoint failures
- Invalid-grant responses now clear the unusable bot token pair; rate limiting and server errors are classified as transient and retain credentials for a safe retry. Other rejected responses remain actionable OAuth errors. Corrected a legacy malformed user-ID fixture and added status-classification regressions; tests not executed.

### Clear stale Twitch credentials when local token persistence fails
- The post-refresh fail-closed guard now covers all exceptions during validation and atomic local persistence, not only OAuth protocol errors. A disk-write failure after Twitch rotates credentials therefore also attempts to remove the now-invalid old refresh pair. Added a storage-failure regression; tests not executed.

### Fail closed after an unvalidated Twitch refresh rotation
- Once Twitch accepts a refresh request, the old refresh token may be invalidated. If subsequent access-token validation or secure persistence fails, the client now clears the stale local pair rather than reporting a connected account with unusable credentials. Added a transient-validation regression; tests not executed.

### Bind refreshed Twitch credentials before persistence
- Refresh validation checks the previously authorized account ID before saving rotated credentials. Changed identity clears local credentials and never persists the unexpected pair. Added a pre-persistence regression; tests not executed.

### Standalone Native Twitch provider migration
- Made Native Twitch the only runtime startup path and migrated saved installations to native mode without discarding existing settings. Removed the Streamer.bot URL/provider selector and legacy connection editor; native bot/broadcaster OAuth, Twitch command prefix and channel ID remain. Native Helix viewer lookup is mandatory. OBS stream-state reconciliation now runs directly over OBS WebSocket after native Twitch connects. Added focused settings-migration, dashboard-contract and runtime-selection regressions; tests have not yet been executed.

### Validate Twitch account identity at token persistence
- Twitch OAuth validation and token-store reads/writes now enforce numeric user IDs and Twitch login syntax (1–25 ASCII letters, digits or underscores). Malformed identities are rejected before credentials are persisted or trusted at runtime. Added malformed-identity regressions; tests not executed.

### Serialize Twitch authorization exchanges with token lifecycle
- Authorization-code exchange now shares the refresh/revocation lock. A callback can no longer race a refresh-token rotation or recreate a token pair after a concurrent revoke-and-clear has begun. Added a threaded lock regression; test not executed.

### Validate Twitch OAuth PKCE transactions at consumption
- OAuth callback transaction consumption now requires the exact persisted schema and a bounded RFC 7636-compatible verifier, and rejects/removes malformed transactions before token exchange. Cross-session callbacks still leave the rightful session's transaction untouched. Added corruption regressions; tests not executed.

### Queue policy reconfiguration is fenced during cancellation finalization
- Extended the blocked-journal cancellation regression to prove both single-queue and batch policy changes are rejected while a pending job retains its running-capacity reservation in `finalizing`. This guards against replacing queue state while terminal persistence is unresolved; test not executed.

### Archive terminal-conflict and active-state regression coverage
- Added regressions proving conflicting terminal snapshots fail closed without replacing the durable archive, and stale pending snapshots cannot downgrade a running tombstone. Existing synchronization behavior was retained; tests not executed.

### Compare archive timestamps as UTC instants
- Replaced lexical string ordering in external archive merges with parsed UTC timestamp comparison. Valid ISO representations with different separators/offset notation can no longer make an older timestamp appear newer. Added a mixed-representation regression; test not executed.

### Monotonic external idempotency tombstones
- Archive synchronization now merges statuses monotonically: pending cannot replace running, and stale local snapshots cannot roll terminal tombstones back to active states. Conflicting terminal outcomes fail closed; timestamps retain the later value. Added stale-snapshot regression; test not executed.

### Clock-rollback-safe idempotency archive exports
- Archive synchronization and export now keep `exported_at` at or after every retained record's `updated_at`, including previously installed archive history. This prevents valid monotonic journal transitions from producing exports rejected as future-dated after wall-clock rollback. Added a verification regression; test not executed.

### Clock-rollback-safe journal transitions
- Ordinary invocation state transitions now preserve per-record timestamp order when the system clock moves backwards, matching startup recovery and acknowledgement behavior. Added a pending-to-running restart regression; test not executed.

### Strict exported archive verification
- Archive verification now applies canonical idempotency-key and identifier validation before accepting checksummed exports. A recomputed checksum can no longer legitimize padded, control-bearing or unencodable identities. Added a verification regression; test not executed.

### External idempotency archive identity hardening
- Configured archive synchronization now applies the same canonical UTF-8/control/whitespace validation to job, action and queue IDs as the primary journal. This prevents a checksum-valid but malformed archive from being silently propagated during future writes. Added a tampered-archive regression; test not executed.

### Canonical interrupted-invocation review identifiers
- Operator acknowledgement now applies the journal's canonical identifier validation to selected job IDs, rejecting padded, control-bearing and unencodable values before lookup. Added focused input regressions; tests not executed.

### Clock-rollback-safe journal recovery
- Startup recovery and confirmed restore now preserve each record's timestamp ordering when the system wall clock moves backwards. Added a regression proving recovery remains strictly readable across a large clock rollback; test not executed.

### Canonical Action identifiers at admission
- Action queue submission now rejects padded identifiers, Unicode controls and unencodable surrogate code points before creating a job. Journal metadata validation applies the same canonical whitespace rule during writes and recovery. Added admission and recovery regressions; tests not executed.

### Durable journal identifier validation
- Journal writes and document recovery now reject control characters and unencodable surrogate code points in job, action, and queue identifiers. Added focused persistence regressions; tests not executed.

### Monotonic Action scheduler shutdown
- Repeated shutdown calls can no longer downgrade an existing cancellation shutdown into a graceful drain. A later cancellation request can still escalate a graceful shutdown. Added a concurrent blocked-journal regression; test not executed.

### Unicode-safe durable idempotency identities
- Queue and journal idempotency validators now reject all Unicode Cc control characters, not only ASCII controls, while preserving valid Unicode identifiers. Added C1-control regressions for both admission and journal persistence; tests not executed.

### Atomic Action terminal-outcome fencing
- Worker terminal-outcome selection now occurs in the same scheduler critical section that marks the job `finalizing`. This closes the interval where a completed result could be selected, then a late cancellation accepted before the finalization fence. Added a journal-blocking regression verifying cancellation is rejected after the terminal outcome is fenced; test not executed.

### Durable idempotency key canonicalization
- The invocation journal now enforces the queue's canonical bounded UTF-8 idempotency-key contract when writing, loading and looking up records, including external archive validation. Added focused rejection and Unicode round-trip regressions; tests not executed.

### Shutdown timeout numeric validation
- Shutdown now normalizes timeout values through a finite float conversion before changing scheduler state. This rejects integers too large to represent as a float, NaN, infinity, booleans and negative values consistently with submit-time timeout validation. Existing focused regression covers the oversized integer case; tests not executed.

### Pause-and-clear cancellation lock safety
- `pause(clear_pending=True)` now reserves queue capacity with a `finalizing` state, performs durable cancellation writes outside the scheduler condition lock, and publishes cancellation only after persistence. Added a blocking-journal regression for observer responsiveness and capacity reservation. Test added; not executed.

## 2026-12-28 — Retain queue slots during pending cancellation persistence

- Pending jobs removed from the pending deque now occupy a running-slot reservation while their durable cancellation transition is being written. The reservation is released only after the terminal state is published, covering direct cancel, clear-pending, and shutdown cancellation paths.
- Added a blocking-journal regression proving same-action queue admission remains bounded while cancellation persistence is in flight. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Reserve Action queue capacity through terminal persistence

- Queue admission now counts `finalizing` invocations against an action's reserved capacity, including when the invocation is finishing in a different named queue. This aligns capacity accounting with the scheduler's action-wide concurrency fence and prevents a slow journal terminal write from temporarily allowing excess admissions.
- Added a cross-queue regression test. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Prune interrupted Action invocation records

- Added the durable-recovery terminal state `interrupted` to scheduler history pruning. Previously interrupted invocations were treated as non-prunable, allowing recovered interrupted jobs to permanently consume the bounded in-memory history and eventually block new admissions.
- Extended the retention regression to include interrupted outcomes. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Keep queue observers responsive during pending-job cancellation

- Moved durable journal writes in `clear_pending()` outside the scheduler condition lock. Jobs are first reserved as `finalizing`, then each cancellation is persisted and published, so slow storage cannot block queue snapshots or unrelated scheduler coordination.
- Added a regression that holds the journal write open and verifies snapshots remain responsive while cancellation is pending. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Align native Action dispatch fixtures with broadcaster binding

- Updated Twitch delivery fixtures in the Action service tests to include the explicit account/channel binding now required for durable delivery idempotency. Kept the dedicated negative cases for missing and mismatched account identities unchanged.
- Test fixtures updated; tests not executed in this remote GitHub editing session.

## 2026-12-28 — Require broadcaster binding for native Action deliveries

- Native Action dispatch now rejects Twitch events with a real provider delivery ID unless the normalized account identity matches the channel/broadcaster identity. This keeps the durable action idempotency key authoritative and prevents redeliveries from bypassing deduplication when account scope is absent or mismatched.
- Added a focused service regression for missing and mismatched account bindings. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Freeze validated dispatch context before admission

- Native dispatch now snapshots its bounded JSON context immediately after validation and before writing the durable delivery claim. Worker payloads therefore match the exact data that passed validation and size checks, even if a caller mutates nested input objects concurrently or after submission.
- Added a regression proving nested caller mutations after admission cannot alter the queued event. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Include channel identity in native AI command context

- Added the broadcaster channel ID to the allowlisted JSON data supplied to native command/redeem AI generation and dashboard preview. Creator prompts can now use channel context without interpolating provider data into trusted instructions.
- Extended execution and preview regressions to assert the channel ID remains in the untrusted event-data message. Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Cover chained EventSub handoff backoff

- Added a worker-level regression that drives two consecutive reconnect handoffs and asserts the delay grows from one to two seconds rather than allowing immediate replacement-session churn.
- Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Cover chained EventSub handoff backoff

- Added a worker-level regression that drives two consecutive reconnect handoffs and asserts the delay grows from one to two seconds rather than allowing immediate replacement-session churn.
- Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Back off chained EventSub reconnect handoffs

- A replacement WebSocket that immediately requested another handoff bypassed the normal reconnect delay and could repeatedly cycle through connect/welcome without backoff.
- Chained handoff requests now use the same capped exponential delay as transport failures, resetting only when the prior established session had remained stable for at least 30 seconds.
- Focused tests not executed in this remote GitHub editing session.

## 2026-12-28 — Verify EventSub reconnect backoff stability

- Added a deterministic worker-level regression covering the complete backoff lifecycle: initial connection failure, a short-lived session retaining exponential backoff, and a session stable for 30+ seconds resetting the next retry delay.
- Expected progression is asserted as 1s → 2s → 1s; test added but not executed in this remote GitHub editing session.

## 2026-12-28 — Stabilize EventSub reconnect backoff

- EventSub no longer resets exponential reconnect backoff immediately after a successful welcome/reconciliation. Rapidly flapping sessions therefore retain their accumulated delay instead of retrying at the minimum interval forever.
- Backoff returns to its initial value only after an established session has remained active for at least 30 seconds; applies to normal transport failures and failed reconnect handoffs.
- Existing reconnect tests were reviewed for this lifecycle change. Tests not executed in this remote GitHub editing session.

## 2026-12-28 — Cover provider settings compare-and-set conflicts

- Added an HTTP-level regression for the bulk settings endpoint: a stale provider-field snapshot returns HTTP 409 with the exact conflicting key and leaves the newer saved value untouched.
- This locks in the structured conflict response consumed by the connection editor; no production behaviour changed in this follow-up.
- Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Repair connection-settings conflict handling

- Corrected literal escaped newline sequences in the provider connection save handler that made the JavaScript invalid around its stale-save/read-back branch.
- The generic settings compare-and-set endpoint now returns structured `conflict_keys` alongside its existing human-readable 409 error, allowing the connection editor to identify exactly which provider fields changed.
- Focused verification not executed in this remote GitHub editing session.

## 2026-12-28 — Recheck EventSub keepalive immediately before socket reads

- The EventSub worker previously checked the keepalive deadline before running pending-history and notification-admission callbacks. Slow host callbacks could consume the remaining deadline and still allow another WebSocket read. The worker now rechecks session ownership and samples monotonic time immediately before socket I/O, expiring at the exact boundary.
- Added a regression where notification retry work reaches the deadline; adjusted fake-clock expectations for the additional pre-read sample. Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Correct EventSub keepalive boundary regression clock

- Corrected the exact-deadline test to supply all four monotonic clock samples taken by the serve loop during initialization and its first iteration. This ensures the test reaches the intended keepalive timeout assertion rather than exhausting its fake clock during scheduler setup.
- Test correction added; not executed in this remote GitHub editing session.

## 2026-12-28 — Enforce EventSub keepalive deadline at its exact boundary

- The socket worker previously used a strict greater-than check, allowing one extra read-poll interval after the server's advertised keepalive deadline. It now expires the session when elapsed time reaches the deadline, before another socket read.
- Added a focused regression proving the exact-boundary timeout prevents further socket I/O. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Keep Twitch cooldown activity consistent with displayed time

- Fixed a small health-reporting edge case: a positive cooldown under 0.05 seconds rounded to `0.0` while still marked active. The sender now reports a minimum 0.1 seconds whenever a cooldown remains active, keeping dashboard state and displayed duration consistent.
- Added a focused regression for the sub-0.05-second boundary. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Keep malformed chat cooldown diagnostics from invalidating Twitch health

- Fixed a contract mismatch between provider health sanitization and the dashboard validator: malformed/missing cooldown timing previously became `null`, which caused the dashboard to reject the entire native Twitch health payload. Invalid optional cooldown data now safely degrades to inactive/zero while valid sender cooldowns remain unchanged.
- Extended the adapter regression for non-finite, null and missing timing. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Validate native Twitch chat cooldown health contract

- The dashboard now validates the sender cooldown snapshot before rendering it: `active` must be boolean and `remaining_seconds` must be a finite number between zero and one day. Malformed provider diagnostics can no longer be silently presented as an inactive/unknown cooldown or pass unbounded values into the UI.
- Added a focused dashboard contract regression. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Preserve native Twitch health fields through dashboard validation

- Fixed a dashboard data-loss bug: the health validator checked and rendered chat cooldown, EventSub revocation history and recovery-history storage, but its normalized return object dropped those fields. As a result, those panels silently showed inactive/empty/unknown values despite valid API data.
- The normalized health object now carries all three fields through to rendering; added a focused source-contract regression. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Parse Twitch rate-limit headers case-insensitively

- Twitch HTTP header names are case-insensitive, but the chat sender previously queried Retry-After and Ratelimit-Reset with exact casing. Standard requests responses hide this issue; plain-dict/custom adapters with lowercase header keys silently lost useful cooldown timing.
- Added a case-insensitive header accessor and regressions for lowercase/uppercase Retry-After and lowercase Helix reset headers. Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Separate Twitch EventSub handshake and read timeouts

- Raised the initial WebSocket connection/upgrade budget to 10 seconds, then switches the established socket to the existing 250 ms polling timeout. Previously the same 250 ms timeout governed DNS/TCP/TLS/HTTP upgrade, making native EventSub startup and reconnects unnecessarily fragile on ordinary network latency.
- Added a focused regression asserting the handshake timeout and post-connect read timeout independently. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Verify Twitch bot reconnect after revocation

- Added an HTTP-level lifecycle regression that revokes a real stored bot grant through the disconnect route, then immediately starts the native browser OAuth route with the same client. It asserts the old token is cleared and the fresh 303 targets Twitch authorization with the configured client, local callback, code flow and `force_verify=true`.
- Test added; not executed in this remote GitHub editing session. Live browser consent remains a deployment acceptance check.

## 2026-12-28 — Fail closed on incomplete user-global-variable identity

- Native user-global-variable update triggers now require a bounded, non-empty provider platform and actor ID in the event identity before matching. Previously any mapping (including an empty mapping or malformed IDs) could pass when no identity filters were configured.
- Added focused regressions for missing, empty, control-character, wrong-type and overlong identity fields, plus a valid-identity positive case. Tests were added but not executed in this remote GitHub editing session.

## 2026-12-28 — Guard native Twitch OAuth dashboard wiring

- Added a focused dashboard contract test requiring both visible bot Connect controls to remain native GET forms to `/api/v1/twitch/oauth/start` and prohibiting the obsolete AJAX endpoint/helpers from returning to the app script.
- Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Remove obsolete JavaScript Twitch OAuth flows

- Removed the unused primary-connect and bot-connect JavaScript helpers, including the old authenticated POST `/api/v1/twitch/oauth/connect` request and client-side authorization URL redirect. Both visible connect buttons remain native GET forms to `/api/v1/twitch/oauth/start`; status refresh and disconnect actions are unchanged.
- Bumped the app.js cache key. Static checks confirmed exactly two native OAuth forms and no legacy connect endpoint/helper references. Live browser/Twitch verification remains pending.

## 2026-12-28 — Cover native Twitch bot browser OAuth start

- Added an HTTP-level regression test for the unauthenticated browser navigation entry point: it must issue a 303 to Twitch, set the browser-bound HttpOnly/Lax session cookie, create PKCE state, use the local callback URI and request consent verification.
- This specifically guards against a connect control that merely returns to the dashboard instead of entering Twitch authorization. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Require explicit provider delivery confirmation in Commands & Redeems

- Native dispatch now understands the provider-neutral DeliveryResult contract: only status "sent" commits cooldown/rate accounting. Rejected/retryable/permanent failures are blocked, and "unknown" is classified as an ambiguous handler failure so the delivery claim remains held and cannot be replayed.
- Existing legacy handler semantics remain compatible (`False` declines; normal `None` completion remains successful); typed provider results are evaluated by explicit status rather than object truthiness.
- Added focused regression coverage for all DeliveryResult statuses and legacy return values. Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Parse standard HTTP-date Twitch cooldown hints

- Native Twitch chat now accepts both delta-seconds and the HTTP-date form permitted by Retry-After. Date values must include a timezone and resolve to a future delay no greater than 24 hours; stale, malformed and unbounded values remain unscheduled, preserving the existing Helix reset fallback and fail-safe behavior.
- Added focused regression coverage for valid, stale and overlong HTTP-date values. Tests were added but not executed in this remote GitHub editing session.

## 2026-12-28 — Persist EventSub revocation audit history

- Extended the existing atomic Twitch connection-history document to schema v9 with a bounded 32-entry EventSub revocation section. Revocation reason, event family/type, recovery classification and resolved timestamp are validated on load and survive process recreation; successful targeted recovery persists the resolved state. Unknown Twitch revocation reasons are normalized to a safe `unknown` classification before writing so future/unsupported reasons cannot poison history restoration.
- Added a recreation/resolution persistence regression test and updated the schema-version assertion. Tests were added but not executed in this remote editing session.

## 2026-12-28 — Resolve stale EventSub revocation warnings after recovery

- When a targeted optional-subscription recovery is confirmed enabled, the transport now marks matching revocation audit entries as resolved with a completion timestamp. Runtime health carries the normalized resolution fields; the dashboard retains the historical entry as “Resolved · subscription restored” but suppresses its retry button. Failed or still-unavailable subscriptions remain active and retryable. This preserves audit history without leaving stale active warnings after successful repair.
- Added focused transport, provider-health and dashboard contract assertions. Tests were added but not executed in this remote editing session.

## 2026-12-28 — Show live EventSub revocation recovery progress

- Runtime health now correlates each recent optional-subscription revocation with its current retry state and bounded attempt count, plus the latest recovery outcome when available. Dashboard revocation entries show not queued/scheduled/queued/running/blocked/exhausted/stopped, attempts and the latest recovered/failed/blocked result alongside the targeted retry action.
- Added provider and dashboard contract assertions for the live progress fields and labels. Tests were added but not executed in this remote editing session.

## 2026-12-28 — Add targeted recovery controls to EventSub revocations

- Each recent optional-subscription revocation with an operator-remediable reason now gets a targeted dashboard action. After restoring Twitch account or moderator permissions, an operator can retry only the affected family/event type through the existing authenticated EventSub recovery endpoint; the existing scheduler still checks that the subscription is currently unavailable and that the live session is ready before queueing work. Required chat revocations remain excluded because they terminate the session and need the existing reconnect/recovery path.
- Updated revocation classification regression expectations and added a dashboard contract test for the targeted recovery request. Tests were added but not executed in this remote editing session.

## 2026-12-28 — Add actionable EventSub revocation recovery classification

- Twitch OAuth callback parsing now accepts and validates Twitch's successful-grant `scope` parameter while retaining strict duplicate/unknown-parameter rejection; the token response remains the authority for granted permissions. Added focused parser tests (not executed in this remote editing session).


- EventSub revocation history now classifies each known Twitch reason into a bounded recovery action: reauthorize the account, restore subscription or moderator access, update the subscription version, automatic retry for beta maintenance, or manual review for unknown reasons. Runtime health exposes only this allow-listed action alongside the existing sanitized event family/type/status summary.
- Dashboard revocation entries now show the recommended next step, distinguishing the beta-maintenance auto-retry path from permission and configuration work that requires operator intervention. Added focused provider and dashboard contract assertions; tests were not executed in this remote editing session.

## 2026-12-28 — Surface EventSub subscription revocations

- Settings inventory now classifies the native Twitch viewer-lookup feature flag, and diagnostics initializes event-consumer failure summaries before assembling the health response. Twitch OAuth callback validation now reports its bounded, non-secret validation reason and separates callback-query parsing from browser-cookie validation. Focused tests remain pending; not executed in this remote editing session.


- Native Twitch runtime health now exposes a bounded summary of recent EventSub subscription revocations (family, event type and revocation status only). The dashboard shows the count and a recent-revocations section so operators can spot revoked follow/subscription/chat event feeds alongside the existing retry controls. Subscription IDs and other transport identifiers are excluded.
- Added provider-health and dashboard contract assertions. Tests were added but not executed in this remote editing session.

- Twitch OAuth callback failures now emit stage and exception-class diagnostics without logging authorization codes, state, PKCE verifiers, tokens, or provider response bodies.

## 2026-12-28 — Expose active Twitch chat cooldown to operators

- TwitchChatSender now exposes an identity-free cooldown snapshot containing only active state and bounded remaining seconds. The Twitch provider adapter includes a sanitized `chat_delivery_cooldown` object in runtime health, and the dashboard displays whether chat delivery is cooling down and the approximate remaining time.
- Added focused sender and adapter tests, including malformed-duration sanitization. Tests were added but not executed in this remote editing session. The provider-side cooldown remains the safety gate; no generic action runner is automatically replayed.

- Twitch bot OAuth start now relies on the local-only Host boundary rather than requiring a Referer header, avoiding browser/privacy-policy blocks on the native login navigation.

## 2026-12-28 — Enforce Twitch chat provider cooldown locally

- TwitchChatSender now stores a monotonic account-sender cooldown after an explicit HTTP 429 with a valid provider delay. Subsequent sends during that window are rejected locally with the remaining bounded `retry_after_seconds`; no additional Helix POST is made. The gate is thread-safe and does not sleep worker threads. This gives upstream dispatch code a structured delay while preventing repeated requests from hammering a rate-limited endpoint.
- Added a focused regression assertion that a second send during cooldown never reaches the HTTP session. Tests were added but not executed in this remote editing session. The generic queue scheduler still does not persist or reschedule arbitrary provider results; this change provides the safe provider-side guard meanwhile.

## 2026-12-28 — Carry provider cooldowns as typed delivery metadata

- Extended the provider-neutral `DeliveryResult` contract with optional `retry_after_seconds`, restricted to finite 0–86,400 second delays on `retryable_failure` outcomes. Native Twitch chat now supplies this field from validated `Retry-After` or `Ratelimit-Reset` headers, while preserving the human-readable detail and safe ambiguous-send behavior.
- Added contract validation and sender regression assertions for valid, missing, malformed, unbounded and status-incompatible retry hints. Tests were added but not executed in this remote editing session. The dispatch retry scheduler still needs to consume this field before it can schedule at the provider-requested time.

## 2026-12-28 — Respect Twitch chat rate-limit cooldown hints

- Native Helix chat delivery now reads a bounded numeric `Retry-After` delay, falling back to Twitch's epoch-based `Ratelimit-Reset` header. The retryable 429 result includes a sanitized approximate cooldown; invalid, negative, or excessively long header values fall back to a generic provider-cooldown instruction.
- Added focused tests for both header formats and malformed/unbounded values. Tests were added but not executed in this remote editing session.

## 2026-12-28 — Distinguish Twitch chat authorization from message rejection

- Native Helix chat HTTP 403 responses now classify as permanent authorization/configuration failures with actionable guidance to verify the selected account and chat permissions. HTTP 400/422 remain message/content rejections; 429 remains retryable; transport timeouts and server errors after POST remain ambiguous to prevent duplicate public messages.
- Updated focused sender tests for the revised classification. Tests were added/updated but not executed in this remote editing session.

## 2026-12-28 — Surface safe-retry grant lifecycle health

- Dispatch diagnostics now prune expired retry grants and expose bounded aggregate counts for active grants, grants expiring within 60 seconds, next expiry, total expirations, and capacity evictions. No event identities or payloads are added to health output.
- Dashboard dispatch health displays these lifecycle metrics and raises an attention warning when grants are close to expiry. Added focused contract assertions; tests were not executed in this remote editing session.

## 2026-12-28 — Show the cause of safe dispatch retries

- Safe-retry grants now retain the bounded original failure outcome, and the dashboard identifies random-value storage failures separately from other pre-handler failures. This helps operators repair the actual cause before replay; provider delivery IDs remain confined to the authenticated retry operation.
- Added focused dashboard/service contract assertions. Tests were added but not executed in this remote editing session.

## 2026-12-28 — Keep history current after safe replay

- After a safe retry is accepted, the dashboard now reloads the current dispatch-history page as well as profile diagnostics, removing stale recovery affordances and showing the latest recorded outcome without requiring a manual refresh.
- Added a focused dashboard contract assertion. Tests were added but not executed in this remote editing session.

## 2026-12-28 — Explain dispatch outcomes and recovery state in history

- Dispatch history now gives operators a concise explanation for each known outcome and distinguishes live safe-retry grants from manual-review and no-retry states. Only an unexpired candidate confirmed by the runtime enables the direct safe-retry action; dispatched or handler-failed events are never presented as safe to replay.
- Added focused dashboard contract assertions. Tests were added but not executed in this remote editing session.

## 2026-12-28 — Verify automatic Twitch redemption journal recovery

- Added focused adapter regression coverage proving the periodic reconciliation cycle invokes durable journal retry and reports a degraded state while records remain pending; successful draining remains healthy.
- Tests were added but not executed in this remote editing session.

## 2026-12-28 — Automatically retry durable Twitch redemption journal

- Integrated the bounded durable redemption-delivery journal retry into the existing periodic reconciliation worker. Pending records are retried alongside EventSub queue and overflow recovery, without requiring an operator to open the dashboard; unresolved journal entries keep reconciliation health degraded for visibility.
- Retry work remains bounded by the store's 1,024-record batch limit and respects provider shutdown boundaries. Code updated; automated tests and live Twitch verification have not been run.

## 2026-12-28 — Return Twitch OAuth directly to the dashboard

- Successful, denied and failed Twitch callbacks now return the browser to the dashboard rather than leaving a JSON response page. The dashboard displays the outcome and refreshes the account connection statuses.
- Added Docker environment passthrough for callback URL and cookie Secure policy, documented both in `.env.example`, and allowed private LAN IP callback hosts while rejecting public hosts.
- Added focused coverage for private-LAN callback URI validation. Tests and live Twitch/browser verification have not yet been run.

## 2026-12-28 — Support server-managed Twitch OAuth application credentials

- Passed `TWITCH_CLIENT_ID` and `TWITCH_CLIENT_SECRET` from the private host `.env` into the backend container, matching the existing secure environment-credential reader. Operators can configure the Twitch developer application once without entering secrets in the dashboard.
- Documented the two environment variables in `.env.example` and clarified that the dashboard credential editor is application-owner setup; account holders use the OAuth Connect buttons.
- No credentials were added to the repository. Backend/browser verification remains pending.

## 2026-12-28 — Keep Twitch account connect actions accessible\n\n- Bot, broadcaster and moderator OAuth buttons remain clickable before Twitch application credentials are configured. Each action checks setup on click and guides the operator directly to the Client ID/Secret fields when setup is incomplete; buttons remain disabled only when the corresponding grant is already connected with its required scopes. Browser verification pending.\n\n## 2026-12-28 — Add a prominent Twitch connection entry point\n\n- Added a primary Connect to Twitch card at the top of Stream connection settings. It checks whether Twitch application credentials are configured, directs the operator to the credential fields when missing, and starts the existing bot-account OAuth flow when ready. It reports an existing bot grant and reminds the operator that broadcaster authorization is separate. Browser verification pending.\n\n## 2026-12-28 — Refresh Twitch cursor recency on checkpoint replay

- Corrected LRU retention so replaying an active reward checkpoint refreshes its cursor position even when the pagination offset is unchanged, while avoiding a disk write when the cursor is already most-recently-used and its offset is unchanged. This prevents active rewards from being evicted merely because their offsets did not advance.
- Added a regression test that replays an unchanged cursor at capacity, then inserts another reward and verifies the active cursor survives. Test added; not executed in this remote GitHub editing session.

## 2026-12-28 — Bound Twitch reconciliation cursor retention

- Prevented the per-reward reconciliation cursor map from exceeding its 1,000-entry schema limit. When a reward cursor is updated it moves to the newest position; adding a reward at capacity evicts the least-recently-used cursor before persistence, keeping the state file readable while preserving active reward progress.
- Added a regression test that starts at capacity, inserts a new reward cursor and verifies least-recently-used eviction and retention of an active reward cursor. Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Normalize lowercase UTC timestamps in status ordering

- Fixed redemption status timestamp comparison to normalize a trailing lowercase `z` as UTC, matching the native dispatch boundary's accepted ISO-8601 forms. This prevents a valid lowercase-Z update from being misclassified as unordered and ignored behind a newer timestamp.
- Added a regression test proving older updates remain stale across mixed lowercase/uppercase UTC suffixes. Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Validate Twitch redemption status update timestamps

- The native redemption-status synchronization boundary now accepts only valid ISO-8601 timestamps with explicit timezone offsets when `updated_at` is supplied. Invalid, date-only and timezone-naive values are rejected before the status store is called; empty timestamps remain supported for unordered legacy updates.
- Added focused regression cases. Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Validate Twitch redemption timestamps at dispatch

- The native reward-dispatch boundary now rejects malformed and timezone-naive non-empty `redeemed_at` values before they enter templates, AI context or history. Empty timestamps remain tolerated for legacy/provider-neutral callers; native EventSub normalization continues to own required-field enforcement.
- Added regression cases for malformed, naive and date-only values. Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Validate command first-message timestamps

- Streamer.bot `Command.Triggered` first-message timestamps now require valid ISO-8601 values with an explicit timezone; malformed and timezone-naive values are rejected before entering command context.
- Added regression coverage for malformed, naive, UTC and offset timestamps. Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Support generic Twitch subscription envelopes

- Added `channel.subscription` to the native Action projection branch and normalized its `data.event_type` subtype once for identity, anonymity, gift counts, message fields and lifecycle flags.
- Added regression coverage for generic-envelope resubscription, anonymous community gifts, end events and both upgrade variants. Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Keep subscription lifecycle flags independent of tier metadata

- Moved `isSubscribed`, `subscriptionEnded` and `subscriptionUpgraded` projection outside tier validation. Twitch's exact EventSub subtype is sufficient to determine lifecycle state; optional/missing tier metadata must not suppress it.
- Cumulative month projection remains conditional on a recognized tier. Added focused regression coverage for subscribe, resubscription, end, gift-upgrade and Prime-upgrade events without tier fields. Tests not executed.

## 2026-12-28 — Route native Twitch community-gift Action context

- Added `channel.subscription.community_gift` to the subscription Action-variable projection branch. The downstream projection already handled community-gift batch counts, anonymity, gifter identity and lifecycle subtype, but the outer event-type gate excluded this native EventSub type, silently omitting those variables.
- Existing focused community-gift Action-variable regression tests cover anonymous and named gifters, batch counts and invalid values. Tests not executed in this remote GitHub editing session.

## 2026-12-28 — Complete Twitch subscription-upgrade state variables

- Gift-upgrade and Prime-upgrade events now explicitly report `isSubscribed=True` and `subscriptionUpgraded=True`.
- Upgrade events remain distinct from subscription-end events and do not fabricate cumulative subscription months or original start-date information.
- Added regression assertions for both upgrade event types. Tests added; not executed.

## 2026-12-28 — Respect anonymous Twitch community-gift identity

- Anonymous community-gift batches no longer expose the event actor through generic `user` / `userName` / `userId` Action variables or gifter-specific variables.
- Non-anonymous community gifts continue to expose the validated gifter identity and batch counts.
- Updated regression coverage for anonymous suppression and named-gifter projection. Tests added; not executed.

## 2026-12-28 — Complete Twitch subscription-upgrade identity context

- Gift-upgrade and Prime-upgrade Action events now project the subscriber and broadcaster identity fields just like other subscriber lifecycle events.
- Gift upgrades expose the validated `gifter_is_anonymous` flag and suppress gifter identity when Twitch marks the gifter anonymous.
- Named gift-upgrade senders expose validated gifter ID, login and display name. Prime-upgrade semantics remain distinct.
- Added regression coverage for both upgrade subscriber identities and named/anonymous gift-upgrade senders. Tests added; not executed.

## 2026-12-28 — Complete community-gift actor identity

- Community-gift batches now explicitly expose `isCommunityGift`.
- The normalized event actor is projected as the gifter (ID, login and display name) only for the community-gift subtype, where Twitch defines that actor as the gifter.
- Keeps ordinary gift and recipient semantics unchanged. Regression assertions updated; tests not executed.

## 2026-12-28 — Complete Twitch community-gift batch Action variables

- Community subscription gift batches now expose the validated anonymity flag, gift count and cumulative channel gift count, matching ordinary gift-batch variables.
- The gifter remains the event actor; no individual recipient is fabricated for a batch event.
- Added regression coverage for valid community-gift batches and invalid count/boolean values. Tests added; not executed.

## 2026-12-28 — Expose explicit Twitch subscription lifecycle Action flags

- Native subscription Action contexts now expose `subscriptionStarted` for `channel.subscribe` and `isResubscription` for `channel.subscription.message`.
- Existing `subscriptionEnded` remains exclusive to the end event. Flags are emitted only for their exact normalized EventSub subtype and do not infer historical subscriber state.
- Added regression assertions for subscribe, resubscription-message and subscription-end lifecycle distinctions. Tests added; not executed.

## 2026-12-28 — Improve dispatch history pagination navigation

- Added First and Last controls plus a validated Go to page input to retained dispatch history.
- Page jumps use the existing server-side offset and outcome/profile filters; they do not fetch or cache unrelated history pages.
- Page counts are derived from the filtered matching count and fixed page size, while Next remains governed by the server's has_more flag.
- Updated dashboard script cache key. No browser tests executed.

## 2026-12-28 — Protect history mutations and exports from stale views

- Profile history deletion, global history deletion, retention changes and CSV export now capture the history load generation, profile and outcome filter.
- Late responses from a prior profile/filter cannot report success, trigger stale reloads, or alter controls in the currently displayed history view.
- Export checks its context after each paginated request and only restores its control while the originating view remains active.
- Updated dashboard script cache key. No browser tests executed.

## 2026-12-28 — Add searchable dispatch history pages

- Added current-page search across dispatch-history timestamps, outcome labels and event fingerprints.
- Added live visible/total match counts and a one-click Clear search control.
- Search safely handles missing timestamps and fingerprints; the existing server-side outcome filter and pagination remain authoritative.
- Updated dashboard script cache key. No browser tests executed.

## 2026-12-28 — Make full redemption exports all-or-nothing

- Full queue CSV export now captures broadcaster, reward, status and load generation and checks them around every page request.
- A queue/account/status switch aborts the export without downloading data from a stale context.
- Reaching the 100-page pagination safety cap now fails closed instead of downloading a misleading partial file labelled as a complete export.
- Export deduplicates only non-empty redemption IDs and reports success only after every page is fetched.
- Updated dashboard script cache key. No browser tests executed.

## 2026-12-28 — Improve redemption queue page search feedback

- Clarified that redemption search is scoped to the current cursor page, rather than implying it searches the entire queue.
- Added a live visible/total match count and a one-click Clear search control.
- Search matching now safely handles missing viewer names, logins, input and timestamps without throwing.
- Selecting visible rows is disabled when the search has no matches or the active status is not the unfulfilled queue.
- Updated dashboard script cache key. No browser tests executed.

## 2026-12-28 — Guard manual redemption status verification

- The per-redemption Verify action now captures the queue generation, selected reward and status category.
- Late verification responses cannot overwrite a different queue or trigger a stale refresh; errors and control restoration are scoped to the original queue.
- Updated dashboard script cache key. No browser tests executed.

## 2026-12-28 — Guard bulk redemption operations against stale queues

- Bulk fulfil/cancel now captures the queue generation, broadcaster reward selection and queue status before processing.
- It checks that context before and after each write and recovery request; if the user switches queues, remaining operations stop and stale responses cannot update the new view.
- Final status, selection clearing and refresh only occur while the original queue remains active.
- Updated dashboard script cache key. No browser tests executed.

## 2026-12-28 — Guard individual redemption actions against stale queue views

- Fulfil/cancel operations now capture the queue-load generation and selected reward identity before writing.
- Late write and recovery responses cannot report success, trigger reconciliation or overwrite status after the user has switched reward/status/page and the queue generation has changed.
- Uncertain outcomes remain recoverable against Twitch's authoritative redemption state; the action is only re-enabled when its original queue view is still active.
- Updated dashboard script cache key. No browser tests executed.

## 2026-12-28 — Guard reward create/update against stale editor state

- Native Twitch reward create/update now capture and validate the editor generation, broadcaster and selected reward before applying asynchronous results.
- Late responses from a previous editor selection cannot clear the current draft or overwrite the selected reward.
- Successful API responses must include a reward object matching the full requested configuration before the UI reports success; otherwise the operation enters catalog reconciliation.
- Editor controls are locked during writes and restored afterward. No browser test runner executed.

## 2026-12-28 — Guard reward deletion against account/selection changes

- Native reward deletion now captures the editor generation, broadcaster and reward identity before the write.
- Late success/error/reconciliation responses cannot clear or overwrite a newly selected reward or a different broadcaster's editor state.
- Catalog reconciliation remains authoritative for uncertain delete acknowledgements; confirmed deletion clears the old selection only while its original context is still active.
- Updated dashboard script cache key. No browser test runner executed.

## 2026-12-28 — Verify full Twitch reward settings after uncertain writes

- Reward create/update acknowledgement recovery now compares the complete requested Twitch reward configuration, including per-stream/per-user limits, global cooldown, enabled/input/queue settings, background color and pause state.
- A title/cost/prompt match alone can no longer be treated as confirmation of an update that may have omitted other requested settings. Ambiguous results remain explicitly unconfirmed.
- Updated the dashboard script cache key. Focused browser tests not available in this repository context; syntax/runtime verification not executed.

## 2026-12-28 — Add normalized Twitch redemption status helpers

- Reward redemption Actions now expose normalized status text, explicit `redemptionIsUnfulfilled`/`redemptionIsFulfilled`/`redemptionIsCanceled` booleans and `redemptionStatusIsTerminal`.
- Terminal status is true for fulfilled or canceled redemptions; unfulfilled remains non-terminal.
- Added regression coverage across all three EventSub statuses. Tests added; not executed.

## 2026-12-28 — Add Twitch redemption input metadata

- Reward redemption Actions now expose `redemptionHasUserInput`, `redemptionInputIsEmpty` and `redemptionUserInputLength` for validated user input.
- Whitespace-only input is classified as empty while its original length is retained; invalid input types do not produce metadata.
- Added regression coverage for non-empty, empty, whitespace-only and invalid input values. Tests added; not executed.

## 2026-12-28 — Fix Twitch reward redemption cost aliases

- Fixed Action argument projection so validated integer reward costs populate every documented compatibility alias, not only `rewardCost`.
- Cost aliases reject booleans, negative values, non-integers and values above the supported 32-bit bound.
- Added regression coverage for alias parity and invalid costs. Tests added; not executed.

## 2026-12-28 — Improve Twitch reward redemption Action context

- Reward redemption add events now expose explicit `redemptionAdded` and `redemptionEventType=add` markers; status updates expose `redemptionEventType=update` alongside the existing update flag.
- When EventSub supplies `redeemed_at`, Action contexts expose consistent camelCase and snake_case timestamp aliases.
- Added regression coverage for add/update distinction and timestamp projection. Tests added; not executed.

## 2026-12-28 — Expose matched command alias metadata

- Chat-command Action contexts now expose the configured alias that matched the incoming command, its alias index, all matching aliases and matching trigger IDs.
- This gives downstream Actions enough context to distinguish aliases without reparsing chat text.
- Added a router regression test for an alias match. Tests added; not executed.

## 2026-12-28 — Fix chat-command defaults rejected by runtime filtering

- Runtime chat-command trigger field allowlisting now includes both named and positional argument defaults, matching action-definition validation.
- Previously these supported configurations were rejected before matching, preventing their resolved default variables from being produced.
- Added an end-to-end router regression test exercising both default types in one command trigger. Tests added; not executed.

## 2026-12-28 — Add positional chat-command argument defaults

- Chat-command triggers can configure up to 20 positional defaults using `positional_argument_defaults`.
- Action context exposes `resolvedPositionalArguments`, the indexes filled by defaults, and the number of supplied positional arguments. Explicit positional values always win.
- Defaults from multiple matched command triggers merge by index; the first configured default wins for each index.
- Added router and definition-validation regression tests. Tests added; not executed.

## 2026-12-28 — Add named chat-command argument defaults

- Chat-command triggers can declare bounded `named_argument_defaults` for optional named parameters.
- Action context now exposes `resolvedNamedArguments`, applying defaults without changing supplied `namedArguments`; defaulted and explicitly provided keys are listed separately.
- When multiple command triggers match, defaults are merged in trigger order and the first configured default wins; supplied message values always take precedence.
- Added router and definition-validation regression tests. Tests added; not executed.

## 2026-12-28 — Harden named chat-command argument projection

- Named argument keys in Action variables are now normalized case-insensitively, matching trigger filter semantics.
- Repeated named arguments preserve every value in `namedArgumentValues`; `namedArguments` retains the last value for convenient lookup.
- Added original-key and duplicate-key metadata, with regression coverage for mixed-case repeated keys. Tests added; not executed.

## 2026-12-28 — Add named-argument filters to chat commands

- Chat-command triggers support `named_argument_equals` for case-insensitive key/value matching and `named_argument_exists` for required named keys.
- Definition validation bounds filter counts and lengths, validates key syntax, and rejects duplicate keys ignoring case.
- Added focused router and definition-validation regression tests. Tests added; not executed.

## 2026-12-28 — Add named and positional chat-command argument variables

- Chat-command Action contexts now split valid `key=value` tokens into a named-argument mapping while preserving non-key/value tokens as positional arguments.
- Added named/positional counts and named-key enumeration; original raw and tokenized argument variables remain unchanged.
- Added regression coverage for quoted values, mixed argument forms and empty named values. Tests added; not executed.

## 2026-12-28 — Add quote-aware native chat-command parsing

- Chat-command argument matching and Action variable projection now use shell-style tokenization, preserving quoted multi-word arguments as one token.
- Unterminated or malformed quoting fails closed for command triggers rather than producing ambiguous argument positions.
- Added regression coverage for quoted arguments and malformed quotes. Tests added; not executed.

## 2026-12-28 — Enrich native chat-command Action arguments

- Matched chat-command contexts now expose the parsed command prefix, tokenized arguments, first argument and last argument alongside the original raw argument string and count.
- Commands without arguments expose an empty token list and empty first/last helpers.
- Added regression coverage for populated and empty command arguments. Tests added; not executed.

## 2026-12-28 — Add Twitch reward-redemption lifecycle Action variables

- Reward redemption contexts now expose mutually exclusive fulfilled, unfulfilled and canceled flags from the validated status.
- Status matching for these booleans is case-insensitive; redemption update events additionally expose `redemptionStatusUpdated`.
- Added regression coverage for all three statuses and update-event semantics. Tests added; not executed.

## 2026-12-28 — Add explicit Shield Mode lifecycle Action flags

- Twitch Shield Mode begin/end events now expose `shieldModeStarted` and `shieldModeEnded` alongside the existing active state and action name.
- The flags are mutually exclusive and derived solely from the normalized event subtype.
- Added regression coverage for begin and end. Tests added; not executed.

## 2026-12-28 — Enrich suspicious-user Action collection context

- Validated shared-ban channel IDs and suspicious-user type lists now expose deduplicated counts and presence booleans alongside the original arrays.
- Empty valid collections produce zero counts and false presence flags; malformed collections remain omitted.
- Added regression coverage for deduplication and empty collections. Tests added; not executed.

## 2026-12-28 — Add Twitch suspicious-user state Action variables

- Suspicious-user status updates now expose explicit low-trust, restricted and no-low-trust booleans, derived from the validated status enum.
- Suspicious-user message events expose a distinct event flag and retain message text projection.
- Added regression coverage for all status values and message-event separation. Tests added; not executed.

## 2026-12-28 — Complete Twitch AutoMod Action lifecycle flags

- AutoMod hold and update events now expose explicit held/updated booleans.
- Approved, denied and invalid decisions expose mutually exclusive status flags, only when Twitch supplies a valid decision.
- Added regression coverage for hold, denied, approved and invalid states. Tests added; not executed.

## 2026-12-28 — Add Twitch unban-request lifecycle Action flags

- Native unban-request Action contexts now distinguish request creation from resolution.
- Resolved requests expose explicit approved/denied booleans derived only from validated status values; create events do not fabricate resolution state.
- Added regression coverage for pending creation, approval and denial. Tests added; not executed.

## 2026-12-28 — Complete subscription upgrade Action semantics

- Native subscription Action contexts now expose the canonical subscription event type for community gift, gift-upgrade, and Prime-upgrade events.
- Community gift events explicitly set `isGift`; gift and Prime upgrades expose mutually exclusive `isGiftUpgrade` / `isPrimeUpgrade` flags without inferring gift status.
- Added focused regression coverage for all three event variants. Tests added; not executed.

## 2026-12-28 — Correct Twitch Pay It Forward notice value

- Corrected the notification subtype to Twitch's actual `pay_it_forward` value (plus `shared_chat_pay_it_forward`); `community_pay_it_forward` is not a valid notice type.
- Updated regression coverage to assert both supported values. Tests added/updated; not executed.

## 2026-12-28 — Correct Twitch pay-it-forward notification types

- Dedicated pay-it-forward triggers now match Twitch's `community_pay_it_forward` and `shared_chat_pay_it_forward` chat-notification values; the generic notification filter accepts the canonical community value too.
- Added regression coverage for both native notice variants and rejection of unrelated subscription notices. Tests added; not executed.

## 2026-12-28 — Correct Twitch community-gift participant roles

- Native `channel.subscription.community_gift` identifies the gifter, not an individual recipient. Subscription routing now treats it like the gift-batch event for participant-role filters, preventing the gifter from falsely matching recipient/subscriber filters.
- Added regression coverage for gifter matching and fail-closed recipient/subscriber matching. Tests added; not executed.

## 2026-12-28 — Fix native Twitch charity donation routing

- Charity donation EventSub uses `id` for the donation record and `campaign_id` for the campaign. Router validation now treats those identities separately instead of incorrectly requiring them to match.
- Donation triggers require an explicit campaign ID; lifecycle events retain the legacy/canonical campaign identity consistency check.
- Added regression coverage for distinct donation/campaign IDs and missing campaign identity. Tests added; not executed in this remote GitHub editing session.

## 2026-12-28 — Enforce Twitch charity event identity consistency

- Charity lifecycle routing rejects conflicting legacy `id` and canonical `campaign_id` values.
- Donation routing rejects a donor `user_id` that conflicts with the normalized event actor identity.
- Added focused regression tests for both identity boundaries. Tests added; not executed in this remote editing session.

## 2026-12-28 — Normalize charity campaign identity consistently

- Campaign lifecycle EventSub payloads now expose the Twitch campaign ID as both the original `id` and an explicit `campaign_id`, matching donation events and simplifying action templates (`${event.campaign_id}`).
- Added a focused normalizer regression assertion; existing `id` consumers remain compatible. Tests added, not executed in this remote GitHub editing session.

## 2026-12-28 — Fix Twitch charity start matching and preview

- Charity campaign-start triggers now validate and filter against `target_amount`, which is the amount supplied on Twitch start notifications; progress/stop continue using `current_amount`, and donations use `amount`.
- The action editor preview now generates the configured charity lifecycle event (including donation fixtures and campaign identity) and submits native Twitch events as Twitch rather than the synthetic test provider.
- Added regression coverage for the start amount selection and preview contract. Tests added, not executed in this remote GitHub editing session.

## 2026-12-28 — Add native Twitch charity campaign ID filtering

- Added a persisted `campaign_id` filter to native charity triggers, exposed it in the trigger editor, and enforce exact campaign identity matching across start/progress/stop/donation events.
- The router now rejects malformed or missing campaign identities before matching, preventing a campaign-specific trigger from accidentally matching a different campaign.
- Added schema and runtime regression coverage. Tests added, not executed in this remote GitHub editing session.

## 2026-12-28 — Add native Twitch charity trigger editor

- Added the dedicated `channel.charity` action-trigger editor with selectable campaign-start, progress, stop and donation events.
- Exposes broadcaster, currency, donor ID/login, and minimum/maximum amount filters; donor filters are documented as donation-only.
- Amount bounds are explicitly expressed in Twitch's integer minor currency units and checked client-side for safe integer/range and min/max ordering.
- Extended trigger-definition validation to persist the maximum amount filter and added schema/editor contract regressions. Tests added, not executed in this remote GitHub editing session.

## 2026-12-28 — Enforce Twitch charity amount precision at the action boundary

- Native charity trigger matching now validates optional `decimal_places` metadata as an exact integer from 0–4, rejecting booleans and out-of-range values even for directly supplied normalized events.
- Campaign current/target amounts and donation amount metadata must use matching decimal precision when both are present; legacy normalized payloads that omit this optional metadata remain compatible.
- Added focused runtime regressions for invalid precision and currency-unit mismatches. Tests added, not executed in this remote GitHub editing session.

### Backend startup repair — file watcher syntax
- Fixed a literal escaped newline in the file-watcher state-directory capability guard that prevented `action_file_watcher_scheduler.py` from importing. Runtime health still requires confirmation after rebuilding.

## 2026-12-28 — Fix backend Docker packaging for action reference catalog

- Added `action_reference_catalog.py` to the backend image's explicit source-file COPY list. `webapp.py` imports this module during startup, but the Docker build had omitted it, causing a `ModuleNotFoundError` and restart loop. Fix committed to `develop`; container rebuild and health verification are still pending.

## 2026-12-28 — Fix action definitions startup syntax error

- Corrected the accidentally concatenated `points.user_multiplier.get` validation and `points.user_multiplier.set` branch in `action_definitions.py`. The malformed statement prevented Python from importing the action-definition module, so the backend exited before startup. Remote GitHub edit only; Python compilation and runtime tests have not yet been executed.

## 2026-12-28 — Fix membership conflict startup import

- Defined the dedicated `MembershipConflict` exception as a `ValueError` subclass and raised it for optimistic revision conflicts, matching the web API's existing HTTP 409 handler. Added a focused regression test asserting the exception type and that a rejected update leaves persisted membership state unchanged. Remote GitHub edit only; tests not executed in this session.

## 2026-12-28 — Add dedicated Twitch Gift Subscription and Gift Bomb triggers

- Added a Gift Subscription trigger for the recipient-side `channel.subscribe` event, requiring Twitch's `is_gift=true` and allowing recipient/tier filters. Added a separate Gift Bomb trigger for the gifter-side `channel.subscription.gift` batch event, requiring `total >= 2` and supporting gifter/tier/count filters. This keeps individual recipient alerts separate from the batch gifter event and does not invent a new EventSub subscription type. Added focused definition and routing tests; not yet executed.

## 2026-12-28 — Persist Twitch subscription notice participant filters

- Closed the same config/editor gap for Chat Notification triggers: tier, gift/upgrade flags, upgrade type, subscriber identity and gifter identity can now be saved and validated. Runtime matching already resolves subscriber and gifter from Twitch's structured notice payload; the editor now exposes the corresponding ID/login controls. Added validation and role-separation tests; not yet executed.

## 2026-12-28 — Complete Twitch subscription recipient and gifter filters

- Made the Subscription trigger's recipient/subscriber/gifter identity filters persistable and validated, rather than only being recognized by the runtime router. Added editor fields for recipient and gifter ID/login, and ensured explicit normalized gifter identity takes precedence over generic user identity on gift-batch events. Gift-batch counts remain sourced from `channel.subscription.gift.total`; recipients are matched only when the event actually carries their identity. Focused tests added; not yet executed.

## 2026-12-28 — Enforce selected Twitch subscription event types

- Fixed a routing gap: Subscription trigger event-type selections were validated and displayed but did not constrain runtime matching. The router now rejects events outside the configured selection; added positive and mismatch coverage for each supported subscription variant.

## 2026-12-28 — Expose all native Twitch subscription event variants

- Expanded the Subscription trigger's validated event-type selector to include community gift batches (Gift Bomb), gifted-subscription upgrades, and Prime upgrades. These were already normalized and routed but were missing from persisted-config validation and the editor, making them inaccessible through the normal workflow. Added focused validation coverage; tests not yet executed.

## 2026-12-28 — Add Twitch subscription notice subtype filters

- Added validated multi-select notice filters to the native Chat Notification trigger for standard/community gifts, paid and Prime upgrades, Pay It Forward, and Shared Chat equivalents. Filters use Twitch's actual `notice_type` values and remain channel-notification events rather than inventing unsupported EventSub subscription types. Focused routing tests added; not yet executed.

## 2026-12-28 — Correct Twitch gifted-sub routing and add gift-batch filters

- Treats the `is_gift` flag on `channel.subscribe` as the authoritative distinction between self-subscribed and gifted recipient events. Adds bounded minimum/maximum gift-batch filters using EventSub's `total` field, with fail-closed behavior on non-gift events. Exposes both filters in the native Subscription trigger editor. Focused tests added; not yet executed.

## 2026-12-28 — Add keyboard sub-action reordering

- Reorderable sub-action headings now support Arrow Up and Arrow Down, announce the move in the status area, and restore focus to the moved step after rerender. Existing pointer drag and move controls remain available. Static source verification only; browser keyboard interaction was not run.

## 2026-12-28 — Keep latest-subscriber parity gated on a reliable ordering contract

- Deferred the legacy latest-subscriber action: Twitch's current Get Broadcaster Subscriptions reference documents pagination and totals but does not promise chronological ordering. The Helix response cannot safely identify the latest subscriber, so no misleading action is exposed. Also corrected the recent-subscriber page-size validation message. No tests were run in this remote editing session.

## 2026-12-28 — Improve sub-action workflow hierarchy and keyboard focus

- Added semantic workflow-row and reorder-handle classes, clearer handle presentation, visible focus-within treatment, and a keyboard-visible focus outline while preserving drag/drop and move-button behavior. No browser interaction tests were run in this remote editing session.

## 2026-12-28 — Add focused sub-action configuration panels

- Moved each sub-action's type-specific settings into a collapsible Configure panel while keeping ordering, enablement, selection, duplication and delete controls visible in the workflow row. Nested group/condition branches remain in the workflow and existing configuration Apply handlers are retained. Added compact responsive field styling. Browser interaction and regression tests have not been run in this remote GitHub editing session.

## 2026-12-28 — Align native Actions workbench with Streamer.bot layout

- Reworked the Actions editor into the familiar two-pane arrangement: grouped Actions list on the left, with Triggers above Sub-Actions in the right work area. Existing control IDs and event wiring are preserved; the sub-action catalogue remains in the Sub-Actions pane. This is a layout milestone only; browser rendering and responsive behavior have not yet been exercised.

## 2026-12-28 — Enforce replay fixture account boundaries

- Added a regression proving the offline HeadlessRuntime replay rejects a normalized event whose account identity differs from the fake adapter's verified Twitch account. This guards the production account-scope intake check as well as the harness repair. Tests remain unexecuted pending an exact-HEAD local environment.

## 2026-12-28 — Repair native runtime replay identity setup

- The HeadlessRuntime replay harness installed a fake adapter with only a connected flag, while production normalized-event intake requires a verified `ProviderIdentity`. The harness now supplies an explicit Twitch account identity, and replay fixtures declare the matching account scope rather than relying on channel inference. The unsupported-event fixture also carries valid account scope so it reaches the intended unsupported-type rejection path. This repairs the P1 replay harness; tests have not been executed in this remote editing session.

## 2026-12-28 — Preserve author metadata in normalized action contexts

- Narrowed credential-key filtering so the generic `auth` substring no longer removes legitimate `author_id` and `author_name` event fields. Explicit authentication/authorization key forms remain filtered. Added regression assertions to the recursive event-sanitization test; tests not executed in this remote GitHub editing session.

## 2026-12-28 — Open membership state without symlink-following races

- Membership startup and refresh now open the state file with `O_NOFOLLOW` where supported, validate the opened descriptor with `fstat`, and read a bounded payload from that same descriptor. This removes the prior separate path-check/stat/read window and rejects non-regular or overly permissive files. Existing symlink regression retained; tests not executed in this remote GitHub editing session.

## 2026-12-28 — Preserve membership commit state after directory fsync errors

- Once the atomic membership-file replacement succeeds, a later directory-fsync error is now reported as a durability warning rather than a false transaction failure. The in-memory revision is advanced to match the visible persisted state, avoiding a misleading rollback and subsequent overwrite. Added a regression for the post-replace failure boundary. Test added, not executed in this remote GitHub editing session.

## 2026-12-28 — Serialize membership updates across processes

- Membership mutations now acquire a private OS-level lock file and reload the latest persisted state before checking revisions or applying changes. Independent runtime instances can no longer silently overwrite each other's updates; stale expected revisions fail against the on-disk revision. Added a two-instance regression. Test added, not executed in this remote GitHub editing session.

## 2026-12-28 — Close membership temporary-file descriptor leaks

- Membership persistence now retains ownership of the temporary descriptor until `os.fdopen` succeeds, closing it on permission-setting or file-object setup failures before unlinking the temporary file. Added a regression for permission-setting failure. Test added, not executed in this remote editing session.

## 2026-12-28 — Validate persisted membership group names

- Membership-store loading now enforces the same bounded, normalized group-name contract as writes and rejects case-insensitive duplicate names in persisted state. Added a corrupt-store regression. Test added, not executed in this remote editing session.

## 2026-12-28 — Reject boolean membership schema versions

- Tightened membership-store startup validation to require an exact integer schema version; JSON `true` no longer passes as version `1` through Python's boolean/integer equality. Added a corrupt-store regression. Test added, not executed in this remote editing session.

## 2026-12-28 — Enforce membership revisions on no-op mutations

- Membership add/remove/rename/delete/clear operations now validate the caller's expected revision before returning a no-op result. Stale clients can no longer mistake an unchanged duplicate/not-found/already-named/empty result for a successful check against the current state. Added focused regression coverage. Tests added, not executed in this remote editing session.

## 2026-12-28 — Correct JSON Pointer root replacement semantics

- Fixed root replacement to accept any existing JSON value, including scalars, while continuing to require object/array values for non-root traversal. Root deletion remains explicitly rejected. Added scalar-root regression coverage.
- Tests added, not executed in this remote editing session.

## 2026-12-28 — Support the JSON Pointer document root

- Native JSON path operations now recognize the RFC 6901 empty pointer as the document root: Get Path reads the whole source and Set Path replaces the target value without mutating the source. Delete Path rejects root deletion explicitly. Added focused regression coverage.
- Tests added, not executed in this remote editing session.

## 2026-12-28 — Numeric-leading execution interpolation names

- Aligned template token parsing with the execution scope's accepted variable/argument names: tokens such as `${123viewer}` and `${7score}` now resolve instead of being silently left uninterpolated. Added a focused regression test.
- Tests added, not executed in this remote editing session.

## 2026-12-28 — Enforce canonical array indexes in dotted event paths

- Shared execution-value resolution now rejects leading-zero and signed array indexes (for example `01` and `+1`), matching the native Core object-path contract and avoiding multiple textual paths resolving to the same array element. Added focused regression coverage for valid and invalid forms.
- Tests added, not executed in this remote editing session.

## 2026-12-28 — Keep Core reference discovery retryable

- Corrected the documentation browser's first-open failure path: a failed category discovery or initial search now clears its lazy-load marker, so closing and reopening the panel retries instead of leaving the browser permanently stuck in an error state.
- Added a focused dashboard source-contract regression. Test added, not executed in this remote editing session.

## 2026-12-28 — Add category filtering to the Core reference browser

- The Native Actions documentation browser now discovers the bounded Core catalogue's available categories on first open, exposes an accessible category selector, and combines category filtering with text search through the existing validated API. Entries remain explicitly reference-only and cannot be inserted into workflows.
- Extended the dashboard contract test for the category selector, API parameter and change handling. Test added, not executed in this remote editing session.

## 2026-12-28 — Fail closed on malformed Guest Star layout values

- Native Twitch Guest Star settings mapping now validates `group_layout` as an exact plain string before set membership. JSON arrays/objects previously raised an uncaught `TypeError` instead of the mapper's documented validation `ValueError`; malformed layouts now fail closed consistently.
- Added regression coverage for list, mapping and list-containing layout values. Test added, not executed in this remote editing session.

## 2026-12-28 — Align EventSub persistence concurrency regression with schema v8

- The concurrent history-write test was still asserting schema v4 even though the persisted document now writes schema v8 and the loader validates v8-only recovery sections. Updated the assertion to verify the current durable format, preventing a guaranteed stale expectation from obscuring the concurrency test.
- Test updated, not executed in this remote editing session.

## 2026-12-28 — Close EventSub temporary-file descriptor leaks

- Persistence now explicitly retains ownership of the `mkstemp` descriptor until `os.fdopen` succeeds. If permission-setting or file-object creation fails, the descriptor is closed in the cleanup path before the temporary file is unlinked; successful handoff transfers ownership exactly once.
- Added a regression simulating `fchmod` failure and verifying the descriptor is closed and storage remains dirty. Test added, not executed in this remote editing session.

## 2026-12-28 — Correct bounded-read race regression

- Adjusted the history-file bounded-read test to simulate a file growing after its initial `fstat` size check. The test now reaches and verifies the 65,537-byte read cap despite the early oversized-file rejection path, covering the intended time-of-check/time-of-use race.
- Test updated, not executed in this remote editing session.

## 2026-12-28 — Harden EventSub history file opening

- Replaced the check-then-open history read with descriptor-based opening using `O_NOFOLLOW` where supported, non-blocking mode, and `fstat` regular-file validation. This closes the final-component symlink race and prevents a FIFO/device path from hanging the provider during startup. The 64 KiB cap is checked before and during the bounded read.
- Updated the bounded-read regression and added a named-pipe rejection test. Tests added/updated, not executed in this remote editing session.

## 2026-12-28 — Bound EventSub history reads and serialization failures

- Durable history loading now reads at most 65,537 bytes before rejecting files above the 64 KiB limit, avoiding full allocation of oversized files before validation.
- Persistence now catches recursion exhaustion from deeply nested in-memory event data and records a degraded storage state rather than allowing a serialization exception to escape the EventSub worker.
- Added a regression proving the loader requests only the bounded read size. Test added, not executed in this remote editing session.

## 2026-12-28 — Align EventSub persistence retry clocks

- Fixed a clock-domain mismatch: persistence failures schedule retry deadlines using `time.monotonic()`, but the live retry loop previously compared them with the injectable host clock. Retry checks now sample the same monotonic clock as deadline creation, so arbitrary host clock epochs cannot suppress retries or trigger them early.
- Updated success/failure retry tests to control the monotonic clock and deliberately use unrelated host-clock values. Tests updated, not executed in this remote editing session.

## 2026-12-28 — Report EventSub checkpoint durability accurately

- The redemption recovery checkpoint setter now distinguishes an accepted in-memory checkpoint from a durable write. It returns `False` when a configured history store remains dirty after persistence (while retaining the valid in-memory checkpoint for runtime continuity); memory-only operation without a configured path still returns `True`.
- Added a persistence-failure regression that simulates atomic replace failure and verifies degraded storage while preserving the in-memory checkpoint. Test added, not executed in this remote editing session.

## 2026-12-28 — Harden live EventSub redemption checkpoint writes

- Applied the same exact-type and safe-integer bounds to the public checkpoint setter as startup restoration. Reward IDs and cursors must be plain strings, progress must be a plain dictionary, and first/last timestamps must be plain bounded integers with a valid ordered window. This prevents invalid state from being written only to fail on the next restart.
- Added setter regressions for custom subclasses, booleans, and oversized integer timestamps. Tests added, not executed in this remote editing session.

## 2026-12-28 — Validate EventSub overflow telemetry window consistency

- Startup now requires first-seen and last-seen overflow maps to contain identical event-type keys and each first timestamp to be no later than its last timestamp. Runtime updates maintain these paired invariants (`setdefault` for first-seen, update for last-seen), so mismatches indicate a corrupt or torn persisted snapshot.
- Added tests for missing map counterparts and reversed time windows. Tests added, not executed in this remote editing session.

## 2026-12-28 — Normalize EventSub parser recursion diagnostics

- Deeply nested persisted JSON now reports the stable `invalid_document` storage error instead of exposing Python's `RecursionError` implementation detail. Startup remains fail-closed and the storage state remains degraded.
- Updated the nested-document regression to assert the stable public diagnostic. Test added/updated, not executed in this remote editing session.

## 2026-12-28 — Handle deeply nested EventSub history JSON safely

- The durable-history loader now treats JSON parser recursion exhaustion as a corrupt document instead of allowing `RecursionError` to escape startup. The existing 64 KiB file cap remains in place; recursion failures are surfaced as a degraded storage diagnostic.
- Added a deeply nested JSON regression. Test added, not executed in this remote editing session.

## 2026-12-28 — Close remaining EventSub persisted-type gaps

- Completed exact-type checks for overflow first/last-seen map keys and timestamp counters, pending delivery records, and required recovery history containers. Boolean timestamps remain rejected explicitly as non-integer values.
- Added regression coverage for boolean overflow timestamps. Test added, not executed in this remote editing session.

## 2026-12-28 — Harden remaining persisted EventSub sections

- Tightened exact JSON record/container types across connection history, notification metrics, fingerprints, overflow maps, pending deliveries, and recovery checkpoints. Bounded transition counters and redemption recovery windows to safe persisted integer ranges; booleans and oversized JSON integers are rejected.
- Added regression coverage for oversized/boolean redemption recovery windows. Existing durable archive tests cover huge recovery timestamp/duration values. Test added, not executed in this remote editing session.

## 2026-12-28 — Bound optional EventSub recovery archive records

- Applied exact record/scalar type validation and bounded numeric checks to the optional recovery archive. Integer generation/timestamps are capped at the safe persisted range, durations are capped at one hour, and huge JSON integers are rejected before float conversion. This closes the same overflow path previously fixed in required-chat history.
- Added regression coverage for enormous archive timestamps and durations. Test added, not executed in this remote editing session.

## 2026-12-28 — Bound persisted EventSub recovery numbers before float checks

- Required-chat recovery history now bounds integer timestamps before float finiteness checks and checks the duration limit before calling `math.isfinite`. This avoids `OverflowError` from attacker/corruption-sized JSON integers escaping the loader's validation path; ordinary finite float values remain supported.
- Added regression coverage for enormous integer timestamps and durations. Test added, not executed in this remote editing session.

## 2026-12-28 — Enforce exact EventSub required-recovery history types

- Required chat recovery history restoration now accepts only exact dictionaries, exact plain-string outcomes, exact int/float timestamps and durations, and exact integer attempt counters. This rejects hostile container/scalar subclasses and boolean-as-number values consistently with the other durable EventSub sections.
- Added regression coverage for custom dictionary/string subclasses and bool numeric fields. Test added, not executed in this remote editing session.

## 2026-12-28 — Validate durable EventSub transition timestamps

- Startup restoration now requires exact plain-string transition fields, nonempty state names, and parseable timezone-aware ISO-8601 timestamps. Previously malformed or timezone-naive timestamps could enter the dashboard's durable connection history as if they were valid records.
- Added regression coverage for malformed, missing, and timezone-naive timestamps. Test added, not executed in this remote editing session.

## 2026-12-28 — Make EventSub history restoration fully transactional

- Moved all live-state assignments until after required chat recovery history has also been validated. A malformed late section can no longer leave connection transitions, notification counters, deduplication fingerprints, pending deliveries, or recovery checkpoints partially restored from a rejected document.
- Added a schema-v8 regression with otherwise valid early sections and an invalid required-chat history record, asserting all live state remains at defaults. Test added, not executed in this remote editing session.

## 2026-12-28 — Correct exception-safe EventSub retry persistence

- Corrected the retry refactor so there is exactly one history persistence call, in the outer `finally` after the notification lock is released. Partial queue removals now persist even when dedupe bookkeeping raises; the retry-active guard still clears in its inner `finally`.
- The regression added in the preceding change exercises this partial-mutation failure path. Runtime structure was inspected after correction; tests remain unexecuted.

## 2026-12-28 — Persist partial EventSub retry decisions on exceptions

- Retry persistence intent is now marked before removing a queued delivery. An outer `finally` persists history only after `_notification_lock` has been released, including when deduplication/accounting raises after the callback decision. The retry-active flag remains protected by its inner `finally`.
- Added a regression proving partial queue mutation is persisted outside the admission lock and the active guard is released when dedupe bookkeeping fails. Test added, not executed in this remote editing session.

## 2026-12-28 — Release EventSub retry guard on unexpected failures

- Wrapped the serialized retry critical section in `try/finally`, guaranteeing `_notification_retry_active` is cleared even if delivery bookkeeping unexpectedly raises. This prevents one internal accounting/storage defect from permanently disabling all future retry attempts with `retry_in_progress`.
- Added a regression that forces deduplication bookkeeping to raise and checks the active guard is released. Test added, not executed in this remote editing session.

## 2026-12-28 — Surface reentrant retry status in dashboard

- Added a fixed dashboard label for the EventSub `retry_in_progress` outcome so a nested/manual retry attempt is not shown as an unknown recovery reason.
- Extended the dashboard contract test. Test added, not executed in this remote editing session.

## 2026-12-28 — Prevent reentrant EventSub delivery retries

- Added an admission-lock-protected retry-active guard. If consumer callback code synchronously invokes manual retry while the current batch is still processing that same queued delivery, the nested attempt returns `retry_in_progress` instead of recursively invoking the callback or duplicating delivery.
- The active flag is cleared before releasing the queue lock, and the manual API reports the explicit reason. Added a reentrant-callback regression. Test added, not executed in this remote editing session.

## 2026-12-28 — Snapshot EventSub retry queue results atomically

- Manual retry now receives its remaining-queue count together with its outcome from the same `_notification_lock` critical section. A concurrent socket/manual retry can no longer make the returned `pending` count describe a later queue state than the batch whose `retried` and `reason` values are reported. Legacy internal callers still receive an integer.
- Added a regression that inserts a new pending delivery immediately after the batch returns and verifies the manual response retains the batch-local zero-pending snapshot. Test added, not executed in this remote editing session.

## 2026-12-28 — Bind manual EventSub retry results to their own batch

- Manual retry now receives the outcome captured by its own serialized batch instead of rereading the shared last-outcome diagnostic after releasing the admission lock. Concurrent socket/manual retries can no longer overwrite the result reason between completion and response formatting. Existing internal callers retain the integer return contract.
- Added a regression simulating a competing retry updating shared diagnostics immediately after the manual batch returns. Test added, not executed in this remote editing session.

## 2026-12-28 — Avoid EventSub retry lock-order inversion

- Manual pending-delivery retry now snapshots session readiness under `_status_lock`, releases it, and only then reads the pending queue under `_notification_lock`. This removes an unsynchronized queue-length read and avoids introducing the reverse of the notification-to-status lock order used by retry admission.
- Added a regression confirming queued work is accurately reported while no session is ready. Test added, not executed in this remote editing session.

## 2026-12-28 — Preserve terminal EventSub callback-error outcomes

- Manual retry now reports `callback_error` even when the failed delivery was the final queued item. Previously the queue becoming empty incorrectly converted an ambiguous consumer failure into `completed`, hiding the failure from operators. Shutdown still takes precedence; backpressure remains prioritized when more work is queued.
- Added a regression for a callback error that drains the queue. Test added, not executed in this remote editing session.

## 2026-12-28 — Persist EventSub retry history outside admission lock

- Pending notification retry now records whether a callback outcome changed durable delivery/deduplication state, releases `_notification_lock`, and only then persists connection history. This removes storage/status-lock work from the admission critical section while keeping queue mutation and callback ordering serialized.
- Added a regression asserting the persistence hook runs without ownership of the notification admission lock. Test added, not executed in this remote editing session.

## 2026-12-28 — Preserve callback-error signal across mixed retry batches

- EventSub retry accounting now remembers whether any callback raised during the current batch. A later successful admission no longer overwrites that failure when more deliveries remain; backpressure remains the more actionable terminal outcome. History persistence also runs for callback-error-only batches so the dropped ambiguous delivery and dedupe marker are durable.
- Added a mixed batch regression covering one callback error, a later success, and a remaining queued delivery. Test added, not executed in this remote editing session.

## 2026-12-28 — Expose EventSub callback failures in retry outcomes

- Manual delivery retry now resets its last-outcome marker for each attempt, preventing stale backpressure/error status from a previous batch from leaking into the current result. When a callback raises and queued deliveries remain, the manual result reports `callback_error` distinctly instead of generic pending work.
- Dashboard maps this outcome to a fixed operator-facing label. Added runtime and dashboard contract regressions; tests added, not executed in this remote editing session.

## 2026-12-28 — Surface EventSub retry outcomes in dashboard

- The Commands & Redeems recovery summary now recognizes EventSub retry outcomes for shutdown interruption, consumer backpressure, bounded batch deferral, and remaining pending work. Labels are fixed local strings; unknown reason codes remain safely generalized.
- Expanded the dashboard contract regression for the new outcome labels. Test added, not executed in this remote editing session.

## 2026-12-28 — Report pending-delivery retry outcomes accurately

- Manual EventSub delivery recovery now distinguishes `backpressured`, `batch_limit`, generic `pending`, and `completed`, while preserving `shutdown_requested` as the highest-priority interruption result. Operators can tell whether a queue remains because the consumer rejected work or because the bounded batch intentionally deferred it.
- Added regression tests for backpressure and batch-limit outcomes. Tests added, not executed in this remote editing session.

## 2026-12-28 — Interrupt pending EventSub delivery recovery on shutdown

- Pending notification recovery now rechecks stop/session ownership before each queued callback. If an admission callback requests shutdown or replaces the active session, the callback already in flight is accounted for, but no subsequent queued delivery is invoked. Remaining entries stay queued for the next valid session, and the public result reports `shutdown_requested` rather than `completed`.
- Added a regression test that requests shutdown from the first callback and verifies the second delivery remains pending. Test added, not executed in this remote editing session.

## 2026-12-28 — Stop overflow replay promptly during provider shutdown

- Overflow recovery now checks the reconciliation stop signal before each Helix page and before admitting each redemption. If shutdown begins mid-page, the scan stops immediately, reports `shutdown_requested`, and deliberately leaves the durable cursor unchanged so the partially processed page is replayed after reconnect (already admitted redemptions remain protected by the status store's dedupe).
- Added a regression test that requests shutdown from the first recovered event and verifies the second item is not admitted and the cursor is not advanced. Test added, not executed in this remote editing session.

## 2026-12-28 — Validate nested reconciliation health records

- Dashboard health rendering now treats only non-array objects as reconciliation result/recovery records, requires state values to be strings, and filters partial-recovery codes to known strings before lookup. Malformed arrays and non-string values therefore cannot masquerade as structured recovery diagnostics.
- Added a UI contract regression covering malformed nested records and partial-reason types. Test added, not executed in this remote editing session.

## 2026-12-28 — Keep reconciliation health indicators fail-closed

- Missing, malformed, or array-shaped reconciliation snapshots now explicitly mark the dashboard indicator degraded instead of leaving a previous healthy state visible. Unknown state values also map to degraded, and the rendered summary is reflected in the element's accessible label.
- Added a UI contract regression for fail-closed health rendering. Test added, not executed in this remote editing session.

## 2026-12-28 — Improve reconciliation health timestamps and state semantics

- Dashboard now formats valid last/next run timestamps in the viewer's locale, safely falling back for malformed values. It also distinguishes stopped, pending/waiting/syncing, and stopping health states rather than marking every non-healthy state as unknown.
- Added a UI contract regression for timestamp validation and state mapping. Test added, not executed in this remote editing session.

## 2026-12-28 — Explain partial overflow recovery causes

- The Commands & Redeems health panel now translates known partial-recovery reason codes into concise labels (history window, scan/page limits, time budget, API availability). Unknown codes are omitted, and provider-supplied free text is never inserted into the dashboard.
- Expanded the dashboard UI contract test for the partial-reason allowlist. Test added, not executed in this remote editing session.

## 2026-12-28 — Show recovery progress counts in dashboard

- Extended the Twitch reconciliation health panel to show recovered/checked overflow totals and retried/pending EventSub delivery totals, plus an explicit partial marker. Counts use the existing safe-integer formatter; recovery reason labels remain allowlisted and untrusted provider text is not rendered.
- Expanded the UI contract regression to cover both counter pairs and partial status. Test added, not executed in this remote editing session.

## 2026-12-28 — Surface Twitch recovery failures in the dashboard

- The Commands & Redeems reconciliation health panel now shows bounded, human-readable overflow and pending-delivery recovery outcomes and labels known degraded components. It uses fixed local labels and allowlists rather than rendering arbitrary callback text, making recovery diagnostics actionable without exposing untrusted strings.
- Added a UI contract regression for the recovery issue labels and summary rendering. Test added, not executed in this remote editing session.

## 2026-12-28 — Fence reconciliation cycle startup against shutdown

- The worker now rechecks its stop signal while holding the reconciliation health lock immediately before publishing `syncing`. This closes the race where shutdown could publish `stopping` between the loop's initial stop check and the state transition, allowing a late `syncing` update or a new cycle attempt.
- Added a coordinated regression that pauses the worker at its wait boundary, requests shutdown, and verifies no run begins and health remains stopped. Test added, not executed in this remote editing session.

## 2026-12-28 — Make reconciliation shutdown and result accounting atomic

- Both successful and exceptional reconciliation publication now recheck the stop signal while holding the health lock. If disconnect wins the lock, late success or callback-cancellation exceptions are discarded without incrementing run counts, changing failure state, or notifying observers.
- Added a coordinated regression for a Helix callback that raises after shutdown begins. Test added, not executed in this remote editing session.

## 2026-12-28 — Discard in-flight reconciliation results after shutdown

- The worker now rechecks its stop signal after the authoritative Helix scan and before publishing completion. If disconnect begins while that request is in flight, its late result is discarded: no completed-run count, health snapshot, or status observer event is emitted after shutdown.
- Added a coordinated regression test that blocks the Helix callback, requests stop, then releases the callback and verifies the cycle is discarded and the worker exits cleanly. Test added, not executed in this remote editing session.

## 2026-12-28 — Require complete reconciliation summary counters

- Overflow recovery summaries must include valid `checked` and `recovered` counts; pending-delivery summaries must include `pending` and `retried`; Helix summaries must include `checked`. Missing counters can no longer be interpreted as a successful empty reconciliation.
- Added regression coverage for empty Helix results and omitted overflow counters. Tests added, not executed in this remote editing session.

## 2026-12-28 — Enforce consistency of partial-recovery metadata

- Overflow recovery summaries now reject non-empty `partial_reasons` unless `partial` is explicitly true. This prevents contradictory summaries from being accepted as complete merely because the top-level reason says completed.
- Added regression coverage for a completed result with `partial: false` and a non-empty partial-reason list. Test added, not executed in this remote editing session.

## 2026-12-28 — Degrade health for malformed Helix counters

- Helix reconciliation result validation now distinguishes a valid empty summary from malformed known counters. Boolean, negative, oversized, or non-integer counter values invalidate the summary and mark the reconciliation cycle degraded instead of silently omitting the field and reporting success.
- Added regression coverage for a boolean `checked` count. Test added, not executed in this remote editing session.

## 2026-12-28 — Degrade health for malformed overflow metadata

- Recovery summary normalization now records malformed known fields instead of silently dropping them. Invalid reason strings, counters, `partial` flags, and partial-reason arrays mark overflow recovery as invalid and degrade the reconciliation cycle, even if the top-level reason claims completion.
- Added regression coverage for a string-valued `partial` flag falsely accompanying a completed result. Test added, not executed in this remote editing session.

## 2026-12-28 — Cover reconciliation thread-start rollback

- Added focused regression coverage for operating-system/thread-runtime failure during reconciliation worker startup. The test verifies the adapter does not retain a phantom worker reference, leaves the stop signal set, and returns health to a terminal stopped state. Existing runtime rollback was already present; this milestone closes its missing test coverage. Test added, not executed in this remote editing session.

## 2026-12-28 — Isolate reconciliation observer payloads from health state

- Reconciliation health now stores a deep-copied result snapshot and status observers receive a separate deep copy. A callback can no longer mutate nested recovery summaries or issue lists retained in internal health state.
- Added a regression where an observer deliberately mutates nested payload fields and verifies the stored health snapshot remains intact. Test added, not executed in this remote editing session.

## 2026-12-28 — Whitelist reconciliation health summaries

- Recovery and Helix callbacks now publish only a bounded allowlist of exact primitive summary fields. Unknown keys and arbitrary object values are discarded before health snapshots or status observers receive them; counts are exact non-negative integers with a hard upper bound, and partial-reason arrays are bounded plain strings.
- Added a regression proving arbitrary objects in otherwise valid exact-dictionary results are not copied into health. Test added, not executed in this remote editing session.

## 2026-12-28 — Require plain recovery reason strings

- Redemption recovery classification now requires exact built-in strings before checking status reason allowlists. This prevents custom `str` subclasses from running attacker-controlled hashing or equality code during worker health accounting.
- Added a regression using hostile string subclasses in both recovery summaries. Test added, not executed in this remote editing session.

## 2026-12-28 — Treat malformed Helix reconciliation results as degraded

- A non-exact-dictionary result from the authoritative redemption reconciliation callback is now explicitly classified as a Helix reconciliation issue. The worker no longer reports a healthy cycle merely because the two independent repair callbacks succeeded; the invalid result remains visible and triggers the existing bounded exponential retry backoff.
- Strengthened the hostile-dictionary regression to assert degraded health and failure accounting. Test updated, not executed in this remote editing session.

## 2026-12-28 — Validate redemption reconciliation result records exactly

- Supervised redemption recovery and Helix reconciliation now accept only exact built-in dictionaries from result callbacks. Dict subclasses are normalized to invalid-result markers before any custom mapping methods can execute, avoiding untrusted `.get()`/iteration behavior in the worker's health and backoff path.
- Added a regression using hostile dict subclasses for both recovery and Helix results. Test added, not executed in this remote editing session.

## 2026-12-28 — Reject reconnect while the previous redemption worker is exiting

- Reconciliation startup now distinguishes an active worker from a worker whose stop signal is already set. It remains idempotent for a healthy active worker, but fails startup while an older worker is still unwinding rather than silently treating that worker as the new connection's scheduler.
- Added a regression test that holds a stopping worker alive and verifies restart fails closed without clearing its reference or stop signal. Test added, not executed in this remote editing session.

## 2026-12-28 — Publish reconciliation stopped state only on worker exit

- Self-initiated disconnect from a reconciliation status callback previously marked the worker stopped and cleared its thread reference before the current thread had actually exited. The worker now owns terminal-state publication in a `finally` block; self-stop leaves health at `stopping` until the thread exits, while external stop continues to join and publish completion.
- Strengthened the reentrant-disconnect regression to assert the intermediate stopping state and final stopped state after join. Test updated, not executed in this remote editing session.

## 2026-12-28 — Attempt both Twitch worker shutdowns on disconnect

- Provider disconnect now attempts redemption reconciliation and EventSub shutdown independently. A timeout or exception from one worker no longer prevents the other worker from receiving its stop request. Lifecycle reporting remains attached until both shutdowns succeed, preserving registry retry behavior.
- Added a regression test where reconciliation shutdown fails and verifies EventSub is still stopped and the lifecycle reporter is retained. Test added, not executed in this remote editing session.

## 2026-12-28 — Roll back both Twitch workers after partial startup failure

- Connection startup rollback now stops the redemption reconciliation worker as well as EventSub, collecting cleanup failures so one failed stop does not skip the other worker's cleanup. A partially launched reconciliation worker can no longer be left behind when startup raises.
- Added a regression test that launches a real worker thread and then simulates a startup exception, verifying both workers are stopped and scheduler state is cleared. Test added, not executed in this remote editing session.

## 2026-12-28 — Serialize Native Twitch adapter lifecycle transactions

- Added a dedicated reentrant adapter lifecycle lock around complete `connect()` and `disconnect()` operations. Concurrent disconnect can no longer stop workers halfway through an in-flight connect, and reconnect cannot race a prior disconnect's worker cleanup. Internal locked implementations preserve the public API and allow same-thread lifecycle callbacks to re-enter safely.
- Added a concurrency regression that blocks connect during OAuth status lookup, starts disconnect concurrently, then verifies connect completes before disconnect stops both workers. Test added, not executed in this remote editing session.

## 2026-12-28 — Cover reentrant redemption shutdown callbacks

- Added a concurrency regression for a reconciliation status observer that synchronously calls `disconnect()` from the worker thread. This exercises the reentrant callback-admission lock and the self-join avoidance path together, asserting the worker exits and health remains stopped without scheduling another run.
- Test added, not executed in this remote editing session.

## 2026-12-28 — Serialize redemption status callbacks with shutdown

- Redemption reconciliation status observers now share a reentrant admission lock with shutdown publication. A callback already admitted is allowed to finish before shutdown proceeds, while no new callback can begin after the stop signal is published. Reentrancy preserves observers that synchronously query health or disconnect the provider.
- Added a concurrency regression test proving shutdown waits for an in-flight observer and completes cleanly. Test added, not executed in this remote editing session.

## 2026-12-28 — Stop redemption reconciliation before the next Helix scan

- The supervised redemption worker now checks its stop signal after pending-delivery recovery and before starting the separate authoritative Helix scan. A disconnect arriving during repair no longer allows another outbound API workflow to begin.
- Updated lifecycle regressions to assert the Helix scan is skipped when pending recovery requests shutdown. Tests updated, not executed in this remote editing session.

## 2026-12-28 — Fence required-chat shutdown exceptions by claim

- Required-chat recovery now propagates a shutdown exception only while both the captured session generation and original opaque retry claim remain current. A late shutdown signal from a superseded provider attempt is discarded rather than escaping into the live socket worker; genuine owned shutdown still marks the retry stopped.
- Added a regression test for replacement of the retry claim before a late shutdown exception. Test added, not executed in this remote editing session.

## 2026-12-28 — Fence optional recovery shutdown exceptions by claim

- Optional recovery now propagates a shutdown exception only while the current session still owns at least one original retry claim. A stale adapter exception after all claims have been superseded is discarded, so it cannot terminate the active worker or disturb replacement retry state. Owned claims are still marked stopped before a genuine shutdown exception propagates.
- Added a regression test for claim replacement followed by a late shutdown exception. Test added, not executed in this remote editing session.

## 2026-12-28 — Ignore superseded optional authorization failures

- Optional recovery authentication handling now requires ownership of at least one original opaque retry claim as well as the current session. A late authorization failure from a superseded batch can no longer terminate the live worker or alter newer retry state.
- Added a regression test replacing the event claim before raising an authorization failure. Test added, not executed in this remote editing session.

## 2026-12-28 — Ignore superseded required-chat authorization failures

- Required-chat recovery now treats a lost retry-claim token like a retired session when handling authentication failures. A provider response from a superseded attempt can no longer terminate the live socket worker even if the session itself remains current.
- Updated the regression test to assert the replacement retry claim remains intact and the stale auth exception is ignored. Test added/updated, not executed in this remote editing session.

## 2026-12-28 — Publish optional recovery outcomes only for owned claims

- Optional recovery now filters provider outcomes against opaque claim tokens immediately before publication. If a manual retry replaces a claim while the provider request is in flight, that event's stale result is excluded from family health aggregation and retry history; if every claim was replaced, the old batch publishes nothing.
- Added a regression test for a replaced claim during a normal provider return. Test added, not executed in this remote editing session.

## 2026-12-28 — Fence stale optional transient failures before telemetry

- Optional recovery now checks session generation and outstanding claim ownership as soon as a generic provider exception is caught. Retired batches return before the completion clock or retry publication, avoiding unnecessary host callbacks and stale bookkeeping.
- Added a regression test that replaces the session during a transient provider failure and verifies only the initial scheduler clock runs. Test added, not executed in this remote editing session.

## 2026-12-28 — Ignore retired required-chat authorization failures

- Required-chat recovery now returns quietly when an authentication exception arrives after its session generation has been replaced. Previously, the stale exception could escape the recovery helper and terminate the replacement session's socket worker even though the old attempt no longer owned its retry claim.
- Added a regression covering session replacement during an in-flight provider authorization failure. Test added, not executed in this remote editing session.

## 2026-12-28 — Discard stale required-chat failures before telemetry

- Required-chat recovery now fences session generation and claim ownership immediately on the generic provider-failure path, before invoking the injected completion clock. Late failures from retired sessions can no longer trigger host telemetry callbacks or influence retry publication.
- Added a regression test asserting a stale provider failure skips the clock and recovery history. Test added, not executed in this remote editing session.

## 2026-12-28 — Fence optional recovery after provider return

- Optional subscription recovery now revalidates the captured session ID and generation immediately after the subscription adapter returns, before interpreting or publishing its result. A late normal return from a retired adapter is discarded just like a late exception.
- Added a regression test for replacement-session handoff during a normal provider return. Test added, not executed in this remote editing session.

## 2026-12-28 — Keep required-chat recovery clock outside status lock

- Required-chat retry now snapshots session/spec/retry state under lock, samples the injected clock outside it, then revalidates the session and object identities before claiming the single-flight recovery slot. This avoids executing host callbacks inside the status critical section without weakening stale-claim fencing.
- Added a lock-ownership regression test. Test added, not executed in this remote editing session.

## 2026-12-28 — Fence EventSub reader after notification retry callbacks

- The socket reader now rechecks its captured session generation immediately after pending-notification retry callbacks. If application admission synchronously replaces the session, the retired reader exits before socket I/O or later recovery scheduling.
- Added a regression that replaces the session from the retry hook and asserts no subsequent socket read. Test added, not executed in this remote editing session.

## 2026-12-28 — Keep EventSub status observers outside state locks

- State/history publication remains atomic under the status lock, while optional status observers now run after releasing it. This prevents observer-triggered lifecycle calls from inverting EventSub admission and lifecycle lock ordering.
- Added a regression asserting status observers run without status-lock ownership. Test added, not executed in this remote editing session.

## 2026-12-28 — Keep EventSub frame clock callbacks outside admission locks

- Notification and keepalive frame handling now samples the injected activity clock before acquiring notification/status locks, then applies the timestamp only after the existing stop and session-generation fence.
- Added a regression checking the clock callback owns neither lock for notification nor keepalive handling. Test added, not executed in this remote editing session.

## 2026-12-28 — Repair Native Action registry construction

- Removed a stale registration referencing an undefined `argument_to_variable` executor. Core registry construction now retains the implemented `argument_copy_to_variable` handler and registers variable deletion once.
- Added a focused regression that builds the complete Core executor registry and checks the expected argument/variable actions are available without duplicate types. Test added, not executed in this remote editing session.

## 2026-12-28 — Remove duplicate Native Action registration

- Removed the shadowed `core.json.object-values` registration so the single stricter implementation is consistently selected. The duplicate previously caused the earlier implementation to be silently overwritten during registry construction.

## 2026-12-28 — Strict profile records at Twitch reward resolution

- Reward profile lookup now accepts only plain dictionary records, avoiding execution of custom mapping overrides while resolving a provider redemption.
- Added a dispatch regression confirming subclassed profile records are rejected before queue admission. Test added, not executed in this remote editing session.

## 2026-12-28 — Sanitize Twitch reward titles

- Reward titles now pass through the same URL, domain and email redaction as other untrusted Twitch text before entering command context, prompts, history or action handlers.
- Added a dispatch-level regression for email-like reward titles. Test added, not executed in this remote editing session.

## 2026-12-28 — Enforce strict reward status identity types

- Twitch redemption status synchronization now rejects custom reward mappings, reward-ID string subclasses and broadcaster-ID string subclasses before storage access.
- Added regression coverage asserting malformed types never call the status store. Tests added, not executed in this remote editing session.

## 2026-12-28 — Tighten Twitch reward domain-boundary types

- Reward execution and status synchronization now require plain dictionaries and plain-string reward IDs, preventing custom mapping/string subclasses from crossing the native dispatch boundary.
- Added regression coverage for reward mapping, ID and title subclasses. Tests added, not executed in this remote editing session.

## 2026-12-28 — Redact contact details in Twitch reward redeemer names

- Native reward dispatch now redacts links, domains and email addresses in redeemer display names before those names reach templates, prompts, history or action handlers.
- Added a normalized EventSub regression asserting both user-facing display-name fields are sanitized. Tests added, not executed in this remote editing session.

## 2026-12-28 — Redact contact details in Twitch chat display names

- Native chat dispatch now applies the same link/domain/email redaction to the viewer display name that it already applies to command input, before the value reaches prompts, history or action handlers.
- Added a normalized EventSub regression confirming email-like display names are redacted. Tests added, not executed in this remote editing session.

## 2026-12-28 — Reject raw control characters in native command events

- Command event text validation now rejects control characters, DEL and unpaired Unicode surrogates before whitespace normalization, preventing malformed provider payloads from being silently rewritten into valid command labels or chat input.
- Corrected regression inputs to instantiate actual DEL/surrogate characters rather than literal backslash escape text.

## 2026-12-28 — Harden native command catalog text validation

- GetCommands discovery now rejects control characters, DEL and invalid Unicode surrogate code points in command labels before normalization or profile-ID derivation. Command names and provider IDs must be plain strings, preventing hostile string subclasses from entering identity resolution.
- Added focused catalog regressions for invalid Unicode/control text and string subclasses. Tests added; not executed in this remote editing session.

## 2026-12-28 — Add automated profile backup integrity tests

- Extracted canonical JSON serialization, SHA-256 digest generation and verification into a shared browser/CommonJS helper loaded before the Commands & Redeems editor.
- Added Node built-in tests for recursive key-order stability, array/type sensitivity, successful digest verification, changed-profile rejection and malformed/unsupported integrity metadata.
- Executed `node --test tests/test_profile_backup.js`: 4 tests passed.

## 2026-12-28 — Canonicalize profile backup integrity checks

- SHA-256 now covers a deterministic, recursively key-sorted JSON representation of the profile array, so harmless object-key reordering by editors or other JSON tools does not invalidate a backup.
- Schema-v2 integrity metadata identifies the canonicalization scope; imports reject unsupported or missing scopes rather than silently verifying a different representation.
- Schema-v1 imports remain compatible. Browser tests were not run in this remote editing session.

## 2026-12-28 — Add integrity verification to profile backups

- New dashboard exports use a SHA-256 digest over the exact serialized profile array and identify the backup as schema version 2.
- Import verifies the digest before profile validation or any server write; damaged or altered v2 backups are rejected. Existing schema-version-1 backups remain importable for compatibility.
- Verification uses the browser Web Crypto API. Focused manual/browser verification remains outstanding; tests were not run in this remote editing session.

## 2026-12-28 — Connect profile backup to the dashboard

- The Commands & Redeems export button now fetches a fresh, authoritative server-side profile snapshot before creating the downloadable backup, instead of exporting potentially stale browser state.
- The UI validates the export envelope, disables the control while exporting, reports failures, and still marks all exported profiles as disabled drafts for safe import.

## 2026-12-28 — Add command/redeem profile export API

- Added a portable, read-only profile backup endpoint (`GET /api/v1/commands-redeems/profiles/export`) with schema version and profile count. Export omits the optimistic-concurrency revision; imports continue to force drafts disabled.
- Added focused ProfileStore export coverage. Tests added, not executed in this remote editing session.

## 2026-12-28 — Add Native Action JSON object reconstruction

- Added `core.json.object-from-entries` to rebuild an object from ordered `[key, value]` pairs. Invalid entries and duplicate keys fail before writing; source arrays remain unchanged and serialized output is capped at 16 KB.
- Added runtime and definition regressions, dashboard editor and palette entry. Tests added, not executed in this remote editing session.

## 2026-12-28 — Add Native Action JSON object values

- Added `core.json.object-values` to extract property values into an ordered array without mutating the source. It validates JSON-compatible values and enforces the existing 16 KB output bound.
- Added runtime and definition regression coverage, dashboard editor and palette entry. Tests added, not executed in this remote editing session.

## 2026-12-28 — Add Native Action JSON object key rename\n\n- Added `core.json.object-rename` to rename an existing property in a copied object, preserving property order and values. Missing keys and collisions fail without mutating the source; output is capped at 16 KB.\n- Added runtime and definition regression coverage, dashboard editor, palette entry and contextual help. Tests have not yet been executed.\n\n## 2026-12-28 — Add JSON object defaults

- Added `core.json.object-defaults` to fill only missing properties from a defaults object. Existing values win even when explicitly null, false, zero or empty string; inputs remain unchanged and output is capped at 16 KB.
- Added runtime and definition regression coverage, dashboard editor, palette entry and contextual help. Tests added, not executed.

## 2026-12-28 — Add JSON object property omission

- Added `core.json.object-omit` to copy a JSON object while excluding a selected array of property names. Unknown keys are ignored, source order is preserved, cancellation is checked during traversal, and output is capped at 16 KB.
- Added runtime and definition regression coverage, dashboard editor, palette entry and contextual help. Tests added, not executed.

## 2026-12-28 — Add bounded nested JSON array flattening

- Added `core.json.array-flatten` with configurable expansion depth (1–16), stable item ordering, cancellation checks, and 4,096-item/16 KB output limits. The operation copies into a destination variable without mutating its source.
- Added runtime and definition regressions, dashboard editor, palette entry and contextual help. Tests added, not executed.

## 2026-12-28 — Support escaped JSON property paths

- Native JSON path operations now accept both existing dot-separated paths and RFC 6901-style slash paths. Slash paths support literal property names containing dots, slashes and tildes (`~1` and `~0` escapes) while preserving existing array-index and copy-on-write behavior.
- Added runtime regressions covering escaped object keys across get/set/delete and malformed escape rejection. Tests added, not executed in this remote editing session.

## 2026-12-28 — Validate Native Action loop conditions

- While conditions now validate selector, input name, operator and ignore-case flag before lookup/comparison. Malformed or unhashable configuration values return a structured failure instead of raising during set membership or being interpreted as an implicit argument lookup.
- Switch selector validation also requires a non-empty string name and safely rejects unhashable selector values.
- Added focused malformed-condition regression coverage. Tests added, not executed.

## 2026-12-28 — Bound Native Action While iteration limits

- Runtime While execution now accepts only integer iteration limits from 1 through 100. Invalid values, including booleans and non-integers, return a structured failure before loop execution rather than raising from range() or silently running an unbounded/zero-iteration loop.
- Added focused regressions for null, collection, boolean, fractional, zero and over-limit values. Tests added, not executed.

## 2026-12-28 — Reject malformed Native Action step types safely

- Runtime sequence execution now validates each step type as a bounded non-empty string before any set membership or executor lookup. Switch branch validation likewise checks the branch type before membership, so list/dict values produce a structured failed result instead of escaping as an unhandled type error.
- Added focused regressions for unhashable root step and switch-branch types. Tests added, not executed in the remote-only workflow.

## 2026-12-28 — Require canonical ASCII redemption timestamps

## 2026-12-28 — Fail closed on malformed native action envelopes
- The execution engine now validates the root action and its options mapping before reading enablement fields. Malformed caller data returns a structured failed result instead of leaking AttributeError or silently coercing an invalid action ID.
- Added regressions for non-object definitions and null/list options. Tests added, not executed in this remote-only workflow.


## 2026-12-28 — Require parseable timestamps for Helix reconciliation batches
- The durable redemption store now rejects Helix batch observations unless their timestamps parse as timezone-aware ISO timestamps. This prevents malformed observation metadata from being committed as authoritative reconciliation ordering data; validation remains atomic across the page.
- Added a focused regression for malformed, timezone-naive and impossible dates. Test added, not executed.


- Durable Twitch redemption status validation now rejects non-ASCII timestamps as well as control characters and oversized values. EventSub timestamps are protocol text; accepting Unicode lookalikes or multibyte suffixes created inconsistent representations across ordering, persistence and reconciliation.
- Added validation regressions for full-width numerals, emoji suffixes and newline input. Tests not executed in this remote editing session.

## 2026-12-28 — Bound delivery identities by encoded UTF-8 size

- Provider delivery identities are now limited to 256 encoded UTF-8 bytes rather than 256 Unicode code points. This aligns admission with durable JSON/storage boundaries and prevents multibyte identifiers from passing validation only to exceed downstream byte limits.
- Added boundary coverage for a 256-byte multibyte identity and a 260-byte identity. Tests not executed in this remote editing session.

## 2026-12-28 — Enforce ASCII reward IDs at recovery checkpoint writes

- The live EventSub recovery-progress setter now applies the same canonical ASCII decimal reward-ID validation as durable-history restoration. This prevents non-ASCII numerals from entering in-memory state and later being serialized as invalid checkpoints.
- Added regression coverage confirming Unicode numerals are rejected without state mutation while an ASCII reward ID remains accepted. Tests not executed in this remote editing session.

## 2026-12-28 — Require ASCII reward IDs in persisted recovery checkpoints

- EventSub connection-history restoration now validates redemption-recovery reward IDs as canonical ASCII decimal identifiers. Python's Unicode-aware `isdigit()` previously admitted non-ASCII numerals into persisted recovery state, despite Twitch IDs being ASCII provider identifiers.
- Added a schema-v7 recovery-progress fixture using Arabic-Indic numerals and verified the existing corruption/degraded-state test rejects it without partially restoring diagnostics. Tests not executed in this remote editing session.

## 2026-12-28 — Validate Twitch redemption update timestamps before storage

- The native dispatch boundary now validates the update timestamp's type, length and control/surrogate characters before calling the status adapter. This keeps permissive adapters from accepting malformed EventSub metadata and standardizes the rejection reason.
- Added regression coverage for null, non-text, oversized, control-character and surrogate timestamps; all must be rejected before persistence. Tests not executed in this remote editing session.

## 2026-12-28 — Validate redemption status at the dispatch boundary

- Native Twitch redemption-status synchronization now accepts only the terminal EventSub states `fulfilled` and `canceled` before invoking its persistence adapter. Malformed or non-terminal values are rejected consistently even when an alternate/mock store is permissive.
- Added regression coverage proving list/dict/null and `unfulfilled` statuses never reach storage. Tests not executed in this remote editing session.

## 2026-12-28 — Bound broadcaster-scoped redemption dedupe identities

- Native reward dispatch now accounts for the broadcaster-scoped prefix when validating opaque redemption IDs. An otherwise-valid maximum-length ID can no longer expand beyond the dispatch queue/durable dedupe identity limit and fail later with a misleading transport-delivery error.
- Added a regression proving overlong composite identities are rejected before queue admission. Tests not executed in this remote editing session.

## 2026-12-28 — Validate normalized Twitch event type before routing

- The native command/redeem service now rejects non-string normalized EventSub event types before dispatch-type set membership. Malformed list/dict values return `invalid_normalized_event` instead of raising `TypeError`.
- Added a routing regression and moved the persistence-diagnostics regressions inside the unittest class so test discovery executes them. Tests not executed in this remote editing session.

## 2026-12-28 — Fail closed on malformed dispatch persistence diagnostics

- Persistence readiness diagnostics now type-check the history status before set membership. Malformed list/dict values produce the stable unavailable warning rather than raising TypeError in dashboard/health reporting.
- Added regressions for both unhashable value shapes. Tests not executed in this remote editing session.

## 2026-12-28 — Reject unsafe Twitch chat sender identity fields

- Native Helix chat sender construction now rejects control characters and unpaired Unicode surrogates in the configured Twitch client ID and broadcaster ID before those values can reach HTTP headers or request payloads.
- Added constructor regressions for newline, carriage-return, NUL and surrogate input. Focused tests not executed in this remote editing session.

## 2026-12-28 — Fail closed on malformed held-chat moderation status

- Native Twitch held-message mapping now checks moderation status type before membership validation. A list/dict status supplied through a malformed normalized event produces the documented `ValueError` instead of leaking a `TypeError` from set membership.
- Added a regression for list-valued status. Tests not executed in this remote editing session.

## 2026-12-28 — Keep AutoMod revocation health isolated

- Twitch EventSub revocations for `automod.message.hold` and `automod.message.update` now degrade the `automod_messages` family, matching the family used during subscription setup and retry scheduling. Previously they incorrectly degraded the general `moderation` family, leaving AutoMod health/retry state inconsistent.
- Added a regression proving an AutoMod revocation marks only AutoMod message subscriptions unavailable while general moderation remains enabled. Tests not executed in this remote editing session.

## 2026-12-28 — Validate native global-variable trigger event metadata

- Global-variable trigger matching now fails closed unless the incoming variable name is bounded and control-free, scope is exactly `global` or `user`, operation is `created`, `updated` or `deleted`, and persistence is an actual boolean. Type-specific triggers continue to enforce their exact scope/operation contract.
- Added regression coverage for malformed values, including list-valued scope/operation fields that previously could raise during set membership. Tests not executed in this remote editing session.

## 2026-12-28 — Bound native custom-event trigger names

- The trigger router now validates both saved and delivered custom-event names as non-empty, trimmed, control-free strings of at most 128 characters before matching. Malformed or oversized names fail closed instead of being eligible for routing.
- Added focused regression coverage for empty, whitespace-only, control-character, oversized and non-string names. Tests not executed in this remote editing session.

## 2026-12-28 — Fence stale file-tail trigger admissions

- The file-tail scheduler now re-reads saved definitions immediately before queue admission and confirms the action, trigger, enabled state and watched path still match the active snapshot. Disabling/removing a trigger or changing its path while the safety check runs can no longer enqueue a line from stale configuration.
- Added regression coverage for concurrent disable and path-edit cases. Tests not executed in this remote editing session.

## 2026-12-28 — Fence stale native timer admissions after definition edits

- Before queueing a due timer, the scheduler now re-reads the saved definitions and confirms the action, trigger, enabled state and interval still match the configuration that became due. Edits made while safety checks run can no longer cause a deleted, disabled or rescheduled timer to enqueue from a stale snapshot.
- Added regression coverage for disabling a timer and changing its interval during the safety-check window. Tests not executed in this remote editing session.

## 2026-12-28 — Harden native custom-event dispatch

- The `event.custom` executor now validates its runtime mapping, supported fields, bounded event name and boolean `use_args` option before dispatch. It normalizes surrounding whitespace before placeholder expansion and routing, returning a controlled outcome for malformed input rather than raising or dispatching.
- Added regression coverage for malformed configuration, zero side effects on rejection and successful normalized event routing. Tests not executed in this remote editing session.

## 2026-12-28 — Harden local signal names and payload metadata

- Native `signal.send` now enforces the broker's bounded/control-free signal-name contract before dispatch and rejects non-text payload keys before enqueue. This prevents a mixed-key payload from being accepted by JSON key coercion and then raising while constructing the success result after the signal was already queued.
- Successful result metadata now reports the normalized signal name. Added regression coverage for pre-enqueue rejection and normalized success results. Tests not executed in this remote editing session.

## 2026-12-28 — Enforce native local signal executor contracts

- `signal.send` now validates its name, boolean options, argument mapping and allowed fields before dispatch. `signal.wait` validates its name, bounded integer timeout (1–30,000 ms), overwrite flag and allowed fields before registering a waiter; it also exits immediately when already cancelled.
- Malformed send requests cannot enqueue signals, and malformed wait requests cannot mutate timeout variables or block a worker. Added focused regression coverage. Tests not executed in this remote editing session.

## 2026-12-28 — Make local signal result delivery atomic

- The native `signal.wait` action now stages incoming payload variables and its result markers together, then commits them through the execution variable scope's atomic `set_many` operation. A malformed payload can no longer leave some variables written while later assignments fail.
- Preserved `overwrite_variables=false` behavior and added regression tests for atomic failure and overwrite protection. Tests not executed in this remote editing session.

## 2026-12-28 — Validate native global variable deletion and clear inputs

- Native `global.delete` now validates the variable name, supported global/user scope, persistence flag and optional result-variable name before invoking the store. Native non-persisted global clear operations reject unexpected configuration fields before clearing anything.
- Malformed non-string scopes are handled as controlled validation failures. Added regression coverage for unknown fields, missing names, invalid scope/persistence values and malformed clear payloads. Tests not executed in this remote editing session.

## 2026-12-28 — Validate native global variable read/write contracts

- Native `global.get` and `global.set` now validate mapping shape, required identifiers/value fields and allowed options before touching the global store. Unknown fields and malformed payloads return controlled execution outcomes rather than reaching persistence logic.
- Added focused regression coverage for unexpected fields and malformed writes. Tests not executed in this remote editing session.

## 2026-12-28 — Enforce strict native variable assignment inputs

- Native `variable.set` now requires exactly the documented `name` and `value` fields and rejects non-mapping configuration before changing execution context. This brings it in line with the strict input contract already applied to `argument.set`.
- Added regression coverage for unknown keys, null input and list input, confirming the target variable remains unchanged. Tests not executed in this remote editing session.

## 2026-12-28 — Enforce strict native argument and variable mutation inputs

- Native `argument.set` now requires exactly its documented `name` and `value` fields. Native `variable.increment` accepts only `name` and optional `amount`; both reject non-mapping configuration and unknown keys with controlled execution outcomes before mutating context.
- Added regression coverage proving unexpected fields and malformed configuration do not create or alter values. Tests not executed in this remote editing session.

## 2026-12-28 — Validate native Random Number provider output

- The Random Number executor now validates injected source results before publishing them into action variables. Float mode accepts only finite numeric values in `[0, 1)`; integer mode accepts only non-boolean integers within the requested inclusive range. Provider exceptions and invalid outputs become controlled execution failures, without writing partial result variables.
- Added regression coverage for NaN float output and out-of-range integer output. Tests not executed in this remote editing session.

## 2026-12-28 — Make native Random Number executor depend on the selected mode

- The Random Number executor previously required `random`, `randint` and `sample` on every injected source, even though its modes use only `random()` or `randint()`. It now validates only the method needed by the selected mode and rejects non-mapping configuration with a normal execution outcome rather than raising.
- Added regression coverage for float-only and integer-only random sources plus malformed configuration. Tests not executed in this remote editing session.

## 2026-12-28 — Enforce strict native action Delay configuration

- The native Delay executor now rejects non-mapping configuration and unknown fields instead of silently ignoring misspelled or unsupported options. Existing millisecond bounds, random-range validation, cancellation and shared execution-deadline behavior remain intact.
- Added focused regression coverage for unknown fields and malformed random flags. Tests not executed in this remote editing session.

## 2026-12-28 — Distinguish unverified Twitch moderator authorization

- Native moderation capability reporting now uses tri-state authorization semantics. A missing grant/scope or incomplete client is unsupported; unreadable or malformed moderator-grant metadata is unknown; only a verified connected moderator grant plus callable timeout/ban/unban operations is supported.
- This aligns moderation diagnostics with chat-send capability reporting and avoids presenting an OAuth storage failure as a confirmed permission denial. Added regression tests for unreadable and malformed grants. Tests not executed in this remote editing session.

## 2026-12-28 — Verify native Twitch moderation operation surface

- `chat.moderation` now reports supported only when the configured moderation client exposes callable timeout, permanent-ban, and unban operations in addition to the verified moderator grant. A partially wired client can no longer advertise a complete moderation capability.
- Added regression coverage for a correctly authorized but incomplete moderation client. Tests not executed in this remote editing session.

## 2026-12-28 — Verify native Twitch chat send capability against bot grant

- `chat.send` and `chat.reply` now require a readable connected bot grant containing `user:write:chat` and an available native sender before reporting supported. Missing scope/disconnected grants report unsupported; unreadable or malformed grant metadata reports unknown without exposing provider exception details.
- Added regression coverage for connected, missing-scope, disconnected and unreadable authorization states. Tests not executed in this remote editing session.

## 2026-12-28 — Report native Twitch chat capability from live subscription state

- The provider previously advertised `chat.receive` as supported unconditionally, even when the required EventSub chat subscription was unavailable or had never been confirmed. Capability reporting now follows the required subscription state: enabled → supported, unavailable → unsupported, and unconfirmed/malformed → unknown.
- Added regression coverage for all three states and malformed provider status. Tests not executed in this remote editing session.

## 2026-12-28 — Reject stale idempotency archive status snapshots

- Archive verification now checks each live keyed record's status and update timestamp as well as immutable identity. A checksum-valid export captured before a pending→running/terminal transition can no longer be accepted as current or bootstrapped over a newer journal state.
- Added regression coverage proving stale exports are incomplete while a fresh export verifies. Tests not executed in this remote editing session.

## 2026-12-28 — Make startup archive synchronization self-healing

- Configured idempotency archives are now reconciled on every startup when the active journal contains keyed invocations, even if no pending/running records remain. This retries a previously failed archive write after the journal-side recovery commit, avoiding a permanently stale archive.
- Added a failure-injection regression test: first synchronization fails after the journal is recovered, and a subsequent startup repairs the archive and restores keyed lookup. Tests not executed in this remote editing session.

## 2026-12-28 — Synchronize idempotency archive during startup recovery

- Startup reconciliation now refreshes the configured external idempotency archive after marking pending/running invocations interrupted. Previously, a crash-recovery status change could leave the archive stale and cause subsequent keyed lookups to fail closed indefinitely.
- Added regression coverage for archive bootstrap, startup reconciliation, and post-recovery keyed lookup. Tests not executed in this remote editing session.

## 2026-12-28 — Keep shutdown cancellation journal I/O outside scheduler lock

- Shutdown now marks queued cancellations as finalizing under the condition, persists each cancellation outside the lock, and only then publishes the cancelled status and finish time. This keeps queue snapshots responsive during slow journal storage and aligns shutdown with the normal cancellation boundary.
- Added a regression test that verifies the scheduler lock is available during journal I/O and terminal metadata is withheld until commit. Tests not executed in this remote editing session.

## 2026-12-28 — Serialize pending cancellation with durable journal state

- Pending-job cancellation now claims a finalizing state under the scheduler lock, performs the journal write outside the lock, and only then publishes the cancelled terminal state and finish timestamp.
- Duplicate cancellation is rejected during finalization; journal failures still mark durable scheduling degraded. Added a blocking-journal regression test. Tests not executed in this remote editing session.

## 2026-12-28 — Count finalizing invocations against action concurrency limits

- Action-wide concurrency accounting now includes invocations in terminal journal finalization. Concurrent submissions can no longer start during the gap between execution completion and durable terminal publication.
- Added a regression test that blocks the first terminal journal write and verifies a second concurrent invocation waits. The test fixture avoids a submit/worker scheduling race. Tests not executed in this remote editing session.

## 2026-12-28 — Serialize native action terminal journal transitions

- Added an explicit finalizing boundary: terminal state and finish time are published only after the terminal journal write completes. Cancellation is rejected once this boundary begins, preventing memory/journal disagreement.
- Queue snapshots and active-action checks include finalizing jobs. Added a blocking-journal regression test. Tests not executed in this remote editing session.

## 2026-12-28 — Make terminal queue snapshots internally consistent

- Publish a job's terminal timestamp under the scheduler condition alongside removal from the running set. Readers can no longer observe a terminal status with incomplete finalization metadata.
- Added a focused queue snapshot regression test. Tests not executed in this remote editing session.

## 2026-12-28 — Freeze queued native action context values

- Queue admission now snapshots argument and variable values into independent scopes. Caller mutations made after submission can no longer alter the queued invocation's inputs.
- Extended regression coverage to mutate nested arguments and variables while jobs are paused. Tests not executed in this remote editing session.

## 2026-12-28 — Tighten native action context validation

- Reject invalid caller execution contexts with a stable validation error before queue preparation; also corrected a malformed lifecycle rollback comment.
- Added focused regression coverage. Tests not executed in this remote editing session.

## 2026-12-28 — Isolate native action invocation contexts

- Queued actions now receive child argument/variable scopes and private metadata instead of mutating/reusing the caller's context; this prevents concurrent submissions from sharing invocation callbacks and state.
- Added a focused regression test for two queued submissions using the same caller context. Tests not executed (remote GitHub-only editing session).

## 2026-12-28 — Surface safe Commands & Redeems recovery in dashboard

- Added a dedicated dashboard section for eligible pre-delivery failures, reusing the existing guarded safe-retry flow and explaining that the underlying issue should be repaired before retrying.
- Tests not executed; remote GitHub editing only.

## 2026-12-28 — Surface unsupported Twitch EventSub notifications

- Unknown notification types remain safely ignored for forward compatibility, but the runtime now exposes a bounded count and last-seen type in diagnostics without retaining event payloads.
- Added a focused regression confirming unsupported payload content is not retained. Tests not executed.

## 2026-12-28 — Validate EventSub notification subscription metadata

- The frame parser now rejects malformed subscription type/version metadata before dispatch, preventing unhashable or invalid values from escaping the protocol boundary and disrupting the WebSocket worker.
- Added malformed-metadata regressions and updated the shared notification fixture to include Twitch's required subscription version. Tests not executed.

## 2026-12-28 — Enforce Twitch Guest Star event-specific payloads

- Guest update notifications now require a guest identity, slot and state; session begin/end notifications reject guest-slot fields.
- Settings updates reject non-null session/guest lifecycle details instead of silently mixing configuration and live session state.
- Added focused event-shape regressions; tests not executed.

## 2026-12-28 — Enforce Twitch Shared Chat end payload shape

- Shared Chat end notifications now reject active participant snapshots; begin/update remain the only lifecycle events carrying the participant list.
- Added a focused mixed-lifecycle regression test. Tests not executed.

## 2026-12-28 — Enforce Twitch shoutout event payload boundaries

- Sent shoutouts now reject received-sender fields; received shoutouts reject sent-shoutout participant and cooldown fields.
- Sent-shoutout cooldown timestamps must not precede the shoutout start.
- Added focused regression tests; tests not executed.

## 2026-12-28 — Enforce Twitch AutoMod hold/decision payload boundaries

- AutoMod hold events now reject decision-only status, and decision events reject hold-only timestamp/severity/category fields.
- Hold timestamps are checked against EventSub delivery time so a notification cannot predate the held message.
- Added focused regression tests; tests not executed.

## 2026-12-28 — Enforce Twitch Hype Train end-event shape

- Hype Train end notifications now require ended_at; begin/progress notifications reject terminal end timestamps.
- Added focused lifecycle regression coverage. Tests added, not executed.

## 2026-12-28 — Enforce Twitch charity campaign lifecycle shape

- Charity campaign start/progress events now reject terminal stop timestamps; only stop notifications may carry stopped_at.
- Added focused lifecycle regression coverage. Tests added, not executed.

## 2026-12-28 — Enforce Twitch poll lifecycle payload shape

- Poll begin/progress events now reject end-only timestamps and winning-choice data rather than silently accepting contradictory terminal fields.
- Added focused active-poll lifecycle regressions. Tests added, not executed.

## 2026-12-28 — Enforce Twitch prediction lifecycle payload shape

- Prediction begin/progress events now reject lock/end-only fields, and lock events reject end-only details. This prevents contradictory future-state data from reaching native dispatch while preserving lock/end event payloads.
- Added focused lifecycle-shape regressions. Tests added, not executed.

## 2026-12-28 — Enforce Twitch goal lifecycle timestamp shape

- Goal begin/progress notifications now reject an end timestamp; only goal-end events may carry `ended_at`. This prevents contradictory lifecycle payloads from entering native dispatch. Added begin/progress regressions. Tests added, not executed.

## 2026-12-28 — Validate Twitch stream marker URL authority

- Stream marker URLs now reject embedded credentials, nonstandard ports, fragments and malformed authorities instead of accepting any string beginning with `https://`. Added hostile-URL regression cases and retained the normal Twitch video URL path. Tests added, not executed.

## 2026-12-28 — Enforce Twitch stream lifecycle schema boundaries

- Offline stream notifications now reject online-only started_at and stream type fields rather than silently accepting a mixed lifecycle payload.
- Added regression coverage for both mismatched fields. Tests added, not executed.

## 2026-12-28 — Unify Twitch chat timestamp validation

- Chat-message notifications now use the shared strict RFC3339 validator when provider metadata includes a message timestamp. Invalid compact/extension formats are rejected instead of being forwarded to triggers.
- Added a focused malformed metadata timestamp regression. Test added, not executed.

## 2026-12-28 — Unify Twitch cheer timestamp validation

- Routed native cheer notification timestamps through the shared strict RFC3339 validator, removing a permissive parsing path that accepted compact ISO timestamps.
- Added a malformed timestamp regression. Test added, not executed.

## 2026-12-28 — Enforce strict RFC3339 follow timestamps

- Replaced permissive follow-event timestamp parsing with the shared strict EventSub timestamp validator. Compact dates, missing timezones, invalid calendar dates and space-separated timestamps are rejected before dispatch.
- Added focused malformed-timestamp regressions. Tests added, not executed.

## 2026-12-28 — Enforce Twitch ban event chronology

- Ban notification timestamps must not precede the actual ban start timestamp. The check compares timezone-aware parsed values and applies to permanent and temporary bans.
- Added a regression for a notification timestamp earlier than the ban start. Tests added, not executed.

## 2026-12-28 — Reject invalid Twitch timeout windows

- Temporary ban notifications now require the end timestamp to be strictly later than the ban start, comparing parsed timezone-aware timestamps rather than raw strings.
- Added regression coverage for equal, earlier, and offset-equivalent end times. Tests added, not executed.

## 2026-12-28 — Bind AutoMod notifications to the configured moderator identity

- EventSub AutoMod notifications are now checked against both the configured broadcaster and the bot/moderator identity before normalization. This prevents a valid-looking event for another moderator in the same channel from entering the runtime dispatch path.
- Added a regression for mismatched moderator identity; tests added, not executed.

## 2026-12-28 — Keep opaque Streamer.bot identities out of text redaction

- Command resource IDs and viewer IDs now bypass URL/email redaction after strict identity validation. Previously, a syntactically valid opaque ID resembling a URL or email address could be rewritten before profile correlation or cooldown accounting.
- Added regressions for domain-, email- and URL-shaped root and viewer IDs. Tests added, not executed.

## 2026-12-28 — Preserve opaque Streamer.bot command and viewer identities

- Native command event validation now rejects whitespace in provider command resource IDs and viewer IDs instead of silently trimming/collapsing it. This prevents malformed identity values from being normalized into a different saved command profile or viewer cooldown bucket; ordinary display/message whitespace normalization is unchanged.
- Added focused regressions for leading, trailing, embedded and tab whitespace in both identity fields. Tests added, not executed.

## 2026-12-28 — Expire stale command/redeem rate entries after clock rollback

- DispatchGate now prunes every expired rate-window entry rather than assuming deque timestamps are ordered. A backwards clock adjustment can no longer leave stale entries trapped behind a future-dated head and cause false rate-limit denials.
- Added a regression covering a forward timestamp, rollback, and subsequent expiry. Test added; execution pending in the connector-only workflow.

## 2026-12-28 — Commit redemption rotation only after durable checkpoint

- Fixed a reconciliation reservation ordering gap: the in-memory per-reward cursor is now published only after the durable checkpoint write succeeds.
- A storage failure while reserving a batch therefore leaves the in-memory cursor unchanged and cannot skip work on the next attempt.
- Added a focused regression test for checkpoint-write failure. Tests not executed in this connector-only workflow.

## 2026-12-28 — Isolate Twitch reconciliation health snapshots

- Changed the redemption reconciliation health accessor to return a deep copy of its nested result payload.
- Dashboard/API consumers can no longer mutate worker-owned recovery issue lists or nested recovery counters through a shallow snapshot.
- Added a regression test that mutates a returned snapshot and verifies internal health remains unchanged. Tests not executed in this connector-only workflow.

## 2026-12-28 — Preserve last successful redemption recovery timestamp

- Redemption reconciliation health no longer advances `last_successful_run` when the Helix scan completes but EventSub overflow or pending-delivery recovery remains partial or failed.
- The previous successful timestamp is preserved until the entire supervised recovery cycle completes without recovery issues.
- Updated the partial-recovery regression to assert that a prior success timestamp is retained. Tests not executed in this connector-only workflow.

## 2026-12-28 — Keep EventSub diagnostics available during clock failure

- Guarded the diagnostics time sample against exceptions, booleans and non-finite values.
- Retry countdowns are now reported as unknown when the monotonic timebase is unavailable, rather than failing the entire diagnostics request or inventing a misleading countdown.
- Added an explicit retry-scheduler `clock_available` signal and regression coverage. Tests not executed in this connector-only workflow.

## 2026-12-28 — Avoid redundant EventSub retry clock reads

- Notification retry deadlines now reuse the already captured monotonic loop timestamp rather than calling the injected clock again after consumer callback work.
- This prevents a redundant clock failure from terminating the WebSocket reader after retry processing and keeps the retry delay anchored to the scheduler's current turn.
- Added a deterministic finite-clock regression test. Tests not executed in this connector-only workflow.

## 2026-12-28 — Keep EventSub delivery recovery independent of telemetry clock

- Retry progress timestamps now tolerate invalid, non-finite or failing injected clocks; telemetry records a null timestamp rather than aborting delivery recovery.
- Successful admission reuses the validated per-attempt timestamp, avoiding a second clock call after the consumer has accepted the event.
- Added a regression test proving queued events still reach the consumer when telemetry timekeeping fails. Tests not executed in this connector-only workflow.

## 2026-12-28 — Correct terminal EventSub retry outcome telemetry

- Fixed retry telemetry so callback exceptions are recorded as the explicit terminal `callback_error` outcome instead of leaving a stale `idle` or `backpressured` status.
- Preserved the at-most-once policy for ambiguous callback exceptions: the pending item is removed and deduplicated rather than retried.
- Added a regression test asserting the terminal outcome, queue removal and single callback invocation. Tests not executed in this connector-only workflow.

## 2026-12-28 — EventSub pending-admission recovery telemetry

- Added bounded counters and monotonic timestamps for local retry attempts and successful admissions, plus a small allowlisted last-outcome field (idle, backpressured, admitted or callback error).
- Operators can now distinguish a queue that is merely pending from one whose retry loop is actively making progress, without exposing event payloads or delivery IDs.
- Added a focused backpressure-to-recovery diagnostics test. Tests not executed in this connector-only workflow.

## 2026-12-28 — Surface pending EventSub notification admissions

- Connected EventSub health now reports a degraded state while notification admissions remain queued, instead of appearing healthy when callback admission is still backpressured.
- Operator guidance points to consumer backpressure and the supervised retry queue; the exact delivery identifiers and payloads remain private.
- Added a focused health regression test. Tests not executed in this connector-only workflow.

## 2026-12-28 — Correct EventSub storage diagnostics snapshot

- Corrected the earlier incomplete diagnostics repair: storage health is now read from the actual persistence fields while holding their owning status lock, rather than unpacking an undefined mapping.
- Notification counters remain captured under the notification lock, avoiding cross-lock reads of persistence state.
- The existing diagnostics regression now exercises the previously broken path and asserts storage health fields. Tests not executed in this connector-only workflow.

## 2026-12-28 — Fix EventSub notification diagnostics snapshot

- Fixed a runtime NameError in notification diagnostics: storage fields were accidentally copied from an undefined local mapping.
- Snapshot storage status, error, failure count and dirty state under their owning status lock, then merge that safe snapshot into notification metrics.
- Extended the existing deduplication diagnostics test to exercise storage health fields. Tests not executed in this connector-only workflow.

## 2026-12-28 — EventSub notification admission retry backoff

- Replaced per-reader-turn retries of explicitly rejected notification callbacks with a bounded 1–30 second exponential retry cadence.
- Successful progress resets the cadence; a still-pending queue with no admissions backs off to reduce pressure on an overloaded runtime while preserving keepalive and subscription scheduling.
- Added deterministic reader-loop regression coverage. Tests not executed in this connector-only workflow.

## 2026-12-28 — Strict pending EventSub delivery recovery accounting

- The supervised reconciliation worker now treats missing, boolean, negative or malformed pending/retried counters as a failed recovery result instead of silently reporting healthy.
- A delivery batch is healthy only when it returns an allowlisted completion reason, valid non-negative integer counters and zero remaining pending admissions.
- Added a focused regression test for malformed negative backlog accounting. Tests not executed in this connector-only workflow.

## 2026-12-28 — Final Twitch history flush on shutdown

- Fixed a shutdown durability gap: the final persistence attempt now bypasses the normal five-second retry backoff, so a transient write failure shortly before shutdown does not suppress the last flush.
- Normal runtime writes retain the bounded retry cadence; only the explicit final shutdown flush is forced.
- Added a focused regression test covering a failed write followed by successful forced flush. Tests not executed in this connector-only workflow.

## 2026-12-28 — Twitch recovery-history retry visibility

- Exposed whether durable history is dirty and awaiting its bounded automatic retry, plus a capped write-failure count.
- Dashboard distinguishes synchronized storage from unsaved changes and shows when a retry is pending, allowing operators to verify recovery after a later successful write.
- Kept filesystem paths and raw storage error details private; added adapter regression coverage and refreshed dashboard asset version. Tests not executed in this connector-only workflow.

## 2026-12-28 — Recovery-history storage health

- Runtime health now surfaces whether durable EventSub recovery history is unconfigured, ready, healthy or degraded.
- Dashboard exposes persistence health independently from subscription retry state; storage error strings and filesystem paths are deliberately excluded.
- Added focused adapter regression coverage and refreshed the dashboard asset version. Tests not executed in this connector-only workflow.

## 2026-12-28 — Durable Twitch subscription recovery history

- Extended the existing atomic EventSub history document to persist required-chat recovery attempts as well as optional per-event recovery history.
- Rehydrates required-chat history on startup; optional recovery records now accept the blocked outcome already emitted by the scheduler instead of invalidating the entire history document.
- Recovery records are persisted immediately after updates, within the existing bounded/atomic storage path. Added restart regression coverage. Tests not executed in this connector-only workflow.

## 2026-12-28 — Per-event Twitch recovery diagnostics

- Runtime health now includes a bounded per-family/event-type recovery view with current retry status, attempt count and latest outcome/timing.
- Dashboard renders each affected EventSub contract separately so recurring failures can be isolated instead of hidden in aggregate counters.
- Added focused adapter regression coverage and refreshed dashboard asset version. Tests not executed in this connector-only workflow.

## 2026-12-28 — Twitch recovery attempt timing

- Runtime health now includes the latest required-chat and optional-subscription recovery outcome with a validated wall-clock timestamp and attempt duration.
- Dashboard renders local attempt time and duration, while treating malformed, non-finite, negative or overlong values as unknown. Raw error details remain excluded.
- Added focused regression coverage for valid and malformed timing data; refreshed dashboard asset version. Tests not executed in this connector-only workflow.

## 2026-12-28 — Twitch recovery outcomes in dashboard health

- Added bounded summaries of optional subscription retry states (running, blocked, exhausted, etc.), recent recovered/failed/blocked outcomes and the last required-chat recovery outcome.
- Dashboard now exposes these operational results alongside unavailable and queued counts, making retry activity distinguishable from completion/failure without exposing provider error strings or raw event history.
- Added adapter summary regression coverage and refreshed the dashboard asset version. Tests not executed in this connector-only workflow.

## 2026-12-28 — Twitch recovery action completion refresh

- A successful manual EventSub subscription retry now forces a fresh runtime-health read so operators see updated unavailable/queued counts and subscription state without waiting for the normal dashboard polling cycle.
- Forced refreshes requested during an in-flight health read are coalesced and run immediately after that read completes, preserving the existing single-request guard and polling throttle.
- Updated the dashboard asset version. Tests not executed in this connector-only workflow.

## 2026-12-28 — Twitch recovery controls reflect actual subscription state

- Runtime health now exposes a small, allowlisted subscription recovery summary: required chat state, count of unavailable optional subscriptions, queued optional retries and required-chat retry state. Raw provider error/reason strings are not forwarded.
- Dashboard renders only the recovery actions that are currently applicable; it no longer offers manual retry buttons when no matching subscription is unavailable.
- Added focused adapter health coverage and bumped the dashboard asset version. Tests not executed in this connector-only workflow.

## 2026-12-28 — Twitch dashboard subscription recovery controls

- Fixed the dashboard health validator dropping the newly added recovery summary before rendering, so degraded-state details now actually reach the UI.
- Added operator controls to schedule recovery for all unavailable optional subscriptions or the required chat subscription using the existing authenticated EventSub retry endpoint. Controls validate the bounded response, prevent duplicate clicks and report session/readiness conflicts without exposing provider payloads.
- Bumped the dashboard asset version to refresh cached clients. Tests not executed in this connector-only workflow.

## 2026-12-28 — Twitch recovery dashboard detail

- Extended the compact native Twitch health contract with a bounded recovery summary: worker state, allowlisted recovery issue categories, last successful Helix scan, next scheduled attempt and consecutive failures.
- Dashboard now surfaces those details and an explicit degraded-state notice, rather than hiding partial recovery inside the generic last-result message. Added adapter contract coverage. Tests not executed in this connector-only workflow.

## 2026-12-28 — Twitch recovery health reflects partial work

- Redemption reconciliation no longer reports a fully healthy cycle merely because the authoritative Helix scan succeeded. Partial/failed overflow recovery, unavailable recovery diagnostics, or a remaining EventSub admission backlog now mark the worker degraded, increment its consecutive failure counter and apply bounded exponential backoff.
- Keeps Helix's successful timestamp distinct from overall recovery health, and emits a degraded status event with explicit recovery issue keys. Updated focused worker tests. Tests not executed in this connector-only workflow.

## 2026-12-28 — Dashboard safe-recovery workflow

- Added an authenticated read-only endpoint exposing only currently eligible, unexpired pre-delivery recovery candidates (bounded to 100). Candidate metadata omits event context and profile payload.
- Dashboard now lists eligible command/redeem deliveries with expiry and a one-click retry action. Requests submit only the provider event identity and rely on the server-held one-shot grant, normal validation and durable dedupe reacquisition.
- Added focused service coverage for candidate exposure and bounds. Tests not executed in this connector-only workflow.

## 2026-12-28 — Authenticated safe-dispatch recovery endpoint

- Added `POST /api/v1/commands-redeems/retry-safe-delivery`, protected by the existing authenticated, same-origin mutation pipeline. It accepts only a provider event identity; profile and normalized context are retained internally from the original validated queue envelope and are never supplied by the browser.
- One-shot recovery continues through normal validation and durable dedupe reacquisition. The endpoint records a minimal audit event and returns conflict when no safe grant exists. Added focused retained-context regression coverage. Tests not executed in this connector-only workflow.

## 2026-12-28 — One-shot operator recovery for safe dispatch failures

- Added `retry_safe_delivery()` for an explicitly authorized re-admission after a delivery failed before the handler boundary. Grants are in-memory, one-shot, expire after ten minutes, are bounded to 512 entries, and are bound to the original profile identity.
- Recovery always goes through normal profile/context validation and durable dedupe claim acquisition. No grant is issued if durable claim release fails; ambiguous handler failures remain ineligible.
- Added focused tests for successful recovery, one-shot consumption and rejection of ambiguous failures. Tests not executed in this connector-only workflow.

## 2026-12-28 — Dispatch retry-safety classification

- Per-profile dispatch diagnostics now classify outcomes as `safe_after_repair`, `manual_review` or `not_applicable`. Only known pre-delivery random-value storage failures qualify for retry after repair; uncertain provider-side effects remain manual-review-only to avoid duplicate messages or actions.
- Dashboard profile cards display the classification and matching guidance. Added focused regression coverage. Tests not executed in this connector-only workflow.

## 2026-12-28 — Actionable per-profile Commands & Redeems diagnostics

- Extended the dashboard's Commands & Redeems health panel to show the eight most recently active profiles with kind, profile ID, last outcome, failure count and the dispatch service's recovery guidance. Entries are validated and rendered exclusively through text nodes; raw event payloads remain unavailable to the UI.
- Bumped the static module cache key. Frontend tests not executed in this connector-only workflow.

## 2026-12-28 — Dashboard Commands & Redeems worker health

- Added a read-only dashboard panel for the command/redeem dispatch service using the existing runtime snapshot. It exposes worker state/count, queue depth/capacity/drop count, worker errors, tracked profile count and history/dedupe persistence health without displaying profile identifiers or event payloads.
- Added throttled refresh and bounded schema validation with text-only DOM rendering. Frontend tests not executed in this connector-only workflow.

## 2026-12-28 — Dashboard native Twitch runtime health panel

- Added a read-only dashboard panel backed by the unified runtime snapshot. It surfaces EventSub connection state, redemption worker state/failures, admission/rejection/callback counters, pending notifications, overflow and delivery-storage status. The panel validates its input and renders values through text nodes; it does not expose raw event payloads or internal recovery details.
- Wired a throttled refresh into the dashboard and updated the static asset cache key. Frontend tests not executed in this connector-only workflow.

## 2026-12-28 — Publish unified Twitch health through runtime snapshots

- Headless runtime snapshots now consume the native Twitch adapter's combined `runtime_health()` contract, exposing EventSub transport, notification admission and redemption reconciliation together for dashboard/diagnostics consumers. Older adapters retain a transport-only fallback; failures remain sanitized.
- Updated focused runtime snapshot tests for the unified schema and fallback error behavior. Tests not executed in this connector-only workflow.

## 2026-12-28 — Unified Twitch runtime health snapshot

- Added `runtime_health()` to combine EventSub transport diagnostics, supervised redemption reconciliation state, and bounded notification-admission counters in one operator-facing snapshot. Per-event overflow counters are bounded and malformed metric values are omitted; raw notification payloads and pagination cursors are never exposed.
- Added focused coverage for combined health and metric sanitization. Tests not executed in this connector-only workflow.

## 2026-12-28 — Keep Twitch delivery recovery running during Helix outages

- Reordered the supervised cycle so EventSub overflow repair and pending-notification retries run before the Helix redemption reconciliation. A temporary Helix API failure therefore no longer starves independent local EventSub recovery; failure health now retains the recovery results for diagnosis.
- Added a regression test covering both recovery passes during a failed Helix reconciliation. Tests not executed in this connector-only workflow.

## 2026-12-28 — Isolate supervised Twitch recovery channels

- Separated EventSub overflow-history repair and retained-notification retries from the authoritative Helix redemption reconciliation result. Each bounded recovery pass now runs even if the other fails; its error is recorded in health diagnostics without incorrectly marking a successful reconciliation as degraded.
- Added regression coverage for recovery failure isolation and diagnostic reporting. Tests not executed in this connector-only workflow.

## 2026-12-28 — Supervise retained EventSub delivery recovery

- The native Twitch redemption reconciliation worker now also drains one bounded batch of locally retained EventSub notification admissions per successful cycle. Retry remains on the supervised worker rather than the WebSocket callback thread, and the batch result is exposed in reconciliation health for visibility into retried and still-pending deliveries.
- Added focused coverage that both overflow history recovery and pending-delivery recovery run in the supervised cycle. Tests not executed in this connector-only workflow.

## 2026-12-28 — Gate native command subscriptions against live command discovery

- The live Streamer.bot adapter now adds Command.Triggered only when GetCommands is also available and an enabled command profile matches a currently discovered provider command identity. Deleted/stale drafts no longer keep an unnecessary command event subscription active; unavailable or malformed command catalogs fail closed while preserving configured subscriptions.
- Added focused planner regressions for matching live identities, stale profiles, and unavailable/malformed command catalogs. Tests not executed in this remote-only workflow.

## 2026-12-28 — Enforce complete Twitch AutoMod participant identity

- AutoMod hold/update mapping now rejects empty or missing user, moderator and message IDs, empty held text, and malformed optional participant names/logins before runtime dispatch. Added focused identity-validation regressions; tests not executed in this remote-only workflow.

## 2026-12-28 — Validate Twitch chat notification payloads

- Native chat-notification mapping now validates broadcaster and non-anonymous chatter identities, anonymous-chatter semantics, badge/notice-data collection shapes, optional message shape, and shared-chat source broadcaster identity before dispatch. Added focused mapping regressions; tests not executed in this remote-only workflow.

## 2026-12-28 — Validate held Twitch chat message identity and moderation decisions

- The native event adapter now requires complete broadcaster/viewer/message identity and textual message content before exposing held-message events. Moderation-update events accept only Twitch's approved/denied decisions, preventing incomplete or invented states from reaching runtime triggers. Added focused mapping regressions; tests not executed in this remote-only workflow.

## 2026-12-28 — Preserve structured command identities during link redaction

- Restricted bare-domain/path redaction to free-text command messages and viewer display names. Structured command labels and resource/user identifiers are preserved, preventing dotted but valid labels or IDs from being rewritten and breaking profile resolution. Added a focused regression; tests not executed in this remote-only workflow.

## 2026-12-28 — Redact bare-domain links in Streamer.bot command events

- Aligned the strict `Command.Triggered` input adapter with the shared dispatch sanitizer: bare domains and domain paths are now redacted before entering command context, while email addresses remain classified as contact data rather than links. Added focused regression coverage; tests not executed in this remote-only workflow.

## 2026-12-28 — Suppress duplicate EventSub deliveries after ambiguous callback failures

- Centralized terminal delivery bookkeeping and now persist deduplication identity when a consumer callback raises, both on first delivery and during retry. Since an exception may occur after partial side effects, a later provider duplicate no longer re-invokes the consumer. Explicit `False` rejections remain retryable.
- Extended the focused retry regression to assert both live delivery-ID and durable fingerprint deduplication. Test added, not executed in this remote-only workflow.

## 2026-12-28 — Validate durable EventSub retry envelopes at startup

- The history loader now validates every pending retry envelope before mutating live state. Malformed or unknown typed-event envelopes mark the persisted document degraded immediately instead of surviving startup and being silently dropped only when a retry callback runs; legacy mapping records remain compatible.
- Added a restart-loader regression for incomplete normalized-event envelopes. Test added, not executed in this remote-only workflow.

## 2026-12-28 — Synchronize EventSub persistence diagnostics

- Fixed a lock-ownership race in notification diagnostics: connection-history storage health is now copied while holding the status lock that owns those fields, then combined with notification counters under their own lock.
- Added a focused regression test covering degraded storage state, error code, failure count, and pending-write status.
- Test execution remains pending in this remote-only workflow.

## 2026-12-28 — Fix action palette parity regression matcher

- Corrected the palette parity test's regular expression so it matches whitespace between the HTML option tag and its value attribute. The prior escaped pattern matched a literal backslash and would not discover real palette options. Test execution is pending.

## 2026-12-28 — Correct EventSub recovery fixture fingerprint

- Updated the pending-delivery restart fixture to use the SHA-256 digest of its delivery ID, matching the production history-loader integrity contract. This prevents a false degraded-state result in the recovery test. Focused test execution remains pending.

## 2026-12-28 — Repair EventSub recovery test fixture

- Fixed a malformed indentation block in the pending-delivery restart regression test and initialized the bounded overflow-diagnostic fields used by the current loader. This restores test-module parseability and keeps the fixture aligned with the runtime state shape. Focused test execution is pending.

## 2026-12-28 — Expose membership group membership check in the editor

- Added the already-implemented `membership.group.contains` action to the native action palette. The editor already loads application-owned groups and checks the verified invoking viewer identity; this closes the discoverability gap. Added focused regression coverage, including a palette-to-definition parity guard that excludes only structural Switch branch nodes; tests not executed.

## 2026-12-28 — Share command/redeem profiles with the headless runtime\n\n- The dashboard and headless runtime previously constructed separate ProfileStore instances for the same JSON file. Runtime now accepts the dashboard-owned store and `get_runtime()` injects it, keeping profile edits and live dispatch reads on one in-process store. Added a focused identity regression test; tests not executed.\n\n## 2026-12-28 — Share application-owned action stores with the runtime\n\n- NativeActionService now accepts the runtime-owned membership-group and subscriber-counter stores. HeadlessRuntime injects the same instances used by the dashboard and trigger callbacks, preventing native actions and management APIs from reading/writing separate persistence files. Added an identity regression test; tests not executed.\n\n## 2026-12-28 — Correct While-loop iteration-limit comparison

- Fixed the post-budget condition recheck to use the same strict type comparison and case-insensitive text normalization as normal loop iterations. A loop whose condition remains true after its final permitted iteration now reliably reports the iteration-limit failure instead of silently completing. Added focused regression tests; tests not executed.

## 2026-12-28 — EventSub pending delivery overwrite protection

- Pending queue insertion now refuses a delivery key that is already queued, preserving the original event/fingerprint pair instead of silently replacing unadmitted work. Rejected duplicate insertions increment overflow diagnostics. Added regression coverage; tests not executed.

## 2026-12-28 — EventSub pending delivery identity validation

- Pending queue insertion now validates the delivery key and verifies its SHA-256 fingerprint before accepting a retry record. Invalid identity pairs fail closed and increment overflow diagnostics rather than poisoning in-memory state or producing a history file that startup would reject. Updated fixtures and added regression coverage; tests not executed.

## 2026-12-28 — Persisted EventSub fingerprint integrity

- Startup history loading now verifies that every pending delivery fingerprint is the SHA-256 digest of its delivery key. A mismatched key/fingerprint pair invalidates the history document rather than allowing corrupted deduplication state to be restored. Added regression coverage; tests not executed.

## 2026-12-28 — EventSub pending queue ownership

- The pending-admission storage helper now deep-copies accepted event payloads itself, rather than relying on callers to supply an isolated object. Invalid or uncopyable payloads fail closed as queue overflow. Added direct nested-mutation regression coverage; tests not executed.

## 2026-12-28 — EventSub retry snapshot isolation

- Pending retry callbacks now receive a deep copy rather than the queued event object. Explicitly rejected retries therefore preserve the original payload for subsequent attempts even if consumer code mutates its argument. Added repeat-retry regression coverage; tests not executed.

## 2026-12-28 — Immutable pending EventSub delivery snapshots

- Capture a deep copy of each identified normalized notification before handing it to consumer code. If the callback explicitly rejects admission after mutating its input, the retry queue now retains the original event payload and fingerprint association. Added snapshot-isolation regression coverage; tests not executed.

## 2026-12-28 — EventSub persistence clock resilience

- History persistence no longer lets an injected monotonic-clock exception escape its backoff gate or error handler. Clock failure permits a recovery write; if storage also fails, the dirty state is retained with an immediate retry deadline. Added regression coverage; tests not executed.

## 2026-12-28 — EventSub retry metric consistency

- Callback exceptions while retrying queued EventSub admissions now increment both callback-error and rejected counters, matching the initial-delivery path. Added a focused regression test; tests not executed.

## 2026-12-28 — Simplified serialized Twitch event admission

- Removed a redundant nested acquisition of the adapter's reentrant delivery lock. The generic callback now relies on the single outer critical section, keeping all event admission serialized with a simpler lock boundary. Existing regression coverage verifies callback execution occurs while the delivery lock is held; tests not executed.

## 2026-12-28 — Serialized Twitch event admission

- All normalized Twitch events now pass through the adapter's delivery lock, including non-redemption lifecycle/chat events. This prevents those callbacks from interleaving with redemption admission and its durable journal commit. Added focused lock-ownership regression coverage; tests not executed.

## 2026-12-28 — Twitch lifecycle broadcaster fencing

- Native Twitch stream online/offline events now require matching numeric channel/account IDs and, when an adapter is active, a matching adapter account identity. Compatibility lifecycle events retain their existing path. Added regression tests; tests not executed.

## 2026-12-28 — Atomic online/offline lifecycle updates

- Stream online/offline handlers now acquire their timestamp before mutating runtime state. Clock failures leave stream flags, source, detail, timestamp, and revision untouched. Added regression coverage for both lifecycle routes; tests not executed.

## 2026-12-28 — Strict Twitch reconnect generation validation

- Stream reconciliation now accepts only non-negative exact integer connection generations (excluding booleans, floats, strings, and null) before touching credentials or network state. Added fail-closed regression coverage; tests not executed.

## 2026-12-28 — Atomic stream-state reconciliation

- Compute the reconciliation timestamp before acquiring the state lock or mutating stream state. Clock failures now fail closed and preserve the previous state, source, detail, timestamp, and revision. Added regression coverage; tests not executed.

## 2026-12-28 — Validate reconciled Twitch stream snapshots

- Runtime now independently validates the Helix snapshot shape, broadcaster identity, cardinality, and numeric stream ID before changing authoritative stream state. Malformed or cross-channel results fail closed and leave state unknown. Added regression coverage; tests not executed.

## 2026-12-28 — Twitch stream reconciliation identity fence

- Native Helix reconciliation now validates numeric broadcaster IDs before credential access and verifies the active adapter identity matches the requested broadcaster. The committed state is captured under lock before status reporting to avoid a concurrent-state read race. Added regression tests; tests not executed.

## 2026-12-28 — Stream-state lookup transport safety

- Twitch Helix stream-state reconciliation now disables HTTP redirects, preventing an authenticated lookup from silently following an unexpected redirect. Added a focused transport regression test; tests not executed.

## 2026-12-28 — Consistent broadcaster-token policy

- Normalized remaining channel mutation credential checks to printable ASCII, closing the same Unicode-token gap across language, tag, category, branded-content and related Helix mutations. Added regression coverage; tests not executed.

## 2026-12-28 — Branded-content token enforcement

- Corrected the branded-content mutation to consistently reject non-ASCII and control characters in broadcaster tokens before network access. Regression coverage retained/added; tests not executed.

## 2026-12-28 — Branded-content mutation credentials

- Branded-content disclosure updates now enforce the same printable ASCII broadcaster-token policy as other channel mutations. Added pre-request rejection tests for whitespace, controls, and non-ASCII tokens; tests not executed.

## 2026-12-28 — Consistent channel mutation credentials

- Channel language, tag, and category mutations now reject non-ASCII and control characters in broadcaster tokens before sending requests. Added regression tests across all three operations; tests not executed.

## 2026-12-28 — Harden poll creation

- Poll creation now requires printable ASCII broadcaster tokens, matches acknowledgement choices against normalized submitted values, and requires a safe poll ID plus an explicit ACTIVE status. Added regression tests; tests not executed.

## 2026-12-28 — Harden prediction resolution

- Prediction resolution/cancellation now requires safe prediction and outcome IDs and printable ASCII broadcaster tokens; request payloads use the validated IDs directly. Added malformed-input regression coverage; tests not executed.

## 2026-12-28 — Harden prediction creation

- Prediction titles/outcomes now reject control characters and unpaired surrogates, broadcaster tokens require printable ASCII, and returned prediction IDs must match the safe identity format. Added regression tests; tests not executed.

## 2026-12-28 — Validate Twitch clip edit links

- Clip creation now accepts only the exact HTTPS Twitch Clips host and the matching clip-specific `/edit` path, rejecting credentials, alternate hosts, ports, query strings, and fragments. Added regression coverage; tests not executed.

## 2026-12-28 — Validate Twitch stream marker acknowledgements

- Marker creation now validates safe marker IDs, timezone-aware creation timestamps, bounded integer positions, and returned descriptions before exposing an acknowledgement. Ambiguous accepted mutations remain explicitly non-retryable. Added focused regression tests; tests not executed.

## 2026-12-28 — Enforce live stream response semantics

- Twitch Get Streams records must now explicitly identify as `live`; empty or unexpected stream types are rejected instead of being normalized as live. Added focused regression tests; tests not executed.

## 2026-12-28 — Harden Twitch live stream metadata

- Stream lookup now rejects blank required names/category names, empty or duplicate tags, and timestamps with invalid or missing timezone offsets. Added focused regression tests; tests not executed.

## 2026-12-28 — Validate Twitch channel tags and classifications

- Channel metadata parsing now rejects empty/whitespace-only tags, duplicate tags, and blank content-classification IDs/names. Added focused regression tests; tests not executed.

## 2026-12-28 — Tighten Twitch channel metadata identity

- Channel metadata now rejects whitespace-only broadcaster names and category names even when the fields are technically non-empty. Added direct model and Helix response regression tests; tests not executed.

## 2026-12-28 — Validate Twitch schedule chronology and pagination

- Schedule parsing now rejects non-increasing segment and vacation windows, partial vacation windows, malformed response cursors, and broadcaster tokens containing whitespace/control characters. Timestamp parsing consistently requires timezone-aware values. Added focused regression coverage; tests not executed.

## 2026-12-28 — Harden Twitch creator goals response validation

- Creator goal records now require bounded integer progress values, safe text and IDs, and timezone-aware creation timestamps. Broadcaster tokens reject whitespace/control characters before network access. Added focused malformed-record and token tests; tests not executed.

## 2026-12-28 — Validate optional Channel Points reward runtime fields

- Helix reward reads now validate nullable current-stream redemption counts and timezone-aware cooldown expiry timestamps rather than passing untrusted API values through. Added focused malformed-field and valid-null/UTC coverage; tests not executed.

## 2026-12-28 — Keep Helix token test doubles aligned with stale-token fencing

- Updated the Helix fake token provider to accept and record the rejected token passed by production's conditional invalidation API. This preserves test fidelity for delayed 401 responses without weakening the stale-token protection contract. Tests not executed.

## 2026-12-28 — Fail closed on invalid Twitch token cache clocks

- Validate the monotonic cache clock before reusing or requesting an app token. Exceptions, booleans, non-numeric values and non-finite timestamps now produce a sanitized token error before network activity. Added focused clock regressions; tests not executed.

## 2026-12-28 — Anchor Twitch app-token expiry to acquisition start

- Reuse the already-sampled monotonic timestamp when caching a newly issued app token. This avoids a second injected-clock failure after a successful token response and conservatively accounts for request latency. Added a focused clock-call regression; tests not executed.

## 2026-12-28 — Prevent transient required-chat retries from racing shutdown

- Required-chat recovery now rechecks the stop signal under the status lock immediately before publishing a transient failure and retry deadline. If shutdown won the race, the claim is released as stopped, prior health is preserved, and no retry history is emitted. Added focused regression coverage; tests not executed.

## 2026-12-28 — Preserve shutdown precedence in required-chat recovery

- Required-chat recovery now treats a shutdown request as authoritative when an in-flight provider call returns an authentication error late. It releases the retry claim as stopped and avoids overwriting the existing subscription health with a stale authorization failure. Added a focused race regression test; tests not executed.

## 2026-12-28 — Keep optional EventSub authorization recovery diagnosable when clocks fail

- Optional-contract authorization failures now publish blocked retry state and recovery history using the scheduler's already-validated timestamp, without making additional injected-clock calls while holding the status lock. This prevents a secondary clock exception from masking the terminal auth error or leaving claimed contracts stuck as running. Added a focused regression test; tests not executed.

## 2026-12-28 — Make authorization-revocation shutdown atomic

- Held the session ownership lock across the successful authorization-revocation state publication and stop request, closing a race where replacement-session initialization could otherwise be stopped by the retiring generation. Added a focused lock-boundary regression test; tests not executed.

## 2026-12-28 — Fence retiring EventSub revocations during reconnect handoff

- Revocations received from the retiring WebSocket are now ignored once a replacement session owns the client, preventing stale authorization revocations from stopping the new worker or corrupting its subscription health. Added stale/current-session regression coverage; tests not executed.

## 2026-12-28 — Match the Commands & Redeems history route exactly

- Tightened the history GET route to match the parsed URL path exactly rather than accepting arbitrary suffixes such as `/history-extra`. Added a focused route contract regression; tests not executed.

## 2026-12-28 — Make dispatch-history CSV exports complete and snapshot-consistent

- History exports now page through retained records in bounded batches instead of relying on one maximum-size API response. The export aborts if the history revision or matching count changes between pages, or if pagination stops before all matching records are retrieved. Added focused UI contract coverage; tests not executed.

## 2026-12-28 — Correct inspection clock failure contract

- Fixed the command/redeem eligibility inspection path to return its documented two-item `(accepted, reason)` result when the injected clock fails. The prior defensive catch incorrectly returned a three-item reservation tuple, breaking API callers. Existing regression coverage already asserts the correct shape; tests not executed.

## 2026-12-28 — Fail closed when the dispatch clock is unavailable

- Native command/redeem reservation and inspection now convert clock-provider exceptions into the stable `invalid_policy` rejection. This prevents a broken injected clock from escaping provider callbacks or terminating worker dispatch. Added reserve/inspect/evaluate/dispatch regression coverage; tests not executed.

## 2026-12-28 — Reject oversized dispatch timestamps safely

- Centralized finite timestamp validation for the native command/redeem gate. Oversized integer timestamps now fail closed as `invalid_policy` rather than leaking `OverflowError` from numeric conversion. Added reserve/inspect/evaluate/dispatch regression coverage; tests not executed.

## 2026-12-28 — Isolate command/redeem callback context

- Permission resolvers and dispatch handlers now receive shallow context copies. Callback mutation can no longer rewrite the caller's top-level event fields or change which user identity is charged to per-user cooldown. Added resolver/handler mutation regression tests; tests not executed.

## 2026-12-28 — Add transactional command/redeem handler dispatch

- Added DispatchGate.dispatch() to reserve capacity, execute handlers outside the lock, commit cooldown/rate accounting only on success, and release reservations on handler exceptions. Provider exception details are not leaked. Added focused success, rollback, invalid-handler and rejection tests; tests not executed.

## 2026-12-28 — Validate command/redeem dispatch gate capacity

- DispatchGate now validates its clock callback and bounds profile/user state capacities at construction, preventing invalid or unbounded retention settings. Added constructor regression tests; tests not executed.

## 2026-12-28 — Harden command/redeem profile API input types\n\n- ProfileStore get, enable/disable and delete operations now type-check profile kind and state before set membership. Malformed list/dict values return the documented ValueError instead of leaking TypeError through API handlers. Added focused regression coverage; tests not executed.\n\n## 2026-12-27 — Add Twitch cheer display-name filter

- Native cheer triggers now support exact, case-insensitive cheerer display-name matching. Missing/malformed event names and invalid configured names fail closed. Added focused regression coverage; tests not executed.

## 2026-12-27 — Add Twitch shoutout display-name filters

- Native shoutout triggers now support exact, case-insensitive source-channel display-name matching on receive events and target-channel display-name matching on create events. Invalid configuration and missing/malformed event names fail closed. Added focused regression tests; tests not executed.

## 2026-12-27 — Add Twitch raid channel display-name filters

- Native raid triggers now support exact, case-insensitive source and target channel display-name matching alongside ID/login filters. Missing, malformed and invalid configured names fail closed. Added focused regression coverage; tests not executed.

## 2026-12-27 — Add Twitch subscription display-name filtering

- Native subscription triggers now support exact, case-insensitive subscriber display-name matching alongside ID/login filters. Missing or malformed event names and invalid configured names fail closed. Added focused regression tests; tests not executed.

## 2026-12-27 — Add Twitch follow display-name filtering

- Native follow triggers now support exact, case-insensitive follower display-name matching alongside user ID/login filters. Invalid, missing or malformed names fail closed. Added focused matching and rejection regressions; tests not executed.

## 2026-12-27 — Add maximum Twitch charity amount filter

- Native charity campaign/donation triggers now support inclusive `maximum_amount` alongside `minimum_amount`. Thresholds are validated and reversed ranges fail closed. Added donation and campaign regression coverage; tests not executed.

## 2026-12-27 — Add maximum Twitch goal thresholds

- Native goal triggers now support inclusive maximum amount and progress-percentage filters alongside minimum thresholds. Values and paired ranges are validated, and reversed or malformed ranges fail closed. Added boundary and invalid-config regression coverage; tests not executed.

## 2026-12-27 — Add maximum Twitch prediction thresholds

- Native prediction triggers now support inclusive maximum aggregate points/users and per-outcome points/users alongside minimums. Threshold values and paired ranges are validated; malformed or reversed ranges fail closed. Added focused boundary and invalid-config regressions; tests not executed.

## 2026-12-27 — Add maximum Twitch poll vote filters

- Native poll triggers now support inclusive maximum total-vote and per-choice vote thresholds alongside minimums. Bounds are validated, reversed ranges fail closed, and configured choice ranges require valid vote counts. Added focused boundary and invalid-config regressions; tests not executed.

## 2026-12-27 — Correct Twitch moderation timestamp regexes

- Fixed over-escaped raw regular expressions for unban-request ISO timestamps and AutoMod held-at timestamps; valid EventSub timestamps now pass their intended shape checks.
- Existing AutoMod tests cover valid and malformed held-at values; added unban-request timestamp regressions. Tests not executed.

## 2026-12-27 — Fix unban-request timestamp validation

- Corrected an over-escaped ISO-8601 timestamp pattern that rejected valid Twitch unban-request timestamps.
- Added regression coverage for accepted ISO timestamps and malformed values. Tests added, not executed.

## 2026-12-27 — Bind Shield Mode actor to moderator identity

- Native Twitch Shield Mode triggers now require the normalized event actor ID to equal the validated EventSub moderator ID, in addition to broadcaster scope and moderator filters.
- Added regression coverage for mismatched and matching actor identities. Tests added, not executed.

## 2026-12-27 — Add suspicious-user classification set filters

- Native Twitch suspicious-user triggers now support any/all/none matching across the event's classification list, while retaining the existing exact single-classification filter.
- Added bounded, unique classification-list validation and focused regression coverage. Tests added, not executed.

## 2026-12-27 — Complete Twitch suspicious-user message text filters

- Native `channel.suspicious_user` message triggers now support case-insensitive contains, not-contains, exact, prefix and suffix filters. Configured message filters require a valid bounded message and remain limited to message events.
- Added focused regression coverage for all filter modes, mismatches, malformed values and update-event rejection. Tests added, not executed.

## 2026-12-27 — Expand Twitch unban request text filters

- Native `channel.unban_request` triggers now support case-insensitive contains, not-contains, exact, prefix and suffix matching for request messages and resolution text. Filters apply only to their corresponding create/resolve event and fail closed for absent or invalid text.
- Added focused regression coverage for all filter modes and mismatches. Tests added, not executed.

## 2026-12-27 — Complete Twitch ban and unban reason text filters

- Native `channel.ban` and `channel.unban` triggers now support case-insensitive reason contains, not-contains, exact, prefix and suffix filters. Configured filters require a valid bounded reason and compose with existing user, moderator and permanence filters.
- Added focused regression coverage for all filter modes, mismatches and invalid values. Tests added, not executed.

## 2026-12-27 — Complete Twitch warning message text filters

- Native channel.warning triggers now support case-insensitive message contains, not-contains, exact, prefix and suffix filters, including nested Twitch message text. These filters compose with reason filters and fail closed when message text is absent.
- Added focused regression coverage for all filter modes, invalid inputs and missing message text. Tests added, not executed.

## 2026-12-27 — Complete Twitch warning reason text filters

- Native `channel.warning` triggers now support case-insensitive reason contains, not-contains, exact, prefix and suffix filters. Configured reason filters fail closed when reason text is missing or invalid.
- Added focused regression coverage for all filter modes, mismatches and invalid inputs. Tests added, not executed.

## 2026-12-27 — Expand Twitch chat moderation trigger filters

- Native `channel.chat.message_moderation` triggers now support exact, prefix, suffix and negative-contains matching alongside existing contains matching. All filters are case-insensitive, composable and require a valid message body.
- Added focused regression coverage for matching and rejection cases. Tests added, not executed.

## 2026-12-27 — Complete Twitch AutoMod message filtering

- AutoMod hold/update triggers now enforce exact, prefix, suffix, contains and not-contains message filters consistently; any configured text filter requires a valid message body. Matching is case-insensitive and filter inputs remain bounded.
- Expanded focused regressions for all five filter modes and negative matches. Tests added, not executed.

## 2026-12-27 — Extend Twitch AutoMod message filters

- Native AutoMod hold/decision triggers now support case-insensitive exact-message, prefix and suffix filters alongside contains matching. Text filters are bounded and fail closed for missing or malformed message text.
- Added focused trigger-router regressions for positive matching, mismatches and invalid filter values. Tests added, not executed.

- 2026-12-27 — Correct Twitch Guest Star beta contract and add settings events
- Matched the current Twitch EventSub reference: the four documented Guest Star subscriptions use `beta`; the broadcaster OAuth grant requests `channel:read:guest_star` and is used with the broadcaster as `moderator_user_id`. Settings-update events are subscribed, validated and filterable. Added strict slot-count, boolean and layout validation.
- Added focused regression coverage; tests not executed.

- 2026-12-27 — Add native Twitch Guest Star EventSub support
- Added broadcaster-authorized subscriptions for Guest Star session begin/end and guest updates, bounded identity/state normalization, runtime dispatch, trigger routing/filtering and a dashboard catalogue definition. Optional-family recovery and health reporting include Guest Star.
- Added focused subscription, normalization, trigger-matching and catalogue regressions. Tests not executed.

## 2026-12-27 — Add Core Text Pad

- Added `core.text.pad` to pad an invocation-scoped text variable on the left or right to a requested character width using one Unicode pad character. Width, source and encoded output are bounded; cancellation and validation happen before destination mutation. Registered the native action type, exposed it in the dashboard palette with a structured editor, and added focused executor/UI contract tests. Tests have not been executed.

## 2026-12-27 — Add Core Text Ends With

- Added `core.text.ends-with` for literal suffix checks with optional case-sensitive matching, writing a boolean into an execution variable. Inputs are bounded and invalid requests preserve the existing destination.
- Registered the action, added its dashboard palette entry and structured editor, and added focused engine/UI contract tests. Tests added, not executed.

## 2026-12-27 — Add Core Text Starts With

- Added `core.text.starts-with` for literal prefix checks with optional case-sensitive matching, writing a boolean into an execution variable. Inputs are bounded and invalid requests preserve the existing destination.
- Registered the action, added its dashboard palette entry and structured editor, and added focused engine/UI contract tests. Tests added, not executed.

## 2026-12-27 — Add Core Text Slice

- Added `core.text.slice` to extract a character-indexed range from an invocation text variable. Start/end are validated as bounded non-negative integers, the end is exclusive, and invalid ranges preserve the destination.
- Registered the action, added its dashboard palette entry and structured editor, and added focused engine/UI contract tests. Tests added, not executed.

## 2026-12-27 — Add Core Text Length

- Added `core.text.length` to count Unicode code points or UTF-8 bytes from a text variable and store the numeric result in an invocation variable. Input is bounded to 16 KiB and invalid configuration leaves the destination unchanged.
- Registered the action, added its dashboard palette entry and structured editor, and added focused engine/UI contract tests. Tests added, not executed.

## 2026-12-27 — Add Core Text Contains

- Added `core.text.contains` to test literal text presence with optional case-sensitive matching, writing a boolean into an invocation variable. Source and search inputs are bounded and invalid requests preserve the prior destination.
- Registered the action, added a dedicated dashboard editor and palette entry, and added focused engine/UI contract tests. Tests added, not executed.

## 2026-12-27 — Add Core Text Join

- Added `core.text.join` to combine a bounded array of text values with a literal delimiter, optionally skipping empty items. Source arrays are capped at 256 entries and joined output at 16 KiB; invalid inputs fail before destination mutation.
- Registered the action, added its dashboard palette entry and structured editor, and added focused engine/UI contract tests. Tests added, not executed.

## 2026-12-27 — Add Core Text Split

- Added `core.text.split` to split an invocation text variable into a bounded array, with a non-empty literal delimiter and configurable maximum of 1–256 parts. The final part preserves any unsplit remainder; serialized output is capped at 16 KiB.
- Registered the action, added a dashboard palette entry and structured editor, and added focused engine/UI contract tests. Tests added, not executed.

## 2026-12-27 — Add Native Core Text Editors

- Added structured dashboard editors for Core Text Transform and Text Replace, including variable names, operation selection, literal search/replacement, and case/replace-all controls. Existing generic JSON editing remains available for other action types.
- Added dashboard contract coverage for the new controls. Tests added, not executed.

## 2026-12-27 — Add Core Text Replace

- Added `core.text.replace` for literal, optionally case-insensitive replacement with first-match or replace-all behavior. Source, search and replacement sizes are bounded; output overflow, invalid configuration and missing/non-text sources fail without mutating the destination.
- Registered the action in the supported catalogue and dashboard palette; added focused engine and UI contract tests. Tests added, not executed.

## 2026-12-27 — Add Core Text Transform Native Action
- Added `core.text.transform` for trim, lowercase, uppercase, title case, capitalization and reverse operations. It reads/writes invocation-scoped variables, enforces a 16 KiB UTF-8 limit, checks cancellation before mutation and leaves destinations unchanged on invalid inputs.
- Registered the action in the definition allowlist and added focused engine regressions for all operations, invalid source/operation and cancellation. Tests added, not executed.

- 2026-12-27 — Deterministic Core lookup outputs
- Core Get Argument and Get Variable now clear their destination variable when the requested source is absent, preventing stale values from earlier steps being mistaken for current lookup results. Added focused engine-level regressions for both lookup operations.
- Tests added but not executed.

- 2026-12-27 — Verify application-owned Core executor wiring
- Clarified the execution-engine contract: the engine remains inert by default, while NativeActionService explicitly registers reviewed invocation-local Core primitives alongside guarded provider executors.
- Added an integration regression proving a default service can execute a Core argument mutation through its actual engine and registry. Tests added but not executed.

- 2026-12-27 — Harden Twitch stream and poll enum routing
- Stream-online type and poll status fields now require strings before allowlist checks, preventing malformed payloads from escaping routing as `TypeError`. Added focused regressions for null, numeric, list and object values.
- Tests added but not executed.

- 2026-12-27 — Validate Twitch moderation event enum payload types
- Unban-request status and suspicious-user trust-state routing now reject non-string values before allowlist membership. Malformed null, numeric, list and object payloads fail closed; focused regressions added.
- Tests added but not executed.

- 2026-12-27 — Harden AutoMod decision trigger status validation
- Native Action routing now type-checks AutoMod decision status before enum membership. Malformed null, numeric, list and object states fail closed instead of raising `TypeError`; added focused routing regressions.
- Tests added but not executed.

- 2026-12-27 — Validate Native Action reward-role selector types
- Twitch reward permission resolution now rejects non-string role selectors before allowlist membership, returning a safe denial for malformed list/object inputs instead of leaking `TypeError`. Added focused regression coverage.
- Tests added but not executed.

- 2026-12-27 — Sanitize malformed EventSub diagnostic enums
- Adapter diagnostics now type-check worker state and shutdown-detail values before allowlist membership, converting malformed list/object snapshots to `unknown` rather than leaking `TypeError`. Added focused malformed-snapshot regressions.
- Tests added but not executed.

- 2026-12-27 — Fail closed on malformed AutoMod decision status types
- Runtime-envelope mapping now rejects non-string and unhashable decision values with the documented validation error instead of leaking `TypeError`. Added regressions for null, numeric, list and object status values.
- Tests added but not executed.

- 2026-12-27 — Enforce AutoMod trigger identity and decision scope
- Native AutoMod trigger matching now independently verifies the broadcaster/channel binding and viewer/actor identity, and rejects unknown decision states even when no optional filters are configured. Added regressions for cross-channel, mismatched-viewer and invalid-decision events.
- Tests added but not executed.

- 2026-12-27 — Route native AutoMod notifications into runtime Actions
- Added runtime-envelope mappings for held AutoMod messages and moderator approval/denial decisions. Events expose the viewer, moderator, broadcaster, message metadata, moderation level/category or decision status, and delivery metadata for downstream triggers.
- Added focused mapping tests for both event variants and malformed payload rejection; tests not executed.

- 2026-12-27 — Activate moderator-scoped AutoMod EventSub subscriptions
- Registered AutoMod held-message and moderation-update contracts as an optional broadcaster subscription family, scoped to the verified bot moderator identity. Both contracts now participate in normal session reconciliation, revocation health, and bounded retry scheduling.
- Added focused tests for both moderator-scoped contracts and health-family registration; tests not executed.

- 2026-12-27 — Harden Helix overflow-recovery pagination
- Overflow recovery now rejects non-printable and non-ASCII pagination cursors before persisting resume state, matching the stricter Helix redemption-page boundary. Added a regression test confirming malformed cursors leave the recovery checkpoint untouched.
- Tests added but not executed.

- 2026-12-27 — Integrate atomic redemption commits into live EventSub persistence
- Replaced the multi-write stage/apply/clear sequence with `commit_pending_delivery` for live redemption deliveries and process-restart recovery. Recovery now acknowledges each journal item through the same atomic, idempotent store operation; adapter regression fixtures now inject failures at that commit boundary.
- Tests updated but not executed.

- 2026-12-27 — Atomic redemption recovery durability coverage
- Extended atomic pending-delivery recovery coverage across process/store restarts and reward-identity conflicts. A committed delivery remains deduplicated after reopening the store; conflicting pending events remain journaled and do not mutate redemption state, allowing investigation/retry rather than silently discarding the event.
- Tests added but not executed.

- 2026-12-27 — Atomic Twitch redemption pending-delivery recovery
- Added `commit_pending_delivery`: a recovery-safe operation that applies a staged creation/update, records its deduplication delivery ID, and removes the pending journal entry in one durable write. It preserves out-of-order timestamp protections, validates reward identity, and is idempotent on retries. This closes the crash window between state application and pending-journal acknowledgement. Added focused creation, stale-update and missing-delivery tests.
- Tests added but not executed.

- 2026-12-27 — Redemption update delivery-ID parity
- Closed the last validation gap: terminal EventSub update validation now uses the canonical printable-ASCII delivery-ID validator, matching creation events, persistence, pending journals and lookups. Added direct update-validation regression coverage.
- Tests added but not executed.

- 2026-12-27 — Redemption delivery lookup parity
- Fixed the remaining delivery-ledger lookup path to use the same canonical printable-ASCII delivery-ID validator as writes, pending-journal keys and persisted history. Added direct lookup/clear tests including empty IDs and malformed tokens.
- Tests added but not executed.

- 2026-12-27 — Redemption delivery identity validation
- Added bounded printable-ASCII validation for EventSub delivery IDs, applying it to creation/update validation, persisted delivery-ledger reads, pending-journal keys, and delivery lookups. This keeps the idempotency ledger and pending journal aligned with canonical redemption identity constraints. Added regression tests for Unicode, whitespace, controls and oversized delivery IDs.
- Tests added but not executed.

- 2026-12-27 — Single-record reconciliation identity parity
- Corrected the remaining single-record Helix reconciliation path to use the dedicated canonical redemption-ID validator rather than the generic provider identity validator. All direct and batch reconciliation paths now enforce the same printable-ASCII token rule. Added regression coverage for malformed IDs.
- Tests added but not executed.

- 2026-12-27 — Redemption identity validation parity
- Extended the canonical printable-ASCII redemption-ID rule to all remaining persistence paths: reconciliation checkpoint writes, Helix batch reconciliation, confirmed-state writes, and direct state reads. This closes gaps where malformed IDs could bypass the stricter EventSub/persisted-state validation. Added focused path-parity regression tests.
- Tests added but not executed.

- 2026-12-27 — Twitch redemption identity consistency
- Added a dedicated redemption-ID validator requiring bounded printable ASCII tokens. Applied it consistently to EventSub creation/update validation, persisted redemption keys, pending delivery journals, and reconciliation checkpoints so non-ASCII or whitespace-bearing IDs cannot enter durable state. Added creation/update regression cases.
- Tests added but not executed.

- 2026-12-27 — Twitch redemption mutation identity validation
- Tightened both direct redemption updates and reconciliation: broadcaster IDs are bounded numeric Twitch IDs; reward and redemption IDs must be bounded printable ASCII tokens without whitespace or control characters. Invalid identifiers are rejected before any Helix mutation or exact-state lookup. Added regression coverage for malformed IDs and oversized broadcaster IDs.
- Tests added but not executed.

- 2026-12-27 — Twitch redemption reconciliation response integrity
- Exact-ID reconciliation now requires a single terminal-state-valid redemption record and rejects any unexpected pagination cursor. Malformed or ambiguous lookup responses cannot trigger fulfilment/cancellation mutations. Added regression coverage for unknown statuses and unexpected extra-page cursors.
- Tests added but not executed.

- 2026-12-27 — Twitch redemption pagination hardening
- Native redemption lookup now validates opaque Helix pagination cursors as bounded printable ASCII on both input and provider response. Invalid cursors fail before provider calls or before cursor data is exposed to subsequent workflow steps. Added regression coverage for empty, whitespace/control, non-ASCII and oversized cursors.
- Tests added but not executed.

- Dashboard regression cleanup — removed stale YouTube/Kick option assertions from the Twitch-only native chat editor test; explicitly asserts those unsupported options are absent.
- Tests adjusted but not executed.

- 2026-12-27 — Twitch chat sender fallback coverage
- Added focused tests proving explicit fallback is used when the selected bot account lacks `user:write:chat`, and that fallback is still blocked when the alternate broadcaster account lacks the required scope. Both cases verify delivery/no-delivery and prevent accidental duplicate sends.
- Tests added but not executed.

- 2026-12-27 — Chat sender dashboard parity
- Dashboard chat.send/chat.reply editor now applies Twitch's 500-character limit consistently. Added UI regression assertions for bot/broadcaster selection and explicit fallback controls, and aligned the stale platform assertion with the currently exposed Twitch-only sender UI.
- Tests adjusted but not executed.

- 2026-12-27 — Native chat sub-action schema parity
- Strictly validate chat.send/chat.reply platform, Twitch message length, sender-account and explicit fallback booleans, and reject unsupported fields. Persist normalized defaults so runtime sender selection receives a complete validated configuration. Threaded reply sub-actions are restricted to Twitch.
- Added/extended focused schema regression cases; tests not executed.

- 2026-12-27 — Native Twitch sender reply-parent validation
- Enforce bounded printable-ASCII reply parent IDs at the transport boundary as well as in Native Actions, preventing direct provider callers from sending malformed thread references. Added five invalid-ID cases that assert rejection before HTTP.
- Tests added but not executed.

- 2026-12-27 — Twitch reply identity hardening
- Native chat.reply now requires a numeric Twitch broadcaster/channel ID and a bounded printable-ASCII parent message ID. This rejects malformed or control-character parent identifiers before provider delivery. Added malformed-channel and malformed-parent regressions.
- Tests added but not executed.

- Stream lifecycle test alignment — use numeric Twitch broadcaster IDs and assert that an offline event cannot satisfy an online-only stream ID filter.
- Tests adjusted but not executed.

- 2026-12-27 — Trigger matcher consolidation
- Removed duplicate early subscription/redemption validation blocks that conflicted with the established provider-normalized lifecycle handlers. Kept canonical event-type filtering in the established subscription path and aligned new regression fixtures with supported anonymous-gift and actor semantics.
- Tests adjusted but not executed.

- 2026-12-27 — Stream Lifecycle payload scope validation
- Require the event name to match the configured online/offline trigger and enforce broadcaster/channel identity. Online events require a stream ID; offline events reject online-only fields and validate optional end timestamps. Updated lifecycle fixtures and added two scope/event-routing regressions.
- Tests added but not executed.

- 2026-12-27 — Subscription and Redemption payload validation
- Subscription triggers now enforce canonical lifecycle events, configured event-type selection, broadcaster/channel scope, tier, actor/anonymous-gift identity, optional gift flags, bounded month counters and message shape. Hardened redemption status type checking against malformed unhashable payloads. Added six subscription regression tests.
- Tests added but not executed.

- 2026-12-27 — Reward Redemption payload validation
- Enforce canonical add/update event names, broadcaster/channel scope, viewer identity, reward definition, redemption ID, bounded cost/input and supported status values. Added six regression tests.
- Tests added but not executed.

- 2026-12-27 — Channel Update payload scope validation
- Require the canonical Twitch channel-update event and matching broadcaster/channel identity; validate supplied broadcaster login and display name before channel metadata filters. Added four regression tests.
- Tests added but not executed.

- 2026-12-27 — Cheer and Raid payload validation
- Require canonical Twitch event names for cheers and raids. Validate exact anonymous flag type while preserving anonymous cheer payloads; require distinct valid source/target raid IDs and channel scope within the raid pair. Added six regression tests.
- Tests added but not executed.

- 2026-12-27 — Stream Marker and Ad Break payload scope validation
- Require the canonical Twitch stream-marker event and broadcaster/channel scope; ad-break events now require broadcaster scope and validate supplied automatic/requester fields. Added seven regression tests.
- Tests added but not executed.

- 2026-12-27 — Poll, Prediction and Goal payload scope validation
- Enforce exact Twitch lifecycle event names and broadcaster/channel identity consistency for poll, prediction and goal triggers before evaluating existing payload thresholds. Added nine regression tests.
- Tests added but not executed.

- 2026-12-27 — Hype Train payload scope validation
- Enforce known Twitch Hype Train lifecycle event names, broadcaster/channel identity consistency and valid lifecycle timestamps. Added four regression tests.
- Tests added but not executed.

- 2026-12-27 — Shoutout and Charity payload validation
- Require correct Twitch lifecycle event names and directional source/target identities for shoutouts. Charity events now enforce broadcaster/channel scope, donation-user identity and currency consistency across donation/campaign amounts. Added seven regression tests.
- Tests added but not executed.

- 2026-12-27 — Shared Chat payload validation
- Enforce known Shared Chat lifecycle event names and broadcaster/channel scope; validate host identity, display names and start timestamp before evaluating participant filters. Added four regression tests.
- Tests added but not executed.

- 2026-12-27 — Chat Settings payload validation
- Enforce the Twitch chat-settings update event and broadcaster/channel scope; validate supplied moderator identity, exact boolean mode flags and bounded integer durations before applying configured filters. Added five regression tests.
- Tests added but not executed.

- 2026-12-27 — Moderator, VIP and Shield Mode payload validation
- Enforce broadcaster/channel scope and required affected-user or moderator identity, validate optional logins/display names and lifecycle timestamps, and reject unknown event suffixes. Added seven regression tests.
- Tests added but not executed.

- Follow-up correction — AutoMod EventSub message identity
- Use Twitch's top-level `message_id` alongside nested `message.text`; the nested message object does not carry the message ID. Updated AutoMod regression fixtures to match the EventSub payload shape.

- 2026-12-27 — Unban Request payload validation
- Enforce broadcaster/channel scope and required appeal-user identity; validate moderator identity, status taxonomy, bounded appeal/resolution text and lifecycle timestamps. Added five regression tests.
- Tests added but not executed.

- 2026-12-27 — AutoMod and Suspicious User payload validation
- Enforce broadcaster/channel scope and required user/message identity for AutoMod; validate held timestamps and bounded message content. Validate suspicious-user status taxonomy, classification lists and shared-ban channel IDs. Added eight regression tests.
- Tests added but not executed.

- 2026-12-27 — Twitch Warning payload validation
- Enforce broadcaster/channel scope and required target identity for warning events; validate optional moderator identity, display names, bounded message/reason text and timestamps. Added five regression tests.
- Tests added but not executed.

- 2026-12-27 — Chat Delete/Clear payload validation
- Enforce broadcaster/channel scope for message-delete and clear events; require valid target identity and message ID for message deletion, and target identity specifically for clear-user-messages events. Added five regression tests.
- Tests added but not executed.

- 2026-12-27 — Twitch Ban/Unban payload consistency
- Enforce broadcaster/channel scope and required target identity for ban/unban events; validate optional moderator identity, display names, timestamps and exact boolean permanence values. Added five regression tests.
- Tests added but not executed.

- 2026-12-27 — Ad Break payload validation
- Require a bounded integer duration on every Twitch ad-break begin event; validate optional broadcaster/channel scope, requester/broadcaster identity strings and start timestamp. Added four regression tests.
- Tests added but not executed.

- 2026-12-27 — Follow and Reward Redemption payload validation
- Validate optional follow timestamps and enforce broadcaster/channel scope for reward redemption events. Validate supplied broadcaster/redeemer identities, display names and redemption timestamps. Added six regression tests.
- Tests added but not executed.

- 2026-12-27 — Stream Marker identity payload validation
- Validate supplied marker IDs, creation timestamps and marker-author Twitch identity fields independently of configured position/description filters. Added four regression tests.
- Tests added but not executed.

- 2026-12-27 — Poll and Prediction payload consistency
- Validate poll status values independently of filters and reconcile total vote counts with complete choice vote totals. Validate prediction winner IDs as end-event-only fields and require the winner to appear in the outcomes list when supplied. Added six regression tests.
- Tests added but not executed.

- 2026-12-27 — Twitch Cheer identity payload validation
- Enforce broadcaster/channel scope and validate optional cheerer IDs/logins/display names even without identity filters, while retaining anonymous cheer support. Added four regression tests.
- Tests added but not executed.

- 2026-12-27 — Twitch Shoutout payload validation
- Validate viewer counts and broadcaster/channel scope for every shoutout, validate supplied source/target/moderator identities and display names, and validate optional start timestamps regardless of filters. Added five regression tests.
- Tests added but not executed.

- 2026-12-27 — Shared Chat identity payload validation
- Validate supplied host and participant Twitch IDs/logins and bounded display names while retaining compatibility with older normalized participant objects that omit optional identity fields. Added four regression tests.
- Tests added but not executed.

- 2026-12-27 — Twitch Raid payload validation
- Validate viewer counts on every raid event, not only when thresholds are configured, and validate source/target channel login values whenever supplied. Added four regression tests.
- Tests added but not executed.

- 2026-12-27 — Charity amount payload validation
- Require a valid amount object for donation and campaign events, validate currency and bounded integer values, and validate optional target/current amount objects. Added four regression tests.
- Tests added but not executed.

- 2026-12-27 — Goal and Prediction payload validation
- Validate supplied Goal current/target amounts and goal type even without filters; require bounded integer amounts and a positive target. Validate Prediction outcome IDs/titles independently of configured outcome filters. Added six regression tests.
- Tests added but not executed.

- 2026-12-27 — Poll choice payload validation
- Validate supplied poll choice IDs and titles even without configured choice filters; enforce nonempty bounded text and reject control characters. Added three regression tests.
- Tests added but not executed.

- 2026-12-27 — Hype Train contribution payload validation
- Validate every supplied top-contribution collection even without contribution filters: cap at 1,000 entries, constrain type and total, and accept absent/anonymous contributor IDs while validating supplied IDs. Added four regression tests.
- Tests added but not executed.

- 2026-12-27 — Twitch Stream Lifecycle payload validation
- Validate stream-online IDs, stream types and timestamps even without filters, and reject online-only fields on stream-offline events. Added four focused regression tests.
- Tests added but not executed.

- 2026-12-27 — Twitch Channel Update payload validation
- Validate supplied title, category ID/name, language and content-classification labels even without optional filters; enforce bounded fields, numeric category IDs and unique label collections. Added four focused regression tests.
- Tests added but not executed.

- 2026-12-27 — Twitch Subscription identity and counter validation
- Enforced broadcaster/channel scope, validated supplied broadcaster/actor/gifter identities and bounded display names; capped all subscription counters at 10 billion. Added regression tests including anonymous gift payload handling.
- Tests added but not executed.

- 2026-12-27 — Twitch Follow identity payload validation
- Require valid broadcaster and follower IDs, channel/broadcaster identity agreement, valid Twitch logins, and bounded display names before routing follow triggers. Added four identity regression tests.
- Tests added but not executed.

- 2026-12-27 — Reward redemption cost validation correction
- Corrected runtime redemption validation so incoming reward costs and configured minimum/maximum thresholds enforce the same 10-million ceiling even when no cost filter is present. Added upper-bound and rejection regression tests.
- Tests added but not executed.

- 2026-12-27 — Ad break and reward redemption payload bounds
- Validate supplied ad-break duration and automatic flag even without filters; enforce 0–86,400 seconds and exact booleans. Align reward redemption costs and configured thresholds with the 10-million schema ceiling. Added focused regression tests.
- Tests added but not executed.

- 2026-12-27 — Cheer payload validation parity
- Enforced the 10-million bits ceiling and bounded incoming cheer message text to 5,000 characters even when no optional filters are configured. Added positive/negative regression tests.
- Tests added but not executed.

- 2026-12-27 — Stream Marker payload validation
- Validate supplied description and position fields even when no optional filters are configured; reject descriptions over 500 characters and positions outside 0–86,400 seconds. Added positive/negative regression tests.
- Tests added but not executed.

- 2026-12-27 — Shared Chat participant payload cap
- Reject malformed participant collections and enforce Twitch Shared Chat's six-channel participant ceiling whenever the field is present. Added boundary regression tests.
- Tests added but not executed.

- 2026-12-27 — Charity payload validation parity
- Validate every supplied charity amount (not only when a minimum/currency filter is configured): require a bounded integer value and a three-letter uppercase currency code. Added positive and negative regression coverage.
- Tests added but not executed.

- 2026-12-27 — Goal amount bounds parity
- Enforced the 10-billion ceiling for configured goal amount thresholds and incoming current/target amounts, including percentage-progress evaluation. Added regression tests.
- Tests added but not executed.

- 2026-12-27 — Prediction numeric and collection bounds
- Aligned runtime outcome counters and all outcome thresholds with the 10-billion schema ceiling, and bounded outcome arrays to 100 entries. Added focused regression tests.
- Tests added but not executed.

- 2026-12-27 — Poll numeric and collection bounds
- Aligned runtime vote counters with the 10-billion schema ceiling and bounded EventSub choice collections to 100 entries. Added focused regression tests.
- Tests added but not executed.

- 2026-12-27 — Hype Train numeric bounds parity
- Aligned runtime thresholds and incoming level/total/contribution values with the 10-billion schema ceiling, and bounded contribution arrays to 1,000 entries. Added focused regression tests.
- Tests added but not executed.

- 2026-12-27 — Shared Chat participant bounds parity
- Aligned runtime minimum-participant validation with the schema's 1–10-million range and require a bounded participant list when that filter is active. Added regression tests.
- Tests added but not executed.

- 2026-12-27 — Shoutout viewer bounds parity
- Enforced the persisted schema's 10-million viewer ceiling for both configured shoutout thresholds and incoming EventSub viewer counts; added runtime regression tests.
- Tests added but not executed.

- 2026-12-27 — Charity amount bounds and schema cleanup
- Removed an obsolete malformed no-op loop from grouped Twitch trigger validation and aligned charity runtime amount/minimum checks with the 10-billion schema ceiling.
- Added schema regression coverage. Tests added but not executed.

- 2026-12-27 — Twitch raid viewer bounds parity
- Aligned runtime raid threshold and incoming viewer-count validation with the persisted schema's 0–10,000,000 bound; malformed oversized values now fail closed.
- Added router regression tests. Tests added but not executed.

- 2026-12-27 — Stream-offline filter correctness
- Stream-offline EventSub payloads do not carry a stream ID; reject stream-ID filters for offline triggers and fail closed in router matching.
- Added schema and router regression coverage. Tests added but not executed.

- 2026-12-27 — Twitch stream lifecycle trigger schema
- Added stream ID and stream type filters to online/offline trigger validation, with bounded identifier syntax and supported EventSub stream types.
- Added accepted/rejected schema regression tests; tests have not been executed.

- 2026-12-27 — Twitch chat notification trigger schema
- Added persisted validation for notice type, chatter-message/system-message contains filters, and anonymous-chatter matching; arbitrary bounded notice types remain supported rather than hard-coding Twitch notice taxonomy.
- Added accepted/rejected schema regression tests. Tests have not been executed.

- 2026-12-27 — Native Twitch follow, raid and cheer filters
- Persisted trigger validation now supports follower and cheer user identity filters, plus raid source/target broadcaster IDs and logins alongside viewer thresholds.
- Added accepted/rejected schema regression coverage; tests have not been executed in this remote-only session.

- 2026-12-27 — Native Twitch ad, moderation and redemption schemas
- Added persisted validation for ad-break duration/automation filters, ban/unban target and moderator identity/reason filters, and reward-redemption status, cost, identity and user-input filters.
- Added accepted/rejected schema regression coverage. Tests have not been executed in this remote-only session.

- 2026-12-27 — Native Twitch channel metadata trigger schemas
- Added persisted validation for channel-update metadata filters and stream-marker description/position filters, including unique content-label lists and ordered bounded position ranges.
- Added accepted/rejected configuration regressions. Tests have not been executed in this remote-only session.

- 2026-12-27 — Native Twitch collaboration trigger schemas
- Added persisted validation for shared-chat and shoutout filters: event kinds, Twitch broadcaster/participant/moderator identities, viewer/participant thresholds and bounded fields.
- Added accepted/rejected schema regression coverage. Tests have not been executed in this remote-only session.

- 2026-12-27 — Native Twitch event trigger schemas
- Added persisted filter validation for Hype Train, polls, predictions, goals and charity events, including provider event-kind selection, numeric thresholds, user identity and bounded text fields.
- Added accepted/rejected configuration regressions. Tests have not been executed in this remote-only session.

## 2026-12-27 — Validate Twitch chat-settings trigger filters
- Added persisted schema validation for all six chat-mode flags and their corresponding bounded duration filters, matching the runtime trigger contract.
- Added focused regression coverage for valid modes/durations and malformed values. Tests have not been executed in this remote-only session.

## 2026-12-27 — Align Twitch trigger schema with router contracts
- Corrected suspicious-user event/status validation to match the runtime's canonical short event types and low-trust status values; classification remains bounded without assuming a fixed provider taxonomy.
- Expanded unban-request runtime allowlisting so resolving-moderator filters already supported by matching logic are accepted instead of rejected before matching.
- Added regression coverage for canonical suspicious-user status values. Tests have not been executed in this remote-only session.

## 2026-12-27 — Validate Twitch trust and moderation lifecycle trigger filters
- Added persisted schema validation for suspicious-user classifications/statuses and identity/message filters, moderator/VIP lifecycle events, and Shield Mode event/moderator filters.
- Added focused schema regression coverage. Tests have not been executed in this remote-only session.

## 2026-12-27 — Validate unban-request trigger filters
- Added persisted schema validation for appeal creation/resolution event selection, appeal and resolution text, appellant identity, and resolving moderator identity. Moderator filters are restricted to resolution events.
- Added focused schema regression coverage. Tests have not been executed in this remote-only session.

## 2026-12-27 — Unban-request event type selection
- Added dashboard event-type choices for appeal creation and resolution, completing the filter UI alongside appeal text and moderator identity fields.
- Added a source regression test. Tests have not been executed in this remote-only session.

## 2026-12-27 — Unban-request moderator filters in dashboard
- Extended the native moderation trigger editor with unban-request appeal text, resolution text, and resolving moderator ID/login filters; all fields persist through the existing trigger config serializer.
- Added a dashboard source regression test. Tests have not been executed in this remote-only session.

## 2026-12-27 — Unban-request moderator identity filters
- Added optional moderator user ID/login matching for unban-request resolution events; filters are case-insensitive for login and fail closed on create events or mismatches.
- Added focused router regression coverage. Tests have not been executed in this remote-only session.

## 2026-12-27 — Normalize suspicious-user message trigger matching
- Suspicious-user `message_contains` now accepts nested EventSub message text, flat normalized message text, and legacy `message_text`/`text` fields, matching the warning-trigger normalization approach.
- Added regression coverage for nested, flat, legacy, and missing message payloads. Tests have not been executed in this remote-only session.

## 2026-12-27 — Align warning trigger regression with distinct message/reason semantics
- Updated the existing warning-send test to assert the moderator reason through `reason_contains`, keeping the new independent warned-message filter meaningful.
- Focused router tests are present but have not been executed in this remote-only session.

## 2026-12-27 — Separate Twitch warning message and reason filters
- Fixed warning trigger matching so `message_contains` checks the warned message while `reason_contains` independently checks the moderator's reason; both filters can now be combined without cross-comparison.
- Supports normalized nested message text and legacy message/text fields. Added focused regression coverage; tests have not been executed in this remote-only session.

## 2026-12-27 — Canonical Twitch moderation event matching
- Fixed a mismatch where dashboard-saved full EventSub event names were rejected by runtime filters for message moderation, chat clearing and warnings; retained short aliases for older saved configurations.
- Added focused router coverage for canonical dashboard values. Tests have not been executed in this remote-only session.

## 2026-12-27 — Twitch moderation trigger dashboard editors
- Added dashboard controls for native message moderation, message deletion, chat clearing and warning event filters, including status, user identity, message ID and text matching.
- Added a focused dashboard source regression. Tests have not been executed in this remote-only session.

## 2026-12-27 — Validate Twitch chat moderation trigger filters
- Added persisted, bounded filters for held/updated messages, message deletion, chat clearing and warning lifecycle events, including exact EventSub type selection and canonical Twitch user/message identifiers.
- Added focused schema regressions for accepted filters and malformed/unsupported values. Tests were added but not executed in this remote-only session.

## 2026-12-27 — Include viewer membership groups in application backups
- Confirmed the existing application-data backup inventory automatically captures the membership store without exporting model data or local security controls.
- Added a backup/restore regression proving group membership survives a full snapshot restore and can be reopened by the store. Test added; execution is pending.

## 2026-12-27 — Viewer membership group dashboard workflow
- Added an Actions workspace panel to create, inspect, rename, clear and delete viewer membership groups.
- Added revision-aware dashboard API calls, stale-write feedback and regression checks for endpoint behavior and UI wiring.
- Member identities are displayed using provider/account/user IDs and bounded member previews; membership changes remain driven by verified Native Action invocations.
- Tests have not been executed in this session.

## 2026-12-27 — Membership group dashboard API
- Added a dashboard read endpoint exposing bounded group/member identity records and revision-checked create, rename, delete and clear operations.
- Added WSGI regression coverage for listing, creation, rename and stale-revision conflicts. Tests have not been executed in this session.

## 2026-12-27 — Complete membership group store/runtime contract
- Implemented the group rename, delete and clear operations already consumed by Native Actions, plus mapping-compatible member add/remove/contains calls used by the action service and points integration.
- Added focused lifecycle and compatibility regression coverage. Tests were not executed in this remote-only editing session.

## 2026-12-27 — Start application-owned viewer membership groups (P2)
- Added a versioned, bounded JSON membership store with provider/platform/account/user-qualified immutable identity keys; login and display name remain mutable labels.
- Added group creation, membership add/remove/check, case-insensitive unique names, revision-checked writes, atomic private-file persistence and fail-closed state validation.
- Added focused tests for identity isolation, idempotency, revision conflicts, restart persistence, permissions and symlink rejection. Tests added, not executed; runtime/action integration and import/export remain outstanding.

## 2026-12-27 — Enforce terminal redemption update states
- Native Twitch redemption update notifications now accept only terminal `fulfilled` or `canceled` states at the runtime mapping boundary, matching the status ledger's update contract. Creation events retain `unfulfilled` support. Added regression coverage for nonterminal and malformed update statuses. Tests added, not executed.

## 2026-12-27 — Validate redemption lifecycle mapping boundary
- Runtime event mapping now rejects malformed redemption IDs, unknown statuses, invalid user-input payloads and noncanonical reward IDs before producing Streamer.bot-compatible redemption events. Added focused update-mapping regression cases. Tests added, not executed.

## 2026-12-27 — Harden redemption status update routing
- Native Twitch redemption update events now require a non-empty bounded redemption ID before matching or action execution. Added coverage for missing, malformed, overlong and valid IDs alongside status-filter matching. Tests added, not executed.

## 2026-12-27 — Match redemption editor identity limits
- Dashboard redeemer identity inputs now cap Twitch user IDs at 32 characters and login/display names at 25, matching server-side validation. Added editor regression coverage. Tests added, not executed.

## 2026-12-27 — Enforce Twitch redemption redeemer identity
- Reward redemption triggers now apply the same canonical decimal user-ID and Twitch-login validation used by other native triggers. Persisted login/display-name bounds now match Twitch's 25-character identity fields, with regression cases for malformed and mismatched identities. Tests added, not executed.

## 2026-12-27 — Match redemption filter limits to Twitch contracts
- Tightened persisted reward/redemption IDs to 64 characters and reward titles to Twitch's 45-character limit, matching the runtime event matcher. Added boundary rejection cases. Tests added, not executed.

## 2026-12-27 — Complete exact redemption ID trigger configuration
- Added bounded redemption_id support to persisted Native Action trigger definitions, exposed it in the dashboard editor, and fed the configured ID into synthetic match previews. Added definition and editor regression coverage. Tests added, not executed.

## 2026-12-27 — Enforce Twitch redemption identity filters
- Native reward-redemption triggers now enforce configured redemption IDs and redeemer display names instead of silently ignoring those filters; malformed or empty identity filters fail closed. Added matching, mismatch and invalid-value regression cases. Tests added, not executed.

## 2026-12-27 — Repair Native Action trigger preview event identity
- Redemption previews now use Twitch provider identity so provider-gated matching works.
- Trigger preview API now accepts an optional bounded account_id and passes it into NormalizedEvent, allowing account filters to be tested instead of sending a rejected payload.
- Added dashboard/API regression assertions; tests not executed.

## 2026-12-27 — Fix Twitch redemption trigger preview matching
- Dashboard synthetic previews now identify redemption and redemption-update events as Twitch events, satisfying the native router's provider gate. Added a focused dashboard source regression test; tests not executed.

## 2026-12-27 — Complete snake_case Twitch redemption template variables
- Native Action redemption contexts now expose snake_case reward title, prompt, cost and broadcaster/redeemer identity fields alongside the existing Streamer.bot-compatible aliases. Added focused router assertions; tests added, not executed.

## 2026-12-27 — Validate Native Action command tokens in the editor
- The dashboard now validates the command-token grammar before saving, enforces 1–25 unique aliases, and reports actionable errors for malformed prefixes, names, and duplicates. Added a focused editor contract test; tests added, not executed.

## 2026-12-27 — Align Native Action command validation with custom prefixes
- Updated the action-definition schema validator to accept the same bounded punctuation-prefix grammar as runtime command matching, including aliases and the full 128-character editor limit. Added focused validation coverage for valid and invalid prefixes; tests added, not executed.

## 2026-12-27 — Scope command variables to command triggers
- Parsed bang-command template fields are now injected only when the action matched a chat.command trigger. A bang-prefixed message matching only chat.message no longer receives command-specific variables. Added regression coverage; tests added, not executed.

## 2026-12-27 — Expose parsed command data to Native Action templates
- Native Twitch chat-command triggers now receive the matched bang command, command name, remaining argument string and argument count in their execution context. Ordinary chat events do not gain synthetic command fields. Added focused router regression coverage; tests added, not executed.

## 2026-12-27 — Align Native Action chat editor with active transport
- The chat-send editor now advertises only Twitch, the platform the active native runtime can currently deliver to. It no longer offers YouTube/Kick choices that would fail at the runtime boundary. Existing saved definitions remain schema-compatible; no stored user configuration is rewritten. Added a dashboard editor contract test; not executed.

## 2026-12-27 — Require verified broadcaster identity for Native Action chat replies
- Tightened `chat.reply`: the normalized Twitch chat event must now carry a non-empty `broadcaster_user_id` that exactly matches the trigger envelope's `channel_id`. Missing identity no longer passes as a verified reply target. Updated the positive executor fixture to use the complete provider/channel/event contract; focused tests added/adjusted, not executed.

## 2026-12-27 — Publish native EventSub recovery status to the API
- Added a bounded adapter/runtime diagnostics path for durable redemption recovery checkpoints.
- Exposed read-only `GET /api/v1/twitch/eventsub/diagnostics` with aggregate interrupted/resumed counts and per-reward time windows; opaque pagination cursors are never returned.
- Runtime-inactive and diagnostics-unavailable states return explicit safe status.
- API/UI integration tests still to be added and run.

## 2026-12-27 — Make redemption recovery diagnostics lock-safe and actionable
- Snapshot durable redemption recovery checkpoints under their owning status lock rather than the unrelated notification-admission lock.
- Expose total checkpoint and resumed-checkpoint counts alongside interrupted count for API/dashboard consumers.
- Extended focused restart/resume regression assertions; tests added but not executed.

## 2026-12-27 — Surface interrupted Twitch redemption recovery checkpoints
- Durable per-reward redemption cursors loaded during process startup are now marked as interrupted until the next successful checkpoint write. EventSub diagnostics expose a bounded interrupted-checkpoint count and per-reward marker without exposing cursor payloads. Added restart and checkpoint-advance regression tests. Tests added, not executed.

## 2026-12-27 — Resume bounded Twitch redemption recovery across runs
- EventSub durable state now stores up to 20 validated per-reward Helix cursors with the overflow-window timestamps. Recovery resumes from a saved cursor only when its loss window still matches, checkpoints each page, clears progress when a reward scan completes or reaches the older-window boundary, and reports when durable checkpointing is unavailable. Repeated cursors are detected including the initial resume cursor. Added tests for cursor validation/bounds and adapter resume/cleanup. Tests added, not executed.

## 2026-12-27 — Report incomplete Twitch overflow-history scans
- Provider recovery now distinguishes complete scans from partial scans. It reports when managed rewards exceed the configured reward limit, when a five-page redemption cursor remains, or when reward/cursor metadata is malformed. Results include reward/page coverage and structured partial reasons. The API returns HTTP 206 for partial recovery and audits scan coverage; the dashboard explains incomplete results instead of presenting them as complete. Added adapter and UI contract tests. Tests added, not executed.

## 2026-12-27 — Preserve actual status in status-agnostic Twitch redemption history results
- Helix redemption page normalization now returns each record's authoritative status instead of echoing the optional query filter (`None` when querying all statuses). Added a regression assertion for a fulfilled record returned by a status-agnostic query. Tests added, not executed.

## 2026-12-27 — Bound Twitch redemption recovery to observed overflow interval
- EventSub now persists both first- and latest-overflow timestamps per bounded subscription-type bucket. Redemption-history recovery only replays records within that observed interval (plus five minutes of clock-skew tolerance), rather than treating every future unresolved redemption as part of a historical overflow. Added upper-window regression coverage and timestamp-attribution assertions. Tests added, not executed. Recovery now follows opaque Helix cursors newest-first, stopping when records predate the observed loss window and limiting each run to five pages (up to 250 records) per managed reward. This prevents a single page from silently limiting recovery while keeping API work bounded. Tests added for cursor continuation.

## 2026-12-27 — Recover reward redemptions from Twitch history after EventSub overflow
- Added a targeted recovery path for overflow of `channel.channel_points_custom_reward_redemption.add`. When that exact subscription type has recorded overflow, the provider scans a bounded set of application-managed rewards and their current UNFULFILLED redemption history, then admits missing records through the existing normalized event and durable redemption ledger path. Recovery uses stable synthetic delivery IDs and skips already tracked redemption IDs. It does not claim replay support for other EventSub event types or redemptions already terminal in Twitch. Added an audited API endpoint and operator dashboard control, plus focused adapter tests. Tests added, not executed. Recovery now uses Twitch's NEWEST redemption ordering and a persisted first-overflow timestamp. Only unfulfilled redemptions within a five-minute tolerance of the first observed loss are replayed; older unresolved redemptions are counted and skipped to avoid firing stale actions. Helix redemption parsing was corrected to use Twitch's documented top-level `user_id`, `user_login`, and `user_name` fields. Added tests for the time window and documented response shape. Recovery now reads the redemption's own Helix reward snapshot (title, prompt and cost), not the reward's potentially changed current definition. The dashboard reports older unresolved records skipped by the recovery-window guard. First-overflow timestamps are persisted in the bounded per-type attribution map, and missing diagnostic state fails closed rather than triggering a broad history replay.

## 2026-12-27 — Attribute EventSub retry overflow by subscription type
- Connection-history schema v6 persists a bounded per-subscription overflow counter map (maximum 32 keys), validates it on load, and restores it across restarts. When a delivery cannot be retained, its EventSub subscription type is counted, with excess distinct types grouped under `__other__`. Dashboard diagnostics now identify which event families experienced unretained delivery pressure. Added focused bounded-map and attribution tests. Tests added, not executed.

## 2026-12-27 — Operator-triggered retry for retained EventSub deliveries
- Added a bounded manual recovery path for notifications already retained in the durable EventSub retry queue. The dashboard enables a dedicated control only when retained work exists; the endpoint accepts no caller-supplied event data, retries one batch of up to eight, and audits the result. Runtime and provider adapter enforce active-session ownership. Unretained overflow remains explicitly reported and requires Twitch/provider redelivery; this control does not claim to recover payloads that were never retained. Added dashboard contract coverage. Tests added, not executed.

## 2026-12-27 — Surface EventSub retry overflow in dashboard
- Native Twitch EventSub diagnostics now display the pending retry queue depth/capacity, callbacks processed per socket turn, and the count of notifications that could not be retained because the durable queue was full or the event exceeded storage bounds. This makes retry backlog pressure and potential delivery loss visible in the existing dashboard recovery panel. Added a UI contract regression test. Tests added, not executed.

## 2026-12-27 — Durable bounded retry for rejected EventSub deliveries
- EventSub connection-history schema v5 now stores explicitly rejected notification payloads with delivery IDs and fingerprints. Pending admissions are rehydrated after process restart and retried through the existing session-fenced path. The durable queue is bounded by item count and aggregate serialized bytes; malformed, duplicate-ID, oversized, and non-JSON records are rejected during load. Added restart-recovery and invalid-record tests. Retry work is capped at eight callbacks per socket turn, with tests for bounded batches and shutdown preservation. Tests added, not executed. Retry callbacks are limited to eight per socket turn, and diagnostics expose pending queue depth, capacity and batch size without event payloads. A full retry queue no longer evicts older pending deliveries to admit newer ones; unstoreable events increment a persisted overflow counter exposed through diagnostics. Queue count and aggregate byte limits are enforced before insertion. Added FIFO-preservation and byte-limit regression tests.

## 2026-12-27 — Retry explicitly rejected Twitch EventSub deliveries
- EventSub now retains bounded, identified notifications when the runtime callback explicitly returns False (queue not admitted), and retries them during the live session. Pending IDs suppress duplicate frames; successful retry promotes the delivery into the existing bounded dedupe history. Stale session generations cannot retry old work. Callback exceptions remain non-retryable because their side effects are ambiguous. Added focused retry, stale-session and exception-safety tests. Tests added, not executed.

## 2026-12-27 — Persist round-robin fairness across Twitch rewards
- Upgraded the redemption ledger to schema v5 with a durable last-selected reward ID. Reward selection now resumes after that reward across process restarts instead of repeatedly starting at the first reward, while per-reward redemption cursors continue rotating within each backlog. The selected reward marker is persisted atomically with the reserved batch checkpoint. Added v4 migration, marker persistence, and multi-reward restart fairness tests. Tests added, not executed.

## 2026-12-27 — Durable rotation through large Twitch redemption backlogs
- Upgraded the redemption ledger to schema v4 with validated per-reward reconciliation cursors. The adapter now advances the cursor in the same durable write that reserves a checkpoint batch, so failed requests resume that exact batch and successful passes continue at the next slice even after a process restart. Added v3 migration, checkpoint/cursor restart, and adapter batch-rotation-after-restart tests. Tests added, not executed.

## 2026-12-27 — Twitch reconciliation outcome accounting
- Reconciliation now reports requested IDs omitted from Helix's default status filter separately from records missing from the local ledger. This makes the existing not_in_status_filter and missing counters meaningful without incorrectly treating filtered-out redemptions as deleted or terminal. Added regression coverage for an empty Helix result page and a Helix record with no corresponding local ledger entry. Tests added, not executed.

## 2026-12-27 — Transactional Twitch redemption reconciliation batches
- Added reconcile_status_batch to validate and apply an entire bounded Helix page under one store lock and one atomic state-file write. A reward-identity conflict or invalid later record leaves every earlier redemption unchanged. The adapter now commits a validated page through this batch API and updates result counters from its outcomes. Added rollback/no-revision-change and single-revision commit tests. Tests added, not executed.

## 2026-12-27 — Atomic validation of Twitch reconciliation pages
- Reconciliation now validates every record in a Helix response before applying any local status changes. Malformed or mismatched later records therefore cannot leave earlier records partially applied while the batch remains checkpointed. Also fixed response-size validation to respect the persisted batch length rather than a later retry's batch-size argument. Added a malformed-second-record regression test. Tests added, not executed.

## 2026-12-27 — Serialize concurrent Twitch redemption reconciliation
- Added a dedicated run lock around the entire reconciliation pass, including checkpoint selection, Helix I/O, status application and checkpoint clearing. Concurrent scheduler/manual invocations can no longer process or clear the same durable work unit simultaneously. Added a threaded regression test asserting API calls never overlap. Tests added, not executed.

## 2026-12-27 — Durable Twitch redemption reconciliation checkpoints
- Added schema v3 migration and a validated persistent checkpoint for the exact reward/ID batch being reconciled. The adapter saves the selected batch before Helix I/O, retries that same batch after request/API/response failures and across process restarts, and clears the checkpoint only after the entire response has been validated and applied. Added store persistence/migration and adapter restart-after-timeout coverage. Tests added, not executed.

- Retry handling preserves the full persisted batch even if a subsequent caller supplies a smaller batch-size preference; this prevents partial processing followed by accidental checkpoint deletion.
## 2026-12-27 — Durable Twitch redemption delivery recovery
- Upgraded the redemption ledger to schema v2 with a bounded pending-delivery journal and backward-compatible v1 reads. After runtime admission, the adapter journals the canonical lifecycle record before updating the status ledger; startup recovery completes interrupted writes without re-enqueueing. Duplicate EventSub retries also finish pending persistence without trusting altered payloads. Added store migration/journal and adapter restart-recovery tests. Tests added, not executed.

- Hardened pending-journal decoding against non-string/unhashable lifecycle kinds and added corrupt-state regression coverage.
## 2026-12-27 — Recover redemption ledger failures without duplicate dispatch
- The adapter now retains a bounded in-memory copy of a redemption EventSub payload after runtime admission if the durable status-ledger write fails. A retry with the same delivery ID completes persistence from the original payload without re-enqueueing or trusting a changed retry body. Callback failures still clear the reservation so Twitch can safely retry admission. Added persistence-failure/retry regression coverage. Tests added, not executed.

## 2026-12-27 — Validate Twitch redemption lifecycle before dispatch
- Added shared creation/update validators to the durable redemption ledger and invoked them in the provider adapter before runtime callback admission. Malformed lifecycle status, identity or timestamp now fails before a command/action can be queued; the delivery remains unclaimed for corrected retry. Added adapter regression coverage for invalid creation and update states. Tests added, not executed.

## 2026-12-27 — Enforce Twitch redemption creation lifecycle
- Tightened the durable redemption ledger so creation notifications can only establish the initial `unfulfilled` state. Terminal `fulfilled`/`canceled`, unknown and noncanonical statuses are rejected before the delivery ID is claimed, preserving terminal transitions for update notifications or authoritative Helix reconciliation. Added focused regression coverage. Tests added, not executed.

## 2026-12-27 — Native Twitch chat command throttle integration
- Added service-level coverage through `submit_twitch_chat_command_event`: a delivered command consumes its actor-specific cooldown, another actor can still execute, and the rolling profile rate limit blocks further commands. The regression uses the custom `?` prefix and asserts only admitted deliveries reach the handler. Test added, not executed (no local checkout).

## 2026-12-27 — Dispatch gate concurrency and rollback regression coverage
- Added concurrent reservation stress coverage (16 simultaneous attempts; exactly one reservation per profile) and rollback coverage proving releasing a failed reservation restores prior committed cooldown/rate history without deleting it. Tests added, not executed (no local checkout).

## 2026-12-27 — Native Twitch runtime delivery and permission checks
- Extended runtime command coverage to replay the same EventSub delivery before consumption and verify only one queue entry remains. Added a handler-boundary permission test proving a chat command without moderator badge evidence is denied, while trusted moderator evidence is accepted only for the configured broadcaster. Tests added, not executed (no local checkout).

## 2026-12-27 — Native Twitch chat-to-command runtime regression
- Added an end-to-end runtime regression from a normalized Twitch `ChatMessage` event through configured-prefix matching, profile resolution, bounded native dispatch admission and handler delivery. It also checks that the default `!` prefix is not hard-coded when `?` is configured. Test added, not executed (no local checkout).

## 2026-12-27 — Native command identity fixture alignment
- Updated legacy command-admission test fixtures to use Twitch numeric user IDs, matching the production admission contract. This ensures tests reach profile resolution/mode validation instead of failing earlier at actor-identity validation. Tests adjusted, not executed.

## 2026-12-27 — Native Twitch command delivery identity regression
- Added durable-dispatch coverage proving repeated EventSub message IDs are suppressed while identical command text with distinct message IDs remains two independent user actions. This guards against both duplicate execution and over-broad text-based deduplication. Tests added, not executed (no local checkout).

## 2026-12-27 — Twitch settings inventory completeness
- Added explicit descriptions, labels and category metadata for native provider mode, broadcaster ID and chat-command prefix so the Advanced settings inventory presents these settings consistently with their dedicated Connections editor.

## 2026-12-27 — Twitch prefix dashboard regression fix
- Corrected escaped newline sequences introduced in the initial settings API/editor wiring, including Python settings validation and JavaScript connection-state serialization. Fixed uncertain-save read-back to compare all six connection fields, and added webapp validation/dashboard regression tests. Tests not executed (no local checkout).

## 2026-12-27 — Expose native Twitch command prefix in dashboard
- Added the saved Twitch command prefix to the Stream connection editor, including load/save, optimistic concurrency baseline and next-event apply guidance. The backend settings allowlist and impact metadata now expose the existing runtime setting. Tests not executed (no local checkout).

## 2026-12-27 — Carry command resource identity through native dispatch
- Extended command dispatch regression coverage to verify the documented Streamer.bot command resource ID survives catalog resolution and reaches the native handler context as `command_resource_id`, while the provider delivery ID remains separately tracked. Also covered events where the optional resource ID is absent. Tests added, not executed.

## 2026-12-27 — Expose Streamer.bot command resource identity to handlers
- Added `command_resource_id` to the typed Command.Triggered context using the documented event `id`. The name makes clear this identifies the configured command resource, not a delivery ID; dispatch deduplication remains independent. Added a focused context assertion. Test added, not executed.

## 2026-12-27 — Verify redemption trigger ledger identity propagation
- Strengthened the EventSub redemption routing regression to use a numeric broadcaster ID and assert the resulting action context carries Twitch provider, Twitch platform, and broadcaster `account_id` alongside redemption/reward aliases. This verifies the context contract required by idempotent `points.spend`. Test added but not executed.

## 2026-12-27 — Preserve redemption idempotency with nullable aliases
- Fixed `points.spend` identity selection so a null canonical `redemptionId` does not mask a valid `redemption_id` alias. Conflicting non-null aliases remain rejected; snake-case-only integrations now retain the same deterministic idempotency protection. Added a replay regression; tests not executed in this session.

## 2026-12-27 — Bind Twitch redemption debits to the Twitch ledger
- Hardened redemption-triggered `points.spend` so a Twitch redemption identity can only create an idempotency operation against the Twitch points platform. A mismatched platform now fails closed before touching any balance, preventing a configuration mismatch from splitting one redemption across platform ledgers. Added a focused regression; not executed in this session.

## 2026-12-27 — Surface trigger templates in redemption lookup
- The redemption lookup editor now documents and suggests `{{rewardId}}` and `{{redemptionId}}`, matching the executor's existing interpolation support. This lets a workflow inspect the redemption that fired its Twitch trigger without manually copying IDs. Tests not executed in this session.

## 2026-12-27 — Document event-driven redemption identity templates
- The reconciliation and direct redemption-update editors now show `{{rewardId}}` / `{{redemptionId}}` as usable values and explain that they target the redemption that fired the Twitch trigger. This surfaces the already-supported interpolation path in the dashboard. Focused executor regressions were added; not executed in this session.

## 2026-12-27 — Exercise trigger-driven redemption mutations end to end
- Added focused executor regressions proving the reconciliation and direct redemption-update actions interpolate the canonical `rewardId` and `redemptionId` values supplied by Twitch redemption trigger context. Reconciliation remains exact-ID and status-agnostic; update acknowledgements must still match both identities. Tests added but not executed (no local checkout in this session).

## 2026-12-27 — Add exact redemption identity filters to Twitch triggers
- Native Twitch reward-redemption and redemption-update triggers can now filter on the exact `redemption_id`, alongside existing reward, status, redeemer, cost and user-input filters. A configured exact ID fails closed when the EventSub event omits or mismatches that identity. Added the field to the trigger catalogue and focused router tests for match, mismatch and missing identity. Tests not executed (no local checkout in this session).

## 2026-12-27 — Surface safe redemption reconciliation in the Native Actions editor
- Registered `twitch.channel_points.redemption.reconcile` in the action-definition allowlist and added strict config validation for exact reward/redemption identities and terminal target states.
- Extended the redemption lookup editor with optional exact-ID and Any-status controls; exact lookups retain status-agnostic defaults, including in validated saved definitions.
- Added a dedicated reconciliation editor and action-picker entry with recovery guidance. Added focused action-definition tests for exact lookup defaults and invalid reconciliation configuration. Tests not executed (no local checkout in this session).

## 2026-12-27 — Add idempotent Twitch redemption reconciliation action
- Added `twitch.channel_points.redemption.reconcile`: it performs an exact-ID, status-agnostic lookup; verifies redemption and reward identity; treats an already-requested terminal state as a successful no-op; only mutates a verified UNFULFILLED redemption; and reports uncertain acknowledgements so a later run can re-check instead of blindly retrying. Opposite terminal states are left untouched. Added focused executor tests for no-op, verified update, and identity mismatch. Tests not executed (repository is accessed through GitHub API without a local checkout).

## 2026-12-27 — Keep status-agnostic redemption validation strict
- Exact-ID queries now accept any legitimate Twitch redemption state while still rejecting missing or unsupported status values in the API response. Added malformed-status regression coverage; tests not executed.

## 2026-12-27 — Validate status-agnostic Helix redemption results
- Fixed adapter response validation so exact-ID queries without a status filter accept the redemption's actual current status rather than rejecting every non-null status. Added a focused Helix request/response regression covering a fulfilled redemption returned without the optional status query parameter; tests not executed.

## 2026-12-27 — Expose verified exact redemption reconciliation results
- Exact-ID lookup now verifies the returned redemption and reward IDs, rejects duplicate or mismatched records, and exposes `found` plus a singular redemption object/variables. Workflows can branch on an authoritative exact lookup before repeating an idempotent points debit or deciding whether a redemption still needs fulfilment. Corrected the explicit-status regression expectation and added not-found/identity tests; tests not executed.

## 2026-12-27 — Do not confirm stale redemption mutation state
- Native Action redemption updates now treat an adapter result marked state_current=false as outcome-unknown instead of success. A newer EventSub state can supersede the immediate mutation acknowledgement, so workflows must reconcile the exact redemption before assuming the requested status is current. Added a focused stale-state regression; tests not executed.

## 2026-12-27 — Make exact redemption reconciliation status-agnostic
- Exact-ID Native Action lookups now omit Twitch's optional status filter by default, so acknowledgement-loss recovery finds a redemption whether it remains unfulfilled, was fulfilled, or was canceled. Explicit status filters remain supported; ordinary paginated lookups still default to unfulfilled. Added focused action/runtime/adapter regressions; tests not executed.

## 2026-12-27 — Complete exact redemption lookup routing
- Passed the Native Action exact-redemption filter through the headless runtime's broadcaster/session and OAuth-scope guarded read path into the adapter's existing Helix identity query. This closes a callback-signature gap that otherwise prevented the reconciliation action from reaching Twitch. Added focused runtime argument and identity-routing regressions; tests not executed.

## 2026-12-27 — Exact redemption reconciliation from Native Actions
- Extended the redemption lookup action with an optional exact redemption ID filter, backed by the adapter's existing Helix identity query. This gives workflows a direct reconciliation step after an update reports an uncertain acknowledgement, without issuing a second mutation. Added focused lookup and malformed-identity regressions; tests not executed.

## 2026-12-27 — Preserve uncertain Twitch redemption update outcomes
- Native Action redemption updates now catch adapter transport errors and classify connection/acknowledgement failures as outcome-unknown. This prevents a lost Helix response from escaping the executor or being presented as a definite rejection that could trigger an unsafe retry. Added focused regressions for uncertain transport failure and definite rejection; tests not executed.

## 2026-12-27 — Match redemption idempotency to routed Twitch event arguments
- Aligned Native Action spending with the trigger router's actual `redemptionId` argument, retaining the snake_case alias for direct integrations. Conflicting aliases are rejected before the points ledger is touched. Updated service regressions to use the routed camelCase identity and cover conflicting values; tests not executed.

## 2026-12-27 — Deduplicate Twitch redemption point charges
- Native Action `points.spend` now derives a stable, bounded transaction ID from the verified Twitch broadcaster account, redemption ID, platform and points definition. Redelivered/retried redemption workflows therefore reuse the same ledger operation instead of charging again. Redemption-triggered spending fails closed when the broadcaster identity is missing or malformed; non-redemption spends retain their existing behavior. Added service-level replay and identity-validation regressions; tests not executed.

## 2026-12-27 — Protect points transfer idempotency
- Points transfers now validate both ledger legs against the original definition, source/target identities, amount and transfer reason before accepting a retry. Reusing either transfer operation ID for a different recipient or amount is rejected; exact retries return the original pair of balances. Added focused regression coverage; tests not executed.

## 2026-12-27 — Bind points spending retries to the original transaction
- PointsStore idempotency keys for debits and other single-user mutations are now bound to the original definition, platform, user, delta and reason. Reusing a redemption operation ID for another viewer or a different debit is rejected instead of silently treating the unrelated transaction as a replay. Exact retries return the original ledger result without applying a second debit. Added focused regression tests; tests not executed.

## 2026-12-27 — Use application membership groups for points multipliers
- Native Action points awards now resolve group membership from the application-owned, broadcaster-scoped MembershipGroupStore instead of requiring a separately maintained points membership list. Individual awards resolve the viewer's groups; group awards resolve every recipient's complete group set before the atomic bulk mutation. The PointsStore retains its legacy membership fallback for direct callers. Added focused store tests for explicit authoritative group resolution; tests not executed.

## 2026-12-27 — Apply points multipliers to Native Action awards
- Individual `points.award` now uses an atomic PointsStore operation that combines the viewer multiplier with every matching platform-scoped points group multiplier before writing the ledger. Multipliers and balance mutation are read/committed under one lock; repeated operation IDs remain idempotent. Added tests for combined multipliers, platform isolation, idempotent retry and per-recipient bulk awards; tests not executed. Membership-group `points.award_group` inherits the same per-user multiplier calculation through its atomic bulk award.

## 2026-12-27 — Verify account isolation for membership group awards
- Added a regression proving that the default application-owned group inventory cannot award points when the invoking provider account differs from the group members' account; the points mutation is never called. Test added but not executed.

## 2026-12-27 — Connect group points awards to the application membership store
- Native Actions now supplies a default membership-group inventory resolver backed by its application-owned MembershipGroupStore, so points.award_group works without custom dependency injection while retaining explicit resolver overrides. Added an end-to-end executor regression for account-scoped group awards; tests not executed.

## 2026-12-27 — Exercise membership conditions after Twitch trigger routing
- Strengthened the dispatch integration regression: the captured Twitch follow context now executes a real Native Action membership condition with a child step against the persisted group, asserting successful engine completion. This verifies event identity propagation, resolver wiring and condition-engine evaluation as one path; tests not executed.

## 2026-12-27 — Verify Twitch viewer identity through Native Action dispatch
- Added a service-level integration regression that routes a normalized Twitch follow event, captures the submitted execution context, and confirms the default membership resolver receives the canonical account-scoped viewer identity. The test verifies the persisted group match after trigger routing and queue submission context construction; tests not executed.

## 2026-12-27 — Enforce canonical viewer identity in membership conditions
- The default Native Actions membership resolver now validates bounded, control-free identity dimensions and verifies the canonical JSON identity key matches provider, platform, account and actor IDs. This prevents a caller-supplied key from disagreeing with the dimensions used for membership lookup. Added tampered-key, mismatched-actor, control-character and oversized-ID regressions; tests not executed.

## 2026-12-27 — Preserve process-control exceptions in membership lookups
- Membership condition resolver failures still fail closed for ordinary operational exceptions, but `KeyboardInterrupt` and `SystemExit` are no longer swallowed by a broad `BaseException` handler. Added a KeyboardInterrupt propagation regression; tests not executed.

## 2026-12-27 — Close membership condition operator fail-open path
- Membership-group conditions now accept only `is_member` and `is_not_member` at execution time, regardless of editor/UI validation. This prevents `exists`/`not_exists` from converting a failed membership resolver lookup into a successful condition. Added regressions for resolver failure and unsupported operators; tests not executed.

## 2026-12-27 — Connect membership conditions to persisted groups
- Native Action membership conditions now receive an application-owned default resolver backed by `MembershipGroupStore`. It requires the complete verified `actor_identity` contract and scopes membership checks by provider, platform, broadcaster/account and immutable actor ID. Explicitly injected resolvers remain supported. Added identity-scope and fail-closed regressions; tests not executed.

## 2026-12-27 — Complete membership mutation audit responses
- Membership rename responses now include the same `audit_recorded` outcome as create, delete, member updates, clear and import. Added a rename endpoint regression for audit failure; tests not executed.

## 2026-12-27 — Surface membership activity audit warnings
- Membership workspace mutation, creation and backup-restore flows now preserve the explicit success state while displaying a warning when the secondary activity audit failed. Added a dashboard regression; tests not executed.

## 2026-12-27 — Preserve membership mutations on activity audit failure
- Membership group create/rename/delete, member add/remove/clear and backup import now treat activity audit as secondary metadata. A committed mutation returns success with `audit_recorded: false` if that audit write fails, avoiding misleading retry behavior. Added endpoint/helper regressions; tests not executed.

## 2026-12-27 — Validate Unicode membership labels
- Membership text validation now rejects C1 control characters and unpaired UTF-16 surrogate code points, in addition to C0/DEL controls. Invalid identity labels and group names fail at the input boundary rather than surfacing later as UTF-8 persistence errors. Added focused regressions; tests not executed.

## 2026-12-27 — Guard membership group revision exhaustion
- Membership mutations and full-document imports now fail closed before changing persisted state when the optimistic revision reaches its supported maximum. Added regressions verifying both paths leave the original bytes untouched; tests not executed.

## 2026-12-27 — Reject unhashable journal lifecycle statuses
- Queue admission now type-checks the durable lifecycle status before set membership validation. Array/object status values therefore degrade the journal cleanly instead of leaking `TypeError` while leaving admission enabled. Added focused malformed-status regressions; tests not executed.

## 2026-12-27 — Validate idempotency record identity and lifecycle
- Durable idempotency lookup validation now requires the returned key to match the requested key, bounds the retained job identifier, and accepts only known invocation lifecycle states. Invalid records degrade the journal and block admission. Added focused malformed-record cases; tests not executed.

## 2026-12-27 — Validate durable idempotency lookup records
- Keyed queue admission now validates the journal lookup response shape before using it. Malformed records degrade the journal and block further admission rather than raising an incidental attribute error or trusting invalid dedupe state. Added a scheduler regression; tests not executed.

## 2026-12-27 — Require journal idempotency lookup for keyed admission
- When a durable invocation journal is configured, keyed action submissions now require its lookup capability. An incomplete backend degrades the journal and blocks all subsequent admissions rather than silently bypassing duplicate detection. Added a focused scheduler regression; tests not executed.

## 2026-12-27 — Guard invocation journal admission and recovery revisions
- Invocation journal record transitions and interrupted-work recovery now fail closed at the maximum revision, before mutating durable state. Added focused regressions for both paths; tests not executed.

## 2026-12-27 — Fence queue admission after idempotency lookup failures
- Durable idempotency-key lookup failures now mark the invocation journal degraded before propagating the error. Subsequent action admissions are blocked, preventing work from being admitted while durable deduplication state is unavailable. Added a focused scheduler regression; tests not executed.

## 2026-12-27 — Guard moderation audit revision exhaustion
- Moderation audit append now fails closed before changing retained records when its monotonic revision reaches the supported maximum. Added a regression proving the persisted document remains unchanged; tests not executed.

## 2026-12-27 — Guard action history revision exhaustion
- Native action execution history append and clear now fail closed before mutation when the monotonic revision reaches its supported maximum. Added regressions verifying records and revision remain unchanged; tests not executed.

## 2026-12-27 — Surface action history clear audit warnings
- Dashboard now explicitly reports when history was cleared successfully but the secondary activity audit could not be written. Added a focused frontend-source regression; tests not executed.

## 2026-12-27 — Preserve committed action history clears on audit failure
- History clearing now returns the committed revision even when the secondary activity audit is unavailable, exposing `audit_recorded: false` rather than inviting a duplicate retry. Added endpoint regression; tests not executed.

## 2026-12-27 — Preserve committed pending cancellations on audit failure
- Pending-action cancellation now reports its committed result even if the secondary activity audit fails, with `audit_recorded` indicating audit status. Dashboard surfaces the warning instead of presenting a successful cancellation as failed. Added endpoint regressions; tests not executed.

## 2026-12-27 — Surface invocation review audit warnings in dashboard
- Dashboard now distinguishes a durable operator acknowledgement from a failed secondary activity-audit write, so operators are not told the acknowledgement failed after it committed. Added a focused frontend-source regression; tests not executed.

## 2026-12-27 — Preserve committed invocation acknowledgements on audit failure
- Review acknowledgement is durably committed before its secondary activity audit. If that audit fails, the API now reports the committed acknowledgement as successful with `audit_recorded: false`, avoiding misleading failures and duplicate client retries. Added endpoint regression; tests not executed.

## 2026-12-27 — Handle unavailable invocation review journals
- The interrupted-invocation review endpoint now returns a controlled HTTP 503 when acknowledgement is requested while the durable journal is disabled/unavailable, rather than leaking an unhandled runtime error. Added an endpoint regression; tests not executed.

## 2026-12-27 — Surface stale invocation review cursors as conflicts
- The interrupted-invocation review endpoint now returns HTTP 409 when a stable cursor is invalidated by journal changes, distinguishing refresh-required conflicts from malformed requests. Added a focused endpoint regression; tests not executed.

## 2026-12-27 — Repair interrupted-review cursor pagination
- Initial page cursors now include the journal revision required by cursor parsing, matching subsequent-page cursors. Added an assertion for the complete cursor format; tests not executed.

## 2026-12-27 — Harden interrupted invocation acknowledgement
- Job-ID acknowledgement now fails closed when the journal revision is exhausted and preserves timestamp ordering if the system clock moves backwards, matching opaque-reference acknowledgement semantics. Added focused regressions; tests not executed.

## 2026-12-27 — Normalize deeply nested recovery audit records
- Recovery audit-chain parsing now converts JSON recursion failures into the integrity error used for corrupt records. Added a focused regression; tests not executed.

## 2026-12-27 — Normalize deeply nested recovery checkpoint JSON failures
- Recovery anchor and checkpoint-history readers now translate parser recursion failures into the documented integrity error. Added focused regressions for both stores; tests not executed.

## 2026-12-27 — Normalize malformed dispatch history recovery failures
- Dispatch history reads now convert invalid UTF-8, malformed JSON, and excessive nesting into a controlled validation failure, matching durable dedupe recovery behavior. Added focused regressions; tests not executed.

## 2026-12-27 — Normalize malformed durable dedupe recovery failures
- Durable dispatch dedupe reads now convert invalid UTF-8, malformed JSON, and excessive nesting into one controlled validation failure, keeping claim/release callers fail-closed without leaking parser recursion errors. Added focused regressions; tests not executed.

## 2026-12-27 — Bound native JSON path failures
- Set/Delete Object Path now convert deeply nested JSON recursion failures into safe action failures rather than escaping the executor. Delete traversal now observes cancellation before continuing or publishing changes. Added focused regression coverage; tests not executed.

## 2026-12-27 — Support nested array updates in native JSON paths\n- Core Set Object Path now traverses object/array paths, updates existing array indexes (including array-root values), checks cancellation during traversal, and rejects invalid/out-of-range indexes without publishing partial output. Added focused regression tests; execution pending.\n\n## 2026-12-27 — Validate native action queue idempotency keys
- Queue admission now rejects leading/trailing whitespace, control characters, surrogate code points, invalid types, and overlong idempotency keys before indexing or durable journal access. Valid Unicode keys remain byte-for-byte unchanged. Added focused admission tests; execution pending.

## 2026-12-27 — Verify redemption retry recovery
- Added regression coverage for clearing the exponential retry penalty after a successful reconciliation, alongside the first-failure delay test. Tests not executed.

## 2026-12-27 — Back off repeated redemption recovery failures
- The background reconciliation worker now exponentially increases its retry delay after consecutive failures, capped at one hour, and resets to the configured interval after success. Added a focused scheduler regression test. Tests not executed.

## 2026-12-27 — Avoid idle redemption reconciliation authorization
- Reconciliation now checks the local unresolved-redemption ledger before requesting broadcaster authorization. Empty queues return a zero-count result and clear stale reward cursors without network activity; added a focused regression test. Tests not executed.

## 2026-12-27 — Clarify status-agnostic redemption recovery
- Removed obsolete status-filter assumptions and an unused authorization local from reconciliation. The compatibility counter's regression test now describes IDs absent from the unfiltered Helix response. Tests not executed.

## 2026-12-27 — Remove status-filter starvation from redemption recovery
- Helix reconciliation now queries known redemption IDs without a rotating status filter, allowing each bounded pass to recover fulfilled, canceled, or still-unfulfilled records instead of spending two of every three passes on empty filtered results. Added coverage for mixed terminal statuses and invalid statuses. Tests not executed.

## 2026-12-27 — Harden redemption state-file reads
- Redemption state reads now use a no-follow file descriptor, verify a regular single-link file, enforce owner-only POSIX permissions, and cap bytes before UTF-8 decoding. Added symlink and permission regression tests. Tests not executed.

## 2026-12-27 — Reject malformed redemption status filters safely
- The redemption status store now type-checks optional status filters before set membership, converting arrays/objects and other malformed values into the documented `ValueError` instead of leaking `TypeError` from the dashboard/runtime boundary. Added focused regression coverage. Tests not executed.

## 2026-12-27 — Normalize reward redemption identities
- Reward redemption user ID/login filters now use the shared Twitch identity matcher, while display-name matching remains exact. Added mixed-case and malformed-identity regression coverage. Tests not executed.

## 2026-12-27 — Harden shared Twitch identity boundary
- The shared identity matcher now explicitly rejects non-Twitch provider events. Removed redundant permissive raid identity pre-validation; strict checks are centralized in the matcher. Added a provider-boundary regression test. Tests not executed.

## 2026-12-27 — Consolidate Twitch identity matching
- Replaced duplicated cheer, follow and chat-moderation identity checks with the shared Twitch identity filter helper. Existing regression tests cover mixed-case logins and malformed IDs/logins. Tests not executed.

## 2026-12-27 — Normalize Twitch raid identity filters
- Raid source/target IDs and logins now use the shared Twitch identity validator and case-insensitive login comparison. Added focused regression coverage for mixed-case matches and malformed identities. Tests not executed.

## 2026-12-27 — Normalize Twitch subscription and Hype Train identities
- Subscription user filters now share strict Twitch ID validation and case-insensitive canonical login matching. Hype Train contribution user IDs now use strict Twitch ID validation. Added focused regression tests. Tests not executed.

## 2026-12-27 — Normalize Twitch shared-chat identity filters
- Shared-chat host and participant identity filters now enforce Twitch numeric IDs and canonical login syntax, with case-insensitive login comparisons including participant records. Added focused regression coverage. Tests not executed.

## 2026-12-27 — Complete Twitch moderation identity normalization
- Applied shared strict Twitch ID validation and case-insensitive canonical login matching to unban-request and suspicious-user triggers. Added focused regression tests for mixed-case matches and malformed/mismatched IDs and logins. Tests not executed.

## 2026-12-27 — Normalize additional Twitch moderation identities
- Applied strict Twitch ID validation and case-insensitive canonical login matching to warning, moderator/VIP, shield-mode and shoutout trigger filters. Added focused regression coverage for warning, moderator, VIP and shield-mode events. Tests not executed.

## 2026-12-27 — Normalize Twitch cheer identity filters
- Cheer triggers now validate numeric Twitch user IDs and canonical Twitch login syntax, and compare logins case-insensitively. Added focused regression coverage for mixed-case matches and malformed/mismatched identities. Tests not executed.

## 2026-12-27 — Normalize Twitch chat moderation identity filters
- Chat message moderation triggers now validate numeric Twitch user IDs and canonical Twitch login syntax, with case-insensitive login matching. Added focused regression coverage for mixed-case matches and malformed/mismatched identities. Tests not executed.

## 2026-12-27 — Normalize Twitch follow identity filters
- Follow action triggers now validate numeric Twitch user IDs and canonical login syntax, and compare login names case-insensitively. Added focused regression coverage for mixed-case matches, mismatches and malformed identities. Tests not executed.

## 2026-12-27 — Normalize Twitch ban/unban login filters
- Ban and unban action triggers now compare Twitch login names case-insensitively while retaining exact numeric user-ID matching. Login and ID filters are validated against Twitch identity formats at dispatch time; added regression coverage for mixed-case matches, mismatches and malformed identities. Tests not executed.

## 2026-12-27 — Add Twitch ban/unban action trigger filters
- Added first-class moderation actor/target identity filters for ban and unban triggers, plus reason and permanence filters for ban events. Unban events do not fabricate ban-only metadata.
- Added focused router regression coverage. Tests not executed.

## 2026-12-27 — Add Commands & Redeems profile status filters
- Added dashboard filters for all, enabled, and disabled/draft profiles; filters compose with the existing command/redeem view and text search, without changing profile state.
- Added focused markup/controller regression coverage. Tests not executed.

## 2026-12-27 — Add an atomic disable-all safety control
- Added a revision-checked store operation and authenticated API route to disable every active local Commands & Redeems profile in one write; no-op requests preserve the revision.
- Added a dashboard control with explicit confirmation and provider-state isolation messaging, plus focused stale-revision and no-op regression tests. Tests not executed.

## 2026-12-27 — Make profile backup imports atomic
- Added a bounded, revision-checked bulk import operation that validates the full batch, merges matching identities, forces every imported profile disabled, and persists once. Dashboard imports now either apply the complete batch or make no changes. Added focused store regression tests; tests not executed.

## 2026-12-27 — Add portable Commands & Redeems profile backups\n- Added JSON export for saved response profiles and bounded JSON import as disabled drafts, with schema/identity checks, explicit replacement confirmation and revision-aware saves. Import never changes native Twitch rewards or Streamer.bot commands. Added focused dashboard regression coverage; tests not executed.\n\n## 2026-12-27 — Export complete Twitch redemption queues
- Added cursor-based CSV export for all redemptions in the selected status, with duplicate-ID suppression, cursor-loop detection, stale-selection protection, and a 100-page safety ceiling.
- Added focused regression coverage. Tests not executed.

## 2026-12-27 — Export filtered Commands & Redeems dispatch history
- Added a one-click CSV export for all retained history matching the selected profile and outcome filter, with proper CSV quoting, UTF-8 BOM, and stale-selection protection.
- Added a focused dashboard regression test. Tests not executed.

## 2026-12-27 — Revalidate broadcaster grants for native Twitch reads
- Extended the shared Helix read fence with a fail-closed final OAuth check and applied it to creator goals, custom rewards/redemptions, stream schedules, subscriber totals, and follower lookups.
- Added runtime-boundary validation for creator-goal and stream-schedule reads plus poll create/terminate requests, preventing malformed IDs/cursors from reaching OAuth/session work. Focused regression tests added; not executed.
- Public live-viewer lookup now validates the broadcaster ID at the runtime boundary before constructing the app-token client, keeping malformed input away from credential/token work. Added focused regression coverage; tests not executed.
- Reads now reject revoked/disconnected grants, broadcaster identity changes, and missing operation scopes immediately before dispatch; redemption listing accepts its supported read or manage grant.
- Tests not executed.

## 2026-12-27 — Revalidate broadcaster OAuth grants at Helix dispatch
- Added a fail-closed live broadcaster identity/scope check inside the shared Helix mutation fence. Polls, predictions, Channel Points, channel metadata, disclosure, markers and clip mutations now re-read the grant immediately before dispatch, rejecting revoked/disconnected grants and identity changes.
- Added focused helper coverage for matching grants, wrong identity, missing scope, disconnected grants and status-store failures. Tests not executed.

\n\n## 2026-12-27 — Revalidate moderator OAuth grants at mutation dispatch
- Added a fail-closed live moderator-grant check and applied it at the final dispatch boundary for shoutouts, chat deletion, announcements, chat settings, blocked terms, AutoMod, shield mode, pinned chat, and chat color. This prevents a revoked scope or replaced moderator identity from being used after the earlier validation. Added focused grant-validation regression coverage; tests not executed.\n\n\n## 2026-12-27 — Enforce final safety checks across native Twitch moderation
- Extended dispatch-boundary safety revalidation to shoutouts, raids, chat deletion/clearing, announcements, slow mode, blocked terms, AutoMod, chat modes, and chat-color changes. Failed or unavailable safety checks now prevent the adapter request. Added regression coverage for safety-check exceptions; tests not executed.\n\n\n## 2026-12-27 — Recheck pinned-chat safety at dispatch boundary
- Extended the shared adapter mutation fence with an optional final safety callback and applied it to pin, update, and unpin operations. This closes the gap between the initial safety check and the actual Twitch request, including emergency-stop changes. Added a focused regression test; tests not executed.\n## 2026-12-27 — Cover stale Twitch read-result rejection
- Added focused tests for successful Helix read fencing and discarding a result when the active broadcaster session changes during dispatch.
- Tests added; execution pending.

## 2026-12-27 — Reject stale native Twitch adapter read results
- Subscriber, follower and latest-follower counts now use the shared pre/post adapter-session read fence.
- Pinned-chat reads and generic provider viewer resolution now discard results when their provider session changes in flight.
- Tests not executed.

## 2026-12-27 — Fence broadcaster-scoped Twitch read results
- Added a shared Helix read interlock and applied it to creator-goal, custom-reward and stream-schedule lookups. Results are discarded if the broadcaster adapter changes while a request is in flight.
- Follow-age relationship lookup now performs the same post-request session check.
- Tests not executed.

## 2026-12-27 — Add direct regression coverage for Helix mutation fencing
- Added focused tests for successful Helix dispatch, stale-session rejection before dispatch, and unknown outcomes when the broadcaster session is replaced during an in-flight request.
- Tests added; execution pending.

## 2026-12-27 — Consolidate Twitch poll, prediction and channel disclosure mutations
- Routed poll creation/termination, prediction creation/resolution, branded-content changes and content-classification updates through the shared Helix pre/post session-fencing helper. OAuth token retrieval for disclosure mutations now occurs inside the fenced dispatch.
- Tests not executed.

## 2026-12-27 — Clear stale Channel Points mutation flags before execution
- Reward create/update/delete and redemption update now reset their success and unknown-outcome variables at the start of every attempt. Cancelled or rejected later attempts can no longer inherit a prior success/uncertainty flag. Added a focused cancellation regression covering all four mutations; tests not executed.

## 2026-12-27 — Cover Twitch reward mutation session replacement outcomes
- Added regression coverage for reward create, update and delete acknowledgements arriving after the active broadcaster session changes. Each operation is asserted to report an unknown outcome and invoke Helix exactly once. Tests added, not executed.

# 2026-12-27 — Detect Twitch session replacement after Channel Points mutations
- Reward create/update/delete and redemption updates now revalidate the active adapter after Helix returns. If the session changed in flight, the runtime raises an explicitly unknown outcome rather than publishing stale-session confirmation; added a focused redemption-update regression. Tests added, not executed.

# 2026-12-27 — Bound Channel Points redemption page responses
- Redemption lookup now rejects provider pages containing more records than requested, non-object entries, or oversized pagination cursors before publishing action variables. Added focused malformed-page regressions; tests added, not executed.

# 2026-12-27 — Harden paginated Channel Points redemption reads
- Added runtime coverage for paginated redemption lookup, cursor forwarding, broadcaster matching, inactive-session rejection, and session replacement during an in-flight lookup.
- Runtime now revalidates the active adapter after the Helix page returns, preventing results from a replaced Twitch session from reaching action execution. Tests added, not executed.

# 2026-12-27 — Strengthen native Channel Points deletion coverage
- Extended runtime regression coverage for reward deletion to verify matching broadcaster identity, management scope enforcement, and the exact Helix callback/token contract.
- Added action-level coverage proving an ambiguous reward-deletion transport failure is exposed as unknown and is never retried. Tests added, not executed.

# 2026-12-27 — Cover Channel Points management dashboard workflows
- Added dashboard contract coverage ensuring reward listing, reward creation/update, redemption fulfilment/cancellation, redemption paging and reward deletion remain available in the action palette and expose their editor configuration/help contracts. Tests added, not executed.

# 2026-12-27 — Fix reward deletion transport test harness
- Added DELETE support to the shared Helix fake session so the new reward deletion transport tests can exercise the request path; expanded coverage for 401/403/429/404 response classification and response cleanup. Tests added, not executed.

# 2026-12-27 — Add dashboard workflow for paginated Twitch redemptions
- Added the native redemption-list Action to the dashboard palette and editor with status, page-size, cursor and output-prefix controls, plus contextual help and quick-add defaults. Added dashboard contract coverage for redemption lookup and reward deletion; tests not executed.

# 2026-12-27 — Add dashboard editor and palette for Twitch reward deletion
- Added the Channel Points reward-delete sub-action to the dashboard palette, configuration editor, default configuration and contextual help, including its required broadcaster scope and ambiguous-outcome guidance.

# 2026-12-27 — Wire native Twitch custom reward deletion Action
- Exposed the new one-shot Helix deletion through validated Action definitions, the safety-interlocked executor and the active broadcaster runtime grant. Added focused definition/executor regressions; tests not executed.

# 2026-12-27 — Add safe native Twitch reward deletion transport
- Added a one-shot Helix DELETE for broadcaster-owned Channel Points rewards with strict identity/token validation, explicit 204 acknowledgement, grant/rate-limit classification, response cleanup, and unknown-outcome handling. Added focused transport regressions; tests not executed.

# 2026-12-27 — Add native Channel Points redemption discovery Action
- Added a paginated native Action for reading a reward’s redemptions, with status/page-size/cursor configuration and output variables for records, count, and next cursor. Runtime delegates through the active broadcaster adapter, which enforces the redemption-read grant. Added focused definition and executor regressions; tests not executed.

# 2026-12-27 — Normalize EventSub retry attempt counters
- Centralized bounded retry-counter parsing and applied it across diagnostics, required recovery, optional recovery, and recovery-history records. Malformed, negative, non-finite, or oversized counters no longer break worker bookkeeping. Added focused regression coverage; tests added, not executed.

# 2026-12-27 — Align required retry claim with scheduler deadline validation
- Required-chat recovery now uses the same safe deadline check when claiming its single-flight slot as the scheduler uses when deciding work is due. Malformed persisted/in-memory deadlines can no longer pass the scheduler and then crash the socket worker during claim. Added focused regression coverage; tests added, not executed.

# 2026-12-27 — Harden EventSub retry deadline scheduling
- Optional and required retry-due checks now share safe deadline normalization. Invalid or non-finite scheduler timestamps are treated as due rather than crashing the WebSocket worker; valid future deadlines remain deferred. Added focused scheduler regressions. Tests added, not executed.

# 2026-12-27 — Harden EventSub retry diagnostics against malformed metadata
- Optional and required retry diagnostics now safely normalize invalid attempt counters and retry deadlines (including non-finite floats), so a malformed scheduler record cannot break the dashboard health snapshot. Added a focused regression. Tests added, not executed.

# 2026-12-27 — Snapshot EventSub diagnostics registry atomically
- Diagnostics now snapshots the optional subscription registry under the status lock and uses that immutable snapshot for both inventory and retry calculations. This avoids concurrent registry replacement/mutation during dashboard health reads. Added a lock-ownership regression. Tests added, not executed.

# 2026-12-27 — Keep EventSub authorization-failure health in sync
- Reused the canonical broadcaster family inventory in the terminal authorization-failure path; this prevents families such as chat clears and chat-message moderation from being omitted when a recovery attempt is blocked. Added a focused aggregate-health regression. Tests added, not executed.

## 2026-12-27 — Unify EventSub aggregate-health family inventory
- Centralized the broadcaster EventSub family inventory and reused it for initial health publication, revocation updates and in-session recovery. This closes inconsistent status calculations where some optional families were omitted depending on the lifecycle path. Added a focused health-publication regression. Tests added, not executed.

## 2026-12-27 — Include warning-event revocations in aggregate health
- Fixed a missed family trigger: warning-event revocations updated per-family status but skipped broadcaster aggregate recomputation. Added a focused warning revocation regression alongside the broader EventSub health coverage. Tests added, not executed.

## 2026-12-27 — Include all optional EventSub families in broadcaster health
- Revocation aggregation now accounts for polls, predictions, cheers, Hype Train, goals, charity, stream markers, shared chat and shoutouts. Previously a revoked subscription in these families could leave broadcaster health incorrectly reporting `enabled`. Added a focused poll-revocation regression; tests added, not executed.

## 2026-12-27 — Align headless broadcaster OAuth with dashboard grants
- Headless native Twitch now requests the shared complete broadcaster scope set, including optional poll, prediction, broadcast, ads and charity capabilities, rather than only core scopes and raid management. Preserved the additional chat-write grant used by the runtime. Added focused grant-set regression; tests added, not executed.

## 2026-12-27 — Request the Twitch pinned-message read permission
- Added `moderator:read:chat_messages` to the shared moderator OAuth scope set after auditing the Helix pinned-message read operation. Users can now authorize read-only pin inspection without relying on the write permission; focused scope regression updated. Tests added, not executed.

## 2026-12-27 — Centralize native Twitch moderator OAuth grants
- Defined one shared requested-scope set for dashboard and headless runtime OAuth clients, eliminating duplicated lists that could silently drift. Added a focused scope-set regression; tests added, not executed.

## 2026-12-27 — Strengthen Twitch permanent-unban transport regressions
- Added focused coverage for timeout and connection-loss ambiguity, strict target-ID rejection before network access, and rate-limit classification without internal retries. Tests added, not executed.

## 2026-12-27 — Harden unban response cleanup
- Unban now uses the same best-effort response-close helper as the other Twitch moderation transports. A cleanup exception can no longer mask a confirmed unban or turn an expected rejection into an escaped exception. Added focused success/rejection regressions; tests not executed.

## 2026-12-27 — Require explicit command context for permanent moderation
- Permanent ban and unban Actions now fail closed unless invoked by a matched Twitch chat-command event. This prevents unrelated triggers such as follows, timers or reward redemptions from causing irreversible or account-restoration side effects. Added focused executor regressions; tests not executed.

## 2026-12-27 — Correct Twitch chat-color scope authorization
- Chat-color updates now validate the connected moderator identity and the exact `user:manage:chat_color` grant in one scope-aware check, rather than accidentally requiring the unrelated banned-users permission as well. Existing focused tests cover a color-only grant; tests added earlier remain unexecuted.

## 2026-12-27 — Add native Twitch chat-color transport
- Added a guarded moderation-client operation for the connected Twitch user’s own chat color, requiring the dedicated `user:manage:chat_color` grant and an allowlisted Twitch color. Transport failures and server errors are reported as unknown rather than retried; focused transport tests added but not executed.

## 2026-12-27 — Cover Twitch channel metadata editor round trips
- Added focused dashboard regression checks for broadcast-language serialization, newline-delimited channel tags, and preservation of explicit disabled content-classification labels. Existing channel metadata editors now have regression coverage alongside the poll/prediction editor checks.

## 2026-12-27 — Restore prediction textarea line breaks
- Corrected the prediction editor's array-to-textarea join to use actual newline characters and extended the regression assertion. Multi-line outcomes now round-trip in both directions.

## 2026-12-27 — Fix Twitch poll and prediction multiline editors
- Corrected choice/outcome parsing to split on actual newline characters; the prior escaped regex matched literal backslash sequences, causing pasted multi-line choices to be treated as one entry. Added focused dashboard-source regression tests.

## 2026-12-27 — Repair Twitch action dashboard editor routing
- Separated stream-marker and raid editors from adjacent reward-redemption and poll editors. Each Action now persists only its own fields instead of overwriting the preceding Action's configuration.

## 2026-12-27 — Harden native Twitch prediction execution regressions
- Added runtime coverage for prediction creation, resolution and cancellation callback contracts, broadcaster identity validation, safety denial, result variables, and ambiguous mutation outcomes without retries. Tests added but not executed.

## 2026-12-27 — Expose Twitch blocked-term and AutoMod moderation Actions
- Added validated workflow support and dashboard editors for adding/removing blocked terms, updating AutoMod settings (overall or complete category levels), and allowing/denying held AutoMod messages. Existing native executors retain their broadcaster/moderator authorization and safety checks. Added focused persisted-definition tests; not executed.

## 2026-12-27 — Expose Twitch emote, unique-chat and non-moderator delay Actions
- Added dedicated editors and palette entries for emote-only mode, unique-chat mode and non-moderator delay. Persisted configuration validates boolean mode states and Twitch-supported delay durations (2/4/6 seconds), then routes through existing guarded native executors. Added focused validation tests; not executed.

## 2026-12-27 — Expose Twitch follower, subscriber and Shield Mode Actions
- Added validated workflow palette entries and dedicated editors for follower-only mode (including its duration), subscriber-only mode and Shield Mode. Registered the existing native executors in the persisted-definition allowlist, and corrected the earlier message-delete/slow-mode registrations so their existing validators can now be reached. Focused validation tests added; tests not executed.

## 2026-12-27 — Expose native Twitch slow-mode Action
- Added the dedicated dashboard editor and palette entry for enabling/disabling slow mode and setting its 3–120 second interval. Persisted configuration validates the boolean state, bounded integer wait time and exact field set; the existing runtime keeps its broadcaster/moderator identity and safety interlocks. Focused validation tests added; tests not executed.

## 2026-12-27 — Expose native Twitch single-message deletion Action
- Added a dedicated dashboard editor and palette entry for deleting one numeric Twitch chat message ID. Persisted definitions reject missing, non-ASCII-numeric, oversized IDs and unsupported fields; the existing native executor retains broadcaster/moderator identity and runtime safety checks. Added focused validation regressions; tests not executed.

## 2026-12-27 — Expose full chat-message filters in the dashboard
- Expanded the Action trigger editor with message text operators, viewer identity, bits/length/word limits, first-message selection and role filters. Serializer now persists each supported field with typed numeric/boolean values.

## 2026-12-27 — Align persisted chat-message filters with runtime
- Persisted chat-message Actions now accept and validate message text operators, bits/length/word bounds, first-message state, role inclusion/exclusion and viewer identity filters. Bounds, paired ranges and supported roles are validated before storage. Added focused validation regressions; tests not executed.

## 2026-12-27 — Complete persisted chat-command filter validation
- Persisted command triggers now support aliases, required/excluded Twitch roles, argument text matching, argument-count bounds and indexed argument equality, matching the runtime router contract. Added validation regressions for valid and invalid configurations; tests not executed.

## 2026-12-27 — Add exact viewer identity filters to native Twitch chat-message triggers
- Chat-message Actions can now require exact Twitch user ID, login and display name. Persisted configuration validates bounded non-empty values, and runtime matching fails closed for absent, malformed or mismatched identities. Added focused definition and routing regressions; tests not executed.

## 2026-12-27 — Add native Twitch Channel Points reward creation
- Added a bounded Helix reward-creation client operation with broadcaster identity validation, strict field/type checks, sanitized authorization failures, acknowledgement identity checks, and explicit unknown-outcome handling that prevents blind retries. Added focused client regressions; tests not executed.

## 2026-12-27 — Native Twitch Channel Points reward discovery
- Added a broadcaster-token Helix read path for custom reward discovery, including manageable-only filtering, broadcaster identity checks, bounded response parsing, strict reward/limit validation and sanitized error mapping. Added focused client regressions. Requires the matching broadcaster grant with `channel:read:redemptions` or `channel:manage:redemptions`; tests not executed.

## 2026-12-27 — Acknowledge unordered Twitch redemption status updates
- Native status synchronization now treats a safely ignored update with an unorderable timestamp as handled, while retaining the last timestamped status and recording the delivery for deduplication. Added a focused service regression; tests not executed.

## 2026-12-27 — Add command aliases and viewer-role gates to dashboard
- Chat-command editor now supports comma-separated aliases plus required/excluded broadcaster, moderator, VIP, subscriber and founder roles. Empty role selections are omitted, and alias/role arrays round-trip into the existing validated trigger contract. Added editor regression coverage; tests not executed.

## 2026-12-27 — Expose native chat-command argument filters in dashboard
- The command trigger editor now exposes argument substring/exact/prefix/suffix matching, minimum/maximum argument counts, and zero-based indexed argument matching. Numeric filters serialize as integers and empty fields are omitted, aligning with existing fail-closed router validation. Added editor regression coverage; tests not executed.

## 2026-12-27 — Expose Twitch reward redeemer filters in dashboard
- Reward redemption and status-update trigger editors now expose exact redeemer ID, login, and display-name filters. Trigger-match preview events include matching sample identity fields, so editor previews exercise the new router filters. Added dashboard editor regression coverage; tests not executed.

## 2026-12-27 — Add redeemer identity filters to Twitch reward triggers
- Native reward-redemption and redemption-status-update Actions can now match the redeemer by exact Twitch user ID, login, and display name. Filters are bounded, require non-empty strings, and fail closed for absent or mismatched identities; focused match/mismatch/malformed regressions added. Tests not executed.

## 2026-12-27 — Expose Twitch chat sender policy in the action editor
- The dashboard action editor now exposes bot/broadcaster identity selection and the opt-in safe-fallback switch for both chat.send and chat.reply. The fallback control is off by default and describes the limited pre-send conditions under which identity substitution is permitted. Added dashboard editor regression coverage; tests not executed.

## 2026-12-27 — Add opt-in safe Twitch chat sender fallback
- Native chat.send/chat.reply support `allow_sender_fallback` (default off); action-definition tests cover the opt-in flag and reject non-boolean values. When enabled, the sender may select the alternate connected identity only if the requested identity is definitively disconnected, absent, or missing `user:write:chat` before any send request. Identity mismatches, malformed authorization state, token-refresh failures, API rejections, and all ambiguous/transport outcomes do not trigger fallback; at most one Helix POST is made. Focused sender regressions added; tests not executed.

## 2026-12-27 — Bind Twitch chat replies to verified native event envelopes
- `chat.reply` now requires a native Twitch `channel.chat.message` envelope, a non-empty normalized channel identity, and a message broadcaster identity consistent with that channel when present. Cross-provider, cross-platform, mismatched-channel, non-chat, and missing-parent contexts fail closed before delivery. Added focused executor regression coverage; tests not executed.

## 2026-12-27 — Add explicit Twitch chat sender identity selection
- Native chat.send and chat.reply Actions now expose an explicit bot-versus-broadcaster account selector. The Helix sender uses the selected account's own OAuth token and sender ID, verifies the broadcaster identity for channel sends, and fails closed if that account or its user:write:chat permission is unavailable. No implicit account fallback is performed. Focused sender and definition regressions were added; tests not executed.

## 2026-12-27 — Complete native Twitch chat moderation and pinned-message lifecycle wiring
- Native Actions now expose dedicated chat clear, announcement, pinned-message read, pin, unpin and duration-update operations through the Twitch adapter/runtime. Authorization is bound to the connected moderator and chat-message scopes; mutating transport ambiguity is preserved to prevent blind retries. Focused transport, definition, executor and dashboard coverage has been added in the implementation series; tests have not been executed. Remaining chat parity work is explicit authorized sender-account selection and provider/channel-bound reply context.

## 2026-12-27 — Add Twitch Stream Marker position range filters
- Stream Marker Actions now support a maximum position alongside the existing minimum, enabling bounded position windows. Bounds are limited to valid stream offsets, cross-validated, and missing/malformed event positions fail closed when configured. Added focused regression coverage; tests not executed.

## 2026-12-27 — Add Twitch Ad Break Action filters
- Native Ad Break Actions now support minimum/maximum duration and automatic-versus-manual filtering. Duration bounds are validated and missing duration data fails closed when a duration filter is configured. Added focused routing regressions; tests not executed.

## 2026-12-27 — Add target broadcaster filters to Twitch Raid Actions
- Raid Actions now support exact target broadcaster ID and login filters alongside source identity and viewer-count filters. Missing, mismatched, or malformed target identity fails closed. Added focused regression coverage; tests not executed.

## 2026-12-27 — Add multi-label Twitch channel update filters
- Channel Update Actions now support `content_labels` as an all-of filter, allowing a trigger to require multiple content classification labels together. Selection is bounded, unique, validated, and fails closed when event label data is absent or malformed. Added focused match/mismatch/malformed regressions; tests not executed.

## 2026-12-27 — Expand native Twitch Channel Update title matching
- Added case-insensitive exact, prefix and suffix title filters alongside the existing contains filter. Missing event titles and malformed/empty filter values fail closed. Added focused routing regressions; tests not executed.

## 2026-12-27 — Add exact cheerer identity filters to native Twitch Cheer Actions
- Cheer triggers can now require the exact cheering user's Twitch ID and/or login; filters fail closed when identity is missing or malformed. Added focused identity match/mismatch regressions; tests not executed.

## 2026-12-27 — Harden channel content-label Action matching
- Channel-update content-label filters now require a well-formed list of strings in the event envelope, preventing malformed provider payloads from causing membership TypeErrors or accidental matches. Added focused regression coverage; tests not executed.

## 2026-12-27 — Guard remaining Twitch Action enum filters against malformed JSON
- Extended fail-closed option validation to update, shoutout, unban-request and suspicious-user filters, including non-string status values. Added malformed nested-value regression cases; tests not executed.

## 2026-12-27 — Fail-closed validation for malformed Action lifecycle filters
- Hardened native warning, Hype Train, unban-request, suspicious-user and Shield Mode event-type filters so nested JSON arrays/objects are rejected cleanly rather than raising TypeError during set membership. Added focused malformed-envelope regressions; tests not executed.

## 2026-12-27 — Restore native subscription trigger routing
- Fixed a misplaced indentation in the subscription-tier filter that prevented `action_trigger_router.py` from compiling. Added focused supported/invalid tier routing regressions. Tests added, not executed.

## 2026-12-27 — Guard native Twitch lifecycle status types
- Unban-request resolution, suspicious-user updates and AutoMod decisions now reject non-string status values as `ValueError` rather than leaking Python `TypeError` from set membership. Added focused malformed-type regressions. Tests added, not executed.

## 2026-12-27 — Harden Twitch shared-chat raid channel identities
- Source-channel identity tuples and optional target broadcaster login/display-name fields now use the same bounded control-character-safe validation as the raider. Added focused source/target field regressions. Tests added, not executed.

## 2026-12-27 — Reject control characters in Twitch chat-embedded raid identities
- Shared-chat raid notices now validate raider ID, login and display name with the common bounded control-character-safe text validator, closing a weaker path than standalone raid EventSub normalization. Added focused field-by-field regressions. Tests added, not executed.

## 2026-12-27 — Preserve unknown Twitch chat-notice anonymity
- The native runtime envelope now preserves a missing `chatter_is_anonymous` value as unknown instead of coercing it to `false`; explicit true/false values remain unchanged. Added focused adapter mapping regressions. Tests added, not executed.

## 2026-12-27 — Unify remaining Twitch EventSub timestamp boundaries
- Ad-break start and raid message timestamps now use the shared RFC3339 validator, including strict date-time separator, timezone and control-character checks. Added focused malformed timestamp regressions. Tests added, not executed.

## 2026-12-27 — Enforce RFC3339 date-time separator across EventSub timestamps
- The shared EventSub timestamp validator now rejects ISO-like timestamps with a space separator while retaining lowercase `t` support. This closes malformed-time acceptance across normalizers using the shared boundary. Added focused format and compatibility tests. Tests added, not executed.

## 2026-12-27 — Enforce RFC3339 separator for Twitch follow timestamps
- Follow EventSub timestamps now reject ISO-like values using a space instead of the required date-time separator; lowercase RFC3339 `t` remains accepted. Added a focused malformed timestamp regression. Tests added, not executed.

## 2026-12-27 — Enforce Twitch subscription lifecycle field boundaries
- Subscription, gift, end and message notifications now reject fields belonging exclusively to sibling lifecycle schemas, preventing mixed EventSub payloads from being misclassified. Added focused cross-schema regression cases; tests added, not executed.

## 2026-12-27 — Require positive Twitch subscription streak values
- A supplied `streak_months` must now be a positive integer; Twitch's absent/null streak representation remains supported. Added a zero-streak regression alongside the existing cumulative-month upper-bound case. Tests added, not executed.

## 2026-12-27 — Harden Twitch Poll EventSub type handling
- Poll normalization now checks that subscription_type is a string before set membership, converting malformed object/list event types into TwitchEventSubError. Added a focused malformed-envelope regression; tests added, not executed.

## 2026-12-27 — Harden Hype Train EventSub malformed-type handling
- Hype Train notification types and contribution kinds now validate string types before set membership, ensuring malformed list/dict payloads raise TwitchEventSubError rather than leaking TypeError. Added focused regressions; tests added, not executed.

## 2026-12-27 — Tighten Twitch raid identity text validation
- Raid source/target logins and display names now use the shared bounded, control-character-safe EventSub text validator. Added regression coverage for all four identity fields; tests added, not executed.

## 2026-12-27 — Harden native Twitch raid EventSub scope
- Raid normalization now rejects invalid configured/target broadcaster IDs and self-raids, in addition to the existing complete source/target identity checks. Added focused self-raid and invalid-scope regressions; tests added, not executed.

## 2026-12-27 — Tighten Twitch Shared Chat participant identity consistency
- EventSub normalization now requires broadcaster and host participant records to match their authoritative top-level login/display-name identities, preventing conflicting participant aliases. Added focused spoofed-login and spoofed-display-name regressions; tests added, not executed.

## 2026-12-27 — Validate native Twitch Shared Chat runtime payloads
- Runtime mapping now enforces complete broadcaster/host/session identity and validates participant snapshots for begin/update events, including uniqueness and broadcaster/host membership. Added focused valid, malformed and end-event regressions; tests added, not executed.

## 2026-12-27 — Validate native Twitch warning event identities
- Runtime mapping now requires complete broadcaster and target identity for warning events, moderator identity and warning details for sends, and adds focused positive/malformed payload regressions. Tests added, not executed.

## 2026-12-27 — Validate native Twitch chat-clear identities
- Runtime mapping now requires complete broadcaster identity for chat-clear events and complete target-user identity for per-user clears; added positive and malformed-payload regressions. Tests added, not executed.

## 2026-12-27 — Validate native Twitch chat deletion identities
- Tightened the runtime mapping boundary for message-delete events to require complete broadcaster, target-user and message identities; added focused positive and malformed-identity regressions. Tests added, not executed.

## 2026-12-27 — Validate native Twitch channel update runtime metadata
- Tightened the provider-to-runtime boundary to require broadcaster login/display name, complete channel metadata strings, and nonblank content-classification labels before emitting ChannelUpdate; added focused positive and malformed-payload regressions. Tests added, not executed.

- 2026-12-27 — Hardened native Twitch Creator Goal event mapping: require a nonblank goal ID, nonnegative current amount and strictly positive target; reject boolean numeric fields. Added valid and malformed EventSub mapping regressions. Tests added, not executed.
- 2026-12-27 — Completed native Twitch Shoutout identity validation: create events must include target broadcaster and moderator identities; receive events must include source broadcaster identity, alongside the local broadcaster and a nonnegative viewer count. Added malformed-identity regressions. Tests added, not executed.
- 2026-12-27 — Tightened native Twitch Shoutout event validation to reject negative viewer counts as well as booleans/non-integers; added focused positive and malformed mapping regressions. Tests added, not executed.
- 2026-12-27 — Hardened native Twitch Stream Marker mapping: reject blank marker IDs and negative positions (including boolean-as-integer confusion) before runtime dispatch. Added positive and malformed-event adapter regressions; tests added, not executed.
- 2026-12-27 — Fixed native Twitch StreamOffline Action dispatch: the offline transition advances the runtime generation, and that new generation is now passed through the dispatch fence instead of raising a missing-argument error. Added regression assertion. Tests added, not executed.
- 2026-12-27 — Native Twitch actor alias regression: added coverage for nested requestor_user, requester_user and actor identities on suspicious-user updates, asserting moderator actor and affected-user target remain distinct. Tests added, not executed.
- 2026-12-27 — Completed native Twitch chat-event Action bridging for chat notifications and held/updated user messages. These adapter envelopes now bypass compatibility route filtering and dispatch to their typed native triggers; focused runtime cases added (not executed).
- 2026-12-27 — Native Twitch EventSub Action routing parity: extended the runtime bridge to shared chat, moderator/VIP role changes, Shield Mode, suspicious-user events, unban requests, warnings, chat clear/delete and chat-settings updates. Added these families to the focused dispatch matrix; tests not executed.
- 2026-12-27 — Native Twitch EventSub Action routing expansion: extended the runtime bridge beyond polls/predictions to Hype Train, Creator Goals, charity campaign/donation, shoutouts, stream markers and channel updates. Lifecycle subtypes map to the existing typed trigger contracts while preserving broadcaster scope and delivery IDs. Expanded focused dispatch tests; not executed.
- 2026-12-27 — Native Twitch poll/prediction lifecycle trigger bridge: connected already-normalized EventSub Poll and Prediction events to the native Action trigger router, preserving provider/account/channel scope, lifecycle subtype and delivery identity; unsupported lifecycle subtypes remain ignored. Added focused HeadlessRuntime dispatch coverage; tests not executed.
- 2026-12-27 — Twitch prediction Action definition hardening: added strict persisted-config validation for prediction creation, resolution and cancellation, including bounded printable IDs/text, outcome uniqueness/count, window range, defaults and rejection of unsupported fields. Focused definition tests added; not executed.
- 2026-12-27 — Twitch prediction regression coverage: added Helix create/resolve/cancel payload and acknowledgement checks, malformed-input and ambiguous-outcome tests, guarded Action execution tests, and broadcaster OAuth identity/scope tests. Added tests are committed but not executed.
- 2026-12-27 — Native Twitch channel language Action: added broadcaster-authorized Helix language updates with strict language-code validation, active broadcaster identity and channel:manage:broadcast checks, final Action safety interlocks, ambiguous-outcome reporting, and dashboard configuration. Focused Helix transport, Action execution/safety, definition validation and broadcaster identity regression tests added (not executed).
- 2026-12-27 — Twitch stream schedule pagination: Helix now accepts a validated opaque `after` cursor; the Action exposes the cursor output for chaining subsequent page reads, dashboard editor supports an optional cursor, and focused cursor validation/transport tests were added (not executed).
- 2026-12-27 — Native Twitch Stream Schedule Action: added bounded Helix schedule reads with broadcaster/vacation/segment/category/timestamp/pagination validation; optional channel:read:stream_schedule consent; active-session OAuth checks; guarded Action variables and dashboard editor. Twitch schedule edits remain in Creator Dashboard. Focused transport tests added, not executed.
- 2026-12-27 — Native Twitch Creator Goals Action: added bounded Helix Get Creator Goals transport, strict goal identity/field validation (including Twitch's `follower` goal type), broadcaster OAuth channel:read:goals and active-session checks, execution-local goal list/count variables, dashboard editor, and focused transport regression tests. Twitch exposes this as read-only; goal creation remains a Twitch UI workflow.
## 2026-12-27 — Native Twitch prediction Actions
- Wired prediction creation, resolution and cancellation through broadcaster OAuth with channel:manage:predictions, active-session checks, final Action safety interlocks, strict validation and ambiguous-outcome reporting. Added dashboard editors and allowed Action types. Focused tests remain to be added/run.

## 2026-12-27 — Twitch prediction Helix mutation primitives
- Added bounded, identity-checked Helix transport for creating predictions and resolving/canceling active predictions. Validates title/outcome/window constraints, verifies returned prediction identity/status, and classifies ambiguous mutation outcomes to prevent blind retries. Broadcaster OAuth now requests channel:manage:predictions. Action/runtime/dashboard exposure remains the next implementation step.

## 2026-12-27 — Native Twitch poll termination Action
- Added twitch.poll.end using broadcaster channel:manage:polls authorization, strict poll/broadcaster acknowledgement verification and ambiguous-outcome suppression. Wired runtime, guarded Action executor and dashboard editor; focused transport, action, definition and runtime tests added (not executed).

## 2026-12-27 — Native Twitch poll creation Action
- Added twitch.poll.create with validated question/choices/duration, broadcaster OAuth channel:manage:polls authorization, Helix acknowledgement validation and ambiguous-outcome suppression. Wired runtime, guarded Action executor and dashboard editor; focused transport, action, definition and runtime tests added (not executed).

## 2026-12-27 — Native Twitch pending raid cancellation
- Added broadcaster-authorized Helix raid cancellation via DELETE /helix/raids, strict active-channel OAuth identity and channel:manage:raids scope checks, and handling for confirmed cancellation, missing pending raid, rate limits and ambiguous transport outcomes.
- Exposed guarded twitch.raid.cancel through the native adapter, runtime safety/emergency-stop boundary, Action executor and dashboard editor. Focused transport, action and runtime regression tests added; not executed.

## 2026-12-27 — Native Twitch outgoing raid Action
- Added `twitch.raid.create` with the broadcaster's `channel:manage:raids` grant, explicit target validation, active broadcaster identity checks, final safety/emergency-stop interlocks, and ambiguous-outcome retry suppression. The Helix response means the raid request was queued; completion is confirmed separately through Channel Raid EventSub. Wired transport, provider, Action executor and dashboard editor.
- Added executor coverage for explicit target dispatch, self-target rejection, cancellation and safety denial, plus runtime checks for broadcaster identity and final safety. Tests added, not executed.

## 2026-12-27 — Membership group lookup in native Actions
- Added read-only membership.group.contains for the verified invoking viewer identity, exposing a boolean result and action variable; added the group picker/editor and focused positive, negative and unverified-identity tests. Tests added, not executed.

## 2026-12-27 — Native Twitch chat AutoMod hold/review events
- Added chat-user-scoped EventSub subscriptions and strict normalization for channel.chat.user_message_hold and channel.chat.user_message_update, including approved/denied/invalid outcomes. Wired optional session reconciliation, revocation recovery and aggregate health, runtime ChatMessageHeld/ChatMessageModerationUpdated envelopes, native Action filters and catalogue exposure using existing user:read:chat consent. Focused EventSub and router tests added, not executed.

## 2026-12-27 — Native Twitch chat notification Actions
- Extended the existing channel.chat.notification EventSub path beyond raid notices to expose subscriptions, gifts, announcements, charity and other documented notice types as structured ChatNotification runtime events. Added bounded payload validation, anonymous-chatter identity handling, generic native Action filters and catalogue entry; dedicated Raid events remain unchanged. Focused EventSub and Action-routing tests added, not executed.

## 2026-12-27 — Native Twitch chat message deletion EventSub
- Added strict v1 normalization for individual deleted messages, chat-user-scoped WebSocket subscription construction, runtime `ChatMessageDeleted` envelope, native Action trigger filters, and catalogue exposure. Wired optional-session reconciliation, revocation recovery and aggregate health reporting using the existing `user:read:chat` identity. Added focused payload, cross-channel, subscription-condition and Action-routing tests; tests added, not executed.

## 2026-12-27 — Native Twitch chat-clear EventSub
- Added strict v1 normalization for full-chat clears and per-user message clears, using the existing `user:read:chat` authorization model and bot/chat user condition. Added the WebSocket subscription builder, runtime `ChatCleared` / `ChatMessagesCleared` envelopes, native Action trigger filters and catalogue entry. Wired optional-session reconciliation, revocation recovery and aggregate health reporting using the existing `user:read:chat` chat identity. Added focused normalization, cross-channel rejection, subscription-condition and Action-routing tests; tests added, not executed.

## 2026-12-27 — Native Twitch Channel Warning EventSub
- Added strict v1 normalization for warning sends and acknowledgements, moderator-scoped WebSocket subscription reconciliation/revocation recovery/health reporting, runtime warning envelopes, native Action trigger catalogue exposure, and optional moderator:read:warnings consent. Added focused normalization, subscription construction, Action routing, catalogue and optional OAuth scope tests; not executed.

## 2026-12-27 — Native Twitch unban request EventSub
- Added strict v1 normalization for unban-request creation and resolution, moderator-scoped WebSocket subscriptions with reconciliation/revocation recovery/health reporting, runtime UnbanRequestCreated / UnbanRequestResolved envelopes, native Action filters, and optional moderator:read:unban_requests consent. Focused tests are being added; not yet executed.

## 2026-12-27 — Native Twitch suspicious-user EventSub
- Added strict v1 normalization for suspicious-user messages and manual treatment updates, moderator-scoped WebSocket subscription reconciliation/revocation recovery/health reporting, runtime SuspiciousUserMessage / SuspiciousUserUpdate envelopes, native Action filters, and optional moderator:read:suspicious_users consent. Moderator-only message content remains in normalized event context. Focused EventSub, router, catalogue and OAuth tests added; not executed.

## 2026-12-27 — Native Twitch Shield Mode EventSub
- Added `channel.shield_mode.begin` / `.end` v1 normalization using the event-specific `started_at` / `ended_at` timestamps, broadcaster and moderator identity validation, optional `moderator:read:shield_mode` consent, and WebSocket subscription reconciliation/revocation recovery/health reporting. Runtime emits `ShieldModeBegin` / `ShieldModeEnd`; native Actions filter lifecycle and moderator identity. Focused EventSub, router, catalogue and OAuth tests added; not executed.

## 2026-12-27 — Native Twitch moderator and VIP role EventSub
- Added `channel.moderator.add` / `.remove` and `channel.vip.add` / `.remove` v1 normalization, broadcaster identity validation, optional moderator `moderation:read` consent for moderator-role events, subscription reconciliation/revocation recovery and aggregate health reporting. VIP events use the existing `channel:read:vips` grant. Runtime emits `ModeratorAdded` / `ModeratorRemoved` and `VIPAdded` / `VIPRemoved`; native Actions support lifecycle, user ID and login filters. Focused EventSub, router, catalogue and OAuth tests added; not executed.

## 2026-12-27 — Native Twitch moderator role EventSub
- Added `channel.moderator.add` / `.remove` v1 normalization, broadcaster identity validation, optional `moderation:read` consent, subscription reconciliation/revocation recovery and aggregate health reporting. Runtime emits `ModeratorAdded` / `ModeratorRemoved`; native `channel.moderator` Actions support lifecycle, user ID and login filters. Focused EventSub, router, catalogue and OAuth tests added; not executed.

## 2026-12-27 — Native Twitch chat settings EventSub
- Added `channel.chat_settings.update` v1 normalization with strict broadcaster identity, boolean mode and nullable duration validation; subscribes using the already-authorized chat user identity, reconciles/monitors the optional subscription, maps updates to runtime `ChatSettings`, and exposes native Actions filters for all five chat modes and their durations. This uses the existing `user:read:chat` consent. Focused EventSub/router/catalogue tests added; not executed.

## 2026-12-27 — Native Twitch shared chat EventSub
- Added `channel.shared_chat.begin`, `.update` and `.end` v1 normalization with strict broadcaster/host/participant validation, timestamping from EventSub metadata, optional subscription reconciliation and health reporting, and runtime `SharedChat` envelopes. Added native action filters for lifecycle, host and active participant count. These events require no additional OAuth scope. Focused EventSub/router/catalogue tests added, not executed.

## 2026-12-27 — Native Twitch shoutout EventSub
- Added strict `channel.shoutout.create` and `channel.shoutout.receive` v1 normalization, optional moderator-authorized subscription reconciliation and health reporting, runtime `Shoutout` envelopes, and a native action trigger with lifecycle, viewer-count and participant filters. Added optional `moderator:read:shoutouts` consent and focused tests (not executed). Twitch currently documents these two EventSub shoutout types; there is no separate `channel.shoutout.send` event.

## 2026-12-27 — Twitch stream lifecycle schema correction and filters
- Corrected `stream.offline` v1 normalization to match Twitch’s actual payload (stream ID and broadcaster identity; no online-only `type` or `started_at`). Offline event time now uses the EventSub message timestamp; `stream.online` retains validated stream type and start time. Added stream ID filters for both lifecycle triggers and stream-type filters for online actions, with catalogue fields and focused regression coverage.

## 2026-12-27 — Native Twitch stream marker EventSub integration
- Added strict `channel.stream_marker` v1 normalization and broadcaster identity validation, automatic optional-session subscription reconciliation and health reporting, plus runtime `StreamMarker` event envelopes. Subscription uses the broadcaster `user_id` condition and the existing `channel:manage:broadcast` authorization. Action trigger catalogue exposure and focused regression tests added.

## 2026-12-27 — Native Twitch channel update EventSub integration
- Added `channel.update` v2 normalization with broadcaster identity, timestamp, title, language, category and content-label validation; wired optional-session subscription reconciliation and health reporting, runtime `ChannelUpdate` envelopes, native metadata filters and catalogue exposure. Twitch documents this event as requiring no additional authorization scope. Added focused EventSub/router/catalogue tests (not executed).

## 2026-12-27 — Native Twitch Charity Campaign EventSub integration
- Added campaign start/progress/stop and donation normalization, currency-safe amount validation, optional broadcaster subscriptions and health reporting, runtime campaign/donation envelopes, native event/currency/minimum-amount action filters, and `channel:read:charity` OAuth consent. Added focused EventSub/router/catalogue tests (not executed).

## 2026-12-27 — Native Twitch Goals EventSub integration
- Added begin/progress/end EventSub normalization with validated goal identity, amounts and timestamps; wired optional broadcaster subscriptions, runtime `Goal` envelopes, native lifecycle/type/progress filters and `channel:read:goals` consent. Added focused EventSub/router/catalogue tests (not executed).

## 2026-12-27 — Native Twitch Predictions EventSub integration
- Added begin/progress/lock/end EventSub normalization with validated outcomes, point/user totals, timestamps and winning outcome; wired optional broadcaster subscriptions, runtime `Prediction` envelopes, native lifecycle/outcome filters and `channel:read:predictions` consent. Added focused EventSub/router/catalogue tests (not executed).

## 2026-12-27 — Native Twitch Polls EventSub integration
- Added begin/progress/end EventSub normalization with validated poll choices, vote counts, voting configuration and end-state winner metadata; wired optional broadcaster subscriptions, runtime `Poll` envelopes, native action filters and `channel:read:polls` consent. Added focused EventSub/router/catalogue tests (not executed).

## 2026-12-27 — Native Twitch Hype Train events
- Completed EventSub begin/progress/end normalization, optional subscription reconciliation and health reporting, runtime `HypeTrain` envelopes, native action trigger filters, optional `channel:read:hype_train` OAuth consent and catalogue exposure. Added focused EventSub, router and catalogue tests; tests not executed.

## 2026-12-27 — Native Twitch cheer events
- Added `channel.cheer` EventSub v1 subscription and notification normalization, including bounded bit counts, timestamp/broadcaster validation, and anonymous identity handling. Wired broadcaster subscription activation and aggregate health, mapped runtime `Cheer` events, and added native action filters for bit ranges/message text. Added normalization regression coverage; tests not executed. Requires optional Twitch `bits:read` consent.

## 2026-12-27 — AutoMod EventSub runtime activation
- Wired moderator-authorized hold/update subscriptions into broadcaster optional-subscription reconciliation using the connected bot/moderator identity; included the family in aggregate subscription health and revocation recovery.
- Mapped normalized hold/decision notifications into native runtime envelopes and dispatched them through the guarded native action event path.
- Added provider-adapter mapping tests; tests not executed.

## 2026-12-27 — Native Twitch AutoMod message EventSub
- Added moderator-scoped AutoMod held-message and decision subscriptions (v2), strict notification normalization for hold/approve/deny events, notification dispatch, and revocation classification. Added focused contract tests; not executed. Runtime subscription activation still needs wiring to the active moderator identity.

## 2026-12-27 — Native Twitch AutoMod held-message decisions
- Added `twitch.moderation.automod_message.manage` for ALLOW/DENY with the dedicated moderator scope, HTTP 204 confirmation, explicit ambiguous-outcome handling, active identity checks, and runtime safety/emergency-stop interlocks. Focused transport tests added, not executed.

## 2026-12-27 — Native Twitch AutoMod settings
- Added twitch.moderation.automod_settings.set with moderator-scoped Helix updates, preset/custom-level validation, strict response verification, active broadcaster/moderator checks, and runtime safety/emergency-stop interlocks. AutoMod scope is requested optionally; focused transport/action tests added, not executed.

## 2026-12-27 — Native Twitch blocked terms
- Added guarded add/remove blocked-term actions backed by moderator-authorized Helix operations, strict creation/removal acknowledgement handling, active broadcaster/moderator checks, runtime safety and emergency-stop interlocks. Focused tests added; not executed.

## 2026-12-27 — Native Twitch Shield Mode
- Added a guarded `twitch.shield_mode.set` action and moderator-authorized Helix Shield Mode activation/deactivation with strict response-state verification, active broadcaster/moderator checks, safety/emergency-stop interlocks and ambiguous-outcome retry suppression. Focused tests pending.

- ## 2026-12-27 — Native Twitch non-moderator chat delay
- Added moderator-scoped Helix non-moderator chat delay (2/4/6 seconds) with guarded native action registration, active-channel/moderator identity and safety checks through the existing runtime path. Added focused transport/action regression coverage (not executed).

- ## 2026-12-27 — Native Twitch emote-only and unique-chat modes
- Added moderator-scoped Helix emote-only and unique-chat settings using the existing chat-settings transport, generic guarded action executor and runtime identity/safety controls. Added focused transport and action regression coverage (not executed).

## 2026-12-27 — Native Twitch follower/subscriber chat modes
- Added moderator-scoped Helix follower-only and subscriber-only settings, including optional follower duration, adapter/action registration and runtime identity/safety/emergency-stop checks. Added focused transport, action and runtime regression tests (not executed).

## 2026-12-27 — Native Twitch slow mode control
- Added moderator-scoped Helix chat-settings updates for enabling/disabling slow mode, optional OAuth consent scope, native adapter/action registration and runtime identity/safety/emergency-stop guards. Added focused transport, action, runtime and OAuth regression tests (not executed).

## 2026-12-27 — Twitch announcement action/runtime regression coverage
- Added focused action tests for template interpolation, color validation, cancellation and safety rechecks, plus runtime tests for active broadcaster/moderator identity and final safety enforcement. Tests added, not executed.

## 2026-12-27 — Native Twitch chat announcements
- Added moderator-authorized Helix announcements with validated message/color, optional OAuth consent scope, native adapter exposure and guarded action registration. Runtime dispatch checks active channel/moderator identity and safety/emergency-stop interlocks; ambiguous outcomes suppress automatic retries. Focused transport tests added (not executed).

## 2026-12-27 — Twitch chat deletion action/runtime regression coverage
- Added focused action-executor tests for validated message IDs, cancellation, verified broadcaster/moderator context, safety rechecks and structured success results. Added runtime wiring tests for active channel, moderator identity and safety interlocks. Tests added, not executed.

## 2026-12-27 — Guarded Twitch chat-message deletion action
- Registered `twitch.chat.message.delete` with explicit message ID configuration, execution cancellation/deadline checks, active broadcaster and moderator identity verification, and the final runtime safety/emergency-stop interlock. Dispatches only through the native adapter's moderator-authorized Helix transport.

## 2026-12-27 — Native Twitch chat-message deletion transport
- Added moderator-token Helix deletion for explicit message IDs, requiring the optional moderator:manage:chat_messages scope and a confirmed HTTP 204 response. Ambiguous outcomes are marked unknown to suppress unsafe retries; exposed on the native provider adapter and requested during moderator OAuth consent without becoming mandatory for existing sessions. Added focused transport and OAuth coverage (not executed).

## 2026-12-27 — Native Twitch shoutout OAuth consent
- Added `moderator:manage:shoutouts` to the moderator OAuth authorization request without making it a mandatory scope for existing moderation sessions. Shoutout dispatch still independently verifies that the connected token actually has the scope; added a focused OAuth regression test (not executed).

## 2026-12-27 — Native Twitch shoutout runtime wiring
- Connected the guarded shoutout action to the application-owned action service. Runtime dispatch now verifies the active adapter, broadcaster identity, dedicated moderator identity, and final safety interlock before delegating to Helix; added focused wiring regression coverage.

## 2026-12-27 — Twitch shoutout Helix transport
- Added a dedicated moderator-token Helix shoutout operation requiring `moderator:manage:shoutouts`, explicit target validation and a confirmed HTTP 204 acknowledgement. Ambiguous transport/server outcomes are marked unknown to prevent duplicate automatic sends; exposed through the native Twitch provider adapter.

## 2026-12-27 — Native Twitch shoutout action
- Added a guarded `twitch.shoutout.create` action executor with explicit broadcaster/moderator/target identities, cancellation/deadline/authorization rechecks at the provider boundary, and ambiguous-outcome handling that prevents unsafe automatic retries. Provider transport remains injected by the application runtime.

## 2026-12-27 — EventSub reconnect old-socket generation fence
- Captured the old session owner when replacement welcome begins and pass that identity into best-effort old-socket frame handling. Retired old sockets can no longer admit notifications after replacement generation takes ownership. Added deterministic handoff regression; tests not executed.

## 2026-12-27 — EventSub notification admission generation fence
- Serialize the final notification admission boundary with session replacement so retired socket readers cannot mutate deduplication state, counters, callbacks or persisted history after handoff. Added a deterministic stale-generation regression; tests not executed.

## 2026-12-27 — EventSub notification admission generation fence
- Serialize the final notification admission boundary with session replacement so retired socket readers cannot mutate deduplication state, counters, callbacks or persisted history after handoff. Added a deterministic stale-generation regression; tests not executed.

## 2026-12-27 — Native Twitch AutoMod action triggers
- Exposed first-class AutoMod held-message and decision triggers in the saved-action schema and native trigger catalogue. The runtime router now matches hold/update events with typed category, level and decision filters plus optional held-message text matching; rejects cross-provider events. Focused router/catalogue tests added, not executed.


## 2026-12-27 — AutoMod dashboard event guidance
- Added explicit dashboard descriptions and safe reaction guidance for Twitch AutoMod hold and moderator decision events. Guidance treats held message text as untrusted and prevents public repetition; decision reactions remain neutral and use only the supplied outcome.

## 2026-12-27 — AutoMod dashboard guidance regression coverage
- Added executable Node.js tests for hold and moderator-decision descriptions/reaction guidance, asserting untrusted held-content handling, no public quoting, and neutral decision language. Tests added; execution pending.

## 2026-12-27 — AutoMod event-to-action pipeline regression
- Added a focused pipeline regression covering normalized EventSub hold/update envelopes through native action trigger routing, including decision filtering and held-message context preservation for action templates. Tests added; execution pending.


## 2026-12-27 — Twitch schedule Action integration coverage
- Added focused native Action executor tests proving cursor interpolation/forwarding, configured output variables and global cursor publication, plus fail-closed safety behavior. Tests added, not executed.


## 2026-12-27 — Twitch schedule Action configuration validation
- Added strict persisted-config validation for optional numeric broadcaster ID, opaque pagination cursor and output-variable prefix; rejects unsupported fields and malformed cursor values. Added focused definition validation coverage; tests added, not executed.


## 2026-12-27 — Twitch schedule runtime pagination coverage
- Added runtime regression coverage for active broadcaster OAuth identity, required schedule-read scope, access-token use and forwarding opaque page cursors to Helix. Tests added, not executed.

## 2026-12-27 — Twitch channel tag mutation transport
- Added broadcaster-authorized Helix channel tag replacement with strict list, uniqueness and per-tag bounds; confirmed 204 handling and explicit ambiguous-outcome classification to prevent blind retries. Focused transport validation and failure tests added; not executed. Native Action/runtime/dashboard exposure remains next.

## 2026-12-27 — Native Twitch channel tag Action/runtime
- Exposed tag replacement through the connected broadcaster runtime with exact identity and `channel:manage:broadcast` checks; added guarded Action execution, strict persisted-config validation, and a dashboard editor. Transport tests added; Action/runtime regression coverage and execution remain pending.

## 2026-12-27 — Twitch channel tag regression coverage
- Added persisted Action configuration tests, guarded Action executor tests (including denied safety and ambiguous mutation outcomes), and runtime identity/scope tests for tag replacement. Tests added but not executed.


## 2026-12-27 — Twitch moderator, VIP and Shield Mode trigger parity
- Corrected six native EventSub envelope mappings to emit the exact typed Action triggers (`.add`, `.remove`, `.begin`, `.end`) expected by the trigger catalogue. Existing runtime dispatch matrix covers all six cases; tests not executed.


## 2026-12-27 — Native Twitch cheer Action dispatch
- Connected the adapter's normalized `Cheer` envelope to the existing `channel.cheer` native trigger and added it to the runtime dispatch matrix. Tests not executed.


## 2026-12-27 — Preserve actor identity in native Twitch lifecycle dispatch
- Generic native EventSub-to-Action dispatch now extracts actor IDs from common flat and nested Twitch adapter envelopes, enabling the router's shared actor filter across moderator, VIP, suspicious-user and related events. Runtime matrix asserts actor identity for flat user-ID envelopes; tests not executed.

## 2026-12-27 — Broaden native Twitch actor identity normalization
- Extended generic EventSub Action dispatch to preserve moderator/requester IDs and identity objects used by moderation and shared-broadcast envelopes; expanded the runtime matrix assertion to cover moderator identity. Tests added, not executed.

## 2026-12-27 — Correct Twitch chat-clear and message-delete trigger names
- Fixed native EventSub suffix composition so cleared-user messages, full chat clear, and deleted-message envelopes emit the exact existing Action trigger identifiers instead of malformed doubled suffixes. Existing runtime dispatch matrix covers all three cases; tests not executed.

## 2026-12-27 — Verify nested moderator identity from real EventSub envelope shape
- Adjusted the native lifecycle dispatch matrix to model Shield Mode's nested moderator object rather than a synthetic flat ID, asserting the generic Action event carries the actual moderator actor. Test added, not executed.

## 2026-12-27 — Broaden native Twitch actor identity aliases
- Extended generic EventSub Action dispatch to recognize additional Twitch adapter identity aliases (target/banned user, requestor, and nested target/gifter/subscriber identities) while retaining the existing trusted envelope boundary. Tests not executed.

## 2026-12-27 — Correct Twitch lifecycle actor regression fixtures
- Fixed the native EventSub dispatch matrix to populate scalar actor-ID fields with realistic IDs instead of empty arrays, and model both Shield Mode edges with nested moderator identities. This makes actor assertions meaningful against adapter-shaped payloads. Tests not executed.

## 2026-12-27 — Preserve moderator identity as actor on moderation decisions
- Native Twitch warning and unban-request resolution dispatch now prefer the moderator identity over the affected user when deriving the shared Action actor_id. Expanded the runtime dispatch fixture to assert the warning actor/target distinction. Tests not executed.


## 2026-12-27 — Preserve moderator actor on native ban/unban Actions
- Corrected dedicated Twitch Ban/Unban dispatch to identify the moderator as the event actor while retaining the affected user in `user_id`. Added a focused runtime regression for both event types. Tests added, not executed.

## 2026-12-27 — Cover moderator actor semantics across Twitch moderation decisions
- Extended native lifecycle dispatch regression fixtures to distinguish the moderator from the affected user for warning send/acknowledgement and unban-request resolution. Tests added, not executed.

## 2026-12-27 — Preserve moderator actor on suspicious-user status updates
- Native `SuspiciousUserUpdate` Action dispatch now prefers `moderator_user_id` over the affected suspicious user's `user_id`, matching the moderator-initiated status-change semantics while keeping the target in event data. Expanded the runtime dispatch matrix regression. Tests added, not executed.


## 2026-12-27 — Native Twitch ad-break Action dispatch regression
- Added focused runtime coverage for the dedicated AdBreakStarting-to-channel.ad_break.begin path, including requester actor identity, broadcaster scope, delivery ID and metadata stripping. Test added; execution pending.


## 2026-12-27 — Native Twitch chat-notification actor regression
- Extended the adapter-shaped runtime dispatch matrix with a real nested `chatter` identity for `ChatNotification`, asserting the native Action receives that chatter as `actor_id`. Test added; execution pending.


## 2026-12-27 — Assert native stream lifecycle Action dispatch
- Strengthened the native StreamOnline/StreamOffline runtime regression to assert both normalized lifecycle Actions are dispatched with the broadcaster channel identity and online stream payload, in addition to checking authoritative live-state transitions. Test added; execution pending.


## 2026-12-27 — Preserve nested moderator/requester identity aliases
- Expanded native EventSub actor extraction to recognize nested moderator-user, requestor-user, requester-user and actor identity objects. Added a regression proving suspicious-user status updates retain the moderator as actor while preserving the affected user separately. Test added; execution pending.


## 2026-12-27 — Validate complete Twitch role-event participant identity
- Native VIP and moderator add/remove events now reject missing or blank participant login/display-name fields instead of dispatching partially identified actors; added positive and negative adapter mapping regressions. Tests added, not executed.

- Follow-up: VIP/moderator role events now also require complete broadcaster login/display-name identity before producing runtime payloads; added missing-broadcaster regression coverage.

- Follow-up: Shield Mode begin/end mapping now requires complete broadcaster and moderator identities, preventing partially populated native actor payloads; added four malformed-identity regressions.


## 2026-12-27 — Validate native Twitch unban-request identities
- Unban-request create events now require complete broadcaster and requester identity; resolution events additionally require complete moderator identity and an approved/denied status. Added positive and malformed-payload adapter regressions. Tests added, not executed.


## 2026-12-27 — Validate native Twitch suspicious-user payloads
- Runtime mapping now enforces complete broadcaster/affected-user identity, moderator identity for status updates, allowed low-trust statuses, and message identity for suspicious-user messages. Added focused positive and malformed-payload regressions. Tests added, not executed.


## 2026-12-27 — Harden Twitch EventSub subscription type parsing
- Charity campaign, Creator Goal and Prediction notification normalizers now reject non-string subscription types before set membership, returning the protocol error consistently instead of leaking Python `TypeError`. Added malformed-type charity regression coverage. Tests added, not executed.


## 2026-12-27 — Harden remaining Twitch EventSub type dispatch
- Added string-type guards before set/dictionary membership across AutoMod, moderation, Shared Chat, role, warning, unban-request, suspicious-user, Shield Mode and Shoutout notification normalizers. Malformed subscription types now fail as `TwitchEventSubError` rather than leaking `TypeError`. Added Shared Chat malformed-type regression coverage. Tests added, not executed.


## 2026-12-27 — Harden Twitch moderation status parsing
- Unban-request resolution and suspicious-user notifications now validate status values as strings before enum membership checks, preventing malformed JSON arrays/objects from leaking `TypeError`. Added focused malformed-status regression tests. Tests added, not executed.


## 2026-12-27 — Harden Twitch EventSub subscription builders
- AutoMod, Ban/Unban and chat-message moderation subscription builders now reject non-string event types with their documented `ValueError` rather than leaking `TypeError` from dictionary/set membership. Added a malformed-input builder regression test. Tests added, not executed.


## 2026-12-27 — Harden Twitch Prediction outcome validation
- Prediction outcome colors are now type-checked before enum membership, ensuring malformed array/object payloads produce `TwitchEventSubError` instead of leaking `TypeError`. Added a focused malformed-color regression test. Tests added, not executed.


## 2026-12-27 — Harden Twitch AutoMod decision status
- AutoMod decision status is now type-checked before enum membership, containing malformed JSON arrays/objects as `TwitchEventSubError`. Added a focused regression test. Tests added, not executed.


## 2026-12-27 — Validate Twitch charity campaign URLs
- Charity campaign logo and website fields now accept null or bounded HTTPS URLs only, rejecting malformed types, credentials, fragments and non-default ports before native events reach runtime consumers. Added focused malformed-URL regressions; tests added, not executed.


## 2026-12-27 — Enforce Twitch charity amount consistency
- Charity campaign progress/stop events now reject current and target amounts that disagree on currency or decimal precision, preventing downstream totals from being compared or displayed using incompatible units. Added focused regression coverage; tests added, not executed.


## 2026-12-27 — Validate Twitch subscription duration values
- Native subscription EventSub normalization now rejects a zero-month duration while retaining valid positive durations; added focused regression coverage. Tests added, not executed.


## 2026-12-27 — Enforce anonymous Twitch Cheer identity consistency
- Anonymous Cheer EventSub notifications now reject any supplied user ID, login or display name rather than silently discarding partial identity data. Added focused malformed-envelope regressions; tests added, not executed.


## 2026-12-27 — Enforce Twitch Hype Train progress bounds
- Hype Train progress notifications now reject progress values above the current level goal, with a boundary regression test. Tests added, not executed.


## 2026-12-27 — Validate Twitch poll voting configuration consistency
- Poll EventSub normalization now requires enabled voting methods to have a positive amount per vote and disabled methods to have zero. Added focused regression coverage. Tests added, not executed.


## 2026-12-27 — Enforce Twitch poll vote count consistency
- Poll choice paid-vote subtotals (Bits plus Channel Points) may no longer exceed total votes. Added an over-count and valid-boundary regression. Tests added, not executed.


## 2026-12-27 — Validate Twitch prediction outcome totals
- Prediction outcomes now reject channel-point totals below their bettor count, reflecting the minimum one-point wager per participant. Added malformed and boundary regression coverage. Tests added, not executed.


## 2026-12-27 — Repair prediction EventSub regression test structure
- Restored the prediction test fixture and separated malformed-color and point-total tests into valid independent methods. This fixes a test-module syntax/indentation defect introduced during the preceding change. Tests not executed.


## 2026-12-27 — Harden Twitch goal description text
- Goal descriptions now use the shared bounded, control-character-safe text validator while retaining support for empty descriptions. Added control-character rejection and empty-value boundary coverage. Tests added, not executed.


## 2026-12-27 — Enforce Twitch EventSub lifecycle timestamp ordering
- Goal end times must not precede their start; prediction lock deadlines must follow start, lock notifications must not predate the deadline, and end times must follow locking. Added regression coverage for reversed lifecycle timestamps. Tests added, not executed.


## 2026-12-27 — Enforce Twitch poll lifecycle timestamp ordering
- Poll end deadlines and end notifications must not predate poll start; added regression coverage including an early-but-valid poll closure. Tests added, not executed.


## 2026-12-27 — Validate Twitch charity campaign lifecycle ordering
- Charity campaign stop notifications now reject stop timestamps earlier than campaign start and retain normalized start/stop timestamps; added regression coverage. Tests added, not executed.


## 2026-12-27 — Enforce Twitch Hype Train lifecycle timestamp ordering
- Optional Hype Train expiry and end timestamps must not predate the train start; added regression coverage. Tests added, not executed.


## 2026-12-27 — Enforce anonymous Twitch gifted-sub identity consistency
- Anonymous gifted-sub notifications now require all gifter identity fields to be absent/null; named gifter IDs are validated as Twitch user IDs. Added partial-identity regression cases. Tests added, not executed.


## 2026-12-27 — Validate Twitch reward redemption lifecycle ordering
- Reward status-update timestamps may no longer predate the original redemption timestamp; added reversed-order and equal-boundary regression coverage. Tests added, not executed.


## 2026-12-27 — Enforce complete Twitch subscription gifter identity
- Optional gifter identity is now treated as an all-or-nothing tuple; supplied gifter IDs, logins and display names must all be valid. Added incomplete-tuple and malformed-ID regression coverage. Tests added, not executed.


## 2026-12-27 — Bind Twitch gifter tenure to gifter identity
- A positive gifter subscription-tenure flag now requires the complete validated gifter identity tuple, preventing ambiguous tenure metadata. Added positive and incomplete-identity regression coverage. Tests added, not executed.


## 2026-12-27 — Enforce positive Twitch custom reward cost
- Reward redemption normalization now rejects zero-cost and negative-cost reward definitions while retaining the documented positive integer range. Added boundary and malformed numeric regression coverage. Tests added, not executed.


## 2026-12-27 — Tighten Twitch redemption update lifecycle
- Redemption update notifications now require a terminal status (fulfilled or canceled); unfulfilled/unknown states remain valid only for creation notifications. Added regression coverage. Tests added, not executed.


## 2026-12-27 — Validate Twitch cumulative gifted-sub totals
- Gifted-sub notifications now reject a cumulative gift total lower than the number of gifts in the current event, while preserving valid equal and higher totals. Added regression coverage. Tests added, not executed.


## 2026-12-27 — Validate Twitch subscription streak totals
- Subscription message notifications now reject a streak-month count greater than the subscriber's cumulative months; absent streak values remain supported. Added valid-boundary and inconsistent-total regression coverage. Tests added, not executed.


## 2026-12-27 — Enforce strict RFC3339 EventSub timestamp syntax
- Tightened the shared timestamp boundary to reject ISO-8601 extensions accepted by Python but not valid EventSub RFC3339 forms (compact dates, omitted seconds, space separators, and offsets with seconds). Added accepted/rejected shape regression cases. Tests added, not executed.


## 2026-12-27 — Add Twitch EventSub reconnect URL security regressions
- Added focused coverage for the reconnect URL allowlist: only Twitch's secure EventSub WebSocket endpoint is accepted, with the expected reconnect query permitted and hostile hosts, credentials, ports, paths, fragments, malformed ports, backslash authorities, non-string and oversized values rejected. Existing validator retained. Tests added, not executed.

 
## 2026-12-27 — Enforce Twitch provider isolation for native Action triggers
- Twitch EventSub-specific Action trigger types now fail closed when presented with normalized events from another provider, while provider-neutral chat and custom triggers remain unchanged. Added focused cross-provider routing regressions. Tests added, not executed.

 
## 2026-12-27 — Repair Shield Mode moderator trigger filters
- Corrected the Shield Mode trigger's accepted configuration keys to match its existing moderator identity matching contract. The previously advertised moderator ID/login filters were rejected before matching; focused regression coverage now exercises matching and mismatch behavior. Tests added, not executed.


## 2026-12-27 — Enforce unique Twitch poll and charity trigger event filters
- Poll and charity Action trigger filters now use the shared strict enum-list validator, rejecting duplicate and malformed event-type selections consistently with other native Twitch triggers. Added focused regression tests; tests not executed.


## 2026-12-27 — Add follower identity filters to native Twitch Follow Actions
- Native Follow trigger configuration now supports exact follower user ID and login filters, with fail-closed validation and matching against normalized EventSub identity. Added match, mismatch, and malformed-filter regressions; tests not executed.


## 2026-12-27 — Add participant identity filters to native Twitch Subscription Actions
- Subscription Actions now accept exact participant user ID and login filters. Matching requires Twitch provider identity and rejects malformed or absent identity data, including anonymous events. Added focused regression coverage; tests not executed.


## 2026-12-27 — Add source-login filtering to native Twitch Raid Actions
- Raid Actions now support exact source broadcaster login matching alongside the existing source ID and viewer-count filters. Missing or malformed source-login values fail closed; focused regressions added, tests not executed.


## 2026-12-27 — Add host and participant identity filters to Shared Chat Actions
- Shared Chat Actions now filter by host broadcaster login and by the presence of a specific broadcaster participant ID/login. Identity filters validate strictly and fail closed when participant data is absent or mismatched. Focused regression tests added; tests not executed.


## 2026-12-27 — Add broadcaster-login filters to native Twitch Shoutout Actions
- Shoutout Actions now support exact source and target broadcaster login matching alongside existing broadcaster ID filters. Login values are bounded and control-character-safe; absent or mismatched event identities fail closed. Added create/receive and malformed-filter regressions; tests added, not executed.


## 2026-12-27 — Add moderator identity filters to native Twitch Shoutout Actions
- Shoutout create Actions can now match the initiating moderator by exact user ID and login. Filters are bounded, control-character-safe, and fail closed for absent or mismatched identities; receive events cannot satisfy moderator filters. Added focused regression coverage; tests added, not executed.


## 2026-12-27 — Add donor identity filters to native Twitch Charity Actions
- Charity donation Actions now support exact donor user ID and login filters. Identity filters only match donation events and fail closed for malformed, missing, or mismatched values. Added focused donor-match, mismatch, malformed-input, and non-donation regressions; tests added, not executed.


## 2026-12-27 — Harden native Twitch Poll and Prediction event-type filters
- Poll and Prediction Actions now use the shared strict unique-string option validator, rejecting malformed, duplicate, unsupported, oversized, and non-list event-type selections consistently with other Twitch lifecycle triggers. Added focused validation regressions; tests added, not executed.


## 2026-12-27 — Validate Twitch Prediction winning-outcome Action filters
- Prediction Actions now validate configured winning outcome IDs as non-empty, bounded, control-character-safe strings and require an authoritative string outcome ID on end events. Malformed filters and non-end events fail closed. Added focused regression tests; tests added, not executed.


## 2026-12-27 — Add per-choice filters to native Twitch Poll Actions
- Poll Actions can now match a specific choice ID, a case-insensitive title fragment, and a minimum vote count on the same choice. Filters validate bounded text and non-negative integer thresholds, and fail closed when choice data is absent or malformed. Added focused regression coverage; tests added, not executed.


## 2026-12-27 — Add per-outcome filters to native Twitch Prediction Actions
- Prediction Actions can now match outcome ID/title and require minimum points/users on that same outcome. Added bounded text and non-negative integer validation plus regression coverage for split-outcome mismatches and malformed filters. Tests added, not executed.


## 2026-12-27 — Add contribution-aware Twitch Hype Train Actions
- Hype Train Actions can now match a top contributor by user ID, contribution kind, and minimum contribution total. All configured conditions must match one contribution; malformed filters or absent contribution data fail closed. Added focused regression tests; tests added, not executed.

## 2026-12-27 — Enable configured Twitch ad-break Action filters
- Corrected the native Action trigger configuration allowlist so the already-implemented ad-break duration bounds and automatic/manual selector can reach their matching logic. Existing focused tests cover matching, mismatches and malformed ranges; tests remain unexecuted.

## 2026-12-27 — Expose native Twitch chat announcements as a validated action
- Registered the existing guarded announcement executor in the action-definition allowlist and added strict message/color schema validation. Added focused definition regressions; tests not executed.

## 2026-12-27 — Add explicitly confirmed native Twitch Clear Chat action
- Added a destructive `twitch.chat.clear` action requiring `confirm: true`, dedicated moderator OAuth with `moderator:manage:chat_messages`, active-channel identity matching, and final runtime/emergency-stop safety checks. Helix timeout/server ambiguity is reported as unknown and never automatically retried; rate limits are not automatically retried because a later clear could remove new messages. Added focused transport and definition tests; not executed.

## 2026-12-27 — Implement Twitch pinned-message mutation transport
- Added dedicated Helix pin, update-duration and unpin transport methods with the moderator chat-message management scope, strict 30–1800 second duration bounds, bounded message IDs, response cleanup, and unknown outcomes for ambiguous transport/server failures. Added focused transport tests; not executed.

## 2026-12-27 — Wire native Twitch pinned-message mutation Actions
- Exposed pin, duration-update and unpin as dedicated native actions with bounded message IDs/durations, active broadcaster and moderator checks, the dedicated management scope, final safety interlock and structured success results. Added definition regressions; tests not executed.

## 2026-12-27 — Add native Twitch Get Pinned Chat Message
- Added Helix GET /helix/chat/pins using moderator:read:chat_messages or moderator:manage:chat_messages, bounded response parsing, validated sender/pinner/message-fragment metadata and an explicit no-pin result. Exposed twitch.chat.pin.get through the native adapter/runtime and structured Action result. Added focused transport and definition tests; not executed.
- Added configurable execution-variable prefixes for pinned-message reads and mutations, plus dashboard editors and palette entries for get/pin/update/unpin. Added editor contract coverage; not executed.


## 2026-12-27 — Expose native Twitch custom reward discovery in runtime
- Added a headless runtime boundary for custom reward discovery, requiring the active broadcaster session, matching broadcaster OAuth identity, and either redemption-read or redemption-management scope. Supports the manageable-only filter and rechecks session identity before the Helix call. Added focused scope, identity, filter and input regression coverage. Tests added, not executed.


## 2026-12-27 — Native Twitch reward and redemption mutations
- Added Helix custom reward editing and single-redemption fulfil/cancel operations. Both validate identities, fields and statuses, require a single PATCH acknowledgement, map missing authorization/rate limits, and classify transport/5xx/unreadable acknowledgements as unknown outcomes to prevent blind retries. Added focused transport and validation tests. Not executed.


## 2026-12-27 — Expose Twitch reward management in runtime
- Added runtime operations for updating custom reward settings and fulfilling/canceling an individual redemption. Both require the currently active broadcaster identity and channel:manage:redemptions; session identity is rechecked immediately before the Helix mutation. Added focused runtime authorization tests. Combined Helix/runtime tests have not been executed.


## 2026-12-27 — Expose Twitch Channel Points reward management as Native Actions
- Registered native actions to list custom rewards (including manageable-only filtering), edit reward settings, and fulfil/cancel individual redemptions. Added strict action-definition configuration validation and runtime callback wiring; mutation outcomes preserve the no-blind-retry unknown state. Focused tests not yet added or executed.


## 2026-12-27 — Native Channel Points reward creation Action
- Wired Helix reward creation through broadcaster OAuth/session validation and the guarded Native Action executor. Added strict definition validation, output variables, ambiguous-outcome reporting, and dashboard editor/palette support. Focused tests not yet executed.

## 2026-12-27 — Channel Points Actions in dashboard
- Added the three native Channel Points actions to the workflow palette, contextual help and dedicated editors. Reward edits accept a JSON object and validate its shape before save; redemption status is constrained to Fulfilled/Canceled.


## 2026-12-27 — Clear stale Channel Points reward-update outcome state
- A confirmed reward update now explicitly clears a prior `twitchCustomRewardOutcomeUnknown` flag, preventing stale uncertainty from leaking into later Action steps after a successful retry/verification. Extended the focused executor regression; tests not executed.


## 2026-12-27 — Clear stale Channel Points redemption-update outcome state
- A confirmed fulfil/cancel now clears a prior `twitchRedemptionOutcomeUnknown` flag, matching reward updates and preventing stale uncertainty after a later confirmed result. Added a focused executor regression; tests not executed.


## 2026-12-27 — Complete validated Twitch chat-command filter contract
- Aligned persisted Action validation with the dashboard/router's existing alias, viewer-role and argument-filter features; definitions now accept and strictly validate those fields instead of rejecting them on save. Added exact Twitch viewer ID/login/display-name command filters in the router and dashboard, with focused validation and match/mismatch regressions. Tests not executed.


## 2026-12-27 — Complete persisted Twitch redemption redeemer filters
- Aligned Native Action definition validation with the existing redemption router and dashboard: exact redeemer Twitch user ID, login and display-name filters now survive save/load validation. Twitch user IDs are constrained to ASCII decimal IDs; login/display-name values remain bounded. Added focused valid/invalid definition regressions. Tests added, not executed.


## 2026-12-27 — Expand Twitch redemption text matching
- Added case-insensitive equals, starts-with and ends-with filters for redemption user input alongside contains. Persisted definition validation, router allowlists/matching, and dashboard editor/serialization now share the expanded filter contract. Added focused matching and validation regressions. Tests added, not executed.


## 2026-12-27 — Repair Twitch chat-command dashboard serialization
- Command triggers now persist either the alias list or the singular command token, never both (matching strict definition validation). Restored serialization of exact viewer ID/login/display-name command filters so dashboard saves retain the router-supported identity conditions. Tests not executed.


## 2026-12-27 — Expose Twitch command viewer identity filters in editor
- Added the exact Twitch user ID, login and display-name fields to the native chat-command trigger editor, completing the dashboard path from filter entry through serialization and router matching. Tests not executed.


## 2026-12-27 — Fix Twitch redemption-update preview fixture
- Redemption-update trigger previews now default to a valid terminal `fulfilled` status instead of the creation-only `unfulfilled` status. Explicitly configured statuses remain unchanged. Tests not executed.


## 2026-12-27 — Make Twitch chat trigger previews filter-aware
- Chat-message previews now include configured identity, role, first-message and bits conditions, and use configured text matchers. Chat-command previews select the configured alias/token and include identity, roles and a representative argument payload. Tests not executed.


## 2026-12-27 — Align Twitch subscription, raid and redemption previews
- Subscription previews preserve an explicitly configured gifted/non-gifted filter and use the configured actor ID and tier. Raid previews now choose a representative viewer count compatible with either configured bound. Redemption previews select sample cost and input values from configured filters so the preview exercises the intended conditions.
- Tests not executed.


## 2026-12-27 — Expand native Twitch trigger preview coverage
- Added synthetic preview event mappings and representative payloads for cheers, Hype Train, polls, predictions, goals, charity campaigns, channel updates, stream markers, shoutouts, shared chat, bans and unbans. These previously surfaced as unsupported preview types despite being part of the native trigger catalog. Synthetic payloads remain editable before matching and never execute actions.
- Tests not executed.


## 2026-12-27 — Repair native Twitch trigger preview fixtures
- Expanded synthetic Hype Train, poll, prediction, stream-marker, shoutout, shared-chat and moderation payloads so match previews include the normalized identity, lifecycle and participant fields expected by the native event contracts. Poll choices and prediction outcomes now contain representative per-option data; shared chat is no longer previewed with an invalid empty participant list. Tests not executed.


## 2026-12-27 — Complete Twitch goal, charity and channel-update preview contracts
- Added required goal identity/start timestamp, charity campaign identity and nested target-currency amount, plus the complete channel-update broadcaster/category/label shape. Synthetic match previews now reflect the normalized event payloads rather than abbreviated placeholders. Tests not executed.


## 2026-12-27 — Cheer trigger preview filter parity
- Cheer synthetic events now include a representative message and honor the configured `message_contains` filter, matching the normalized EventSub payload and allowing meaningful preview matches. Tests not executed.


## 2026-12-27 — Add preview mappings for native Twitch chat and moderation triggers
- Added synthetic EventSub preview mappings for chat notifications, message moderation, chat settings, moderator/VIP roles, Shield Mode, suspicious users, unban requests, warnings, chat clear/delete, and AutoMod hold/update events. Preview fixtures remain editable and match-only; they never execute Actions. Tests not executed.


## 2026-12-27 — Align Twitch chat moderation preview identity contracts
- Corrected the chat message moderation preview to represent the authenticated bot identity required by the EventSub normalizer, and supplied the required message fragments array. Removed unrelated actor/moderator identity fields from the chat notification fixture so its payload mirrors the normalized event shape. Tests not executed.


## 2026-12-27 — Complete suspicious-user message preview payload
- Added the required message identity/text and classification list to suspicious-user message previews, plus the optional ban-evasion evaluation field. The fixture now matches the normalizer's message-event contract rather than using an unrelated reason field. Tests not executed.


## 2026-12-27 — Repair Twitch chat settings, deletion and AutoMod preview contracts
- Corrected chat-settings duration field names and disabled-mode null values. Chat message deletion now uses the normalizer's target-user identity fields and no unsupported nested message. AutoMod hold previews now include the required moderation level and category. Tests not executed.

## 2026-12-27 — Match Twitch role and appeal preview fixtures to normalized payloads
- Moderator/VIP previews now contain only the broadcaster and affected-user identities required by their EventSub normalizers; Shield Mode previews use only broadcaster/moderator identities; unban-request creation previews use the exact request and participant fields. This removes misleading synthetic fields and makes fixture contracts easier to validate. Tests not executed.

## 2026-12-27 — Expose native Twitch chat moderation actions in the dashboard
- Added dedicated editor entries for clearing chat and sending colored chat announcements. Chat clearing requires an explicit confirmation checkbox and persists the exact `confirm` flag validated by the action-definition layer; announcements expose message and supported color options. Existing runtime safety checks and OAuth scopes remain authoritative. Tests not executed.


## 2026-12-27 — Complete dashboard palette for native Twitch channel controls
- Added the existing native channel-tag and broadcast-language setters, raid cancellation, and poll/prediction lifecycle Actions to the workflow palette. Their existing dedicated editors, persisted-definition validation and runtime executors are reused; no new permission or execution path was introduced. Tests not executed.


## 2026-12-27 — Finish Twitch channel read-action palette
- Exposed Twitch creator-goal and stream-schedule read Actions in the workflow palette. Both already have dedicated dashboard editors, persisted-definition allowlisting and native runtime executors. Tests not executed.


## 2026-12-27 — Add Twitch shoutout Action workflow support
- Added a dedicated shoutout target-ID editor and help text, exposed it in the Actions palette, and added strict persisted validation for a numeric Twitch user ID with no unsupported fields. The existing native shoutout executor and runtime authorization/cooldown protections are reused. Focused validation test added; tests not executed.


## 2026-12-27 — Add runtime coverage for Twitch blocked-term and AutoMod Actions
- Added focused service-level tests for moderator identity and safety gating, add/remove callback arguments, AutoMod settings and held-message dispatch, and ambiguous mutation outcomes without automatic retries. Tests added; execution pending.

## 2026-12-27 — Harden Twitch moderation executor regression coverage
- Added service tests proving malformed blocked-term/AutoMod payloads are rejected before transport callbacks and runtime safety is rechecked immediately before a blocked-term mutation. Tests added; execution pending.

## 2026-12-27 — Expose Twitch chat username color as a guarded Native Action
- Wired named-color Helix transport through the native adapter, moderator-identity/scope/safety-checked runtime, Action executor, strict persisted-definition validation, dashboard editor and workflow palette. Added definition and runtime authorization regressions; tests added, not executed.

## 2026-12-27 — Complete Twitch chat-color OAuth and Action coverage
- Corrected scope placement: `user:manage:chat_color` is requested by the dedicated moderator grant, remains optional, and is not mixed into broadcaster OAuth scopes. Added Action executor success, safety/identity rejection and ambiguous-outcome tests, plus OAuth scope assertions. Tests added, not executed.
- Added a dashboard regression guard for the chat-color editor, named-color round trip and workflow palette entry.
- Chat-color Actions now resolve the acting account from the connected, validated moderator OAuth session rather than requiring an event-supplied moderator ID; runtime checks reject malformed identities and missing scopes.
- Added adapter-level tests proving chat-color calls use only the dedicated moderator client and fail closed when that authorization is absent.


## 2026-12-27 — Fix independent Twitch moderator-scope authorization
- Moderation Actions now validate their own required grant when resolving the dedicated moderator identity, instead of accidentally requiring the unrelated banned-users scope first. This unblocks shoutouts, chat deletion/clear, blocked terms, AutoMod, Shield Mode and chat-settings controls for least-privilege OAuth grants. Added focused regression tests for shoutout and chat-message scopes. Tests not executed.

## 2026-12-27 — Make Twitch moderator OAuth grants least-privilege
- Removed the global banned-users/read-moderators requirement from the dedicated moderator OAuth connection. The authorization flow still requests the supported moderator scopes, while each Native Action enforces its own permission at execution time. Channels can now connect only the moderation capabilities they intend to grant. Tests not executed.


### Twitch least-privilege grant visibility
- Moderator OAuth status now reports requested-but-ungranted scopes separately from mandatory scopes, so a partially authorized moderator connection remains usable while missing action capabilities are diagnosable.
- Added focused regression coverage for partial moderator grants.

### Moderator grant visibility
- The Twitch settings dashboard now lists requested moderator OAuth permissions that were not granted, distinguishing them from mandatory connection requirements and explaining that affected actions remain unavailable.

### Moderator OAuth dashboard/runtime alignment
- Aligned the web application's dedicated moderator OAuth client with the runtime's least-privilege model: it requests the full supported action scope set but has no blanket mandatory moderator scopes. Partial grants now remain connectable from the dashboard, with missing action permissions reported separately.

## 2026-12-27 — Guard Twitch OAuth grant boundaries
- Added regression coverage ensuring every native broadcaster/moderator action permission is requested by the correct OAuth identity, mandatory broadcaster grants remain included, and the two grants do not leak scopes into one another. Tests added; execution pending.

## 2026-12-27 — Harden Twitch chat-mode input validation
- Chat-mode transport now rejects non-string mode values before dictionary membership checks, preventing malformed direct/provider calls from raising TypeError instead of returning a classified rejection. Added list/dict regression cases. Tests added; execution pending.


## 2026-12-27 — Normalize optional retry attempt increments
- Optional recovery now normalizes the stored attempt counter before incrementing it, preventing malformed persisted/in-memory retry metadata from raising during recovery bookkeeping. Existing safe bounds are preserved.


## 2026-12-27 — Guard optional retry exhaustion checks
- Optional recovery now normalizes attempt counters before checking exhaustion, avoiding type errors from malformed retry state before the scheduler can claim or defer work.


## 2026-12-27 — Protect authoritative Twitch mutation results
- Stream-marker and clip creation executors now treat transport response data as supplemental metadata only: it cannot overwrite confirmed status, validated broadcaster identity, or the known outcome state. Added a regression proving a contradictory transport payload cannot turn a confirmed marker creation into an unconfirmed/unknown result. Tests added, not executed.


## 2026-12-27 — Enforce confirmed status across Twitch mutation results
- Extended authoritative result handling to channel language/tags/category/branded-content changes, poll/prediction lifecycle operations, and reward deletion. Transport response fields can no longer overwrite confirmed status, target broadcaster/reward identity, or the known outcome flag. Added a channel-language contradiction regression; tests added, not executed.


## 2026-12-27 — Protect content-classification mutation confirmation
- Content-classification label updates now preserve the executor's confirmed state, validated broadcaster identity and known outcome even if a transport callback returns contradictory metadata. Added a focused regression test; tests added, not executed.


## 2026-12-27 — Revalidate native Twitch mutation sessions after Helix calls
- Added a shared runtime interlock that checks the broadcaster adapter both before and after mutations. Prediction lifecycle, branded-content/classification, title/category/language/tags, clip and stream-marker operations now report an explicit unknown outcome if the active session is replaced while Helix is in flight. Added a focused channel-language regression; tests added, not executed.


## 2026-12-27 — Revalidate poll mutation sessions after Helix calls
- Poll creation and termination now re-check the active broadcaster adapter immediately before dispatch and after Helix returns. If the Twitch session is replaced during the request, the runtime marks the acknowledgement outcome unknown instead of reporting stale-session success. Tests not executed.


## 2026-12-27 — Fence adapter-backed Twitch mutations against session replacement
- Added a shared dispatch wrapper that validates the active native adapter immediately before and after adapter-backed mutations. Applied it to shoutouts, raids, chat deletion/clear, pinned-message operations, announcements, slow mode, blocked terms, AutoMod decisions/settings, and chat modes. In-flight replacement now raises an explicit unknown-outcome error. Tests not executed.


## 2026-12-27 — Complete adapter-backed chat mutation session fencing
- Added the same pre/post active-session validation to native Twitch chat-color changes, closing the remaining adapter-backed mutation path identified in the runtime audit. Tests not executed.


## 2026-12-27 — Add direct regression coverage for Twitch mutation fencing
- Added focused tests for successful adapter-backed mutation dispatch, rejection before dispatch when a session is stale, and explicit unknown-outcome handling when the session is replaced in flight. Tests added; execution pending.


## 2026-12-27 — Unify Channel Points Helix mutation session fencing
- Routed reward create/update/delete and redemption updates through the shared Helix mutation interlock. Pre-dispatch checks now also verify adapter identity, and in-flight session replacement consistently produces the explicit unknown-outcome error. Existing mutation regression tests cover the affected operations; execution pending.


## 2026-12-27 — Standardize channel-category mutation fencing
- Routed the channel-category Helix update through a shared pre/post-dispatch helper. The access token is now obtained within the fenced dispatch, and session replacement during the request is reported as an unknown outcome. Tests not executed.


## 2026-12-27 — Consolidate broadcast metadata and capture mutation dispatch
- Channel title, language, tags, clip creation and stream-marker creation now share the Helix pre/post session-fencing helper, reducing divergent mutation handling while preserving operation-specific results. Tests not executed.

## 2026-12-27 — Complete follow-age OAuth read fencing
- Follow-age relationship reads now use the shared Helix read interlock and revalidate the active broadcaster identity plus `moderator:read:followers` immediately before dispatch. Session replacement during the request discards the result. Added a regression proving missing scope blocks dispatch and a current grant permits it. Tests added; execution pending.

## 2026-12-27 — Validate redemption pagination at runtime boundary
- Custom reward redemption listing now validates broadcaster/reward identifiers, supported redemption statuses, page size and opaque cursor before invoking the adapter. Added boundary tests confirming malformed queries never dispatch. Tests not executed.


## 2026-12-27 — Validate broadcaster IDs for Twitch subscriber and follower reads
- Added numeric broadcaster-ID validation at the runtime boundary for subscriber count, follower count and latest-follower reads. Malformed IDs are rejected before adapter/session or OAuth-grant lookup; added focused regression coverage. Tests added, not executed.


## 2026-12-27 — Validate native Twitch profile lookup identities
- Profile lookup now requires exactly one valid Twitch login or numeric user ID and rejects malformed values before Helix client/token access. Added focused boundary regression coverage. Tests added, not executed.


## 2026-12-27 — Tighten Twitch viewer and reward identity boundaries
- Viewer-count requests now reject malformed broadcaster IDs before settings access. Custom reward discovery now accepts only bounded ASCII decimal Twitch IDs, rejecting Unicode digit lookalikes and unbounded values; regression fixtures and invalid-ID coverage updated. Tests added, not executed.


## 2026-12-27 — Validate Twitch Helix user lookup selectors before token access
- Both batch user identity and public-profile lookup now enforce Twitch login syntax (1–25 ASCII letters/digits/underscores) and numeric 1–32 digit user IDs before requesting an application token. Added direct-client regressions for malformed, Unicode-lookalike and oversized selectors. Tests added, not executed.


## 2026-12-27 — Enforce profile selector validation before token access
- Closed a direct-client gap where public profile batch lookups accepted malformed login and user-ID selectors through generic iterable validation. Profile lookups now enforce the same Twitch ASCII login and numeric ID grammar as identity lookups before requesting an application token. Existing focused tests cover malformed, Unicode-lookalike and oversized selectors; tests not executed.


## 2026-12-27 — Prevent stale Commands & Redeems dashboard refreshes
- Added a monotonically increasing load token to the Commands & Redeems workspace. If refreshes overlap, only the newest response may replace profiles, discovery, dispatch diagnostics, or the page status; older failures are also suppressed. Added a focused dashboard source regression. Tests not executed.


## 2026-12-27 — Normalize Twitch suspicious-user trigger identities
- Suspicious-user EventSub filters now share the strict numeric user-ID and canonical, case-insensitive Twitch login matcher used by other native triggers. Added focused regression coverage for mixed-case login matching and malformed/mismatched identity rejection. Tests added; execution pending.


## 2026-12-27 — Enforce Twitch chat deletion and clear target filters
- Chat-message deletion now matches and validates target user ID/login filters and optional message ID. Chat-clear triggers now honor clear versus clear-user-messages event selection and validate/match target identities; full-channel clears cannot satisfy target-user filters. Added focused regression tests. Tests added; execution pending.


## 2026-12-27 — Normalize Twitch chat-message identity filters
- Generic chat-message triggers now apply strict Twitch numeric user-ID and canonical case-insensitive login matching when the event originates from Twitch, while preserving provider-neutral exact matching for other platforms. Display-name matching remains exact. Added focused regression coverage. Tests added; execution pending.


## 2026-12-27 — Consolidate Twitch ban/unban identity matching
- Ban and unban trigger user and moderator identity filters now use the shared Twitch identity matcher, removing duplicated validation and keeping numeric ID and case-insensitive canonical login rules consistent across EventSub triggers. Added focused coverage for both event types. Tests added; execution pending.


## 2026-12-27 — Validate subscription subtype filters
- Twitch subscription trigger event-type filters now validate as a non-empty, unique list of supported subscription subtypes before matching. Malformed strings, empty lists, duplicates, and unsupported values fail closed. Added focused regression tests; execution pending.


## 2026-12-27 — Harden Twitch moderation text filters
- Unban-request message/resolution and suspicious-user message/classification filters now validate configured values and lengths before matching. Malformed configuration fails closed instead of raising attribute/type errors. Added focused regression tests; execution pending.


## 2026-12-27 — Enforce Twitch provider boundaries for channel triggers
- Added explicit provider checks to raid, Hype Train, charity, poll, prediction, goal, shared-chat, and shoutout trigger matching. These Twitch EventSub routes now fail closed for non-Twitch envelopes even when no optional identity filter is configured. Added a focused provider-boundary regression test; execution pending.


## 2026-12-27 — Close Twitch subscription and reward provider gaps
- Subscription and Channel Points redemption trigger matching now enforce Twitch provider identity unconditionally, not only when optional user filters are present. Added regression tests for non-Twitch envelopes across subscription and redemption event types; execution pending.


## 2026-12-27 — Close remaining cheer and ad-break provider gaps
- Added unconditional Twitch provider checks for channel cheer and ad-break begin trigger matching. These routes no longer accept a non-Twitch envelope merely because no optional Twitch identity filter was configured. Added focused regression tests; execution pending.


## 2026-12-27 — Enforce Twitch provider for channel metadata events
- Channel update, stream online/offline, and stream marker triggers now require Twitch provider identity even when no optional filters are set. Added focused cross-provider regression coverage; execution pending.


## 2026-12-27 — Bound stream-marker description filters
- Stream-marker description substring filters now reject empty and over-500-character values before case-insensitive matching, keeping the configuration bound consistent with other text filters. Added malformed-value and matching regression coverage; execution pending.


## 2026-12-27 — Validate Twitch charity currency filters
- Charity donation currency filters now require a canonical three-letter uppercase ASCII currency code before matching. Malformed, empty, Unicode-lookalike, and wrong-length values fail closed. Added focused regression tests; execution pending.


## 2026-12-27 — Bound Twitch goal-type filters
- Twitch goal trigger type filters now reject empty, overlong, and control-character values before matching. Event values must also be strings. Added focused malformed and valid-value regression tests; execution pending.


## 2026-12-27 — Reject invalid poll and prediction counters
- Poll aggregate votes and per-choice vote counts, plus prediction aggregate/per-outcome point and user counts, now reject negative event values even when configured thresholds are zero. Added regression tests for negative counters; execution pending.


## 2026-12-27 — Harden Hype Train contribution filters
- Contribution type configuration now validates string type before set membership, avoiding malformed unhashable values raising exceptions. Contribution totals must be nonnegative even when the configured minimum is zero. Added malformed, negative-total, and valid-match regression tests; execution pending.


## 2026-12-27 — Validate present Hype Train event counters
- Hype Train level and total fields, when present, must be nonnegative integers; booleans, fractional values, strings, and negative counters now fail closed even without threshold filters. Missing optional fields remain valid for event variants that do not supply them. Added focused regression tests; execution pending.


## 2026-12-27 — Validate Hype Train contribution payload records
- When contribution filters are used, each candidate record must now contain a valid numeric Twitch user ID, a supported contribution type, and a nonnegative integer total. Malformed or incomplete contribution records cannot satisfy identity-only filters. Added payload validation regression tests; execution pending.


## 2026-12-27 — Guard malformed Hype Train contribution types
- Corrected the event payload validator to type-check contribution types before set membership. Unhashable JSON values such as arrays and objects now fail closed instead of raising TypeError. Added a focused no-exception regression test; execution pending.


## 2026-12-27 — Validate optional Twitch poll counters
- Poll `total_votes` is now validated whenever supplied, even without a configured minimum-votes filter. Negative, boolean, fractional, string, array, and object values fail closed; zero and omitted values remain supported. Added focused regression tests; execution pending.


## 2026-12-27 — Validate optional Twitch prediction payload counters
- Prediction outcomes are now validated whenever supplied, independent of configured thresholds: the collection must be a list of objects and any present point/user counters must be nonnegative integers (booleans excluded). Missing optional counters and zero remain valid. Added malformed-shape and counter regression tests; execution pending.


## 2026-12-27 — Validate optional Twitch poll choice payloads
- Poll choices are now structurally validated whenever supplied, independent of configured choice filters. The collection must be a list of objects and present vote counters must be nonnegative integers (booleans excluded); omitted choices and optional vote counts remain supported. Added focused malformed-payload regression tests; execution pending.


## 2026-12-27 — Validate Twitch subscription event tiers
- Subscription events now validate any supplied tier against Twitch's canonical string values (1000/2000/3000), even when no tier filter is configured. Malformed, numeric, boolean, null, and unhashable values fail closed; legacy envelopes that omit tier remain supported. Added focused regression tests; execution pending.


## 2026-12-27 — Validate Twitch reward redemption payloads
- Reward redemption events now require a nonempty reward ID/title and a nonnegative integer cost, regardless of whether cost thresholds are configured. Booleans, fractional/numeric-string costs, missing fields, and empty identifiers fail closed. Added malformed/valid payload regression tests; execution pending.


## 2026-12-27 — Validate Twitch reward redemption status and input
- Redemption payloads now require a supported status (unfulfilled/fulfilled/canceled), compared case-insensitively with configured canonical status filters. Supplied user input must be a string no longer than 500 characters; empty input remains valid and omitted input remains optional. Added status/input regression tests; execution pending.


## 2026-12-27 — Bound Twitch reward redemption identifiers and titles
- Reward redemption payload validation now bounds reward IDs to 64 characters and titles to Twitch's 45-character title limit, in addition to the existing required/nonempty checks. Added over-limit rejection and exact-boundary acceptance regression tests; execution pending.


## 2026-12-27 — Validate optional Twitch subscription actor identities
- Subscription payload user IDs and logins are now validated whenever present, even when no identity filter is configured. IDs must be canonical ASCII decimal Twitch IDs and logins must follow Twitch's ASCII login syntax; omitted legacy identity fields remain supported. Added malformed and valid payload regression tests; execution pending.


## 2026-12-27 — Reject negative Twitch cheer payload amounts
- Cheer event bits are now required to be a nonnegative integer regardless of configured thresholds. Previously a negative integer could pass when no minimum-bits filter was present. Added negative and zero-value regression tests; execution pending.


## 2026-12-27 — Validate optional Twitch subscription counters
- Subscription payload counters (cumulative/streak/duration months and gift totals) are now checked whenever present, independent of configured filters. Booleans, fractional values, strings, negative values, arrays and objects fail closed; zero and omitted optional values remain supported. Added focused regression tests; execution pending.


## 2026-12-27 — Treat malformed Twitch reward-create acknowledgements as ambiguous
- The Native Action executor now marks malformed post-dispatch reward IDs as an unknown outcome and exposes an explicit verification warning instead of reporting a definitive failure that could prompt duplicate reward creation. Added regressions for empty, non-ASCII, nonnumeric and overlong IDs. Tests added, not executed.


## 2026-12-27 — Validate native Twitch reward mutation acknowledgements
- Reward edits now require the returned reward ID to match the requested resource; deletion requires an explicit boolean confirmation; redemption updates require a confirmed acknowledgement matching both redemption and reward IDs (while respecting newer EventSub state). Malformed or mismatched post-dispatch acknowledgements are exposed as unknown outcomes to prevent unsafe retries. Added focused regressions. Tests added, not executed.


## 2026-12-27 — Verify Twitch poll and prediction mutation acknowledgements
- Native poll and prediction create/end actions now require resource identity, broadcaster identity and expected lifecycle state from the post-dispatch acknowledgement. Invalid or mismatched acknowledgements are marked outcome-unknown and never published as confirmed success. Added focused regression tests; execution pending.


## 2026-12-27 — Require explicit Helix acknowledgement for channel-title updates
- Channel-title mutation now requires the adapter's explicit `True` acknowledgement (matching Helix HTTP 204). Missing, false, or malformed post-dispatch results are reported as outcome-unknown and are not marked successful. Added focused regression coverage; tests not executed.


## 2026-12-27 — Require explicit Helix acknowledgement for channel metadata mutations
- Channel language, tags, category and branded-content actions now require the native transport's explicit `True` acknowledgement (Helix HTTP 204 contract). Missing, false or malformed post-dispatch results are reported as outcome-unknown and never marked successful.
- Added regression coverage for all four actions and updated successful callback fixtures. Tests added, not executed.


## 2026-12-27 — Require explicit Helix acknowledgement for content-classification updates
- Content-classification label mutations now require the transport's explicit `True` acknowledgement, matching the Helix HTTP 204 contract. Missing or malformed post-dispatch results are reported as outcome-unknown; arbitrary callback dictionaries can no longer manufacture success.
- Added regression coverage for malformed acknowledgements and aligned success fixtures. Tests added, not executed.


## 2026-12-27 — Validate Twitch clip and stream-marker creation identities
- Clip creation now requires a valid clip ID and a broadcaster ID matching the requested channel; stream-marker creation requires a usable marker ID and matching returned user ID. Malformed or mismatched post-dispatch acknowledgements are marked outcome-unknown to prevent unsafe duplicate retries.
- Added regression coverage for missing, malformed and mismatched identities; successful fixtures now reflect Helix response contracts. Tests added, not executed.


## 2026-12-27 — Reject unsafe Twitch poll and prediction resource IDs
- Poll and prediction creation acknowledgements now require bounded ASCII resource identifiers containing only letters, digits, underscores or hyphens. Control characters, whitespace and path-like values are treated as ambiguous post-dispatch outcomes rather than confirmed success.
- Added focused regression coverage for newline-containing poll IDs and slash-containing prediction IDs. Tests added, not executed.


## 2026-12-27 — Validate Twitch poll and prediction termination inputs
- Poll IDs, prediction IDs and winning outcome IDs now use the same bounded safe identifier format enforced on creation acknowledgements. Invalid values are rejected before dispatch, avoiding malformed or ambiguous mutation requests.
- Added regression coverage proving unsafe IDs never reach the provider callbacks. Tests added, not executed.

- Twitch shoutout action now explicitly loads and validates the runtime moderator ID (alongside broadcaster and target IDs) before dispatch; malformed/missing identities are rejected before the Helix adapter is called.

- Native pinned-chat actions now enforce bounded decimal broadcaster/moderator identities and reject non-ASCII, whitespace/control-containing message IDs before invoking the Twitch adapter; this aligns action-layer validation with the Helix adapter contract.

## 2026-12-27 — Harden native Twitch chat and moderation identities
- Twitch announcement, slow-mode, blocked-term, AutoMod message/settings and chat-mode actions now require bounded ASCII decimal broadcaster and moderator IDs (1–32 digits) before dispatch, rejecting Unicode numerals and malformed identities consistently with other native Helix actions.
- Runtime change committed; focused tests not run because no local repository checkout is available.
- AutoMod held-message decisions also reject non-ASCII, whitespace and control-character message IDs before dispatch, preventing malformed provider identifiers from reaching moderation operations.

- Blocked-term deletion now requires a bounded ASCII decimal term ID (1–64 digits); term creation rejects ASCII control characters while retaining valid multi-word terms. Invalid inputs are rejected before provider dispatch.

- The Twitch moderation transport now independently validates held AutoMod message IDs as bounded ASCII values and rejects whitespace/control characters before any network request; added adapter-level regression tests for invalid and valid IDs. Tests added but not executed.
\n\n## 2026-12-27 — Enforce integer Twitch non-moderator chat-delay durations
- Native chat-mode transport now rejects fractional numeric values and other non-integer duration types; only integer 2, 4, or 6 seconds are accepted for enabled non-moderator delay. Added focused transport regressions for accepted and rejected inputs. Tests added, not executed.


## 2026-12-27 — Validate native blocked-term deletion identifiers
- The native moderation adapter now requires blocked-term deletion IDs to be bounded ASCII decimal identifiers, while preserving multi-word text validation for term creation. Added focused regression coverage. Tests added, not executed.
\n- Hardened native pinned-chat read response validation for bounded printable ASCII message IDs; added regression coverage.\n\n- Tightened native timeout reason validation to reject ASCII control characters and DEL before transport; added focused acceptance/rejection regression tests.\n\n- Hardened native raid creation acknowledgements: HTTP 200 is considered accepted only with one bounded, correctly typed raid record; malformed or interrupted acknowledgements remain unknown to prevent unsafe retries. Added focused regression tests.\n\n- Tightened native raid cancellation confirmation: a 204 is accepted only with an empty bounded response body; unexpected, oversized, or interrupted bodies remain unknown to avoid unsafe retries. Added focused regression tests.\n
- Hardened shoutout and announcement HTTP 204 handling: only empty bounded acknowledgements are treated as confirmed; unexpected or interrupted bodies remain `unknown` to prevent unsafe retries.
- Hardened chat deletion and full-chat clearing acknowledgements: HTTP 204 is accepted only with an empty bounded body; unexpected or interrupted responses return `unknown` to avoid treating ambiguous destructive mutations as confirmed.
- Hardened pin, update-pin and unpin HTTP 204 acknowledgements: only empty bounded responses confirm the mutation; unexpected or interrupted response streams remain `unknown` to prevent unsafe retries.
- Hardened blocked-term removal HTTP 204 handling: only an empty bounded acknowledgement confirms deletion; unexpected or interrupted response bodies return `unknown` to prevent unsafe retries.
- Hardened AutoMod approve/deny HTTP 204 acknowledgements: only an empty bounded response confirms the decision; unexpected or interrupted response streams remain `unknown` to avoid unsafe repeated moderation actions.


- Hardened slow-mode, chat-color and chat-mode HTTP 204 acknowledgements: only empty bounded response streams confirm settings mutations; unexpected or interrupted response bodies remain outcome-unknown to prevent false success and unsafe retries. Added focused transport regression coverage. Tests added, not executed.

- Hardened native Twitch unban HTTP 204 handling: only an empty bounded response confirms the unban; unexpected or interrupted response streams remain outcome-unknown. Added a focused regression test. Tests added, not executed.

- Tightened the legacy HTTP 200 blocked-term removal path: success now requires an empty bounded acknowledgement, matching the stricter 204 path; non-empty or interrupted response streams remain outcome-unknown. Added focused regression coverage. Tests added, not executed.

- Hardened blocked-term creation acknowledgements by validating returned term IDs as bounded printable ASCII resource identifiers; malformed, whitespace/control-containing or oversized IDs now remain outcome-unknown. Added focused regression coverage. Tests added, not executed.

- Hardened native pinned-chat reads against interrupted HTTP response streams: truncated transport reads now return a retryable result instead of escaping the adapter; added a focused regression test. Tests added, not executed.

- Hardened native pinned-chat JSON parsing against excessive nesting: recursion failures now become a bounded permanent read failure rather than escaping the adapter; added a focused regression test. Tests added, not executed.

## 2026-12-27 — Reject unsafe native Twitch chat command text
- Native chat-command admission now rejects control characters, DEL and unpaired surrogates before parsing or queueing, preventing multiline/control payloads from entering command templates and AI context. Added focused regression coverage. Tests added, not executed.

## 2026-12-27 — Bound recursive command/redeem context serialization
- The dispatch admission boundary now catches excessive JSON nesting as `invalid_context` rather than leaking `RecursionError` to provider callbacks. Added a deep-context regression test and confirmed the event is not queued. Test added, not executed.


## 2026-12-27 — Publish canonical Twitch redemption workflow context
- Redemption triggers now expose stable snake_case and Twitch-prefixed aliases for reward ID, redemption ID/status/cost and user input alongside existing Streamer.bot-compatible fields, allowing templates and Native Actions to consume the same verified EventSub identity consistently.
- Added focused context-projection assertions. Tests added; execution pending.


## 2026-12-27 — Dynamic exact redemption lookup
- Exact redemption lookup now interpolates its configured redemption ID against the current Native Action arguments and variables, enabling direct use of `{{redemptionId}}` from a redemption trigger without manual remapping. Existing exact identity and status-agnostic safeguards remain in place.
- Added a focused regression test covering trigger-context interpolation and exact lookup result variables. Tests added; execution pending.


## 2026-12-27 — Configurable native Twitch command prefix
- Native Twitch chat-command admission now accepts a caller-configured, bounded printable punctuation prefix (default `!`) and resolves command identity using that exact prefix. Invalid prefix configuration is rejected before queue admission; default behavior remains unchanged.
- Added focused coverage for a custom `?` prefix and invalid configuration. Tests added, not executed.


## 2026-12-27 — Align Native Action command editor with custom prefixes
- Updated the command-token editor to accept the full 128-character limit supported by trigger validation (up to 8 punctuation prefix characters plus a 120-character command name), and clarified that custom prefixes such as `?` are supported. Added focused editor regression coverage and corrected the stale parser comment. Tests added, not executed.

## 2026-12-27 — Align Native Action command triggers with configurable prefixes
- Native Action `chat.command` definitions now accept bounded punctuation prefixes (including `?`) rather than hard-coding `!`; matching, argument extraction and template command variables use the configured command token. The default bang prefix remains compatible. Added focused regression coverage for matching, mismatched and malformed prefixes. Tests added, not executed.

## 2026-12-27 — User-configurable Twitch command prefix
- Added persisted `twitch_command_prefix` setting (default `!`) with strict punctuation-only validation and wired it into headless native Twitch chat-command admission. Existing installations retain the default; custom prefixes now survive settings save/load and are used by live intake.
- Added settings persistence/validation coverage. Tests added, not executed.


## 2026-12-27 — Surface Twitch redemption recovery in dashboard
- Added a dedicated dashboard card backed by the read-only EventSub diagnostics endpoint. It displays bounded checkpoint/interrupted/resumed totals and per-reward recovery windows, uses text-only DOM rendering, and reports unavailable diagnostics without disrupting the rest of the dashboard. Opaque pagination cursors remain excluded.
- Added focused API regression coverage for authentication, active recovery summaries and inactive runtime responses. Tests added, not executed; browser rendering coverage remains pending.


## 2026-12-27 — Validate EventSub recovery diagnostics end-to-end
- Added focused runtime tests for inactive sessions, successful adapter snapshots and adapter failures, plus adapter projection tests for bounded recovery summaries and cursor exclusion. Corrected dashboard timestamp handling to match the persisted EventSub checkpoint contract (Unix epoch seconds), rendering timestamps as local dates rather than rejecting valid diagnostics.
- Tests added, not executed.

## 2026-12-27 — Preserve overflow recovery progress on admission failure
- Added a regression test proving a failed runtime admission aborts the recovery page before its pagination cursor advances or the recovered redemption is committed. This protects replayability when the runtime queue is unavailable. Test added, not executed.

## 2026-12-27 — Sanitize Twitch overflow recovery failures
- Headless runtime now converts provider exceptions during manual overflow recovery into a stable `recovery_failed` result without exposing transport or credential details. The API maps this result to a service-unavailable response, and a focused runtime regression test covers the failure path. Test added, not executed.
- Added an HTTP-level regression proving a sanitized provider recovery failure is returned as HTTP 503 with no internal exception details. Test added, not executed.


## 2026-12-27 — Add paginated native Twitch recent-follower reads
- Added a bounded, broadcaster-authorized recent-follower page API (1–100 records) with opaque cursor validation, minimized identity output, strict record/total validation, duplicate rejection and response cleanup.
- Exposed the read through the headless runtime behind the viewer-lookup setting and a pre-dispatch broadcaster-scope/session check. Added adapter and runtime authorization/input regressions; tests not executed.


## 2026-12-27 — Expose recent followers to Native Actions
- Registered `twitch.channel.recent_followers` with bounded page-size/cursor inputs, strict result checks, and workflow variables for follower records, count, total and next cursor.
- Wired the runtime-authorized read callback and added focused executor success/input regressions. Tests not executed.


## 2026-12-27 — Configure paginated followers in the Actions editor
- Added the recent-follower sub-action to the editor catalogue and a dedicated configuration panel for broadcaster ID, bounded page size, pagination cursor and output prefix.
- Added save-time page-size/cursor validation and guidance for the required viewer-lookup setting and broadcaster scope. Added a focused dashboard wiring regression; test not executed.

- Added the sub-action Help and requirements entry describing output variables, pagination handoff and broadcaster OAuth prerequisites.

## 2026-12-27 — Native Twitch paginated subscriber identity reads
- Added a bounded, cursor-based recent-subscriber Helix read using the matching broadcaster's channel:read:subscriptions grant. Records are minimized to user ID, login, display name, tier and gift status; pagination and identities are validated.
- Added a runtime wrapper with viewer-lookup setting, active-session and final OAuth-scope checks, plus adapter/runtime regression coverage. Tests added, not executed.

- Added the `twitch.channel.recent_subscribers` Native Action and dashboard editor configuration, including bounded pagination, tier/gift outputs, help text and a focused registration regression. Tests added, not executed.

- Follow-up coverage exercises successful Native Action variable publication (including tier/gift metadata), invalid page-size rejection, and the dashboard editor contract. Tests added; execution remains pending.


## 2026-12-27 — Target subscription workflows by viewer identity
- Subscription Native Action triggers now support exact Twitch user ID and login filters in addition to tier, gift status and event subtype. The definition schema validates numeric IDs and Twitch login syntax; the dashboard editor exposes both fields for subscriber/gifter targeting.
- Added focused schema and editor regression tests. Tests added, not executed.


## 2026-12-27 — Subscription and gift action variables
- Expanded the subscription trigger execution context with normalized subtype, gift status, numeric subscription tier, and validated separate gifter identity when supplied by Twitch. Gift-batch events retain gifter-as-actor semantics and expose gift counts/anonymous status without inventing a recipient.
- Added focused router regressions for gifted subscribe and gift-batch variable publication. Tests added, not executed.


## 2026-12-27 — Enrich Twitch resubscription and end-event variables
- Resubscription-message triggers now expose bounded, validated Twitch emote ranges (ID, inclusive offsets and matched text) without passing through malformed entries. Subscription-end triggers explicitly expose `subscriptionEnded=True` alongside `isSubscribed=False`.
- Added focused router regressions for valid/invalid emote ranges and end-state variables. Tests added, not executed.


## 2026-12-27 — Publish Twitch chat-notification action context
- Native Action contexts for Twitch chat notifications now expose validated broadcaster/chatter identity, notice type, system message, message text and explicit anonymity state. Anonymous notices never receive fabricated chatter identity.
- Added focused regressions for populated and anonymous notification payloads. Tests added, not executed.


## 2026-12-27 — Enrich Twitch chat notification action context
- Native notification actions now expose validated nested subscription tier, gift batch totals, gifter/recipient identity, resub month counts and message text, plus charity amount metadata when present.
- Invalid IDs, tiers, counts and currency values are omitted; anonymous or unavailable identities are not fabricated.
- Added focused regression coverage for valid community gift details and malformed/anonymous metadata. Tests added, not executed.


## 2026-12-27 — Complete Twitch shoutout action context
- Native shoutout create/receive actions now publish broadcaster, target, moderator, viewer-count and stream-start fields where the corresponding EventSub payload supplies them.
- Identity fields are scoped to the normalized broadcaster channel; create and receive retain their distinct direction semantics.
- Added focused action-context regressions for create, receive and mismatched-channel payloads. Tests added, not executed.


## 2026-12-27 — Validate Twitch raid action context
- Raid source/destination identity labels now require valid Twitch login/name shapes and matching destination channel scope; viewer counts are bounded exact integers.
- Added regression coverage for valid raid context and malformed viewer counts. Tests added, not executed.


## 2026-12-27 — Add Twitch moderation action context
- Native ban/unban, chat-delete/clear and warning actions now expose broadcaster, target and moderator identity plus available reason, timing, permanence, deleted-message and cited-rule fields.
- Identity fields require a matching broadcaster channel and validated Twitch IDs/logins; malformed optional fields are omitted.
- Added focused regression tests for ban, deleted-message and mismatched-channel payloads. Tests added, not executed.


## 2026-12-27 — Add AutoMod and trust-safety action context
- AutoMod hold/decision actions now expose validated category, level, decision, message ID and channel-scoped user identity.
- Suspicious-user message/update actions expose safe message text, low-trust status, validated shared-ban channel IDs and classification types.
- Unban-request actions expose request ID, status, appeal text and moderator identity when supplied.
- Added focused regression coverage for context projection and broadcaster mismatch. Tests added, not executed.


## 2026-12-27 — Add Twitch moderator/VIP membership lifecycle context
- Moderator and VIP add/remove events now publish normalized membership type/action, broadcaster and user identity, and current membership flags.
- Identity variables are emitted only when the broadcaster matches the normalized channel and both Twitch IDs are valid.
- Added regression coverage for all four lifecycle events and channel-scope mismatch. Tests added, not executed.


## 2026-12-27 — Add Twitch Shield Mode and membership lifecycle context
- Moderator/VIP add/remove and Shield Mode begin/end events now expose normalized lifecycle state and validated identities.
- Shield Mode includes moderator identity and available lifecycle timestamps; all identity projection is channel-scoped.
- Added focused regression tests for lifecycle states and mismatched channels. Tests added, not executed.


## 2026-12-27 — Publish native Twitch chat-settings update context
- Chat-settings update actions now expose validated broadcaster/moderator identity, mode flags and bounded follower/slow-mode/non-moderator-delay durations.
- Malformed values and identities from a mismatched broadcaster channel are omitted rather than projected into action variables.
- Added focused context-projection regressions. Tests added, not executed.


## 2026-12-27 — Extend Twitch chat-settings trigger filters
- Added exact-match filters for non-moderator chat-delay state and duration, alongside existing chat mode/duration filters.
- Added regression coverage for matching and mismatched delay settings. Tests added, not executed.


## 2026-12-27 — Add typed dashboard filters for Twitch chat settings
- The action editor now exposes tri-state filters for chat modes and bounded exact-duration filters, including non-moderator chat delay.
- Added a dashboard regression checking the typed editor controls. Tests added, not executed.


## 2026-12-27 — Enrich native Twitch AutoMod decision context
- AutoMod hold/update actions now expose validated message IDs, held timestamps, message text and explicit decision aliases in addition to category, level and status.
- Malformed identifiers, timestamps, NUL-containing message text and unknown statuses are omitted.
- Added focused mapping and malformed-payload regression tests. Tests added, not executed.


## 2026-12-27 — Complete Twitch moderation lifecycle action flags
- Chat message deletion, channel/user chat clear, warning send and warning acknowledgement now expose explicit lifecycle variables and the normalized moderation event type.
- Warning reason and acknowledgement state are projected only when correctly typed; added lifecycle regression coverage. Tests added, not executed.

- Twitch raid execution now revalidates the broadcaster's live `channel:manage:raids` grant at the final pre-dispatch boundary, preventing queued raids from using a revoked authorization; added a regression test for revocation between admission and dispatch.

- Extended the final-boundary OAuth revalidation to raid cancellation; a broadcaster grant revoked or narrowed while queued now blocks cancellation dispatch as well.
- Native Twitch chat clearing and pinned-message pin/update/unpin now revalidate the active moderator identity, required live OAuth scope and provider session at the final dispatch boundary; added focused regression coverage. Tests added, not executed.
- Bound native Twitch moderation mutation dispatches to the same active provider instance at the final pre-dispatch check, across shoutouts, chat deletion/clearing, pinned messages, announcements, chat settings, blocked terms, AutoMod and chat color; added focused regression coverage. Tests added, not executed.
\n\n## 2026-12-27 — Clear missing Core JSON path outputs\n- Core Get Object Path now always writes its destination, clearing it to an empty string when the source or nested path is absent so prior values cannot leak into later action steps.\n- Added engine-level regressions for missing source and missing nested path. Tests added, not executed.\n\n\n## 2026-12-27 — Align Core JSON array equality with JSON number semantics\n- Array Contains, Index Of, Count, Filter and Unique now compare JSON structures recursively, treating integer and decimal representations of the same number as equal while keeping booleans distinct from numbers.\n- Added an engine-level regression covering scalar and nested numeric equality plus boolean distinction. Tests added, not executed.\n

## 2026-12-27 — Preserve JSON null during nested path updates
- Core Set Object Path now distinguishes a missing object key from an existing key whose value is JSON null. Missing parents may still be created, while attempting to descend through null fails without overwriting source data.
- Added an engine-level regression for the null-parent case. Test added, not executed.


## 2026-12-27 — Require ASCII array indexes in Core JSON paths
- Core JSON Get, Set and Delete Path now accept only canonical ASCII decimal array indexes. Unicode decimal lookalikes no longer resolve as array positions, keeping path syntax predictable across dashboard input and serialized workflows.
- Added an engine regression covering read, update and delete behavior for a non-ASCII numeral. Test added, not executed.


## 2026-12-27 — Clear missing Core copy destinations
- Core Copy Argument and Copy Variable now clear their destination to an empty string when the source is missing, preventing stale values from surviving a reported unsuccessful copy.
- Added engine-level regressions for both copy operations. Tests added, not executed.


## 2026-12-27 — Bound deep JSON array comparisons
- Core Array Contains, Index Of, Count and Unique now convert excessive JSON nesting into their normal bounded action failure instead of allowing Python recursion errors to escape execution. Added an engine regression for deeply nested array contents. Test added, not executed.


## 2026-12-27 — Complete deep-nesting handling for array actions
- Extended recursion-error handling across the JSON array operation family, including filter, sorting, slicing, concatenation and item mutation. Added engine coverage for deeply nested filter/contains inputs. Tests added, not executed.

## 2026-12-27 — Keep Core JSON path cancellation checks concise
- Removed a duplicated cancellation branch in Core Set Object Path; the existing pre-mutation cancellation boundary remains in place.

## 2026-12-27 — Bound Core Array Append output
- Core Array Append now enforces the same 16 KiB serialized JSON output limit as the other array transformation actions and fails before writing the destination.
- Added a regression test confirming oversized append output leaves an existing destination unchanged.

## 2026-12-27 — Isolate values returned by execution lookups
- Argument and variable lookups now return validated copies of compound JSON values. Executors can inspect or transform returned objects without mutating argument frames, local variables, or inherited parent scopes by reference.
- Added regression coverage for nested mutation of local and inherited values. Tests added, not executed.

## 2026-12-27 — Bound execution variable inheritance depth
- Execution variable scopes now reject invalid parent objects and cap parent-chain depth at 12, preventing unbounded recursive lookup/snapshot traversal from manually constructed nested scopes.
- Added regression coverage for the depth boundary and invalid parent type. Tests added, not executed.

## 2026-12-27 — Validate command/redeem queue wait timeouts
- Both queue consumer APIs now reject negative, boolean, non-numeric and non-finite timeout values consistently, and clamp oversized finite waits to the platform-supported maximum rather than leaking threading overflow errors.
- Added focused regression coverage for invalid, zero and oversized timeout values. Tests added, not executed.

## 2026-12-27 — Report undrained command/redeem work on shutdown
- `stop_workers()` no longer reports success when the service has queued events but no consumers have been started. It returns `False` until those admitted events are processed, while preserving clean success for an empty queue.
- Added a regression proving pre-start queued work is reported as undrained, can subsequently be consumed, and then shuts down cleanly. Test added, not executed.

## 2026-12-27 — Restore Commands & Redeems dashboard initialization
- Fixed literal escaped newline sequences in the profile import/export and state-filter initialization block. They were emitted as JavaScript source characters instead of line breaks, which could prevent the dashboard script from parsing and stop the page workflow from initializing.

## 2026-12-27 — Fix Commands & Redeems CSV exports
- Corrected double-escaped BOM and CRLF sequences in redemption page export, full redemption export, and profile history export. Downloads now receive a real UTF-8 BOM and actual CSV row separators instead of literal backslash text.

## 2026-12-27 — Validate profile backup identities before import
- Commands & Redeems backup import now rejects malformed profile objects, blank or whitespace-padded identities/names, and duplicate case-insensitive identities within a backup before making the API request. This prevents ambiguous replacement order and gives immediate actionable feedback.

## 2026-12-27 — Make command/redeem profile imports idempotent
- Bulk disabled-profile import now increments the profile revision and writes the store only when the normalized imported profiles actually change the document. Repeating an identical backup import no longer creates needless revisions or disk writes; imports that disable or replace changed profiles still commit atomically.
- Added a regression checking stable revision, profile state and persisted bytes for an identical repeat import. Test added, not executed.

## 2026-12-27 — Fail closed on malformed command subscription profiles
- Native command subscription planning now type-checks profile mode values before set membership. Malformed JSON values such as arrays and objects are ignored safely instead of raising `TypeError` during runtime subscription reconciliation.
- Added regression coverage for non-string, null, boolean, array and object mode values. Tests added, not executed.

## 2026-12-27 — Bound command profile resolution work
- Catalog-based command event resolution now requires a concrete profile list capped at 2,000 entries before scanning for canonical identities. Malformed or oversized inputs fail closed rather than triggering unbounded matching work on the event-delivery path.
- Added regression coverage for non-list inputs and the maximum profile count. Test added, not executed.

## 2026-12-27 — Bound native Twitch command/reward profile scans
- Native Twitch chat-command and reward-redemption admission now reject profile collections above 2,000 entries before scanning for canonical identities, matching the Streamer.bot command resolver's bound and keeping event admission work predictable.
- Added regression coverage for oversized chat-command catalogs; reward admission shares the same bound. Test added, not executed.

## 2026-12-27 — Reject malformed native Twitch profile modes safely
- Native chat-command and reward admission now verify profile mode values are strings before checking supported modes. Malformed JSON arrays/objects previously raised `TypeError` on the EventSub dispatch path; they now fail closed with `unsupported_mode`.
- Added regression coverage for unhashable array/object modes on both command and reward paths. Tests added, not executed.

## 2026-12-27 — Surface stalled command/redeem dispatch backlogs
- Worker readiness diagnostics now report `dispatch_workers_stopped_with_pending_events` when the service has queued work but no active consumers. A stopping worker is not flagged while it is draining; empty stopped queues remain healthy.
- Added regression coverage for stopped, stopping and empty-queue lifecycle states. Tests added, not executed.

## 2026-12-27 — Surface stalled dispatch queues in Commands & Redeems
- The dashboard dispatch-health panel now distinguishes a stopped worker pool with pending events from ordinary worker downtime and gives a direct restart instruction. During graceful shutdown, queued events are described as waiting for workers to finish draining rather than being misreported as abandoned.

## 2026-12-27 — Harden worker readiness diagnostics
- Worker readiness validation now checks health and lifecycle status are strings before set membership. Malformed JSON arrays/objects now return the standard metrics-unavailable warning instead of raising `TypeError` while rendering service health.
- Added regression coverage for malformed health and worker-status values. Tests added, not executed.

## 2026-12-27 — Support worker-initiated graceful shutdown
- `stop_workers()` now skips joining the calling consumer thread when invoked from a dispatch handler. It signals the normal drain, returns `False` while that consumer is still active, and allows a later external call to finalize lifecycle cleanup instead of raising Python's self-join `RuntimeError`.
- Added a regression test that requests shutdown from inside a handler and verifies the worker exits and shutdown can subsequently be finalized. Test added, not executed.

## 2026-12-27 — Preserve large integer support in JSON array sorting
- Core Array Sort now applies finite-number validation only to floating-point values. Python integers are arbitrary precision and JSON-serializable within the action size limit; they no longer pass through `math.isfinite()`'s float conversion, which could overflow for valid large integers.
- Added an engine regression test sorting positive and negative 401-digit integers. Test added, not executed.

## 2026-12-27 — Add native Core Variable Decrement
- Added `core.variables.decrement` as a first-class Core Native Action using the same scoped, bounded numeric variable semantics as Increment. It supports a default decrement of one and explicit numeric amounts while rejecting booleans and preserving the value on invalid input.
- Registered the action in the supported sub-action catalogue and added engine regressions for integer/fractional decrements and boolean rejection. Tests added, not executed.

## 2026-12-27 — Add dashboard support for Core Variable Decrement
- Added Variable Decrement to the action palette and reused the numeric variable editor with decrement-specific labels, preserving amount configuration on edit. Added discoverable help text and a default quick-add configuration.
- Added dashboard source regression coverage. Test added, not executed.

## 2026-12-27 — Add Core Variable Multiply and dashboard editor
- Added `core.variables.multiply` with an optional numeric factor (default 1), scoped variable lookup, atomic value replacement and rejection of booleans/non-numeric values. Overflow and invalid JSON results fail without mutating the prior value.
- Registered the action in the supported catalogue, exposed it in the dashboard palette/editor with multiply-specific labels and help, and added engine/UI regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Divide and dashboard editor
- Added `core.variables.divide` with a numeric divisor defaulting to 1, scoped variable lookup, and guarded division. Zero (including negative zero), boolean operands, non-numeric existing values, and arithmetic failures return a failed action without replacing the prior variable value.
- Registered the action in the supported catalogue, exposed it in the dashboard palette/editor with division-specific labels and help, and added engine/UI regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Modulo and dashboard editor
- Added `core.variables.modulo` with a numeric divisor defaulting to 1, scoped variable lookup, finite-float validation, and explicit zero-divisor protection. It supports arbitrary-precision integer operands and preserves the prior value on invalid operands or arithmetic failures.
- Registered the action in the supported catalogue, exposed it in the dashboard palette/editor with modulo-specific labels and help, and added engine/UI regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Absolute Value
- Added `core.variables.absolute`, which updates an existing finite numeric variable in place while preserving arbitrary-precision integers. Missing variables, booleans, non-numeric values and non-finite floats fail without mutation.
- Registered the action in the supported catalogue and added dashboard palette, quick-add defaults and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Power
- Added `core.variables.power` with a default exponent of 2, finite numeric validation, complex-result rejection, exponent bounds and integer size limits to prevent unbounded arithmetic. Failed operations preserve the source variable.
- Registered the action in the supported catalogue and added dashboard palette, quick-add defaults and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Round and precision editor
- Added `core.variables.round` with precision from -15 through 15 decimal places, Python round-to-even semantics, finite numeric validation, and bounded integer inputs. Missing variables, booleans and invalid precision fail without mutation.
- Registered the action in the supported catalogue and added dashboard palette, dedicated precision editor, validation, quick-add defaults and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Clamp
- Added `core.variables.clamp` to constrain an existing finite numeric variable between inclusive finite minimum/maximum bounds. Invalid or reversed bounds, missing variables, booleans and non-finite values fail without mutation.
- Registered the action in the supported catalogue and added dashboard palette, dedicated min/max editor, client validation, quick-add defaults and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Minimum and Maximum
- Added `core.variables.minimum` and `core.variables.maximum` to update an existing finite numeric variable against a finite comparison operand. Missing variables, booleans and non-finite operands fail without mutation.
- Registered both actions in the supported catalogue and added dashboard palette entries, shared numeric comparison editor, quick-add defaults and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Random
- Added `core.variables.random` with finite ordered bounds, inclusive integer mode and fractional mode. Integer mode requires integer bounds and bounds integer size; fractional output must remain finite. Invalid settings fail without replacing an existing variable.
- Registered the action in the supported catalogue and added dashboard palette, range/mode editor, client validation, quick-add defaults and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Percentage Actions
- Added `core.variables.increase-percentage` and `core.variables.decrease-percentage` to update existing finite numeric variables by a percentage of their current value. Percentages are bounded from 0 to 1,000,000; values above 100% decrease are supported and may cross zero. Missing variables, booleans, invalid amounts and non-finite results fail without mutation.
- Registered both actions in the supported catalogue and added dashboard palette entries, shared percentage editor, client validation, quick-add defaults and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Percentage Of
- Added `core.variables.percentage-of` to calculate a bounded percentage of either a configured finite numeric reference or a finite numeric execution variable, storing the result in a destination variable. Exactly one reference source is required; missing variables, booleans, invalid percentages and non-finite results fail without mutation.
- Registered the action in the supported catalogue and added dashboard palette, reference-source selector, numeric/variable editors, validation, quick-add defaults and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Absolute and Negate
- Added `core.variables.absolute` and `core.variables.negate` to transform existing finite numeric variables in place. Missing variables, booleans, non-numeric values and non-finite values fail without mutation.
- Registered both actions in the supported catalogue and added dashboard palette entries, variable-name editors, quick-add defaults and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Power and Square Root
- Added `core.variables.power` and `core.variables.square-root` to transform existing finite numeric variables in place. Power supports finite exponents from -10,000 to 10,000, rejects complex/non-finite results and caps large integer results. Square root rejects negative values. Invalid operations preserve the original variable.
- Registered both actions in the supported catalogue and added dashboard palette entries, variable/exponent editors, quick-add defaults and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Floor and Ceiling
- Added `core.variables.floor` and `core.variables.ceiling` to round existing finite numeric variables toward negative and positive infinity respectively. Missing variables, booleans, non-numeric values and non-finite values fail without mutation; bounded integer input avoids unbounded conversion work.
- Registered both actions in the supported catalogue and added dashboard palette entries, variable-name editors, quick-add defaults and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Add Core Variable Truncate
- Added `core.variables.truncate` to remove fractional digits toward zero, keeping behavior distinct from floor and ceiling for negative values. Missing variables, booleans, non-numeric values and non-finite values fail without mutation; bounded integer input avoids unbounded conversion work.
- Registered the action in the supported catalogue and added dashboard palette entry, variable-name editor, quick-add default and contextual help. Added engine and dashboard regression coverage. Tests added, not executed.

## 2026-12-27 — Fix Core Executor Registration Collision
- Removed duplicate registrations for the absolute and power variable actions. The registry deliberately rejects duplicate keys, so these duplicate calls prevented the Core executor set from registering successfully.
- Removed duplicate catalogue identifiers and added a regression test asserting the complete Core registry initializes with unique supported action types. Tests added, not executed.


## 2026-12-27 — Expose native Twitch Guest Star events to runtime workflows
- Added a provider-boundary mapping for Guest Star session begin/end, guest updates and settings updates. Runtime event envelopes now preserve the validated Guest Star payload, delivery identity and normalized event metadata, including settings events that legitimately have no session ID.
- Added focused mapping regressions for guest lifecycle data, settings payloads and missing-session rejection. Tests added, not executed.


## 2026-12-27 — Route documented Guest Star settings events into native actions
- Corrected the central Twitch event-to-trigger registry: documented Guest Star settings updates now activate the native Guest Star trigger, while the unsupported session-update event is no longer advertised as routable.
- Added end-to-end router-context regressions for settings payload delivery and rejection of the unsupported event. Tests added, not executed.


## 2026-12-27 — Complete Guest Star EventSub revocation handling
- Added Guest Star event types to the supported revocation allowlist and map revocations to their own optional subscription family. Guest Star authorization loss now updates only Guest Star health instead of being silently ignored.
- Added a regression for settings-event revocation isolation. Test added, not executed.


## 2026-12-27 — Expose Twitch Shared Chat lifecycle events to runtime workflows
- Added provider-adapter mappings for Shared Chat begin, participant updates and end. Runtime payloads preserve validated session/host/participant data and attach canonical Twitch event metadata; end events correctly do not require a participant list.
- Added focused mapping regressions. Tests added, not executed.


## 2026-12-27 — Expose Twitch channel lifecycle events to runtime workflows
- Added runtime mappings for Hype Train, polls, predictions, goals and charity campaign lifecycle/donation notifications. The complete normalized event payload is preserved with canonical event metadata and delivery identity; broadcaster identity is checked at the adapter boundary.
- Added focused mapping regressions for all five families and identity mismatch. Tests added, not executed.


## 2026-12-27 — Standardize Twitch runtime event metadata
- Added a single public adapter boundary that enriches every normalized Twitch runtime event with consistent provider/platform, EventSub type, delivery ID, channel ID and account ID metadata while preserving event-specific metadata.
- Added regression coverage for legacy chat payloads and existing channel-update metadata. Tests added, not executed.


## 2026-12-27 — Standardize event metadata in native action execution contexts
- The trigger router now adds canonical provider/platform, event type, delivery ID, channel ID and account ID metadata to both `event.meta` and the top-level `event_meta` action argument. Existing non-conflicting metadata is retained and canonical fields take precedence, so dashboard-configured actions receive the same metadata contract without depending on provider-specific legacy envelope conversion.
- Added Twitch Guest Star and provider-neutral custom-event context regressions. Tests added, not executed.


## 2026-12-27 — Enable nested event-field interpolation in action templates
- Execution value lookup now supports case-sensitive dotted object paths and bounded numeric list indexes after exact-name lookup. Variable roots retain precedence over argument roots, exact dotted names remain compatible, and explicit nested null values remain distinguishable from missing paths.
- Added regressions for nested Twitch event payloads, participant arrays, precedence, null handling and template interpolation. Tests added, not executed.


## 2026-12-27 — Add nested event-field picker to action templates
- Added an in-editor event-field helper to chat send/reply, log and file-write templates. It documents dotted paths and numeric array indexes, offers one-click insertion for common chat, Guest Star, Shared Chat and metadata fields, and retains cursor selection when inserting.
- Added a dashboard contract regression for the picker and its insertion behavior. Test added, not executed.


## 2026-12-27 — Make action template suggestions trigger-aware
- Replaced the generic example list with suggestions derived from the action's enabled trigger types. Chat, Guest Star, Shared Chat, polls, predictions, Hype Train, goals, charity, channel updates and shoutouts now expose relevant nested paths, while canonical event metadata remains available for every trigger.
- Disabled triggers do not contribute fields; actions without an enabled event trigger receive a clear empty-state explanation. Added a focused dashboard contract test. Test added, not executed.


## 2026-12-27 — Source template suggestions from the native trigger catalogue
- Added `template_fields` metadata to supported chat and Twitch channel trigger definitions. The dashboard now derives its nested event-field insertion suggestions from the same API catalogue used to configure triggers, removing the duplicated hard-coded trigger schema from the editor.
- Added a UI contract regression covering the published schemas and catalogue-driven lookup. Test added, not executed.


## 2026-12-27 — Expand catalogue-backed template fields across runtime triggers
- Corrected the template schema placement so `template_fields` is a top-level trigger property (the dashboard's catalogue lookup contract), rather than accidentally nesting it inside the Platform filter field. Existing chat and Twitch channel schemas now become discoverable.
- Added field suggestions for moderation, stream markers, cheers, raids, chat notices/moderation, reward redemptions, ad breaks, stream lifecycle, quotes, variables, OBS, timers, file watchers and custom events.
- Added catalogue structure and coverage regressions. Tests added, not executed.


## 2026-12-27 — Align template suggestions with the actual action event context
- Corrected Twitch template paths to resolve from `event.*`, matching the trigger router's execution argument shape (the normalized EventSub `data` object is already the event root). Catalogue snapshots now deep-copy template-field pairs so callers cannot mutate shared schema constants.
- Added regressions for path roots, detached schema snapshots and the catalogue API response. Tests added, not executed.


## 2026-12-27 — Add searchable event-field preview to action templates
- Replaced the long insert-button list with a searchable live field preview showing each field's group, human-readable description and exact nested path. Filtering matches path, description and trigger group; insertion retains the existing selection-aware template behavior and accessible button labels.
- Added a dashboard contract regression. Test added, not executed.


## 2026-12-27 — Show sample values in event template field preview
- Added concise illustrative values beside catalogue-backed event paths, including chat, Guest Star, Shared Chat, polls, stream lifecycle, moderation, rewards and runtime events. Unknown fields receive readable fallback examples; examples are explicitly marked as illustrative, never presented as live event data.
- Added dashboard contract coverage for sample generation and its explanatory label. Test added, not executed.


## 2026-12-27 — Add complete sample event payload previews
- Added an expandable JSON preview for each enabled catalogue-backed trigger. The selected trigger's `template_fields` are assembled into nested objects and numeric array indexes, with representative typed values and prototype-pollution path guards. Switching the trigger refreshes the sample.
- Clearly labels generated payloads as illustrative, not live captured events. Added dashboard contract coverage. Test added, not executed.


## 2026-12-27 — Add interactive sample event template tester
- Added a tester beside the sample payload preview for chat/log/file templates. It resolves bounded dotted paths and numeric array indexes against the selected illustrative event payload and event metadata, formats scalar values like the runtime, and reports unknown or unsupported paths without silently substituting empty values.
- Test output distinguishes complete sample results from incomplete previews and labels results as illustrative. Added dashboard contract regression. Test added, not executed.


## 2026-12-27 — Validate event template paths before saving action definitions
- Added client-side validation for `${event.*}` and `${event_meta.*}` references in action sub-actions against the union of template fields from that action's enabled trigger catalogue entries. Parent paths remain valid when they contain known nested fields; disabled or unrelated triggers cannot authorize a field.
- Single-action Save and Save All now stop before issuing write requests when a referenced event path is unknown, with actionable errors identifying the invalid paths. Other runtime variable namespaces remain unaffected.
- Added dashboard contract regressions for trigger-aware validation and Save All preflight. Tests added, not executed.


## 2026-12-27 — Add maximum viewer filters to Twitch shoutouts
- Extended native shoutout triggers with an inclusive `maximum_viewers` bound alongside `minimum_viewers`. Both bounds are range-validated, and reversed ranges fail closed.
- Added regression coverage for inclusive boundaries, out-of-range events, invalid values and reversed bounds. Tests added, not executed.


## 2026-12-27 — Add maximum Hype Train thresholds
- Native Twitch Hype Train triggers now support inclusive `maximum_level` and `maximum_total` filters alongside their minimum thresholds.
- Added validation for numeric bounds and reversed ranges, plus regression tests for boundary matches and rejected events/configurations. Tests added, not executed.
- Native chat-message moderation triggers now support exact Twitch target display-name matching alongside user ID/login filters. Matching is case-insensitive; missing, malformed, empty and mismatched names fail closed. Added focused regression coverage. Tests added, not executed.
- Native Twitch moderator, VIP and Shield Mode triggers now accept exact display-name filters for the affected user/moderator identity. Comparisons are case-insensitive and missing or malformed names fail closed. Added focused regression coverage; tests not executed.
- Added display-name filters for Twitch Guest Star guest identity and Shared Chat host/participant identities. Matching is case-insensitive; configured names must be valid and present in the event payload. Added focused regression tests; not executed.
- Completed moderator display-name filter parity for Twitch ban/unban and shoutout triggers, complementing the existing target/source identity filters. Exact case-insensitive comparisons use the shared fail-closed identity validator. Added focused regression tests; not executed.
- Added native Twitch charity donor display-name filtering. Donor ID, login and display name now share the same exact case-insensitive identity validation and remain scoped to donation events. Added regression coverage; not executed.
- Added native Twitch Hype Train contribution display-name filtering. Contributor names are validated in payloads and matched case-insensitively on the same contribution as any configured user/type/total constraints. Added focused regression coverage; not executed.
- Added broadcaster identity filters to native Twitch channel-update triggers: broadcaster user ID, login and display name. All three use the shared fail-closed identity matcher; display-name matching is case-insensitive. Added focused regression tests; not executed.
- Added broadcaster ID, login and display-name filters to native Twitch stream online/offline triggers using the shared identity matcher. Added regression tests for matches, mismatches and missing display names; not executed.
- Added broadcaster and requester identity filters to native Twitch ad-break triggers (ID, login and display name). Both identity sets use shared fail-closed matching; automatic ad breaks cannot satisfy configured requester filters without requester identity data. Added focused regression tests; not executed.
- Added broadcaster and marker-creator identity filters to native Twitch stream-marker triggers (ID, login and display name), with shared fail-closed identity matching. Added focused regression tests; not executed.
- Added broadcaster identity filters to native Twitch poll and prediction lifecycle triggers (user ID, login and display name). Both use the shared fail-closed matcher with case-insensitive login/display-name comparisons. Added focused regression tests; not executed.
- Added broadcaster ID, login and display-name filters across native Twitch charity campaign lifecycle and donation triggers. Filters use shared fail-closed identity matching; added campaign regression tests. Not executed.
- Completed broadcaster identity filter parity for native Twitch Hype Train and goal triggers (ID, login, display name). Extended trigger allowlists and used the shared fail-closed matcher; updated the goal fixture to include its required broadcaster identity. Added focused regression tests; not executed.
- Added broadcaster ID, login and display-name filters to native Twitch follow and subscription triggers, alongside their existing follower/subscriber identity filters. Updated focused fixtures to include required broadcaster identity and added matching/mismatch regression coverage; tests not executed.
- Fixed native Twitch cheer trigger configuration parity: broadcaster ID, login and display-name filters are now accepted by the strict allowlist (the runtime matcher already enforced them). Updated an existing identity fixture with the required broadcaster payload and added explicit broadcaster matching/mismatch tests. Tests not executed.
- Added target-user display-name filters to native Twitch chat message-delete and clear-user-messages triggers. Strict allowlists, payload validation and shared case-insensitive identity matching now include target_user_name; added focused matching/mismatch regression tests. Not executed.
- Completed Twitch unban-request moderator identity parity: moderator_user_name is now accepted by the strict trigger allowlist and participates in the resolve-only moderator ID/login/display-name matcher. Added case-insensitive match, mismatch and create-event fail-closed regression tests. Not executed.
- Added broadcaster ID/login/display-name and suspicious-user ID/login/display-name filters to native Twitch suspicious-user triggers. Strict allowlist and shared fail-closed matcher now cover both identities, including case-insensitive login/display-name matching. Added focused regression tests; not executed.
- Added broadcaster and affected-viewer identity filters to native Twitch AutoMod hold/update triggers (ID, login, display name). Extended strict allowlist and reused the fail-closed matcher; added focused regression coverage for hold event matching and rejection. Tests not executed.
- Added native Twitch warning broadcaster, warned-user and acknowledging-moderator identity filters (ID/login/display name). Moderator filters are scoped to acknowledgement events; strict allowlist and shared fail-closed matcher enforce the filters. Added match/mismatch and send-event scope tests; not executed.

## 2026-12-28 — Route normalized Twitch events into native dispatch
- Added a normalized-event handoff for Twitch chat commands, reward redemptions and redemption status transitions. It revalidates broadcaster/account identity, preserves EventSub delivery identity for chat/status, and retains redemption-ID deduplication for reward execution. Unsupported and malformed events fail closed; status transitions update storage without entering the action queue.
- Added focused router coverage for chat dispatch, redemption deduplication, status-only synchronization, broadcaster mismatch and malformed/unsupported events. Tests added, not executed.
- Connected the normalized-event handoff to the live headless Twitch EventSub consumer. Chat commands and reward creations now enter native dispatch through the shared router under the runtime-generation fence; redemption status updates synchronize through the same router without action execution. Existing action-event routing remains intact.
- Added headless runtime regression coverage for normalized chat command, reward redemption, and status-only redemption-update routing, including generation propagation and status-store handoff.



## 2026-12-28 — Atomic native-action Save All
- Replaced sequential per-action Save All writes with one revision-checked bulk endpoint. The store validates every draft and duplicate ID before a single atomic persistence operation; stale revisions and invalid drafts leave the entire saved collection untouched.
- Dashboard Save All now submits one request, advances one store revision, reconciles edits made while the request is in flight, and reports revision conflicts separately from uncertain storage failures (prompting a refresh before retry). Added store and API/dashboard contract regressions. Tests added, not executed.

## 2026-12-28 — Safe Commands & Redeems history export
- Hardened dispatch-history CSV export against spreadsheet formula injection. Provider-derived and persisted text fields are now neutralized before CSV quoting, matching the Twitch redemption export safety boundary.
- Added a focused dashboard contract test for formula neutralization and CSV quoting.
\n## 2026-12-28 — Honor native Twitch runtime admission results\n- The Twitch provider adapter now treats an explicit `False` callback result as rejected admission instead of acknowledging the EventSub delivery. Redemption events release their pending reservation and remain retryable; other normalized events also propagate rejection. Legacy callbacks returning `None` remain compatible. Added focused retry and non-redemption regressions. Tests added, not executed.\n\n## 2026-12-28 — Cover rejected Twitch redemption status updates\n- Extended native Twitch admission regressions to verify that an explicitly rejected redemption status update is not persisted or marked delivered, preserving EventSub retry semantics for both creation and update notifications. Test added, not executed.\n
## 2026-12-28 — Preserve Twitch lifecycle reporting across failed shutdown

- The adapter now retains its ProviderRegistry lifecycle reporter when EventSub refuses to stop, allowing a later disconnect retry to report the final registered state instead of silently losing lifecycle updates. Added a focused retry regression. Test added, not executed.

## 2026-12-28 — Preserve Twitch lifecycle reporting when EventSub startup fails

- Keep the operation-bound ProviderRegistry reporter attached until EventSub successfully starts. A synchronous transport startup failure no longer drops the reporter before the registry can retry or surface the failed lifecycle operation. Added a focused regression test; not executed.


## 2026-12-28 — Harden Twitch EventSub reconnect URL parsing

- Restrict Twitch-provided reconnect URLs to printable ASCII before URL parsing and socket creation. This rejects Unicode whitespace and confusable path/host characters that can be interpreted inconsistently by URL and WebSocket libraries while retaining valid opaque Twitch query tokens.
- Added focused regressions for Unicode whitespace and full-width path characters. Tests added, not executed.


## 2026-12-28 — Complete Twitch subscription revocation coverage

- Added chat-clear, chat-message-delete and warning contracts to the EventSub revocation allowlist. These event types were already mapped to optional health families, but were silently discarded before classification, leaving dashboard subscription health stale after Twitch revoked them.
- Added regression coverage asserting each revocation updates its optional family and does not degrade required chat status. Tests added, not executed.

## 2026-12-28 — Fence reconnect signals to the candidate EventSub socket

- Reconnect URLs received from the retiring WebSocket are now ignored during best-effort handoff reads; only the candidate socket can redirect the worker to another reconnect endpoint. Added stale/current socket regression coverage; tests not executed.

## 2026-12-28 — Make manual EventSub recovery resilient to clock failures

- Manual required-chat and optional-subscription retry scheduling now validates one finite monotonic timestamp and returns a bounded `clock_unavailable` result instead of leaking injected clock exceptions or poisoning retry deadlines. Added focused regression tests; tests not executed.

## 2026-12-28 — Harden background EventSub subscription recovery clock handling

- Optional-subscription recovery now fails closed when its scheduler clock raises or returns a non-finite/invalid value, before claiming any retry work. It reuses the validated scheduler timestamp for recovery start and falls back to that timestamp if the completion clock fails, ensuring claimed retries can still be published and released.
- Required-chat background recovery now applies the same finite-clock guard before claiming its single-flight slot and uses the last validated timestamp if completion-time clock reads fail. Added focused tests for raising and non-finite clocks across both recovery paths. Tests added, not executed.


## 2026-12-28 — Unify dashboard and runtime Native Action stores

- Injected the dashboard-owned action definition, file-watcher, execution-history, and moderation-audit stores into the headless runtime. Dashboard edits and runtime dispatch/history/audit operations now share the same in-memory instances instead of independently caching the same JSON files.
- Added a focused runtime identity regression, including the stores passed into NativeActionService. Test added, not executed.


## 2026-12-28 — Share command/redeem event-roll state

- Wired the dashboard-owned event-roll store into the headless dispatch service so dashboard roll inspection and live command/redeem dispatch use the same in-memory state.
- Added a focused store-identity regression. Test added, not executed.


## 2026-12-28 — Register missing Core numeric executors

- Registered the existing Negate and Square Root implementations in the Core executor allowlist. Both operations were already accepted by action validation and had regression tests, but were absent from the runtime registry, causing valid workflows to fail as unsupported.
- Existing focused execution and registry tests cover successful and invalid inputs. Tests not executed.


## 2026-12-28 — Restore typed Twitch events from rejected-delivery queue

- Fixed a critical retry-path contract mismatch: EventSub callbacks receive `NormalizedEvent` objects, but the durable queue accepted only dictionaries and replayed dictionaries. Rejected Twitch notifications were therefore silently dropped instead of retained. The queue now stores a bounded JSON record and reconstructs the original `NormalizedEvent` before retry callbacks.
- Added a focused regression covering event type, payload and provider-scoped delivery identity across retry. Test added, not executed.


## 2026-12-28 — Harden EventSub retry record envelopes

- Namespaced durable retry records with explicit mapping/normalized-event kinds. This prevents ordinary application dictionaries containing reserved-looking keys from being misinterpreted as typed events during retry, while preserving compatibility with pre-envelope persisted mapping records.
- Added regression coverage for reserved-key collisions and legacy records. Tests added, not executed.


## 2026-12-28 — Clarify terminal EventSub deduplication policy

- Updated the client initialization comment to match the implemented delivery contract: successful admissions and ambiguous callback exceptions are terminal/deduplicated, while explicit `False` rejections remain locally retryable. No runtime behavior changed; focused retry regressions were added in the preceding milestone and tests remain unexecuted.


## 2026-12-28 — Initial EventSub callback failure regression

- Added a focused regression that exercises the real notification frame handler: an initial callback exception is recorded as rejected/ambiguous, its delivery identity and fingerprint are remembered, and a duplicate notification is suppressed without invoking the callback again.
- Expanded the focused test fixture with the rejection and duplicate counters required by the handler. Tests were added but not executed in this connector-only environment.

- Extended the restart-recovery regression fixture to verify persisted terminal delivery fingerprints are restored into the deduplication cache after process startup.

## 2026-12-28 — Verify terminal EventSub fingerprints across a real persistence cycle

- Added an integration-style regression that writes a terminal delivery fingerprint through the production atomic history writer, constructs a fresh client from that file, and verifies the fingerprint is restored. This closes the gap between isolated cache and loader tests.
- Test added, not executed in the connector-only environment.

## 2026-12-28 — Enforce Twitch chat message length at the provider boundary

- Native Twitch event mapping now rejects normalized chat payloads exceeding Twitch's 500-character message limit before they enter runtime command/action dispatch. Exactly 500 characters remain valid; Unicode regression cases ensure the boundary is character-based rather than an accidental UTF-8 byte limit.
- Added focused boundary tests. Tests added, not executed in the connector-only workflow.

## 2026-12-28 — Redact viewer-supplied URLs and email addresses in native Twitch dispatch

- Native Twitch command arguments and reward redemption input now normalize whitespace and replace URLs/email addresses before they enter templates, AI prompts, dispatch history or action handlers. Provider identity and non-text metadata remain unchanged.
- Added a focused command-dispatch regression. Tests added, not executed in the connector-only workflow.

## 2026-12-28 — Correct Twitch viewer-input redaction patterns

- Fixed over-escaped URL and email regular expressions in the shared command/redeem input normalizer. The sanitizer now matches actual whitespace boundaries and email delimiters, so the existing chat-command and reward-redemption redaction paths replace viewer links and email addresses as intended.
- Existing focused regressions cover both native Twitch command arguments and reward redemption input. Tests not executed in this connector-only workflow.

## 2026-12-28 — Redact bare-domain links in Twitch viewer input

- Extended the shared command/redeem input normalizer to redact common bare domains and optional paths (for example, example.org/path) in addition to scheme-prefixed and www links. Email redaction remains a separate pass so email domains are not misclassified as links.
- Expanded the native Twitch reward regression to cover bare-domain URLs. Test added, not executed.

## 2026-12-28 — Recover bulk redemption controls after unexpected client failures

- Wrapped the bulk fulfil/cancel workflow in a guaranteed cleanup path. Unexpected errors now restore the busy state and re-enable visible-row selection controls instead of leaving the redemption panel permanently locked; the UI also warns operators to inspect remote state before retrying.
- JavaScript verification was not run in this remote-only workflow.

## 2026-12-28 — Separate command/redeem chat output from Native Action enablement

- Native command and reward responses now use the shared Twitch output boundary without requiring the separate Native Action execution switch. Chat-output, offline, emergency-stop, provider, and runtime-generation interlocks remain enforced. Native Actions retain their existing execution-switch requirement. Focused runtime tests not executed in this remote-only workflow.

## 2026-12-28 — Command output authorization regression coverage

- Added a runtime-boundary regression proving native command/redeem chat can be delivered when Native Action execution is disabled, while chat output remains enabled. Updated two command-dispatch test doubles for the explicit authorization mode argument. Tests added but not executed in this remote-only workflow.
- Commands/Redeems preview: expose Twitch Founder badge as a selectable viewer role; runtime permission policy treats founders as subscribers, so offline eligibility previews can model that real role accurately.

## 2026-12-28 — Enforce the exact Twitch OAuth transaction expiry boundary

- OAuth PKCE transactions now expire when the clock reaches `expires_at`, not one second later. Updated both callback consumption and pending-transaction pruning so equality is consistently expired.
- Added a regression proving a transaction cannot be consumed at its exact 600-second expiry instant. Test added, not executed in the remote-only workflow.

## 2026-12-28 — Keep partial Twitch moderator grants reauthorizable

- Fixed the moderation OAuth dashboard button: because moderator permissions are intentionally optional per Native Action, its previous check of the empty mandatory-scope list disabled reauthorization even when requested moderator permissions were missing. The button now remains available until all requested moderator scopes are granted.
- Added a focused dashboard regression test. Not executed in the remote-only workflow.


## 2026-12-28 — Require a singular Twitch EventSub subscription acknowledgement

- EventSub subscription creation now rejects empty or multi-record success payloads and malformed record containers before interpreting an acknowledgement. This prevents a malformed Helix response from being mistaken for a confirmed single-subscription create.
- Added focused regressions for zero and multiple acknowledgement records, including response cleanup. Tests added but not executed in the remote-only workflow.


## 2026-12-28 — Restore command/redeem dispatch module importability

- Corrected an indentation regression in the bare-domain redaction branch so `command_redeem_dispatch.py` parses and its dispatch/context validation functions can be imported. The additional bare-domain redaction remains limited to free-text message and display fields.
- Static syntax verification was not run in this remote-only workflow.


## 2026-12-28 — Resolve Streamer.bot commands by canonical resource identity

- Updated the shared command-profile resolver to use the documented `Command.Triggered` resource ID against canonical `streamerbot:command:<id>` profile IDs whenever the event supplies an ID. A supplied but unmatched ID now fails closed instead of falling back to a potentially misleading command label; label matching remains available for ID-less legacy events.
- Added regressions for ID precedence and mismatch rejection. Tests not executed in this remote-only workflow.


## 2026-12-28 — Validate native command discovery identity at the protocol boundary

- Streamer.bot GetCommands discovery now requires a bounded nonempty command name, validates provider IDs against the canonical profile identity alphabet, and rejects case-insensitive duplicate provider IDs. Invalid catalogs are marked unavailable during capability discovery rather than being treated as usable and failing later during event correlation.
- Added focused discovery validation regressions for valid ID-less legacy entries, missing names, malformed IDs and duplicate IDs. Tests added, not executed in this remote-only workflow.


## 2026-12-28 — Validate saved profiles in native command observation

- Native Streamer.bot command observation now validates the uniquely matched saved profile against the dispatch schema before reporting it as correlated. Invalid drafts are surfaced as `invalid_profile` rather than a false-ready match; profile snapshots are bounded to the same 2,000-entry runtime limit.
- Added focused regressions for invalid matching drafts and oversized profile collections. Tests added, not executed in the connector-only workflow.


## 2026-12-28 — Gate native subscriptions on dispatch-ready profiles

- Live Streamer.bot subscription planning now validates enabled command profiles with the same profile schema used by dispatch before adding `Command.Triggered`. Invalid drafts cannot trigger unnecessary native subscriptions. Canonical provider IDs remain authoritative; legacy name fallback is restricted to genuinely legacy-scoped profiles.
- Added focused regressions for invalid matching drafts and prevention of name-based fallback overriding a mismatched canonical identity. Tests added, not executed in the connector-only workflow.


## 2026-12-28 — Keep profile saves successful when subscription refresh scheduling fails

- Command/redeem profile mutations already request native subscription reconciliation after durable writes. Hardened the scheduling boundary so a thread/discovery scheduling failure is logged and reported as not scheduled, without converting an already-committed profile save into an HTTP error that could prompt unsafe stale-revision retries.
- Added focused tests for disconnected, connected, and scheduling-failure paths. Tests not executed in this remote-only workflow.


## 2026-12-28 — Recover transient native command subscription failures

- Added an automatic retry for failed native command subscription reconciliation after successful capability discovery. Retries use capped exponential backoff (5–60 seconds), are tied to the exact active provider adapter, and stop scheduling when the runtime stops or the provider changes.
- A successful reconciliation resets the backoff. Capability discovery failures remain non-retrying to avoid tight loops against unsupported APIs.
- Added focused runtime tests for retry scheduling, backoff cap, and stale-provider rejection. Tests not executed in this remote-only workflow.


## 2026-12-28 — Cancel native command retries during runtime shutdown

- Runtime shutdown now clears the bounded command-subscription retry backoff and cancels its pending timer as soon as the stop fence is published. A delayed retry from the previous provider session can no longer linger into a subsequent Start; the callback's existing provider/stop checks remain a second fence.
- Added focused timer-reset regression coverage. Tests not executed in the connector-only workflow.


## 2026-12-28 — Supervise Twitch redemption overflow recovery

- Wired the existing bounded Helix overflow-recovery scan into each successful native Twitch redemption reconciliation cycle. The scan is a no-op unless EventSub diagnostics report redemption-add admission overflow, and its result is exposed alongside the reconciliation health result. This makes the previously implemented recovery path operational without manual invocation.
- Added focused coverage that the supervised loop invokes the recovery scan and records its result. Tests not executed in this connector-only workflow.


## 2026-12-28 — Verify idempotent replay after checkpoint-clear failure

- Added a focused regression proving that if the local reconciliation checkpoint cannot be cleared after Helix results are durably applied, the next run safely replays the same batch, records it as unchanged, and clears the checkpoint without applying a duplicate transition.
- Test added; execution remains pending in the remote-only workflow.


## 2026-12-28 — Respect shutdown between Twitch recovery stages

- The redemption recovery worker now checks its stop fence before each independent recovery operation. If disconnect begins during overflow-history recovery, it does not launch pending-delivery retries or a Helix reconciliation pass afterward.
- Added a focused regression for shutdown during overflow recovery. Tests added, not executed.


## 2026-12-28 — Restore suspicious-user subscription reconciliation

- Fixed the native EventSub client method declaration so the existing moderator-scoped suspicious-user reconciliation call and regression test resolve the intended `subscribe_suspicious_users` API. This restores runtime subscription setup for the feature; tests not executed in the connector-only workflow.
\n\n## 2026-12-28 — Validate Native Action condition configuration\n\n- Condition execution now rejects non-string/empty operators and non-boolean auto-type settings before operator dispatch. This prevents unhashable malformed operators from escaping set-membership checks and ensures invalid drafts fail closed rather than silently switching comparison modes. Added focused regression cases. Tests added, not executed.\n\n\n## 2026-12-28 — Validate Native Action group branch flags\n\n- Sequential and random groups now validate every child branch's mapping shape and exact boolean enabled flag before execution/filtering. Malformed flags can no longer silently disable branches or evade random-group validation. Added focused regressions for both group modes. Tests added, not executed.\n

## 2026-12-28 — Bound skipped Native Action branch traversal

- Flow-stop and loop-control skip recording now traverses nested branches iteratively and caps emitted skipped-step history to the remaining action step budget. Malformed non-string identifiers/types are normalized safely rather than stringifying arbitrary objects. Added a 1,500-level nested-branch regression with a bounded history assertion. Test added, not executed.


## 2026-12-28 — Validate Native Action progress labels

- Progress events now accept step IDs, names, and action IDs only when they are strings, avoiding arbitrary object stringification in the execution worker. Added a regression using labels whose string conversion raises. Test added, not executed.


## 2026-12-28 — Validate Native Action executor outcomes

- Executor result envelopes now require an exact boolean result-publication flag and a string-or-null error field before outcome dispatch. Malformed extension results fail with a structured error instead of invoking arbitrary truthiness behavior. Added focused regression coverage. Tests added, not executed.


## 2026-12-28 — Reject cyclic Native Action result payloads cleanly

- Result publication now treats recursion exhaustion during JSON validation as an invalid result payload, preserving the existing invocation scope instead of reporting an executor crash. Added a cyclic-list regression asserting the prior `last_result` remains unchanged. Test added, not executed.


## 2026-12-28 — Isolate nested Native Action control flow

- Child execution contexts now share the root execution budget and inherited authorization/telemetry hooks while receiving independent loop-frame and stop-flow state. Nested flow-stop and loop-control signals can no longer leak into or mutate the caller's active workflow.
- Added focused context-isolation coverage for shared budget/hooks and independent control-flow state. Test added, not executed.


## 2026-12-28 — Validate shared nested execution budgets

- Added fail-closed validation for inherited Native Action execution budgets, including deadline, step/depth limits, counter integrity, and action-stack identities. Corrupt or wrong-type metadata is rejected before execution rather than crashing nested dispatch or weakening resource limits.
- Added focused regression tests for corrupted budget fields. Tests added, not executed.

## 2026-12-28 — Restore Native Action invocation stack integrity

- Each action invocation now snapshots its caller stack and restores the original stack frame in `finally`, even if an executor mutates shared budget metadata. The post-execution budget is revalidated and corrupted state produces a structured failure. Added a focused regression for executor-driven stack corruption. Test added, not executed.

## 2026-12-28 — Guarantee Native Action root-scope cleanup

- Root-owned execution-budget and stop-flow metadata are now released from a `finally` block. Unexpected failures escaping sequence processing become a bounded failed result instead of leaving stale invocation state attached to a reusable context. Added a focused cleanup regression. Test added, not executed.


## 2026-12-28 — Reset root Native Action loop-control scope

- Root action invocations now begin with fresh loop-control frames and clear that root-owned state on every exit. Reusing an execution context cannot inherit stale `break`/`continue` signals from a previous or aborted run.
- Added focused tests for stale-frame isolation and cleanup after unexpected sequence failure. Tests added, not executed.


## 2026-12-28 — Add Native Action variable-existence lookup

- Added `core.variables.exists`, a side-effect-free invocation-scope operation that writes an exact boolean to a named execution variable and publishes a structured `{name, exists}` result. Missing variables deterministically write `false`; zero/false/empty values still count as existing.
- Exposed the operation in the definition allowlist and dashboard editor palette with dedicated help text. Added runtime and editor regression tests. Tests added, not executed in the remote-only workflow.


## 2026-12-28 — Add Native Action variable type inspection

- Added `core.variables.get-type` with deterministic labels for missing, null, boolean, number, string, array, object, and other values. Python booleans are explicitly distinguished from numbers. The type label is written to a destination execution variable and included in a structured result.
- Added the operation to the definition allowlist and dashboard palette/editor, with regression tests for boolean-vs-number and missing-value behavior. Tests added, not executed in the remote-only workflow.


## 2026-12-28 — Add Native Action variable deletion

- Added `core.variables.delete` to remove a value from the current invocation scope without mutating inherited parent scopes. The step publishes whether a local value was removed, so deleting an inherited-only name is a safe no-op.
- Registered the operation in the definition allowlist and added focused runtime and definition regressions. Tests added, not executed in the remote-only workflow.


## 2026-12-28 — Expose Native Action variable deletion in the dashboard

- Added a dedicated editor for `core.variables.delete`, including the variable-name field and explicit current-scope/inherited-scope behavior. Added discoverable palette entry and contextual help.
- Added dashboard source regression coverage. Test added, not executed in the remote-only workflow.


## 2026-12-28 — Complete the execution-variable clear editor

- Added a no-configuration dashboard editor for `core.variables.clear`, with explicit scope behavior so users understand that only variables created in the current invocation are removed and inherited values remain available.
- Added dashboard source regression coverage. Test added, not executed in the remote-only workflow.


## 2026-12-28 — Complete the invocation-argument clear editor

- Added a no-configuration dashboard editor for `core.arguments.clear-arguments`, documenting that only the current invocation frame is cleared and inherited arguments remain accessible.
- Added dashboard source regression coverage. Test added, not executed in the remote-only workflow.


## 2026-12-28 — Add Native Action invocation-argument existence check

- Added `core.arguments.exists`, which checks the current/inherited invocation argument frames, stores a boolean in an execution variable and publishes `{name, exists}`.
- Registered the action in the definition allowlist and exposed its editor/palette entry with focused runtime, definition and dashboard regression coverage. Tests added, not executed.


## 2026-12-28 — Add Native Action invocation-argument type lookup

- Added `core.arguments.get-type`, distinguishing missing, null, boolean, number, string, array, object and other values without confusing booleans with numbers.
- Registered the action, added its dashboard editor/palette/help and regression coverage for runtime, definition and dashboard. Tests added, not executed.


## 2026-12-28 — Add argument-to-variable transfer

- Added `core.arguments.to-variable` to copy a current/inherited invocation argument into an execution variable. Missing sources deterministically clear the destination to an empty string; structured results report source presence.
- Added definition registration, a dedicated dashboard editor/palette/help and focused regression coverage. Tests added, not executed.


## 2026-12-28 — Add Native Action argument fallback lookup

- Added `core.arguments.get-or-default`, preserving any present argument (including null, false, zero and empty string) and using a JSON fallback only when absent.
- Added definition registration, a dedicated dashboard editor/palette/help and focused runtime, definition and dashboard regression coverage. Tests added, not executed.


## 2026-12-28 — Add variable-to-argument transfer

- Added `core.variables.to-argument`, copying current/inherited execution variables into the current invocation argument frame. Missing sources deterministically write an empty string and the result reports source presence.
- Added definition registration, dashboard editor/palette/help and focused runtime, definition and dashboard regression coverage. Tests added, not executed.


## 2026-12-28 — Add argument-to-variable transfer

- Added `core.arguments.to-variable`, copying current/inherited invocation arguments into the current execution variable scope. Missing arguments deterministically write an empty string and the result reports source presence.
- Added definition registration, dashboard editor/palette/help and focused runtime, definition and dashboard regression coverage. Tests added, not executed.


## 2026-12-28 — Add argument get-or-empty operation

- Added `core.arguments.get-or-empty`, a compact lookup operation that preserves present invocation argument values and writes an empty string only when the argument is absent.
- Added definition registration, dashboard editor/palette/help and focused runtime, definition and dashboard regression coverage. Tests added, not executed.


## 2026-12-28 — Add argument copy with JSON fallback

- Added `core.arguments.copy-or-default`, copying an invocation argument into an execution variable while applying a configured JSON fallback only when the argument is absent. Existing null, false, zero and empty-string values remain intact.
- Added definition registration, dashboard JSON editor/palette/help and focused runtime, definition and dashboard regression coverage. Tests added, not executed.


## 2026-12-28 — Add variable get-or-default operation

- Added `core.variables.get-or-default`, copying a current/inherited execution variable into a destination and applying a JSON fallback only when the source is absent. Existing null, false, zero and empty-string values remain intact.
- Added definition registration, dashboard JSON editor/palette/help and focused runtime, definition and dashboard regression coverage. Tests added, not executed.

## 2026-12-28 — Require plain profile records for Twitch chat command resolution

- Native Twitch chat command matching now ignores custom dictionary subclasses before inspecting profile fields, matching the strict record boundary already applied to reward resolution. Added a regression proving custom mapping methods are never invoked and no event is queued. Test added; not executed in the remote-only workflow.

## 2026-12-28 — Enforce exact profile identity strings at Twitch resolution

- Native Twitch command and reward profile matching now requires plain strings for profile kind and canonical ID; command display names also require plain strings. String subclasses cannot influence identity comparisons or matching. Added focused command/reward regression coverage. Tests added, not executed in the remote-only workflow.

## 2026-12-28 — Enforce enabled profiles at dispatch admission

- Native dispatch now rejects disabled command/redeem profiles at the final admission boundary, including direct submissions and native Twitch event paths. This prevents a disabled profile from executing even if an upstream resolver or caller supplies it.
- Added regression coverage for disabled Twitch chat-command and reward profiles; tests added, not executed in the remote-only workflow.

## 2026-12-28 — Require plain records at native dispatch admission

- The final dispatch boundary now accepts only exact built-in dictionaries for profiles and event contexts. Custom mapping subclasses are rejected before their overridden methods can execute, covering direct callers as well as provider paths.
- Added regression coverage for hostile profile/context mapping subclasses; tests added, not executed in the remote-only workflow.


## 2026-12-28 — Harden Twitch chat role badge records

- Twitch chat role normalization now accepts only exact built-in badge lists, dictionaries and string identity fields. Custom container/string subclasses are rejected before badge methods or values can influence permission roles.
- Added regression coverage for hostile badge containers and identity subclasses. Tests added, not executed in the remote-only workflow.


## 2026-12-28 — Clean Native Action definition catalog

- Removed repeated `core.json.object-values`, `core.arguments.to-variable`, and `core.variables.delete` entries from the allowed sub-action type catalog. The catalog now has one declaration per supported operation; runtime behavior is unchanged.


## 2026-12-28 — Guard Core executor catalog alignment

- Extended the Core executor registry regression to assert every registered executor type is accepted by the persisted action-definition allowlist. Future runtime additions can no longer become silently unusable when definitions are validated.
- Regression added; not executed in the remote GitHub editing workflow.


## 2026-12-28 — Native JSON object action editors

- Added dedicated dashboard configuration controls for Object Keys, Object Values, Object Size, and Object Has Key. These common JSON operations no longer require users to edit raw sub-action configuration JSON; editor field names match the runtime contracts.
- Dashboard JavaScript syntax/runtime checks were not available in the remote GitHub editing workflow.


## 2026-12-28 — Expanded Native JSON action editors

- Added dedicated dashboard editors for object entries/from-entries, merge/defaults, pick/omit keys, rename-key, and JSON path get/set/delete. The forms serialize the exact runtime configuration keys and parse JSON values before applying draft changes.
- Browser-level validation was not run in the remote GitHub editing workflow.


## 2026-12-28 — Complete dedicated Core text action editors

- Added dashboard controls for Text Transform, Split, Join, Contains, Starts With, Ends With, Length, Slice, and Pad. These forms now emit the runtime's exact configuration keys and typed numeric/boolean options rather than falling back to raw JSON.
- Isolated JavaScript syntax check of the newly added text-editor branch passed. Full browser integration and project tests remain outstanding.


## 2026-12-28 — Guard Native Action dashboard editor coverage

- Added a Node built-in test that compares Core executor registrations with action-editor coverage and asserts dedicated JSON/text editor operations and their configuration keys remain represented.
- The test source passed a JavaScript syntax check; the remote source scan found all 79 registered Core executor types represented in the editor. The Node test runner itself was not executed in this remote-only workflow.


## 2026-12-28 — Validate permission policy at dispatch admission

- `DispatchGate` now independently validates permission policies against the supported exact-string set before calling the permission resolver. Malformed values (including list/dict/bool subclasses or unsupported role names) fail with `invalid_policy` and never reach authorization code, even when callers bypass profile normalization.
- Added regressions for malformed policy values and all supported policies. Tests added; not executed in the remote GitHub editing workflow.


## 2026-12-28 — Enforce exact dispatch authorization records

- `DispatchGate` now rejects custom `dict` subclasses for profiles and contexts before invoking mapping accessors. Profile identity validation applies the same exact-record requirement, preventing hostile mapping overrides from influencing permission checks or cooldown identity.
- Added regression coverage for hostile profile/context mappings and confirmed normal built-in dictionary dispatch remains covered. Tests added but not executed in the remote GitHub editing workflow.


## 2026-12-28 — Validate reaction mode at dispatch admission

- The final dispatch gate now validates reaction mode against the supported `ai_prompt`, `fixed_template`, `built_in`, and `observe_only` values using exact built-in strings. Unsupported values and hostile objects fail closed before authorization or cooldown reservation.
- Added regression coverage for unsupported modes, non-string/hostile values, and all dispatchable modes. Tests added but not executed remotely.


## 2026-12-28 — Bound exact numeric dispatch policies

- Final reservation and read-only inspection now require built-in integer cooldowns in the documented 0–86400 second range and built-in integer rate limits in the 1–120 range. Integer subclasses, booleans, floats, strings, negatives and oversized values fail closed.
- Timestamp validation now accepts only built-in integers/floats and rejects numeric subclasses before coercion. Inspection now applies the same exact profile/context, reaction-mode and permission-policy checks as reservation, preventing eligibility previews from disagreeing with admission on malformed policies.
- Added regression coverage for hostile numeric subclasses and documented boundaries. Tests added but not executed in the remote GitHub editing workflow.


## 2026-12-28 — Validate opaque dispatch reservation tokens

- `DispatchGate.commit()` and `release()` now accept only the exact opaque token objects created by `reserve()`. Invalid, unhashable, subclassed, or hostile objects return `False` before dictionary lookup, so caller-supplied hash/equality hooks cannot run inside the reservation lock or disturb throttle state.
- Added regression coverage confirming invalid tokens cannot commit/release a live reservation and the genuine token remains usable exactly once. Tests added but not executed in the remote GitHub editing workflow.


## 2026-12-28 — Validate per-user cooldown before identity access

- Fixed a dispatch-boundary ordering flaw: per-user cooldown values are now validated as exact bounded integers before any truthiness/comparison operation or provider user-ID handling. Hostile objects can no longer execute custom `__bool__`/comparison methods through policy evaluation.
- Both reservation and read-only inspection now use the same validated positive-cooldown condition before resolving the provider identity. Added regressions for hostile policy objects and malformed/missing provider IDs.
- Static source-order checks passed; Python tests were added but not executed in the remote GitHub editing workflow.


## 2026-12-28 — Validate policy before authorization callbacks

- Reordered both dispatch reservation and read-only eligibility inspection so bounded numeric cooldown/rate policies and canonical profile identity are validated before invoking the permission resolver. Malformed profile data can no longer trigger external authorization work or callback side effects.
- Added regression tests asserting invalid numeric policies and invalid profile identities short-circuit before the resolver for both code paths. Static ordering checks passed; Python tests were not executed in this remote GitHub editing workflow.


## 2026-12-28 — Short-circuit invalid throttle policy before callbacks

- Both reservation and read-only inspection now validate exact bounded cooldown/rate values before calling the injected clock as well as before permission resolution. Invalid configuration cannot trigger clock or authorization callback side effects.
- Added regression coverage asserting malformed cooldown configuration short-circuits both callbacks across both code paths. Static ordering checks passed; Python tests were not executed remotely.

- Hardened AutoMod EventSub normalization: reject custom mapping/string/integer subclasses in participant details, message bodies, decision statuses and hold levels before event dispatch.

- Hardened optional EventSub reconciliation contracts: exact built-in list/dict structures and string identities are required before copying or merging provider subscription specifications.

- Hardened optional EventSub reconciliation results: provider response containers, outcome records, identity fields and statuses are validated before a subscription family can be marked healthy.

- Optional EventSub subscription health now requires the confirmed matched/created record to carry the same subscription ID and exact requested type, version and condition; mismatched records fail closed.

- EventSub reconciliation now rejects duplicate desired-outcome signatures, reused subscription IDs, unsupported outcome statuses and malformed record collections before health is reported.

- Optional EventSub status publication now fails closed when reconciliation omits explicit per-subscription outcomes or returns an invalid family status map; no malformed result can fall through to an enabled status.

- Optional retry scheduler now validates its session registry snapshot and rechecks session ownership after the injected clock callback, preventing a session transition during clock evaluation from claiming stale retry work.

- Optional EventSub retry attempts now carry opaque per-claim tokens; completion publishes recovery state only while the original claim still owns that event, preventing late attempts from clearing or overwriting replacement retry work.

- Authentication and shutdown retry exception paths now verify per-attempt claim ownership before changing retry state; stale failures cannot block or stop a newer same-session retry. Successful reconciliation also leaves running scheduler claims for the owning completion path to clear.

- Optional EventSub retry diagnostics now omit opaque internal claim tokens while retaining public retry status, attempt counts, and deadlines; scheduler ownership metadata stays private to runtime state.


## 2026-12-28 — Fence required Twitch chat retry claims

- Required-chat recovery now tags each running attempt with an opaque ownership token and verifies that token before publishing success, authentication failures, shutdown state, or transient retry outcomes. A late attempt can no longer clear or overwrite a replacement retry claim in the same session.
- Required-chat diagnostics omit the internal token, matching the optional-subscription retry boundary.
- Added regression coverage for stale authentication failure and stale successful completion. Tests added but not executed in the remote GitHub editing workflow.


## 2026-12-28 — Validate required Twitch chat recovery confirmations

- Required-chat recovery now accepts only plain reconciliation result/record containers and requires exactly one enabled confirmation whose desired type, version and condition match the requested contract and whose subscription ID is present. Missing, duplicate, malformed or mismatched confirmations remain unavailable and follow the normal retry path.
- Added regression coverage for mismatched confirmation identity and hostile mapping subclasses; updated the stale-claim success fixture to use the confirmed record contract. Tests added but not executed in the remote GitHub editing workflow.


## 2026-12-28 — Fence required-chat retry scheduling callbacks

- Required-chat retry scheduling now snapshots exact retry/spec records and rechecks their identity after the injected clock callback, before claiming the recovery slot. A re-entrant clock/operator callback can no longer let a stale scheduler overwrite a replacement retry request.
- Required-chat contract snapshots are copied only from plain dictionaries with validated type/version/condition/transport fields.
- Added a regression test that replaces the retry claim from inside the clock callback. Test added but not executed.


## 2026-12-28 — Require explicit required-chat reconciliation outcomes

- Required-chat recovery now requires exactly one explicit reconciliation outcome and verifies its type, version, condition, status and subscription ID against the independently confirmed enabled record.
- Missing, contradictory or mismatched outcomes fail closed and remain retryable; fixtures now cover mismatched outcomes and stale-claim success.
- Regression tests added; not executed.


## 2026-12-28 — Keep required-chat recovery fixtures contract-valid

- Updated required-chat retry tests to use complete type/version/condition/transport specifications, ensuring the retry scheduler and confirmation paths are actually exercised rather than returning early on incomplete fixtures.
- Test fixtures updated; suite not executed.


## 2026-12-28 — Strict retry metadata parsing

- EventSub retry counters now accept only plain integer values; booleans, floats, strings and custom mappings cannot be coerced into retry counts.
- Retry deadlines now require plain finite numeric values and plain dictionary state. Malformed metadata remains safely due rather than executing custom mapping hooks or silently coercing types.
- Added focused regression tests for hostile mappings, booleans, strings, non-finite values and deadline boundaries. Tests not executed.


## 2026-12-28 — Fail-closed retry due checks

- Optional and required EventSub retry-due checks now accept only plain internal dictionaries, tuples, lists and event records before reading scheduler metadata. Malformed state is skipped safely instead of invoking custom mapping hooks or crashing the socket worker.
- Added regression coverage for hostile status/registration mappings and retained normal due-boundary coverage. Tests not executed.


## 2026-12-28 — Validate operator-triggered EventSub retries

- Manual retry API now requires canonical selector types and plain internal retry/status/registration records before reading or mutating scheduler state.
- Malformed registry and status records are skipped or rejected with bounded reasons; hostile mapping subclasses are not invoked.
- Added regression coverage for selector subclasses, invalid boolean selectors and hostile state mappings. Tests not executed.


## 2026-12-28 — Guard manual EventSub family selection

- Moved exact registry/status/retry-state validation ahead of family membership checks in the operator retry API, preventing malformed registry objects from receiving selector operations.
- Added a hostile-membership regression case alongside the existing retry-state validation coverage. Tests not executed.


## 2026-12-28 — Bound optional EventSub recovery batches

- The optional recovery scheduler now accepts only exact integer batch limits from 1 through 16 and returns before reading scheduler state or invoking the clock for invalid limits.
- Removed late integer coercion from the scheduler's completion boundary.
- Added regression coverage for bool, out-of-range, float, string and integer-subclass limits. Tests not executed.


## 2026-12-28 — Fail-closed optional recovery outcome publication

- Added a bounded outcome normalizer for optional EventSub recovery. Only exact records with explicit `enabled` or `unavailable` status can influence health publication.
- Missing, hostile, malformed or unsupported provider outcome records become `unavailable` with a safe diagnostic reason; provider-supplied reason text is capped.
- Added regression coverage for unsupported status, hostile mapping records and oversized reason text. Tests not executed.

- EventSub recovery now skips optional subscription families containing duplicate event-type identities, preventing collapsed single-flight claims and duplicate retry accounting; regression coverage added.

- Manual EventSub retry selection now applies the same unique event-type contract rule as background recovery, so duplicate identities are never reported as successfully scheduled; regression test added.

- Manual EventSub retry scheduling now invokes the injected clock outside the status lock, then rechecks session generation/readiness before mutating retry state; regression test covers callback lock ownership and session replacement.

- EventSub socket serving now rechecks session ownership immediately after its injected clock callback and before connection-history, notification, or retry work, preventing callback-triggered session replacement from allowing stale-loop activity; regression test added.

- EventSub durable-history retry backoff now uses the process monotonic clock instead of the injected host clock, eliminating host callback execution while status and persistence locks are held; regression coverage verifies backoff timing and that the injected clock is not called.

- EventSub pending-notification retry now obtains its injected telemetry timestamp before acquiring the admission lock, preventing host clock callbacks from blocking shutdown/admission lock users; regression test asserts the callback runs outside the lock.


## 2026-12-28 — Harden EventSub directory durability descriptor

- Directory fsync now opens the containing directory with close-on-exec and no-follow flags where the platform supports them, in addition to directory-only access. This prevents the durability descriptor from leaking across exec and rejects a symlink substituted at the final directory component.
- Added a focused regression asserting supported safety flags are passed and the atomic history file is still produced. Test added, not executed in this remote GitHub editing session.

## 2026-12-28 — Validate native Twitch raid broadcaster identities

- Raid mapping now requires complete source and target broadcaster identity, and rejects partially populated optional source-broadcaster metadata instead of silently dropping it.
- Added regression coverage for valid target mapping, missing target login/name, and partial optional source identity. Tests not executed in this remote GitHub editing session.

## 2026-12-28 — Add validated searchable Core action reference catalogue

- Added a bounded, strict loader and title/key/category search for the 82-entry Core documentation index. Entries are explicitly marked `reference_only`; catalogue presence does not enable execution or bypass the executor registry and policy gates.
- Added focused tests for search, category filtering, duplicate keys, malformed schemas, exact scalar types and bounds. Tests added, not executed in this remote GitHub editing session.

## 2026-12-28 — Expose searchable Core reference catalogue API

- Replaced the dashboard's ad-hoc JSON shape check with the strict catalogue loader and bounded search helper. The authenticated endpoint now supports query, category and limit filters, rejects malformed/unknown query parameters, and returns records marked reference-only.
- Added a focused source-contract regression for the endpoint integration. Tests added, not executed in this remote GitHub editing session.

## 2026-12-28 — Add searchable Core documentation browser to action editor

- Added a collapsible, searchable Core reference browser beside the executable sub-action palette. It loads the authenticated catalogue API on demand, debounces searches, ignores stale responses, validates the reference-only response contract, and presents results without any add/execute affordance.
- Corrected API result totals to report the filtered match count and enforce a 1–200 response limit.
- Added dashboard source-contract regression coverage. Tests added, not executed in this remote GitHub editing session.


## 2026-12-28 — Batch large offline runtime replay fixtures

- Offline runtime replay now admits fixture events in bounded batches and waits for semantic event consumption between batches, allowing valid fixtures up to the parser's 500-event limit without spuriously overflowing the runtime's 320-slot intake.
- Added a 400-event slow-consumer regression asserting complete admission/handling and zero drops. Tests added, not executed in this remote GitHub editing session.


- Follow-up fixture audit found the shared runtime chat-event helper still omitted the verified fake account ID; corrected the helper so existing native replay cases exercise account-scoped admission rather than failing before dispatch.


## 2026-12-28 — Preserve Twitch subscription lifecycle variants

- Native runtime dispatch now retains the exact EventSub type for new subscriptions, gift subscriptions, resubscription messages and subscription ends instead of collapsing all four into `channel.subscription`.
- The trigger router continues to map these distinct event types into the shared subscription trigger family, preserving compatibility while allowing action conditions and variables to distinguish lifecycle semantics.
- Added runtime regression coverage for all four variants. Tests added, not executed in this remote GitHub editing session.


## 2026-12-28 — Twitch subscription gift and upgrade notice classification

- Native Twitch chat notifications now promote recognized subscription notice types (`sub`, `resub`, `sub_gift`, `community_sub_gift`, `gift_paid_upgrade`, `prime_paid_upgrade`) into explicit subscription lifecycle event types.
- Gift and upgrade events route through the existing `channel.subscription` action family, while preserving the original `notice_type` in the action event payload; existing `channel.chat.notification` actions also continue to match these notice variants.
- Added runtime classification coverage and trigger-router coverage for all subscription variants. Tests added, not executed in this remote GitHub editing session.


## 2026-12-28 — Verified actor identity on Twitch chat notices

- Chat-notification mapping now attaches the account-scoped actor identity to a non-anonymous chatter only when the normalized event actor ID agrees with the chatter ID.
- Anonymous notices remain identity-free; added adapter regression coverage for both cases.
- Tests added, not executed in this remote GitHub editing session.


## 2026-12-28 — Twitch subscription notice participant identities

- Subscription chat notices now expose structured, account-scoped recipient and gifter identities in the runtime notice payload when provider IDs are present.
- Anonymous gifter metadata is suppressed from the runtime copy, while the original normalized event remains unchanged.
- Added adapter coverage for recipient/gifter identity scope, source immutability, and anonymous-gifter suppression. Tests added, not executed.


## 2026-12-28 — Structured Twitch subscription notice metadata

- Native subscription chat notices now expose a stable `notice_data.subscription` summary for tier, cumulative/streak months, gift months, mass-gift counts, sender counts, totals, and Prime status when supplied by Twitch.
- Provider-native `notice_data` fields remain available at their original locations; non-subscription notices are not decorated with subscription metadata.
- Added adapter regression tests for field preservation and notice-type gating. Tests added, not executed.


## 2026-12-28 — Twitch raid and cheer event semantics

- Raid normalization now validates the optional `shared_chat` flag as a real boolean and rejects malformed optional `raid_notice_type` values instead of silently coercing them.
- Valid raid notice type and shared-chat state are preserved exactly in runtime payloads.
- Added cheer regression coverage for bits/message mapping, verified actor identity, actor mismatch, anonymity, and malformed bit counts; added raid semantic validation coverage. Tests added, not executed.


## 2026-12-28 — Twitch community gift aggregation validation

- Subscription notice summaries now validate tier labels, month values, community gift counts, totals, and anonymity/Prime flags before exposing structured metadata.
- Integer counts must be non-negative integers (booleans are rejected); provider boolean fields must be actual booleans. Zero counts remain valid.
- Corrected the aggregation regression fixture to use the actual `community_sub_gift` notice type and added malformed-field coverage. Tests added, not executed.


## 2026-12-28 — Twitch raid source identity consistency

- Raid normalization now rejects a source broadcaster equal to the receiving channel, preventing an impossible self-targeted raid from entering native Actions.
- Added regression coverage proving source broadcaster identity is attached only when the normalized actor ID matches the source broadcaster, with account scope preserved.
- Added rejection coverage for actor mismatch and self-targeted raids. Tests added, not executed.


## 2026-12-28 — Twitch subscription lifecycle replay deduplication

- Added an action-service regression proving a repeated provider delivery identity is claimed once even if a replay is presented under a different normalized subscription lifecycle alias.
- The assertion covers the durable queue boundary: the first event is admitted and the replay alias creates no second job. Delivery identity remains scoped to provider, platform, account, and provider-issued delivery ID rather than event label or timestamp.
- Test added, not executed.


## 2026-12-28 — Subscription trigger filter parity

- Fixed the native subscription trigger's `event_types` allowlist so community gifts and paid/Prime gift upgrades can be selected explicitly, matching the lifecycle aliases already routed by the runtime.
- Added regression coverage for all seven supported subscription lifecycle variants and rejection of unknown variants.
- Also added action-service coverage proving provider delivery identity suppresses a replay across subscription event-type aliases. Tests added, not executed.


## 2026-12-28 — Subscription gift and recipient filters

- Subscription trigger matching now recognizes all supported lifecycle aliases consistently, including community gifts and paid/Prime upgrade aliases.
- Gift-status matching classifies gift and upgrade variants as gift-related events while preserving explicit provider `is_gift` consistency checks.
- Added recipient ID/login/display-name filters against the structured subscription recipient payload, with strict configuration validation and fail-closed behavior.
- Added regression coverage for gift-status/tier combinations, recipient identity matching/mismatches, and malformed recipient filters. Tests added, not executed.


## 2026-12-28 — Subscriber/gifter separation and upgrade notice classification

- Twitch chat subscription notices now expose the recipient under an explicit `subscriber` key while preserving `recipient` and `gifter` as separate participants; the original gifter is never substituted for the subscriber.
- Structured subscription metadata now classifies `gift_paid_upgrade` and `prime_paid_upgrade` with explicit `is_upgrade` and `upgrade_type` values. Gift notices receive an explicit `is_gift` flag.
- Added regression coverage for distinct subscriber/gifter identities and paid versus Prime upgrade notice semantics. Tests added, not executed.


## 2026-12-28 — Structured subscription chat-notification triggers

- Twitch `channel.chat.notification` triggers can now filter structured subscription notice metadata, including subscriber and gifter identities, tier, gift status, and paid/Prime upgrade classification.
- Subscriber matching prefers the explicit `subscriber` participant and retains compatibility with the recipient alias. Gifter matching remains separate.
- Filters fail closed when requested participant or subscription metadata is missing, malformed, or mismatched.
- Added regression coverage for full structured metadata matching, mismatched identities/tiers/upgrades, and missing or malformed metadata. Tests added, not executed.


## 2026-12-28 — Unified Twitch subscription lifecycle semantics

- EventSub subscription events now expose a consistent semantic envelope with the original event type, chat-notification-compatible notice classification, explicit gift status, and explicit non-upgrade status.
- EventSub gift deliveries identify the actor as the gifter; subscribe, resubscribe, and end deliveries identify the actor as the subscriber. The adapter does not invent a gift recipient when EventSub omits one.
- Chat subscription notice summaries now expose the same explicit `is_gift` and `is_upgrade` booleans alongside notice and source event classification.
- Native subscription trigger filters now distinguish subscriber and gifter identities across EventSub variants, failing closed when the requested participant role is not present.
- Added regression coverage for EventSub lifecycle semantics, invalid gift flags, and subscriber/gifter role matching. Tests added, not executed.

- Tightened gift-event normalization to reject a contradictory provider payload that marks `channel.subscription.gift` as `is_gift: false`; regression test added.


## 2026-12-28 — Subscription actor identity consistency

- Twitch EventSub subscription normalization now rejects a payload whose `user_id` conflicts with the normalized event's authoritative `actor_id`.
- Matching identities continue to produce the account-scoped actor identity in the runtime subscription envelope; missing actor identity remains supported.
- Added regression coverage for matching and conflicting actor/payload identities. Tests added, not executed.


## 2026-12-28 — Required subscription participant and tier validation

- Twitch EventSub subscription normalization now requires a non-empty participant `user_id` and a canonical tier value (`1000`, `2000`, or `3000`) before constructing a runtime event.
- This prevents incomplete or malformed subscription payloads from entering action dispatch with ambiguous subscriber/gifter attribution.
- Added regression coverage for missing/blank participant IDs and unsupported or incorrectly typed tiers. Tests added, not executed.


## 2026-12-28 — Canonical chat subscription tier validation

- Twitch chat subscription notices now accept only canonical tier identifiers (`1000`, `2000`, `3000`) when `sub_tier` is supplied, matching EventSub normalization.
- Empty, unknown, and incorrectly typed tier values are rejected before notice metadata reaches native action triggers.
- Expanded malformed aggregation regression cases for unsupported and numeric tiers. Tests added, not executed.


## 2026-12-28 — Chat notification chatter identity consistency

- Twitch chat-notification normalization now rejects a normalized `actor_id` that conflicts with the explicit non-anonymous chatter user ID.
- Non-anonymous chatter IDs, logins, and display names reject control characters and unreasonable lengths before identity construction.
- Anonymous chatter remains supported without manufacturing an identity.
- Added regression coverage for actor mismatch and malformed chatter identity fields. Tests added, not executed.


## 2026-12-28 — Chat-notification participant identity validation

- Recipient and gifter identities now require a complete, bounded user ID whenever any participant identity field is supplied; malformed partial identities no longer silently disappear.
- Optional participant logins and display names reject invalid types, blank values, control characters, and excessive lengths.
- Anonymous flags must be booleans. Explicitly anonymous gifters remain suppressed, including their supplied identity fields.
- Added regression coverage for partial identities, malformed fields, invalid anonymous flags, and anonymous-gifter suppression. Tests added, not executed.


## 2026-12-28 — Subscription recipient/subscriber identity reconciliation

- Chat subscription notifications now normalize explicit `subscriber_*` aliases alongside recipient and gifter participants.
- Recipient and subscriber aliases are reconciled as the same person: matching IDs and case-insensitive login/display-name aliases are accepted, while conflicting identities fail closed.
- When only one subscriber representation is present, both runtime `subscriber` and `recipient` references are populated consistently. Gifter identity remains separate.
- Added regression coverage for matching aliases, conflicts, and subscriber-only payloads. Tests added, not executed.


## 2026-12-28 — Twitch subscription upgrade subscriber attribution

- Paid and Prime upgrade chat notices now fall back to the validated chatter identity when explicit subscriber/recipient aliases are absent.
- The subscriber and recipient references remain aligned, while original gifter attribution remains independent.
- Upgrade notices without a usable non-anonymous subscriber identity are rejected instead of dispatching ambiguous upgrade events.
- Added regression coverage for both upgrade types and missing subscriber identity. Tests added, not executed.


## 2026-12-28 — Explicit Twitch subscription lifecycle state

- Native EventSub subscription normalization now exposes `is_renewal`, `is_ended`, and `is_active` flags derived from the exact lifecycle event type.
- Optional duration, cumulative, and streak month counters are type-checked and reject booleans, negative values, and non-integers.
- The end event remains a subscriber event (including gift-state metadata) rather than being misattributed to the original gifter.
- Added regression assertions for all lifecycle variants and malformed month counters. Tests added, not executed.


## 2026-12-28 — Anonymous Twitch gifted-subscription normalization

- Native `channel.subscription.gift` events now accept the provider's anonymous-gifter shape (`is_anonymous=true`, no user ID/login/name) without inventing a participant identity.
- Anonymous gift events reject any exposed normalized gifter actor, suppress all gifter identity fields in the runtime action payload, and retain gift count/tier/lifecycle metadata.
- Named gifts still require a usable gifter identity; non-gift subscription event identity requirements remain unchanged.
- Added regression coverage for anonymous gift delivery and contradictory actor identity. Tests added, not executed.


## 2026-12-28 — Twitch gifted-subscription total validation

- Runtime normalization now validates gift batch `total` as a positive bounded integer and optional `cumulative_total` as a bounded integer no smaller than the current batch.
- Subscription tier validation now checks the value type before set membership, converting malformed list/object tiers into a controlled contract error instead of leaking `TypeError`.
- Updated lifecycle fixtures to model the required gift batch metadata and added regression cases for malformed tiers, booleans, fractional/zero totals, and cumulative-total inconsistencies.
- Tests added, not executed.


## 2026-12-28 — Aggregate gift recipient attribution boundary

- Aggregate `channel.subscription.gift` notifications now reject recipient/subscriber identity aliases because Twitch's batch event reports gift counts and gifter metadata, not individual recipients.
- This prevents aggregate gift batches from fabricating subscriber attribution; individual recipient attribution remains available only through event types that actually identify the recipient.
- Added regression coverage for all supported recipient/subscriber alias fields. Tests added, not executed.


## 2026-12-28 — Twitch gift participant identity validation

- Runtime normalization now bounds named gift gifter IDs and rejects whitespace/control characters that could corrupt participant identity.
- Optional gifter login/display-name values are validated when supplied while remaining optional for compatibility with existing normalized event producers.
- Added malformed ID, login, display-name, and wrong-type regression cases. Tests added, not executed.


## 2026-12-28 — Subscription lifecycle participant identity consistency

- New-subscription, renewal, and subscription-end events now require the normalized actor ID to exactly match the provider payload subscriber ID.
- Optional subscriber login/display-name values are validated consistently across lifecycle variants, rejecting malformed types, blank values, control characters, and oversized values.
- Anonymous aggregate gifts retain their explicit no-gifter-identity path.
- Added regression coverage for missing/mismatched lifecycle actors and malformed optional subscriber fields. Tests added, not executed.


## 2026-12-28 — Twitch resubscription notice month contract

- EventSub `channel.subscription.message` notifications now require positive `cumulative_months` and `duration_months`; the optional streak remains nullable but cannot exceed cumulative months.
- Runtime normalization enforces the same required counters and bounds, so direct normalized-event producers cannot bypass the EventSub contract.
- Added explicit `is_resubscription_notice`; `is_renewal` is no longer asserted for this event because Twitch documents it as a chat resubscription notice, not a signal for every automatic recurring renewal.
- Added regression coverage for missing counters, streak inconsistencies, and the corrected lifecycle semantics. Tests added, not executed.


## 2026-12-28 — Twitch subscription upgrade metadata parity

- Runtime chat-notification normalization now reads the actual nested `gift_paid_upgrade` and `prime_paid_upgrade` EventSub objects, including their shared-chat counterparts.
- Paid upgrades expose nested gifter identity through the standard participant mapping; anonymous gift upgrades suppress gifter identity. Prime upgrades expose their nested subscription tier.
- Original nested provider objects remain intact in `notice_data`, while normalized subscription details consistently classify paid versus Prime upgrades.
- Added regression coverage for regular/shared-chat nested upgrades, anonymous gift upgrades, and malformed Prime tiers. Tests added, not executed.


## 2026-12-28 — Add native Sub Counter Rollover trigger

- The durable per-channel counter now reports threshold crossings atomically alongside the updated row, preserving the existing increment API for callers that only need the row.
- `sub_counter.increment` emits an application-owned `sub_counter.rollover` normalized event only when the configured threshold is crossed; multi-threshold increments report the exact crossing count.
- Added a native Actions trigger with channel scope, minimum/maximum crossings and minimum cumulative rollover filters. The event is explicitly local and is not represented as a Twitch EventSub subscription.
- Added focused store, router and trigger-definition regression tests. Tests added, not executed.

## 2026-12-28 — Twitch upgrade payload integrity

- Paid gift upgrades now require explicit boolean gifter-anonymity metadata; named gifters must provide ID, login, and display name, while anonymous upgrades must not expose any of those identities.
- Prime upgrades now require a valid subscription tier inside the nested provider object. Missing, malformed, or conflicting nested metadata is rejected instead of silently classifying an incomplete upgrade.
- Shared-chat paid/Prime upgrades now receive the same chatter-based subscriber/recipient fallback as regular upgrade notices when explicit subscriber aliases are absent.
- Added regression coverage for incomplete and contradictory nested payloads and shared-chat fallback. Tests added, not executed.


## 2026-12-28 — Shared-chat subscription participant attribution

- Shared-chat subscription notices now validate and flatten their nested provider metadata into the stable subscription details namespace while preserving the original nested EventSub object.
- Nested gifter identity is now exposed to the common participant mapper for shared-chat gift and community-gift notices; anonymous gifter identity remains suppressed.
- Conflicting top-level and nested participant fields are rejected instead of silently choosing one source.
- Added regression coverage for shared-chat subscribe, resubscribe, sub-gift, community-gift, anonymous gifter privacy, and conflicting identity metadata. Tests added, not executed.


## 2026-12-28 — Add Twitch resubscription month filters

- Native `channel.subscription` triggers can now filter `channel.subscription.message` resubscription notices by cumulative months, current resubscription duration and shared streak months.
- Month filters require positive bounded integer values, enforce cumulative-month ranges, and fail closed for non-resubscription events or missing/malformed provider counters.
- Added editor fields and focused configuration/router regressions. Tests added, not executed.

## 2026-12-28 — Expand Twitch resubscription and Pay It Forward triggers

- Added validated cumulative-month, resubscription-duration and shared-streak filters to the native Subscription trigger. These filters apply only to `channel.subscription.message` notices and require valid positive provider counters.
- Added a dedicated Pay It Forward trigger for Twitch `channel.chat.notification` notice types `pay_it_forward` and `shared_chat_pay_it_forward`; it does not invent a separate EventSub subscription type.
- Added editor fields and focused trigger-router/definition regressions. Tests added, not executed.

## 2026-12-28 — Native Twitch follow timestamp contract

- Native `channel.follow` runtime mapping now requires the EventSub v2 `followed_at` timestamp, bounds its length, parses ISO-8601 values, and rejects timestamps without an explicit timezone.
- This prevents incomplete or ambiguous follow events from reaching native action triggers while preserving the original provider timestamp string.
- Added regression coverage for missing, blank, malformed, oversized, and timezone-naive timestamps. Tests added, not executed.


## 2026-12-28 — Native Twitch raid viewer-count parity

- Runtime raid mapping now enforces the same maximum viewer count as the EventSub normalizer (10,000,000), in addition to rejecting booleans, non-integers, and negative counts.
- This keeps directly supplied normalized events from bypassing the provider boundary's numeric constraints.
- Added regression coverage for values above the EventSub limit and very large integers. Tests added, not executed.


## 2026-12-28 — Twitch channel-update runtime validation parity

- Runtime normalization now mirrors EventSub channel-update field bounds: broadcaster login/name, title, language, category ID/name, and content-classification labels.
- Rejects control characters, surrogate code points, oversized text, and more than 100 labels; legitimate empty title/category/language values remain accepted where Twitch permits them.
- Added regression coverage for text limits, malformed Unicode/control characters, and label-count bounds. Tests added, not executed.


## 2026-12-28 — Twitch stream-marker runtime contract

- Runtime stream-marker mapping now enforces EventSub-compatible marker ID and description bounds, a signed 32-bit non-negative position, and a timezone-aware creation timestamp matching the normalized event occurrence time.
- Optional marker URLs are restricted to safe HTTPS URLs without credentials, fragments, nonstandard ports, control characters, or oversized values.
- Added regression coverage for bounds, timestamp mismatch/ambiguity, unsafe URLs, and valid clip URLs. Tests added, not executed.

### File watcher import repair follow-up
- Rewrote the descriptor-capability guard as a parenthesized multiline condition; the previous formatting correction still left the first line syntactically incomplete.
- Rebuild and backend health confirmation are still pending.

### Runtime bring-up follow-up
- Fixed the missing `contextmanager` import in `action_recovery_audit.py` exposed during backend startup. Rebuild and runtime health confirmation are still pending.


## 2026-12-28 — Twitch shoutout runtime contract

- Native shoutout runtime mapping now bounds participant identity text and viewer counts, rejects unsafe/control characters, and requires a timezone-aware event timestamp.
- Optional sent-shoutout cooldown timestamps are parsed and must not precede the shoutout start; received-shoutout events continue to reject sent-only metadata.
- Added regression coverage for malformed/naive timestamps, excessive viewer counts, invalid participant text, and cooldown ordering. Tests added, not executed.

### Runtime bring-up follow-up
- Removed a duplicated, incomplete Twitch subscription event-filter block in `action_trigger_router.py` that prevented the backend module from importing. Backend rebuild and health confirmation remain pending.

### Runtime bring-up follow-up
- Corrected six JSON-style `true` literals to Python `True` values in `trigger_catalogue.py`; the catalogue is a Python tuple of dictionaries, not JSON. Backend rebuild and health confirmation remain pending.


## 2026-12-28 — Guest Star EventSub schema parity

- Corrected Guest Star EventSub fixtures and subscription metadata to Twitch's documented `beta` version.
- Guest updates now preserve Twitch's nullable guest, slot, and state fields (including empty-slot and invite/removal transitions) instead of incorrectly requiring a non-null guest.
- Validates the documented guest-state enum, nullable moderator identity, host identity, host media booleans, and host volume range (0–200).
- Session begin/end events now retain their lifecycle timestamps; end events validate that the end is not earlier than the start and preserve host attribution.
- Added regression coverage for nullable slot transitions, missing schema fields, invalid state/control values, lifecycle timestamps, and chronological consistency. Tests added, not executed.

### Runtime bring-up follow-up
- Moved invocation-journal recovery diagnostics from `_guard()` into `ActionInvocationJournal.__init__()`. The misplaced code accessed `_recovery` while startup reconciliation was still constructing it and also ran after every journal transaction. Rebuild and runtime health confirmation remain pending.


### Invocation journal startup correction
- Corrected the recovery diagnostics placement: they now run once after startup reconciliation completes, rather than from the transaction guard. This prevents startup reconciliation from accessing `_recovery` before it has been assigned and avoids rescanning recovery artifacts on every journal transaction.
- Runtime rebuild and focused journal tests remain pending operator verification.


### Chat history tail reader syntax correction
- Fixed a malformed bytes newline literal in the headless runtime's bounded chat-history tail reader that prevented automatic chatbot startup. Backend dashboard startup remains independent; runtime verification is pending.


- Fixed malformed newline literals in `headless_runtime.py` chat-history tail reading and JSONL persistence; awaiting a fresh container rebuild to verify automatic runtime startup.


## 2026-12-28 — Native Twitch charity campaign read

- Added a read-only Helix charity campaign lookup using the broadcaster's user access token and explicit broadcaster ID; authorization failures identify the required `channel:read:charity` grant.
- No active campaign is represented as `None`, matching Twitch's empty `data` response.
- Campaign amount values remain integer minor units with their original decimal-place and ISO currency metadata; no floating-point conversion is performed.
- Validates broadcaster ownership, bounded text, safe HTTPS logo/website URLs, currency codes, and non-negative integer amount fields.
- Added deterministic tests for active/no-campaign responses, request identity, amount preservation, malformed provider payloads, authorization/rate-limit errors and preflight input validation. Tests added, not executed.

- Corrected malformed newline escapes in the Twitch command/reward response prompt; awaiting rebuild to verify runtime boot.

- Fixed another malformed newline literal in the Twitch command/redeem AI event-data prompt so the headless runtime can import cleanly.
- Corrected the second Twitch command/redeem execution prompt's malformed newline literals, matching the preview path and allowing the runtime module to import.


## 2026-12-28 — Charity campaign native Action integration

- Registered `twitch.charity.campaign.get` as a native action subaction and added it to the explicit action-definition allowlist.
- Added an injected campaign lookup boundary so OAuth/token ownership remains in the provider integration; action configuration never accepts or exposes access tokens.
- Action execution resolves the broadcaster from configuration or invocation arguments, checks runtime safety interlocks, validates broadcaster ownership of the returned campaign, and publishes campaign fields plus a `Found` flag into execution-local variables.
- No active campaign returns a successful `None` result with `Found=false`; mismatched broadcaster data fails closed.
- Added service-level tests for successful mapping, no campaign, and broadcaster mismatch. Tests added, not executed.
- Fixed the malformed newline separator in event-reaction owner guidance, another import-time syntax blocker in the headless runtime.
- Repaired malformed multiline prompt literals across event reactions, proactive context, and viewer conversation assembly; source scan found no remaining quote-only multiline fragments in `headless_runtime.py`.
- Fixed the remaining malformed viewer-guidance separator in the headless runtime; recovery outbox validation remains under investigation.
- Added bounded, non-secret diagnostics for checkpoint outbox startup validation and distinguished unavailable storage from chain mismatches.
- Fixed remaining malformed viewer-memory prompt separators and made checkpoint outbox initialization idempotent within one process, preserving the OS-level single-writer lock across processes; added a focused regression test (not yet executed).


### Runtime import repair
- Repaired the malformed blocked-term moderation validation/authorization branch in `twitch_moderation.py`; moderator identity is now resolved and validated before the API request.
- Static scan of the same file found no further instances of the malformed adjacent return-string pattern. Runtime import still requires host verification.


### Backend image packaging repair
- Added the existing `twitch_redemption_status.py` runtime module to the Dockerfile's explicit application-file copy list. The source module and focused tests were already present; the container image had omitted it, causing chatbot import failure.
- Host rebuild is required to verify the runtime import and continue startup validation.


### Twitch token runtime import repair
- Corrected the three misindented lines in the application-token expiry block. Expiry remains anchored to the pre-request clock sample, as intended.
- Static indentation scan of `twitch_app_token.py` found no remaining tabs or non-four-space indentation. Host rebuild is still needed to verify runtime startup.
\n\n### Twitch chat notification Action variable mapping\n- Corrected notification Action argument projection to read the normalized `notice_data` envelope (retaining legacy `notice` fallback). This restores notice-specific subscription tier, gift, recipient and other supported variables for native `channel.chat.notification` events.\n- Added a focused regression test using the normalized EventSub payload shape; tests added, not executed.\n- Extended the projection to read Twitch's nested `subscription`, `subscriber`/`recipient`, and `gifter` objects while preserving legacy flat-field compatibility; regression coverage now asserts tier, gift and participant Action variables.\n

### Runtime startup repair
- Corrected the missing closing parenthesis in the native Twitch AutoMod settings validation branch in `action_service.py`.
- Host rebuild/runtime verification is pending.

### Twitch chat notification subtype payload alignment
- Corrected Action argument projection and trigger filtering to read the notice-specific EventSub object keyed by `notice_type` (for example `sub_gift`, `resub`, or `charity_donation`), rather than assuming a shared top-level subscription/recipient envelope.
- Mapped subtype-local recipient and gifter identities and expose `isGift=true` for explicit gift notice variants.
- Added regression coverage using Twitch's notice-specific payload shape for both Action variables and participant/tier filters. Tests added, not executed.


### Native Twitch channel lookup startup repair
- Restored the missing `get_twitch_channel_info` runtime method that had been left as an orphaned method body. It validates broadcaster IDs, honors the native viewer-lookup feature gate, and delegates to the Helix client.
- Runtime startup verification is pending on the host.

### Twitch charity and announcement notification variables
- Exposed charity description/logo and validated donor ID, login and display name from the `charity_donation` notice subtype, alongside the existing amount/currency fields.
- Added focused Action-variable regression coverage for charity donations and announcement color/message context. Tests added, not executed.


### Twitch raid and unraid Action context
- Raid Action variables now retain the originating notice subtype and whether the raid came through Shared Chat, in addition to the validated raider, target broadcaster and viewer count.
- Unraid chat notifications expose an explicit `isUnraid` flag and are selectable through the notice-type filter; no raider or viewer data is fabricated for an unraid notice.
- Added focused regression coverage for Shared Chat raid projection and unraid notice projection. Tests added, not executed.


### Core Action argument executor startup repair
- Restored the missing `core.arguments.get-or-empty` and `core.arguments.copy-or-default` executor implementations referenced by the Core registry.
- Both operations validate their configuration, respect cancellation, and report whether the source argument existed; missing values use the documented empty/default fallback.
- Host runtime verification pending; tests not executed.


### Extended Twitch chat-notification Action variables
- Added typed Action variables for watch-streak notices (`watchStreak`, `watchStreakTotal`), modiversary notices (moderator identity and months), and gifted-drops summaries (campaign, gifter identity and total).
- Optional numeric and user identity fields are validated before projection; invalid values are omitted.
- Added focused regression coverage for all three notice families and invalid optional values. Tests added, not executed.

- Runtime startup repair: implemented the missing `core.variables.get-or-default` executor referenced by the native action registry; host rebuild verification is pending.

- Bits badge-tier notices now expose the validated threshold as `bitsBadgeTier`, with regression coverage for valid and invalid values.

- Runtime startup follow-up: moved the variable get-or-default executor definition ahead of its registration so the nested function is bound before use; awaiting host rebuild confirmation.

## 2026-12-28 — Isolate raid identity in chat-notification actions

- Restrict `raidUserId`, `raidUserLogin` and `raidUserName` projection to the `raid` notice subtype. Other notice types also contain `user_id`; they must not be misrepresented as raids.
- Added regression coverage for watch-streak identity isolation and valid raid identity projection. Tests added; not executed.

## 2026-12-28 — Preserve raid notice payloads during Twitch EventSub normalization

- Added the native `raid` subtype to the structured `channel.chat.notification` payload allowlist so raid-specific identity and viewer-count data survive normalization and reach Action variables.
- Added a normalizer regression test using a raid notice payload. Tests added; not executed.

## 2026-12-28 — Complete native Twitch chat-notification subtype filters

- Expanded Action-definition validation and runtime matching to accept all normalized chat-notification subtypes, including unraid, announcements, bits badge tier, charity donations, watch streak, modiversary, gifted drops, raid and Shared Chat variants.
- Added definition-level and runtime filter regression coverage for the newly supported notice types. Tests added; not executed.


## 2026-12-28 — Persist native Twitch Guest Star triggers

- Added `channel.guest_star` to the validated native Action trigger allowlist. Runtime matching and the trigger catalogue already supported Guest Star session begin/end, guest updates and settings updates, but definition persistence rejected the type, preventing users from saving the trigger through the Actions workflow.
- Existing Guest Star scope and moderator authorization requirements remain unchanged. Focused tests were not run in this remote GitHub editing session; backend health was confirmed by the operator before this change.

## 2026-12-28 — Explicit Twitch ban and timeout Action flags

- Twitch `channel.ban` Actions now expose `userBanned` and derive `isTimeout` from the validated `is_permanent` field; permanent bans expose false and temporary bans true.
- Twitch `channel.unban` Actions expose `userUnbanned` without fabricating ban permanence or timeout context.
- Added regression coverage for temporary bans, permanent bans and unbans. Tests added; not executed.


## 2026-12-28 — Surface Twitch charity campaign lookup in the Actions editor

- Added the existing `twitch.charity.campaign.get` native subaction to the Actions editor's subaction selector. The provider client, service executor, validation allowlist and execution-local result mapping were already implemented; the UI omission made the capability inaccessible to users creating or editing workflows.
- No backend behavior or OAuth handling changed. UI/browser tests were not run in this remote GitHub editing session.


## 2026-12-28 — Persist recent Twitch channel lookups

- Added `twitch.channel.recent_followers` and `twitch.channel.recent_subscribers` to the native Action-definition allowlist. Both lookups were already present in the Actions editor and registered by the execution service, but validation rejected saved workflows using them.
- Added focused definition-persistence regression coverage for both subactions. Tests added; not executed in this remote GitHub editing session.


## 2026-12-28 — Validate Twitch recent lookup pagination

- Recent follower/subscriber Action definitions now validate optional numeric broadcaster IDs, page sizes (1–100), printable bounded cursors, output variable names, and reject unknown configuration keys.
- Normalize decimal-string page sizes to integers and provide distinct default output variables for followers and subscribers.
- Corrected the follower/subscriber page-size validation messages in their respective executors. Added focused definition tests; tests added, not executed.


## 2026-12-28 — Align recent Twitch lookup editor validation

- Recent follower and subscriber editor controls now enforce the backend's 48-character output-prefix limit and reject non-numeric broadcaster IDs instead of silently omitting them during save.
- Keeps browser-side validation aligned with the persisted Action-definition contract; no provider execution behavior changed. UI tests were not run in this remote GitHub editing session.


## 2026-12-28 — Harden paginated Twitch lookup response boundaries

- Native recent-follower actions now reject malformed or timezone-naive follow timestamps before publishing viewer data.
- Both recent follower and subscriber actions reject provider pagination cursors containing control characters or non-ASCII bytes before exposing them as reusable workflow variables.
- Added focused regression tests for invalid timestamps and unsafe next-page cursors. Tests added, not executed in this remote GitHub editing session.

- Fixed native Twitch addressed-chat routing: broadcaster OAuth identity no longer overrides the configured chat-bot login, and Streamer.bot `userLogin` is preferred over display-name fields when identifying chat authors. Added focused identity regression coverage.

- Fixed malformed multiline newline literals in `web/assets/js/app.js` that prevented the dashboard script from executing; normalized affected `join`/`split` delimiters to escaped `\n` strings.

- Follow-up dashboard startup repair: normalized raw line breaks inside JavaScript single- and double-quoted literals to escaped newline sequences throughout `web/assets/js/app.js`; the prior narrow repair left multiline concatenation strings intact.

- Fixed Twitch connection cards being hidden by workspace navigation: nested Twitch credential/OAuth sections inside Connection settings no longer register as top-level workspace panels. (Commit `4db2884c1a168c00e64eb89eb9fff10210339aad`; focused browser verification still pending.)

- Restored the top-level workspace-panel marker on Connection settings after removing nested Twitch card markers, so the Stream submenu can activate its target again. (Commit `d74119bd7ab7657c21699038ff968ed3824bae5e`; browser verification pending.)

### Twitch redemption interrupted-delivery recovery
- Added a bounded, insertion-ordered recovery API for the durable redemption pending journal. Each delivery commits independently; a conflicting/corrupt record stays pending without blocking later valid records, and callers receive aggregate outcomes and remaining depth.
- Added focused tests for conflict isolation, batch continuation and strict batch bounds; tests added, not executed.

### Twitch redemption startup recovery integration
- Wired the bounded pending-journal recovery API into native Twitch adapter startup. A conflicting pending redemption now remains journaled while independent recoverable deliveries are committed; startup no longer aborts at the first conflict.
- Added an adapter-level restart regression test for conflict isolation and successful continuation. Tests added, not executed.

### Twitch redemption recovery diagnostics and retry
- Recovery now reports aggregate failure categories without exposing delivery IDs, redemption identities, payloads or local paths.
- Native adapter startup records recovery health while remaining available after transient store errors. Added identity-free health inspection and an explicit retry method.
- Added focused tests for failure reporting, detached health snapshots and manual retry. Tests added, not executed.

### Twitch redemption recovery surfaced to dashboard and API
- Combined native Twitch runtime health now includes the identity-free pending-delivery recovery snapshot, making startup failures visible through the existing dashboard health payload.
- Added `retry_recovery` to the Commands & Redeems redemptions API, with strict payload validation and an audit event containing aggregate counts only.
- Added focused runtime-health coverage. Tests added, not executed.

### Twitch recovery dashboard controls
- Native Twitch health panel now displays pending/recovered/failed redemption delivery counts, timestamps and safe failure categories.
- Added a guarded dashboard retry control backed by the new recovery API. Storage-unavailable pending counts no longer invalidate the entire health panel.
- JavaScript syntax and browser tests not executed in this remote editing session.

### Twitch redemption recovery endpoint coverage
- Added authenticated API integration coverage for successful retry, aggregate audit metadata, rejection of extra fields, and disconnected-adapter behavior.
- Added dashboard contract coverage for diagnostics rendering, retry request shape and response validation.
- Tests added, not executed.

### Recovery retry degraded-storage response handling
- Dashboard retry response validation now accepts an unknown pending count when the state store itself cannot be read, while still validating all known counts and displaying an explicit unknown-pending message.
- Added a regression assertion for the nullable count contract. Tests not executed.

### Docker localhost Twitch OAuth callback
- Twitch OAuth connect now derives a fixed localhost callback from the browser's dashboard origin when no explicit callback override is configured. This supports a Docker-host browser without router port forwarding; LAN-origin auto-detection is rejected with actionable guidance because Twitch's non-localhost redirect rules differ.
- Added focused resolver tests and updated `.env.example`. Tests not executed in this remote editing session.
- Native Twitch redemption recovery now drains up to four durable-journal pages (4,096 records) per reconciliation cycle, while stopping on shutdown, failure, or lack of progress so large backlogs recover faster without unbounded work.
- Added a focused regression test proving periodic reconciliation drains three durable-journal pages in one cycle and reports the aggregate recovered count.\n- Fixed Twitch EventSub recovery diagnostics to delegate session-readiness handling to the transport, preserving the real retained-notification count while reconnecting instead of incorrectly reporting an empty queue.\n

### Twitch EventSub retained-notification draining
- Periodic/manual EventSub recovery now drains up to four transport batches per cycle, aggregating successful admissions while preserving the transport's readiness and backpressure decisions.
- Stops immediately on an empty queue, shutdown, no progress, or any non-batch continuation reason; recovery remains bounded even during large reconnect backlogs.
- Added regression coverage for multi-batch draining and backpressure no-spin. Tests added, not executed.

### Twitch EventSub delivery retry diagnostics
- Exposed bounded retry-attempt/admission counters, last retry outcome and timestamps, plus the transport batch size in the combined native Twitch health payload.
- Retry outcome is allow-listed and timestamps are finite/nonnegative validated; malformed diagnostic values fail closed without leaking arbitrary transport data.
- Added regression coverage for valid retry telemetry and hostile/malformed values. Tests added, not executed.


### Twitch EventSub retry health dashboard
- Added retry attempt/admission totals, latest outcome, attempt/success timestamps and bounded batch size to the native Twitch runtime health panel.
- Dashboard validation now requires the sanitized retry telemetry contract and rejects unknown outcomes, unsafe counters or invalid timestamps before rendering.
- Browser tests and syntax checks were not run in this remote GitHub editing session.

### Twitch OAuth audit allowlist repair
- Added the bot, broadcaster and moderator OAuth lifecycle events (initiate, connect, denial, disconnect), callback failures and credential updates to the existing strict audit-event allowlist.
- Added a focused integration regression test that writes every supported OAuth audit event through the real audit writer. Tests not executed in this remote editing session.


### EventSub retry telemetry dashboard contract tests
- Extended the focused dashboard contract tests to assert all six retry telemetry fields are rendered and that retry counters, outcome values and timestamps are validated before use.
- Tests were added but not executed in this remote GitHub editing session.

### Twitch localhost OAuth callback resolution consistency
- Fixed the callback handler to resolve the same localhost redirect URI from the validated local request Host when no explicit override is configured, matching the authorization-start flow.
- Updated the successful callback integration test to exercise the blank-override localhost path. Tests not executed in this remote editing session.


### Commands & Redeems retry-safety visibility
- Profile-list diagnostics now show the backend's bounded retry-safety classification (safe after repair, manual review before retry, or no retry required). This makes the distinction between pre-delivery failures and potentially side-effecting handler failures visible without requiring operators to open each profile or infer safety from raw outcome codes.
- Existing diagnostic guidance remains available in the profile row tooltip. Browser verification was not run in this remote editing session.

- Added `tests/test_command_redeem_dashboard.py` to lock the retry-safety labels, allowlist fallback and bounded guidance tooltip contract. Tests were added but not executed in this remote editing session.

### Twitch OAuth dashboard return routing
- Fixed the dashboard root handler to match the URL path independently of its query string, so OAuth return parameters such as `?twitch_oauth=error&grant=bot` load the dashboard instead of returning JSON 404.
- Added a focused HTTP integration regression test for the query-string return URL. Tests not executed in this remote editing session.


### Native Commands & Redeems safe-failure recovery workflow
- The workspace API now includes the dispatch service's bounded (maximum 100), expiring safe-retry candidate metadata. The dashboard renders a dedicated recovery panel and lets operators requeue only deliveries already authorized by the service as failed before the output-handler boundary, using the existing authenticated retry endpoint. Candidate IDs remain scoped to this authenticated operator workflow; ambiguous post-handler failures are not offered for automatic retry.
- Added focused dashboard/API contract tests in `tests/test_command_redeem_safe_retry_dashboard.py`. Tests and browser verification were not executed in this remote GitHub editing session.


### Dispatch history to safe-recovery linkage
- Safe-retry candidates now include the same truncated SHA-256 event fingerprint persisted by dispatch history (never the raw event ID in history). Matching profile history rows display a direct “Retry this delivery safely” action only when the live dispatch service still holds an unexpired pre-handler recovery grant. The existing server-side retry authorization remains the final gate.
- Extended the focused dashboard contract test to cover fingerprint correlation and direct row actions. Tests/browser verification were not executed in this remote GitHub editing session.

### Twitch application credential setup visibility
- The application Client ID/Secret editor now hides itself when the backend reports credentials supplied by the environment (`.env`). It remains visible when environment credentials are absent, allowing initial setup; account Connect controls remain visible.
- Browser verification was not run in this remote editing session.


### Twitch OAuth connect navigation reliability
- The bot-account Connect button now has a capture-phase click handler that prevents default navigation/submission and explicitly starts the existing OAuth flow. The handler also stops duplicate bubbling handlers; the app.js URL is cache-busted so deployed browsers load the corrected handler.
- Browser/Twitch OAuth verification was not run in this remote GitHub editing session.


### Native Twitch bot OAuth direct navigation
- Replaced the bot-account Connect control's JavaScript fetch-and-redirect dependency with a native GET form navigation. The backend now creates the single-use PKCE transaction, sets the HttpOnly browser-binding cookie, audits initiation, and responds with a 303 directly to Twitch. The start route only accepts same-origin dashboard navigation and local-host requests; the existing callback state/cookie validation remains unchanged.
- Browser and live Twitch OAuth verification were not run in this remote GitHub editing session.


### Twitch dashboard primary connect navigation
- The prominent dashboard-level “Connect to Twitch” control now uses the same native browser-navigation OAuth start route as the bot-account card. Removed its JavaScript click binding so it cannot race the native form submission. Both visible entry points now share the same server-side PKCE redirect path.
- Browser and live Twitch verification remain outstanding.

### Native Twitch bot reconnect availability
- The bot-account status refresh no longer disables its Connect button when an existing grant is reported. The native action stays available so operators can explicitly reauthorize/repair a grant; status text still reports the current connection.
- Browser verification was not run in this remote GitHub editing session.


### Native Twitch bot consent reauthorization
- The bot-account browser OAuth start now includes Twitch's `force_verify=true` parameter so reconnecting does not silently reuse a previously approved grant; broadcaster and moderator authorization flows retain their existing prompt behavior.
- Added focused coverage for the authorization URL option. Tests and live Twitch consent verification were not run in this remote GitHub editing session.

### Stream workspace row layout
- Stream-tab integration and settings sections now each occupy a full-width horizontal row instead of sharing a multi-column dashboard grid. Nested controls retain their existing responsive layouts.
- Browser layout verification was not run in this remote editing session.


### Dashboard request-worker starvation fix
- Replaced the persistent dashboard Server-Sent Events connection with a short-lived JSON snapshot request every two seconds. This prevents open dashboard tabs from permanently occupying Waitress workers and blocking the homepage and all API endpoints.
- Browser and container verification is pending deployment.


### Commands & Redeems provider retry-delay visibility
- Typed retryable provider failures now retain a validated Retry-After delay in bounded per-profile diagnostics. The delay is advisory only: the event remains deduplicated and is never automatically replayed, avoiding duplicate chat output until a durable retry scheduler exists.
- Extended the typed-delivery regression test to verify the delay is exposed only for retryable failures and cleared for other outcomes. Tests added; not executed in this remote GitHub editing session.


### Commands & Redeems retry-delay dashboard visibility
- The dashboard's Commands & Redeems processing panel now displays a bounded provider-requested retry wait for retryable output failures. It explicitly labels the delay advisory and confirms that no automatic retry is scheduled.
- Runtime snapshot validation accepts only null/absent or finite 0–86400 second delays. Added a focused dashboard source-contract test; not executed in this remote editing session.


### Twitch OAuth revocation cleanup
- Removed an unreachable duplicate revocation implementation after the lock-protected `revoke_and_clear` path. The active serialized revocation flow remains the single source of truth for remote revoke, response closure and local token deletion.
- Existing focused revocation tests cover successful clearing, failure retention and refresh/revoke serialization; tests were not run in this remote GitHub editing session.

### Broadcaster OAuth usability
- Keep broadcaster authorization available when no channel ID is configured or the authorized account does not match it; populate the channel ID field from the authorized broadcaster identity and prompt the operator to save it.
- Browser OAuth flow verification remains pending.


### HTTPS Twitch OAuth callback host validation
- Corrected browser OAuth start default-port comparison so HTTPS callbacks without explicit ports use 443 rather than HTTP port 80, while retaining same-host/port enforcement.
- Added a focused HTTP integration regression test for an HTTPS localhost callback with an omitted port. Test added; not executed in this remote GitHub editing session.

### Broadcaster authorization control
- Removed status-based disabling of the broadcaster Connect action so the operator can explicitly authorize or reauthorize the broadcaster account at any time. The authorized identity remains the source for automatic channel-ID population.
- Browser interaction verification remains pending.

### Twitch OAuth browser cache
- Bumped the application JavaScript asset version so browsers fetch the latest broadcaster OAuth control and automatic channel-ID population logic instead of reusing the cached pre-fix script.

- Broadcaster OAuth connect now uses an early delegated click handler so a later dashboard initializer error cannot silently prevent the button from binding; dashboard JS cache key bumped. Browser verification still required.

- Removed Twitch's rejected `channel:read:stream_schedule` permission from broadcaster OAuth requests and added a regression test that validates the generated authorization scope list. Focused test added; execution pending.

### HTTPS Twitch OAuth session-cookie protection
- Automatically enables the OAuth browser-binding cookie's Secure attribute whenever the configured callback uses HTTPS, even when the optional environment toggle is left at its HTTP-compatible default. Start, callback, and cookie-clearing paths share the same policy.
- Extended the HTTPS callback-start integration test to assert the Secure attribute. Test added; not executed in this remote GitHub editing session.

### HTTPS Twitch OAuth callback default-port validation
- Callback Host validation now applies HTTPS port 443 when the browser omits an explicit port, matching the authorization-start route and the configured HTTPS redirect URI.
- Updated the successful callback integration test to use an HTTPS localhost callback with an omitted Host port and verify the Secure clearing cookie. Test added; not executed in this remote GitHub editing session.

### Native Twitch disconnect-to-status integration coverage
- Added an HTTP integration test using the real OAuth client and private token store: disconnect invokes remote revocation, closes the provider response, clears the saved grant, and the immediately following authenticated status request reports disconnected.
- The test uses a mocked Twitch transport; no live Twitch request or test execution was performed in this remote GitHub editing session.


### Broadcaster OAuth channel identity auto-configuration
- A successfully authorized broadcaster's numeric Twitch user ID is now persisted automatically when the configured channel ID is empty or still matches the previous saved value.
- The update uses a compare-and-set settings write for only `twitch_broadcaster_user_id`, preserving unrelated unsaved connection edits and preventing stale settings from being overwritten.
- Updated dashboard asset cache key. JavaScript syntax and browser/OAuth verification were not run in this remote editing session.


### Native provider settings-save audit repair
- The settings bulk/reset audit writer now accepts bounded arrays containing only known safe setting keys, matching the metadata emitted by the settings endpoints. This prevents a committed settings write from being misreported as failed when audit validation rejects `changed_keys`/`reset_keys`.
- Added focused regression tests for valid provider-setting audit metadata and rejection of unknown/oversized key arrays. Tests added; not executed in this remote GitHub editing session.


### Native provider settings read-back compatibility
- The settings API now returns the complete six-field Streamer.bot connection snapshot with safe defaults for fields absent from older settings files. This lets the dashboard verify provider-mode saves instead of treating a successful write as unknown because a legacy install omitted newly introduced fields.
- Backend/API regression verification has not yet been executed in this remote GitHub editing session.


### Connection editor compare-and-set correction
- Conflict responses now preserve the backend's exact conflicting setting keys in the dashboard status instead of repeating an unqualified “another editor” warning. This identifies whether the race is tied to a specific provider field; the draft remains intact and the canonical baseline is still refreshed before another save. Browser verification remains pending.
- Reverted API read-back default expansion because it erased the distinction between unset legacy keys and explicitly stored defaults, causing perpetual compare-and-set conflicts.
- Connection saves now submit only fields that differ from the editor's saved baseline, with expected-value snapshots scoped to those fields. Conflict read-back normalizes legacy defaults for display while preserving actual key-presence metadata for the next save.
- Updated dashboard asset cache key. Browser and backend verification have not been run in this remote GitHub editing session.


### EventSub reconnect URL expiry fallback
- A chained reconnect handoff can supply a replacement URL that expires before the worker connects. The transport now falls back to Twitch's fresh EventSub endpoint after a failed reconnect-target attempt, including fatal integration exceptions, instead of retrying the one-shot URL indefinitely.
- Added a worker-level regression covering a successful first handoff, an expired chained handoff URL, and recovery through the fresh endpoint. Test added; not executed in this remote GitHub editing session.


### Native command AI event context enrichment
- Expanded the strict JSON-data allowlist used by live AI command/redeem execution and preview to include normalized event type/resource identity, Twitch login/type/role/subscription metadata, counters, and first/returning-chatter metadata. Provider values remain untrusted JSON data, separate from creator instructions.
- Extended live-dispatch and preview regression assertions for the additional fields. Tests added; not executed in this remote GitHub editing session.


### Native chat command identity context
- Preserved the Twitch chatter login through normalized EventSub command admission and exposed validated user_login, display name, primary role, subscription flag, event type and canonical command resource identity to command templates/AI JSON context. Login values are strictly validated at the dispatch boundary; malformed logins fail closed.
- Added service and runtime regression coverage for context propagation and malformed-login rejection. Tests added; not executed in this remote GitHub editing session.

### Native Twitch redemption event identity context
- Reward dispatch now exposes the normalized channel.reward_redemption event type and canonical Twitch reward-definition ID alongside the existing redemption delivery identity, redeemer and reward metadata.
- Added the canonical reward resource ID to both live and preview AI context allowlists, with service/runtime assertions covering the real normalized event path. Tests added; not executed in this remote GitHub editing session.

### Native Twitch redeemer identity validation
- Tightened the reward dispatch boundary to accept only Twitch-compatible redeemer logins (1–25 ASCII letters, digits or underscores) when a login is supplied, and normalize accepted logins to lowercase before templates/history/AI context.
- Added a regression test proving malformed normalized redemption logins are rejected before queue admission. Test added; not executed in this remote GitHub editing session.

### Native Twitch redemption update identity mapping
- Extended runtime regression coverage to assert that Twitch redeemer login and display name survive normalization for redemption status-update events as well as new redemptions. These fields remain status-only metadata and do not trigger reward execution.
- Test added; not executed in this remote GitHub editing session.


### Native Twitch normalized chat identity completeness
- Tightened the normalized EventSub chat admission boundary to require a valid Twitch chatter login before queueing. The lower-level direct dispatch API remains backward-compatible, while incomplete provider events now fail closed instead of silently losing actor identity.
- Added regression coverage for missing and malformed logins and updated the valid normalized-event fixture. Tests added; not executed in this remote GitHub editing session.


### Native Commands & Redeems typed delivery outcomes
- Preserved provider DeliveryResult objects at the native chat output boundary instead of collapsing every non-sent result to False. Retryable failures retain their bounded retry delay for dispatch diagnostics; unknown outcomes remain explicitly ambiguous and are never automatically replayed. Multi-chunk partial-delivery behavior remains fail-closed.
- Added focused regression tests for retryable and unknown result preservation. Tests added; not executed in this remote GitHub editing session.


### Native multi-chunk delivery ambiguity
- Corrected the typed outcome for a later Twitch chat chunk failing after an earlier chunk was confirmed sent. Even if the failed chunk alone is retryable, the overall response is now classified as unknown/partial so downstream operators and dedupe policy cannot mistake it for a safely replayable whole response.
- Clarified the native execution return type and added regression coverage. Tests added; not executed in this remote GitHub editing session.


### Native Commands & Redeems safe-retry payload binding
- Bound operator-authorized safe retries to the original admitted event context. Callers may repair the matching profile configuration, but cannot substitute a different chatter/redeemer identity or event payload under the original provider delivery ID. Retry always reuses the retained original context.
- Added regression coverage for rejected context substitution and successful replay of the retained payload. Tests added; not executed in this remote GitHub editing session.


### Commands & Redeems confirmed-dispatch telemetry
- Corrected worker diagnostics so `worker_last_success_at` advances only after a confirmed successful dispatch; classified failures no longer appear as successful work. Added a focused regression for blocked output followed by confirmed success. Tests added; not executed in this remote GitHub editing session.


### Commands & Redeems safe-retry admission consistency
- Safe retry grants are now issued only when both durable and in-memory delivery fingerprints were successfully released. Partial cleanup failure is classified for operator review rather than exposing a retry action that the queue would reject. Added a focused regression; tests not executed in this remote GitHub editing session.


### Native Twitch command authorization hardening
- Native chat permission resolution now verifies that any broadcaster badge belongs to the configured broadcaster user ID before granting broadcaster-level access. Added a regression covering spoofed/mismatched actor identity and the valid broadcaster case. Tests added; not executed in this remote GitHub editing session.


### Native Twitch event account binding
- Native chat and reward dispatch now require the normalized event's account identity to explicitly match its broadcaster channel identity. Events with a missing account binding are rejected before profile resolution or queue admission. Added coverage for chat, reward creation, and reward status updates. Tests added; not executed in this remote GitHub editing session.

### Fix Docker regression-test discovery
- Removed the `tests` exclusion from `.dockerignore` and explicitly copied `tests/` into the backend image. The test package marker was already present; the previous image simply omitted the directory. Rebuild the backend image before running unittest discovery. Tests have not yet been executed.

### Verify late redemption creation ordering
- Added restart-path regression coverage for an EventSub terminal update committed before its corresponding creation delivery. A late creation delivery is acknowledged without replacing the already-known terminal state.
- Test added; not executed in this remote GitHub editing session.

### Redact EventSub delivery identities from recovery diagnostics
- Recovery now returns per-item outcomes in journal order without using provider delivery IDs as response keys. This closes an identity leak in the recovery diagnostics while retaining processed/remaining counts and bounded failure categories.
- Updated focused tests to assert ordering and verify that neither successful nor failed delivery IDs appear in the returned diagnostics. Tests added/updated; not executed in this remote GitHub editing session.

### Commands & Redeems regression-suite repair
- Bounded worker wait values to 60 seconds so untrusted/extreme timeout inputs cannot request multi-year waits from queue primitives.
- Corrected queue identity tests to use actual control characters, and corrected profile-store fixtures to use account-scoped identities and owner-only file modes. Oversized profile documents now produce the documented validation error after safe file metadata checks.
- Focused tests must be rerun in the deployed backend image; remote GitHub editing cannot execute the container suite.


### Overflow recovery incomplete-reward fairness
- The durable reward-catalog cursor now advances only after a reward's history scan completes. Invalid/repeated pagination cursors, unavailable resume checkpoints, and page-limit exhaustion leave the catalog cursor on the incomplete reward so the next reconciliation cycle resumes it rather than rotating past it until the catalog wraps.
- Added a focused regression for an invalid Helix pagination cursor. Test added; not executed in this remote GitHub editing session.


### Safe retry grant concurrency
- One-shot operator retry grants now reserve their provider delivery identity while a retry is being submitted. Concurrent requests for the same grant receive `safe_retry_in_progress` rather than racing the queue/dedupe transition; the reservation is always released on every return or exception path.
- Added a threaded regression proving only one concurrent caller can submit a grant. Test added; not executed in this remote GitHub editing session.


### Safe retry dashboard in-progress visibility
- Safe-retry candidate snapshots now expose whether a one-shot grant is currently being submitted. The Commands & Redeems dashboard disables that candidate's retry button and labels it as in progress, avoiding confusing duplicate operator clicks while the backend rejects concurrent attempts.
- Added service-level concurrency visibility assertions and dashboard contract coverage. Tests added; not executed in this remote GitHub editing session.


### Safe retry capacity preserves active recoveries
- Safe-retry grant capacity management now excludes grants currently being submitted from eviction. When all retained grants are in flight, only the newly generated grant is dropped and the eviction counter records it; active retries retain their one-shot authorization even under grant pressure.
- Added a regression that fills the grant store with 512 in-flight retries and verifies a new pre-delivery failure cannot evict any active grant. Test added; not executed in this remote GitHub editing session.


### Safe retry expiry during active submissions
- Expiry cleanup in retry admission, candidate listing and diagnostics now preserves a grant while its one-shot submission is in flight. Once the attempt finishes, an expired transiently-failed grant is purged normally; concurrent callers continue to receive the in-progress outcome.
- Added a threaded regression that advances the monotonic clock past grant expiry during a blocked submission and verifies the grant remains visible/owned until the attempt completes. Test added; not executed in this remote GitHub editing session.


### EventSub recovery audit classification
- Manual recovery audit events now distinguish required chat subscription retries from optional subscription-family retries. The audit metadata retains the selector and bounded scheduled count, but required chat recovery no longer appears under an optional-recovery event name.
- Added a webapp route contract assertion for both event classifications. Test added; not executed in this remote GitHub editing session.


### Repair Commands & Redeems native dispatch regressions
- Fixed the Twitch adapter regression test's malformed mock setup, corrected native profile identity and malformed-input fixtures, and aligned safe-retry/dispatch diagnostics expectations with the current fail-closed admission contract.
- Hardened reward-status validation ordering, preserved punctuation during URL redaction, and normalized invalid queue-envelope outcomes to the public context-validation result. Focused service and adapter tests must be rerun in the deployed backend image.


### EventSub dashboard retry contract test repair
- The retry dashboard contract suite now loads the HTML fixture used by its retained-delivery control assertion. This removes a test setup `AttributeError` that previously prevented the EventSub dashboard retry regressions from completing.


### Required EventSub retry activity telemetry
- Required chat recovery now reports `running` as active queued scheduler work, matching optional recovery telemetry. Its retry countdown remains `None` while the provider reconciliation call is already executing.
- Added a focused diagnostics regression for the running state. Test added; not executed in this remote GitHub editing session.


### Native Twitch required-chat recovery controls
- The dashboard now disables the required-chat retry action when recovery is already scheduled, manually queued, or running, and displays the matching state. Blocked/exhausted retries remain manually actionable.
- Added a dashboard contract regression for active required-chat scheduler states. Test added; not executed in this remote GitHub editing session.

### Native Twitch targeted optional retry controls
- Per-event recovery buttons now reflect the scheduler state for their own subscription: scheduled, queued, and running retries are disabled and labeled with the active state. Other unresolved optional subscriptions remain independently actionable.
- Added a focused dashboard source-contract regression. Test added; not executed in this remote GitHub editing session.

### Native Twitch bulk optional retry state
- The bulk optional-subscription recovery action now disables only when every currently unavailable optional subscription already has scheduled, queued, or running recovery. Partially queued inventories can still schedule recovery for the remaining subscriptions.
- Added a focused dashboard source-contract regression. Test added; not executed in this remote GitHub editing session.

### Native Twitch scheduled-retry idempotency
- Manual optional-subscription recovery now treats already scheduled retries as active, alongside queued and running work. Repeated bulk or targeted requests no longer reset their attempt counters or push their retry deadlines forward.
- Added a focused scheduler regression asserting the existing retry state and deadline remain unchanged. Test added; not executed in this remote GitHub editing session.

### Native Twitch scheduler clock consistency
- EventSub now reuses the validated loop timestamp when setting the next periodic retry check after provider recovery. It no longer invokes the injected clock again after recovery callbacks, avoiding unnecessary host-code execution and a late clock exception that could terminate the worker.
- Updated the focused serve-loop regression to assert no extra clock sample is required. Test updated; not executed in this remote GitHub editing session.
- Native dispatch regression cleanup: corrected reward-status validation fixtures, output-blocked diagnostic assertions and retry-capacity profile schema; repaired Twitch adapter test line continuation. Focused service/adapter tests still require a local rerun.

### Native Twitch session-scoped retry wakeups
- A new EventSub session now clears any pending optional-retry wakeup while holding the scheduler status lock. Manual retry signals from a retired session can no longer trigger a redundant recovery turn in the replacement session.
- Extended the session-handoff regression to seed and verify clearing of a stale wakeup. Test updated; not executed in this remote GitHub editing session.

### Native Twitch retry-state validation
- Required and optional retry scheduling, manual retry admission, and diagnostics now type-check retry status values before set membership. Malformed/unhashable status data is treated as inactive instead of raising and interrupting the EventSub worker or API path.
- Added regression coverage for list-valued retry statuses in both due helpers. Test added; not executed in this remote GitHub editing session.

### Native Twitch malformed retry-record recovery
- Optional retry scheduling now replaces a malformed non-dictionary retry record with a clean scheduled record before inspecting or mutating it. Corrupt internal retry state can no longer raise an attribute error and terminate the EventSub worker.
- Added a focused scheduler regression for a list-valued retry record. Test added; not executed in this remote GitHub editing session.

### Native Twitch optional retry deadline safety
- Optional retry claims now use the shared finite-number deadline validator instead of comparing an untrusted deadline directly. Corrupt deadline values are treated as due, consistent with scheduler diagnostics, rather than raising TypeError and killing the recovery worker.
- Added a scheduler-level regression proving an optional contract with a malformed deadline is still claimed safely. Test added; not executed in this remote GitHub editing session.

### Native Twitch malformed retry wakeup
- The optional retry due-check now wakes the EventSub scheduler when an unavailable subscription has a malformed retry record. Previously the worker could skip the scheduler entirely, leaving the malformed record unrepaired indefinitely despite the scheduler's new repair logic.
- Added a due-check regression proving a malformed record is considered actionable. Test added; not executed in this remote GitHub editing session.

### Consistent fresh-consent behavior across Twitch OAuth grants
- Every dashboard OAuth connect route (bot, broadcaster, and moderation) now requests Twitch `force_verify=true`, matching the browser redirect flow. Reconnecting after disconnect therefore consistently requests a fresh consent screen rather than silently reusing an existing authorization session.
- Added HTTP integration coverage for all three grant routes. Test added; not executed in this remote GitHub editing session.

### Native Twitch chat context for Actions
- The native `channel.chat.message` Action envelope now preserves reply/thread metadata, user badges, roles, and chat color from EventSub. Native Action triggers and subactions can use the same context already present in the provider event instead of receiving only flattened message text and user identity.
- Added a runtime regression covering reply parent/thread identifiers, badge and role arrays, and color. Test added; not executed in this remote GitHub editing session.

### Native Twitch chat badge and color propagation
- EventSub chat normalization now retains validated badge metadata (`set_id`, `id`, and `info`) alongside the existing derived role list. The runtime adapter validates and maps badges plus chat color into the canonical user object consumed by native Actions.
- Added adapter regression coverage for badge and color propagation. Test added; not executed in this remote GitHub editing session.

### Native chat notification participant context
- Chat notification mapping now exposes validated badge metadata and color directly on the `chatter` identity, matching the shape available on regular chat messages. Native Actions can filter or format subscription/announcement/raid notice chatter consistently without unpacking raw top-level EventSub fields.
- Added propagation and malformed-metadata regression tests. Tests added; not executed in this remote GitHub editing session.

### Native moderation event broadcaster context
- Ban and unban runtime events now include a consistent `broadcaster` identity object alongside the affected `user` and acting `moderator`. Optional broadcaster login/display-name fields are validated when supplied; the authoritative broadcaster ID always comes from the normalized event channel.
- Added regression coverage for both ban and unban mapping. Test added; not executed in this remote GitHub editing session.

### Standardized Twitch warning and trust-event participants
- Warning send/acknowledgement, unban-request create/resolve, and suspicious-user message/update events now expose consistent `broadcaster` and `user` identity objects, plus `moderator` when Twitch supplies an acting moderator. Existing flat EventSub fields remain for backwards compatibility; events without a moderator do not fabricate one.
- Extended mapping regressions for warning and suspicious-user paths. Test additions not executed in this remote GitHub editing session.

### Follow and raid broadcaster context
- Native Follow events now expose a `broadcaster` identity alongside the follower `user`. Native Raid events expose the target channel through the same `broadcaster` alias while retaining the existing `to_broadcaster` field for compatibility. This makes broadcaster-scoped Action filters consistent across event families.
- Extended follow and raid adapter assertions. Tests added; not executed in this remote GitHub editing session.


### Moderator OAuth button remains actionable during dashboard initialization failures
- Added an early delegated click handler for the native moderator authorization control, matching the broadcaster control's resilience. It starts the existing moderator OAuth flow even if a later dashboard initializer fails, and prevents duplicate handling by the normal listener.
- Added a dashboard regression assertion for the delegated handler. Test added; not executed in this remote GitHub editing session.

### Cheer, subscription and redemption broadcaster context
- Native Cheer, Subscription, and RewardRedemption runtime envelopes now expose a common `broadcaster` identity object using the normalized channel ID plus available broadcaster login/display name. Existing participant, reward, subscription and lifecycle payloads remain unchanged.
- Extended focused adapter assertions across all three event families. Tests added; not executed in this remote GitHub editing session.

### AutoMod broadcaster context
- Native AutoMod hold and decision events now expose a consistent `broadcaster` identity alongside the affected `user` and acting `moderator`. The broadcaster ID comes from the normalized channel context, while available login/display-name values are preserved from EventSub.
- Extended AutoMod adapter regression assertions. Tests added; not executed in this remote GitHub editing session.

### Guest Star and Shared Chat participant context
- Guest Star events now expose a structured `broadcaster` identity and, when present, a structured `guest` identity while retaining flat provider fields. Shared Chat events now expose both `broadcaster` and `host_broadcaster` identity objects for consistent native Action filters across multi-channel sessions.
- Extended focused adapter assertions for Guest Star and Shared Chat. Tests added; not executed in this remote GitHub editing session.

### Twitch lifecycle and stream broadcaster context
- Hype Train, Poll, Prediction, Goal, and Charity Campaign events now expose a common structured `broadcaster` identity alongside their original event fields. Stream online/offline events expose the same identity at the runtime data root while retaining the complete original stream payload under `stream`.
- Extended lifecycle and stream adapter assertions. Tests added; not executed in this remote GitHub editing session.

### Structured Shared Chat participant identities
- Shared Chat participant entries now retain their original flat broadcaster fields and also expose a nested `broadcaster` identity object. Each participant is validated before runtime dispatch, giving Actions a consistent identity shape for the host and every joined channel.
- Added regression coverage for nested participant identity mapping. Test added; not executed in this remote GitHub editing session.

### Shared broadcaster identity contract at the adapter boundary
- `normalized_twitch_event_to_runtime()` now guarantees a root-level `broadcaster` identity for every native Twitch runtime event. The normalized event channel ID is authoritative; available login/display-name values are filled from EventSub fields without overwriting specialized mapped values. Malformed objects and conflicting broadcaster IDs fail closed. This centralizes the contract across event families and protects future additions from forgetting the shared identity.
- Added regression coverage for automatic identity insertion, preservation of richer identity data, and rejection of channel/broadcaster mismatches. Tests added; not executed in this remote GitHub editing session.

### Central broadcaster display-identity validation
- The adapter boundary now rejects malformed optional broadcaster login/display-name values (wrong type, blank strings, or values over 256 characters) whether they originate in a specialized mapper or flat EventSub fields. This keeps the shared broadcaster object safe and predictable for native Actions.
- Added regression coverage for invalid login/name types and bounds. Tests added; not executed in this remote GitHub editing session.

### Channel-bound native Twitch threaded replies
- Extended `OutboundMessage` with an optional reply channel identity and require parent message ID/channel ID to be supplied together. The native Action executor attaches the channel ID only after validating the triggering event as a Twitch chat message whose broadcaster matches the canonical channel. `TwitchChatSender` rejects missing or mismatched reply-channel context before any Helix request, preventing a valid parent ID from being reused against a different configured channel.
- Added/updated focused contract, Action service and sender regressions. Tests added; not executed in this remote GitHub editing session.

### Threaded reply compatibility guard
- Preserved existing internal chat and command/redeem reply paths that rely on the sender's fixed configured broadcaster channel: a parent message ID may remain channel-unannotated for legacy callers, but any explicit channel ID is checked against the sender's configured channel before Helix delivery. New native Action replies always carry the verified originating channel. A channel ID without a parent remains invalid.
- Added contract coverage for legacy parent-only replies while retaining explicit mismatch rejection tests. Tests added; not executed in this remote GitHub editing session.

### Atomic Twitch chat send cooldown admission
- `TwitchChatSender` now serializes the cooldown check and Helix send as one sender-scoped operation. Concurrent messages can no longer all pass the preflight check while the first request is in flight and then continue posting after that request establishes a 429 cooldown. Waiting sends re-check cooldown before any network request.
- Added a threaded regression test that blocks the first POST, returns a 429 with `Retry-After`, and verifies the waiting second message is rejected by cooldown without a second HTTP request. Test added; not executed in this remote GitHub editing session.

### Twitch 429 fallback cooldown
- When Twitch explicitly rejects a chat send with HTTP 429 but omits valid `Retry-After` and `Ratelimit-Reset` timing, the sender now applies a one-second local cooldown. This avoids an immediate retry storm while keeping the fallback short; valid provider timing remains authoritative.
- Updated regression coverage for malformed and unbounded timing headers to assert the bounded fallback and active cooldown. Test added; not executed in this remote GitHub editing session.

### Confirmed Twitch send acknowledgement hardening
- A confirmed `is_sent: true` response remains a successful delivery even if Twitch returns a malformed optional `message_id` (control characters, invalid Unicode surrogate, wrong type, empty, or oversized). Such IDs are discarded rather than allowing `DeliveryResult` validation to raise after the public message has already been sent.
- Added regression coverage for malformed optional IDs while asserting the result remains `sent`. Test added; not executed in this remote GitHub editing session.

### Preserve normalized Twitch source events during runtime mapping
- The adapter's shared broadcaster/metadata enrichment now copies the root payload and the nested objects it mutates. Specialized event mappers can retain references to the original normalized EventSub data; runtime envelope construction no longer mutates those source dictionaries when adding canonical broadcaster identity or metadata.
- Added regression coverage asserting the source event's broadcaster and metadata dictionaries remain unchanged while the returned runtime envelope receives canonical fields. Test added; not executed in this remote GitHub editing session.

### Deep isolation of normalized Twitch event payloads
- Strengthened the runtime mapping boundary to deep-copy the normalized event payload before enrichment. The previous shallow copy protected broadcaster and metadata dictionaries but still shared nested message fragments, badges, and other mutable EventSub objects with the source event. Runtime consumers can now safely mutate their envelope without changing the normalized source record.
- Extended the source-immutability regression to mutate a nested message fragment and assert the original payload remains unchanged. Test added; not executed in this remote GitHub editing session.

### Required broadcaster identity at Twitch runtime boundary
- `normalized_twitch_event_to_runtime` now rejects Twitch events with a missing, empty, or whitespace-only `channel_id` before mapping or enriching the payload. Twitch runtime envelopes must always be attributable to one broadcaster; generic `NormalizedEvent` keeps its optional channel field for other providers, while the Twitch-specific adapter enforces its stronger requirement.
- Added regression coverage for all three missing/blank channel cases. Test added; not executed in this remote GitHub editing session.


### Native Twitch connection diagnostics
- EventSub connection retries now publish a safe failure category (exception type only) to the runtime status instead of silently reporting `reconnecting`; this helps distinguish transport, welcome, and subscription failures without exposing provider response details.

### Native Twitch channel tag clearing
- `twitch.channel.set_tags` now accepts an empty tag list, allowing creators to remove all existing channel tags through the native Action. The existing upper bound of ten, per-tag length/character checks, and case-insensitive duplicate rejection remain enforced.
- Added regression coverage confirming an empty list validates as an intentional clear operation while malformed tags remain rejected. Test added; not executed in this remote GitHub editing session.

### Keep dashboard snapshots alive when an optional panel fails
- Guarded native Twitch/recovery dashboard panel refreshes so a missing or stale-cached optional script cannot throw during snapshot rendering and make the entire Dashboard report a failed refresh. Panel failures are isolated to the affected panel; the authoritative runtime snapshot still renders.
- Browser verification not run in this remote GitHub editing session.

### Surface Native Twitch subscription progress on the Dashboard
- The runtime snapshot now carries a bounded, credential-safe Native Twitch lifecycle detail. EventSub reports when it is confirming the required `channel.chat.message` subscription and when that subscription succeeds before optional event families are reconciled; the Dashboard displays this detail instead of a generic state label.
- Browser and Python tests were not run in this remote GitHub editing session. The dashboard snapshot renderer now isolates optional panel failures, and the app script URL was cache-busted so deployed browsers load the fix.

### Native Twitch content-classification label clearing
- `twitch.channel.set_content_classification_labels` now accepts an empty labels object as an intentional clear operation, matching the native Action's full-replacement semantics. Supported label IDs, strict boolean states, broadcaster identity validation, and unknown-field rejection remain enforced.
- Added regression coverage for an empty clear configuration while retaining rejection tests for unknown IDs, non-boolean states, invalid broadcaster IDs, and extra fields. Test added; not executed in this remote GitHub editing session.

### Match the Native Actions editor to the reference workbench
- Reworked the action list into compact columns for Name, Enabled, Options, Triggers and Queue, retaining selection, drag-to-group and action selection behavior. Updated the two-pane workbench styling so the left action catalogue and right Triggers/Sub-Actions editors read like the supplied Streamer.bot Actions reference without introducing a Streamer.bot runtime dependency.
- Browser verification was not run in this remote GitHub editing session; the app script URL was cache-busted for deployment.

### Opaque Twitch chat message IDs in delete Actions
- `twitch.chat.message.delete` no longer assumes chat message IDs are numeric or limited to 32 characters. The validator now accepts bounded opaque IDs up to 256 characters, while rejecting whitespace, control characters, missing IDs, oversized values, and unsupported fields. This supports EventSub/Helix message identifiers without weakening input bounds.
- Updated regression coverage to accept a non-numeric opaque identifier and reject malformed/oversized values. Test added; not executed in this remote GitHub editing session.

### Native Twitch AutoMod trigger dispatch
- Fixed a runtime shape mismatch that silently prevented normalized provider-adapter AutoMod events from reaching Native Actions. The runtime previously required a nested `data.automod` object, while the adapter emits the normalized AutoMod fields directly under `data`. Event detection and dispatch now accept the adapter's flat envelope and preserve compatibility with the older nested form.
- Added a runtime regression that feeds the flat AutoMod-held envelope and asserts a normalized `automod.message.hold` event reaches Native Actions with the message, user, channel, and hold metadata intact. Test added; not executed in this remote GitHub editing session.


### Native Actions context-menu workflow
- Added categorized right-click menus to the Triggers and Sub-Actions work areas. Menus are populated from the existing native trigger/sub-action catalogues, include live search and expandable categories, and reuse the existing add/validation flows. No external automation host is required.


### Native Twitch EventSub connection fix
- Removed the unsupported `enable_multithread` option from `websocket-client` `create_connection()`; multithread support is enabled by default. Added regression coverage for the factory arguments.

### Native Twitch AutoMod event alias compatibility
- Runtime dispatch now recognizes both provider-envelope naming pairs: `AutoModMessageHold` / `AutoModMessageUpdate` and `AutoModMessageHeld` / `AutoModMessageModerationUpdated`. Hold aliases normalize to `automod.message.hold`; both update aliases normalize to `automod.message.update`. This closes a mismatch between the adapter's two supported envelope mappers and the runtime trigger gate.
- Added regression coverage for the moderation-updated alias with the nested AutoMod payload, asserting the approved decision and opaque message ID reach Native Actions. Test added; not executed in this remote GitHub editing session.


### Twitch application credential source
- Environment-provided Twitch application credentials now take precedence over older dashboard-saved credentials, and the status endpoint reports the active source accurately. Added regression coverage for precedence and partial environment configuration.

### Twitch AutoMod level contract alignment
- Tightened normalized AutoMod hold-event validation to accept only Twitch's supported AutoMod levels 0–4, matching the Native Action trigger router's existing level filter contract. The adapter previously admitted values up to 100, allowing malformed events that could never match a valid level-filtered trigger.
- Added rejection coverage for negative, over-range, boolean, and fractional levels; corrected the runtime dispatch fixture to use level 4. Tests added/updated; not executed in this remote GitHub editing session.

### Native Twitch AutoMod mapper validation parity
- Tightened the provider's runtime-envelope mapper to enforce the same AutoMod hold contract as the normalized-event mapper: levels must be integer 0–4 (excluding booleans), category and held timestamp must be nonblank, and message text must be nonblank. This prevents malformed normalized events from slipping through the second mapping boundary.
- Added regression coverage for negative/over-range/fractional/boolean levels and blank category, timestamp, or message text. Test added; not executed in this remote GitHub editing session.


### EventSub WebSocket handshake compatibility
- Removed the optional Origin-suppression handshake keyword from the EventSub connection factory. Twitch does not require it, and websocket-client versions differ in forwarded handshake keyword support. The connection now uses only the bounded handshake timeout.

### Native Twitch AutoMod optional identity parity
- Aligned the normalized-event runtime mapper with the provider-envelope mapper: broadcaster, moderator, and viewer IDs remain required, while login/display-name fields are optional and validated when supplied. Valid AutoMod events are no longer rejected solely because Twitch omits optional profile fields.
- Added regression coverage for absent optional viewer, moderator, and broadcaster profile fields while preserving required participant IDs. Test added; not executed in this remote GitHub editing session.

### Native Twitch AutoMod optional-profile mapping fix
- Fixed the runtime-envelope mapper to use optional lookups for viewer and moderator login/display names. Its validation already allowed these Twitch profile fields to be absent, but direct dictionary indexing still raised `KeyError` during envelope construction. Missing optional fields now map to `None`, consistent with the normalized-event mapper.
- Added regression coverage for absent viewer/moderator/broadcaster profile fields through the runtime-envelope path. Test added; not executed in this remote GitHub editing session.

### Native Twitch AutoMod hold timestamp validation
- Both normalized-event mapping paths now parse `held_at` as an ISO-8601 timestamp and require an explicit timezone. Previously a non-empty arbitrary string or timezone-naive timestamp could pass the adapter boundary and produce ambiguous moderation context.
- Added regression coverage for malformed, blank, and timezone-naive hold timestamps. Test added; not executed in this remote GitHub editing session.

### Strict RFC3339 validation for native Twitch AutoMod holds
- Consolidated duplicated hold-time parsing into `_validate_twitch_rfc3339_timestamp` and now require the RFC3339 date-time shape (`T` separator and explicit `Z` or `±HH:MM` offset) before parsing. Python's general ISO parser accepts several non-RFC3339 forms; those ambiguous inputs are now rejected consistently by both normalized-event mapping boundaries.
- Added regression coverage for space-separated, compact/basic ISO, timezone-naive, and compact-offset timestamps. Test added; not executed in this remote GitHub editing session.

### Native Actions categorized context-menu correction
- Fixed right-click trigger/sub-action menus grouping each trigger under its display name. Trigger catalogue options now retain their declared category in `data-category`, and the context menu uses that metadata before applying prefix-based fallback grouping for sub-actions. Added `moderation` to the Twitch fallback category map.
- Added static editor regression coverage ensuring declared catalogue categories drive grouping and display labels are not parsed as category names. Test added; not executed in this remote GitHub editing session.

### Native Actions nested sub-action categories
- Expanded the right-click picker to support collapsible nested categories. Twitch operations are split into Chat, Channel, Channel Points, Moderation, Stream, Clips, Raids, and Community; Core helpers are grouped into Variables, JSON, Text, and Arguments; points and membership operations receive dedicated subgroups. Trigger catalogue categories remain authoritative and unchanged.
- Added editor contract coverage for nested category rendering and representative Twitch/Core groupings. Test added; not executed in this remote GitHub editing session.

### Native Actions keyboard-accessible context picker
- Added keyboard navigation to trigger/sub-action right-click menus: Arrow Up/Down cycles available actions, Home/End jump to boundaries, Arrow Right expands a focused nested category and focuses its first action, Arrow Left collapses the active nested category, and Escape closes the picker. Mouse selection and search behavior remain unchanged.
- Added editor contract coverage for navigation keys and nested expansion/collapse. Test added; not executed in this remote GitHub editing session.

### Native Twitch EventSub dashboard diagnostics wiring
- Fixed the runtime snapshot contract: the dashboard's EventSub panel now receives the combined native Twitch health payload instead of looking for a field the runtime never published. The diagnostics endpoint now returns the combined transport, required/optional subscription, retry, history, and notification health data, and includes the current safe runtime detail.
- Added the runtime detail to the operator diagnostics view and cache-busted the updated dashboard script. This repairs observability; it does not by itself prove a live Twitch connection. Focused tests and live Twitch verification remain to be run.

### Native Twitch lifecycle and EventSub diagnostics repair
- Fixed the post-subscription TypeError: the runtime was reporting each asynchronous Twitch lifecycle transition a second time directly to the provider registry, bypassing the operation-bound reporter and omitting its required generation argument. The adapter's already-installed reporter is now the sole lifecycle publisher.
- Corrected the combined health contract so the main dashboard receives a scalar `eventsub` transport name instead of a nested object, while preserving detailed transport counters separately.
- The EventSub workspace now receives the adapter's full transport diagnostics (actual worker/session state, required chat subscription, subscription inventory, retries and connection history), rather than the compact runtime health summary. Added/updated focused regression assertions; tests have not yet been executed in the deployment environment.

### Native Actions nested bulk duplication
- Fixed bulk sub-action duplication so selecting a parent group/condition and one of its descendants duplicates both selected items in their respective sibling collections. Previously, selecting a parent suppressed traversal into its children, silently skipping separately selected descendants.
- Added a focused editor source-contract regression test. Test added; not executed in this remote GitHub editing session.

### Native Actions bulk selection consistency
- Reconcile selected trigger and nested sub-action IDs against the currently selected action whenever its editor rerenders. Removing a selected row individually can no longer leave stale IDs that keep bulk controls enabled or cause later bulk operations to report success without affecting a live item.
- Added a focused editor regression assertion. Test added; not executed in this remote GitHub editing session.

- Twitch EventSub reconnect diagnostics now include the safe source file, line, and function for unexpected exceptions (without exposing exception messages or credentials), so the remaining post-subscription TypeError can be traced precisely on the next runtime attempt.

### Native Actions bulk selection feedback
- Bulk controls now count live trigger/sub-action rows (including nested sub-actions), display available/selected counts, disable Select all when there are no rows or all rows are selected, and disable Clear selection when the selection is empty. This keeps the toolbar's enabled state aligned with the actual editor contents.
- Added a focused source-contract regression test. Test added; not executed in this remote GitHub editing session.

- Added `tests/run_twitch_connection_checks.py`, a single focused runner covering EventSub subscription/reconnect behavior, adapter lifecycle, runtime callback generation fencing, and dashboard diagnostics; it reports one concise pass/fail summary for backend-container execution.
### Native Actions bulk toolbar keyboard focus
- After Select all rerenders the editor, keyboard focus moves to the now-enabled Clear selection control; after clearing, focus returns to Select all. This prevents bulk toolbar actions from dropping keyboard users back to the document body.
- Added a focused editor regression assertion. Test added; not executed in this remote GitHub editing session.

- Fixed the focused Native Twitch test runner to import test modules using the same top-level module layout as `unittest discover -s tests`, avoiding false failures caused by treating the tests directory as an importable package.
### Native Actions bulk-operation focus recovery
- After a bulk edit clears the selection and rerenders the editor, keyboard focus returns to Select all when rows remain. If the operation removed the final row, focus moves to the corresponding trigger/sub-action list instead of being lost.
- Added a focused editor regression assertion. Test added; not executed in this remote GitHub editing session.

- Hardened the focused Twitch test runner again: it now imports top-level test modules directly and builds suites from test classes/methods, avoiding `unittest.loadTestsFromName` package resolution in the container.

- Reworked the focused Twitch test runner to load the three test modules directly from their file paths, bypassing Python package-name resolution entirely; module objects are cached for the selected test targets.

- Fixed the focused Twitch runner's project-module resolution by adding the repository root to `sys.path` before loading test files. Runner loading had reached the test files but could not import application modules such as `twitch_user_oauth`; tests have not yet been executed.

- Fixed seven malformed multi-line `patch()` continuations in the focused Twitch runtime test module; runner can now proceed past Python parsing.
- Tightened the Twitch connection test runner to exercise connection/lifecycle cases rather than the entire 166-test adapter contract class; refreshed three stale assertions for adapter fencing and expanded allowlisted diagnostics.
- Fixed Native Twitch lifecycle reporter retention across failed shutdown retries and made the focused test runner print concise failure/error names instead of full tracebacks.

- Tightened the focused Native Twitch connection runner to standalone lifecycle/diagnostics cases and refreshed test fixtures for explicit normalized-event identity fields and numeric Twitch user IDs. Updated adapter worker-stop mocks and lifecycle expectations. Tests not yet executed in this remote editing session.

### Automated test report repair follow-up
- Repaired the syntax blockers found by the interrupted 2026-12-28 report: Native Twitch dashboard validation, malformed Core action-definition fixtures, the action execution cancellation test boundary, and the quoted Commands/Redeems UI contract assertion. Removed a stray top-level test fragment that would fail while importing the action execution test module.
- The uploaded run ended before unittest's traceback/final summary section. Its 790 reported FAIL/ERROR markers therefore do not include actionable exception details for the remaining runtime regressions. Re-run the suite against the updated `develop` branch to produce a complete diagnostic before changing unrelated behavior.
- Verification: source edits only; tests not executed in this remote GitHub editing session.

- Corrected focused Native Twitch tests to account for optional subscription reconciliation after required chat, establish a ready restarted EventSub session, and use numeric broadcaster IDs plus an active adapter at the runtime callback trust boundary. Tests not yet executed in remote editing session.

- Refined focused Twitch tests for the full optional EventSub reconciliation sequence, restart readiness, numeric broadcaster identity, active-adapter callback fencing, and bounded queue admission fixtures. Tests not run in the remote GitHub editing session.

- Completed another focused-test fixture pass: the EventSub required-chat test now isolates the first mandatory reconciliation from optional families, restart fixtures publish a ready session, and runtime follow fixtures carry the verified broadcaster identity through the normalized-event mapper. Full diagnostic artifacts from the prior run were reviewed; their reported Python syntax locations are already corrected in the current branch snapshot, while the JavaScript parser finding was tied to the earlier captured revision. Current focused suite still requires execution after these changes.

### Test fixture syntax correction
- Corrected the Native Actions definition test matrix so `array-flatten` is represented as its own action fixture rather than a stray dictionary value on `array-reverse`. This restores Python compilation for the test module without changing runtime behavior.


### Remove Streamer.bot as a setup prerequisite
- Setup no longer blocks completion or go-live readiness on an external Streamer.bot WebSocket. The setup checklist now presents Native Twitch runtime connectivity as optional until the creator configures live Twitch use.
- Removed the remaining five Streamer.bot TCP probes from webapp setup/preflight call sites; legacy status payloads are explicitly inactive. Native Actions, triggers, commands and redeems remain in scope and untouched.
- Tests not executed in this remote GitHub editing session.
- Updated six Native Twitch follow-event fixtures to include the full validated follower and broadcaster profile plus RFC3339 follow timestamp; runtime validation remains strict. Focused runner must be rerun locally; tests not executed in this remote editing session.


### Replace legacy integration capability contracts with first-party capabilities
- Replaced the external `streamerbot-connection` capability with `native-twitch-connection`, backed by the application's runtime state rather than external discovery. Twitch chat, event reactions and proactive messages now depend on the native Twitch capability.
- Replaced `streamerbot-actions` with `native-actions`, describing the first-party Actions/Triggers/Sub-Actions engine. OBS event capability is now described as a direct optional OBS WebSocket integration.
- Updated capability evidence and regression tests to assert that built-in capability IDs contain no external Streamer.bot capability. Native Actions remain represented as a first-party capability.
- Tests added/updated but not executed in this remote GitHub editing session.


## 2026-12-29 — Remove retired external action API and repair native profile reconciliation status
- Deleted the obsolete external action execution endpoint and retired Streamer.bot capability endpoints. The supported native Action execution API remains intact.
- Reclassified action allowlist/cooldown settings as native Action safety controls and moved event settings ownership to Native Twitch.
- Removed the dead capability-refresh call from command/redeem profile mutation handling; it now reports live native-session availability and defers disconnected-session changes to the next native Twitch connection.
- Removed the Streamer.bot command-name fallback from new command profile creation: Twitch broadcaster identity is required before a provider-scoped command can be created.
- Focused tests were not executed; edits were made through the remote GitHub connector.

- Follow-up cleanup removed the stale remote-action allowlist UI and dead capability-refresh helpers from the dashboard, reclassified permission payloads as `native_actions`, and updated web regressions to require the retired external action endpoint to return 404. Native Actions workbench and `/api/v1/actions/native/execute` remain supported. Tests were updated but not executed.

- Removed the disabled external Streamer.bot guarded-action and capability-discovery panels from the dashboard, renamed the event-settings workspace to Native Twitch, and updated Commands & Redeems migration copy/provider inference so legacy Streamer.bot identities are treated only as unscoped legacy data. The Native Actions workbench is retained.

- Removed the retired external-provider setup navigation: the setup checklist now validates the native Twitch connection step, directs Twitch/OBS/events to the Stream workspace, and no longer expects a Streamer.bot setup step. Dashboard setup validation and setup API step identities were aligned.

- Replaced the old disabled-screen regression with acceptance checks that the external capability/guarded-action panels and their backend endpoints are absent while the native Action execution route remains. Tests were updated but not executed.


## 2026-12-29 — Remove external provider runtime and diagnostics modules
- Deleted the obsolete Streamer.bot WebSocket transport, protocol, provider adapter, action/request policies, external data/diagnostics helpers, and the drop-in command client.
- Removed their dedicated transport, protocol, fixture-replay, diagnostics and command-client test suites plus the synthetic external-provider fixtures/simulator and legacy event-support guide. Native Twitch EventSub and Native Actions remain the supported implementations.
- Removed inactive external-provider status from dashboard activity and health responses; setup preflight, capability-manifest inputs and diagnostics no longer accept or report an external Streamer.bot connection. Native provider health and capability summaries remain.
- Renamed runtime lifecycle timestamp fields to native Twitch, removed old provider arguments from setup/capability/diagnostic builders, and updated focused tests for the new native-only contracts.
- Tests were updated but not executed; repository edits were made remotely through GitHub.

- Documentation and regression cleanup: rewrote the installation, workspace, Twitch setup, safety and troubleshooting guidance in `README.md` for native Twitch-only operation; marked older Streamer.bot entries in `docs/V2.0_FEATURE_STATUS.md` as historical and corrected its current integration-removal status. Removed the final test dependency on the deleted `streamerbot-command.py` bridge and updated old command labels/health expectations. Remaining Streamer.bot-named paths are limited to a historical reference audit and a retired desktop-entrypoint notice; neither is imported by the active runtime.

**P0 implementation status (2026-12-29):** the six implementation/removal items above are complete on `develop`. The final search/regression/build/clean-install acceptance item remains open until the focused tests and deployment checks are actually run. Historical reference material and the retired `streamerbot_ai.py` notice are non-executable; no active Streamer.bot transport, client, API or setup path remains.


### Retry transient Twitch OAuth and EventSub timeouts
- Corrected the native Twitch bot-token refresh path to classify HTTP 408 (Request Timeout) and 425 (Too Early) as transient, retryable failures, matching the existing authorization-code exchange and revocation behavior. Previously these responses were surfaced as permanent authorization errors even though the saved rotating refresh grant remained valid.
- Applied the same classification to EventSub subscription creation and subscription inventory reads. This lets lifecycle/reconciliation retry transient upstream responses rather than treating them as permanent failures.
- Added focused regression cases for both status codes across OAuth refresh, EventSub subscription creation, and EventSub inventory reads. Tests were added but not executed in this remote GitHub editing session.

### Preserve ambiguous Twitch chat delivery outcomes
- Native chat POST responses with HTTP 408 or 425 now produce an `unknown` delivery result instead of a permanent failure. Once a send has begun, neither response is treated as proof that Twitch did not accept the message; automatic retries could otherwise create duplicate chat messages.
- Added regression coverage asserting the sender makes only one request and reports unknown for both statuses. Tests were added but not executed in this remote GitHub editing session.

### Twitch OAuth token-validation resilience
- The Twitch `/validate` call now distinguishes transient HTTP 408, 425, 429 and 5xx responses from permanent authorization rejection. This applies to both initial authorization-code exchange and post-refresh token validation.
- When validation fails after Twitch has rotated a refresh token, the client deliberately clears the unvalidated replacement and refuses to reuse the stale previous refresh grant. This is safer than silently persisting an unverified identity or retrying an invalidated grant.
- Added regression coverage for transient validation responses during initial connection and refresh rotation, including response cleanup and stale-token invalidation. Tests added, not executed.

### Native Twitch moderation timeout classification
- Moderation mutations now classify HTTP 408 and 425 like server-side ambiguous outcomes: bans, unbans, shoutouts, chat moderation/deletion/clear, pinned-message changes, AutoMod decisions/settings and related changes report `unknown` rather than inviting unsafe automatic retries.
- Read-only pinned-message lookup classifies 408/425 as retryable alongside 429/5xx because repeating a read cannot duplicate a moderation action.
- Added regression coverage for ban/unban, shoutout, pinned-message read and pin/update/unpin paths, including response cleanup. Tests added but not executed.

### Native Twitch Helix timeout classification
- Extended HTTP 408/425 handling across Helix lookups and mutations. Read-only lookups now report transient API unavailability; reward, redemption, prediction, poll, stream-marker/clip and channel-setting mutations preserve ambiguous-outcome semantics and never invite a potentially duplicating retry.
- Added regression coverage for charity lookup transient handling and custom-reward creation ambiguity. Tests added but not executed.

### Native Twitch application-token outage propagation
- Application-token acquisition now distinguishes permanent credential rejection from transient HTTP 408/425/429/5xx and network failures via `TwitchTokenTransientError`.
- Helix translates transient app-token failures into `TwitchHelixTransientError` across its lookup entry points, allowing callers and scheduled work to retry temporary Twitch OAuth outages instead of surfacing them as permanent configuration/authentication faults. Permanent credential errors remain distinct and sanitized.
- Added token-provider status/network regression tests and a Helix propagation test. Tests added but not executed.

### Moderator OAuth transient-failure propagation
- Corrected the moderation transport's pre-dispatch token acquisition path: `TwitchUserOAuthTransientError` is no longer swallowed and reported as a permanent authorization failure. All 17 moderation operation paths now classify a transient moderator OAuth refresh outage as `retryable_failure` before making a Helix request.
- The distinction is important for side-effect safety: because the token failure happens before the moderation HTTP request begins, the action can be retried without risking duplicate bans, announcements, shoutouts, pins, or other moderation changes.
- Added a focused regression test proving timeout dispatch is not attempted and the result remains retryable when OAuth refresh is temporarily unavailable. Test added, not executed.

### Complete remaining Helix mutation timeout classification
- Closed four remaining HTTP classification gaps in clip creation, stream-marker creation, channel category updates and branded-content updates. HTTP 408 and 425 now report ambiguous mutation outcomes, matching existing 429/5xx safety handling. These operations are never automatically repeated after dispatch because Twitch may have applied the change.
- Added a focused matrix regression test covering both statuses across all four mutations, asserting one request and response cleanup. Test added, not executed.

### Complete remaining provider-adapter Helix read timeout handling
- Native adapter subscriber, follower and Channel Points redemption read paths now classify HTTP 408/425 alongside 5xx as temporary upstream unavailability. This closes the remaining bare-5xx branches found in the Twitch modules; mutations continue to use their separate ambiguous-outcome handling.
- Added regression coverage for paginated follower and subscriber reads, verifying temporary classification and response cleanup. Tests added, not executed.

### Broadcaster OAuth transient-failure propagation
- The native provider adapter no longer converts a transient broadcaster OAuth refresh outage into a permanent `PermissionError`. `_broadcaster_access_token` now exposes a sanitized connection-level transient failure while keeping invalid/disconnected grants as permission failures.
- This shared token path protects subscriber/follower reads, reward discovery and management, redemption lookup/reconciliation and redemption updates. Token acquisition happens before the Helix request, so retrying the transient failure cannot duplicate a mutation.
- Added regression coverage confirming a temporary OAuth refresh failure sends no Helix request and is not misclassified as missing permission. Test added, not executed.

### Bounded Twitch OAuth token-lock contention
- All user-token operations now bound refresh-lock acquisition by the same HTTP timeout budget, including the default `get_valid_access_token()` path and explicit timeout calls. Previously only timeout-provider callers had bounded lock waits, so a stalled concurrent refresh/revoke could leave other runtime workers waiting indefinitely.
- Lock contention now raises the existing sanitized `TwitchUserOAuthTransientError`, preserving safe retry semantics before any Helix request is sent.
- Added regression coverage for explicit-timeout lock contention. Test added, not executed.

- Follow-up: OAuth revocation now uses the same bounded lock guard as refresh, so disconnect/revoke cannot wait indefinitely behind a stalled token operation. Lock contention is a sanitized transient failure and leaves local credentials untouched; regression test added (not executed).

### Required chat revocation recovery-state resolution
- Fixed a stale EventSub health/audit state: successful required chat subscription reconciliation now marks the matching durable `family=required` revocation record resolved, with a resolution timestamp. Previously optional subscription recovery cleared its matching revocation but required chat recovery left the revocation permanently active in diagnostics after the required contract had been positively restored.
- Resolution is published only after the reconciler confirms the exact required contract and the active session/claim still owns the recovery. Added a regression test covering durable diagnostic state. Test added, not executed.

### EventSub reconnect revocation audit recovery
- Fixed fresh-session reconciliation discarding the entire subscription-revocation history. Revocations are durable audit records, not session-scoped retry state, so reconnect now retains them.
- When the new session positively confirms required chat or an optional event contract, the matching prior revocation is marked resolved with a timestamp. Unrestored contracts remain active; unrelated revocations remain untouched. Existing in-session recovery behavior is preserved.
- Added a reconnect regression test that reconciles both required chat and a revoked optional follow contract, then verifies both audit records survive and are resolved. Test added, not executed.

- Reconnect-time optional revocation resolutions are persisted immediately, so a process restart after subscription restoration does not resurrect stale active warnings.

### EventSub handoff diagnostics after fresh-session recovery
- Fixed stale handoff diagnostics: after a failed reconnect handoff, the worker falls back to Twitch's fresh EventSub endpoint and completes full subscription reconciliation. Once that fresh session is confirmed connected, `last_handoff_error` is now cleared. The cumulative `handoff_failure_count` remains intact as historical reliability telemetry.
- Added regression assertions to the existing failed-handoff/fresh-session recovery test. Test added, not executed.

### EventSub clean-close reconnect backoff recovery
- Fixed reconnect backoff reset for sessions that remain healthy for at least 30 seconds and then close cleanly. Previously the stability reset happened only in exception handlers, so a normal peer close could carry an unnecessarily elevated retry delay into the next connection attempt.
- Applied to both fresh EventSub sessions and successful reconnect handoffs. Short-lived/flapping sessions still retain exponential backoff; only a stable session earns the reset.
- Added a focused worker-loop regression test for a stable session that returns normally before the next connection attempt. Test added, not executed.

### EventSub short clean-close retry throttling
- Follow-up to stable-session backoff: clean peer closes under the 30-second stability threshold now use the same bounded exponential reconnect backoff as transport failures. Previously the worker reset backoff for stable clean closes but immediately retried short clean closes, allowing a server-side close loop to spin without any exception.
- Both fresh sessions and successful reconnect-handoff sessions now pause and increase backoff after short normal returns; sessions lasting at least 30 seconds reset backoff. Added a focused worker-loop regression test for the short clean-close case. Test added, not executed.

### Required EventSub recovery failure persistence
- Fixed a durability gap in required chat subscription recovery: failed reconciliation attempts were appended to the in-memory recovery history and retry schedule but were not persisted, unlike successful attempts and optional-contract failures. The dashboard could therefore lose the most recent required-chat recovery failure after a process restart.
- Failed required recovery now persists its updated retry state and audit record after releasing the lifecycle status lock. Shutdown/stale-claim paths remain non-publishing. Extended the mismatched-confirmation regression test to assert persistence. Test added/updated, not executed.

### Required chat authorization-block recovery durability
- Closed the remaining required-chat recovery audit gap: a terminal broadcaster/bot authorization failure previously changed the retry state to `blocked` and raised the worker-level auth error, but did not append or persist a `blocked` recovery-history record. This made operator attention state disappear from recovery history after restart.
- Owned, non-shutdown authorization failures now append a bounded blocked record and persist it before propagating the auth error. Stale claims and shutdown races remain non-publishing. Added regression coverage for the blocked record and persistence call. Test added, not executed.

### EventSub revocation clock callback isolation
- Removed the last injected-clock callback from the EventSub lifecycle critical section. Beta-maintenance revocations now sample and validate the retry clock before acquiring `_status_lock`, then recheck active-session ownership before publishing the revocation and retry deadline.
- If the injected clock fails or returns an invalid value, the revocation is still recorded and persisted; only automatic retry scheduling is skipped, leaving the operator-visible degraded state intact. This prevents a host clock callback from blocking/re-entering the lifecycle lock or causing a valid Twitch revocation notification to be dropped.
- Extended regression coverage to assert the callback runs outside the lock and that clock failure does not suppress the revocation record. Tests added/updated, not executed.

### Optional EventSub reconciliation callback isolation
- Fixed the same lifecycle-lock callback/persistence hazard in optional subscription reconciliation. Its injected monotonic clock and wall-clock timestamp are now sampled before taking `_status_lock`; revocation audit persistence runs once after releasing the lock rather than from inside the per-event loop.
- If the monotonic clock fails, positively confirmed subscription results are still published and enabled contracts are cleared normally; only new automatic retry deadlines are omitted until a valid clock sample is available. Resolved revocations remain durably recorded even when the clock is unavailable.
- Added regression coverage for clock execution outside the lock, one-time out-of-lock persistence, and successful reconciliation despite clock failure. Tests added, not executed.

### Remove stale Streamer.bot UI wording and correct native command identities
- Replaced remaining active dashboard messages that attributed stream state, OBS reconciliation timing, runtime connection logs, or membership groups to Streamer.bot with native Twitch/application-owned wording.
- Fixed a Commands & Redeems identity mismatch: discovered native Twitch chat commands were still assigned `streamerbot:command-name:` IDs by the browser. The backend correctly treats those IDs as legacy/unscoped, which prevented discovered commands from resolving to account-scoped profiles. Discovered commands now use the same `twitch:<broadcaster-id>:command:<slug>` identity as the native command creation workflow; without a connected broadcaster they remain explicitly legacy/unscoped and cannot be enabled.
- Added a dashboard contract regression test for the native account-scoped identity. Test added, not executed.

- Follow-up P0 deployment audit: removed the three retired Streamer.bot WebSocket variables and their VM/password guidance from `.env.example`. Added a regression test covering the environment template as well as the existing Compose contract. Test added, not executed.

### Native Twitch OAuth callback single-use across workers
- Hardened `TwitchOAuthTransactionStore.consume()` for multi-worker web deployments. Its previous `threading.Lock` protected only one Python process, so two workers could both read a valid state/PKCE transaction before either unlinked it and both exchange the same callback code.
- After validating the state and browser-session binding, a callback now atomically renames the transaction into a private, per-claim path. Only one worker can win the rename; claimed files are removed after consumption, and abandoned claims from crashed workers are pruned after 15 minutes. Wrong-session callbacks still cannot claim another browser's transaction.
- Added a synchronized two-worker regression test that forces both consumers to read the same transaction before either attempts the atomic claim. Test added, not executed.

### Cross-worker Twitch token rotation serialization
- Fixed a multi-worker race in the native Twitch OAuth token lifecycle. The previous refresh/revoke guard used only a process-local `threading.Lock`; separate web workers could concurrently submit the same rotating refresh token to Twitch, invalidating one another's token pair, or race revocation against refresh.
- The guard now also acquires a bounded OS file lock adjacent to the token store. The lock file is opened without following symlinks where supported, verified as a regular file, and kept private (`0600`). Lock wait is bounded by the caller's existing OAuth HTTP timeout budget; contention returns the existing retryable busy error. Authorization exchange, refresh, and revoke share this guard.
- Added regression coverage using two independent client instances sharing one token directory, including lock permissions. Test added, not executed. This uses POSIX `flock`, matching the Linux Docker deployment target.

- Follow-up race closure: authorization-code exchange was still taking only the process-local lock even after refresh and revocation moved to the shared file guard. Updated `exchange_code()` to use the exact same cross-worker guard and added a regression test that holds the shared lock through a second client instance, proving the exchange cannot reach Twitch until the other worker releases it. Test added, not executed.

### Crash-durable native Twitch OAuth storage
- Hardened the shared atomic JSON writer used for OAuth state/PKCE transactions and rotating bot/broadcaster token records. It already flushed the temporary file before atomic replacement; it now also flushes the containing directory so the rename itself is durable across host crashes on filesystems that support directory `fsync`.
- The temporary inode is created with `0600` permissions and retains those permissions through rename. Removed the unnecessary path-based chmod after replacement, avoiding a second lookup that could follow a swapped directory entry. Filesystems that reject directory `fsync` retain atomic replacement behavior without turning a successful token rotation into a false failure.
- Added regression coverage asserting both file and directory flushes and final private permissions. Test added, not executed.

### EventSub revocation audit persistence outside lifecycle lock
- Moved revocation-history persistence out of `_status_lock` in the active EventSub frame handler. Previously, a filesystem write could hold the lifecycle lock during authorization loss or optional subscription revocation, delaying keepalive processing, session handoff, and shutdown. The handler now publishes the bounded audit record and subscription health atomically under the lock, then persists once after releasing it.
- Samples the audit timestamp before acquiring the lifecycle lock. Existing session-generation fencing and the atomic authorization-revoked stop transition are preserved.
- Added regression coverage asserting the persistence callback runs exactly once and observes the lifecycle lock as unowned. Test added, not executed.

### Required EventSub recovery audit persistence outside lifecycle lock
- Followed the revocation lock audit through fresh-session reconciliation and found a second path that resolved durable `channel.chat.message` revocation records while holding `_status_lock`, then synchronously wrote the connection-history file. Moved timestamp sampling before the lock and persist only when a previously unresolved required revocation actually transitions to resolved, after the lock is released.
- Added a fresh-session regression test that verifies the persistence callback runs once outside the lifecycle lock and the audit record receives its resolution timestamp. Test added, not executed.

### EventSub connection-history writes no longer block status publication
- Removed synchronous history-file writes from `_set_state()`'s `_status_lock` critical section. State and bounded transition history are still published atomically; the persistence method takes its own consistent snapshot after lifecycle locks are released.
- `_retry_pending_connection_history()` now claims one retry under `_status_lock`, performs disk I/O without holding that lock, and clears the in-progress claim in `finally`. This preserves single-writer retry behavior while allowing status, keepalive, and session lifecycle work to proceed during slow storage.
- Added regression tests verifying state-transition and retry persistence callbacks observe the status lock as unowned. Existing concurrent retry test remains relevant. Tests added, not executed.

### Remaining EventSub recovery writes moved outside lifecycle locks
- Continued the persistence audit and found three recovery paths that still called the history writer while `_status_lock` was held: required-chat recovery success, optional-family authorization failure, and optional-family recovery success. Removed the nested writes; each path now commits its bounded in-memory audit/health transition under the lock and persists once after release.
- Required and optional recovery timestamps are sampled before taking the status lock, avoiding wall-clock calls inside lifecycle critical sections. The optional auth-failure path retains one post-lock persistence attempt; optional success uses the existing single post-publication write.
- Added regression tests asserting persistence observes the status lock as unowned for required recovery success and optional recovery success, including revocation resolution timestamps. Tests added, not executed.

### EventSub history writer now performs disk I/O without the status lock
- The previous follow-up only moved callers outside `_status_lock`; inspection showed `_persist_connection_history()` immediately reacquired that lock and held it across directory creation, temporary-file writes, `fsync`, atomic rename, and directory `fsync`. Refactored the writer to serialize writers with `_history_persistence_lock`, take and encode a consistent snapshot during a short `_status_lock` section, then release the status lock before all filesystem I/O. Storage health/backoff publication reacquires the status lock only after I/O completes.
- Preserves atomic replacement, private permissions, directory durability, bounded retry backoff, and writer ordering. Added a regression test instrumenting both file and directory `fsync` calls and asserting the status lock is unowned at each call.
- Also completed the remaining required/optional recovery-path changes: timestamps are sampled before lifecycle locks and persistence is invoked once after publication. Tests added, not executed.

### EventSub notification history snapshots are consistent without blocking admission
- The durable history writer now takes notification-owned state under `_notification_lock`, then lifecycle-owned state under `_status_lock`, matching the established notification → status lock order. JSON encoding remains inside that short snapshot section so nested mutable recovery records cannot change mid-serialization; all filesystem I/O remains outside both locks.
- Refactored notification admission so duplicate, callback-error, explicit-backpressure, and successful delivery outcomes release `_notification_lock` before requesting persistence. This prevents a slow disk write from blocking the EventSub reader's next notification while preserving the generation fence and exactly-once terminal dedupe behavior.
- Expanded regression coverage: snapshot serialization must own both locks, while both file and directory `fsync` must own neither. Tests added, not executed.

### EventSub durable notification recovery regression coverage refreshed
- Added a restart-recovery test for explicitly backpressured notifications: the first client persists the pending delivery, the next client restores it and retries successfully in FIFO order, and a third client suppresses a provider redelivery using the durable fingerprint.
- Updated older persistence assertions to the current history schema version 9. These assertions had lagged behind the revocation-audit schema migration and would otherwise fail despite correct current output.
- Tests added/updated, not executed.

### EventSub pending-delivery retries now checkpoint each terminal result
- Refactored pending notification retries to release `_notification_lock` between terminal outcomes and durable history writes. Each successful or ambiguous callback result is now checkpointed before the next queued callback begins, rather than persisting only once after the whole batch. This narrows the restart replay window and prevents a later slow/failing callback from leaving earlier completed deliveries uncheckpointed.
- The retry-active guard remains held across the batch, preserving FIFO ordering and preventing concurrent retry workers. Session ownership is rechecked before each callback. Explicit backpressure leaves the oldest delivery pending and stops the batch.
- Preserved partial-state durability if internal deduplication/accounting raises after a pending entry has been removed. Added regression coverage asserting each terminal result is persisted before the next callback; existing partial-mutation regression remains applicable. Tests added, not executed.

### EventSub unsupported-event diagnostics now respect session ownership
- Unknown/forward-compatible EventSub notification types were counted without checking the socket's expected session generation. A delayed frame from a retired socket could therefore pollute the active session's unsupported-event diagnostics after reconnect.
- Added the same notification → status lock ownership fence used by supported notifications before updating unsupported counters/type metadata. Direct internal calls without a session token remain compatible; socket-reader calls must match the current generation and must not be stopping.
- Added regression tests proving stale-session unknown events are ignored while current-session unknown events remain counted. Tests added, not executed.

### EventSub socket ownership is bound to the generation that welcomed it
- Found a handoff race: `_serve()` previously read the mutable current session ID/generation when it started. If ownership changed after welcome/reconciliation but before the call, an old socket could accidentally adopt the replacement session's generation and continue reading/scheduling against the new registries.
- The production lifecycle now passes the exact session ID and generation returned by that socket's welcome/reconciliation path. `_serve()` rejects the socket immediately if that generation is no longer active. It also rechecks session ownership after recovery callbacks before publishing scheduler metrics, and the post-reconciliation handoff error clear is generation-fenced.
- Kept the private helper's no-argument fallback for existing direct internal/test callers; production always supplies explicit ownership. Added a regression test that presents a retired socket with an already-replaced generation and verifies no read begins. Tests added, not executed.

### Reconnect-URL handoffs now use the same exact-generation socket fence
- Follow-up audit found the normal fresh-session path passed the reconciled session ID/generation into `_serve()`, but the Twitch-provided reconnect-URL handoff path still called `_serve(candidate)` without ownership. That left a gap where a handoff socket could infer mutable current-session state rather than prove it was the socket that had just been reconciled.
- Reconnect handoffs now validate ownership after retirement/state publication, fence handoff-error clearing, sample session start, recheck ownership, and pass the exact new session ID/generation into `_serve()`. Updated the successful-handoff test to assert both initial and replacement socket serving carry their matching reconciled generation.
- Tests updated, not executed.

### EventSub recovery schedulers are now bound to the serving socket generation
- Found a race after the existing `_serve()` loop ownership check: a retired reader could be preempted, a replacement session could publish, and then the old reader could enter a recovery method that independently captured the *new* current session. That could let old-socket work reconcile subscriptions against the replacement session.
- Required-chat and optional-subscription recovery methods now accept the requesting socket's expected session ID/generation and reject mismatches before reading retry registries or invoking provider clients. `_serve()` passes its immutable ownership tokens on every recovery path. Direct internal calls remain compatible when no expected token is supplied.
- Added regression coverage proving a retired generation cannot trigger either required-chat or optional-subscription reconciliation and does not consume the pending required-chat retry. Tests added, not executed.

### EventSub status observer notifications are fenced after durable writes
- `_set_state()` correctly published transitions under the lifecycle lock and wrote history outside it, but a slow history write allowed a reconnect to replace the session before the old transition called `on_status`. The retired worker could then publish a stale `connected`/`subscribing` status into runtime/UI observers after the replacement had taken ownership.
- Session-scoped state transitions now revalidate the exact expected session ID/generation and readiness after persistence and before invoking observers. A superseded transition remains in bounded history but returns `False` and does not notify observers. Non-session lifecycle transitions retain existing behavior.
- Added a regression test that replaces the session during the persistence hook and verifies the stale observer callback is suppressed. Tests added, not executed.

### EventSub `subscribing` state is now owned by the initializing session
- Lifecycle audit found `_subscribe()` published `subscribing` through an unscoped `_set_state()` call immediately after incrementing the session generation. If an older initialization resumed after a replacement, it could publish stale subscription progress and notify observers even though later reconciliation calls were correctly generation-fenced.
- `_set_state()` now supports an explicit `allow_unready_session` mode for the one legitimate pre-readiness transition. `_subscribe()` supplies its exact session ID/generation when publishing `subscribing`; ownership is rechecked after persistence before observers are called. All other session-scoped transitions still require a ready session.
- Added regression coverage for replacement during persistence while the session is still initializing. Tests added, not executed.

### Required-chat confirmation no longer publishes an unscoped EventSub state
- Continued the `_subscribe()` lifecycle audit and found a second `subscribing` transition after required chat confirmation that still called `_set_state()` without the initializing session's ID/generation. It could notify observers after a newer session had already taken ownership.
- Both `subscribing` transitions now use the same explicit session fence with `allow_unready_session=True`. Also replaced the remaining stop-only early exits inside the subscription sequence with exact `_session_matches()` checks, so a replaced generation exits before starting another optional subscription family.
- Existing EventSub session-state and stale-generation tests cover the underlying ownership contract; changes are committed but not executed here.

### All optional EventSub initialization checkpoints now reject replaced generations
- The previous pass fenced the required chat, chat-notification, stream, follow and raid stages, but the broadcaster event families still contained 24 stop-only checks. Those checks detected shutdown but not a reconnect that replaced the session while the provider remained running.
- Replaced all 24 checks in `_subscribe()` with exact `_session_matches(session_id, session_generation)` checks. This covers the remaining broadcaster subscription families (rewards, channel subscriptions, moderation, cheers, hype train, polls, predictions, goals, charity, markers, channel updates, VIP/shield and chat moderation/clear/AutoMod contracts) and prevents the retired initializer from starting another family.
- Added a regression test where the generation changes during chat-notification reconciliation and asserts the initializer stops before starting stream-lifecycle subscriptions. Test added, not executed.

### In-flight optional EventSub responses are discarded after session replacement
- `_subscribe_optional()` previously fenced only before entering a family and at final status publication. A Twitch API reconciliation request could remain in flight while a reconnect replaced the session; when it returned `missing`, the retired worker could submit a second retry request before reaching the final publication fence. Legacy callback-based optional handlers had the same stale-result window.
- Added a single session-ownership predicate covering shutdown, expected generation and expected session ID. It is checked before every provider attempt, immediately after each provider response (before parsing or retrying), after legacy callbacks, and again before family status/retry state publication. Stale results are discarded without touching the replacement session's state.
- Added regression coverage where the first provider response replaces the session and reports `missing`; the retired worker must make exactly one provider call and publish no optional status. Test added, not executed.

### EventSub recovery publication and authorization errors are fenced by both session identifiers
- Closed a missed identity check in `_subscribe_optional()`'s registry merge: it already checked generation but not session ID while holding the status lock. A stale call with a reused/malformed generation token could otherwise mutate the active family's contract registry before the later `session_owned()` check. The merge now requires both expected session ID and generation.
- Closed a late-auth propagation window in optional recovery. The authorization-failure path updated the old session's retry/health diagnostics and persisted history, then unconditionally re-raised. If persistence overlapped a reconnect, that retired auth exception could escape into the replacement worker loop. It now rechecks session ID/generation after persistence and returns quietly when superseded.
- Added regression tests for stale session-ID registry merge and session replacement during auth-failure persistence. Tests added, not executed.

### Required-chat authorization failures are fenced after diagnostic persistence
- The required-chat retry path already checked session ID/generation and its opaque retry claim before publishing a terminal authorization failure. However, after persisting the blocked state it unconditionally re-raised the auth exception. A reconnect during the history write could therefore let a retired required-chat retry terminate the replacement worker, unlike the already-fixed optional-family path.
- It now rechecks the exact session ID/generation after persistence and returns quietly if ownership changed; current-session authorization failures still propagate as before. Added a regression test that swaps the session inside the persistence hook and verifies the retired auth failure does not escape. Test added, not executed.

### Authorization failures now retain and revalidate their original retry claims through persistence
- Follow-up to the late-auth audit found that session ID/generation alone was insufficient: a manual retry can replace a retry claim while remaining in the same EventSub session. A late authorization failure must not terminate the worker if the operation that produced it no longer owns its claim.
- Required-chat auth propagation now verifies its opaque claim token after durable history persistence, in addition to session identity. Optional-family auth handling now deliberately retains each blocked claim through persistence, then revalidates that at least one original claim is still owned before releasing those tokens and propagating the active-session authorization error. This avoids both stale exception propagation and accidentally suppressing legitimate active-session auth failures.
- Added regression tests for required and optional retry claims replaced during persistence without changing the session. Tests added, not executed.

### Optional EventSub family publication revalidates session identity after response validation
- The provider response was checked against session ownership immediately after the network call, but `_subscribe_optional()` then performed strict outcome/record validation before writing the family result into the caller's result map. That validation is intentionally defensive and can take time; if ownership changed during it, the old family could still return a stale success result to its caller.
- Added exact session ID + generation + shutdown validation before each contract and a final `session_owned()` fence immediately before publishing the family result. The earlier post-provider fence remains in place so stale responses are still discarded before parsing/retry.
- Added a regression test that changes the active session identity during outcome validation and asserts the old family result is never published. Test added, not executed.

### OAuth response cleanup can no longer invalidate a completed token rotation
- The OAuth client closed each HTTP response in a `finally` block, but a cleanup exception could override a successfully consumed response body. This was especially dangerous for Twitch refresh-token rotation: Twitch may already have invalidated the old refresh token, while the client would classify the cleanup error as a transient transport failure and leave the stale pair on disk.
- Added `_close_response()` as best-effort cleanup and applied it consistently to authorization exchange, token validation, refresh and revocation. Body parsing/status failures retain their existing handling; cleanup-only failures no longer mask the primary outcome.
- Added a refresh regression test where both the rotation response and validation response raise during `close()` after their bodies are consumed. The newly rotated access/refresh pair must still be stored and returned. Test added, not executed.

### OAuth lock descriptor cleanup is best-effort
- The previous OAuth fix made HTTP response cleanup best-effort, but `_refresh_guard()` still called `os.close(lock_fd)` unguarded in its finalizer. A rare descriptor-close error could therefore override a successfully rotated/stored token pair (or mask the primary operation exception), despite the lock already being released. The lock-setup error path had the same unguarded cleanup.
- Both descriptor-close paths now suppress `OSError` while always releasing the in-process refresh lock. Added a focused regression test that performs a real descriptor close and then simulates a cleanup error; the guard must exit normally and release its thread lock. Test added, not executed.

### OAuth atomic-write directory descriptor cleanup is best-effort
- Continued the storage cleanup audit and found `_atomic_private_json()` had one remaining unguarded `os.close(directory_fd)` in its `finally` block. If the atomic rename and file fsync had succeeded but closing the parent-directory descriptor raised, callers would observe a failed token write even though the new credentials were already on disk. That mismatch is hazardous during refresh-token rotation and can trigger unnecessary retries.
- Directory descriptor close now suppresses `OSError` after the durable-write attempt, matching the best-effort cleanup policy already applied to response and refresh-lock descriptors. Added a regression test that closes the real descriptor, raises a simulated cleanup error, and verifies the private atomic file remains successfully written. Test added, not executed.

### OAuth private JSON reads preserve primary failures during descriptor cleanup
- Continued the storage failure-path audit and found `_read_private_json()` had an unguarded `os.close(fd)` when setup failed before ownership transferred to the file object. A descriptor-close error could mask the original `fdopen`/read setup failure, obscuring the actual storage problem and breaking consistent error classification.
- The remaining descriptor cleanup is now best-effort and suppresses `OSError`, preserving the primary validation/read failure. Added a focused regression test that makes `fdopen` fail and then makes descriptor cleanup raise after closing the real fd; the original `fdopen` error must remain visible. Test added, not executed.

### OAuth pending transaction capacity is coordinated across workers
- The transaction store used an instance-local thread lock for pruning, capacity checks and callback consumption. Single-use callback claims already used atomic rename, but concurrent web workers could each observe free capacity and create beyond the configured pending-attempt limit; a worker could also prune a transaction while another worker was consuming it.
- Added a private, symlink-resistant filesystem lock shared by transaction-store instances. Both create/capacity enforcement and consume now serialize across processes, with a bounded wait, regular-file validation, private permissions and best-effort descriptor cleanup. Atomic rename remains the single-use claim mechanism inside the critical section.
- Added a concurrency regression test using two independent store instances and 20 simultaneous creates; the shared cap must admit exactly 16 unique transactions and reject the other four. Test added, not executed.

- Extended the concurrency coverage to callback consumption: two independent transaction-store instances race to consume the same state and session binding. The shared store lock plus atomic claim must allow exactly one verifier to be returned and reject the other callback. Test added, not executed.

### Token-store writes persist the exact payload that was validated
- The token store validated a caller-owned dictionary and then serialized that same mutable object. The scope list and token fields could be changed by another thread after validation but before JSON serialization, allowing persisted credentials to differ from the validated record.
- `TwitchUserTokenStore.save()` now snapshots every field and copies the scopes list before validation. Only that private snapshot is passed to the atomic writer, so caller mutation cannot change the committed token pair or metadata. Added a regression test that mutates the original access token and scopes from the writer hook after validation and verifies the stored record remains the validated snapshot. Test added, not executed.

### OAuth token reads enforce the same credential bounds as writes
- `TwitchUserTokenStore.save()` rejected access/refresh tokens longer than 8192 characters, control characters, and scope lists above 64 entries, but `read()` did not enforce those same limits on existing persisted records. A malformed or manually modified token file could therefore be accepted at runtime even though the same data could never be saved through the store API.
- Read-time validation now matches the write contract for token length, control characters and scope-list cardinality, in addition to the existing identity, expiry and scope-format checks. Added regression coverage for oversized access/refresh tokens, newline/tab injection and 65 persisted scopes. Tests added, not executed.

### Direct OAuth token-store clears serialize with refresh and revocation across workers
- `TwitchUserTokenStore.clear()` previously used only its instance-local thread lock. Normal client refresh/revocation paths held the shared process lock, but a direct store clear from another worker could unlink credentials while a refresh was in flight; the refresh could then persist a replacement pair after the disconnect had apparently completed.
- Public `clear()` now acquires the same private cross-worker lock file used by `_refresh_guard()`. Client internals that already hold that lock use `_clear_locked()` to avoid recursive flock acquisition. Added a concurrency regression test proving a direct clear waits for the shared lock and removes the token only after the active operation releases it. Test added, not executed.

### Direct OAuth token writes serialize with refresh and disconnect across workers
- The previous cross-worker coordination covered direct `clear()` calls, but public `TwitchUserTokenStore.save()` still wrote using only its instance-local thread lock. A direct save from another worker could replace the rotating refresh-token pair during refresh/revocation or restore credentials after a disconnect.
- Public `save()` now acquires the same bounded shared filesystem lock as refresh and clear. OAuth client internals already holding that lock use `_save_locked()` to avoid nested lock acquisition. Added a concurrency regression test proving an independent direct save blocks until the shared lock is released, then persists normally. Test added, not executed.

### OAuth refresh lock descriptors are close-on-exec
- The shared token-store lock helper already opened its lock descriptor with `O_CLOEXEC`, but the client's refresh/revoke guard maintained a duplicate lock-opening path without that flag. If the process spawned a child while holding the refresh lock, the child could inherit the descriptor and keep the inter-process lock alive after the parent released it, causing other workers to report a false busy condition until the child exited.
- Added `O_CLOEXEC` to the refresh/revoke lock open flags and a focused regression test that captures the flags used by `_refresh_guard()`. Test added, not executed.

### Chat telemetry failures cannot override Twitch delivery outcomes
- Native chat delivery already treated metrics as best-effort for ordinary filesystem `OSError`s, but `_persist_delivery_metrics()` allowed other ordinary exceptions from serialization wrappers or platform/filesystem adapters to escape. Because this runs after the Twitch POST and acknowledgement, such an exception could hide a confirmed `sent` result and make upstream execution treat the delivery as failed, risking a duplicate retry.
- Metrics persistence now contains all ordinary `Exception` failures while preserving in-memory counters and the already-determined `DeliveryResult`. Process-control exceptions remain uncaught. Added a regression test that injects a `RuntimeError` after a confirmed send and verifies the result remains `sent` with one HTTP attempt. Test added, not executed.

### Outbound chat contract rejects unsafe message text before provider I/O
- The shared `OutboundMessage` contract bounded message length and rejected empty text, but unlike the other provider-neutral text fields it did not reject C0/DEL control characters or unpaired Unicode surrogate code points. Such values could reach HTTP JSON encoding and fail after the sender crossed its POST boundary, where the delivery result must conservatively be marked ambiguous even though the malformed payload should have been rejected locally.
- Added contract-level validation for control characters and invalid Unicode surrogates, ensuring all provider adapters receive safe outbound message text before any provider I/O. Added focused regression cases for NUL, newline, DEL and an unpaired surrogate. Test added, not executed.

### Twitch chat delivery metrics merge safely across backend workers
- Persisted delivery metrics previously used atomic replacement but only an instance-local thread lock. Multiple backend workers each held stale in-memory snapshots and could overwrite one another's increments, causing dashboard delivery totals to under-report real chat activity.
- Metrics updates now acquire a private, symlink-resistant inter-process lock, reload the latest committed aggregate while holding it, apply exactly one delivery delta, and atomically replace the file. In-memory counters remain available if telemetry storage or locking fails, and telemetry still cannot alter the delivery result. Added a 40-send concurrency regression test across four independent sender instances. Test added, not executed.

### Long-lived Twitch sender health reads cross-worker metric updates
- Cross-worker writes were merged safely, but `delivery_health()` returned only the instance's cached snapshot. A backend worker with a long-lived sender could therefore continue showing stale dashboard totals even while sibling workers successfully persisted new deliveries.
- `delivery_health()` now reloads the atomically replaced metrics file before returning its snapshot and updates its cache when the persisted aggregate is at least as recent as the local view. Added an assertion to the existing multi-instance concurrency test proving a sender created before the 40 concurrent sends sees the final aggregate without being reconstructed. Test added, not executed.

### Native Action queue preserves completed outcomes when cancellation races completion
- The queue previously let a cancellation flag override the runner's returned outcome, even when a running action had already committed an external side effect and then returned normally. A late cancel request could therefore report the job as `cancelled` despite the action having completed, misleading operators and recovery tooling about whether effects occurred.
- Cancellation before runner entry remains immediately terminal. After runner entry, cancellation is cooperative: a runner that observes it reports `cancelled`; a normal completed return remains `completed` even if `cancel()` raced with the final return. Added a regression test with a committed side effect and a synchronized late cancellation request. Test added, not executed.

### Remove the last retired Streamer.bot workspace tab identity
- The visible workspace was already labelled `Stream`, but its DOM id and the Commands/Redeems panel's accessibility reference still used `tab-streamerbot`. Renamed the tab identity to `tab-stream` without changing the native Twitch workspace route or persisted workspace migration aliases.
- Added a dashboard contract test requiring the native tab id/ARIA reference and rejecting the retired tab identity. Test added, not executed.


### Validate configured Twitch OAuth scope sets
- `TwitchUserTokenStore` and `TwitchUserOAuthClient` now reject malformed scope names, oversized individual scope strings, and authorization/required scope sets above the supported 64-entry storage bound at construction time. This prevents invalid configuration from generating malformed consent URLs or failing later during token persistence.
- Added constructor regressions for invalid characters, whitespace, overlong scopes and excessive scope counts. Tests have not been executed in this remote editing session.


### Bound persisted Twitch OAuth expiry timestamps
- Token-store reads and writes now reject non-positive expiry values and timestamps beyond the representable Unix-time range (year 9999). This keeps malformed or corrupted persisted metadata from being accepted as a valid token record and aligns the write/read contracts.
- Added regression coverage for zero, negative and out-of-range expiry values on both save and read paths. Tests have not been executed in this remote GitHub editing session.

### P1 EventSub transport setup cleanup
- `_connect()` now closes a newly created WebSocket if configuring its read timeout fails, preventing an unregistered transport from leaking before lifecycle ownership is published. Added a focused regression test; it has not been executed in this remote editing session.

### P0 External Streamer.bot integration regression coverage
- Audited the active dashboard HTML and replaced remaining external-product references in help text and preview descriptions with neutral wording; expanded the regression guard to cover `web/index.html`. Legacy browser-storage aliases and recovery-export schema identifiers remain solely for compatibility and are not network integrations. Test execution remains pending.

- Expanded the retired-integration guard from four hand-picked files to every top-level production Python module, shell script and YAML deployment file. The intentionally retired `streamerbot_ai.py` compatibility stub remains excluded; historical reference material is not runtime code. This makes new external integration references in active backend/deployment surfaces fail the focused regression test. Test execution remains pending.


### P1 Enforce Ad Break EventSub envelope identity
- Native Ad Break routing now requires the normalized account identity to match the broadcaster and the optional actor identity to match the requester. It rejects missing/mismatched requester actors and unexpected actors when Twitch omits requester identity.
- Added focused regression coverage for broadcaster-account and optional requester-actor consistency. Tests have not yet been executed.


### P1 Enforce Guest Star EventSub envelope identity
- Guest Star Action routing now requires the normalized account to match the broadcaster and validates actor identity against the event contract: guest for guest updates, host for session end, and no actor for session begin/settings updates.
- Added regression coverage for broadcaster-account and lifecycle actor consistency. Tests have not yet been executed.


### Enforce Poll, Prediction and Goal EventSub envelope identity
- Native Action routing now requires poll, prediction and goal events to carry the broadcaster as both channel and account identity, with no actor identity, matching Twitch's broadcaster-scoped lifecycle contracts.
- Added regression assertions for mismatched account and unexpected actor identities on poll and prediction events. Tests have not yet been executed in this remote editing session.


### Channel Update and Hype Train envelope identity
- Native Action routing now requires channel update and Hype Train events to match the broadcaster in both channel and account scope and rejects unexpected actor identities.
- Added regression coverage for account and actor mismatches on both event families. Tests have not yet been executed in this remote editing session.

### Reject malformed AutoMod held timestamps without crashing Action routing
- Native AutoMod context previously called `len()` before checking the `held_at` value type. A null, numeric or structured timestamp could therefore raise during Action context construction and interrupt delivery processing.
- Timestamp exposure now checks for a string before length and RFC3339 validation. Added regression cases for null, numeric, list and object values; tests have not been executed in this remote editing session.

### Enforce Moderator and VIP EventSub envelope identity
- Moderator and VIP membership Action routing now requires the EventSub account identity to match the broadcaster and rejects unexpected actor identities, in addition to the existing channel and user checks.
- Added regression coverage across moderator/VIP add and remove events for mismatched accounts and unexpected actors. Tests have not been executed in this remote editing session.

### Native Actions regex runtime coverage
- Added runtime regression coverage for Native Actions Regex Match safety guards, .NET named-capture normalization, capture exports, and input/capture limits. Tests added; not executed in this remote GitHub editing session.

### Native Actions regex schema validation correction
- Fixed malformed indentation in Regex Match schema safety validation so the schema module can parse and apply the same safe-subset, named-capture normalization, syntax, and capture-count checks as the runtime. Tests not executed in this remote GitHub editing session.

### Native Actions Not Equals runtime parity
- Implemented the `not_equals` condition operator as the strict typed inverse of `equals`, including the existing `auto_type` conversion path. Added regression coverage for true/false branch selection and type-sensitive comparison. Tests have not been executed in this remote GitHub editing session.

 
### Native Actions raw-value condition semantics
- Corrected truthy, falsy, is_empty, null_or_empty and is_not_empty so auto_type=False does not stringify native values before evaluating them. Added regression coverage for null and empty values and native truthiness. Tests have not been executed in this remote GitHub editing session.


### Native Actions existence condition semantics
- Preserved the boolean lookup result for exists and not_exists when auto_type is disabled. Added regression coverage for present and missing variables under both operators. Tests have not been executed in this remote GitHub editing session.


### Native Actions membership conversion parity
- With auto_type disabled, one_of/not_one_of now compare the stringified source against stringified scalar list entries, rather than leaving numeric and boolean list entries in their original types. Added focused regression coverage.
- Tests have not been executed in this remote GitHub editing session.


### Native Actions condition auto-type parity
- Applied auto_type consistently to each one_of/not_one_of candidate, and corrected decimal parsing so ordinary fractional and exponent-form numeric strings are recognized. Added focused regression tests; not executed in this remote editing session.


### Native Actions collection condition parity
- Preserved list-valued condition sources for Contains when auto_type is disabled, so collection membership continues to work while scalar comparisons retain string conversion. Added regression tests; not executed in this remote editing session.


### Native Actions Switch default-branch validation
- Switch execution now rejects multiple enabled default branches instead of silently selecting the last one. This prevents ambiguous routing and avoids executing a definition whose default semantics are not deterministic.
- Added a regression proving duplicate defaults fail closed before any branch executes. Tests have not been executed in this remote GitHub editing session.


### Native Actions Switch runtime/schema parity
- Runtime Switch validation now rejects duplicate typed case values and requires a single default branch, if present, to be last. These checks include disabled branches, matching schema validation and preventing malformed definitions from becoming valid merely by toggling enablement.
- Added runtime regressions for duplicate cases and a disabled default placed before a case. Tests have not been executed in this remote GitHub editing session.


### Native Actions While iteration-limit parity
- Runtime While validation now accepts the same 1–1000 iteration range as action-definition schema validation (previously runtime incorrectly capped loops at 100). Updated invalid-boundary coverage and added a maximum-limit acceptance regression. Tests have not been executed in this remote GitHub editing session.


### Native Actions While configuration validation parity
- Runtime now requires the While comparison value, rejects unsupported configuration fields, and enforces the schema's trimmed non-empty 64-character variable/argument name constraint. This closes a runtime-only path where a missing value was silently treated as null and malformed definitions could execute.
- Added regression coverage for missing values, extra fields, whitespace-only names and overlong names. Tests have not been executed in this remote GitHub editing session.


### Native Actions While schema input hardening
- While schema validation now type-checks source and operator before set membership, ensuring malformed JSON arrays/objects consistently raise validation errors instead of leaking TypeError. Added valid-config and unhashable-input regression coverage.
- Tests have not been executed in this remote GitHub editing session.


### Native Actions Switch name validation parity
- Switch schema now type-checks its source selector before set membership, returning controlled validation errors for malformed JSON values. Runtime now enforces the schema's trimmed non-empty 64-character name limit.
- Added schema and runtime regression coverage for malformed selectors and invalid names. Tests have not been executed in this remote GitHub editing session.


### Native Actions disabled Switch default handling
- Fixed Switch dispatch so a disabled default branch remains structurally validated and positioned as the default, but is never selected as the fallback. Previously it executed when no enabled case matched, unlike disabled case branches.
- Added regression coverage confirming the disabled default and its descendants are skipped. Tests have not been executed in this remote GitHub editing session.


### Native Actions Switch case scalar validation parity
- Runtime now rejects mapping/list case values and non-finite floating-point values, matching the schema's JSON-scalar validation and finite JSON-number contract. Invalid cases fail the Switch before branch dispatch.
- Added regression coverage for arrays, objects, NaN and infinity. Tests have not been executed in this remote GitHub editing session.


### Native Actions Switch branch field validation parity
- Runtime Switch validation now rejects unsupported branch fields, including `else_children`, rather than silently ignoring schema-invalid branch structure.
- Added regression coverage for forbidden else-children and unknown branch fields. Tests have not been executed in this remote GitHub editing session.


### Native Actions Switch branch metadata validation parity
- Runtime now validates branch IDs, names and weights against the action-definition contract before selecting or executing a branch.
- Added regression coverage for malformed IDs, blank/overlong names, boolean/zero/oversized weights. Tests have not been executed in this remote GitHub editing session.


### Native Actions Switch required-branch validation parity
- Runtime now rejects empty Switch branch lists and non-canonical padded input names, matching normalized schema requirements.
- Added regression coverage for both malformed configurations. Tests have not been executed in this remote GitHub editing session.


### Native Actions Switch branch name normalization parity
- Runtime now rejects padded branch names instead of accepting values that the schema normalizes by trimming.
- Added a regression test for whitespace-padded branch names. Tests have not been executed in this remote GitHub editing session.


### Native Actions Switch input-name schema parity
- Schema validation now rejects whitespace-padded Switch input names, matching the runtime's canonical-name requirement.
- Added a schema regression test. Tests have not been executed in this remote GitHub editing session.


### Native Actions global sub-action identity
- Definition validation now tracks sub-action IDs across the complete nested action tree, preventing collisions between siblings and nested branches.
- Added regression coverage for a nested/sibling collision. Tests have not been executed in this remote GitHub editing session.


### Native Actions case-insensitive sub-action identity
- Sub-action ID uniqueness now uses case-folded identifiers, matching trigger-ID uniqueness and preventing case-only collisions.
- Added regression coverage for differently-cased duplicate IDs. Tests have not been executed in this remote GitHub editing session.


### Native Actions ID validation consolidation
- Removed the post-validation recursive ID walk: case-insensitive uniqueness is enforced during the existing bounded tree-validation pass, avoiding a second traversal and redundant recursion.


### Native Actions schema version type safety
- Action definitions now require schema_version to be an actual integer matching the supported version; Python boolean and float equality can no longer bypass version validation.
- Added regression coverage for booleans, floats and string versions. Tests have not been executed in this remote GitHub editing session.


### Native Actions store schema-version type safety
- Persisted action stores and exported backup validation now require schema_version to be an actual integer, rejecting Python JSON values such as true and 1.0 that compare equal to integer 1.
- Added regression coverage for backup and persisted-store loading. Tests have not been executed in this remote GitHub editing session.


### Native Actions persisted JSON ambiguity protection
- Persisted action-store loading now rejects duplicate keys in any JSON object instead of silently accepting the last occurrence, preventing ambiguous or shadowed configuration fields.
- Added top-level and nested duplicate-key regression cases. Tests have not been executed in this remote GitHub editing session.


### P1 Native Action persisted JSON standards compliance
- Persisted action-store reads now reject Python JSON's non-standard NaN and Infinity constants, including when nested in otherwise ignored or action configuration fields. Duplicate-key rejection remains enforced by the same strict parser.
- Added focused regression coverage for NaN, positive Infinity and negative Infinity at document and nested levels. Tests have not yet been executed in this remote editing session.


### P1 Native Commands RFC3339 lowercase timestamp compatibility
- The Command.Triggered FirstMessageTimestamp adapter now accepts RFC3339's permitted lowercase `t` and `z` separators as well as uppercase forms, normalizing lowercase UTC designators for Python datetime parsing.
- Added lowercase UTC and fractional-second regression cases. Tests have not yet been executed in this remote editing session.

### P1 Native Commands reject empty supplied identities
- Command.Triggered root command IDs and nested viewer IDs remain optional/null, but an explicitly supplied empty string is now rejected. This prevents a malformed empty resource ID from silently triggering label-based command fallback and avoids representing an empty viewer identity as a real identity.
- Added regression coverage for empty, null and omitted identity handling. Tests have not yet been executed in this remote editing session.

### P1 Streamer.bot command timestamp fractional-second parsing
- Fixed the Command.Triggered FirstMessageTimestamp RFC3339 expression to recognize a literal fractional-second decimal point. Previously the over-escaped dot rejected valid fractional timestamps and admitted a backslash-prefixed malformed form.
- Added valid fractional UTC/offset cases and a malformed backslash regression. Tests have not yet been executed in this remote editing session.

### P1 Command/redeem profile persistence Windows compatibility
- ProfileStore now fsyncs its parent directory only on POSIX, matching the existing EventRollStore behavior. Windows still flushes the temporary file and atomically replaces the destination without attempting an unsupported directory open.
- Added a Windows-mode regression asserting that only the file descriptor is fsynced and the profile document is committed. Tests have not yet been executed in this remote editing session.

### P1 Command/redeem profile storage directory protection
- ProfileStore now creates private parent directories with mode 0700, verifies the resolved parent is a real directory owned by the service account, and rejects symlink parents before opening its cross-process lock. POSIX directories are normalized to private permissions.
- Added regression coverage for permission normalization and symlink-parent rejection. Tests have not yet been executed in this remote editing session.

### P1 Command/redeem profile-store JSON integrity
- Profile persistence now rejects duplicate keys at every JSON nesting level, non-standard NaN/Infinity constants and non-integer schema versions. Malformed files fail with a stable unreadable-store error rather than accepting ambiguous configuration.
- Added regression coverage for duplicate top-level/nested keys, boolean/float schema versions and all non-standard numeric constants. Tests have not yet been executed in this remote editing session.

### P1 Command/redeem event-roll cache JSON integrity
- Persistent random-roll cache reads now reject duplicate keys at every JSON object depth and Python's non-standard NaN/Infinity constants. This prevents ambiguous cached event results from being silently accepted during retry recovery.
- Added regression coverage for duplicate event identities, duplicate roll names and all three non-standard numeric constants. Tests have not yet been executed in this remote editing session.

### P1 Native Action state input validation
- All Native Action state mutation and sub-action state validation now checks that state is a string before set membership. Malformed list/dict values return the documented ValueError instead of leaking TypeError.
- Expanded regression coverage across all six public action, group, sub-action, trigger, timer and file-tail state mutation methods, including non-string and unhashable inputs. Tests have not yet been executed in this remote editing session.


### P1 Twitch chat delivery metrics JSON integrity
- Persisted native chat delivery metrics now reject duplicate keys at every object depth and Python's non-standard NaN/Infinity constants. Corrupt or ambiguous telemetry resets to the empty bounded snapshot instead of silently accepting shadowed fields.
- Added focused regression cases for top-level/nested duplicate keys and non-standard numeric values. Tests have not yet been executed in this remote editing session.

### P1 Twitch OAuth expiry clock failure handling
- Native user-token refresh now validates the injected expiry clock before comparing token expiry. Exceptions, booleans, non-numeric values, non-finite values and out-of-range timestamps return a sanitized transient OAuth error rather than leaking conversion errors or making an unsafe refresh decision.
- Added regression coverage confirming malformed clock values never trigger a token refresh and preserve the stored credential pair. Tests have not yet been executed in this remote editing session.


### P1 Twitch OAuth transaction expiry clock validation
- OAuth state creation, pruning and callback consumption now use one validated timestamp per operation. Clock exceptions, booleans, non-numeric/non-finite values and out-of-range Unix timestamps produce a sanitized transient error; callback state is preserved when expiry cannot safely be evaluated.
- Added focused regression coverage for invalid clocks during transaction creation and clock failure during callback consumption. Tests have not yet been executed in this remote editing session.


### P1 Twitch OAuth transaction expiry timestamp bounds
- Transaction creation now reserves room for the configured TTL inside the supported Unix timestamp range, preventing it from persisting an expiry value that token-store validation and interoperable timestamp handling cannot represent.
- Added a boundary regression for clocks at the maximum supported timestamp. Tests have not yet been executed in this remote editing session.

### EventSub reconnect startup syntax repair (2026-12-29)
- Fixed the malformed indentation in the replacement-session clean-close handling inside the EventSub reconnect handoff. The block now remains inside its nested `try`, allowing the reconnect/authentication/transport exception handlers to parse correctly.
- The backend startup traceback reported `twitch_eventsub.py:7777` as a SyntaxError; this prevented the chatbot runtime from importing while leaving the basic Waitress health/access endpoints available.
- Committed as `6617f55ac4560ab069b278087c23e406ca869417`. Runtime compilation and focused tests have not yet been executed in this remote edit session.


### P0 EventSub revocation index initialization
- Moved the reverse revocation-family index to the end of `twitch_eventsub.py`, after every event-family constant it references has been initialized. Added a regression covering subscription-family index entries. Runtime import and focused tests still require execution in the deployed environment.


### Runtime import recovery follow-up
- Restored the deterministic legacy command-profile identity helper required by the command catalog. This keeps old catalog/profile matching importable while the active provider/runtime work proceeds; it does not add a Streamer.bot connection or runtime integration.
- Rebuild and import verification are still pending on the deployment host.


### Dashboard startup compatibility fix (2026-12-29)
- Fixed `loadSettings()` dereferencing legacy action-allowlist/cooldown controls that are no longer present in the dashboard HTML. These optional legacy controls are now populated only when mounted, preventing the LAN auto-connect flow from aborting with `Cannot set properties of null (setting 'value')`.
- Commit: `0e455808788eab1b931b96828ee3fe0d85d73ae6`.
- Browser verification is still required; `/api/v1/access` was confirmed locally to return HTTP 200 with `{"mode":"lan"}`.

### Dashboard navigation runtime fix (2026-12-29)
- Removed obsolete dirty-state and save-busy checks for the retired legacy action allowlist/cooldown editor. Their state variables no longer exist, and evaluating the navigation guard raised `ReferenceError: savedActionSettings is not defined`, preventing every tab change.
- The current native Actions workspace remains intact; this only removes references to the retired settings editor.
- Commit: `807671ac7f506ee8ab5af7ddf4266889c1c2d9f8`. Browser verification is pending deployment.


### P1 Dashboard request-pressure reduction (2026-12-29)
- Added a shared eight-request browser API concurrency limit so dashboard startup and optional workspace refreshes cannot fan out dozens of simultaneous backend requests.
- Removed the competing one-second GPU telemetry poll; the live dashboard snapshot remains the telemetry source. Runtime/download polling now runs every five seconds and no longer redundantly reads GPU telemetry or hardware settings.
- Reduced the separate general health/runtime refresh cadence to 15 seconds. The runtime polling endpoint now returns only runtime and model-download state.
- Commits: `34b9465d208df5781524286035ae2a13f2e12caa` (dashboard) and `539f020a58a686397dba6806d1ac9fc98f7a747e` (backend).
- Focused tests and deployed verification have not yet been run. This reduces known request amplification; the precise cause of worker starvation still needs confirmation from the next host-side health check.


### Native Twitch reconnect diagnostics (2026-12-29)
- EventSub inventory failures now retain a safe HTTP status code in the reconnect diagnostic (for example, `http_403`), without exposing response bodies, headers or credentials.
- Added a focused regression test for sanitized inventory HTTP diagnostics.
- Commits: `a978f65160a1d3aae125eaafdb7600bccf0a609f` (runtime diagnostic) and `5e8c1199550cb22c152db6d012baf03db509fd48` (test).
- Tests have not yet been executed. Deploy this diagnostic build to identify the precise Twitch inventory failure before changing OAuth or subscription behavior.

### P0 Native Twitch EventSub inventory diagnostics refinement (2026-12-29)
- Split the generic inventory-record failure into bounded, non-sensitive stages for record shape, transport, condition, metadata, transport method and session identity. This narrows the failing Twitch response field without logging provider payloads or credentials.
- Added focused regression coverage for each reported validation stage. Tests have not been executed in this remote GitHub editing session.
- Commits: `f33b6392e4544f2158593703e6b510932f92b2a1` (runtime) and `8d5489b9f8233383df58f860a84372daa6335283` (tests).

### P0 Native Twitch condition validation diagnostics (2026-12-29)
- EventSub inventory condition validation now distinguishes malformed condition structure, unsafe keys/values, and non-string or malformed account IDs. Diagnostics expose only a fixed category, never Twitch condition values.
- Added regression coverage for non-string account IDs and field-format failures. Tests have not been executed.
- Commits: `472e7f7fb68f2f9a9d04c240671ffc027023063f` (runtime), `130b1a92910f0942cf4e8c03b41a08c76ed4f392` (tests).

### P0 Native Twitch bot-login resolution
- Addressed-chat routing now prefers the explicit dashboard bot login and falls back to the login from the authenticated native bot OAuth grant, but only when the stored OAuth user ID matches the adapter's bot identity. This prevents a blank optional setting from silently suppressing every mention while avoiding accidental use of the broadcaster identity when bot and broadcaster differ.
- Added focused resolver and native chat-routing regression coverage. Tests have not been executed in this remote GitHub editing session.


- **Native Twitch chat isolation:** single-type EventSub reconciliation now uses Twitch's server-side `type` filter. Required `channel.chat.message` setup no longer parses unrelated optional/legacy subscription records before it can create the chat listener. Focused regression tests cover the query filter and chat-only reconciliation.

- **EventSub keepalive isolation:** optional subscription repair now runs in a single-flight background worker rather than the WebSocket reader. Slow optional API calls cannot block keepalive/chat frame processing; a focused concurrency regression test was added.


### Backend dashboard snapshot isolation (2026-12-29)
- Provider registry health, capability discovery and native Twitch diagnostics are now refreshed through a nonblocking single-flight cache (one-second freshness window). Concurrent dashboard/API requests receive the last known bounded snapshot instead of each entering adapter-owned diagnostic code and exhausting Waitress workers.
- Added a focused concurrency regression test proving a second runtime snapshot does not wait behind a deliberately blocked provider capability call.
- This addresses a concrete worker-amplification path; the host still needs to deploy and verify the health endpoint under dashboard load. Tests have not yet been executed in this remote GitHub editing session.

### P0 Dashboard request-thread isolation — December 29, 2026
- Moved the full dashboard snapshot collection (llama.cpp readiness, runtime/provider diagnostics, GPU telemetry, settings and audit reads) onto a single-flight daemon refresh worker. The HTTP handler now returns the last complete snapshot immediately, including a safe pending baseline on first load, so a stalled dependency cannot occupy Waitress request workers or amplify its queue.
- Added a focused regression that blocks snapshot collection and verifies concurrent dashboard reads return promptly from cache.
- Source changes committed; focused test execution and live Docker verification remain pending.

### Dashboard snapshot regression test correction (2026-12-29)
- Fixed the concurrency test's completion wait: it previously exited as soon as it saw the pre-existing baseline timestamp, before the background refresh had completed. It now waits for the refreshed `llama.state` and worker completion.
- The first host execution exposed this test synchronization bug; rerun the focused test after pulling this commit. No production dashboard behavior was changed.
- Commit: `090ce072302b9e9dd4084be5d7377a52b6bd119d`.


### Dashboard request pressure diagnostics (2026-12-29)
- Reduced the browser API request concurrency ceiling from eight to four so initial panel refresh bursts are less aggressive against the backend.
- Added WSGI request occupancy and duration telemetry. Slow requests (>=1s), and requests arriving while at least eight requests are active, now log method, path (without query values), status, duration and active counts. Streaming responses remain counted until closed, allowing long-lived worker occupancy to be distinguished from slow route dispatch.
- This is diagnostic instrumentation plus client-side load shedding; it does not claim the Waitress queue issue is resolved. Use the resulting log lines to identify the actual slow endpoint before tuning workers or changing route behavior.


### P0 Hardware dashboard request-thread isolation (2026-12-29)
- Hardware discovery, GPU inventory/telemetry and selected-GGUF inspection now run in a single-flight daemon refresh with a 30-second freshness window. The hardware, setup, compatibility and configuration-overview readers return the last complete snapshot immediately instead of blocking Waitress workers; the first cold response explicitly reports that discovery is still running.
- This targets the confirmed 20-second hardware/setup/configuration request path and prevents concurrent dashboard reads from duplicating host probes. Validation/apply operations retain their direct hardware checks.
- Focused tests and live Docker verification are pending.


### P0 Configuration and update-status request isolation (2026-12-29)
- Moved configuration-overview construction and update/backup inventory refreshes to single-flight daemon workers with 30-second cached snapshots. These endpoints now return immediately instead of tying up Waitress workers while waiting on the application-data generation lock or filesystem inventory.
- Update-status generation remains protected by the generation lock; only the request-thread wait was removed. Responses include refresh state and snapshot age so the UI/API can distinguish a cold cache from current data.
- Focused tests and live Docker verification are pending.

### P0 Connection workspace row layout (2026-12-29)
- Scoped the Twitch/OBS connection workspace to a single-column layout for nested settings grids and full-width controls, keeping all existing actions and status elements intact.
- Visual browser verification pending.


### P0 Diagnostics endpoint hardware snapshot name collision (2026-12-29)
- Fixed a local-variable shadowing bug in the GET handler: the model-parameters cache now uses a distinct variable name, so the diagnostics endpoint can call the imported hardware_snapshot() function instead of raising UnboundLocalError.
- Focused compilation and deployed endpoint verification are pending.


### P0 Native Twitch chat delivery diagnostics (2026-12-29)
- Fixed rejected Helix chat sends being recorded twice: first as the provider's explicit rejection and then incorrectly as an unknown exception outcome.
- The runtime now records the provider's rejection once, counts the failed delivery, logs a bounded status, and stops without retrying an ambiguous send.
- Added a focused regression test asserting one rejected diagnostic is retained. Tests have not been executed in this remote GitHub editing session.
- Commits: `052947bcdac9f0efb14b2a77e0e43191110116ba` (runtime), `a475cb823d217c4867ac8f7f3d64597c49cbc157` (test).


### Native Twitch chat event fidelity (2026-12-29)
- Native `channel.chat.message` events now retain an allowlisted subset of Twitch's structured message payload for Native Actions: bits, message fragments, message ID/type, and shared-chat source identifiers.
- Fragment arrays and string fields are bounded; malformed fragments and unexpected top-level transport metadata are excluded.
- Existing regression coverage in `tests/test_headless_runtime.py` already asserts bits, fragment types, message type, shared-chat provenance, and exclusion of transport metadata. Tests have not been executed in this remote editing session.
- Commit: `c17d7532e7b992f1e30e2175df8a67a40d233d78`.


### Native Twitch action-context compatibility (2026-12-29)
- Tightened chat-event normalization to preserve the established Native Actions context fields (reply/thread data, badges, roles, color, first-message flag, and both boolean/object shared-chat forms) alongside bounded message fragments/bits.
- Excludes transport metadata and arbitrary top-level fields while retaining existing field shapes expected by action conditions and templates.
- Existing focused regression test: `test_native_chat_action_event_preserves_reply_badges_and_roles`; not executed in this remote editing session.
- Fix commit: `ee2b0bceafacd7fc866585ab48dd179af6239261`.


### Native Twitch action-context bounds (2026-12-29)
- Reply/thread context is now projected through explicit field allowlists with per-field length and control-character bounds; arbitrary nested reply metadata is dropped.
- Badge entries retain only Twitch badge identifiers/info, and roles are bounded canonical strings. This prevents unbounded or unexpected provider payloads from entering Native Actions while preserving the fields used by existing conditions.
- Extended `test_native_chat_action_event_preserves_reply_badges_and_roles` with unexpected nested/credential-like fields to assert exclusion. Tests have not been executed in this remote editing session.
- Commits: `d138fde8601df34507a0511989bc0fbf78d18b79` (runtime), `7aae8ab21057d9a881ff4bc48fdbf9819f343c4d` and `37e9709044183eb54030b8adf47ff7d9d52b61a8` (regression coverage).


### Native dispatch safe-retry lifecycle (2026-12-29)
- Fixed retry-grant expiry cleanup so a grant currently being submitted cannot be evicted by another dispatch worker's RNG-failure cleanup path.
- Added a focused regression test covering an expired grant that remains in-flight while another event is processed; expiry is applied after the in-flight submission releases it.
- Tests have not been executed in this remote GitHub editing session.
- Commits: `6077e03463d70ad3529c4b3d0785695a543db2f2` (runtime), `77ecde78efaa7d2fd90620d5a6707d9dc6d0ccbd` (test).


### Native Twitch reward UUID compatibility (2026-12-29)
- Corrected reward identity validation to accept canonical UUID identifiers used by Twitch custom channel-point rewards, while retaining numeric legacy IDs for existing local profiles.
- Added a regression test that resolves, queues and dispatches a reward using a Twitch-shaped UUID.
- Tests have not been executed in this remote GitHub editing session.
- Commits: `64c639a6d61bc9e0830039c0f145d4570cd5a655` (service), `d51fc84509e77d83f2e6dbe0e02e091a895a30d8` (test).

- Follow-up: reused the same Twitch reward-ID validator in redemption status synchronization, so fulfilled/canceled updates accept UUID reward IDs as well. Added a focused status-store regression test. Commits: `347e5f9dd49a04f1b9e4fa1bab5d63a59bf24342`, `a5350a78ce65c35c91ed36c72abb7f9029bf161e`.


### Native Twitch reward UUID end-to-end support (2026-12-29)
- Completed the earlier dispatch-layer UUID fix through the actual EventSub mapper and durable redemption status store. Creation/update notifications, persisted status validation, and reconciliation cursors now accept canonical Twitch custom reward UUIDs while preserving legacy numeric IDs and numeric broadcaster IDs.
- Added focused mapper and persistence/reconciliation regression tests.
- Tests have not been executed in this remote GitHub editing session.
- Commits: `83ec092d6f0e8062f93a8a2f422bbda007f97dc2`, `e7e7f0dfb59f505bae4a90662283be001e23381c`, `ded9fbd8cdda1a29382dc1cc80dd27fc81a5a38a`, `e6f338a84d1607954e9ef9d2ea62f93c2937d2d9`, `1166aca047e80660dabe788110403fe5465f1593`.


### Native Twitch Helix reward-query validation (2026-12-29)
- Centralized canonical Twitch reward ID validation in the provider adapter and applied it consistently to EventSub normalization and Helix redemption-history queries. UUID custom reward IDs and legacy numeric IDs are accepted; malformed printable strings are rejected before network access.
- Added a focused invalid-ID boundary regression test. Tests have not been executed in this remote GitHub editing session.
- Commits: `acace0cd181f380a12f32f9fef3bb987a518bba1`, `bf346b5d421f3d8df4f7add569e99393fca254a7`.


### Native Twitch overflow recovery UUID validation (2026-12-29)
- Applied the canonical Twitch reward-ID validator at the overflow-recovery catalog boundary, preventing malformed reward identities from entering durable recovery cursors or Helix history queries.
- Added an end-to-end overflow recovery regression covering a canonical UUID reward ID through catalog selection, Helix-page lookup, and normalized event delivery.
- Tests have not been executed in this remote GitHub editing session.


### Native Twitch configured-prefix inference guard (2026-12-29)
- Removed the hard-coded exclamation-mark assumption from chat inference suppression. Messages using the configured Twitch command prefix are now excluded from conversational replies even when the command is unknown or has no matching profile.
- Added a regression to the custom-prefix dispatch test for an unknown prefixed message that also mentions the bot.
- Tests have not been executed in this remote GitHub editing session.


### Native Twitch reply delivery-result integrity (2026-12-29)
- The LLM chat-reply path now validates the provider's concrete DeliveryResult type and destination platform before treating a send as confirmed.
- Diagnostics now preserve the provider's actual rejected, retryable, permanent, or unknown outcome instead of labelling every non-success as a rejection; malformed and mismatched results are recorded as unknown and never counted as sent.
- Added focused regression coverage for retryable, unknown, malformed, and wrong-platform results. Tests have not been executed in this remote GitHub editing session.


### Native Twitch provider identity verification (2026-12-29)
- All native Twitch outbound chat boundaries now require both a valid DeliveryResult and the expected Twitch provider identity, in addition to matching the destination platform.
- Foreign-provider results are classified as unknown, never counted as confirmed sends, and are not automatically retried because the transport outcome may be ambiguous.
- Extended reply-path regression coverage with a mismatched provider result. Tests not executed in this remote editing session.


### Native Twitch exact mention boundary (2026-12-29)
- Tightened bot mention recognition so a login must be preceded by a valid token boundary; malformed double-at and embedded email-style forms no longer trigger inference.
- Added regression coverage for malformed and embedded mention forms while preserving normal punctuation-delimited mentions.

### P1 Native Twitch lookup response validation — December 29, 2026

- Added bounded structural validation for creator-goal collections (maximum 100 mapping records) and stream schedules (maximum 25 mapping segments, bounded pagination cursor).
- Malformed or oversized provider results now fail the action instead of being copied into workflow variables and execution results.
- Added focused regression tests for valid, malformed and oversized collections and schedule cursors. Tests have not been executed in this remote GitHub editing session.

### P1 Native Twitch channel metadata validation — December 29, 2026

- Channel-info actions now validate the returned broadcaster identity, bounded text fields, delay type/range, tag and classification-label collections, and branded-content boolean before publishing workflow variables.
- Added regression coverage for identity mismatch, invalid booleans, oversized text and malformed tags. Tests have not been executed in this remote GitHub editing session.

### P1 Native Twitch follower identity validation — December 29, 2026

- Latest-follower results now use the same strict record validation as paginated follower results; malformed mappings no longer trigger unsafe key access or leak unvalidated fields.
- Follower records require valid numeric IDs, Twitch login syntax, bounded safe display names, timezone-aware timestamps, and timestamps that are not in the future.
- Added regression coverage for malformed identities, unsafe names, missing timezone and future timestamps. Tests have not been executed in this remote GitHub editing session.

### Twitch chat delivery diagnostics — December 29, 2026
- Native Helix chat sends now retain Twitch's structured `drop_reason.code` and a bounded, control-character-sanitized reason message when HTTP 200 reports `is_sent=false`. This distinguishes AutoMod holds, chat-mode restrictions, duplicate suppression and other platform drops in runtime delivery diagnostics instead of collapsing them into a generic rejection.
- Added focused sender regression cases for valid and malformed drop-reason payloads.
- Implementation and tests committed; tests have **not** been executed in this environment.

### Addressed-chat queue observability — December 29, 2026
- The incoming chat handler no longer reports a reply as queued before checking whether queue insertion succeeded.
- Queue rejection now records an accurate activity outcome and a specific bounded runtime log reason for disabled chat output, emergency stop, stale session, or a full queue.
- This closes a misleading observability gap in the EventSub-to-reply pipeline; it does not claim that inference or Twitch delivery succeeded.
- Tests have not been executed in this environment.

### Addressed-chat worker failure visibility — December 29, 2026
- Reply-worker preflight now records explicit outcomes when queued work is discarded because the runtime is stopping, Twitch is disconnected, or the session generation is stale.
- Exceptions escaping settings refresh, inference orchestration, or reply processing now appear in both the chat activity timeline and runtime log, rather than only a generic worker log.
- The inference entry boundary also logs stale-session and disconnected-provider exits.
- This improves diagnosis of replies accepted by the queue but not processed. It does not imply Ollama inference or Twitch delivery succeeded.
- Tests have not been executed in this remote editing session.

### Ollama-to-Twitch reply failure visibility — December 29, 2026
- Addressed-chat Ollama inference exceptions now produce a typed chat output diagnostic, a chat activity entry, and a bounded runtime log entry; failures no longer surface only as a generic worker exception.
- Empty model responses are distinguished from transport/inference failures and explicitly reported as no-send outcomes.
- The final per-chunk settings refresh is now guarded and validated before any Twitch side effect. A failed or malformed refresh records an authorization-blocked diagnostic and visible activity instead of escaping the worker without a stage-specific explanation.
- No delivery retry was added: inference and provider outcomes remain non-retriable automatically to avoid duplicate public messages.
- Tests have not been executed in this remote editing session.
- Follow-up correction: registered both new inference/empty-response reason codes in the bounded output-diagnostic allowlist, so the dashboard retains their true cause instead of normalizing them to generic provider rejection.

### Addressed-chat inference regression coverage — December 29, 2026
- Added focused tests proving Ollama inference exceptions produce the typed `ollama_inference_failed` diagnostic and a privacy-safe activity entry.
- Added focused coverage proving empty model output is reported separately as `empty_model_response`.
- Verified the runtime snapshot exposes both the bounded output diagnostics and recent activity consumed by the dashboard API.
- Tests were added but not executed; repository changes were made through the remote GitHub connector without a local checkout.
- Dashboard follow-through: the outbound diagnostics panel now translates the new inference and empty-response reason codes, plus common provider/permission failures, into readable operator-facing explanations while retaining the existing timestamp, operation, platform and status.

### Native Twitch typed mention routing — December 29, 2026
- Connected the normalized EventSub `message_fragments` field to addressed-chat trigger evaluation.
- Added exact, case-insensitive matching for Twitch fragments with `type="mention"`, preferring the structured `user_login` identity and using the typed fragment's visible token only as a compatibility fallback.
- Added focused tests for structured mention success, other-user non-matches and rejection of ordinary text fragments.
- Tests have not yet been executed; remote GitHub edits only.


### P0 Twitch EventSub admission deadlock — December 29, 2026

- A live-process py-spy dump showed the EventSub callback blocked in _queue_event() while every Waitress worker and the dashboard snapshot refresher waited in _event_queue_diagnostics_snapshot().
- Root cause: queue_normalized_provider_event() holds _event_admission_lock while calling _queue_event(), which reacquires the same condition. The condition had been constructed with a non-reentrant threading.Lock, so the EventSub callback deadlocked on recursive acquisition and starved health/API requests.
- Changed the condition's backing lock to threading.RLock. This preserves the existing atomic adapter-replacement fence and queue admission serialization while allowing the intentional nested acquisition.
- Extended the normalized Twitch event admission regression test to take a runtime snapshot immediately after admission and assert queue depth. This verifies that the condition is released and remains readable after the callback returns.
- Code and regression test committed to develop. Tests have not yet been executed, and the live container has not yet been rebuilt with this fix. The captured dump proves the old process was blocked; it does not prove the repaired live workflow.

### Twitch mention envelope correction — December 29, 2026
- Follow-up tracing of the actual provider mapper showed native EventSub fragments are nested at `data.message.fragments` in the runtime envelope, not at `data.message_fragments`.
- Corrected the chat handler to pass the nested fragment list into trigger evaluation. This fixes the handoff between the provider adapter and the addressed-chat policy.
- Added a provider-mapper contract test that maps a normalized EventSub chat event and confirms the typed mention reaches trigger evaluation.
- Tests have not been executed; remote GitHub edits only.

### Addressed-chat runtime message scope fix — December 29, 2026
- End-to-end handler tracing found the final trigger branch referenced a local named `message`, although this handler had only constructed the validated `message_data` envelope. That raised `NameError` on addressed messages before queue admission, preventing inference and Twitch delivery.
- The trigger now reads validated fragments and the incoming message ID from `message_data`. The envelope is initialized for all provider routes so compatibility events cannot raise an unbound-local error either.
- Commits: `3787c16` (use the validated message envelope), `a79818c` (initialize it for every route).
- Tests have not been executed; remote GitHub editing only.


### P0 regression-test collection syntax repair — December 29, 2026

- The first host-side pytest run could not collect `tests/test_headless_runtime.py`: three newly added multi-context-manager `with` statements contained doubled trailing backslashes, producing `SyntaxError: unexpected character after line continuation character` (including the line reported at 3750).
- Corrected all three malformed continuations to a single Python line-continuation backslash in commit `275b530f0ba2dbed8d4c907f87656f1b3a68104f` on `develop`.
- Scanned the complete test module for any other lines ending in multiple backslashes; none remain.
- Validation is still pending: the user's prior pytest invocation stopped during collection, so no test assertion has run yet. Re-run the focused regression test, then the full `tests/test_headless_runtime.py` module in the host test virtualenv.

### Twitch threaded reply delivery contract — December 29, 2026
- Traced generated addressed-chat replies into `TwitchChatSender`: the sender deliberately rejects any threaded message unless `reply_channel_id` matches its configured broadcaster ID.
- The runtime previously supplied only `reply_parent_message_id`, so every @mention/direct-reply response was rejected at the final sender boundary despite successful inference.
- Addressed-chat and command/redeem response paths now bind the parent message to the active native adapter's broadcaster channel. Regression coverage asserts both the incoming parent ID and broadcaster channel ID.
- Commits: `25fbf37` (addressed chat), `ce5c7e1` (commands/redeems), `b531c68` (focused regression assertion).
- Tests have not been executed in this remote editing session.


### P0 headless runtime test import aligned with native Twitch adapter — December 29, 2026

- The next host pytest collection attempt exposed a stale test dependency: `tests/test_headless_runtime.py` imported `streamerbot_provider_adapter.StreamerBotProviderAdapter`, but that module is not present on `develop`. The current runtime uses `NativeTwitchProviderAdapter` from `twitch_provider_adapter.py` and no longer implements the legacy `_queue_compatibility_normalized_event` path.
- Removed the obsolete compatibility-admission test class (three tests for the removed Streamer.bot compatibility path), removed its stale module-level import, and removed the unused legacy adapter fixture from the event-reaction test. The event-reaction test still exercises the runtime's actual outbound connection seam.
- Change committed on `develop` as `b9bb0428d66937a4caf8e86a6927c9072a1b5b4c`. This is a test-suite alignment, not a production runtime change.
- Validation is pending. Re-run the focused admission regression test, then the full headless runtime test module. If collection succeeds, review any failures individually rather than treating them as import-path noise.


### P0 native Twitch admission regression fixture identity — December 29, 2026

- The focused admission test now executes and exposed a contract mismatch in its fixture: it supplied `channel_id="channel-1"` but omitted `account_id`. Runtime admission intentionally requires both the event's account and channel to match the active adapter identity, preventing cross-account/channel event injection.
- The production adapter normalizes account identity explicitly; the regression fixture now supplies `account_id="channel-1"` as well. No production validation was weakened.
- Test fixture correction committed to `develop` as `f4fb5d693264334c9c6060eb6d6a9c1cfe783c47`.
- Pytest must be rerun after pull. The earlier failure was a fixture rejection, not proof of a production EventSub failure.

### Twitch delivery rejection diagnostics — December 29, 2026
- Confirmed the Helix Send Chat Message request body matches Twitch's current contract: `broadcaster_id`, `sender_id`, `message`, and optional `reply_parent_message_id`. The internal `reply_channel_id` is used only to validate channel binding and is not sent as an unsupported API field.
- Found that the sender preserved Twitch's sanitized `drop_reason` explanation, but the reply worker discarded it and reported only the generic status. The worker now includes a whitespace-normalized, 180-character-bounded detail in chat activity and runtime logs.
- Added regression coverage for an Automod-held/drop-reason delivery result.
- Commit: `7a66057` (runtime diagnostics), `e86f3be` (test).
- Tests have not been executed.

### P1 Native Twitch chat mapping import regression — December 29, 2026

- The normalized native Twitch chat admission regression test progressed beyond broadcaster/account identity validation and exposed a production NameError: chat fragment size validation calls json.dumps() but the adapter did not import json.
- Added the missing standard-library import in twitch_provider_adapter.py; retained strict event identity and payload validation.
- Regression coverage is the existing test_normalized_native_twitch_event_enters_bounded_runtime_queue, which exercises conversion and queue admission. Awaiting the focused rerun and then the full runtime test module.
- This is code-side validation only; it does not establish live Twitch EventSub delivery or bot reply.


### P1 Twitch chat token/account race protection — December 29, 2026

- Found a time-of-check/time-of-use gap in native chat sending: sender identity and scopes were read before token acquisition, but OAuth refresh/reconnect can replace the persisted account while the token is being acquired.
- The sender now re-reads authorization metadata after token acquisition and refuses the HTTP request if the connected identity or chat-send scope changed. This prevents pairing a sender_id from one account with another account's token.
- Added a regression test that simulates account replacement during token acquisition and asserts no Helix request is made.
- Commits: 05f0f3c (runtime guard), 9fe628b (regression test).
- Tests have not been executed in this remote editing session.


### P1 Native Twitch queue-depth regression assertion ordering — December 29, 2026

- The focused host test confirmed native Twitch event conversion and admission now succeed after the missing `json` import fix. It then failed because the test called `event_queue.get_nowait()` before taking its queue-depth snapshot; the dequeue correctly reduced the reported depth from one to zero.
- Moved the snapshot assertion immediately after successful admission and before dequeue. The test still verifies the mapped event fields and generation after retrieving it, and now checks snapshot lock acquisition while the event is actually queued.
- Test-only correction committed to `develop`; no production queue or snapshot behavior was changed.
- Awaiting the focused rerun and full `tests/test_headless_runtime.py` run. This remains code-side verification, not live Twitch verification.


### P1 Twitch mention-fragment identity preservation — December 29, 2026

- Traced EventSub mention fragments through the provider mapper and the headless chat handler. The provider correctly supplied the mentioned user's `user_id` and `user_login`, but the runtime's action-context sanitizer stripped both fields before calling the mention trigger policy.
- Updated the bounded fragment projection to retain validated mention identity (`user_id` up to 256 chars and `user_login` up to 64 chars), allowing exact identity-based mention matching even when message text does not contain a textual `@login`.
- Existing provider contract test verifies mention identity survives provider mapping; focused runtime sanitization test still needs to be added and the suite run.
- Commit: 4f7243c. Tests not executed.


### P1 Runtime mention-fragment regression coverage — December 29, 2026

- Extended the existing native chat action-context runtime test with a real mention fragment carrying `user_id` and `user_login`; it now asserts the sanitizer preserves the exact identity fields while retaining the existing bounded message-context checks.
- This closes the missing regression coverage at the precise boundary where the previous fix was needed: provider-mapped event into `headless_runtime.py`'s sanitized message envelope.
- Commit: d7c4420. Tests not executed.


### P1 End-to-end identity-based Twitch mention routing regression — December 29, 2026

- Strengthened the authenticated-bot-login runtime test so the message body is deliberately `hello there` (no `@login` text) while the Twitch mention fragment carries `user_id` and `user_login`.
- The test now proves the runtime sanitizer preserves fragment identity and the addressed-chat trigger actually queues the reply based on the typed mention, not the text fallback. This exercises the previously untested integration boundary.
- Commit: 2a55ba4. Tests not executed.


### P1 Queued addressed-chat settings refresh failure handling — December 29, 2026

- Fixed `_generate_and_send` so a settings-provider exception or non-mapping result no longer escapes the reply worker before inference with only a generic worker-level failure. The runtime now fails closed, records `authorization_blocked`, records delivery-failure usage, and exposes a concise activity/log reason.
- Added a focused regression test covering both thrown and invalid settings results; it asserts inference is never invoked and the runtime generation flag remains clear.
- Commits: `113ebbb` (runtime), `ab65784` (test). Tests not executed.


### P1 Reply-queue settings admission guard — December 29, 2026

- Fixed `_queue_reply` to reject admission when the authoritative settings refresh raises or returns a non-dictionary. Previously this boundary could throw on the event-processing path (or fail later on `.get`), interrupting handling of the incoming chat event without a clear queue rejection.
- The rejection now records `authorization_blocked`, delivery-failure usage, activity and a bounded log reason. Added regression coverage for both failure shapes.
- Commits: `73406f2` (runtime), `fb96932` (test). Tests not executed.


### P1 Reply generation callback isolation — December 29, 2026

- Replaced a direct `self.on_log(...)` invocation in the pre-inference personality-state path with the runtime's guarded `_log(...)` method. A consumer-supplied log callback can no longer abort addressed-chat generation before the Ollama request merely because the callback raises.
- Commits: `9b05e74` (runtime). No tests executed.


### P1 Ollama model-discovery failure handling — December 29, 2026

- Moved `_model_id()` into the addressed-chat inference exception boundary. Previously, a failed llama.cpp `/models` request or an unloaded configured model escaped before `ollama_inference_failed` diagnostics were recorded, leaving only the generic reply-worker failure even though generation could not start.
- Added regression coverage asserting discovery failure skips completion and records the retryable Ollama diagnostic/activity.
- Commits: `b01824f` (runtime), `f26cca2` (test). Tests not executed.


### P1 Model prompt formatting correction — December 29, 2026

- Fixed 29 double-escaped newline sequences in `headless_runtime.py`. They were being passed to the model as literal `\\n` text instead of line breaks across chat, event-reaction, and related prompt templates, reducing prompt readability and weakening the intended separation of instructions, metadata and untrusted event content.
- Added a focused addressed-chat regression test asserting real line breaks in the system and user prompts.
- Commits: `2404343` (runtime), `baeeff9` (test). Tests not executed.


### P1 Ollama model-discovery endpoint consistency — December 29, 2026

- `_model_id()` previously concatenated `/models` directly onto `llama_url` without applying the same local-host allowlist used by chat completion. It also preserved a permitted trailing `/`, producing a double-slash route. It now validates against loopback plus the explicitly trusted Docker `llama` host and normalizes the base URL before requesting `/models`.
- Added regression coverage for trailing-slash normalization and rejection of an untrusted host before any HTTP request.
- Commits: `0d1e1e1` (runtime), `8f11a29` (test). Tests not executed.


### P1 Event-reaction settings admission guard — December 29, 2026

- Event-reaction workers now verify the refreshed settings provider result before reading permissions or starting inference. A provider exception or non-dictionary result previously fell into the generic worker exception logger; it now fails closed with an `authorization_blocked` diagnostic and a concise activity entry. The in-flight reservation is still released by the worker's existing `finally` block.
- Added an asynchronous regression test proving a settings failure after event admission prevents model generation, records the diagnostic and releases the reservation.
- Commits: `5ff81c2` (runtime), `b53b5e8` (test). Tests not executed.


### P1 Event-reaction final delivery authorization guard — December 29, 2026

- Fixed the post-inference settings refresh in the event-reaction worker. If settings storage failed or returned a non-dictionary after generation, the worker previously fell into a generic exception path; it now records `authorization_blocked`, records a clear cancellation activity/log, and never reaches outbound delivery. The in-flight reservation remains released by `finally`.
- Added an asynchronous regression test that allows event generation, then fails the final settings read and asserts no delivery occurs.
- Commits: `7974308` (runtime), `4922e86` (test). Tests not executed.


### P1 Proactive worker settings lifecycle guard — December 29, 2026

- Hardened both proactive-worker settings reads. A transient failure or invalid value during the five-second polling loop now skips that poll instead of terminating the background worker. If the post-inference authorization refresh fails, the generated message is cancelled with an `authorization_blocked` diagnostic and activity record before delivery.
- Added regression coverage for polling survival and final-delivery cancellation.
- Commits: `099f5e5` (runtime), `63a3a6e` (test). Tests not executed.


### P1 AI command/redeem inference settings guard — December 29, 2026

- Fixed the `ai_prompt` command/redeem path to fail closed when the settings provider raises or returns a non-dictionary, recording `authorization_blocked` and activity rather than letting the dispatch worker handle an opaque exception. Moved numeric option/timeout parsing and model discovery inside the inference failure boundary, and bounded `num_predict` to 1–160 so malformed values cannot escape before the handler.
- Added regression coverage proving a settings-store exception blocks inference and is visible in diagnostics.
- Commits: `533b35d` (runtime), `4f0ecb8` (test). Tests not executed.


### P1 Command/redeem execution and final interlock correction — December 29, 2026

- Follow-up inspection found the earlier AI-command settings guard had landed in the preview path, while the actual `_execute_native_command_redeem` execution boundary still called `settings_provider()` unguarded. Applied the guard at the real execution site: exceptions and invalid settings now stop before serialization/inference with an `authorization_blocked` diagnostic.
- The final `_native_command_output_safety_check` also read settings unguarded. It now fails closed and records a clear diagnostic instead of allowing a settings-store exception to escape the final outbound interlock.
- Added regression tests for both actual execution and final safety-check boundaries. This corrects the earlier roadmap claim: prior command execution coverage did not prove the actual path was guarded.
- Commits: `8bd3a0d` (execution), `d9cf6cf` (execution test), `675aacc` (final interlock), `189e08a` (interlock test). Tests not executed.


### P0 Native Twitch unmatched-command inference isolation — December 29, 2026
- Corrected the native Twitch chat routing boundary: a message recognized as a command prefix but not admitted to an enabled command/redeem profile is now logged and terminated at command dispatch. It can no longer fall through into addressed chat/Ollama inference (including when the message replies to the bot).
- Added a regression proving an unmatched native Twitch command never enters the ordinary chat reply queue.
- Code and regression committed on `develop`; execution of the new test is pending operator-side test environment verification. No live Twitch workflow is claimed.


### P1 Command/redeem AI generation outcome diagnostics — December 29, 2026

- The actual command/redeem AI execution path previously logged inference exceptions but did not emit a typed output diagnostic or recent-activity entry; empty model output silently returned `False`. It now records `ollama_inference_failed` as retryable and `empty_model_response` as terminal, with safe activity messages and no raw provider exception details exposed.
- Added regression tests for timeout/inference failure sanitization and empty model output.
- Commits: `b4d0917` (runtime), `8d8a86b` (tests). Tests not executed.


### P0 Twitch command-prefix recognition in addressed-chat guard — December 29, 2026
- Fixed the ordinary chat trigger guard to use whitespace regex tokens rather than literal backslash sequences. The previous over-escaped pattern failed to recognize both simple and hyphenated command invocations, allowing command text that replied to the bot to enter the LLM reply queue.
- Existing regression tests cover `!ppcheck eonert_12` and `!my-command`; focused execution is pending after pull.


### P1 Native Twitch command admission fail-closed routing — December 29, 2026

- Fixed a real routing defect in `_handle_event`: command admission read the settings provider inline and its exception handler only logged the error, then continued into ordinary addressed-chat routing. A command message mentioning the bot could therefore be treated as conversational chat when command settings were unavailable.
- Admission now validates a dictionary settings snapshot, normalizes the configured prefix, records an `authorization_blocked` diagnostic/activity on failure, and returns immediately so the message cannot fall through to AI chat. Raw exception details remain out of user-visible diagnostics.
- Added regression coverage asserting no command dispatch and no chat reply on settings-provider failure.
- Commits: `2ea4cdf` (admission validation), `d46ab2c` (prevent fallthrough), `1d8a967` (regression test). Tests not executed.


### P1 Native dispatch admission visibility — December 29, 2026

- Native Twitch command, reward-redemption, and redemption-status admission failures previously produced only runtime log lines (and command misses could be silent in the dashboard). Added a bounded `dispatch_admission_failed` output diagnostic plus recent-activity records for rejected command/redeem operations. Duplicate status updates remain quiet; ambiguous command/profile misses are now visible to the operator. This is admission visibility, not proof of provider delivery.
- Added regression assertions for command admission rejection diagnostics and activity.
- Commits: `2f86820` (runtime), `97d3fc1` (test). Tests not executed.

### P0 Runtime shutdown command-subscription retry cleanup — December 29, 2026

- Restored the missing `_reset_command_subscription_retry()` lifecycle method invoked by `HeadlessChatbotRuntime._stop_locked()`.
- Shutdown now detaches and cancels any pending retry timer and resets the retry-attempt counter before the provider session is invalidated, preventing a stale retry from crossing Stop/Start.
- Added a focused regression test for timer cancellation and state reset.
- Verification: code and regression test committed on `develop`; host pytest execution remains pending.


### P1 Dispatch worker health recovery accuracy — December 29, 2026

- Fixed a health-state bug in `NativeDispatchService.run_one`: any classified queue outcome, including a handler-blocked delivery, previously cleared `worker_health_degraded`. A later blocked/suppressed item is not evidence that an unexpected processor/worker failure recovered. Health now clears only after a confirmed `dispatched_to_handler` result; the last-success timestamp remains tied to that same confirmation.
- Extended the recovery regression test to prove `output_blocked` does not clear degraded health and a later confirmed dispatch does.
- Commits: `f0e557e` (service), `cb9d875` (test). Tests not executed.

### P0 Command/redeem chat-output authorization independence — December 29, 2026

- Fixed the final native-action chat delivery interlock to honor the caller's `require_action_execution` policy. Command/redeem responses may send when chat output is enabled even if the separate Native Actions execution toggle is disabled.
- The final interlock continues to require current chat-output permission, correct Twitch destination, non-offline mode, the caller's live safety check, and an inactive emergency stop.
- Added a regression test proving the action toggle is ignored only for the explicit command/redeem path and remains required for Native Actions.
- Verification: code and regression test committed on `develop`; host pytest execution remains pending.

### P1 Runtime regression-test contract alignment — December 29, 2026

- Updated runtime safety tests to exercise the current Native Twitch provider adapter and native action safety interlocks rather than the retired Streamer.bot `execute_allowed_action` / websocket-request surface.
- Corrected test fixtures to provide required normalized-event timestamps and delivery IDs, the required model endpoint, and the current `recent_activity` snapshot field.
- Reworked the emergency-stop serialization test to block at the real provider `send_chat` boundary and return a confirmed Twitch `DeliveryResult`; this preserves the side-effect serialization assertion against the current transport.
- Verification: test updates committed on `develop`; host pytest execution remains pending.

### P1 Native action typed lookup regression assertions — December 29, 2026

- Corrected regression assertions for the current `VariableLookup` contract: absent arguments/variables are represented by `found=False`, not by a `None` return value.
- Updated the action-service tests only; execution-variable behavior remains unchanged.
- Verification: test updates committed on `develop`; host pytest execution remains pending.


### P1 Dispatch retry-after input validation — December 29, 2026

- Fixed a provider-data trust-boundary issue in `NativeDispatchService._record_diagnostic`: retryable delivery results could supply malformed, non-finite, negative, or extremely large `retry_after_seconds` values. Direct float conversion could raise during post-handler bookkeeping and escape the dispatch outcome path. Diagnostics now accept only finite non-negative numeric values and cap the displayed delay at one hour; malformed values are ignored.
- Added regression coverage for strings, booleans, negative values, NaN, infinity, huge integers, and upper-bound clamping.
- Commits: `c9cbdf6` (service), `2f014c0` (test). Tests not executed.

### P0 Native Action runtime and scheduler regression corrections — December 29, 2026

- Restored the strict `action_execution_enabled` requirement in `_native_action_safety_check()`. The prior chat-output fix is scoped only to `_native_action_final_effect_interlocks_allow()`, where the explicit `require_action_execution=False` command/redeem path is honored.
- Fixed queue terminal selection so a cancellation accepted while a job is still running wins over a later runner return, exception, or result-status extraction. The terminal outcome is fenced under the scheduler condition lock before journal commit, so cancellation cannot be accepted after finalization begins.
- Fixed moderation-timeout reason interpolation to pass the typed argument and variable scopes expected by `interpolate_template()`; previously a non-empty reason raised a caught `TypeError` and produced an unsuccessful step.
- Strengthened the timeout executor regression to assert the target, duration, and rendered reason delivered to the moderation callback.
- Verification: fixes and regression assertions committed on `develop`; host pytest execution pending.


### P1 Retry-after huge-integer overflow correction — December 29, 2026

- Follow-up review of the retry-after regression test exposed a second conversion boundary: the earlier validator called `math.isfinite()` on arbitrary Python integers before range checking. Extremely large integers can raise `OverflowError` there. Reordered validation so integer bounds are checked without float conversion and `math.isfinite()` is used only for actual floats; the later diagnostic conversion already catches overflow.
- This closes the huge-integer case included in the existing retry-after regression coverage.
- Commit: `75bbd4a` (service). Tests not executed.

### P1 Native Action safety test generation semantics — December 29, 2026

- Corrected the session-generation regression test: advancing the runtime to a new generation does not itself make the new connected/live session unsafe. The old generation is rejected; the current generation remains eligible until the live-stream interlock is removed.
- No production authorization behavior changed.
- Verification: focused host pytest rerun pending.


### P1 Durable dispatch dedupe schema strictness — December 29, 2026

- Tightened the durable dedupe recovery boundary: schema version 1 now requires exactly `schema_version`, `revision`, and `fingerprints`. Previously unknown top-level fields were silently accepted and carried through every atomic rewrite, despite not belonging to the persisted contract. Unknown metadata now makes the store invalid and admission fails closed rather than perpetuating unrecognized state.
- Added regression coverage proving unexpected fields are rejected and not rewritten.
- Commits: `6c31032` (store), `7ea0ff4` (test). Tests not executed.

### P1 Queue scheduler regression-test contract alignment — December 29, 2026

- Updated queue test journal doubles to accept the optional durable idempotency-key argument now passed during admission; this was a test-double interface mismatch, not a production journal defect.
- Corrected queue tests to read aggregate pending count from the lifecycle snapshot, use the configured action worker share when testing concurrent execution, and include completed jobs when asserting a completed/terminal job remains observable.
- Corrected the late-cancel expectation to match the scheduler's explicit contract: a cancellation accepted while a runner is still active wins the eventual in-memory terminal status, even if the runner has already committed an external side effect. This status does not undo that side effect.
- Corrected the retention-boundary assertion: pruning runs before a new admission and therefore frees one slot when the retained history is already at its maximum.
- Hardened the huge-timeout test's own subtest label so Python's integer-string conversion limit does not obscure the validation being tested.
- Commits: `da1581f`, `12f017c`. Host pytest rerun pending.
- A further fixture mismatch was corrected: progress updates are scoped to the admitted action ID, so the test now reports the actual `progress-validation` action rather than an unrelated ID. Commit: `6d66c03`.


### P1 Command/redeem history schema strictness — December 29, 2026

- Applied the durable dedupe schema correction to the companion dispatch-history store. History documents and individual records now require exact versioned field sets; unknown top-level metadata or per-record fields are rejected instead of being silently retained through later atomic rewrites. Existing required-field/type and retention validation remains in place.
- Added regression coverage for unknown fields at both document and record levels.
- Commits: `4738ce2` (history store), `2b4fddf` (tests). Tests not executed.

### P1 Membership-group and queue regression repairs — December 29, 2026

- Fixed Native Action membership-group result handling to match the actual `MembershipGroupStore` contract: snapshots contain a mapping keyed by group ID, while create/rename return `member_count`. Listing now iterates the snapshot mapping and derives member counts from its member maps. This fixes broken list/create/rename result publication.
- Corrected the Twitch delivery dedupe regression fixture to bind the delivery to its broadcaster account/channel identity; the production fail-closed account binding remains intact.
- Corrected queue tests that expected a job to be cancelled after an invalid shutdown timeout (the scheduler must remain running, so the subsequent job completes), and that expected an old timeout diagnostic to survive a later successful shutdown (the diagnostic resets on the retry).
- Corrected journal synchronization in the clear-pending test so only cancellation writes block; initial durable admission writes are allowed through.
- Initialized the first job ID holder in the finalizing-concurrency regression test and included terminal jobs when checking pending cancellation after shutdown.
- Commits: `aa96408`, `d84d7ff`, `cf04acc`, `495eff2`, `5bc0a86`. Host pytest rerun pending.


### P1 Command/redeem history storage directory validation — December 29, 2026

- Closed a filesystem trust-boundary gap in `CommandRedeemHistoryStore._guard`: the history lock file itself was checked, but its parent directory was not. The guard now rejects symlinked/non-directory parents and, on POSIX, requires the directory to be owned by the service user with no group/other permissions before opening the lock. This prevents the history lock and persisted file from being redirected through a substituted directory.
- Added a regression test for symlinked storage directories (skips where directory symlinks are unavailable).
- Commits: `070008f` (store), `38b4873` (test). Tests not executed.


### P1 History persistence exception boundary — December 29, 2026

- Fixed both dispatch-history write handlers in `NativeDispatchService`: they caught `BaseException`, swallowing `SystemExit`, `KeyboardInterrupt`, and other process-control exceptions as ordinary storage degradation. They now catch `Exception`, preserving containment for filesystem/application failures while allowing process shutdown and interrupts to propagate correctly.
- Replaced the prior regression that expected `SystemExit` to be swallowed with an assertion that process-control exceptions propagate.
- Commits: `a3dc2a5` (service), `ccdb53c` (test). Tests not executed.


### P1 Membership resolver and queue regression follow-up — December 29, 2026

- Fixed two remaining Native Action helpers that still treated the membership store's groups mapping as a list. Points multiplier group lookup and bulk-award member resolution now traverse the canonical mapping and its member mapping.
- Group points award now falls back to the service-owned membership resolver when no invocation-specific resolver is injected, preserving the application store as the default source.
- Corrected membership tests to assert the store's actual added/removed operation results, access snapshot members through the group mapping, and inspect the structured StepExecutionOutcome.error field.
- Corrected the claim-finalization test fixture to bind account_id to channel_id; production delivery binding remains fail-closed.
- Made queue regressions deterministic: pause before admission when testing pending-job cancellation, and configure full action capacity when isolating worker-slot accounting.
- Commits: e9e56ca (service), cc89b01 (service tests), 5524c2a (queue tests). Host pytest rerun pending.


### P1 Dispatch worker process-control exception boundary — December 29, 2026

- Continued the shutdown audit and found `_worker_loop` also caught `BaseException`, unlike the corrected history persistence boundary. A `SystemExit` raised while processing an event was recorded as an ordinary worker error and the worker continued indefinitely. The worker now catches `Exception` for recoverable dispatch failures while allowing process-control exceptions to terminate that worker.
- Added a focused worker-thread regression asserting `SystemExit` terminates the worker and is not counted as an ordinary dispatch error.
- Commits: `192518f` (service), `511c98d` (test). Tests not executed.


### P1 Final membership mapping audit — December 29, 2026

- A follow-up scan found one additional group-points path still iterating the membership store's group/member dictionaries as lists. It now resolves multiplier group names from `.values()` at both levels; the bulk award resolver and membership conditions use the canonical mapping contract.
- Corrected the claim-finalization regression fixture to use the same broadcaster account and channel ID, as required for durable Twitch delivery idempotency.
- Corrected remaining membership test assertions to retrieve the group's member mapping by value rather than the obsolete list index.
- Commits: `a845bd2` (group-points mapping), `0ae6170` (regression fixtures). Host pytest rerun pending.


### P1 Dispatch pool health on unexpected consumer exit — December 29, 2026

- Fixed a monitoring gap in `_worker_loop`: process-control exceptions correctly terminated a consumer, but the thread exited without updating pool diagnostics, allowing the service to appear healthy while its consumer capacity had been lost. The worker now records a bounded exception class/timestamp, increments the worker error count, and marks pool health degraded before re-raising the process-control exception.
- Updated the worker termination regression to assert the worker exits and the pool reports degraded health.
- Commits: `118d760` (service), `ccce7c1` (test). Tests not executed.


### P1 Dedupe diagnostics exception boundary — December 29, 2026

- Continued the dispatch lifecycle audit and found `diagnostics_snapshot()` caught `BaseException` around durable dedupe reads. This could swallow `SystemExit`/`KeyboardInterrupt` during dashboard/status collection, masking process shutdown or interrupts as ordinary persistence degradation. It now catches `Exception`, while still reporting normal storage errors as degraded.
- Added a regression test that verifies process-control exceptions from the dedupe snapshot propagate.
- Commits: `6d566be` (service), `0de59cc` (test). Tests not executed.


### P1 Native Action focused regression fixture correction — December 29, 2026

- The group-points implementation passes `group_names_by_member` and `reason` keyword arguments to the atomic points-store API; its test double accepted only four positional arguments and raised `TypeError`, which the executor correctly converted to a failed outcome. Updated the double to accept and verify the keyword contract.
- Membership snapshots intentionally store member records in a mapping, including the empty `{}` state; corrected two remaining assertions that expected a list.
- The claim-finalization test's empty EventSub payload did not satisfy the router's real follow-event matching contract, so its injected `commit_claim` failure was never reached. The test now isolates dispatch's post-admission boundary with a deterministic matched route and verifies a repeated match does not create a second scheduler job.
- Changes: `c461bd1`, `900359e`. Host pytest rerun pending.


### P1 Dispatch queue process-control propagation — December 29, 2026

- Found the remaining hole in the worker shutdown fix: `BoundedDispatchQueue.process_one()` caught `BaseException` and converted it to `(True, None)`, while the service's RNG and handler boundaries also swallowed process-control exceptions. Consequently `SystemExit` never reached `_worker_loop`; the worker-exit health handling was unreachable for real handler shutdowns. These boundaries now contain ordinary `Exception` failures but propagate process-control exceptions. Queue `finally` bookkeeping still acknowledges the task and releases pending state; the dedupe identity remains retained to avoid replaying a potentially side-effecting event.
- Updated queue and service regression tests to exercise actual queue-to-handler propagation and verify cleanup/dedupe behavior.
- Commits: `0c8cbbc` (queue), `679c053` (service), `e0b2591` (queue test), `9703018` (service test). Tests not executed.
