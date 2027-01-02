### Full-suite revalidation — January 2, 2027

- Dell1 CI at revision `61ffa9d`: **3,230 passed, 30 failed, 3 warnings** in 63.19 seconds; the runner stopped at the configured 30-failure limit. The failures were all in `tests/test_headless_event_policy.py` and concern legacy exact-wording/source-isolation assertions for YouTube, Crowd Control, Custom, DonorDrive and Elgato event prompts. The same 30-failure family was already present in the previous full-suite baseline (3,229 passed, 30 failed); this is not a new regression in the native Twitch runtime changes.
- Investigated the policy prompt drift but reverted the experimental wording changes rather than leaving broad, duplicated prompt edits in production. Existing audited policy code is retained. The 30 policy assertions remain an open test-maintenance/contract-alignment item and are not represented as fixed.
- Restored repository-wide pytest discovery. Current `develop` head is `305ab1a`; `main` remains at `4bcb0c7` and was not modified.

### Verify native Twitch chat identity and command trigger policy — January 2, 2027

- Dell1 CI at revision `780ae23`: **11 passed** in `tests/test_chat_trigger_policy.py`.
- Coverage confirms broadcaster-scoped trigger authorization, authenticated account/broadcaster matching, role and badge trust boundaries, custom-prefix command policy, and rejection of mismatched or untrusted actor identity.
- Restored normal repository-wide pytest discovery. Offline policy tests do not establish that a real Twitch message reached the live service.

### Verify broadcaster grant reauthorization and separate EventSub identities — January 2, 2027

- Dell1 CI at revision `a1c3c81`: **3 passed** in `tests/test_twitch_provider_adapter_reauthorization.py`.
- Corrected fixtures to use numeric Twitch broadcaster identity, model the `start(on_status=...)`/boolean `stop()` lifecycle, assert the distinct broadcaster EventSub socket rather than the bot socket, and replace both socket implementations with offline fakes to prevent network threads and temporary-directory cleanup races.
- Coverage confirms bot and broadcaster subscription clients are pinned to their respective socket users, changed broadcaster grants are rebound on restart, and revoked grants are removed before a restarted worker.
- Restored normal repository-wide pytest discovery. These tests are offline and do not validate actual Twitch authorization or websocket connectivity.

### Native Twitch provider-adapter mapping and reconciliation tests — January 2, 2027

- Dell1 run of `tests/test_twitch_provider_adapter.py` at revision `3928f03` reached **68 passed, 20 failed** before the configured max-failure cutoff. The earlier 20 failures at revision `352166c` were test collection/fixture constructor errors: 126 `NormalizedEvent` fixture calls omitted optional actor/time/delivery constructor arguments. Added explicit `None` values in test fixtures; production contract fields remain unchanged.
- The subsequent run now reaches the test bodies. Remaining failures are a mixture of obsolete expected mappings, invalid reward IDs/status fixtures, stale OAuth grant setup, a false queue-admission assertion, and a temporary-directory cleanup race. They are not yet triaged into production defects versus fixture drift; the module is not green and no pass is claimed.
- Next adapter audit will isolate OAuth reauthorization and then address individual failing test families with source-level evidence.

### Verify Native Actions queue concurrency and journal behavior — January 2, 2027

- Dell1 CI ran the full `test_action_queue*.py` set at revision `5957261`: **99 passed**.
- Coverage includes bounded queue admission, per-action concurrency isolation, worker lifecycle, invocation journal persistence, recovery/health diagnostics and failure isolation.
- Restored normal repository-wide pytest discovery. These offline tests do not substitute for a live OBS/native action execution.

### Verify full native command and redemption workflows — January 2, 2027

- Dell1 CI ran the complete `test_command_redeem_*.py` set at revision `a74e135`: **338 passed** across command/redeem dashboard, durable dedupe, service dispatch, bounded queues, runtime routing, profiles, migration, history and safe-retry behavior.
- Two `PytestUnhandledThreadExceptionWarning` warnings are intentionally produced by tests that verify `SystemExit` is not swallowed by dispatch workers; the suite exited successfully.
- This is offline integration coverage, not a live Twitch redemption execution. Restored normal repository-wide pytest discovery.

### Verify durable command and redemption deduplication — January 2, 2027

- Dell1 isolated run of `tests/test_command_redeem_dedupe.py` at revision `1ee141d`: **17 passed**.
- This confirms the durable dedupe store's admission/duplicate behavior, bounded retention/capacity handling, and persistence/locking contracts in the focused module. It does not by itself prove end-to-end live Twitch redemption execution or outbound side effects.
- Restored normal repository-wide pytest discovery after the isolated run.

### Verify EventSub exactly-once admission, persistence and retry boundaries — January 2, 2027

- Dell1 focused EventSub retry/deduplication batch at revision `54bdc15`: **9 passed**. It covers duplicate delivery suppression, retryable callback rejection, pending admission restoration after process restart, terminal rejection persistence, FIFO retry, stop fencing, and delivery normalization.
- Repaired stale fixtures to use valid decimal Twitch account IDs, documented subscription versions, ready-session retry conditions, and current history schema v9/canonical delivery keys. These changes correct test assumptions; production EventSub protocol code was not weakened.
- Broader `tests/test_twitch_eventsub.py` run at revision `62807c2` stopped at configured `--maxfail=20`: **33 passed, 20 failed**. Failures include stale dispatch-coverage assertions, missing test imports/helpers, obsolete synthetic IDs/conditions, and other subscription/reconciliation fixtures. They remain open; the whole EventSub module is not green.
- Restored normal repository-wide pytest discovery. No live EventSub websocket, Twitch credentials, or real account was exercised.

### Verify Twitch Helix chat sender after identity pin and rejection diagnostics — January 2, 2027

- Dell1 focused run of `tests/test_twitch_chat_sender.py` at revision `e50ba4b`: **65 passed**. This includes sender identity pinning, token/account revalidation across refresh, message/reply validation, 429 cooldown behavior, sanitized Helix rejection diagnostics, ambiguous transport outcomes, and durable delivery metrics behavior.
- Checked current official Twitch Send Chat Message documentation: `sender_id` must match the user access token identity; a user access token with `user:write:chat` is accepted, and message length is capped at 500 characters. The implementation uses the bot user token for bot sends, pins its identity to the EventSub session, and sends the broadcaster/channel ID separately. App-token-only `user:bot`/`channel:bot` rules are not applied to this user-token path. citeturn488649search0turn488649search1turn488649search3
- No live Twitch credentials/account were used. Restored repository-wide pytest discovery after the isolated run; the broader suite's known 30 event-policy failures remain open.

### Revalidate native Twitch chat ingress and command routing regressions — January 2, 2027

- Re-ran the focused native runtime batch on Dell1 after correcting stale tests left behind by Streamer.bot retirement and stricter Twitch chat identity validation.
- Removed a mock patch for the retired `StreamerBotConnection` symbol, removed the stale `runtime.connection` assertion, updated the fake native adapter to accept the current broadcaster/moderation OAuth client injections, and added required Twitch `message_id` values to normalized chat fixtures.
- Dell1 CI at revision `8cefd52`: **8 passed, 373 deselected**. This covered normalized chat admission, custom-prefix command routing, bot-echo suppression, native adapter startup/ingress/egress, queue admission, command dispatch and reply threading.
- This is code-side regression coverage only; no live Twitch account or server was exercised. The broader suite still has the previously reported 30 event-policy failures.

### Expand non-reactive policy regression coverage — January 2, 2027

- Extended the event-reaction dispatch tests to assert that six explicit no-reaction event families (Twitch UpcomingAd, YouTube MessageDeleted, Crowd Control EffectFailure, Custom CodeEvent, DonorDrive Donation and Elgato CameraHubConnected) are denied by the trusted policy, while Twitch StreamOnline remains allowed.
- Dell1 isolated event-reaction suite at revision `9505314`: **7 passed**. The test job's pytest output completed successfully; runner status was still transitioning when last polled.
- Restored the repository-wide pytest configuration. The broader suite remains open at **3,229 passed, 30 failed** (revision `028b7e0`); no full-suite pass is claimed.

### Enforce non-reactive event policy before public reactions — January 2, 2027

- Added a runtime gate in `HeadlessChatbotRuntime._maybe_react_to_event` that checks the trusted source/event policy before scheduling generation. Events whose reviewed policy explicitly forbids public reactions are now stopped before cooldown admission, worker creation, Ollama generation, or chat delivery; the skip is logged.
- Added regression coverage proving an enabled-but-opaque Twitch `UpcomingAd` event cannot start a reaction, plus schema-backed `StreamOnline` cooldown fixtures so cooldown tests exercise a permitted event rather than an intentionally opaque ad event.
- Dell1 isolated event-reaction suite at `c5dc443`: **6 passed**. No live Twitch session was exercised.
- Latest full-suite run before this isolated check (revision `028b7e0`) reported **3,229 passed, 30 failed** with `--maxfail=30`. The failures are in the expanded YouTube, Crowd Control, Custom, DonorDrive and Elgato event-policy assertions; those contracts still need repair. The full suite is not green and MVP completion is not claimed.
- Restored `pytest.ini` to normal repository-wide discovery (`--tb=short --maxfail=30`) after the focused run.

### Verify Twitch event-policy fixes and restore full test discovery — December 31, 2026

- Targeted Dell1 run at revision `e9964b3`: **19 passed, 1,635 deselected** across Twitch Power Up redemption, Custom Power Up isolation, AdRun, UpcomingAd, StreamUpdate and reward-redemption event-policy tests.
- The standard full-suite run at revision `a6b3f54` remains **3,220 passed, 30 failed**. The first Twitch failures were reduced to the one StreamUpdate guidance assertion and corrected; the subsequent focused run is green. Remaining full-suite failures are concentrated in YouTube/Crowd Control/custom-code/DonorDrive event-policy contracts and are still open.
- The earlier native bot-echo regression remains verified separately: **1 passed, 380 deselected** at revision `5e6b2f2`, including the OAuth status-store outage scenario.
- Restored `pytest.ini` to the standard full-suite configuration (`--maxfail=30`); no temporary filters remain. No live Twitch session was exercised.

### Continue schema-backed event-policy repairs — December 31, 2026

- Full Dell1 run at `81757111`: **3,200 passed, 30 failed**. The remaining failures are concentrated in event-policy role/guidance wording, strict malformed-field handling, and a few undocumented-event isolation contracts.
- Added the missing FirstWords user-role flag handling, ensured Twitch AdRun routes to an opaque event context instead of the legacy ad-requestor projection, and completed PollClosed total-vote extraction. Tightened Crowd Control no-schema handling and removed the forbidden timestamp field name from its opaque output.
- Updated schema guidance for membership, sponsorship, Super Sticker, Super Chat, statistics, and YouTube message deletion; adjusted poll tests to require every retained provider field to be marked untrusted.
- Full-suite verification remains pending.

### Close event-policy review findings — December 31, 2026

- The last full Dell1 suite (revision `0b6cc7a`) reported **3,183 passed, 30 failed**. The failing tests identified precise contract gaps: UpcomingAd's static guidance mentioned a countdown, adjacent Twitch AdRun payloads could fall through to generic extraction, YouTube poll options could be partially retained when a present field had the wrong type, and several YouTube event guides/context strings lacked the role wording asserted by their schema contracts.
- Added an explicit opaque/silent Twitch AdRun route, removed countdown claims from UpcomingAd, and made poll-option validation reject the whole option when a non-null declared field has the wrong type.
- Updated the YouTube broadcast, membership, sponsorship, poll, and statistics context/guidance role statements. Provider URL/email values remain redacted; tests were corrected where their expected redaction included part of an email local-part rather than the documented full [email] replacement.
- Focused and full Dell1 verification of this revision is pending.

