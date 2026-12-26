# Core sub-action parity matrix (initial pass)

**Reference:** `data/reference/sub_actions.core.index.json` (82 Core documentation records; archive reviewed 2026-12-23).  
**Scope:** Core sub-actions only. All 82 Core documentation keys are crosswalked below. This remains a source-to-native disposition matrix, not proof of exact serialization/runtime parity; active Twitch and OBS trigger review remains outstanding.

## Interpretation

- A documentation entry is not an executable contract. Names and documentation keys do not establish serialized fields, defaults, argument names or exact runtime behavior.
- “Native analogue” means this repository has a broadly related native action type/executor. It does **not** mean compatible serialization or behavior has been demonstrated.
- “No verified native mapping” means no direct supported native executor was identified in the current action-definition allowlist and built-in executor registry. It must remain unavailable/unsupported rather than silently succeeding.
- The current native definition types and built-in executor registry are separate boundaries; group/condition are handled by the execution engine, while registered executor types are installed by `action_service.py`.

## Matrix

| Documentation key | Reference title | Current native disposition |
|---|---|---|
| `core/action-queues/clear-action-queue` | Clear Action Queue | `queue.clear` — cancels pending jobs in the selected queue (or all queues); running jobs are not interrupted. Native analogue only; upstream blocking/clear edge semantics remain unverified. |
| `core/action-queues/set-action-queue-blocking-state` | Set Action Queue Blocking State | `queue.set_blocking_state` — Enabled/Disabled/Toggle per existing named queue; blocking queues start no new job while any job in that queue is running, retaining pending work. Native analogue; upstream runtime acceptance remains open. |
| `core/action-queues/set-action-queue-pause-state` | Set Action Queue Pause State | `queue.pause` / `queue.resume` — pause or resume admission to worker execution for a named queue (or all queues); already-running jobs continue. Native analogue only; exact upstream state semantics remain unverified. |
| `core/actions/get-action-group-state` | Get Action Group State | `action.get_group_state` — emits 0 (all disabled), 1 (all enabled), or 2 (mixed), plus enabled/disabled action ID arrays. Native analogue; exact group identity parity remains unverified. |
| `core/actions/get-action-state` | Get Action State | `action.get_state` — emits a boolean enabled state for a selected action ID. Native analogue; source selector serialization remains unverified. |
| `core/actions/run-action` | Run Action | `action.run` — inline mode returns child-local variables after successful completion; independent mode admits the selected action snapshot to its configured queue and returns immediately with an isolated context. Child arguments remain isolated. Source selector/import mapping remains open. |
| `core/actions/set-action-group-state` | Set Action Group State | `action.set_group_state` — enables, disables, or toggles each action in an exact named group in one atomic revision write. Native analogue; upstream group selector semantics remain unverified. |
| `core/actions/set-action-state` | Set Action State | `action.set_state` — enables, disables, or toggles one action ID and synchronizes both enabled flags in one revision write. Native analogue; source selector serialization remains unverified. |
| `core/actions/set-sub-action-state` | Set Sub-Action State | `action.set_subaction_state` — enables, disables or toggles one identified sub-action in a parent action, including nested branches; changes persist atomically. Native analogue; imported selector serialization and in-flight snapshot effects remain unverified. |
| `core/actions/set-sub-action-weight` | Set Sub-Action Weight | `action.set_subaction_weight` — sets the selected sub-action's integer weight (1–1,000,000), persisted atomically; consumed by random groups. Native analogue; upstream numeric precision and selection semantics remain unverified. |
| `core/arguments/set-argument` | Set Argument | `argument.set` — implemented as a bounded JSON assignment to the current invocation argument frame; nested action frames are isolated. Native analogue only; upstream serialization and exact compatibility remain unverified. |
| `core/commands/get-command-group-state` | Get Command Group State | No verified native mapping; unsupported for compatibility claims. |
| `core/commands/get-command-state` | Get Command State | No verified native mapping; unsupported for compatibility claims. |
| `core/commands/get-commands` | Get Commands | No verified native mapping; unsupported for compatibility claims. |
| `core/commands/set-command-group-state` | Set Command Group State | No verified native mapping; unsupported for compatibility claims. |
| `core/commands/set-command-state` | Set Command State | No verified native mapping; unsupported for compatibility claims. |
| `core/csharp/execute-csharp-code` | Execute C# Code | No verified native mapping; unsupported for compatibility claims. |
| `core/csharp/execute-csharp-method` | Execute C# Method | No verified native mapping; unsupported for compatibility claims. |