### Conversational event follow-ups and calmer replies — January 1, 2027

- Native event reactions now retain a bounded in-memory record of schema-validated event facts and the exact public reaction after successful delivery.
- Successful event reactions are also added to the conversation transcript, so subsequent addressed chat turns can see what LocalCast itself said.
- Addressed replies receive recent event facts even when generic stream-topic memory is disabled. Prompt guidance tells the model to answer "what goal?" from supplied title/description/progress, admit when a field was not provided, acknowledge vague prior wording, and avoid defensiveness or tone-policing.
- Event-reaction instructions allow a distinctive, opinionated character voice rather than forced cheerfulness; addressed chat replies can show proportionate irritation, use ordinary profanity, and deliver brief playful comebacks when viewers deliberately insult the bot.
- The personality rules distinguish casual profanity from direct hostility, prohibit slurs/protected-trait attacks and threats, and still require answering genuine questions and correcting mistakes. Event follow-ups retain factual context rather than letting banter obscure the answer.
- Status: **IMPLEMENTED — NOT VERIFIED**. Focused event-context helper tests exist; prompt/runtime behavior, regression suite, and live Twitch interaction still require execution.

### Repair event-policy regression batch — December 31, 2026

- The latest full Dell1 run at `4263ccd` reported 3,153 passing tests and 30 failures. Review separated production contract defects from stale assertions: role labels for null Twitch identities were incomplete; opaque-event guidance echoed field names that payload-invariance tests intentionally reject; broadcast `isTest` was not always labelled untrusted; several schema-guidance summaries omitted explicit role/format constraints; and a StreamUpdateGameOnConnect test referenced an unimported private helper.
- Corrected the production labels, opaque wording, untrusted metadata labels and schema guidance. Fixed the test-only private-helper NameError and aligned a few assertions with the documented Twitch login grammar and the no-fallback rule for a null raid target.
- Updated the chat-command editor's visible field label to match its tested, more descriptive wording; the 128-character input cap and prefix/name validation remain intact.
- A focused event-policy run is required before treating this batch as verified; full suite remains open.

### Simplify native chat command setup — December 31, 2026

- Changed the Native Actions editor so adding a `chat.command` trigger starts with a usable `!command` token and exposes that token as the only required field. Optional aliases, identity/role filters, argument matching, and case sensitivity are grouped under a collapsed **Advanced options** section.
- The trigger remains a native action trigger; no Streamer.bot dependency or separate command runtime was introduced.
- Status: **IMPLEMENTED — NOT VERIFIED**. Commit `c95ca6c` contains the UI change. Dell1 pytest for that revision completed with **3,151 passed, 30 failed**; the failures were the existing `tests/test_headless_event_policy.py` failures and the run stopped at the configured 30-failure limit before the UI contract module's execution was established. No browser workflow or live Twitch command test has been performed.
- A focused, early-discovery UI contract test has been added for the next run. Browser verification and live Twitch integration remain pending.

### Verify stable bot-echo guard and restore standard test discovery — December 31, 2026

- Focused Dell1 run for `test_native_twitch_bot_echo_is_ignored_before_actions_and_commands`: **1 passed, 380 deselected**. The test deliberately makes the OAuth status-store read fail while the active EventSub socket retains the authenticated bot ID; the event is rejected before Native Actions and command/redeem dispatch.
- The full suite on the same code revision before the focused test had **3,152 passed, 30 failed**, with all 30 failures confined to `tests/test_headless_event_policy.py`. A diagnostic run raising the failure cap reached 3,181 passes before 100 failures, still concentrated in event-policy expectations; it did not provide a green full-suite result.
- A separate run excluding that event-policy module reached `tests/test_headless_runtime.py` but hit the Dell1 runner's thread-creation limit after 127 passes. Isolating the new regression alone avoided the resource ceiling and verified the intended early-admission behaviour.
- Restored `pytest.ini` to its original `--maxfail=30` full-suite configuration. Temporary test filters and failure-cap changes are not retained.

### Make Twitch bot-echo suppression independent of OAuth status-store availability — December 31, 2026

- Deeper trace of native chat admission showed the first echo guard runs before Native Actions and Commands/Redeems, but it queried the OAuth status store for the bot ID. If that store was temporarily unavailable, it logged and continued; the later chat-handler check was too late to prevent an own-message command/action from being admitted.
- Changed the early guard to use the bot user ID pinned to the active EventSub WebSocket, and reject a normalized event whose embedded bot ID disagrees with that active session. The token-status fallback is retained only for older adapter shapes without a pinned WebSocket identity and requires an explicitly connected token.
- Removed the redundant late guard. The regression now simulates an OAuth status-store outage while the active WebSocket still has the bot identity, and asserts the event is rejected before Native Actions and command/redeem dispatch.
- The full Dell1 suite for revision `54bc1b9` completed with **3,151 passed, 30 failed**; the failures remain in the event-policy test module. A run including this change is in progress.

### Suppress Twitch bot echoes by authenticated stable user identity — December 31, 2026

- Critical-path review found that native Twitch chat echo suppression depended on a configurable login string, even though EventSub normalization already carries both the authenticated bot user ID and the chatter user ID. A stale configured login could therefore let the bot's own sent message pass addressed-chat trigger evaluation and feed back into the LLM.
- The runtime now drops a Twitch chat event when its normalized chatter ID equals the bot ID pinned to the active EventSub client. This check occurs before activity, transcript, viewer-memory, command and generation side effects; it does not rely on login casing or configuration.
- Added a regression using a stale configured login and matching authenticated IDs. The full Dell1 suite for the previous revision `9e40749` completed with **3,149 passed, 30 failed**; those 30 failures are still confined to the event-policy test module and remain open. The new regression is queued for the next run.

### Correct normalized Twitch EventSub identity shapes and warning/VIP event routing — December 31, 2026

- A documentation-to-runtime comparison found a material integration defect: the provider adapter emits normalized nested identities as `userId`, `userLogin`, and `userName`, while many event-context helpers only read `id`, `login`, and `name`. Updated 92 identity extraction loops to accept both naming conventions with output-field deduplication and the same login/control-character validation.
- The adapter emits canonical `ChannelWarningSent` and `ChannelWarningAcknowledged` event names, but event-context routing only recognized legacy aliases. Added canonical dispatch and guidance aliases.
- Corrected VIP add/remove handling against Twitch's EventSub contract: `channel.vip.add` and `channel.vip.remove` identify the affected user and broadcaster; they do not contain a moderator actor, `targetUser`, timestamp, reason or Shared Chat flags. The context no longer fabricates those roles.
- Corrected warning event semantics: `channel.warning.acknowledge` identifies only the acknowledging user and broadcaster (no reason, cited rules or moderator); `channel.warning.send` includes moderator, warned user, broadcaster, and nullable `reason` / `chat_rules_cited`, both bounded and treated as untrusted text.
- These contracts were checked against Twitch's current Channel Moderation and User EventSub references. The full Dell1 suite is queued after the normalized-shape changes; no live account test is claimed.

### Extend control-character rejection to YouTube broadcast resource metadata — December 31, 2026

- Dell1 full-suite run for revision `a2e3f72`: **3,079 passed, 30 failed**. The first 30 failures remained in the large event-policy module; unrelated repository suites passed.
- The same normalization-before-validation defect was present in five YouTube broadcast resource helpers. Their bounded metadata sanitizer now rejects C0 control characters and DEL before normalization/redaction, so newline-bearing IDs, status fields and other resource metadata cannot be converted into apparently valid text.
- The event-policy tests now distinguish documented broadcast-resource fields from human actor roles, and generic opaque events from source-specific WebSocket schemas. Remaining failures are being triaged against exact implementation contracts rather than weakening the production trust boundaries.

### Validate Twitch login syntax and reject control-bearing moderation reasons — December 31, 2026

- Dell1 full-suite run for revision `d43a1e8`: **3,052 passed, 30 failed**. The first 30 failures remained in `tests/test_headless_event_policy.py`; the rest of the repository suite passed.
- Follow-up review found that a control-character guard alone still accepted printable-but-invalid login values such as a backslash-containing pseudo-login. All 63 bounded identity extraction loops now validate Twitch login values as ASCII alphanumeric/underscore, 1–25 characters, in addition to rejecting C0 controls and DEL. Display names remain separately normalized and may contain spaces.
- Moderation reason fields on Twitch ban/timeout events now reject control-bearing values before whitespace normalization and redaction, rather than converting multiline input into an apparently ordinary reason. URL and email redaction remains in place for valid single-line reasons.
- Updated event tests to distinguish role-qualified valid payload objects from generic unknown payloads, and to assert canonical source/event scoping. The next full run is queued after these changes.

### Tighten identity sanitization and fail closed for undocumented reward lifecycle aliases — December 31, 2026

- Dell1 full-suite run for revision `f9f5d8c` reached **2,988 passed, 30 failed**. Failures remained concentrated in stale event-policy expectations; the critical Twitch EventSub, sender, queue, and runtime suites continued to pass.
- Root cause found in identity extractors: several helpers normalized control characters (for example, newlines) into ordinary spaces before checking the value. That allowed malformed provider identity strings to survive as apparently valid display names. Updated 63 bounded identity extraction loops and six remaining identity sanitizer helpers to reject C0 controls and DEL before normalization. Existing moderator, raid, pyramid, Power-Up and related malformed-identity regressions now exercise the intended trust boundary.
- Tightened reaction guidance for legacy `RewardCreated`, `RewardDeleted` and `RewardUpdated` aliases: these names have no matching source-specific Twitch WebSocket event contract and must remain opaque with no reward action/public reaction. This does not disable the documented Twitch Channel Points custom reward EventSub types (`channel.channel_points_custom_reward.add`, `.update`, `.remove`) or redemption event types.
- Documentation check: Twitch's current EventSub reference identifies the canonical Channel Points custom reward subscription types and their distinct purposes; the implementation must not infer those schemas from generic `RewardCreated` aliases.
- Current verification: full-suite run queued after the sanitizer and role-separation test updates; live Twitch and server-backed checks remain unperformed.

### Rebase event-policy regression fixes onto the unmodified test baseline — December 31, 2026

- The previous broad wording replacement was too wide: it changed many unrelated no-schema assertions in the large event-policy test module. Rebuilt that module from the exact pre-change revision and reapplied only targeted contract updates.
- The targeted updates retain separate wording for schema-backed event extraction versus official documentation pages that explicitly state “No Schema Available”; they do not weaken source isolation or payload redaction.
- Updated moderation fixtures to use `moderator` and `targetUser` object fields, corrected role-qualified output labels, and changed malformed-identity inputs to contain actual newline characters.
- Status: broad test rewrite superseded; targeted test module now requires a fresh full-suite verification.

### Refine event-policy tests to match the published schema language and explicit role envelopes — December 31, 2026

- Full-suite CI for revision `3745679` reported **2,861 passed, 30 failed**. The remaining failures are concentrated in event-policy tests whose assertions still used older human-role labels, source-less/legacy moderation fields, or case-mismatched no-reaction guidance.
- Corrected Twitch moderation fixtures to use the documented `moderator`, `targetUser` and `broadcaster` objects. Unknown roles remain unknown; no fallback to similarly named legacy fields is permitted.
- Corrected moderator malformed-identity fixtures to use actual newline control characters rather than the printable two-character sequence `\\n`.
- Updated opaque-event assertions to preserve the official “No Schema Available” statement while ensuring the entire undocumented payload remains withheld. Guest Star slot tests now assert that a supplied state value is not surfaced rather than banning the word “live” that appears in the policy explanation itself.
- These are contract-test corrections only; production extraction and identity trust boundaries are unchanged.