**2026-12-25 deterministic replay mapping:** `random.number`, random `delay`, and `file.read_random_line` use the invocation-scoped random source. Production uses `SystemRandom`; offline replay supplies an isolated seeded `Random` stream per admitted action. Randomized group selection remains excluded from execution replay. This enables deterministic replay of these primitives but does not establish exact upstream random-distribution or selection parity.
| `core/delay` | Delay | `delay` — fixed or random inclusive integer millisecond wait (`random=true`, `to_milliseconds` upper bound); cancellation-aware and bounded by the shared execution deadline. Native analogue; fractional duration and exact source serialization remain unverified. |
| `core/file-io/file-exists` | File Exists | file.exists — implemented sandboxed boolean check under data/action-files; variable defaults to fileExists. Not compatible with arbitrary host paths. |
| `core/file-io/folder-exists` | Folder Exists | folder.exists — implemented sandboxed boolean check under data/action-files; variable defaults to folderExists. Not compatible with arbitrary host paths. |
| `core/file-io/read-lines-from-file` | Read Lines From File | `file.read_lines` — sandboxed UTF-8 array plus indexed `<variable_name>0...N` values, with `lineCount`/`fileFound`; 1 MB / 10000-line bounds. Native analogue; upstream naming/defaults and coercion edge cases remain unverified. |
| `core/file-io/read-random-line-from-file` | Read Random Lines From File | `file.read_random_line` — sandboxed random line(s), indexed `<variable_name>0...N` value variables and matching zero-based `<variable_name>Number0...N` variables; uses the invocation-scoped seeded RNG in deterministic offline replay; production uses a cryptographic source. Native analogue; exact random-selection semantics remain unverified. |
| `core/file-io/read-specific-line-from-file` | Read Specific Line From File | `file.read_line` — sandboxed 1-based line lookup; defaults to `line`, supports optional `%variable%` interpolation/auto-typing and a configurable `fileFound` boolean. Missing files set `fileFound=false`; an existing file with an out-of-range line sets `fileFound=true` and fails the step. Native analogue; arbitrary host paths remain unsupported. |
| `core/file-io/write-to-file` | Write To File | `file.write` — sandboxed UTF-8 replace/append, bounded to 1 MB; not offline-safe. |
| `core/file-tail/set-file-tail-state` | Set File Tail State | `action.set_file_tail_state` — Enabled/Disabled/Toggle for a uniquely identified native `file.tail` trigger; sandboxed watcher uses pinned descriptor-relative traversal and bounded line delivery. Native analogue; exact upstream selector/serialization parity and runtime acceptance remain open. |
| `core/globals/clear-non-persisted-globals` | Clear Non-Persisted Globals | `global.clear_non_persisted` clears ephemeral application globals; persisted values and user globals are untouched. Native analogue only. |
| `core/globals/clear-non-persisted-user-globals` | Clear Non-Persisted User Globals | `global.clear_non_persisted_user` clears ephemeral user globals; persisted user values are untouched. Native analogue only. |
| `core/globals/global-get` | Get Global Variable | `global.get` reads application/user and persisted/ephemeral values into an execution variable; supports optional found flag and create-if-missing default. User scope requires platform + broadcaster account + immutable actor ID. Native analogue only. |
| `core/globals/global-set` | Set Global Variable | `global.set` atomically sets/increments/decrements application or user values in persisted or ephemeral storage. User scope requires platform + broadcaster account + immutable actor ID. Native analogue only. |
| `core/logic/break` | Break | `logic.break` — implemented as successful termination of the current action; remaining steps and descendants are recorded as skipped. Native analogue only; serialized compatibility remains unverified. |
| `core/logic/get-input` | Get Input | `input.get` pauses the current bounded action worker for an authenticated dashboard response; supports text, finite number, boolean and choice values, execution-local output/success variables, timeout, cancellation, dismissal and operator-disconnect handling. | Native analogue only; exact upstream prompt fields, output naming, cancel semantics and serialization remain unverified. Secret/password input is intentionally not exposed because action variable/history semantics are not yet classified for secret data. |
| `core/logic/get-random-number` | Get Random Number | `random.number` — both inclusive integer Between and Next Float modes are implemented. Integer mode writes `randomNumber`/`random_number`; float mode writes `randomFloat` and rounded integer `randomPercent`; an optional configured variable receives the selected value. Native analogue; exact source argument serialization, default bounds and percentage rounding acceptance remain open. |
| `core/logic/if-else` | If / Else | `condition` — Native conditional branch exists; upstream condition/config semantics not parity-verified. |
| `core/logic/loop-break` | Loop Break | `logic.loop-break` — exits only the nearest active lexical While frame; parent action continues. Outside-loop use fails closed. Native analogue only; serialized contract remains unverified. |
| `core/logic/loop-continue` | Loop Continue | `logic.loop-continue` — skips the remainder of the current iteration and re-evaluates the nearest active While condition. Outside-loop use fails closed. Native analogue only; serialized contract remains unverified. |
| `core/logic/switch` | Switch | `logic.switch` with typed `logic.case` branches and optional final `logic.default`; exact type-sensitive matching, first match only, bounded by shared nesting/step/deadline limits. Native analogue only; upstream comparison/serialization parity remains unverified. |
| `core/logic/while` | While | `logic.while` — implemented with live variable/argument comparison, bounded 1–1,000 iteration cap, shared deadline/step/cancellation budgets and nested child execution. Native analogue only; upstream auto-type and exact comparison contract remain unverified. |
| `core/midi/control-change` | Control Change | No verified native mapping; unsupported for compatibility claims. |
| `core/midi/generic-event` | Generic Event | No verified native mapping; unsupported for compatibility claims. |
| `core/midi/note-on` | Note On | No verified native mapping; unsupported for compatibility claims. |
| `core/misc/comment` | Comment | `comment` — persisted editor-only annotation excluded from execution budgets, progress and execution history; optional native presentation color is supported as a strict `#RRGGBB` editor accent. This is a native extension only: upstream Color serialization/meaning remains unverified. |
| `core/misc/log` | Log | `log.write` — supports Verbose (custom level 5), Debug, Information, Warning and Error through the application `native_actions` logger. Native analogue only; log destination/configuration behavior remains different from Streamer.bot files. |
| `core/network/fetch-url` | Fetch URL | No verified native mapping; unsupported for compatibility claims. |
| `core/network/udp-broadcast` | UDP Broadcast | No verified native mapping; unsupported for compatibility claims. |
| `core/points/admin/get-points-definition` | Get Points Definition | `points.definition.get` — returns the selected durable definition as `pointsDefinition` plus name, currency and starting-balance variables. Native analogue only; selector inventory and exact output naming remain open. |
| `core/points/admin/reset-points-definition` | Reset Points Definition | `points.definition.reset` — explicitly confirmed atomic reset of the definition's starting balance and every materialized user balance to zero; retains historical ledger entries and reports affected user count. Native analogue only; exact upstream treatment of multipliers and unmaterialized users remains unverified. |
| `core/points/bulk/award-points-to-all` | Award Points to All | No verified native mapping; unsupported for compatibility claims. |
| `core/points/groups/award-points-to-group` | Award Points to Group | `points.award_group` — atomically awards a bounded (1–1000) application membership group, restricted to the exact provider/platform/account of the current verified invocation; rejects mixed-account groups and capacity/overflow before publishing; supports integer or variable amount and reports recipient count. Native analogue only; Core multiplier application remains unsupported pending verified precedence/rounding semantics. |
| `core/points/groups/get-group-multiplier` | Get Group Multiplier | `points.group_multiplier.get` — reads the definition/group multiplier into a configurable variable (default `groupMultiplier`). Native analogue only; multiplier application precedence remains open. |
| `core/points/groups/remove-group-multiplier` | Remove Group Multiplier | `points.group_multiplier.remove` — removes the persisted multiplier override for a definition/group pair. Native analogue only; exact default/absence semantics remain open. |
| `core/points/groups/set-group-multiplier` | Set Group Multiplier | `points.group_multiplier.set` — stores a finite multiplier from 0 to 1000 for a definition/group pair. Native analogue only; multiplier application precedence remains open. |
| `core/points/leaderboards/get-points-leaderboard` | Get Points Leaderboard | `points.leaderboard` — deterministic points-descending/platform/user-ID tie ordering with bounded count (1–100) and offset; writes `pointsLeaderboard` and `pointsLeaderboardCount`. Native analogue only; exact Core serialization and privacy policy remain open. |
| `core/points/user/award-points` | Award Points | `points.award` — durable integer balance credit scoped by definition/platform/immutable user ID; optional variable interpolation; final safety interlock and bounded ledger. Native analogue only; multipliers, source metadata and exact output semantics remain open. |
| `core/points/user/check-points` | Check Points | `points.check` — reads the durable balance, compares a required integer amount and writes the balance/success result; configurable break-on-failure. Native analogue only; exact output/threshold semantics remain open. |
| `core/points/user/delete-points` | Delete Points | `points.delete` — atomically sets the selected user's balance to zero and records the delta. Native analogue only; exact deletion/default-balance semantics remain open. |
| `core/points/user/get-points` | Get Points | `points.get` — reads durable balance by definition/platform/immutable user ID and writes a configurable output variable (default `userPoints`). Native analogue only; missing-user/default and exact output semantics remain open. |
| `core/points/user/get-user-multiplier` | Get User Multiplier | `points.user_multiplier.get` — reads the definition/platform/immutable-user scoped multiplier into a configurable variable (default `userMultiplier`). Native analogue only; exact effective multiplier semantics remain open. |
| `core/points/user/reset-user-points` | Reset User Points | `points.reset` — atomically resets the selected user's balance to zero and records the delta. Native analogue only; exact output semantics remain open. |
| `core/points/user/set-points` | Set Points | `points.set` — atomically sets a non-negative integer balance and records the balance delta in the durable ledger. Native analogue only; exact output/authorization semantics remain open. |
| `core/points/user/spend-points` | Spend Points | `points.spend` — atomically debits a non-negative integer amount; insufficient balances fail without mutation, set `success=false` and preserve the current balance output. `break_on_failure` defaults true; when false, the action continues after an insufficient-balance result. Other validation, storage and safety failures still fail the step. Native analogue only; exact upstream output semantics remain open. |
| `core/points/user/transfer-points` | Transfer Points | `points.transfer` — atomically debits and credits two platform-qualified immutable user IDs in one persisted transaction; rejects self-transfer and insufficient funds. Native analogue only; exact output naming and authorization semantics remain open. |
| `twitch/followers/get-follower-count` | Get Follower Count | `twitch.channel.follower_count` — reads only the aggregate total through the broadcaster-owned user grant with `moderator:read:followers`; no follower identities are requested or retained. Native analogue. |\n| `twitch/followers/get-latest-follower` | Get Latest Follower | `twitch.channel.latest_follower` — reads the newest follower record through the broadcaster-owned grant and publishes only user ID, login, display name and follow timestamp into execution-local variables. Native analogue; exact Core serialization/output-name parity remains unverified. |
| `twitch/followers/get-follow-age-info-for-target` | Get Follow Age Info for Target | `twitch.channel.follow_age` — resolves the invoking user, first command input token or named variable to a Twitch user ID; queries the broadcaster-owned follower grant and publishes follow state, followed-at timestamp, elapsed totals, human-readable ages and calendar components. Native analogue; exact legacy variable naming and calendar presentation parity remain unverified. |
| `core/points/user/update-points` | Update Points | `points.update` — atomically applies a signed integer delta, rejecting negative resulting balances and overflow. Native analogue only; multiplier policy and exact output semantics remain open. |
| `core/quotes/add-quote` | Add Quote | `quote.add` — durable bounded quote creation with monotonic stable IDs and caller metadata from execution arguments; outputs `success`, `quoteTime`, `quoteId`, `quoteUserId`, `quoteUser`, `quotePlatform`, `quoteGame` and `quote`. Native analogue; exact provider attribution fields and locale date formatting remain open. |
| `core/quotes/delete-quote` | Delete Quote | `quote.delete` — deletes one existing positive numeric ID without reindexing; outputs `success`, `quoteId` and `error`. Definition requires exact `DELETE QUOTE` confirmation; editor exposes a destructive checkbox/warning and execution rechecks the final runtime safety interlock. Native analogue only; upstream authorization and exact serialization semantics remain open. |
| `core/quotes/get-quote-count` | Get Quote Count | `quote.count` — reads the current durable collection count into `quoteCount`; count is independent of the highest stable ID. Native analogue. |
| `core/quotes/get-quote` | Get Quote | `quote.get` — random or specific-ID retrieval; writes timestamp/date, ID, author ID/name, platform, game and text variables. When no quote matches, clears every quote output and sets `hasResult=false`, preventing stale values from a prior lookup in the same invocation. Native analogue; exact locale date formatting remains open. |
| `core/signals/send-local-signal` | Send Local Signal | `signal.send` — bounded in-process FIFO signal publication with optional full invocation-argument transfer, explicit additional JSON arguments, optional queue-before-waiter behavior, 1,000 total / 100 per-name retained-message limits and 30-second TTL. Native analogue; exact upstream argument-list editor semantics remain open. |
| `core/signals/wait-for-local-signal` | Wait for Local Signal | `signal.wait` — FIFO wait by name with a millisecond timeout capped at 30,000, cancellation polling and optional overwrite protection; received argument keys become execution variables. Delivery writes `signalTimeout=false`, `hasResult=true` and `signalName`; timeout writes only `signalTimeout=true` and aborts the action. Broker is process-local and clears on shutdown. Native analogue; exact upstream argument-list/collision semantics remain open. |
| `core/sounds/play-sound-from-folder` | Play Sound From Folder | No verified native mapping; unsupported for compatibility claims. |
| `core/sounds/play-sound` | Play Sound | No verified native mapping; unsupported for compatibility claims. |
| `core/sounds/stop-all-sound-playback` | Stop All Sound Playback | No verified native mapping; unsupported for compatibility claims. |
| `core/sounds/stop-sound-playback` | Stop Sound Playback | No verified native mapping; unsupported for compatibility claims. |
| `core/system/keyboard-press` | Keyboard Press | No verified native mapping; unsupported for compatibility claims. |
| `core/system/run-a-program` | Run a Program | No verified native mapping; unsupported for compatibility claims. |
| `core/system/toast-notification` | Toast Notification | No verified native mapping; unsupported for compatibility claims. |
| `core/timers/set-timer-state` | Set Timer State | `action.set_timer_state` — Enabled/Disabled/Toggle for one `timer.interval` trigger by stable parent action ID + trigger ID. Definition-store revision updates are observed by the timer scheduler; disabling drops the timer, re-enabling starts a fresh full interval. Native analogue; exact upstream selection/serialization and live scheduling acceptance remain open. |
| `core/triggers/custom-event-trigger` | Trigger Custom Event | `event.custom` plus `custom.event` trigger — dispatches bounded local named events through the normalized event router; optional `%name%` replacement resolves execution variables before action arguments; exact-name matching and eight-level recursion guard. Native analogue only; Streamer.bot custom-code integration and exact imported argument serialization remain unsupported/unverified. |
| `core/triggers/set-trigger-state` | Set Trigger State | `action.set_trigger_state` — enable/disable/toggle a trigger by stable parent action ID + trigger ID; revisioned definition-store write and editor selector. Native analogue; exact upstream serialized contract and live scheduler acceptance remain unverified. |
| `core/users/clear-users-from-group` | Clear Users From Group | `membership.group.clear` — clears an application-owned provider-neutral membership group by stable group ID, requires the literal confirmation `CLEAR GROUP MEMBERS`, and emits removed-count outputs. Native analogue only: this does not mutate imported Streamer.bot-managed groups, and source selector/editor serialization parity remains open. |
| `core/voice-control/set-voice-control-command-state` | Set Voice Control Command State | No verified native mapping; unsupported for compatibility claims. |
| `core/voice-control/set-voice-control-command` | Set Voice Control Command | No verified native mapping; unsupported for compatibility claims. |

## Initial findings

Follow-up contract reviews are recorded in [`CORE_SUBACTION_CONTRACT_GAPS.md`](CORE_SUBACTION_CONTRACT_GAPS.md), [`CORE_CONTROL_PLANE_CONTRACT_GAPS.md`](CORE_CONTROL_PLANE_CONTRACT_GAPS.md), [`CORE_FILE_GLOBAL_CODE_CONTRACT_GAPS.md`](CORE_FILE_GLOBAL_CODE_CONTRACT_GAPS.md) and [`CORE_CONTROL_FLOW_INPUT_CONTRACT_GAPS.md`](CORE_CONTROL_FLOW_INPUT_CONTRACT_GAPS.md), plus [`CORE_MIDI_NETWORK_CONTRACT_GAPS.md`](CORE_MIDI_NETWORK_CONTRACT_GAPS.md), [`CORE_POINTS_REWARDS_CONTRACT_GAPS.md`](CORE_POINTS_REWARDS_CONTRACT_GAPS.md), [`CORE_QUOTES_SIGNALS_SYSTEM_CONTRACT_GAPS.md`](CORE_QUOTES_SIGNALS_SYSTEM_CONTRACT_GAPS.md) and [`CORE_VOICE_CONTROL_CONTRACT_GAPS.md`](CORE_VOICE_CONTROL_CONTRACT_GAPS.md). The five initial candidates are only partial conceptual analogues; the 15 control-plane entries and 13 file/global/custom-code entries have no exact native matches. Four control-flow/input entries still have no exact or partial behavioral matches; Break, Loop Break, Loop Continue, While, Switch, Comment and Get Input now have native analogues, with exact upstream behavior unverified. Per-queue pause/resume is only a low-level partial capability. No source-compatible or behaviorally verified parity is claimed.