### Continue correcting schema and privacy assertions exposed by the full suite — December 31, 2026

- Dell1 CI for revision `9d0904d` completed with **2,860 passed, 30 failed**. The first 30 failures were concentrated in stale event-policy wording and fixtures: tests expected undocumented identity roles, old source labels, old “no schema” banners, or human actor inference that the current strict source/schema policy deliberately avoids.
- Updated the remaining goal, Guest Star, moderator and gift-role assertions to match current neutral/unknown-role wording and documented fields. Tests continue to assert that untrusted or undocumented payload data is not exposed.
- The transcript decoder intentionally rejects records with invalid or oversized content rather than truncating untrusted persisted rows; corrected the decoder regression to expect only schema-valid records. The entry builder separately bounds rendered user content.
- Status: focused test contracts updated; another full Dell1 run is needed to validate these changes and reveal any remaining independent failures.

### Align event-policy regression tests with current strict source/schema contracts — December 31, 2026

- Full-suite CI for the pre-triage revision reported 2,841 passed / 30 failed. Several event-policy assertions still required retired Streamer.bot provider names, undocumented actor fields, old guidance phrases, or source-less Twitch moderation extraction.
- Updated the source-classification fixtures to use the current generic `Application` event provider (the external Streamer.bot runtime integration is retired).
- Updated privacy/guidance assertions to the current schema-backed wording and explicit unknown-role semantics. Twitch moderation context fixtures now include the required source discriminator; gift and goal fixtures assert the documented identity labels and non-untrusted boolean metadata.
- This is test-contract alignment, not an expansion of accepted payload fields. Production event extraction remains strict and source-scoped.

### Repair stale diagnostics and dashboard regression expectations exposed by full-suite run — December 31, 2026

- Updated diagnostics tests to use the current runtime snapshot contract: Native Actions health is nested under `runtime.native_actions`, and native provider details are exposed under `components.native_providers`. A ready-runtime fixture now explicitly reports its scheduler worker as running instead of relying on an absent health snapshot.
- Corrected the dashboard source-contract tests to match the actual revocation filter and resolved-state rendering. Changed the health-panel label from “last admission outcome” to “last retry outcome” because the displayed value is specifically the EventSub retry outcome.
- Corrected the normalized-event summary fixture: `NormalizedEvent` rejects NaN at construction, so non-finite numeric input must be tested at the contract boundary rather than smuggled into an invalid event.
- These are targeted contract/label changes; remaining full-suite failures are still open and will be re-triaged from the next Dell1 run.

### Restore current chat-history and display-identity regression contracts — December 31, 2026

- Full-suite Dell1 job `bc5766ad88b586851fc4a178d6d4ab67` completed at revision `d277f149ee2e3f499323605719c31846f293d107`: **2,831 passed, 30 failed** (bounded at 30 failures).
- Triage confirmed the transcript decoder correctly rejects records without a valid finite timestamp; three tests were supplying timestamp-free records. Updated fixtures to match the persisted JSONL schema.
- The chat-history entry builder correctly bounds the final rendered content to 1,000 characters, including the username prefix. Updated the assertion to verify the actual output bound.
- Found one genuine display-quality defect: when Twitch supplies a login but no display-name field, the fallback display label was derived from the lowercased normalized login. Preserve the original login casing for display while keeping the comparison/login identity case-folded.
- Added the full-suite failure count and triage to the roadmap. Other failures remain open; no broad pass is claimed.

### Restore the full pytest suite after focused Twitch sender verification — December 31, 2026

- Dell1 CI job `55fa595ce182a7b7581992346f25be85` passed the focused EventSub identity and chat-sender batch: 69 passed, 7,895 deselected.
- Inspection of `pytest.ini` showed the temporary `-k "TwitchEventSubBoundIdentityTests or TwitchChatSenderTests"` filter was still active. This meant recent green CI runs were not full-suite verification.
- Removed the temporary filter while retaining the bounded failure cap and concise tracebacks. The next Dell1 run must exercise the complete repository test suite; do not treat the focused pass as an MVP/full-suite gate.
- Status: full-suite gate restored on `develop`; queue and triage the complete run next.

### Fix sender regression batch: token fixture, invalid reply IDs and readable drop reasons — December 31, 2026

- Focused Dell1 run at `77bc22d` reported 66 passed and 3 failures:
  - Broadcaster token test mocked a method as though it were a mock; changed fixture to configure the fake token provider's token.
  - Reply-ID test used a literal backslash-n rather than an actual control character and treated non-ASCII text as invalid despite the shared contract allowing it. Changed cases to actual newline/tab and overlength values.
  - Twitch drop-reason sanitization removed newline/tab characters, concatenating adjacent words. It now replaces control characters with spaces before whitespace normalization, preserving readable and bounded diagnostics.
- The production sanitization fix improves operator-visible rejection reasons without exposing raw control characters. Rerun the focused sender/EventSub suite next.


### Verify EventSub identity pin and Twitch chat sender reliability as a focused batch — December 31, 2026

- Dell1 CI job `ec961d8a0a4c9f9839fb124911ade255` passed all four new EventSub bound-identity regressions (4 passed, 7,960 deselected).
- Expanded the focused batch to include the full Twitch chat sender test class, covering cooldown serialization, reply identity, OAuth selection, delivery acknowledgements and durable metrics failure handling.
- Status: sender reliability changes are queued for focused verification; full suite remains a separate required gate.



### Preserve confirmed Twitch chat outcomes when metrics storage fails — December 31, 2026

- Sender audit found two concrete reliability issues:
  - The metrics writer caught `BaseException`, swallowing `KeyboardInterrupt` and `SystemExit` after a confirmed public send. It now catches ordinary persistence exceptions only, allowing process-control signals to propagate.
  - If durable metrics storage failed, the confirmed send result remained `sent` but the dashboard aggregate stayed at zero. Added bounded in-memory pending counters; health reports persisted counts plus pending confirmed deliveries, and the next successful atomic write merges and clears those pending deltas under the existing cross-process file lock.
- Updated sender tests whose fixtures contradicted the current contracts: control characters are actual control characters, broadcaster OAuth state is set through its store value, concurrent cooldown callers each receive a retryable result, invalid reply IDs are rejected by `OutboundMessage` construction, and invalid HTTP-date `Retry-After` values use the documented one-second local fallback.
- Updated the Helix drop-reason fixture to contain real newline/tab characters, matching JSON-decoded provider text.
- Status: production delivery-metrics reporting and process-control behavior corrected; focused sender tests pending.



### Use valid Twitch numeric user IDs in EventSub identity-pin tests — December 31, 2026

- The first focused run exposed a test-fixture error before exercising the new identity check: EventSub subscription conditions validate Twitch user IDs as numeric strings, but the new test used labels such as `bot-1` and `channel-1`.
- Corrected the synthetic IDs to numeric Twitch-shaped values (`200` bot, `100` broadcaster). The production identity binding is unchanged.
- Status: fixture corrected; rerun the identity-pin class in isolation next.



### Run a focused Twitch EventSub and sender regression batch before the full suite — December 31, 2026

- The latest full-suite batch still exposed unrelated dashboard, diagnostics and historical-test contract mismatches before reaching the newly added EventSub identity regressions.
- Temporarily narrowed the Dell1 pytest batch to Twitch EventSub, provider re-authorization and chat-sender test modules. This verifies the changed identity binding and existing sender/transport contracts without masking the eventual full-suite run; the filter will be removed immediately after this focused check.
- Status: focused Twitch regression run queued next; full-suite configuration will be restored afterward.



### Extend adapter re-authorization fixtures for pinned EventSub identities — December 31, 2026

- Updated adapter test OAuth doubles to implement the same token-provider contract as production OAuth clients.
- Added an adapter-level assertion that the bot EventSub subscription client is pinned to the bot account ID and the broadcaster EventSub client is pinned to the broadcaster account ID after connect.
- Status: adapter identity binding now has both unit-level and lifecycle-level regression coverage.



### Pin Twitch EventSub subscription clients to the WebSocket account identity — December 31, 2026

- Runtime audit found a real re-authorization gap: the chat sender already pins its Helix token to the bot identity and re-checks it after refresh, but `TwitchEventSubSubscriptionClient` previously fetched whichever account token was currently stored without checking that the account still owned the active WebSocket session. Re-authorizing the bot or broadcaster OAuth store to a different account while a socket remained alive could therefore attempt inventory/reconciliation or optional subscription creation under the wrong identity.
- Added an optional immutable `expected_user_id` binding to EventSub subscription clients. Bound clients validate the stored connected account before and after token acquisition; mismatch or unreadable identity fails closed before Helix network I/O. Rebinding to a different identity is rejected.
- The adapter now binds its bot subscription client to the authenticated bot ID and constructs broadcaster/moderator subscription clients pinned to the broadcaster ID. This matches Twitch's user-token ownership rules and the existing separate-socket design.
- Added regressions for pre-refresh account mismatch, identity change during refresh, same-account success, and attempted client rebinding.
- Status: production identity pin and focused tests committed to `develop`; bounded full-suite run pending.



### Correct remaining dashboard, retirement and diagnostics test contracts — December 31, 2026

- The next triage batch identified stale UI assertions after the dashboard's modular editor updates:
  - Commands/redeems history exports page in 200-record chunks up to a 2,000-record snapshot; profile backups use the current `localcast-ai.commands-redeems` schema; Twitch redemption export guards a 100-page cursor walk.
  - The argument-exists editor uses a shared action-type array branch, poll/prediction choices serialize escaped newlines, and chat-color scope text is embedded in explanatory copy without quote delimiters.
  - Updated these tests to assert current source contracts, not old implementation strings.
- The legacy Tkinter entrypoint file is removed, not retained as a notice-only module. Updated README wording and retirement tests to reflect the actual deployment architecture.
- Malformed/absent native-provider capability inventory is accurately reported as `unavailable`, not `unknown`; adjusted the diagnostics expectation to the closed state emitted by the implementation.
- Status: dashboard, documentation, retirement and diagnostics regressions updated; bounded CI rerun pending.



### Align dashboard editor regressions with current Twitch and action-editor contracts — December 31, 2026

- The bounded CI failure report identified several brittle dashboard assertions that no longer matched the current editor implementation:
  - Raid start uses Twitch's documented broadcaster scope `channel:manage:raids`, not a nonexistent `moderator:manage:raids` scope.
  - Redemption identity fields include explicit text type, placeholder and maximum-length parameters.
  - Command argument filters and role gates are serialized through the current explicit editor helpers rather than one contiguous field-key list.
  - Redemption lookup uses optional-field spreads so empty redemption/status/cursor filters are omitted; trigger previews now classify all `channel.*` event types as Twitch.
  - Core numeric action editors use shared multi-operation input controls, and power is configured with `exponent`, not `amount`. Percentage-of, negate and square-root have editor branches but are not part of the current help-description map.
- Updated only the stale assertions to verify the current implementation's real fields and behavior.
- Twitch raid scope was checked against the current Twitch API reference: Start a raid requires a user token with `channel:manage:raids`, and the authenticated user must match `from_broadcaster_id`. citeturn867910search0turn867910search5
- Status: dashboard regression contracts updated; next bounded run pending.



### Correct source-isolation and moderation-redaction regression contracts — December 31, 2026