- Reference inventory: **82** Core sub-actions.
- Entries with a broad native analogue in the current matrix: **59** (source/behavior compatibility remains unverified).
- Entries with no verified direct native mapping: **23**.
- This matrix intentionally does not mark any entry “compatible” or “behaviorally verified”.
- Core actions involving arbitrary C# execution, process launch, keyboard input, network/UDP, file writes, points/economy, timers, queues, audio, MIDI, globals and local signals require individual threat, permission, capability and contract review before native support is considered.

## Next audit steps

1. Extract the corresponding source-page metadata and original archive paths for each candidate; preserve provenance and extraction confidence.
2. Compare candidate parameter/output-variable contracts with the native definition schema and executor implementation.
3. Add explicit supported/partial/unsupported capability states to the editor palette; never imply that documentation presence means executable support.
4. Extend the same audit to active-scope Twitch/OBS sub-actions and the Core/Twitch/OBS trigger catalogue.
5. Keep compatibility claims blocked until deterministic fixtures and controlled acceptance verify semantics.

## Evidence limitations

This pass inspected the current Core index and the current native definition/executor boundaries. It did not execute reference code, inspect all 82 individual source pages, run tests, or perform live acceptance. The five analogue mappings are hypotheses for focused contract review, not parity assertions.


### Additional Core contract audit — quotes, signals and host operations

Reviewed 17 Core pages covering quotes, local signals, audio playback, desktop/system operations, timer state, trigger operations and user groups. Added [`CORE_QUOTES_SIGNALS_SYSTEM_CONTRACT_GAPS.md`](CORE_QUOTES_SIGNALS_SYSTEM_CONTRACT_GAPS.md). No exact native sub-action matches were identified. The native interval scheduler is related to, but not equivalent to, Set Timer State; native event triggers do not provide generic custom-event dispatch or trigger-state mutation. The user-group reference is marked work-in-progress and has no usable contract. Host process/keyboard/audio/notification capabilities require explicit capability boundaries and must not be approximated with unrestricted execution shortcuts. No runtime code changed and no tests were run.


### Core voice-control contract audit

Reviewed the two Core voice-control sub-action pages (Set Voice Control Command and Set Voice Control Command State) and both voice-control trigger pages (Command and Dictation). Added [`CORE_VOICE_CONTROL_CONTRACT_GAPS.md`](CORE_VOICE_CONTROL_CONTRACT_GAPS.md). No native voice-command registry, speech-recognition engine, microphone input service, dictation event source or confidence/alternate-phrase context was identified. Chat command triggers are not speech-trigger equivalents. Documented optional host capability, consent, privacy, matching, confidence, event and testing requirements. No runtime code changed and no tests were run.


### Twitch moderation sub-action contract audit

Reviewed all 16 Twitch moderation reference pages and added [`TWITCH_MODERATION_SUBACTION_CONTRACT_GAPS.md`](TWITCH_MODERATION_SUBACTION_CONTRACT_GAPS.md). Native action definitions include timeout/ban/unban and a dedicated HTTP transport exists, but the action engine explicitly is not wired to provider HTTP or event delivery. Therefore no end-to-end native moderation action is claimed. Moderator/VIP membership, chat modes, shoutout, shield mode, untimeout and warn remain absent from the inspected native action catalogue. Target resolution, output variables, scopes, audit and unknown-outcome requirements are documented. No runtime code changed and no tests were run.


### Twitch channel sub-action contract audit

Reviewed the five Twitch channel reference pages (six operations) and added [`TWITCH_CHANNEL_SUBACTION_CONTRACT_GAPS.md`](TWITCH_CHANNEL_SUBACTION_CONTRACT_GAPS.md). No native viewer-count, clip, stream-marker, branded-content, channel-category or title action/transport was identified. Raid event viewer counts are not current concurrent viewer counts. Documented broadcaster identity, scopes, freshness, canonical game-ID, side-effect ambiguity, output-variable and executor acceptance requirements. No runtime code changed and no tests were run.


### Twitch advertising sub-action contract audit

Reviewed all four Twitch advertising reference pages and added [`TWITCH_ADVERTISING_SUBACTION_CONTRACT_GAPS.md`](TWITCH_ADVERTISING_SUBACTION_CONTRACT_GAPS.md). No native ad schedule, pre-roll, commercial or snooze action/transport was identified. Documented duration validation, distinct advertising authorization, output freshness, broadcaster identity and ambiguous side-effect handling. Verify current provider endpoint/scope contracts before implementation. No runtime code changed and no tests were run.


### Twitch polls and predictions contract audit

Reviewed ten Twitch poll/prediction sub-action pages and ten lifecycle trigger pages. Added [`TWITCH_POLLS_PREDICTIONS_CONTRACT_GAPS.md`](TWITCH_POLLS_PREDICTIONS_CONTRACT_GAPS.md). No native poll/prediction action definitions or EventSub trigger types/normalizers/subscriptions were identified in the inspected source. Documented missing create inputs, choice encoding, duration units, lifecycle distinctions, authorization, state reconciliation and event deduplication. No runtime code changed and no tests were run.


### Twitch follower sub-action contract audit

Reviewed all three follower lookup reference pages and added [`TWITCH_FOLLOWER_SUBACTION_CONTRACT_GAPS.md`](TWITCH_FOLLOWER_SUBACTION_CONTRACT_GAPS.md). No native follow-age, follower-count or latest-follower query action/transport was identified. Existing `channel.follow` v2 EventSub subscription, notification normalization and trigger configuration provide partial event infrastructure only; end-to-end execution remains unproven. Documented identity, authorization, freshness, age calculation, outputs and deduplication requirements. No runtime code changed and no tests were run.


### Twitch subscriber sub-action and trigger audit

Reviewed both subscriber lookup actions and eight subscription lifecycle trigger pages. Added [`TWITCH_SUBSCRIBER_SUBACTION_TRIGGER_CONTRACT_GAPS.md`](TWITCH_SUBSCRIBER_SUBACTION_TRIGGER_CONTRACT_GAPS.md). Existing EventSub subscription ingestion and generic subscription trigger configuration are partial support only. No native latest-subscriber/count query actions were identified; dedicated gift-bomb aggregation, upgrade/pay-it-forward classifications and sub-counter rollover remain unestablished. Documented typed event mapping, authorization, points/count semantics, deduplication and end-to-end routing requirements. No runtime code changed and no tests were run.


## Twitch Channel Points rewards

See `reference-material/TWITCH_REWARD_SUBACTION_CONTRACT_GAPS.md` for the 17-page reward sub-action audit. Redemption EventSub intake is a partial native foundation; reward discovery/info, reward mutations, redemption status changes and counter operations have no verified native executor mapping. Configure/group behavior needs application-owned semantics. No parity or live acceptance is claimed.


## Twitch user sub-actions

See `reference-material/TWITCH_USER_SUBACTION_CONTRACT_GAPS.md` for the five-operation audit. Basic Helix identity lookup is a partial foundation only. User profile enrichment, broadcaster information, authoritative present-viewer data, random-user selection and team lookup have no verified native executor mapping. EventSub chat activity must not be presented as a live presence roster.


## Twitch charity and Guest Star

See [`TWITCH_CHARITY_GUEST_STAR_SUBACTION_CONTRACT_GAPS.md`](TWITCH_CHARITY_GUEST_STAR_SUBACTION_CONTRACT_GAPS.md) for the charity campaign lookup and twelve Guest Star operation audit. No native action/executor/transport/capability mapping was identified. The historical Guest Star read contracts are partly WIP; no current API scope or endpoint assumptions are made. No parity or live acceptance is claimed.


## Twitch raid, sub-counter, channel tags and user groups

See [`TWITCH_RAID_SUB_COUNTER_TAGS_USER_GROUPS_CONTRACT_GAPS.md`](TWITCH_RAID_SUB_COUNTER_TAGS_USER_GROUPS_CONTRACT_GAPS.md) for eleven historical operations. Incoming raid EventSub is partial infrastructure only; outgoing raid controls are not implemented. Sub-counter and channel-tag actions are absent. Historical user groups are application-owned membership lists, not Twitch API groups and not native action groups. No parity or live acceptance is claimed.


## Twitch implementation priority

See [`TWITCH_NATIVE_PARITY_IMPLEMENTATION_PRIORITY.md`](TWITCH_NATIVE_PARITY_IMPLEMENTATION_PRIORITY.md) for the ranked cross-audit implementation plan. It separates application-owned membership/counter semantics from provider-dependent APIs, and puts baseline verification plus end-to-end acceptance of existing runtime paths ahead of adding more feature schemas. The chat and moderation contract audits were corrected to recognize the `NativeActionService` → `HeadlessChatbotRuntime` → active provider adapter wiring; tests and live acceptance remain open.


## Native event runtime replay coverage

The HeadlessRuntime offline replay harness now accepts all event families supported by the native Twitch event mapper: chat, follow, raid, subscription, reward redemption and stream lifecycle. Regression cases cover online/event dispatch, offline lifecycle handling and fail-closed rejection of unsupported event types. See `tests/test_offline_event_replay.py` and `reference-material/TWITCH_NATIVE_PARITY_IMPLEMENTATION_PRIORITY.md`. These tests are present but not executed; no runtime parity or live-provider acceptance is claimed.

## Native Twitch subscription replay detail

The offline HeadlessRuntime replay now includes all four subscription event types supported by the current normalized Twitch mapper: `channel.subscribe`, `channel.subscription.gift`, `channel.subscription.message` and `channel.subscription.end`. Each maps through the shared `channel.subscription` action trigger. Regression assertions include action identity and per-variant dispatch count; tests remain unexecuted, and this does not establish legacy subscription semantic parity or live acceptance.

## Subscription trigger subtype parity repair

The shared `channel.subscription` trigger receives normalized events whose `data.event_type` retains the original Twitch EventSub subtype. Gift classification now consults this subtype when `is_gift` is absent, while an explicit boolean `is_gift` takes precedence. Regression tests cover gift notifications, non-gift resubscriptions and explicit override. Three trigger-router tests previously nested under the `__main__` guard were restored to unittest discovery; the guard now follows all test classes. Tests remain unexecuted.

## Native trigger numeric filter validation