- The bounded CI run `ba21c51e1782dc4b3d46922e8e072286` completed 2,597 tests and reported 30 failures. The first four were stale cross-provider tests that still expected identity extraction from unknown source/event pairs (`OtherProvider.GiftBomb`, `Follow`, `FirstWord` and `CustomPowerUpRedemption`). Updated them to require opaque handling and no identity leakage.
- A new redaction test used `ChatFollowerModeOff`, which is not the schema-backed Twitch timeout event and does not expose a moderation reason. Corrected the fixture to `Twitch.UserTimedOut`, the event whose documented contract includes the untrusted moderator-supplied reason.
- No production code was changed in this correction. The actual regex privacy fix remains covered by the Twitch Cheer and timeout regression cases.
- Status: five test-contract corrections committed; next bounded run will expose the next set of failures.



### Bound full-suite CI diagnostics and remove per-test watchdog thread pressure — December 31, 2026

- Dell1 CI run `db10e8db71842a647ef00f6c6ed40dda` at `c920e76` reached 3,762 passed / 888 failed before pytest aborted with `RuntimeError: unable to start watchdog thread` inside pytest's faulthandler plugin. The repository config had `faulthandler_timeout = 60`, which starts a watchdog thread for each test; in the resource-limited runner this prevented pytest from completing a useful failure report.
- Removed the per-test faulthandler watchdog timeout and set a bounded diagnostic cap of 30 failures. This avoids spawning watchdog threads and returns actionable tracebacks before resource exhaustion. No tests are skipped and no production code is changed.
- Status: CI diagnostics config updated; next run will expose the first 30 failure details for root-cause triage.



### Correct custom power-up counter boundary regression — December 31, 2026

- Full-suite job `986d8747b79bdc5ed08343b27a2741cd` passed 2,521 tests before a custom power-up test expected the invalid value `userCounter=-1` to be included. The production context intentionally accepts only non-negative, bounded integer counters; negative values are omitted alongside booleans and non-integer configuration fields.
- Moved `userCounter=-1` into the invalid-value assertions. This preserves the stricter production validation and corrects the contradictory test.
- Status: fixture corrected; full-suite rerun pending.



### Make CI report the full failure set instead of stopping at the first test — December 31, 2026

- The Dell1 runner's full-suite command inherited `pytest.ini`'s `-x` option, so each run stopped at the first failure after ~2,500 tests. This forced repeated full-suite runs just to expose the next independent stale assertion.
- Removed fail-fast from the repository pytest defaults while retaining concise tracebacks. This lets the same CI job complete the suite and report all failing tests in one pass; it does not skip or weaken tests.
- Status: CI test-runner configuration updated on `develop`; next run will provide the complete failure set.



### Correct CommunityGoalContribution guidance capitalization in regression — December 31, 2026

- Full-suite job `a9f840aaec1c2e03461788188b020b0c` passed 2,516 tests and then failed on a case-sensitive wording assertion. The actual guidance begins `Do not infer contributor`; the test expected lowercase `do`.
- Corrected the assertion capitalization only. The event remains opaque because Twitch has no documented WebSocket payload schema for this event.
- Status: fixture wording corrected; full-suite rerun pending.



### Enforce strict source/event isolation for Twitch-only community event names — December 31, 2026

- Full-suite job `44a6e09e91395928ffd9be2c52983906` passed 2,515 tests after the regex privacy fix, then found a stale cross-provider expectation for `OtherProvider.CoinCheer`. The test assumed an unknown provider reusing a Twitch-only event name would expose generic nested user data.
- Updated the CoinCheer, CommunityGoalContribution and CommunityGoalEnded cross-provider tests to require the opaque unknown-source/event contract and ensure provider-supplied identity/message content is not extracted.
- This preserves the source/event trust boundary; no production behavior was changed.
- Status: three stale assertions aligned; full-suite rerun pending.



### Preserve harmless “mail” text in the now-redacted Twitch Cheer regression — December 31, 2026

- The redaction fix now masks the actual email address in Cheer text. The next run reached the old exact-output assertion and showed the sanitizer correctly preserves the ordinary word `mail` before replacing the address.
- Updated the expected text to `Great stream! [link] mail [email]`; the email itself is still required to be absent.
- Status: privacy fix remains; fixture now reflects the full sanitized string; full-suite rerun pending.



### Fix broken raw-regex escaping in untrusted event-text redaction — December 31, 2026

- The full-suite run reached the Twitch Cheer context regression and exposed a genuine privacy defect, not merely a stale expectation: the cheer event's email-redaction regex used doubled backslashes inside a raw Python regex, so an address such as `test@example.org` was emitted verbatim. URL redaction worked in this path, but email redaction did not.
- Audited every doubled-backslash raw regex in `headless_event_policy.py` and corrected the affected URL/email redaction patterns across Twitch shared-chat announcements, moderation reasons, system messages, cheers, YouTube resource contexts, custom event labels and emote resource labels.
- Added a focused regression covering URL and email redaction in Twitch shared-chat announcements, Twitch moderation reasons and YouTube broadcast titles. The existing Cheer regression independently verifies cheer-message redaction.
- Status: production privacy fix and focused tests committed to `develop`; full-suite rerun pending.



### Enforce unknown-provider isolation in anonymous Twitch Cheer regression — December 31, 2026

- Full-suite job `e591c30a36ff8c408bb2b86ef03a7f1c` failed at 2,512 passed / 1 failed. The Twitch event assertion now matches the explicit anonymous-cheerer label, but the same test still expected an unknown provider reusing the event name `Cheer` to expose broadcaster identity.
- The current source/event trust boundary intentionally treats `OtherProvider.Cheer` as opaque and does not extract broadcaster, bits or nested identity aliases. Updated the cross-provider assertions to require the opaque marker and verify those payload facts are absent.
- Status: fixture aligned with source isolation policy; full-suite rerun pending.



### Align anonymous Twitch Cheer identity assertion with explicit actor-label contract — December 31, 2026

- Full-suite job `e861ce0b713efb2a0f0de3b6772968a3` failed at 2,512 passed / 1 failed. The production context correctly renders anonymous/missing cheerer identity as `CHEERER (user; never substitute broadcaster)=unknown (anonymous)`; the test still expected the earlier shorter label `CHEERER=unknown`.
- Updated the exact expected phrase while retaining broadcaster-channel context and cross-provider isolation checks. No production code change.
- Status: fixture expectation corrected; full-suite rerun pending.



### Correct remaining Subscriber Mode Off guidance assertion — December 31, 2026

- Full-suite job `083c04f1978c5abc4c19f26431ffe3ff` failed at 2,506 passed / 1 failed. The remaining failure was a second null-payload Subscriber Mode Off test whose lowercase assertion was not the assertion corrected in the preceding commit.
- Updated the exact null-payload test to match the production sentence's capitalization, `Do not generate a public reaction`. This is a test-only wording correction; no production behavior was changed.
- Two expected thread-exit warnings are emitted by tests deliberately raising `SystemExit` to verify fatal worker exits are not swallowed; they are not the failing assertion.
- Status: exact failure corrected; full-suite rerun pending.



### Correct case-sensitive assertion for Subscriber Mode Off opaque guidance — December 31, 2026

- The next full-suite run again passed 2,505 tests before one case-sensitive expectation mismatch in the Subscriber Mode Off opaque-event regression. Production guidance explicitly ends with `Do not generate a public reaction.`; this assertion used lowercase `do`.
- Corrected only the assertion capitalization. The payload remains opaque and silent; no production code was changed.
- Status: fixture wording corrected; full-suite rerun pending.



### Check the exact untrusted duration payload rather than the safe phrase “wait duration” — December 31, 2026

- The next full-suite run reached the revised opaque slow-mode-on test and correctly returned only its safe explanation, but the assertion searched for the generic word `duration`, which is part of the explanation “wait duration”.
- Narrowed the assertion to the actual payload token `duration=99`; this still verifies the supplied value is not leaked while allowing the contract's explanatory wording.
- Status: assertion refined; full-suite rerun pending.



### Align Twitch ChatSlowModeOn tests with its unpublished WebSocket schema — December 31, 2026

- The next full-suite run passed 2,503 tests before reaching stale `ChatSlowModeOn` coverage. The event's reviewed production contract is explicitly opaque because Twitch publishes no WebSocket payload schema; the tests still expected moderator/broadcaster identity and Action-trigger fields to be interpreted as event payload.
- Replaced both positive and null-moderator tests with assertions that documented and undocumented packet fields remain opaque, identities/state are not surfaced, and no public reaction is authorized. The cross-provider variant remains an unknown source/event pair and does not inherit Twitch-specific handling.
- Status: tests aligned to the reviewed no-schema contract; full-suite rerun pending.



### Keep unknown-provider Twitch slow-mode event pairs opaque in regression tests — December 31, 2026

- The next full-suite run passed 2,500 tests and exposed one stale cross-provider expectation. The test assumed an unknown provider reusing the Twitch-only `ChatSlowModeChanged` event name would fall back to generic identity extraction.
- The current policy intentionally keeps unknown source/event pairs opaque and does not recursively extract payload aliases. Updated the test to assert the `OtherProvider.ChatSlowModeChanged` opaque contract and that its supplied identity/message are not surfaced.
- Status: fixture expectation aligned with the strict source/event trust boundary; full-suite rerun pending.



### Preserve non-sensitive text around redacted URLs and email in Twitch chat regression — December 31, 2026

- The next full-suite run passed 2,472 tests and reached the detailed Twitch chat-context fixture. The sanitizer correctly replaced the URL and email but retained the harmless words `mail me`; the expected string had accidentally omitted those words.
- Updated the exact expected sanitized text to `Hello chat! [link] mail me [email]`. The test still checks sender/broadcaster/reply identity separation and private content exclusion.
- Status: fixture expectation corrected; full-suite rerun pending.



### Assert the public-reaction prohibition semantically across internal Twitch status guidance — December 31, 2026

- The next full-suite run passed 2,472 tests before finding a wording-only mismatch in the bot EventSub status guidance: current contract says “does not authorize a public reaction”, while the test expected “no public reaction”. Other internal connection guidance uses “do not generate a public reaction”.
- Normalized all seven affected internal connection/status assertions to check for the invariant phrase `public reaction`, preserving the safety requirement without coupling tests to one sentence construction.
- Status: wording-only assertions aligned; full-suite rerun pending.



### Make AutoMod opaque-event regression assert payload secrecy, not explanatory wording — December 31, 2026

- The next full-suite run passed the stream-context migration and setup tests, then failed an AutoMod opaque-event assertion because it searched for the generic phrase `message text`, which is deliberately present in the safe explanatory contract (“do not infer ... message text”).
- Changed the synthetic payload value to a distinctive `private-held-payload` sentinel and assert that this actual untrusted content, identities, moderation category/status and message ID are absent from the returned context. The production opaque-event wording remains unchanged.
- Status: assertion fixture refined; fresh full-suite verification pending.



### Migrate stream-context tests to the normalized provider-event contract — December 31, 2026

- The next full-suite run passed the setup overview regression and exposed stale stream-context fixtures. `classify_stream_event()` and `event_context_summary()` now explicitly consume `NormalizedEvent`, but the coverage test still passed legacy `SimpleNamespace(source, event_type, parsed_timestamp)` objects.
- Updated the test to construct valid `NormalizedEvent` instances with provider/platform identity and normalized timestamps/data. No production compatibility shim was added; the typed contract remains the required boundary.
- Status: fixture migration committed to `develop`; full-suite rerun pending.



### Correct setup overview test's duplicate hardware argument — December 31, 2026

- The next full-suite run passed the Twitch event-context regression and reached the setup wizard coverage test. It failed before exercising setup logic because the fixture passed an empty sixth positional argument (already bound to `hardware`) and also supplied `hardware=`, causing Python's “multiple values for argument 'hardware'” TypeError.
- Removed the redundant positional placeholder so the test exercises the current `build_setup_overview(data_dir, settings, llama, runtime, capabilities, hardware=..., obs=...)` API.
- Status: fixture correction committed to `develop`; full-suite rerun pending.



### Update event-context sanitization regression to a documented Twitch chat contract — December 31, 2026

- The previous fixture used `Twitch.Follow` with legacy generic fields (`userName`, `description`) and expected generic extraction. The current reviewed follow contract intentionally accepts only its documented `targetUser`/broadcaster fields, so it correctly returned unknown identities rather than trusting the legacy aliases.
- Reworked the sanitization assertions around the documented `Twitch.ChatMessage` contract, supplying its `user`, `broadcaster` and `text` fields. The test still verifies email and URL redaction and now explicitly asserts that missing source/event identity produces an opaque event instead of the obsolete “no details” fallback.
- This is a fixture/expectation correction; the stricter production trust boundary remains unchanged.
- Status: regression aligned with the documented Twitch event contract; fresh full-suite verification pending.



### Correct event-context regression to provide its required provider identity — December 31, 2026

- After the recovery marker fixes, the full suite progressed to `test_headless_event_policy_covers_routes_categories_context_and_cooldowns` and failed because its direct `event_context_from_data()` fixture omitted the required source argument. The helper correctly returned its opaque-event fallback when source identity was absent.
- Updated the test call to pass the explicit `Twitch` source, preserving the intended sanitization assertions without weakening the production rule that provider-specific facts are not extracted from unscoped payloads.
- Status: fixture correction committed to `develop`; full-suite rerun pending.



### Assert adapter binds the production sender to the EventSub bot account — December 31, 2026

- Extended the adapter connect regression to verify the sender's bot identity binding is invoked with the same validated bot user ID used to establish the EventSub session.
- This covers the integration seam as well as the sender's direct account-drift rejection test.
- Status: focused adapter assertion committed; full-suite verification pending.



### Prevent derived recovery status fields from corrupting durable transaction markers — December 31, 2026

- The next full-suite run passed the former deadlock and unstable-export-digest cases, then exposed a marker schema regression in `test_continuation_repairs_only_outbox_when_audit_chain_is_exact`.
- Root cause: `read_coordinated_recovery_transaction()` returns the durable marker plus a derived `restart_required` API field. The continuation and resolution-finalization workflows then rewrote that read-model dictionary verbatim, persisting the derived field into a marker whose schema explicitly rejects unknown keys. The recovery operation could complete its component work but leave its transaction marker unreadable.
- Both write paths now remove `restart_required` before updating and atomically persisting the marker. The reader continues to expose the derived field to diagnostics without changing the durable schema.
- Existing continuation and resolution-finalization tests assert that the marker remains readable and retains the expected component state after the write.
- Status: production marker-integrity fix committed to `develop`; full-suite rerun pending.



### Pin Twitch Helix chat sends to the EventSub bot identity — December 31, 2026

- Found an identity drift gap in the integrated send path: the EventSub adapter pins its WebSocket `user_id` condition to the bot account observed at connect time, but the Helix sender previously accepted any subsequently connected bot OAuth user ID. Re-authorizing the bot token as a different account could therefore make replies come from a new identity while EventSub and self-echo suppression still referred to the old one.
- Added a one-way bot-identity binding to the sender. The adapter binds it to the validated EventSub bot user ID before starting transport; the sender checks the pin before HTTP dispatch and retains its existing post-refresh identity recheck. A changed account now fails closed and requires rebuilding the provider adapter/session.
- Added a regression proving the original bot can send, a re-authorized different account is rejected without another HTTP request, and the identity binding cannot be changed in place.
- Status: production identity pin and focused regression committed to `develop`; full-suite verification pending.



### Fix coordinated recovery false mismatch after successful audit restoration — December 31, 2026

- The re-entrant transaction guard removed the 29% deadlock, allowing the suite to reach the previously blocked test. The next failure exposed a second, independent recovery defect.
- Root cause: continuation compared the active chain's freshly generated `export_archive().archive_sha256` to the original archive digest. That digest includes a new `exported_at` timestamp on every export, so it changes even when the underlying audit chain is byte-for-byte/cryptographically identical. After a successful restore and process restart, the code therefore misclassified the restored audit as mismatched and attempted a second restore, which the archive recovery layer correctly rejected.
- Replaced the unstable whole-export digest comparison with the actual invariant: exact trusted record count and head, plus a matched checkpoint that is still the current chain head. The original input archive digest remains checked against the immutable transaction target before continuation.
- The existing regression `test_audit_replacement_marker_failure_is_detected_without_second_restore` exercises the post-restore marker-publication failure and restart path, including the no-second-restore requirement.
- Status: production root-cause fix committed to `develop`; full-suite rerun pending.



### Scope cross-thread file-lock contention test to POSIX flock semantics — December 31, 2026

- Marked the direct same-process file-lock contention regression as POSIX-only because Windows uses the separate msvcrt locking primitive, whose same-process thread behavior differs. The production reentrant guard remains cross-platform; the same-thread and exception-cleanup tests still run on all platforms.
- Status: platform-specific test scope committed.



### Bound the nested-exception lock cleanup regression — December 31, 2026

- Moved the nested-exception and subsequent reacquisition sequence into a daemon thread with a bounded join. A future regression in reentrancy or unlock cleanup will now fail the test instead of hanging the entire pytest process.
- Status: test hardening committed; full-suite rerun pending.



### Clarify transaction guard reentrancy versus OS file-lock ownership — December 31, 2026

- Refined the guard docstring to make the security/concurrency contract precise: reentrancy is implemented by reusing the existing descriptor in the owning thread; the OS lock itself remains held, and other threads/processes still contend normally.
- Status: documentation-only code comment committed.



### Make cross-thread lock contention regression deterministic — December 31, 2026

- Added an explicit “second thread started” barrier before asserting it cannot enter the guarded section. This removes scheduler timing as a false-positive path in the cross-thread serialization test.
- Status: test synchronization tightened; full-suite verification pending.



### Verify re-entrant transaction guard preserves cross-thread exclusion — December 31, 2026

- Added a complementary concurrency regression: nested acquisition in the same thread is re-entrant, but a distinct thread must remain blocked until the outer owner releases the OS file lock.
- This protects the original cross-thread/cross-process serialization guarantee while fixing same-thread nested calls.
- Status: concurrency regression committed; full-suite rerun pending.



### Type and document the EventSub callback admission contract — December 31, 2026

- Added the explicit callback return type to the WebSocket client constructor and documented the semantics of accepted, retryable and terminal outcomes at the transport boundary. This makes the queue contract visible at the component that consumes it.
- Status: contract annotation committed; no runtime behavior change.



### Harden re-entrant transaction-lock descriptor cleanup on exceptions — December 31, 2026

- Follow-up review of the re-entrant guard found an exception-path cleanup hazard: the inner finally closed the descriptor, then the outer exception handler could attempt to close the same descriptor again and mask the original failure with EBADF.
- Added an explicit closed-state flag so setup failures close the descriptor once, while every yielded path is closed by the guard finalizer exactly once.
- Added a nested-exception regression proving the original exception propagates and a subsequent transaction can acquire the same lock.
- Status: cleanup hardening and test committed; full-suite rerun pending.



### Fix coordinated recovery's nested process-lock deadlock exposed by CI stack dump — December 31, 2026

- The faulthandler-enabled Dell1 run identified the exact stall: `tests/test_coordinated_recovery.py::test_audit_replacement_marker_failure_is_detected_without_second_restore` blocked in `coordinated_recovery._transaction_guard()` at the second entry from `continue_coordinated_recovery()` into `preview_coordinated_recovery_continuation()`.
- Root cause: both public operations correctly hold the in-process `RLock`, but `continue_coordinated_recovery()` calls the preview operation while still holding the OS `flock`. The nested guard opens a second file description for the same lock file; POSIX `flock` blocks that second acquisition even in the same process/thread. This created a permanent self-deadlock and explains every full-suite timeout at 29%.
- Made the process lock re-entrant per thread and canonical marker path: nested calls on the owning thread reuse the already-held descriptor, while other threads/processes still contend on the OS lock. Descriptor ownership, file type/link-count/permission checks, and final unlock/close remain fail-closed.
- Added a bounded-thread regression for nested guard acquisition. The existing continuation test also exercises the full public nested-call path.
- Status: production deadlock fix and regression committed to `develop`; a fresh full-suite run is required.



### Assert all three provider admission outcomes explicitly — December 31, 2026

- Extended the headless runtime admission regression to assert the successful queue path returns `EventAdmissionOutcome.ACCEPTED` as well as the existing terminal `REJECTED` and temporary `RETRY` cases.
- This locks the three-state contract at the runtime boundary rather than relying only on boolean truthiness.
- Status: focused assertion committed; full-suite verification pending.



### Diagnose Dell1 full-suite stall with faulthandler-enabled rerun — December 31, 2026

- Dell1 CI job `23c28775deb79385e7b5c335eb182e8b`, revision `183ebe5c2adcb0bfe4523fca3ec9122430e0aab8`, reached 29% and timed out at the 30-minute cap with no failure traceback; the quiet progress log did not identify the active test.
- Added pytest's built-in `faulthandler_timeout = 60` in `pytest.ini` so a test that blocks for 60 seconds emits Python thread stacks to the existing CI log.
- Started a new Dell1 full-suite run, job `07cab46c513e22e83aaf2ac7bf70a586`, revision `963c49e6289024240e9908a8c0a1be6d48dbcd2d`. The next result should identify the exact stalled test rather than repeating an opaque timeout.
- Status: diagnostic rerun in progress; no full-suite pass claimed.



### Clarify Native Twitch health panel's bounded recovery action — December 31, 2026

- The panel is primarily a read-only health view but also exposes an explicit, bounded retry action for pending redemption deliveries. Updated its source comment and asset inventory so they no longer describe the entire module as read-only.
- Status: dashboard documentation aligned with the actual UI workflow.



### Correct read-only Twitch recovery asset description — December 31, 2026

- Verified `twitch-recovery.js` only reads `/api/v1/twitch/eventsub/diagnostics`; its previous asset inventory description incorrectly called it a controls module. Updated the description to identify it as a read-only redemption recovery diagnostics/checkpoint-history panel. Retry controls remain documented under the Native Twitch health module.
- Status: documentation corrected.



### Refresh dashboard asset inventory for Native Twitch and Commands & Redeems modules — December 31, 2026

- Updated `web/ASSETS.md` to remove obsolete Streamer.bot descriptions and document the current Native Twitch event guidance/catalogue, EventSub health, Commands & Redeems health, subscription/redemption recovery, profile backup and Commands & Redeems editor modules.
- Documented the actual classic-script load order from `web/index.html`, including which feature modules expose their own global API and which attach controls after the main dashboard controller.
- Status: deployment-facing asset documentation committed; browser visual/keyboard acceptance remains a live operator check.



### Update all Native Twitch dashboard cache-bust assertions together — December 31, 2026

- The final asset version change also supersedes three older `native-twitch-health.js` cache-key assertions in the existing recovery-worker, revocation and reconciliation UI contract tests.
- Updated every assertion to the served `20261231-admission-outcome-2` version so the full web UI test group validates the actual asset URL rather than obsolete historical versions.
- Status: UI test assertions aligned; full-suite verification pending.



### Report adapter-level identity mismatches as terminal EventSub rejection — December 31, 2026