The native trigger router now fails closed for invalid raid viewer-count and reward-cost range configuration: bounds must be non-negative integers (not booleans), minimum must not exceed maximum, and event values must be valid non-negative integers when range filtering is active. Added malformed-config regression cases and a delivery-claim preservation assertion. Tests remain unexecuted; this is defensive router validation, not additional legacy sub-action parity.

## Trigger regression test syntax correction

Source review caught and corrected a missing closing parenthesis in the final valid-range assertion added to `tests/test_action_trigger_router.py`. The test file is now corrected in the repository, but no Python interpreter was available to execute compilation or tests in this session. Treat all related regression coverage as present but unverified.

## Chat-command trigger configuration hardening

The native trigger router now fails closed for malformed command configuration: `case_sensitive` must be a boolean when supplied, and the command must be one non-empty token without surrounding whitespace. Regression cases cover invalid boolean substitutes and empty, padded and multi-token commands, including delivery-claim preservation. This is native trigger input validation, not additional legacy sub-action parity. Tests remain unexecuted.

## Malformed trigger-type validation

The native trigger router now checks that a configured trigger type is a string before testing membership in the supported trigger set. This prevents malformed list/mapping values from raising during matching. Regression coverage verifies fail-closed behavior and delivery-claim preservation. This is native trigger configuration hardening, not additional legacy sub-action parity. Tests remain unexecuted.

## Native trigger filter allowlist correction

Source review found reward-redemption filter keys were accepted by the generic trigger allowlist for stream lifecycle triggers, although those filters were never evaluated outside redemption events. The router now restricts reward-specific keys to reward-redemption triggers; stream lifecycle triggers fail closed on reward ID, cost and user-input filters. Regression coverage includes online/offline triggers and delivery-claim preservation. Tests remain unexecuted; no additional legacy sub-action parity or live acceptance is claimed.

## Strict event schema version validation

The provider-neutral NormalizedEvent contract and offline replay fixture parser now require schema versions to be actual integers. Python's numeric equality previously allowed 1.0 to compare equal to version 1; floats, strings and booleans are now rejected. Focused regression cases were added. Tests remain unexecuted; no legacy sub-action parity or live acceptance is implied.


## Native trigger string-filter validation

The trigger router now rejects present null, empty or non-string values for common identity filters and the applicable chat, subscription, raid and reward string filters. This prevents malformed persisted configuration from being treated as an omitted filter and silently broadening a trigger. Regression coverage verifies fail-closed routing and delivery-claim preservation. This is native trigger hardening, not additional legacy sub-action parity; tests remain unexecuted.


## Authoritative subscription subtype matching

The native trigger router now treats a specific normalized subscription event type as authoritative when deriving gift status. Only a generic `channel.subscription` envelope may use a recognized subtype from payload metadata; malformed generic-envelope subtype values and contradictory subtype/gift metadata fail closed. Regression coverage includes malformed list/mapping/non-string subtype values and is committed but unexecuted. This is native event-routing hardening, not additional legacy sub-action parity or live acceptance.


## Normalized-event nesting-depth containment

The provider-neutral `NormalizedEvent` constructor now converts excessive JSON nesting that triggers `RecursionError` during canonical serialization into a bounded contract validation error. A 1,500-level nested mapping regression is committed but unexecuted. This is provider-contract hardening, not additional legacy sub-action parity or live acceptance.

## Subscription gift-filter type validation

The native trigger router now requires a present `channel.subscription` `is_gift` filter to be a boolean. Regression coverage rejects string, integer, null, list and mapping substitutes and confirms malformed definitions do not consume delivery claims. This is native trigger configuration hardening, not additional legacy sub-action parity. Tests remain unexecuted.


## Generic subscription subtype allowlist

Generic `channel.subscription` payloads may use `data.event_type` only when it is one of the four mapper-supported subtypes. Present unknown strings now fail closed rather than being ignored; absent subtype metadata may still use an explicit boolean gift flag. Regression coverage is committed but not executed. This is defensive event-routing validation, not additional legacy parity or live acceptance.


## Startup recovery inventory semantic validation — 2026-12-24

A follow-up review found that startup inventory validation checked envelope types and count/list consistency but still accepted contradictory status combinations (for example, `clear` with entries, `detected` with no entries, or a truncated inventory below its 16-item cap). The unavailable-journal builder now enforces the inspectors' actual status semantics: clear/unavailable results are empty and non-truncated; detected results contain at least one item; truncated results are capped at 16. Malformed results independently degrade to the canonical unavailable envelope. Regression coverage exercises each contradictory shape. Tests are committed but not executed; Phase 0 exact-HEAD validation remains open.


## Restore-temporary inventory directory pinning — 2026-12-24

A recovery-diagnostics review found that the restore-temporary inventory used path-based `os.scandir(directory)`, unlike the other recovery inventories that pin a no-follow directory descriptor. A symlinked journal parent could therefore redirect this read-only scan to an unintended directory. The inspector now opens the directory with `O_DIRECTORY`/`O_NOFOLLOW` where supported, validates the opened descriptor is a directory, scans through that descriptor, and closes it deterministically. Added a regression proving a symlinked parent is reported unavailable without exposing or modifying the target file. Tests remain committed but unexecuted; Phase 0 exact-HEAD validation remains open.


## Restore-temporary inventory cleanup containment

The read-only startup restore-temp inventory now contains directory-descriptor cleanup `OSError` so diagnostic cleanup cannot escape the fail-closed startup boundary. A focused regression is committed but unexecuted. This is recovery hardening, not additional sub-action parity or live acceptance.


## Recovery inventory descriptor cleanup containment

Candidate-temp, unverified-evidence and pre-restore-backup inventory inspectors now contain directory descriptor cleanup `OSError`, matching restore-temp diagnostics. Regression coverage is committed but unexecuted. This is startup recovery hardening, not additional sub-action parity or live acceptance.


## Cross-cutting runtime safety evidence

Forensic backup inventory now has a committed regression for immutable filename digest mismatch: it reports the mismatch and computed digest without modifying evidence bytes. This is recovery-diagnostic coverage, not a Core sub-action parity claim; test execution remains pending.


## Recovery evidence preview descriptor cleanup

`inspect_journal_evidence()` now closes its opened evidence descriptor if cleanup of the pinned recovery-directory descriptor fails, preventing a file-descriptor leak on the fail-closed preview path. Regression coverage is committed but unexecuted. This is recovery hardening, not additional sub-action parity or live acceptance.


## Cross-cutting recovery safety note — 2026-12-24

The V2.0 recovery implementation now contains the restore-candidate descriptor cleanup path when pinned recovery-directory close fails after opening the candidate. A focused regression is committed but not executed. This is storage/recovery hardening, not evidence of sub-action parity or runtime acceptance.