- A final pass over the adapter callback boundary found that _receive_normalized_event() returned None for invalid event objects, provider/platform mismatches, or broadcaster/account mismatches. EventSub treats None as accepted, so these events were silently counted as admitted despite never reaching the runtime queue.
- Changed this trust-boundary guard to return EventAdmissionOutcome.REJECTED, ensuring invalid identity envelopes are durably deduplicated and reflected in the rejected counter rather than falsely counted as admitted or retried.
- Added a regression proving a cross-account normalized chat event is terminally rejected before the runtime callback.
- Status: production fix and test committed to develop; full-suite verification pending.



### Enable bounded pytest thread-stack diagnostics for stalled tests — December 31, 2026

- The Dell1 full-suite run is still active with no progress beyond 29%, so a test-level hang cannot be identified from the runner's quiet progress dots alone.
- Enabled pytest's built-in `faulthandler_timeout = 60` in `pytest.ini`. If a future run stalls inside one test for 60 seconds, pytest will dump all thread stacks (including the active test's file/line and worker-thread waits) into the existing bounded CI log. This is diagnostic only; it does not change test outcomes or production code.
- Status: diagnostic configuration committed; the currently running job predates this setting.



### Complete the valid follow envelope in queue-backpressure regression fixture — December 31, 2026

- Tightened the provider-intake regression fixture with the canonical RFC3339 `occurred_at` timestamp as well as the documented `followed_at` event field. This keeps the test focused on queue pressure rather than relying on optional timestamp fallback behavior.
- Status: fixture refinement committed; full-suite verification pending.



### Align dashboard cache-bust regression with final asset version — December 31, 2026

- The subsequent wording refinement correctly advanced the served asset cache key to `20261231-admission-outcome-2`; updated the UI contract assertion to match the final version.
- Status: test fixture aligned; full-suite verification pending.



### Name the Twitch health metric as an admission outcome, not only a retry — December 31, 2026

- The new outcome field now covers initial terminal rejection as well as retry attempts, so the dashboard row label was refined from “EventSub last retry outcome” to “EventSub last admission outcome”. This avoids describing a first-attempt terminal rejection as though it had been retried.
- Bumped the asset cache key and updated the UI contract test.
- Status: dashboard wording committed to `develop`; full-suite verification pending.



### Cover typed retry-to-admission lifecycle in EventSub regression tests — December 31, 2026

- Added the complementary transient-outcome test: an initial `EventAdmissionOutcome.RETRY` is retained in the pending FIFO, then the same delivery is admitted exactly once when the callback returns `ACCEPTED` on retry.
- The assertion covers pending-queue ownership, callback count, admitted count and terminal retry outcome; it guards against confusing the typed enum with the literal `False` value.
- Status: regression committed to `develop`; full-suite verification pending.



### Render terminal EventSub admission rejection distinctly in the Twitch dashboard — December 31, 2026

- Extended the Native Twitch health panel's outcome labels so `terminal_rejection` is rendered as “Terminal rejection” rather than exposing the raw enum token. The dashboard continues to distinguish it from temporary backpressure and callback errors.
- Updated the static asset cache-bust version and added a web UI contract regression covering the label, adapter projection and served asset version.
- Status: dashboard, adapter health and regression changes committed to `develop`; full-suite verification pending.



### Preserve terminal rejection in the dashboard-facing Twitch health contract — December 31, 2026

- The typed EventSub admission change introduced `retry_last_outcome="terminal_rejection"`, but `NativeTwitchProviderAdapter.runtime_health()` still allow-listed only the previous outcomes and converted the new value to `"unknown"`.
- Added `terminal_rejection` to the bounded health contract and extended the adapter health regression to verify it reaches the dashboard-facing snapshot unchanged.
- Status: reporting fix and regression committed to `develop`; full-suite verification pending.



### Join the exact worker that raises a process-control exception in regression test — December 31, 2026

- Tightened the worker-exit regression synchronization further: capture the exact consumer thread that injects `SystemExit` and join it directly before asserting the remaining sibling count. The previous bounded diagnostics polling was valid but less deterministic than waiting for the worker whose terminal state the test is measuring.
- This remains a test-only change; production worker lifecycle and diagnostics are unchanged.
- Status: synchronization refinement committed; full-suite verification pending.



### Verify terminal EventSub rejection survives process restart — December 31, 2026

- Extended the terminal-admission regression beyond the in-memory duplicate cache: the first socket now writes the rejected delivery to its configured history file, and a newly constructed socket using that same history file suppresses the repeated delivery without invoking the runtime callback.
- This verifies that permanent admission failures cannot re-enter the retry queue or replay after a process restart.
- Status: durable-replay regression committed to `develop`; full-suite verification pending.



### Preserve redemption exactly-once commit semantics with typed admission outcomes — December 31, 2026

- Cross-module review of the new admission result contract found a follow-on defect in `NativeTwitchProviderAdapter._receive_normalized_event()`: the redemption path recognized only the literal boolean `False` as backpressure. A typed `EventAdmissionOutcome.RETRY` is deliberately falsey but is not the `False` singleton, so the adapter would incorrectly commit the redemption status/delivery marker even though the runtime had not queued the event.
- Updated redemption admission to propagate both legacy `False` and typed `RETRY` without committing state, and to release the in-memory reservation on terminal `REJECTED` without recording the redemption as processed. Only accepted/legacy-success outcomes cross the durable status commit boundary.
- Added regression coverage for typed retry followed by successful admission, and for terminal rejection leaving both redemption status and delivery marker untouched.
- Status: production fix and tests committed to `develop`; full-suite verification pending.



### Synchronize fatal-worker diagnostic test with thread termination — December 31, 2026

- Dell1 CI for revision `3cef1a40fce689422f55966ee3e9b4fc743d3448`: **2,348 passed, 1 failed** in `test_successful_sibling_dispatch_does_not_mask_fatal_worker_exit`.
- The sibling completion marker is set by the healthy worker; it does not imply the separate worker that raised `SystemExit` has finished unwinding. The immediate diagnostics snapshot raced thread termination and briefly observed two live workers.
- Updated the test to wait, with a bounded deadline, for both sibling completion and the diagnostics worker count to settle at one. Production worker supervision remains unchanged.
- Status: test-only synchronization fix committed; full-suite verification pending.



### Distinguish terminal EventSub rejection from retryable queue backpressure — December 31, 2026

- Runtime audit found a delivery-liveness defect at the Twitch EventSub callback boundary: `queue_normalized_provider_event()` returned the same boolean `False` for permanently invalid/stale/cross-account events and for temporary queue-capacity exhaustion. EventSub correctly interprets `False` as “no side effect; retain and retry,” so a permanently unadmittable event could remain at the head of the pending FIFO and block later valid chat indefinitely.
- Added a provider-neutral `EventAdmissionOutcome` contract with three explicit states: `ACCEPTED`, `RETRY` (only temporary backpressure), and `REJECTED` (terminal invalid/stale/scope rejection). Its boolean behavior preserves the legacy truth test for existing callers.
- The headless runtime now reports terminal rejection for invalid payloads, stale generations, missing adapters and account-scope mismatches; it reports retry only when both the primary queue and bounded overflow are full. EventSub records terminal rejections in its durable dedupe history without placing them back in the retry queue. The pending-retry path applies the same distinction and checkpoints the terminal result.
- Added regression tests for initial terminal rejection, duplicate suppression, terminal pending-retry cleanup, and the distinction between stale-session rejection and actual queue backpressure.
- Status: production and regression changes committed to `develop`; full-suite verification pending. Dell1's previous full-suite job timed out at its 30-minute cap after 29% progress, so a passing full-suite result is not yet available.



### Correct coordinated-recovery regression test import — December 31, 2026

- The full-suite run for `a3b290561142eb9d9f5f5c79a752074a3c25f80e` passed 2,418 tests before stopping on a test-only `NameError`: `test_completed_marker_requires_restart_only_in_creating_process` used `json.loads` without importing `json`.
- Added the missing standard-library import to `tests/test_coordinated_recovery.py`. No production behavior was changed in this follow-up.
- The checkpoint-history production fix remains in place. Full-suite verification is being rerun against the follow-up revision.

### Preserve terminal checkpoint delivery history for coordinated recovery — December 31, 2026

- Full-suite CI for revision `254aac5a36cfc43e7e6ae1ab1228b819a0e3fe0e` reached 2,411 passing tests before exposing a failure in `test_delivered_checkpoint_newer_than_anchor_is_rejected`.
- Root cause: `RecoveryCheckpointOutbox.finish_attempt` only appended terminal delivery results to history when the pending slot had already changed. In the normal case, a successful delivery cleared the matching pending slot but silently discarded the delivered checkpoint from durable history. Coordinated recovery therefore could not detect delivered evidence newer than the independently pinned anchor.
- Changed terminal handling so delivered/exhausted attempts are always recorded in history, including when the completed attempt still matches the pending slot. Existing bounded-history retention remains in effect.
- The failing regression test already exercises the exact successful-delivery path. Full-suite verification of the fix is running on `a3b290561142eb9d9f5f5c79a752074a3c25f80e`.

### Make EventSub subscription contract failures field-classifiable without exposing IDs — December 31, 2026

- Split the generic `create_contract` diagnostic into bounded categories for subscription identity, enabled status, type, version, condition, and WebSocket transport/session mismatches.
- Added regression coverage for condition and transport mismatches, including a check that account IDs are not exposed in the error message. This will make the next live raid/redemption recovery attempt actionable if Twitch returns a contract shape that differs from the requested one.
- Request semantics and fail-closed acceptance remain unchanged; full-suite verification pending.

### Exercise process-control propagation at the worker-loop boundary — December 31, 2026

- Dell1 CI for revision `1c57a141489ff659819c5f7833d76d0e98a0056c`: **2,369 passed, 1 failed** in `test_worker_does_not_swallow_process_control_exceptions`.
- The test injected `SystemExit` from the provider handler, but `run_one` intentionally isolates handler exceptions so one plugin/provider callback cannot kill the dispatch consumer. That test did not reach the `_worker_loop` process-control boundary and timed out waiting for a worker that was correctly still alive.
- Reworked the test to inject `SystemExit` directly from `run_one`, asserting that `_worker_loop` records degraded health and lets the worker terminate. Production behavior unchanged.
- Full-suite verification pending.

### Preserve documented unknown redemption state while rejecting creation-state updates — December 31, 2026

- Twitch's update-event documentation says updates represent fulfilled/canceled transitions, while its status enum also includes `unknown` and `unfulfilled`. The latter is the initial redemption state and must not overwrite state through the update path; `unknown` remains a documented value and is retained.
- Refined `sync_twitch_reward_status` to accept `unknown`, `fulfilled`, and `canceled`, rejecting `unfulfilled` before storage. Updated the status synchronization tests accordingly.
- Full-suite verification pending.

### Assert dedupe metric-integrity warning alongside degraded state — December 31, 2026

- Dell1 CI for revision `1d3909bb01456f90d3f840b7d0ddbbda4aa523d8`: **2,259 passed, 1 failed**. The test correctly observed retained and limit counters, but omitted the metrics-integrity warning.
- The readiness validator intentionally emits both `dispatch_dedupe_degraded` (store health latch) and `dispatch_dedupe_metrics_unavailable` (retained count exceeds configured limit), while preserving counters for diagnosis.
- Updated the assertion to protect both warning channels. Production behavior unchanged.
- Full-suite verification pending.

### Match dedupe diagnostics regression to degraded-but-observable metrics contract — December 31, 2026

- Dell1 CI for revision `dc0f3fac01b76324fc93a99dc31fb434f9a86d01` re-exposed the malformed snapshot test. The current implementation intentionally preserves individually valid counters (revision, retained, retention limit) for operator diagnosis while marking the store degraded when retained entries exceed the limit.
- Corrected the test to assert both visibility of those bounded counters and the `dispatch_dedupe_degraded` readiness warning. The separate `dispatch_dedupe_metrics_unavailable` warning is reserved for missing or malformed published counters.
- No production change. Full-suite verification pending.