## Cross-cutting recovery safety note — 2026-12-24

The restore installation path now preserves its explicit uncertain-durability outcome if closing the pinned active-journal parent descriptor fails after replacement. This is a recovery/error-reporting boundary improvement, not sub-action parity or runtime acceptance. Regression committed, not executed.


## Cross-cutting recovery safety note — pre-restore backup close

A complete pre-restore backup whose descriptor close reports an error is now surfaced through `JournalRestoreBackupDurabilityUncertain`, carrying its filename, size and SHA-256; journal replacement is not attempted. Regression committed but not executed. This is recovery diagnostics, not parity or provider acceptance.


## Cross-cutting recovery safety note — recovery-directory close after backup publication

A late close failure on the pinned recovery-directory descriptor after pre-restore backup publication now retains the explicit backup identity in `JournalRestoreBackupDurabilityUncertain`; active-journal replacement is aborted. Secondary cleanup failure cannot mask an earlier backup uncertainty. Regression committed but not executed. This is recovery safety, not parity or provider acceptance.


## Cross-cutting recovery safety — owned recovery-directory close

The forensic backup helper now preserves backup identity when closing its internally owned recovery-directory descriptor fails after publication. It raises `JournalRestoreBackupDurabilityUncertain` with filename, size and digest and does not mask an earlier uncertainty. A regression verifies backup bytes and unchanged active journal. Committed, not executed; this is recovery hardening, not sub-action parity or provider acceptance.


## Cross-cutting recovery safety — forensic backup sync uncertainty

Complete pre-restore backup file-sync and recovery-directory-sync failures now preserve explicit backup identity through `JournalRestoreBackupDurabilityUncertain`; the artifact is retained and restore is aborted before active-journal replacement. Two regressions verify bytes, digest and unchanged active journal. Committed, not executed; this is recovery hardening, not parity acceptance.


## Cross-cutting recovery safety — candidate publication close

A late pinned recovery-directory descriptor close failure after candidate rename now retains candidate identity through `JournalCandidateDurabilityUncertain`. The uncertainty path is gated on successful publication; a regression verifies candidate bytes/digest and unchanged evidence. Committed, not executed; this is recovery hardening, not parity acceptance.


## Cross-cutting recovery safety — candidate publication tracking correction

Corrected candidate digest initialization and publication-state tracking for the late directory-close uncertainty path. The path now activates only after successful rename. Existing regression exercises the published candidate identity. Committed, not executed; recovery hardening only.


## Cross-cutting recovery safety — candidate descriptor close no-retry

Candidate file close errors are no longer retried because descriptor state may be ambiguous and the numeric fd may have been reused. Candidate publication aborts and temporary cleanup proceeds. Regression verifies a single close attempt and no published/temp artifact. Committed, not executed; recovery safety only.


## Cross-cutting recovery safety — candidate cleanup-error precedence

A final recovery-directory close failure no longer masks `JournalCandidateCleanupError` when removal of an unpublished candidate temporary already failed. The cleanup exception retains the temporary filename and error classifications, with directory-close failure chained. Combined-failure regression committed, not executed; recovery safety only.


## Cross-cutting recovery safety — candidate source-read error precedence

Candidate source read/validation failures now remain primary when source descriptor cleanup also fails; the close error is chained and the descriptor is not retried. Regression covers both failures and confirms no candidate/temp publication. Committed, not executed; recovery safety only.


## Cross-cutting recovery safety — restore candidate source-read error precedence

Restore candidate read/validation errors are no longer masked by a subsequent descriptor-close failure. The original error remains primary, close is attempted once, and the candidate/active journal remain unchanged. Regression committed, not executed; recovery safety only.


## Cross-cutting recovery safety — active-journal preview error precedence

Active-journal preview read/validation failures are no longer masked by descriptor-close errors. The close failure is chained and the descriptor is closed once. Regression verifies the active journal remains unchanged; recovery safety only, not a Core sub-action implementation claim. Committed, not executed.


## Cross-cutting recovery safety — pre-restore backup source-read error precedence

Pre-restore backup source read/validation failures are no longer masked by descriptor-close errors. Close failure is chained; the active journal remains unchanged and no incomplete backup is published. Recovery safety only, not a Core sub-action implementation claim. Committed, not executed.


### V2.0 recovery infrastructure follow-up — 2026-12-24

Restore confirmation now validates stable active-journal descriptor metadata across its bounded read and preserves the primary read error if descriptor close also fails. Regression committed; execution remains pending. This is infrastructure hardening, not evidence of Core sub-action runtime parity.


### V2.0 recovery infrastructure follow-up — pinned verification

The pinned active-journal restore verification now checks stable device/inode, size, timestamps and mode, and preserves read-error precedence over descriptor-close failure. Regression committed but not executed. This is recovery infrastructure hardening, not a Core sub-action parity claim.


## Cross-cutting recovery safety — evidence preview close precedence

Evidence preview now preserves the primary read/validation error when closing its pinned evidence descriptor also fails. The close error is chained and close is attempted once; regression confirms evidence bytes remain unchanged. Recovery safety only, not a Core sub-action implementation claim. Committed, not executed.


## Cross-cutting recovery safety — evidence preview directory-open precedence

Evidence preview now retains its primary directory validation or evidence-open exception if closing the pinned recovery-directory descriptor also fails. An already-open evidence descriptor is closed best-effort; the close error is chained. Regression verifies the evidence remains unchanged. Recovery safety only, not a Core sub-action implementation claim. Committed, not executed.


## Cross-cutting recovery safety — evidence preview dual-close failure

Evidence preview now retains both cleanup exceptions if the pinned recovery-directory close and subsequent best-effort evidence-descriptor close fail. The directory-close failure is surfaced, the evidence-close failure is chained beneath it, and any earlier validation/open failure remains primary. Regression committed, not executed; recovery safety only, not a Core sub-action implementation claim.


## Cross-cutting recovery safety — active journal parser close precedence

The active journal reader now preserves JSON/parser errors when closing its owned text stream also fails, retaining the close failure as chained context. Deep-nesting parser errors remain translated to ValueError. Regression committed, not executed; recovery safety only, not a Core sub-action implementation claim.


## Cross-cutting recovery safety — active journal raw-descriptor cleanup

The active journal reader now preserves a pre-stream setup/validation failure if cleanup of its still-owned raw descriptor also fails. The raw descriptor is closed once and the close failure is chained; regression committed, not executed. Recovery safety only, not a Core sub-action implementation claim.