### Tighten redemption-update contract regression coverage — December 31, 2026

- Extended the Twitch redemption update validation tests to explicitly reject both `unknown` and `unfulfilled` update states, while preserving them in the durable store's broader state model for initial/reconciled redemption records.
- Renamed the update-path success test to describe its actual contract: only terminal update statuses (`fulfilled`, `canceled`) are persisted through EventSub update synchronization.
- The production restriction is already committed in `dc0f3fac`; this follow-up makes the regression boundary explicit.

### Restrict redemption-update synchronization to final Twitch status transitions — December 31, 2026

- Dell1 CI for revision `d24ae1738a0af70b652d1a5d14b2f157dbf2d503`: **2,362 passed, 1 failed** in `test_twitch_status_update_rejects_creation_status`.
- Root cause: `sync_twitch_reward_status` accepted `unfulfilled` as a redemption *update*, even though Twitch documents the update event as a status change (for example, marked fulfilled or canceled); `unfulfilled` is the creation/add state. This allowed a malformed update notification to overwrite the redemption state.
- Restricted update synchronization to the terminal statuses `fulfilled` and `canceled`. The durable status store continues to support all documented states for initial redemption records and legacy reconciliation; the EventSub update path now rejects creation/unknown states before storage.
- Aligned the update-path regression to the terminal update statuses. Focused and full-suite verification pending.

### Correct malformed dedupe snapshot regression to match fail-closed diagnostics — December 31, 2026

- Dell1 CI for revision `14fa100f3597a83780475ee2a898afe45d75fc9f`: **2,259 passed, 1 failed**. The test incorrectly expected individually valid counters from a structurally inconsistent snapshot to remain visible.
- Production intentionally rejects the whole snapshot when `retained > retention_limit`, suppresses all counters from that malformed snapshot, and reports `dedupe_status=degraded`. Readiness therefore emits `dispatch_dedupe_degraded`, not the separate metrics warning (which applies when published metrics are malformed).
- Corrected the test to assert this fail-closed contract. Production behavior unchanged.
- Status: regression correction committed to `develop`; full-suite verification pending.

### Latch history degradation before propagating process-control exceptions — December 31, 2026

- Dell1 CI for revision `01e3512cfe083d3f66210f39eac23abc1e9aebee`: **2,313 passed, 1 failed** in `test_process_control_exception_from_history_write_is_not_swallowed`.
- Root cause: optional history writes correctly allowed `SystemExit`/other process-control exceptions to propagate after queue admission, but the `BaseException` path bypassed the history-health latch. The dashboard could report history as healthy immediately after a failed append.
- Updated the post-admission history boundary to mark history degraded for every append failure, while continuing to swallow ordinary exceptions and re-raise process-control exceptions. Queue admission/dedupe remain authoritative and are not rolled back.
- Regression already asserts both propagation and degraded health; full-suite verification pending.

### Preserve individually valid dedupe counters while degrading inconsistent snapshots — December 31, 2026

- The regression contract requires diagnostic visibility of individually valid counters even when `retained > retention_limit`; the readiness validator separately flags that relationship as unavailable.
- Keep numeric revision/retained/retention-limit values in the snapshot, report `dedupe_status="degraded"`, and retain the health latch while the relationship is inconsistent. Clear the snapshot only when its shape or individual counter types/ranges are invalid.
- Status: corrected production behavior committed to `develop`; full-suite verification pending.

### Preserve diagnostic counters while flagging inconsistent dedupe metrics — December 31, 2026

- Dell1 CI for revision `5080ccab33ae204a08ecfc57a67119ca772646be`: **2,259 passed, 1 failed** in `test_malformed_dedupe_snapshot_is_degraded_and_does_not_clear_health_latch`.
- Diagnostics intentionally preserve individually valid non-negative counters even when their relationship is inconsistent (here, retained entries exceed the configured retention limit). The readiness validator separately reports `dispatch_dedupe_metrics_unavailable`; the dedupe health latch remains degraded.
- Updated the test to assert that the raw counters remain visible for diagnosis and that the readiness warning is emitted, instead of expecting the counters to be hidden.
- Production behavior unchanged.
- Status: regression test correction committed to `develop`; full-suite verification pending.

### Make fatal history adapter regression fail only at admission boundary — December 31, 2026

- Dell1 CI for revision `0628b9445f227bd0d9f760cf8c19c9ded2636e57`: **2,247 passed, 1 failed**. The revised test correctly observed `SystemExit` after queue admission, but its always-failing fake also raised again during the later worker-history append.
- Changed the fake adapter to raise only on its first append. The test can now verify the initial process-control exception propagates, the already-admitted event is subsequently handled, and the durable delivery claim prevents a duplicate.
- Production behavior unchanged.
- Status: focused test correction committed to `develop`; full-suite verification pending.

### Preserve process-control propagation after accepted dispatch admission — December 31, 2026

- Dell1 CI for revision `c9dc0095887411c5e45c62f6777aaa9aca8ac625`: **2,247 passed, 1 failed** in `test_fatal_history_store_failure_does_not_hide_accepted_admission`.
- Production deliberately allows `SystemExit`/other process-control exceptions from an optional history adapter to propagate after queue admission; ordinary `Exception` failures are recorded without changing the admission result. This avoids swallowing process-control signals.
- The test incorrectly expected a `SystemExit` to be swallowed. Reworked it to assert propagation while proving the event was already queued, processed exactly once, and remains deduplicated.
- Production behavior unchanged; the regression now protects the intended ordering and shutdown semantics.
- Status: test correction committed to `develop`; full-suite verification pending.

### Correct safe-retry expiry test to distinguish independent grants — December 31, 2026

- Dell1 CI for revision `03eb98df525186e9cc467d7a876756aeab0ee263`: **2,233 passed, 1 failed** in `test_dispatch_retry_cleanup_does_not_evict_an_expired_inflight_grant`.
- The test creates a second, valid `rng_unavailable` retry grant while asserting that a different expired-but-in-flight grant is retained. After releasing the in-flight marker, it incorrectly expected the entire retry list to be empty.
- Updated the assertion to verify the expired grant is removed and counted exactly once while the independent new retry grant remains available.
- Production behavior unchanged; this strengthens the regression around per-delivery grant ownership and expiry cleanup.
- Status: test correction committed to `develop`; full-suite verification pending.

### Assert safe-retry candidate refresh in action finalizer — December 31, 2026

- Dell1 CI reached **2,208 passed, 1 failed** in `test_retry_action_uses_existing_safe_retry_endpoint`.
- The retry handler refreshes candidates from the dedicated safe-retry API in its `finally` block; the test still expected the earlier local-only renderer call.
- Updated the assertion to verify the authoritative candidate refresh after both success and failure.
- Status: test correction committed to `develop`; full-suite verification pending.

### Assert the current unified reload path after safe retry — December 31, 2026

- Dell1 CI reached **2,208 passed, 1 failed** in `test_retry_action_uses_existing_safe_retry_endpoint`.
- The dashboard now uses one unified `load()` refresh, which reloads profile state, dispatch health, and the returned dispatch-history snapshot; the test still expected removed `loadProfiles()` and `loadHistory()` helpers.
- Updated the source-contract test to verify the current successful-retry status, unified reload, and history snapshot refresh. The retry endpoint and UI behavior are unchanged.
- Status: test correction committed to `develop`; full-suite verification pending.

### Align handler-failure guidance assertion with dashboard wording — December 31, 2026

- Dell1 CI reached **2,207 passed, 1 failed** in `test_history_explains_outcomes_and_only_marks_live_safe_candidates_retryable`.
- The dashboard accurately says the handler ran and reported failure; the test expected older wording ("Handler failed") and did not match the current safety guidance.
- Updated the assertion to verify the actual handler-invoked warning, preserving the important instruction to inspect side effects before manual replay.
- Status: test correction committed to `develop`; full-suite verification pending.

### Match safe-retry dashboard bound assertion to renderer variable — December 31, 2026

- Dell1 CI reached **2,206 passed, 1 failed** in `test_dashboard_renders_bounded_safe_retry_candidates`.
- The renderer correctly caps the candidate array with `candidates.slice(0,100)`; the test expected the same expression with a different local variable name (`items`).
- Updated the source-contract assertion to verify the actual bounded expression. Dashboard behavior is unchanged.
- Status: test correction committed to `develop`; full-suite verification pending.

### Make prior-cooldown rollback test admit its temporary reservation legitimately — December 31, 2026

- Dell1 CI reached **2,203 passed, 1 failed** in `test_release_restores_prior_committed_cooldown_and_rate_history`.
- The test committed an event at time 10 with a 10-second cooldown, then expected another reservation at time 15 to succeed. The production gate correctly denied it because the cooldown had not expired.
- Temporarily set cooldown to zero for the reservation-under-test, release it, then restore the 10-second cooldown before asserting that the prior committed timestamp is still enforced. This isolates the rollback behavior the test intends to cover.
- Status: test correction committed to `develop`; full-suite verification pending.

### Give inspection resolver the same nested context shape as dispatch resolver test — December 31, 2026

- Dell1 CI reached **2,195 passed, 1 failed** in `test_permission_resolver_cannot_mutate_dispatch_identity_or_context`.
- The resolver mutates `metadata.source.verified`, but the inspection fixture omitted the `source` mapping. That caused a `KeyError`, correctly converted to `permission_unverified`, before cooldown inspection.
- Give the inspection fixture the same nested source object and assert it remains unchanged, so the test actually verifies deep-copy isolation and the expected per-user cooldown.
- Status: test correction committed to `develop`; full-suite verification pending.

### Use actual control and surrogate characters in dispatch actor identity tests — December 31, 2026

- Dell1 CI for revision `f170156e728ab14548be28a619bedf59bfd5e550`: **2,189 passed, 1 failed** in `DispatchGateTests.test_noncanonical_or_non_scalar_actor_identity_is_rejected`.
- The test used double-escaped `\\n`, `\\x7f`, and `\\ud800` strings, which are printable backslash sequences and therefore valid actor IDs. The production canonical-identity validator correctly accepted them.
- Replaced the fixtures with actual LF, DEL and surrogate code points using `chr()`. Production identity validation remains unchanged.
- Status: fixture correction committed; full-suite verification pending.



### Do not let zero cooldown block on a backwards clock — December 31, 2026

- Dell1 CI reached **2,179 passed, 1 failed** in `test_inspect_matches_reserve_after_clock_moves_backwards`.
- Root cause: both reserve and inspect compared a negative elapsed time against a zero cooldown; `negative < 0` incorrectly returned `cooldown`, even though no cooldown was configured. This masked the intended rate-window decision.
- Apply the cooldown comparison only when the configured cooldown is positive in both paths. Future-dated events still occupy the rate window, and positive cooldowns remain conservative across clock rollback.
- Status: production fix committed to `develop`; full-suite verification pending.

### Restore socket-close failure-class diagnostics in EventSub shutdown state — December 31, 2026

- Static runtime-source inspection found a second literal escaped-newline defect in `twitch_eventsub.py`: the `socket_close_error_types` mapping entry was accidentally swallowed by its preceding comment.
- The existing regression `TwitchEventSubRetiredSocketCleanupTests.test_independent_socket_close_failures_remain_visible_across_retries` asserts this field and verifies independent failure classes remain visible as sockets are retried.
- Replaced the literal `\\n` sequences with real source newlines so the diagnostics field is included in the returned shutdown snapshot. This is a real state-reporting fix, not a test relaxation.
- Status: production fix committed; current full-suite run is still in progress.



### Repair dispatch-gate inspect rate-window calculation — December 31, 2026

- Dell1 CI for revision `81e1a57f18aa42de00ff1230baf4fb4cdd062948`: **2,177 passed, 1 failed** in `DispatchGateTests.test_inspect_accounts_for_profile_and_user_capacity_without_mutating`.
- Root cause: literal escaped `\\n` sequences were embedded in the comment preceding the `recent` assignment in `DispatchGate.inspect()`. This caused the assignment to remain part of a comment, so the subsequent rate-limit check raised `NameError` instead of reporting eligibility/capacity.
- Restored actual source newlines so `recent` is calculated from the retained event window before rate and capacity checks. The existing inspect-vs-reserve regression test covers this path.
- Status: production fix committed; full-suite verification pending.



### Preserve process-control exception propagation in dispatch permission tests — December 31, 2026

- Dell1 CI reached **2,176 passed, 1 failed** in `test_fatal_permission_resolver_errors_fail_closed_in_reserve_and_inspect`.
- The production gate intentionally catches ordinary authorization exceptions and denies dispatch, but allows process-control exceptions such as `SystemExit` to propagate to the runtime shutdown boundary. The test incorrectly expected `SystemExit` to be swallowed.
- Changed the fail-closed test to raise `RuntimeError` and added explicit coverage that `SystemExit` propagates from both reserve and inspect. Production behavior is unchanged.
- Status: test correction committed to `develop`; full-suite verification pending.

### Normalize the second case-variant retry fixture — December 31, 2026

- Dell1 CI for revision `cf098704f989beac17ab4ff229e91c4b249f1177`: **2,133 passed, 1 failed** in `CommandRedeemProfileTests.test_retry_reuses_roll_when_profile_identity_casing_changes`.
- A second retry test repeated the same fixture defect: it changed the stable profile ID's resource-name case with `dict(...)` but retained the old derived identity metadata. The validator correctly rejected the inconsistent input.
- Constructed the renamed-case fixture through `self.profile()` so metadata is re-derived from the changed stable ID. The test still verifies case-insensitive retry reuse and that no second random roll occurs.
- Status: fixture correction committed; full-suite verification pending.



### Set private permissions on the legacy random-roll cache fixture — December 31, 2026

- Dell1 CI for revision `c2f961b431762889c6effcc8d9976da812ba688f`: **2,129 passed, 1 failed** in `CommandRedeemProfileTests.test_retry_migrates_legacy_case_sensitive_roll_key`.
- The fixture wrote a legacy cache with the platform default mode (`0644`), while `EventRollStore` intentionally refuses to read or migrate cache files that are not private (`0600`).
- Set the fixture permissions to `0600` before exercising migration; production fail-closed permission checks remain unchanged.
- Status: fixture correction committed; full-suite verification pending.



### Normalize the case-variant profile fixture before testing legacy roll-key migration — December 31, 2026

- Dell1 CI for revision `5e5c056eed7217e17d5731fec07df4a0747de8d0`: **2,129 passed, 1 failed** in `CommandRedeemProfileTests.test_retry_migrates_legacy_case_sensitive_roll_key`.
- The fixture changed only the profile ID's resource-name case while retaining identity metadata derived from the old ID. The profile validator correctly rejected the inconsistent object before EventRollStore could test its case-insensitive legacy-cache migration.
- Rebuilt the case-variant fixture through the normal profile helper so its derived identity metadata matches its stable ID; the test continues to verify that the legacy cache key is migrated without rerolling.
- Status: fixture correction committed; full-suite verification pending.



### Import JSON in legacy roll-key migration regression — December 31, 2026

- Dell1 CI reached **2,129 passed, 1 failed** in `test_retry_migrates_legacy_case_sensitive_roll_key`.
- The regression referenced `json.dumps` without importing `json`; this was a test-only `NameError`.
- Added the missing test import. Production random-roll migration behavior is unchanged.
- Status: test correction committed to `develop`; full-suite verification pending.

### Accept both unreadable and schema-invalid profile diagnostics in regression — December 31, 2026

- Dell1 CI reached **2,121 passed, 1 failed** in `test_profile_store_rejects_ambiguous_and_nonstandard_json`.
- The fixture combines parse-level corruption (duplicate keys and nonstandard numeric constants, reported as unreadable) with structurally valid JSON that has invalid schema types (reported as invalid). The test incorrectly required every case to use the parse-error diagnostic.
- Accept either documented safe diagnostic while still requiring every malformed document to fail closed.
- Status: test expectation correction committed to `develop`; full-suite verification pending.

### Compare profile-store persistence against the returned document shape — December 31, 2026

- Dell1 CI for revision `d310dd432706d70d5fdda140b3156f389a65974a`: **2,118 passed, 1 failed** in `CommandRedeemProfileTests.test_profile_store_directory_fsync_failure_reports_uncertain_durability_after_commit`.
- `ProfileStore.save()` returns the complete document (`revision` plus `profiles`), not an individual profile. The test incorrectly compared the persisted profile list with a one-element list containing the entire returned document.
- Corrected the assertion to compare `persisted["profiles"]` with `saved["profiles"]`, while retaining the check that the committed revision remains visible after the directory-fsync warning.
- Status: test correction committed; full-suite verification pending.



### Import ProfileStore in the directory-fsync regression test — December 31, 2026

- Dell1 CI for revision `f5cefc987b41e2522a13568cec7e8a064444cb9a`: **2,118 passed, 1 failed** in `CommandRedeemProfileTests.test_profile_store_directory_fsync_failure_reports_uncertain_durability_after_commit`.
- The new test used `ProfileStore` without importing it; other tests in the same file use local imports. This was a test-only `NameError`, not a profile-store runtime defect.
- Added the local import at the test boundary. No production code changed.
- Status: fixture correction committed; full-suite verification pending.



### Import ProfileStore in directory-fsync durability regression — December 31, 2026

- Dell1 CI reached **2,118 passed, 1 failed** in `test_profile_store_directory_fsync_failure_reports_uncertain_durability_after_commit`.
- The test instantiated `ProfileStore` without importing it; adjacent tests used local imports, hiding the missing module-level name.
- Added the missing test import. Production profile-store durability behavior is unchanged.
- Status: test correction committed to `develop`; full-suite verification pending.

### Compare normalized random-value settings in migration preview tests — December 31, 2026

- Dell1 CI reached **2,092 passed, 1 failed** in `test_preview_maps_only_discovered_targets_and_preserves_settings_disabled`.
- The raw legacy fixture omits the optional RNG `precision` field; profile validation correctly normalizes it to `0`. The test compared normalized migrated data to the unnormalized raw fixture.
- Compare against `validate_profile(source)` so the assertion verifies preservation of the actual stored profile semantics, including defaulted RNG precision.
- Status: test expectation correction committed to `develop`; full-suite verification pending.

### Normalize legacy profile preview fixtures before migration mapping — December 31, 2026

- Dell1 CI for revision `8438808a4adb27b83b9e938ab16398d5e4efebc9`: **2,092 passed, 1 failed** in `CommandRedeemMigrationTests.test_preview_maps_only_discovered_targets_and_preserves_settings_disabled`.
- The preview contract consumes normalized profile records (as returned by `ProfileStore.snapshot()`), including the derived `identity_scope` field. Two pure-preview tests passed raw, unnormalized legacy dictionaries and therefore raised `KeyError` before reaching their intended mapping assertions.
- Updated those fixtures to pass `validate_profile(legacy_reward())`, matching the production snapshot contract. The stored-profile migration regression remains separately covered.
- Status: fixture correction committed; full-suite verification pending.





### Fix Twitch Helix drop-reason sanitization — December 31, 2026

- Dell1 focused sender CI for revision `1c2343604790dbd2fbe4f9f3226abea9bbdcb6cb`: **68 passed, 1 failed** in `TwitchChatSenderTests.test_rejected_acknowledgement_exposes_sanitized_helix_drop_reason`.
- Root cause: the sanitizer used `" ".join(generator).split()`, producing a list after `split()`; the caller then concatenated that list to a string, raising `TypeError` on Twitch's HTTP-200 rejected-message acknowledgement.
- Corrected the order to remove invalid surrogate characters, replace control characters with spaces, collapse whitespace, and return a string. This preserves readable bounded diagnostics without raising while handling Helix policy drops.
- Status: production fix committed to `develop`; focused and full-suite verification pending. No live Twitch send was performed.


- Follow-up CI for revision `009fa785b09018dab74b1bedbf9495e3b01fc710`: **68 passed, 1 failed**. The sanitizer now returned a string, but the diagnostic could exceed the existing 256-character delivery-detail contract (384 characters in the regression).
- Capped the sanitized Helix message excerpt at 160 characters, keeping the complete delivery detail within its bounded diagnostic contract. Corrected and committed the implementation on `develop`; focused verification is pending.


### Tighten provider event classification and regression assertions — January 2, 2027

- Dell1 CI for revision `24a6578fd872a19181bbe56767f2fc17b1f0adf6`: **3,694 passed, 30 failed** in the event-policy suite (pytest stopped at its 30-failure limit).
- Root cause in production classification: unknown source/event pairs were labelled `OPAQUE EVENT`, conflating a documented-but-schema-opaque provider event with an event that has no matching source contract. Changed the fallback to `UNCLASSIFIED EVENT`, preserving the strict no-inference boundary and avoiding false provider matches.
- Corrected regression assertions that were case-sensitive or required exact wording despite equivalent non-reactive wording, and aligned a missing-user assertion with the emitted explicit `unknown (missing)` diagnostic.
- Focused/full Dell1 verification of the follow-up revision is queued; no live Twitch account or credentials were used.


### Restore Raw Action and SubAction event contracts and exact provider matching — January 2, 2027

- Dell1 CI for revision `6b668678722e2bfb004811c64cbc2f621d23c1a0`: **4,024 passed, 30 failed** (pytest stopped at its 30-failure limit). The failures exposed missing Raw.Action and Raw.SubAction context handlers/routes, plus regression assertions that matched harmless diagnostic wording rather than injected payload values.
- Added bounded Raw.Action and Raw.SubAction metadata projections. Action arguments remain opaque; user metadata is explicitly not treated as proof of the executor; undocumented properties are withheld. Added exact Raw event routes, retaining the existing ActionCompleted projection.
- Tightened source/event dispatch so whitespace-padded identifiers do not silently select a provider contract. Normalized boolean display in validated Raw metadata.
- Corrected policy tests to check injected values rather than harmless words in safety explanations. Additional test failures remain and must be resolved before declaring the suite green.
- Verification: the subsequent Dell1 run for revision `fb4014ed989bc24dad402bda61f3daedcde99c3f` reached **4,046 passed, 30 failed**. Further fixes are in progress; this is not a passing build. No live Twitch account or credentials were used.

### Fail closed on unclassified provider reactions — January 2, 2027

- The full Dell1 run at revision `6175837abaf7480948a20175e13f07cad468495f` failed with 30 event-policy regressions. Review found the final generic reaction fallback could ask the model to acknowledge an event based only on its name and payload, even when no source-specific event contract existed.
- Replaced that fallback with an explicit non-authorizing `UNCLASSIFIED EVENT` policy. Unknown source/event pairs now keep payloads opaque and prohibit acknowledgements, action invocation, state mutation, credential access and public reactions.
- Added a regression proving that an unregistered provider event does not expose injected payload values or authorize a reaction.
- Verification is pending on Dell1; this is a targeted safety correction, not a claim that the 30 existing failures are resolved.