## Cross-cutting recovery safety — bounded active-journal reads

The active invocation journal reader now caps the actual read at MAX_BYTES + 1 and verifies descriptor metadata again after reading, rejecting concurrent growth or mutation rather than trusting only the initial size. Focused regressions are committed but not executed. This is journal recovery hardening, not a Core sub-action parity or runtime-acceptance claim.


## Cross-cutting recovery safety — bounded-read regression follow-up

Corrected the journal-growth regression assertion and added same-size content-rewrite coverage to exercise the post-read metadata check. Tests are committed but not executed; this remains recovery hardening only, not Core sub-action parity.


## Cross-cutting recovery safety — journal write descriptor cleanup

The atomic journal writer now closes its still-owned temporary-file descriptor when fchmod or fdopen setup fails, preserving the primary failure if cleanup also fails. Regressions cover both setup failures and temporary-file cleanup. Committed, not executed; this is recovery safety, not a Core sub-action parity claim.


Cross-cutting execution reliability note: the durable invocation journal now preserves the original temporary-stream write/flush/fsync failure when stream close also fails, chaining cleanup failure for diagnosis. This is recovery-safety infrastructure, not a Core sub-action parity claim; regression execution remains pending.


Cross-cutting recovery safety: journal directory-fsync failures now remain primary when parent-directory descriptor close also fails after replacement; the close error is chained. Regression committed, not executed. This is durability/error-reporting infrastructure, not Core sub-action parity.


### Corrupt-journal evidence source stability
- Evidence preservation now compares device, inode, size, modification time, change time and permission mode on the already-open source descriptor before accepting the copied bytes.
- Added a POSIX regression that changes source mode during the copy and verifies preservation is rejected without changing source contents or publishing an evidence artifact.
- Test execution and exact-HEAD validation remain pending.


### P0 pinned forensic evidence directory
- Corrupt-journal evidence preservation now opens and validates the private recovery directory with `O_DIRECTORY`/`O_NOFOLLOW`, retains that directory descriptor, creates the evidence file relative to it, and fsyncs the same pinned directory.
- Cleanup is also descriptor-relative, so replacing the recovery pathname after validation cannot redirect evidence writes or cleanup into a different directory.
- Added a regression that swaps the recovery path for a symlink after the directory is pinned and verifies the copy stays in the original directory, not the redirected target.
- Test execution and exact-HEAD validation remain pending.


Pinned-directory cleanup follow-up: ownership is relinquished before closing the recovery-directory descriptor. A close error is not retried against a possibly reused descriptor; a regression verifies one close attempt and retains the evidence artifact for manual inspection when close outcome is uncertain. Tests remain unexecuted.


Cross-cutting P0 recovery reliability: corrupt-journal evidence preservation now keeps a source read/validation exception primary when source descriptor close also fails, chaining the close error and avoiding a second close attempt. Regression committed, not executed. This is recovery infrastructure, not a Core sub-action parity claim.


Cross-cutting P0 recovery reliability: corrupt-journal evidence copying now preserves a destination write/fsync failure when destination descriptor close also fails, chaining the close error and avoiding a second close attempt. Regression committed, not executed. This is recovery infrastructure, not a Core sub-action parity claim.


Cross-cutting P0 scheduler reliability: fatal runner exceptions are isolated at the invocation boundary; regression coverage now checks both worker survival and the durable pending → running → failed state sequence. Not a Core sub-action parity claim; test execution remains pending.


Cross-cutting P0 scheduler reliability: fatal exceptions from terminal invocation-journal writes are contained during worker cleanup; health is marked degraded and worker bookkeeping proceeds. Regression checks worker-pool survival and subsequent-job completion. This is shared runtime reliability, not a Core sub-action parity claim; test execution remains pending.


Cross-cutting P0 scheduler reliability: fatal exceptions from the durable `running` journal transition now mark journal health degraded before invocation is aborted, preventing side effects and blocking new admission. Regression committed, not executed; this is runtime reliability, not Core sub-action parity.


Cross-cutting P0 scheduler reliability: fatal exceptions during durable pending-state admission now mark journal health degraded before propagation, preventing subsequent submissions after an ambiguous write. Regression committed, not executed; this is shared runtime reliability, not Core sub-action parity.


Cross-cutting P0 scheduler reliability: fatal journal exceptions during direct pending cancellation and shutdown cancellation are contained; cancellation remains effective in memory, journal health degrades under lock, and shutdown cleanup continues. Regression committed, not executed; this is shared runtime reliability, not Core sub-action parity.


Cross-cutting P0 scheduler reliability: added regression coverage proving an invocation journal already unavailable at scheduler construction keeps admission fail-closed, exposes restart-required health, and receives no writes. Test committed, not executed; shared runtime reliability, not Core sub-action parity.


## 2026-12-24 native file/folder existence slice

Implemented the two read-only existence operations as native file.exists and folder.exists sub-actions. Both write a boolean into the execution-local variable scope and accept an optional result variable name. Paths are relative to the application-owned data/action-files directory; absolute paths, drive-qualified paths, empty/dot/parent segments and resolved targets outside the sandbox are rejected. No file contents are read and no arbitrary host path access is exposed. The Actions editor exposes both types and their sandbox requirements. Offline action replay receives its own temporary file sandbox. This is a deliberately narrower native contract than Streamer.bot's arbitrary file picker/path behavior; it does not claim full file-I/O parity. Read-line, random-line, specific-line and write operations remain unsupported.


**Queue pause with atomic pending clear — native analogue implemented, untested (2026-12-24):** `queue.pause` now accepts optional boolean `clear_pending` (default false). Scheduler pause and pending-job cancellation occur under one condition lock, so a worker cannot dequeue another pending job between the pause and clear operations. Running jobs are not interrupted. The option applies to one queue or `all`, matching the documented Pause State option without changing the separate `queue.clear` operation. Exact upstream serialization parity and runtime acceptance remain open.

**Native Quote date formatting (2026-12-25):** `quoteTime` now uses the local OS locale's short-date format derived from the persisted UTC timestamp; `quoteTimestamp` retains the original ISO timestamp. This improves the documented Quote Add/Get output analogue. Locale-specific acceptance remains unverified.


**2026-12-25 deterministic random-group replay — implemented, untested:** the Native Actions random-group branch now consumes the invocation-scoped RNG. Production defaults to SystemRandom; offline replay consumes the seeded per-invocation Random source. Randomized group definitions are now admitted by replay validation rather than rejected. Exact weighted-selection parity and replay acceptance remain open; no tests/build/runtime checks were run per owner direction.
