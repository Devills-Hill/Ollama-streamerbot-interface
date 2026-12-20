> December 19, 2026 legacy terminology cleanup: renamed the optional Streamer.bot command client and its regression tests to neutral names; updated operator documentation and historical roadmap wording to describe inference generically. The active inference backend remains llama.cpp with GGUF. The old desktop settings directory is retained only as an automatic one-time migration fallback; repository and deployed Docker image identifiers are intentionally unchanged to avoid breaking clone URLs, existing containers and test environments. No GitHub Actions used; automated tests/builds have not yet been run.\n\n> December 18, 2026 V1.2 Setup Wizard empty-state busy-state refinement: the retry action now participates in the shared setup operation-state renderer, so it is disabled during refresh/mutation and re-enabled when those operations finish rather than remaining stuck disabled after the initial empty response. Static source review only.

> December 18, 2026 V1.2 Setup Wizard actionable empty state: if setup preflight returns a valid but empty `steps` array, the checklist now explains that an empty response does not mean setup is complete and offers a “Refresh setup checklist” action. The action delegates to the existing refresh control and retains the setup refresh/mutation lock; it is disabled while either operation is active. App cache key advanced to `20261218-132`. Static source review only; setup preflight and empty-response browser/runtime acceptance remain deferred.

> December 18, 2026 V1.2 Capability Manager actionable empty state: when the capability inventory is empty, the state now explains that the backend/integrations must reconnect and offers a direct “Run safe connection checks” action. The action delegates to the existing canonical safe-check control, preserving its single-flight lock, status feedback and guarantee that no chat messages or Streamer.bot actions are sent. The CTA is disabled while the inventory is busy. App cache key advanced to `20261218-131`. Static source review only; capability discovery and safe-check browser/runtime acceptance remain deferred.

> December 18, 2026 V1.2 configuration-profile empty-state actions: when no saved profiles exist, the empty state now provides direct actions to focus the built-in template selector or open the existing profile-import workflow. Both actions delegate to existing controls and preserve their validation/save semantics; no alternate profile mutation path was added. The empty-state container is a semantic div to support interactive actions. App cache key advanced to `20261218-130`. Static source review only; profile import/template browser acceptance remains deferred.

> December 18, 2026 V1.2 Analytics disabled empty-state action: the empty-state explanation is now paired with an “Enable aggregate analytics” action only when collection is disabled. It delegates to the canonical preference control and its existing save/acknowledgement, locking and failure-rollback path; it does not create a second settings write. The empty-state container is now a semantic div so the action is valid interactive content, and the control is associated with its explanation. App cache key advanced to `20261218-129`. Static source review only; browser interaction and privacy/runtime acceptance remain deferred.

> December 18, 2026 V1.2 Advanced Settings recommendation accessibility: each generated control now includes its recommended starting point in both its native help text and its programmatic `aria-describedby` description chain. Keyboard and assistive-technology users can therefore receive the same recommendation context as pointer users; the visible recommendation remains a separate card paragraph. App cache key advanced to `20261218-128`. Static source review only; screen-reader and keyboard acceptance remain deferred.

> December 18, 2026 V1.2 Advanced Settings recommended starting points: the backend settings inventory now provides cautious, purpose-specific starting guidance for privacy, safety, events, inference, personality, proactive behaviour, connections and output. The Advanced Settings cards display this separately from runtime defaults, impact, examples and apply timing; recommendations explicitly avoid treating one configuration as universal. App cache key advanced to 20261218-127. Static source review only; recommendation usefulness and rendered layout remain for deferred user/browser validation.

> December 18, 2026 V1.2 analytics and Offline Test Mode save acknowledgements: both single-switch canonical editors now require the explicit `saved: true` response flag in addition to the exact returned setting value before changing their saved baselines or presenting success. This aligns them with the backend's actual settings POST response contract and rejects incomplete success-shaped payloads. App cache key advanced to `20261218-126`. Static source review only; analytics deletion, outbound suppression and live runtime behaviour remain deferred for validation.

> December 18, 2026 V1.2 System → Permissions save acknowledgement: the six-switch canonical permissions editor now requires saved=true and verifies every submitted permission against the server's returned settings snapshot before advancing its saved baseline or refreshing the effective permission view. A partial/mismatched response remains an explicit save failure and leaves the submitted values available for reconciliation. App cache key advanced to 20261218-125. Static source review only; permission mutation and runtime outbound-boundary acceptance remain deferred.

> December 18, 2026 V1.2 legacy model, inference timeout and guarded-action settings acknowledgement: all three canonical editors now require saved=true and verify returned settings against the exact submitted values before advancing their saved baselines. This prevents a generic HTTP-success response from clearing dirty state for the preferred model identifier, inference timeout, or action allowlist/cooldown pair. Existing edit retention and error messaging remain in place. App cache key advanced to 20261218-124. Static source review only; API failure and UI interaction acceptance remain deferred.

> December 18, 2026 V1.2 Stream event and behaviour editor save acknowledgement: both canonical Stream → Events & reactions save handlers now require saved=true and compare the exact sorted changed-key set with the submitted setting keys before advancing their saved baselines. This covers event subscriptions/reaction policy/guidance/cooldowns and stream safeguards/proactive limits. Unconfirmed responses retain edits and persistent failure feedback. App cache key advanced to 20261218-123. Static source review only; Streamer.bot reconnect and malformed-response interaction checks remain deferred.

> December 18, 2026 V1.2 Streamer.bot connection editor save acknowledgement: the canonical connection editor now requires saved=true and verifies the exact sorted changed-key set against the submitted bot login, WebSocket URL and output platform before advancing its saved baseline. A generic HTTP-success response can no longer clear the editor's dirty state. Failure retains edits and the persistent error message; runtime reconnect guidance is unchanged. App cache key advanced to 20261218-122. Static source review only; reconnect and malformed-response interaction checks remain deferred.

> December 18, 2026 V1.2 Advanced Settings bulk-save acknowledgement: the canonical fallback editor now requires saved=true and compares the exact sorted changed-key and reset-key sets with the submitted request before announcing success. Missing, duplicate, extra or omitted key acknowledgements are treated as unconfirmed; edits remain available and the UI directs the operator to refresh the inventory before retrying. App cache key advanced to 20261218-121. Static source review only; bulk API failure and partial-write acceptance remain deferred.

> December 18, 2026 V1.2 personality preview/save state visibility: moved the preview lock into the editor's shared state and integrated it into the canonical save-button/status renderer. The Save button is now disabled while preview generation is active, the editor announces why, and the normal dirty/saved state is restored after preview success or failure. This complements the handler-level mutual-exclusion guard. App cache key advanced to 20261218-120. Static source review only; rendered interaction and accessibility acceptance remain deferred.

> December 18, 2026 V1.2 personality preview/save mutual exclusion: the canonical personality editor now refuses to persist settings while a preview generation is still running, with a clear status message. Preview already refused to start during a save; this closes the opposite direction of the race so preview and save cannot overlap and produce confusing results from different snapshots. No runtime setting semantics changed. App cache key advanced to 20261218-119. Static source review only; slow-generation interaction validation remains deferred.

> December 18, 2026 V1.2 personality/response-default editor save acknowledgement: the save handler now requires saved: true and verifies every submitted key/value against the server's returned settings snapshot before advancing the editor baseline. This covers the full personality, consent, generation, context and queue payload rather than accepting any HTTP-success response as proof. Failure retains edits and the existing persistent error feedback. App cache key advanced to 20261218-118. Static source review only; save/reload and malformed-response validation remain deferred.

> December 18, 2026 V1.2 OBS canonical editor save acknowledgement: the host/port phase now verifies the bulk-settings API saved flag and confirms that both exact OBS keys appear in changed_keys before reporting the phase as saved. This preserves truthful partial-save reporting when the subsequent credential or runtime reconciliation phase fails, and prevents an unverified HTTP-success response from being treated as a committed host/port update. App cache key advanced to 20261218-117. Static source review only; API failure-path and live OBS reconciliation acceptance remain deferred.

> December 18, 2026 V1.2 canonical character-guidance and viewer-retention save acknowledgement: both editors now verify the bulk-settings response (`saved: true` and the exact submitted key in `changed_keys`) before advancing their saved baselines. A malformed, partial or unconfirmed response remains a visible save failure and leaves the submitted value dirty for retry. This closes a false-success path where any HTTP-success response previously advanced the UI baseline. App cache key advanced to `20261218-116`. Static source review only; functional API/browser failure-path validation remains deferred.

> December 18, 2026 V1.2 analytics refresh/delete lock scope correction: moved the analytics delete-button reference into the refresh function's outer lexical scope so the `finally` block can always restore its disabled state without a `ReferenceError`. This is a source-level follow-up to the analytics deletion lifecycle guard. App cache key advanced to `20261218-115`. Static scope review only; runtime/browser validation remains deferred.

> December 18, 2026 V1.2 analytics deletion lifecycle: destructive aggregate-history deletion now has a dedicated single-flight lock, disables conflicting report/toggle controls, exposes the panel busy state and blocks refresh/save overlap. The lock is released on both success and failure; only a confirmed deletion triggers a follow-up report refresh. Existing typed confirmation remains required. App cache key advanced to `20261218-114`. Static source review only; delete/refresh race and browser acceptance remain deferred.

> December 18, 2026 V1.2 analytics preference duplicate-submit protection: the aggregate-analytics toggle handler now rejects repeated or programmatic change submissions while a save or report refresh is active. If a second change arrives during the lock, the control is restored to the last confirmed saved preference instead of displaying an unsubmitted value. Existing server acknowledgement validation and failure rollback remain intact. App cache key advanced to `20261218-113`. Static source review only; functional/browser concurrency validation remains deferred.

> December 18, 2026 V1.2 model request settings apply-timing help: the canonical model-identifier and global inference-timeout controls now expose visible, programmatically associated apply-timing explanations. The model identifier is distinguished from GGUF selection/download/loading and is documented as affecting subsequent requests without a llama.cpp restart; timeout guidance explains next-request application and the trade-off of longer failure waits. No setting values or runtime behaviour changed. Static markup review only; rendered accessibility acceptance remains deferred.

> December 18, 2026 V1.2 legacy model settings duplicate-submit protection: the model-identifier and inference-timeout save handlers now reject a second invocation while their respective request is in flight, rather than relying only on the disabled button. Existing submitted-snapshot baselines, persistent failure feedback and preservation of edits made during a request remain unchanged. App cache key advanced to `20261218-112`. Static source review only; functional/browser slow-response validation remains deferred.

> December 18, 2026 V1.2 backup-centre first-run empty state: when the verified backup inventory is empty, the maintenance list now presents a direct “Create application-data backup” action alongside the recovery explanation. The action delegates to the existing canonical create handler, preserving its single-flight lock, confirmation and status/error feedback rather than introducing a second backup path. The CTA is disabled while backup creation or restoration is active. Frontend cache key advanced to `20261218-111`. Static source review only; backup API/browser interaction and accessibility acceptance remain deferred.

> December 18, 2026 V1.2 discoverable settings-search shortcut: added `/` as a keyboard shortcut to focus and select the global settings search, with a visible hint beside the search label. The shortcut deliberately ignores text-entry controls, contenteditable regions, modified keystrokes and IME composition so it does not steal ordinary typing; the hint is programmatically associated with the search input. Existing arrow-key result navigation, Enter selection and Escape dismissal are unchanged. Settings-search asset cache key advanced to `20261218-03`. Static source review only; keyboard/browser/screen-reader acceptance remains deferred.

> December 18, 2026 V1.2 navigation guard follow-up: the shared in-progress operation guard now also blocks workspace navigation while dashboard-token rotation, companion runtime start/stop/context clearing, or emergency-stop mutation is underway. These operations are security/runtime state changes rather than ordinary editor saves, so leaving the workspace mid-request could hide important completion or recovery feedback. The pending Network allowlist entry formatting was normalised. Frontend cache key advanced to `20261218-110`. Static source review only; no tests/build/browser/runtime validation was run.

> December 18, 2026 V1.2 unsaved-editor/navigation guard coverage: the shared pending-editor inventory now includes the Network allowlist draft, which was previously omitted, so switching workspaces warns before leaving unsaved network restrictions. The in-progress guard now also accounts for network allowlist and OBS operations, viewer save/delete, character continuity save, hardware operations, permission saves, backup create/restore, and setup mutations. This prevents navigation during operations that the shared guard previously missed. Existing panel-specific discard confirmations remain authoritative. Frontend cache key advanced to `20261218-109`. Static source review only; no tests/build/browser/runtime validation was run.

> December 18, 2026 V1.2 profile apply saved-versus-running clarity: after a saved profile is applied, the status now explicitly distinguishes the saved desired configuration from still-running services, lists restart-required setting keys, and names affected services without implying that they were restarted. It uses the server's applied summary when available and falls back to the already validated preview summary; the existing confirmation gate and no-automatic-restart behaviour are unchanged. Frontend cache key advanced to `20261218-108`. Static source review only; no tests, builds, browser/API checks or runtime validation were run.

> December 18, 2026 V1.2 Streamer.bot connection editor failure persistence: the connection-settings editor now retains an unconfirmed-save error in its persistent editor status instead of immediately replacing it with the generic clean/dirty message after the request finishes. Editing a connection field clears the stale error; retrying clears it before submission; successful save continues to establish the submitted snapshot as the saved baseline and retains the reconnect timing explanation. Static source review only; tests, builds, browser/API and live Streamer.bot validation were not run.

> December 18, 2026 V1.2 stream-editor save failure persistence: event subscription/reaction and stream safeguard/proactive-limit editors now retain an unconfirmed-save error after their request finishes instead of replacing it with the normal saved/dirty message. The error remains visible until the relevant editor is changed or a retry begins; successful retry clears it, and submitted-snapshot dirty tracking is preserved. This closes a concrete failure-feedback gap without changing settings semantics or apply timing. Static source review only; tests, builds, browser/API and runtime validation were not run.

> December 18, 2026 V1.2 runtime-control concurrency: start, stop and clear-context now share a single-flight lock, disable all three controls during an operation, expose an accessible busy/status state, and refresh runtime health after the request. This prevents conflicting operator clicks from overlapping runtime transitions or context clearing. Static source review only; no tests/build/browser/runtime validation was run.

> December 18, 2026 V1.2 action-safety save concurrency guard: added a handler-level in-flight check to the guarded-action allowlist/cooldown save path. The button was visually disabled while saving, but a repeated/programmatic invocation could still enter the handler and start a concurrent settings write. The submitted snapshot and dirty-state reconciliation remain unchanged. Static source review only; no tests, builds, browser checks or runtime validation were run.

> December 18, 2026 V1.2 network-allowlist save reconciliation: removed the post-save refresh that overwrote edits made after the submitted snapshot; the confirmed server response now becomes the saved baseline while later editor text remains visibly dirty. Save failures now persist in the status renderer until the operator edits or retries instead of being cleared by `finally`. Refresh is blocked throughout save/refresh overlap. This is source-level correction only; no tests, builds, browser checks or runtime validation were run.

> December 18, 2026 V1.2 per-model tuning guidance: the canonical per-model override editor now includes an explicitly optional balanced-chat sampling starting point, cautions that model families differ, recommends inheriting known-good global values by default, and advises checking model context limits and available memory before overriding context. This is guidance only; it does not populate, save or change any model override. Frontend cache remains `20261218-103` because the edited page is served as HTML and no JS/CSS asset changed. Static source review only.

> December 18, 2026 V1.2 Advanced Settings generated-control accessibility: dashboard attention actions now identify their issue, group reset/undo buttons identify the category and number of editable settings, canonical-editor links identify the setting being managed, and individual reset/undo controls name the exact setting. These are accessible-name/help improvements only; reset staging, save semantics, ownership and runtime apply behaviour are unchanged. Frontend cache key advanced to `20261218-103`. Static source review only; rendered accessibility acceptance remains deferred.

> December 18, 2026 V1.2 dynamic GPU selector help: detected GPU checkboxes now expose an explicit accessible name containing the device name and UUID, plus help text explaining that selection changes desired assignment only and requires the normal save/apply workflow before llama.cpp uses it. No hardware assignment, runtime state or apply behaviour is changed by this presentation update. App cache key advanced to `20261218-102`. Static source review only; keyboard and screen-reader acceptance remains deferred.

> December 18, 2026 V1.2 Basic/Advanced destination audit: rechecked the live HTML after the recent mode-curation changes. All 33 workspace panels have one navigation destination, all 33 destination links match their panel's Advanced marker, and there are no dangling, unlinked or mode-mismatched destinations (23 Basic-visible, 10 Advanced-only). The roadmap now distinguishes this completed destination-level audit from the still-open nested-control and safe-default review; no settings or saved preferences were changed.

> December 18, 2026 V1.2 dynamic action accessibility: added context-aware accessible names and native help to generated action controls in the action allowlist, viewer digests, setup wizard, capability inventory, diagnostics guidance and backup list. Destructive or identity-sensitive actions now identify the specific action, viewer or backup they affect; setup navigation controls are associated with their step explanation. This complements the static form-control help audit without changing permissions, mutation behaviour or canonical setting ownership. Frontend cache key advanced to `20261218-101`. Static source review only; rendered keyboard and screen-reader acceptance remains deferred.

> December 18, 2026 V1.2 Basic-mode curation: moved the Manual/Automatic hardware tuning policy selector into Advanced mode alongside its CPU-thread, GPU-layer, context and parallel-slot controls. Previously Basic mode exposed the Manual choice while hiding the detailed controls required to configure it, creating an incomplete workflow. The inference backend mode and GPU assignment remain available in Basic mode for routine CPU/GPU selection. This is presentation-only: it does not rewrite saved tuning policy or hardware values when switching modes. Static source review only; browser mode-switch and existing-preference acceptance remain deferred.

> December 18, 2026 V1.2 asset-cache follow-up: the dashboard script cache key is advanced to `20261218-100` so installations fetch the analytics empty-state correction rather than retaining the prior JavaScript asset. No browser/runtime validation was performed.

> December 18, 2026 V1.2 analytics empty-state correction: the usage empty-state detector previously considered only interaction/inference counters. Because the analytics report also includes host load average and container-memory telemetry, a quiet stream with valid system telemetry could incorrectly claim that no activity/data existed. The detector now treats finite system telemetry values (including a legitimate zero) as available report data while retaining counter-based usage detection. Disabled analytics and genuinely empty reports keep their existing distinct explanations. Static source review only; API/browser acceptance remains deferred.

> December 18, 2026 V1.2 configuration-profile empty state: the saved-profile selector previously exposed an empty option but offered no visible explanation or next step. A dedicated live status now appears when the refreshed inventory is empty, explaining the three supported ways to create a profile and clarifying that profile creation does not apply settings or restart services. The message is hidden when profiles are available and only changes after a confirmed successful inventory refresh, so a failed refresh does not falsely report an empty profile store. Frontend cache key advanced to 20261218-99. Static source review only; profile API and browser-state acceptance remain deferred.

> December 18, 2026 V1.2 Basic/Advanced active-workspace correction: mode switching previously identified the active panel by taking the first non-hidden workspace panel in document order. Because each primary workspace retains its own selected panel, this could inspect an unrelated tab and fail to redirect when the operator hid the Advanced-only panel they were actually viewing. The mode controller now resolves the selected primary tab and its remembered panel from the same session state used by workspace navigation, with a current-tab visible-panel fallback, before applying the Basic-mode redirect. This preserves per-tab selections and still changes presentation only. Frontend cache key advanced to 20261218-98. Static source review only; multi-tab browser interaction and unsaved-draft navigation acceptance remain deferred.

> December 18, 2026 V1.2 consent preference accessible description: connected the global consent-reminder checkbox to its full explanatory text with `aria-describedby`, so assistive technology receives the default-off behaviour and the explicit privacy/safety boundary alongside the control. A static form-control inventory found this was the only input/select/textarea without a title or explicit ARIA description/name attribute; visible labels remain the primary accessible name. App cache key advanced to `20261218-97`. Static markup audit only; screen-reader and keyboard acceptance remains deferred.

> December 18, 2026 V1.2 response-sampling starting guidance: added an optional balanced-chat starting point (temperature 0.7, Top P 0.9, Top K 40, repeat penalty 1.1) to the Advanced response-generation editor and settings reference. The note states what the values aim to optimise, warns that model families differ, recommends changing one value at a time, and explicitly distinguishes suggestions from runtime defaults or universal best settings. No values are prefilled or silently changed. App cache key advanced to `20261218-96`. Static markup/documentation review only; model-specific output quality and browser presentation remain unvalidated.

> December 18, 2026 V1.2 configuration-mode initial accessibility state: the first-visit runtime default is Advanced so new operators can see specialist controls without discovering a hidden mode first; an existing saved Basic/Advanced preference still takes precedence. The static header markup now agrees with that runtime default (`aria-pressed=false` for Basic, `true` for Advanced), eliminating the contradictory initial accessibility state before JavaScript initialises. Frontend cache key advanced to `20261218-95`. The 33-panel audit currently identifies 23 Basic-visible panels and 10 Advanced-only panels; the broader Basic-mode curation and safe-default review remains open. Static markup/source review only; browser and assistive-technology acceptance remains deferred.

> December 18, 2026 V1.2 personality editor submitted-snapshot correction: saving previously retained the status text captured before the request in `finally`. If an operator edited fields while the request was in flight, the submitted snapshot was correctly stored as the baseline but the status could still claim the whole editor was saved. The editor now renders from the actual submitted baseline after completion, so newer edits remain visibly unsaved. Save errors have explicit state and persist until the operator edits or retries. Cache key advanced to `20261218-94`. Static source review only; slow-response browser acceptance remains deferred.

> December 18, 2026 V1.2 personality preview isolation: the Preview button previously POSTed the editor values to `/api/v1/settings` before calling the preview endpoint. This silently persisted unsaved personality changes, bypassed the explicit Save workflow and could race with a normal save. Preview now sends a bounded, validated overrides object directly to the preview endpoint, never writes settings, and serializes repeated preview clicks. The backend explicitly accepts the global consent-prompt toggle as a preview-only override and applies it to the generated preview prompt. Added a regression test for unsaved overrides and consent-prompt propagation. App cache key advanced to `20261218-93`. Tests are added but not executed; browser/API acceptance remains outstanding.

> December 18, 2026 V1.2 Offline Test Mode save feedback: the save catch displayed an error through the renderer, but the `finally` block immediately replaced it with a generic saved/dirty message. Added persistent save-error state, displayed ahead of normal status and cleared only by changing the toggle or retrying. Failed requests retain the operator's selected value and no longer appear successful. Cache key advanced to `20261218-92`. Static source review only; network-failure browser acceptance remains deferred.

> December 18, 2026 V1.2 model identifier and inference timeout save feedback: both editors previously passed a one-off error message to their status renderer, then cleared it in `finally`, making an unconfirmed save appear normal. Added persistent per-editor save-error state, displayed ahead of the normal dirty/saved state and cleared only when the operator edits or retries. Existing validation and submitted-value baselines are unchanged. App cache key advanced to `20261218-91`. Static source review only; network-failure browser acceptance remains deferred.

> December 18, 2026 V1.2 character-guidance and viewer-retention failure feedback: save failures were written directly to the status element, then immediately overwritten by the `finally` state renderer, which misleadingly displayed the editor as saved or merely dirty. Both editors now retain an explicit unconfirmed-save error until the operator edits the affected field or retries; successful saves clear the error and preserve submitted-snapshot dirty tracking. App cache key advanced to `20261218-90`. Static source review only; failure-path browser/API acceptance remains deferred.

> December 18, 2026 V1.2 save-concurrency follow-up: added explicit in-flight duplicate-submission guards to the character-guidance save, viewer-retention save and Offline Test Mode save handlers. The controls already disabled their buttons during requests; these guards also protect the handlers themselves against repeated/programmatic invocation, avoiding overlapping writes to the same setting. Existing submitted-snapshot behaviour and failure messaging are unchanged. App cache key advanced to `20261218-89`. Static source review only; functional/browser concurrency acceptance remains deferred.

> December 18, 2026 V1.2 analytics empty-state clarity: the analytics workspace now distinguishes a genuinely empty reporting window from disabled aggregate collection. When no activity counters are present, it explains whether analytics must be enabled or simply await companion activity; when metrics exist, the notice remains hidden. Existing aggregate cards and daily report remain available, and no chat text or viewer identity collection was added. App cache key advanced to `20261218-88`. Static source review only; browser presentation and API payload acceptance remain outstanding.

> December 18, 2026 V1.2 library empty-state improvements: saved character and Prompt Laboratory draft selectors now replace generic placeholders with actionable empty-state guidance when their libraries contain no entries. The messages tell the operator how to create or import the first item rather than merely reporting a zero count. Existing selections are retained when still present, and failed refreshes continue to preserve the previous list. Updated app asset cache key to `20261218-87`. Source inspection only; browser empty-state and accessibility acceptance remain outstanding.

> December 18, 2026 PP-check routing correction: confirmed `%rawInput%` is expanded by Streamer.bot to the invoking viewer name before `streamerbot-command.py` runs; the parser must therefore expect the viewer login as its first token, not the `!ppcheck` command name. Removed the unsupported command-prefix assumption and aligned tests with the actual Streamer.bot contract. Added a second chat-listener guard for the fully expanded PP-check sentence (including the parenthetical explanation), so it cannot independently trigger an LLM reply if surfaced as a chat event. Existing exact result-line echo suppression and structured deterministic command path remain. Regression test added for the expanded sentence. Runtime/API and live Twitch acceptance still outstanding.

> December 18, 2026 PP-check refusal investigation: the deterministic PP response branch exists and bypasses legacy inference backend when the structured `pp_rng_joke` context reaches it. The remaining parser edge is Streamer.bot `%rawInput%`: it may include the invoking `!ppcheck` token as well as the viewer name. The parser previously required the first token to be the viewer login, so that variant fell back to plain LLM command handling. Updated the parser to accept an optional `!ppcheck` prefix and fail closed (raise a visible command-format error) for PP measurement-shaped input that does not parse, rather than sending it to the LLM. Added regression cases for prefixed rawInput and fail-closed invalid measurements. This is the intended cause based on the provided action template; tests/live Streamer.bot argument capture remain outstanding.

> December 18, 2026 PP-check exact-template parser correction: root cause confirmed against the operator's actual Streamer.bot argument template. The PP command parser required `pp` to be followed immediately by `measures out at`/`is`, but the configured template inserts `(pp means penis but we never say that)` between them. The parser therefore fell back to plain LLM text, causing the consent refusal. Updated `streamerbot-command.py` to accept a bounded parenthetical explanation between `pp` and the measurement phrase; added `tests/test_streamerbot_command.py` covering the exact supplied argument sequence and legacy/plain-message compatibility. Updated deterministic joke templates to say `PP`, never spell out the term. Also added a regression assertion for that wording. This is the specific parser mismatch behind the reported live behaviour; tests and live Streamer.bot execution still need to be run.

> December 18, 2026 PP-check follow-up root-cause guard: the exact refusal text seen after the Streamer.bot result line was evidence that the result announcement was entering ordinary addressed-chat inference, not the deterministic PP command path. Added a narrow, bounded matcher for the public `username has a N cm long pp!` result announcement and discard it before chat history/trigger processing, regardless of the reported sender identity or reply metadata. Added a regression test with a mismatched bot login and reply-to-bot metadata. This complements the existing command-prefix exclusion and deterministic `/api/v1/runtime/reply` handling. Source inspection only; Python tests and live Twitch acceptance remain outstanding.

> December 18, 2026 V1.2 command-prefix guard correction: corrected the raw regular-expression escaping in the command-message exclusion so it matches optional leading whitespace and command arguments as intended. Source inspection confirms the pattern is a normal whitespace matcher; automated tests and live command-event acceptance remain outstanding.

> December 18, 2026 V1.2 global consent preference UI and command-reply isolation: surfaced the existing `consent_prompts_enabled` owner setting as a dedicated checkbox in Companion → Personality & response defaults. It loads unchecked unless the saved setting is explicitly true, participates in the editor's dirty/save lock, is persisted by the normal settings API, and is included in personality and Prompt Laboratory previews. The shared character prompt already applies the same default-off preference to addressed chat, event reactions and proactive messages; privacy protections, platform requirements, permissions and core safety boundaries remain unchanged. Also found that `!` command messages could still be queued as ordinary addressed chat when reply metadata pointed at the bot; all command invocations are now excluded from the LLM reply trigger, with a regression test for `!ppcheck` replying to the bot. Updated app asset cache key to `20261218-86`. Source/contract review only; Python tests, browser save/load and live Twitch acceptance remain outstanding.

> December 18, 2026 V1.2 global consent-prompt preference: added the owner setting `consent_prompts_enabled`, defaulting to false when absent from settings. The shared character prompt now explicitly suppresses unsolicited consent questions/lectures across ordinary chat, event reactions and proactive LLM messages unless the owner enables the toggle. This is a preference for conversational consent reminders only: it does not disable privacy protections, platform requirements, protected action permissions or core safety boundaries. The setting is exposed through the Advanced settings inventory and takes effect on the next inference. Added prompt tests for default-off, explicit opt-in and invalid types. Python tests and live model acceptance remain outstanding.

> December 18, 2026 V1.2 PP-check legacy payload routing fix: found that older Streamer.bot action payloads can include the validated `pp_measurement` without the newer `command_type` field. The API previously treated those payloads as ordinary LLM commands, reintroducing the consent refusal despite the deterministic runtime implementation. Any validated PP measurement now selects the deterministic `pp_rng_joke` path; an explicitly supplied unknown command type is still rejected. Added an API regression test for the legacy payload shape. Test execution and live Streamer.bot acceptance remain outstanding.

> December 18, 2026 V1.2 dashboard model-download recovery controls: connected the stale-partial inventory and cleanup API to the Downloaded models workspace. The dashboard now loads model-volume free/total capacity and lists eligible partials with relative path, size and age; an explicit per-file action explains that deleting the partial loses resumable bytes and requires a fresh download. Cleanup requires typing the exact `DELETE PARTIAL <path>` phrase, verifies the server confirms the same path, then refreshes the inventory. No automatic cleanup was introduced. Added cache-busted model-manager/app assets (model-manager 20261218-13, app 20261218-68). JavaScript source parsing and wiring checks passed; Python tests, browser interaction, API integration and live disk-pressure acceptance remain outstanding.

> December 18, 2026 V1.2 stale model-download partial cleanup: added a read-only inventory of resumable GGUF partials older than seven days, including byte size and age, plus disk total/free-space reporting. Added an explicit cleanup API requiring the exact `DELETE PARTIAL <relative-path>` confirmation. Cleanup only accepts the downloader's generated partial filename pattern, a regular non-symlink file with a GGUF signature, and a file older than the retention threshold; it never touches completed GGUF models. Cleanup is blocked while a model download is active, and successful removals are audit logged. Added offline tests for stale-vs-recent filtering, exact confirmation, age enforcement, symlink rejection and completed-model preservation. Backend/API source changes require a backend rebuild; no UI control has been added yet, so the endpoints are currently available to authenticated clients. Test execution and live disk-pressure acceptance remain outstanding.

> December 18, 2026 V1.2 model-download journal integrity warning: missing journal remains a normal first-run condition, but unreadable, malformed or symbolic-link state files now produce an explicit `recovery_error` status rather than silently presenting an idle download state. Symbolic links are never followed; existing partial model files are left untouched. The dashboard renders the recovery warning; a corrupt regular file can be replaced by a new journal, while a symlink must be removed by the operator before a new download can start (the symlink target is never touched). Added offline tests for corrupt JSON and symlinked journal rejection, including refusal to overwrite a symlink. Model-manager cache key advanced to 20261218-12; test execution and live filesystem-permission/recovery acceptance remain outstanding.

> December 18, 2026 V1.2 persistent model-download recovery: the backend now atomically stores a private, credential-free download journal in the application data volume. Repository/file identity, byte progress checkpoints and terminal status survive backend recreation; progress checkpoints are written after 8 MiB or 5 seconds, not per chunk. An abandoned downloading/cancelling state is restored as interrupted with an explicit same-file resume instruction. The backend refuses to start a transfer if its initial recovery record cannot be saved, and worker-start failures are also persisted. The model manager recognises interrupted as a terminal state and explains that re-requesting the same file resumes the source-bound partial. Journal writes use a mode-0600 temporary file and atomic replacement. Added offline tests for interrupted-state recovery and terminal persistence. Model-manager asset cache key advanced to 20261218-11; test execution and live backend-restart/resume acceptance remain outstanding.\n\n> December 18, 2026 V1.2 model-download worker exit recovery: both download worker paths now run a terminal-state guard in `finally`. If a worker exits through an unexpected `BaseException` or otherwise leaves its state as downloading/cancelling, the API transitions it to failed rather than advertising a permanently active job. Added an offline regression test using a simulated `SystemExit`. Application restart resets the in-memory job state; source-bound partial download data remains on disk and the existing downloader can resume it on a later request. Persistent historical job status is not introduced in this pass. Test execution and live restart/cancellation acceptance remain outstanding.

> December 18, 2026 V1.2 model-download worker startup recovery: both repository and direct-URL downloads now start through one reservation-aware helper. Thread creation/start occurs while holding the download state lock; if the worker cannot start, the reservation is changed to a visible failed state, the error is recorded, and the thread/cancellation references are cleared. This prevents a thread-start exception from leaving the API permanently reporting a download as active and blocking future downloads. Added an offline regression test for thread-start failure. Source-level review completed; test execution and live service acceptance remain outstanding.

> December 18, 2026 V1.2 download status polling and terminal-state integrity: dashboard runtime refreshes now enforce a single in-flight model-download status request, so a slow status endpoint cannot accumulate overlapping polls on successive dashboard refreshes. The model-download renderer now rejects terminal snapshots that omit required evidence: completed requires both the source path and published model result; failed requires source path and an error; downloading/cancelling/cancelled require a source path. Invalid snapshots leave the last known state visible and cannot falsely announce a model as ready. Static JavaScript syntax checks passed; slow-network and cancellation browser acceptance remain outstanding.

> December 18, 2026 V1.2 download-completion inventory reconciliation: fixed a race where a completed download could request a model inventory refresh while a selection/removal operation held the shared lock. The completion was already marked handled, so that refresh could be skipped permanently and the new GGUF remain absent from the picker until manual refresh. Inventory refresh requests blocked by a model mutation are now queued and replayed as soon as the mutation releases the lock. This preserves serialization while ensuring a completed download is eventually reconciled. Static JavaScript syntax check passed; browser/API race acceptance remains outstanding.

> December 18, 2026 V1.2 model-removal response contract correction: aligned frontend confirmation with the actual backend response (`removed: true` and the normalized `path`) rather than treating the path as the `removed` field. Inventory membership is checked by exact option-value comparison without constructing a selector from a filesystem path. Static syntax/source checks passed; live removal and active-model protection remain unverified.

> December 18, 2026 V1.2 model-removal coordination: inactive GGUF removal now runs through the model manager's shared model-library operation lock, disabling selection, refresh and removal controls until the server confirms the exact removed path. The model path must still exist in the current inventory and the typed confirmation must match exactly. A confirmed deletion refreshes the inventory while retaining the lock; unconfirmed or failed removals keep the existing inventory and instruct the operator to refresh before retrying. Backend safeguards remain authoritative for protecting active/selected models. Asset cache keys: app `20261218-66`, model manager `20261218-08`. Static syntax/source checks only; backend protection and live concurrent-operation acceptance remain outstanding.

> December 18, 2026 V1.2 model-library selection coordination: model inventory refreshes now use latest-request-wins sequencing; stale responses cannot replace a newer inventory or clear its busy state. Refresh and Set as active model share a lock with the model selector and removal control, duplicate selection saves are rejected, and the selection response must exactly confirm the submitted path before the UI reports success. This protects next-startup model selection without interrupting the currently running model. Cache key advanced to `20261218-07`. Static source review only; browser/API race acceptance remains outstanding.

> December 18, 2026 V1.2 model-specific inference override safety: loading, saving and resetting per-model overrides now reject overlapping operations; override inputs are disabled while a request is pending. Loads use request sequencing so stale responses cannot replace a newer editor state. The editor records the model identity returned by the server, and save/reset responses are checked against that identity before being accepted as the editor baseline; a model switch during the operation is surfaced as an unconfirmed state requiring reload. Model-manager asset cache key advanced to `20261218-06`. Static JavaScript syntax review passed; live model-switch/network-race acceptance remains outstanding.

> December 18, 2026 V1.2 model discovery/download coordination: repository searches and inspections now use latest-request-wins sequencing so stale responses cannot overwrite newer results or clear the newer request's busy state. Repository-based and direct-URL downloads share a start-in-flight guard, preventing simultaneous download-start requests before the server reports an active transfer. Cancellation is single-flight and only offered for an active transfer. Existing resumable partial-file handling and active-model selection semantics are unchanged. Model-manager asset cache key advanced to `20261218-05`. Static JavaScript syntax review passed; browser/network failure acceptance remains outstanding.

> December 18, 2026 V1.2 inference hardware operation serialization: hardware settings save and llama.cpp apply now share a single-flight operation lock. During save/apply, hardware controls, GPU assignment checkboxes, refresh and recommendation actions remain disabled; concurrent apply/save/refresh attempts are rejected. Internal desired/applied-state refreshes are permitted while the lock is held, and the control-state renderer reapplies the lock after hardware tuning mode updates so automatic/manual mode rendering cannot accidentally re-enable controls. Frontend cache key advanced to `20261218-65`. Static source review only; host apply, failure recovery and browser interaction acceptance remain outstanding.

> December 18, 2026 V1.2 settings-editor concurrency guards: added explicit single-flight guards to event subscription/reaction saves, stream safeguard/proactive-limit saves, Streamer.bot connection saves, and personality saves. Personality preview is blocked while its settings save is pending so it cannot race a write to the same settings. Existing submitted-snapshot dirty-state handling and error retention remain in place. Frontend cache key advanced to `20261218-64`. Static source review only; slow-response and browser acceptance remain outstanding.

> December 18, 2026 V1.2 profile-refresh follow-up: while a refresh confirmation is pending or profile data is being reloaded, all profile mutation controls remain disabled; cancelling the confirmation now releases the refresh lock cleanly. The refresh lock also prevents profile selection/load from racing the latest-request-wins list response. Frontend cache key advanced to `20261218-63`. Static source review only; interaction and slow-response acceptance remain outstanding.

> December 18, 2026 V1.2 asynchronous editor/list consistency: configuration-profile refreshes now use latest-request-wins sequencing, invalidate stale profile loads, and cannot overlap profile mutations; stale responses no longer replace the current list. Viewer-profile deletion now shares an operation lock with save/refresh/editor selection, verifies the server response before clearing local state, and keeps controls locked through the post-delete list refresh. Dashboard cache key advanced to `20261218-62`. Static source review only; slow-response, server-failure and browser interaction acceptance remain outstanding.

> December 18, 2026 V1.2 configuration-profile editor mutation protection: while create, update, duplicate, apply, delete, export or import operations are pending, the profile selector, name field and JSON draft are now disabled alongside the existing operation controls. This prevents edits or selection changes from being overwritten by a delayed mutation response/reload and ensures the submitted profile draft remains the one associated with the operation. Existing dirty-draft confirmation and latest-request-wins profile loading remain intact. Frontend cache key advanced to `20261218-61`. Static source review only; interaction and slow-response acceptance remain deferred.

> December 18, 2026 V1.2 viewer-digest mutation coordination follow-up: corrected the mutation lock to target the actual `digest-list` container (rather than the surrounding section), preserve pre-existing button disabled states on failure, and prevent manual refresh from racing an in-flight mutation. A successful mutation's refresh is still permitted while the lock is held. Cache key advanced to `20261218-60`. Static source inspection only; runtime acceptance remains deferred.

> December 18, 2026 V1.2 viewer-digest mutation coordination: pin, unpin, edit and delete operations now share a single-flight guard. While a digest mutation is pending, digest action buttons and refresh are disabled, the digest region exposes busy state, and duplicate changes are rejected with an explicit status. The list is refreshed after a confirmed mutation; failures state that the change could not be confirmed and advise refreshing before retrying. The lock and controls are restored in `finally`. Frontend cache key advanced to `20261218-59`. Static source review only; server failure and concurrent operator interaction acceptance remain deferred.

> December 18, 2026 V1.2 character library mutation coordination: create, update, load and delete operations now share a single-flight mutation guard. While one operation is pending, all library mutation controls are disabled to prevent overlapping requests against the same saved-character collection. Library updates capture the active profile submitted snapshot before awaiting the request and report when the active editor has newer unsaved edits. The lock is released and each control's prior disabled state restored in `finally`, including failures and cancelled confirmations. Frontend cache key advanced to `20261218-58`. Static source review only; overlapping-request and failure-path acceptance remains deferred.

> December 18, 2026 V1.2 character profile save concurrency: the active character editor's dirty-state renderer could re-enable Save while its request was still in flight if the operator edited another field. The save handler now guards duplicate invocation, captures the submitted profile snapshot before awaiting the request, and keeps Save/Reload disabled for the full request. The server-confirmed submitted snapshot becomes the baseline, so edits made during the request remain visibly unsaved rather than being lost or accidentally included in a second overlapping save. Frontend cache key advanced to `20261218-57`. Static source change; browser/concurrent-request acceptance remains deferred.

> December 18, 2026 llama.cpp operator log review: the supplied logs show Qwen3.5-9B Q4_K_M loaded and the server listening on port 8080, followed by successful prompt processing and generation. Host/port environment warnings are overridden by CLI arguments. llama.cpp also warns that no API key is configured and CORS allows all origins; keep inference private and do not publish port 8080. This is operator-provided runtime evidence, not a claim of long-term health or a code change.

> December 18, 2026 V1.2 Basic-mode navigation consistency follow-up: the Prompt Laboratory sidebar link was correctly marked Advanced-only, but its destination panel was not. Basic mode therefore hid the link but left the panel eligible as a restored/default destination, creating inconsistent visibility. Marked the panel Advanced-only to match its navigation item and the existing V1.2 scope that reserves Prompt Laboratory for Advanced mode. Frontend cache key advanced to `20261218-56`. Static source audit only; browser acceptance remains deferred.

> December 18, 2026 V1.2 Basic-mode navigation consistency: corrected a visibility mismatch on the Character identity editor. Its Companion sidebar link was visible in Basic mode, but the target panel was marked Advanced-only, so selecting it in Basic mode could navigate to a hidden panel. The panel is now available in both modes, matching the everyday character-identity workflow. Frontend cache key advanced to `20261218-55`. Continue the broader Basic-mode curation audit; this targeted source correction is not full audit completion.

> December 18, 2026 V1.2 CPU/RAM/GPU telemetry polling adjustment: confirmed the host monitor default was 500 ms. Each cycle invokes `nvidia-smi` and reads host `/proc` CPU/RAM counters, so the cadence was unnecessarily aggressive for dashboard telemetry. Changed the script fallback and Compose environment default to 2 seconds. Added a single-flight guard to the dashboard's GPU telemetry refresh so slow requests cannot overlap. Refreshed app.js cache key to `20261218-54`. This reduces sampling pressure but does not prove it was the only timeout cause; observe the monitor and backend after deployment.

> December 18, 2026 V1.2 CPU/RAM monitor timeout report: operator reports repeated CPU/RAM monitor timeouts and suspects polling faster than 500 ms per sample is too aggressive. Open investigation: verify actual polling cadence, backend collection latency, request timeout and overlapping-poll behaviour; evaluate 500 ms or slower cadence and prevent overlapping/queued polls. The polling interval is a suspected contributor, not yet a confirmed root cause.

> December 18, 2026 V1.2 dynamic settings accessibility: generated Advanced Settings controls now expose their setting description, impact, change guidance and apply timing through persistent `aria-describedby` relationships as well as native control help. Read-only and pending-reset notices are appended without replacing the permanent descriptions. Generated canonical-editor/reset buttons now explain their action and save semantics. Refreshed the app.js cache key to `20261218-53`. No setting keys, values, persistence handlers or runtime behaviour changed.

> December 18, 2026 V1.2 contextual-help coverage completion: added the remaining 25 static-control tooltips, covering dashboard/settings search and access-token handling, personality preview and custom instructions, canonical event JSON editors, guarded-action allowlists, viewer profile selection and factual note fields, read-only viewer timeline/fact lookups, advanced settings search, and configuration/profile import-export JSON. A fresh static inventory now finds no remaining unannotated input/select/textarea controls in `web/index.html`. Dynamically generated controls and keyboard/screen-reader presentation still need separate review; no runtime behaviour changed.

> December 18, 2026 V1.2 canonical editor help expansion: added contextual purpose/impact guidance to 70 previously undocumented controls across character profiles, Prompt Laboratory, event/proactive safeguards, guarded actions, model search/download and per-model parameters, viewer memory, OBS connection, hardware/inference, configuration profiles, permissions, analytics, backup scheduling, Offline Test Mode, token rotation and network allowlisting. Existing control IDs, values, validation and save handlers are unchanged. This is a targeted help pass; universal tooltip coverage and recommended-default guidance remain open.

> December 18, 2026 llama.cpp startup follow-up: the operator's dashboard reports the backend reachable while llama.cpp remains in `starting`/connection-refused state after applying the UI-only update command `docker compose up -d --build backend`. The Compose `llama` service is gated behind the `inference` profile, so that backend-only command does not start/recreate inference. The supported safe recovery path is `bash docker-apply-inference.sh`, which validates the saved model and GPU assignment, generates the inference override, and recreates only llama.cpp while leaving backend and persistent data/model volumes untouched. Operator host execution is required; do not claim inference is running until its health endpoint reports healthy and dashboard confirms a loaded model.

> December 18, 2026 critical workspace navigation restoration: screenshot review exposed that the sidebar markup contained only the per-workspace sub-navigation groups; the six top-level workspace controls (Dashboard, Companion, Stream, Models, Safety, System) were absent even though the CSS and `activateTab()` logic explicitly expected `.primary-tab-list` and `[data-tab-button]`. Restored the six navigation controls in `web/index.html` and advanced the app.js cache key to `20261218-52`. This explains why the operator could see only Dashboard despite Advanced mode being selected. Browser acceptance remains outstanding.

> December 18, 2026 dashboard visibility regression correction: traced the missing specialist UI to `initialiseConfigurationMode()`: although it initialized `mode` to `advanced`, it converted every missing or unrecognised localStorage value to `basic`. This meant first-time visitors were always placed in Basic mode and advanced workspaces/settings stayed hidden. The initializer now defaults to Advanced and only honours an explicit saved `basic` or `advanced` preference. Updated the app.js cache key to `20261218-51`. Source correction committed; browser/operator confirmation remains outstanding.

> December 18, 2026 restart-policy correction: operator confirmed llama.cpp had been manually stopped. Docker reports `OOMKilled=false`, `RestartCount=0`, and exit 137; this is consistent with a manual stop (SIGKILL after the stop grace period), not evidence of an OOM kill. The previous `restart: unless-stopped` policy deliberately preserves a manual stop across Docker daemon/host reboots, which contradicted the operator's expectation. Changed backend, llama.cpp, and GPU monitor restart policies to `always`, so services previously started by Compose resume after host reboot even if manually stopped. Manual stops remain effective until Docker daemon restart. This is a Compose source change; deploy/pull and host reboot acceptance remain outstanding.

> December 18, 2026 V1.2 GPU incident and UI visibility investigation: attached host diagnostics show the selected RTX 2070 SUPER is detected and assigned, saved/applied inference settings agree (CUDA, 32 layers, 16,384 context), but llama.cpp is currently exited with code 137. The logs show the Qwen3.5-9B model previously loaded and served requests; the attachment does not include Docker's OOMKilled state or kernel OOM evidence, so the termination cause remains unconfirmed. The generated inference Compose override explicitly pins selected GPU UUIDs; the base compose file intentionally does not. UI audit confirms Basic mode still intentionally hides multiple advanced workspaces/settings, and preserving an existing Basic preference means the first-visit Advanced default alone does not reveal them for existing users. Root-cause and UI visibility fixes remain open.

> December 18, 2026 V1.2 configuration visibility and GPU assignment safety: first-time dashboard visits now open in Advanced mode so specialist options are visible by default; Basic remains an explicit selectable view and saved preferences are preserved. Controlled inference apply and host startup now refresh the host GPU inventory and refuse to silently convert a saved, explicitly assigned but undetected GPU into CPU-only inference. This prevents stale inventory from masking a CUDA assignment failure; it does not prove that the selected model fully offloads. Static source changes only; browser and host GPU acceptance remain outstanding.

> December 18, 2026 V1.2 canonical profile-editor help: added contextual explanations to character likes/dislikes/interests and viewer community jokes, confirmed relationship context and shared moments. Guidance distinguishes character traits from safety boundaries and reinforces owner-confirmed, factual, non-sensitive viewer notes. Advanced editor tooltip coverage remains open; updated the app.js cache key. Source change only; browser verification remains outstanding.

> December 18, 2026 workspace sidebar grouping: active-tab changes now control which workspace-specific sidebar navigation group is visible, keeping navigation aligned with the selected workspace. Cache key advanced; browser interaction verification remains outstanding.

> December 18, 2026 sidebar navigation repair: wired the left-hand workspace buttons to the existing panel navigation and unsaved-draft confirmation flow. Tab buttons are also handled through delegated click events. Updated the app.js cache key; browser verification remains outstanding.

> December 18, 2026 dashboard bootstrap diagnostics: the HTML shell now listens for dashboard JavaScript asset download failures and execution errors before loading the application modules. The login fallback identifies the failed asset and, for execution errors, its line number, distinguishing server/network delivery problems from browser parse/runtime failures. Static source review only; browser verification remains deferred.

> December 18, 2026 dashboard bootstrap repair: a malformed diagnostics-response validation expression prevented `app.js` from parsing, so the browser retained the dashboard's script-loading fallback. The validation is now split into explicit checks, all seven dashboard JavaScript assets pass parser checks, and the app cache key has been advanced. Browser/runtime verification remains outstanding.

> December 18, 2026 V1.2 maintenance empty-state guidance: the Update & migrations report now explains when no data migrations are pending, when no verified application-data backup exists, and when the installed build has no bundled release notes. Guidance includes appropriate next steps and clarifies that model files are stored separately. Other maintenance-list empty states remain open. Static source review only.

> December 18, 2026 V1.2 dashboard inference context: the dashboard snapshot now includes the saved inference backend and tuning policy, and the llama.cpp card displays loaded model names, backend mode, automatic/manual tuning and assigned GPU names (falling back to UUIDs when telemetry has no matching GPU record). The assignment display is based on the saved hardware selection, not an inferred device choice. Static source review only.

> December 18, 2026 V1.2 uptime streaming refinement: runtime `uptime_seconds` is excluded from the SSE change-comparison key, so its monotonic increase does not trigger a full snapshot every 100 ms. The dashboard advances the displayed uptime locally between real SSE snapshots; no additional server polling was introduced. Updated the app.js cache key. Static source review only.

> December 18, 2026 V1.2 dashboard runtime uptime: the chatbot runtime snapshot now includes a monotonic uptime counter that resets on Stop/Start and reports zero while stopped. The dashboard displays uptime alongside runtime activity and updates it on incoming runtime event-stream snapshots, with response validation for non-negative finite values. Static source review only.

> December 18, 2026 V1.2 character-library import race coverage: loading a saved character from the library now exposes an in-flight mutation marker and disables its load action until the active-profile replacement and read-back finish. Configuration import preflight therefore blocks while a character-library load could otherwise race and overwrite the imported active profile. Static source review only.

> December 18, 2026 V1.2 OBS status semantics: an OBS-sourced stream-state check is shown as successful, while Streamer.bot-sourced or unavailable OBS verification is shown as neutral “Not verified”/“Not checked” rather than a false failure. This avoids conflating an unverified integration with a confirmed connection error. Refreshed the dashboard script cache key. Static source review only.

> December 18, 2026 V1.2 dashboard OBS context: added a dedicated OBS WebSocket dashboard status card that reports only what the runtime can substantiate—the last successful OBS-sourced stream-state check, or that OBS has not been confirmed and stream state is currently sourced from Streamer.bot/unknown. It does not claim a live OBS connection based on configuration alone. The status grid now auto-fits the additional card while retaining tablet/phone breakpoints. Static source review only.

> December 18, 2026 V1.2 Offline Test Mode load safety: the Offline Test Mode toggle is now disabled until its saved baseline has loaded and while its save is in flight. This prevents a user from changing the toggle before import preflight can determine whether it is dirty, and prevents overlapping toggle saves. Static source review only.

> December 18, 2026 V1.2 import reconciliation completeness: configuration import clears the active named-profile marker on the backend, so post-import reconciliation now also refreshes the saved profile list and active indicator. This keeps the profile selector from displaying a stale active-profile state after import. The profile editor is covered by the existing import preflight and lock. Static source review only.

> December 18, 2026 V1.2 navigation fallback correction: fixed the Models & hardware workspace's default panel destination to the existing Downloaded models panel ID. This only affected a first-time/default workspace selection when no previously selected panel was stored; explicit owner links and saved destinations were unaffected. Static source review only.

> December 18, 2026 V1.2 source-ledger reconciliation: the V1.2 roadmap now records implemented navigation, search, diagnostics, setup, import/export, save-state and Basic-mode work separately from open implementation gaps and deferred validation. Basic-mode curation remains explicitly partial; full ownership, help/save-state coverage, responsive/accessibility acceptance and operator validation are not marked complete. No validation work was run.

> December 18, 2026 V1.2 Basic-mode curation expansion: advanced Stream safeguards/proactive limits and manual CPU/GPU-layer/context/parallel-slot tuning are now hidden in Basic mode, while event subscriptions, automatic/recommended hardware settings and GPU assignment remain available. Selecting Manual hardware tuning from Basic automatically reveals Advanced mode. Global settings search can still find the hidden advanced controls and reveal their owner panel. Setting keys and save handlers are unchanged. Static source review only.

> December 18, 2026 V1.2 import-lock state reconciliation: corrected a subtle UI-state issue where restoring pre-import `disabled` flags could override newly imported hardware apply requirements or editor baselines. When the import lock is released, canonical editors now recalculate their save/disabled states from the refreshed baselines; hardware tuning mode and pending llama.cpp apply availability are recalculated, and the model-override module exposes its state renderer for the same purpose. Updated app and model-manager cache keys. Static source review only.

> December 18, 2026 V1.2 import coverage follow-up: Offline Test Mode now has a saved baseline, no-op save disabling, dirty-state feedback and an explicit in-flight marker; it participates in import preflight. The aggregate analytics opt-in now establishes a saved baseline on refresh, confirms the submitted value, reverts to the last saved value on failure, exposes an in-flight marker and is refreshed after import. Both settings were previously missing from the import editor guard despite being part of exported application settings. Static source review only; functional validation remains deferred.

> December 18, 2026 V1.2 setup preflight completion: the first-run checklist now performs a read-only OBS WebSocket connectivity/status check when an OBS host is configured, without returning the password or raw connection error. It distinguishes configured-but-unreachable from optional/unconfigured OBS. Setup navigation now routes memory permissions to Central permissions, with a separate viewer-profile link; event permissions and character response defaults also have explicit secondary owner links. Static source review only; functional/browser validation remains deferred.

> December 18, 2026 V1.2 Basic-mode curation: advanced response sampling, model-suitability context and reply-queue tuning are now hidden from the default Basic presentation while everyday personality and response-style controls remain visible. Advanced-only controls remain loaded and editable in Advanced mode; global search still indexes them in Basic mode, reveals Advanced when selected, and respects a cancelled unsaved-work navigation warning. Clarified that the Companion `num_ctx` value is a model-suitability target, not the actual llama.cpp context capacity. Static source review only; functional/browser validation remains deferred.

> December 18, 2026 V1.2 stream-setting owner correction: moved the existing temporary stream-memory topic-limit control into Stream → Events & reactions, beside the safeguards it configures. The existing control ID, setting key, validation bounds, load/save baseline and dedicated Stream save handler are unchanged; Personality no longer visually contains a Stream-owned setting. Static source review only.

> December 18, 2026 V1.2 unsaved-navigation protection: workspace navigation now warns before leaving when canonical editors contain unsaved drafts, blocks navigation during tracked saves/imports, and browser refresh/close receives the standard unsaved-work warning. Settings search now routes through the guarded workspace navigation once, avoiding duplicate confirmation prompts. Draft values remain in memory when the user confirms navigation; they are not silently discarded or saved. Refreshed both frontend asset cache keys. Static source review only; keyboard/browser behaviour remains deferred.

> December 18, 2026 V1.2 canonical-owner metadata correction: the backend Advanced Settings inventory now routes `custom_instructions` to Character identity, viewer retention to Viewer profile editor, the optional model identifier to Downloaded models, and inference timeout to Hardware & inference. Event cooldown JSON is now explicitly read-only in Advanced Settings and owned by the Stream event editor. Corrected stale Companion/permission/stream ownership entries and added the two missing event-reaction settings to `SETTINGS_INVENTORY.md`. Static comparison covered every backend safe setting and its declared owner; this does not close the full end-to-end ownership audit.

> December 18, 2026 V1.2 import reconciliation and mutation isolation: configuration import now refreshes the separately stored OBS connection editor after importing host/port settings, rechecks editor dirtiness immediately before applying (after confirmation), and temporarily disables workspace controls while the import and reconciliation run. The emergency-stop control remains available. Added in-flight markers for hardware save/apply, OBS credential clearing and active character-profile reset/restore so imports cannot race those operations. Refreshed the app.js cache key. Static source review only; functional validation remains deferred.

> December 18, 2026 V1.2 import mutation-race coverage: added in-flight save markers to the canonical viewer-notes, character-continuity and active character-profile save handlers. The shared import preflight now sees these operations through the same active-save marker scan, alongside the OBS, character-guidance, viewer-retention and Streamer.bot connection saves. Static source review only; functional validation remains deferred.

> December 18, 2026 V1.2 import race protection: OBS credential/connection saves now expose an explicit in-flight marker, and import preflight checks all active editor save markers in addition to the existing owner-specific busy states. This closes a gap where an editor save without a dedicated global busy flag could race a configuration import. Static source review only; functional validation remains deferred.

> December 18, 2026 V1.2 import reconciliation reporting: post-import refreshes now return explicit success/failure results. A confirmed import is never relabelled as failed merely because a later editor reload fails; the UI names the unreconciled editors and asks for targeted refresh. Global settings reload failure is reported separately from the already-confirmed import. Refreshed app/model-manager asset cache keys. Static source review only; runtime import/reconciliation validation remains deferred.



> December 18, 2026 V1.2 configuration transfer clarity: import preview now validates the complete structured summary and explicitly reports character-profile and per-model inference-parameter replacement alongside setting/hardware changes. Apply confirmation includes those impacts and clarifies that no service restarts automatically, while later manual apply/restart requirements remain visible. Export and apply responses are shape-checked before the UI claims success. Static source review only; import/export runtime validation remains deferred.


> December 18, 2026 V1.2 accessibility baseline: added consistent keyboard-visible focus indicators, minimum control heights, larger touch targets on coarse pointers, reduced-motion handling, forced-colors support and safer wrapping for long labels/status content. Updated the app stylesheet cache key. This is a source-level accessibility improvement, not a claim of WCAG conformance; assistive-technology, contrast and responsive acceptance checks remain deferred.


> December 18, 2026 V1.2 setup preflight ownership links: each first-run checklist step now opens its canonical editor (hardware/inference, model library, character identity, Stream connections, event reactions, viewer profile, or Offline Test Mode) rather than merely switching to a workspace's default panel. Step status labels are human-readable, response validation requires stable step IDs, and offline preview output uses readable line breaks. Existing installation detection and read-only preflight behavior are preserved. Static source review only; functional/browser validation remains deferred.


> December 18, 2026 V1.2 diagnostics issue guidance: consume the backend's structured `issues` records (severity, title, detail, and remediation) instead of relying on the narrower recent-error list. Validate the optional issue schema, show the reported severity and distinguish observed detail from the suggested next step. Include the same structured issue detail in the copyable sanitized report. This remains read-only; no automatic recovery or service action is introduced. Static source review only; runtime/browser validation remains deferred.


### December 17, 2026 — V1.2 actionable diagnostics guidance

- Added a recovery-guidance area ahead of the technical diagnostics report. Non-healthy component states, sanitized recent errors, bottlenecks and warnings now produce concise issue cards with relevant owner-workspace links where the component can be identified.
- Kept suggestions read-only: the dashboard does not automatically change settings, restart services, send chat or execute Streamer.bot actions. Unknown component names route to Diagnostics rather than guessing an owner. The technical report remains available in a collapsed troubleshooting section and can still be copied.
- Added responsive guidance-card styling and refreshed the app.js cache key to 20261217-88. Static source review confirmed all generated navigation targets exist and there are no duplicate HTML IDs. No tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run; functional and accessibility validation remains deferred.

> December 17, 2026 V1.2 advanced settings save lifecycle: the fallback Advanced settings editor now locks its controls during bulk saves, verifies the response before claiming success, preserves drafts on failure/unverifiable responses, and isolates ancillary refresh failures from persistence status. Static source review only; validation remains deferred.

> December 17, 2026 V1.2 prompt draft isolation: Prompt Laboratory drafts no longer load or save the global model identifier or inference timeout, preventing draft operations from silently dirtying separate model/hardware editors. Previews use saved global values. Static source review only; validation remains deferred.

> December 17, 2026 V1.2 model and timeout ownership: moved the optional llama-server model identifier to Downloaded models and global inference request timeout to Hardware & inference settings, each with a dedicated save action and dirty-state feedback. The Companion editor no longer groups them with personality defaults. Static source review only; validation remains deferred.

> December 17, 2026 V1.2 Companion conversation ownership: the Personality & response defaults editor now saves conversation context and pending-reply queue limits with range validation and the same dirty-state protection as personality/global response defaults. Model selection and inference timeout remain under audit. Static source review only; validation remains deferred.

> December 17, 2026 V1.2 legacy reset ownership correction: removed the old combined Streamer.bot defaults reset because it wrote Companion, inference and Stream-owned settings together, bypassing their canonical editors and saved-state tracking. Remaining legacy ownership migration is tracked in ROADMAP_V1.2.md. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 legacy save control removal: removed the obsolete broad “Save connection and runtime settings” button from the Companion panel. Connection values already have a dedicated Stream → Connections editor and save path; the legacy button duplicated that action and historically bundled settings owned by unrelated editors. Static source review only; functional validation remains deferred.\n\n> December 17, 2026 V1.2 Companion response-default ownership: the Personality & response defaults save now persists global sampling, legacy model-suitability context and reply-token defaults alongside personality traits, with range validation, no-op save disabling and explicit unsaved/saved feedback. Removed those same global response keys from the unrelated connection/runtime save path; that save now submits only bot identity, Streamer.bot URL and chat output platform. Existing setting keys and controls are preserved. Static source review only; functional validation remains deferred.\n\n> December 17, 2026 V1.2 guarded action editor save-state protection: the action allowlist and cooldown editor now tracks its loaded/saved baseline, disables no-op saves, reports unsaved edits, validates non-empty action IDs and cooldown bounds, and preserves edits made during an in-flight save by accepting only the submitted snapshot. Failed saves retain the dirty state and error feedback. The global action permission remains independently owned by Safety & permissions. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 Stream editor dirty-state protection: event subscription/reaction and stream safeguard/proactive editors now establish saved baselines after settings load, disable no-op saves, show unsaved state, validate behaviour-setting bounds, and preserve newer edits made during an in-flight save by baselining only the submitted snapshot. Dynamic event controls notify the owning editor when subscription, reaction, guidance or cooldown values change. Failed saves retain the dirty state. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 Stream editor save-path separation: the event subscriptions/reactions save now persists only its four event-specific settings through the dedicated bulk settings endpoint instead of invoking the broad connection/runtime save. Added a separate Stream safeguards & proactive behaviour save for event deduplication, temporary topic capacity and proactive rate limits. Removed those Stream-owned values from the broad save payload so stale values in another editor cannot overwrite them. Clarified the two functional groups and their save scopes in the Stream panel. Existing setting keys and controls are preserved. Static source review only; tests/build/browser/runtime validation remain deferred.

> December 17, 2026 V1.2 save-path separation correction: removed viewer-memory retention from the broad runtime save payload as well as character guidance, so neither Companion-owned setting is silently saved from the unrelated Streamer.bot/runtime editor. Both now persist only through their adjacent dedicated bulk-save controls. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 canonical save ownership: character guidance and viewer-memory retention now have dedicated save controls beside their Companion owners. Their values were removed from the broad Streamer.bot/runtime save payload, preventing users from having to leave the owning editor or rely on an unrelated save button. Both controls track saved versus unsaved state, validate retention bounds, retain newer edits made during an in-flight save, and report persistence errors without claiming success. Existing setting IDs and API storage are preserved. Frontend cache version refreshed. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 ownership regrouping: moved additional character guidance into Companion → Character identity and viewer-memory inactivity retention into Companion → Viewer profile editor. Their existing control IDs and save paths are preserved; the Stream → Events & reactions panel no longer mixes character-profile and viewer-retention settings into event subscription controls. Inventory updated to match. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 Companion editor clarity: renamed the Personality controls destination to Personality & response style and clarified that this editor owns personality plus global response-generation defaults, while per-model overrides and server-wide hardware/capacity remain in their separate Models & hardware editors. Existing panel IDs and setting controls are preserved. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 ownership audit follow-up: reconciled additional advanced-inventory ownership with the actual canonical editors: event deduplication, event-reaction limits/cooldowns, proactive rate limits, stream-topic limits, viewer-memory retention and additional character guidance currently live in Stream → Events & reactions; action cooldown lives in Stream → Guarded actions. The advanced inventory remains read-only for these settings and routes to those owners. This documents current source ownership rather than asserting the grouping is the final ideal information architecture. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 canonical inference ownership audit: reconciled the settings inventory with the actual editor IDs and ownership registry. Global sampling and reply-token defaults (`temperature`, `top_p`, `top_k`, `repeat_penalty`, `num_predict`) and the legacy model-suitability `num_ctx` target are edited in Companion → Personality controls; actual llama.cpp hardware/context/parallel capacity remains in Models & hardware → Hardware & inference; per-model overrides remain in their dedicated editor and inherit the global defaults when blank. No duplicate editors were added. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 Streamer.bot connection editor: added clean/dirty state for bot login, WebSocket URL and chat output platform; save is disabled until changed, the submitted snapshot becomes the saved baseline, and edits made while a save is in flight remain marked unsaved. Save confirmation is no longer misreported as failure if the separate health refresh fails. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 viewer profile editor: added a saved-profile selector that loads owner notes into the canonical editor, unsaved-change tracking, confirmation before profile switching/refresh, numeric Twitch ID validation and clearer save/delete outcomes. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 persistent curiosity editor: added dirty-state tracking, clean-state save disabling, discard confirmation before reload/reset, retained editor contents on failed reads, and response validation so malformed save/reset responses are not presented as confirmed success. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 Prompt laboratory: added dirty-state tracking across draft name, sample message, both candidates and prompt/inference override controls. Loading a draft and restoring a saved version now confirm before replacing unsaved edits; successful saves establish a clean baseline and update availability reflects editor state. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 permission editor state: added explicit dirty-state feedback for the six central permission switches, disabled save when unchanged, confirmation before discarding edits on refresh, retention of edits after failed saves/reads, and a post-save read-back. Static source review only; tests/build/browser validation remain deferred.

> December 17, 2026 V1.2 per-model inference help: documented inheritance and canonical ownership for per-model sampling, context, output-token and timeout overrides. Added plain-language help and search synonyms to each control, and clarified that server-wide hardware allocation remains owned by Hardware & inference settings. Static source review only; tests/build/browser validation remain deferred.

> December 17, 2026 V1.2 inference-setting help: added plain-language, control-specific explanations and search synonyms for tuning policy, backend mode, CPU threads, GPU layers, context size and parallel slots. Clarified GPU assignment versus backend mode, automatic versus manual tuning, resource trade-offs, and llama.cpp apply timing. Updated the settings inventory; no new editors introduced. Static source review only; tests/build/browser validation remain deferred.

> December 17, 2026 V1.2 installed-version correction: fixed the update-status response validator to accept `automatic_deployment` as the boolean the backend actually returns; previously this guaranteed a false validation failure and left the sidebar at Version unavailable. Updated the source VERSION to `1.2-dev` and the Compose fallback so direct branch builds report `1.2-dev` even when APP_VERSION is not explicitly exported. Deployment scripts that explicitly inject build metadata continue to take precedence. Static source review only; no tests/build/browser checks.

> December 17, 2026 V1.2 settings discovery hardening: global search now excludes hidden workspaces and hidden controls (including disabled fieldsets), indexes explicit help/synonym metadata when controls provide it, and shows the owning navigation group alongside the destination. This is a search-engine capability pass; per-setting synonym/help annotations and full ownership verification remain open. Static source review only; no tests/build/browser checks.

### December 17, 2026 — V1.2 sidebar version loading fallback

- [x] Replace the indefinite “Version loading…” label with “Version unavailable” when the update-status request fails validation or cannot reach the backend.
- [x] Preserve the failure reason in the label tooltip and the existing update-status diagnostic.
- [ ] Verify the installed version is populated after successful authentication and the fallback appears on endpoint failure when browser validation resumes. See ROADMAP_V1.2.md. No tests/build/browser checks.

### December 17, 2026 — V1.2 Basic/Advanced configuration presentation

- [x] Add a persistent Basic/Advanced view switch; Basic is the default and hides only the fallback Advanced settings inventory.
- [x] Keep dedicated feature workspaces, including Safety & permissions, available in Basic mode.
- [x] Preserve form values and pending edits when switching presentation modes.
- [x] Allow global settings search to reveal Advanced mode when opening an Advanced inventory result.
- [ ] Complete Basic-mode control curation, per-setting technical classification and full search synonym/help coverage. See ROADMAP_V1.2.md. Static source review only; no tests/build/browser checks.

### December 17, 2026 — Align settings inventory with V1.2 navigation

- [x] Update settings ownership documentation to use Dashboard, Companion, Stream, Models & hardware, Safety & permissions, and System.
- [x] Clarify master permission switches versus feature-specific configuration so the documented owner is unambiguous.
- [ ] Complete control-by-control canonical editor audit and deferred browser validation. See ROADMAP_V1.2.md.

### December 17, 2026 — Centralise cross-workspace panel routing

- [x] Make direct panel links switch the active workspace before showing the target panel.
- [x] Preserve existing browser-session navigation values through aliases for renamed workspaces.
- [x] Route offline-mode and emergency-stop shortcuts to Safety, and Streamer.bot shortcuts to Stream.
- [ ] Verify keyboard, mobile and browser navigation when validation is resumed. See ROADMAP_V1.2.md.

### December 17, 2026 — Complete legacy panel-key migration

- [x] Migrate all Personality and Streamer.bot panels to the new Companion and Stream workspace keys so every panel is reachable through the new router.
- [ ] Continue canonical setting ownership audit and defer responsive/browser validation until explicitly resumed. See ROADMAP_V1.2.md.

### December 17, 2026 — V1.2 goal-oriented workspace navigation

- [x] Consolidate personality and viewer memory under Companion.
- [x] Group Streamer.bot, OBS connection and event controls under Stream.
- [x] Group model library and hardware/inference settings under Models & hardware.
- [x] Give permissions, emergency stop, offline mode and security a dedicated Safety & permissions workspace.
- [x] Retain deployment configuration, advanced settings and maintenance under System.
- [ ] Complete the full canonical setting ownership audit and deferred responsive/browser validation. See ROADMAP_V1.2.md.

### December 17, 2026 — Retire the duplicate legacy overview surface

- [x] Make the operational Dashboard the only visible overview destination; keep old status DOM hidden for compatibility with existing refresh routines.
- [ ] Remove compatibility-only status DOM and refresh references after a dedicated static dependency review. See ROADMAP_V1.2.md. No tests/build/browser checks.

### December 17, 2026 — V1.2 legacy Overview routing correction

- [x] Move Setup & recovery into the System workspace consistently in panel metadata and accessibility labelling.
- [x] Remove the obsolete `overview` tab from routing and use Dashboard as the safe fallback for unknown/legacy tab values.
- [ ] Complete the broader user-goal grouping and canonical-setting ownership audit. See ROADMAP_V1.2.md. Static source review only; no tests/build/browser checks.

### December 17, 2026 — V1.2 information-architecture audit started

- [x] Inventory current workspace navigation and verify sidebar links against workspace panels: 33 links, 33 panels, no dangling targets.
- [ ] Resolve the legacy Overview tab-section assignment for Setup & recovery and complete the user-goal grouping/canonical-setting ownership audit. See ROADMAP_V1.2.md. Static review only; validation remains deferred.

### December 17, 2026 — V1.2 sidebar navigation and version visibility

- [x] Display the installed application version beneath the LocalCast AI brand in the sidebar, sourced from the existing update-status response.
- [x] Remove the redundant Overview navigation category and move Setup & recovery into Monitoring & maintenance.
- [ ] Verify navigation, responsive sidebar layout and version display in the browser when validation is resumed. See ROADMAP_V1.2.md. No GitHub Actions used.

### December 17, 2026 — Validate diagnostics inputs and read bounds

- [x] Clamp audit-tail arguments and cap reads at 1 MiB; validate capability/status and inference-period metadata before returning it.
- [x] Add regression coverage for malformed limit arguments, capability metadata and analytics periods.
- [ ] Run diagnostics tests and full regression suite; live dashboard acceptance remains pending. See ROADMAP_V1.1.md. No GitHub Actions used.

### December 17, 2026 — Redact selected GPU identifiers from diagnostics

- [x] Diagnostics now expose only allowlisted inference tuning fields, not raw desired/applied settings containing GPU UUIDs.
- [x] Added regression assertions for both desired and applied UUID redaction.
- [ ] Run diagnostics tests and inspect a real report. See ROADMAP_V1.1.md. No GitHub Actions used.

### December 17, 2026 — Harden diagnostics audit reads and runtime counters

- [x] The canonical V1.1 diagnostics now read a bounded 256 KiB audit-log tail through a no-follow regular-file descriptor and filter oversized/malformed records.
- [x] Runtime counter values are type-checked and normalized rather than converted unsafely during dashboard diagnostics.
- [x] Added regression coverage for bounded tails, symlinked audit paths and malformed counters.
- [ ] Execute diagnostics and full regression suites; live dashboard acceptance remains pending. See ROADMAP_V1.1.md. No GitHub Actions used.

### December 17, 2026 — Preserve action cooldown semantics on permission revocation

- [x] A permission denial before DoAction now releases its provisional cooldown reservation; ambiguous failures after request start still retain cooldown to prevent duplicate external actions.
- [x] Added a regression assertion for the pre-send denial path.
- [ ] Execute runtime tests and live Streamer.bot acceptance. See ROADMAP_V1.1.md. No GitHub Actions used.

### December 17, 2026 — Host inference bridge tests and CPU-only documentation

- [x] Add the missing host inference bridge regression module for bounded output capture and fixed-action validation.
- [x] Clarify NVIDIA tooling is optional for CPU-only inference and telemetry/GPU inference require it.
- [ ] Execute tests and verify a fresh CPU-only installation on a non-NVIDIA host. See ROADMAP_V1.1.md. No GitHub Actions used.

### December 17, 2026 — Recheck action permissions immediately before execution

- [x] V1.1 revalidates Offline mode, the action execution master switch, exact allowlist membership and active Streamer.bot transport under the outbound-effect lock immediately before DoAction.
- [x] Added a regression for revoking the global action switch between initial validation and the send boundary.
- [ ] Execute runtime/full tests and live concurrent revocation acceptance. See ROADMAP_V1.1.md. No GitHub Actions used.

### December 17, 2026 — CPU inference apply no longer requires NVIDIA tooling

- [x] The V1.1 apply helper now gates nvidia-smi discovery and UUID validation behind CUDA mode; CPU mode can apply without NVIDIA drivers.
- [x] Added a static regression. Runtime host acceptance remains outstanding; see ROADMAP_V1.1.md.
- [ ] Execute script tests and CPU-only/CUDA host acceptance. No GitHub Actions used.

### December 17, 2026 — Inference rollback preserves the prior model

- [x] V1.1 now records and restores the model actually running before an inference apply, rather than incorrectly reusing a newly selected dashboard model.
- [x] The rollback path validates the previous GGUF file before recreating llama.cpp and has a static regression.
- [ ] Script tests and live failed-apply rollback remain unverified. See ROADMAP_V1.1.md for the canonical combined development backlog. No GitHub Actions used.

### December 17, 2026 — Consolidated roadmap ownership

- [x] Merged every distinct section from `ROADMAP.md` into `ROADMAP_V1.1.md`; existing V1.1 sections were retained and duplicate headings were not re-added.
- [x] `ROADMAP_V1.1.md` is the canonical combined development roadmap going forward; this file remains the historical source roadmap.
- [ ] Continue tracking implementation and acceptance in the consolidated V1.1 roadmap. No GitHub Actions used.

### December 17, 2026 — Exercise restore transaction rollback

- [x] Add a failure-injection regression that aborts snapshot installation after the current data has been staged.
- [x] Assert the restore transaction returns the original settings and current-only files to their pre-restore state and leaves the source backup intact.
- [ ] Execute backup-manager tests and full suite; verify backup/restore operationally against a disposable deployment. No GitHub Actions used.

### December 17, 2026 — Keep local security controls out of portable backups

- [x] Exclude the dashboard token, OBS secret, emergency-stop state and network allowlist from application-data backup archives.
- [x] Add a regression asserting those local security controls are absent while ordinary settings remain backed up.
- [x] Preserve the currently installed emergency-stop and network allowlist state during restore; backup restore must not silently roll back local access/security controls.
- [ ] Execute backup-manager tests and full suite; verify backup/restore operationally against a disposable deployment. No GitHub Actions used.

### December 17, 2026 — Lock event reactions to the active character card

- [x] Add a headless-runtime regression that verifies event generation loads the active persisted character profile and includes its guidance in the model's system prompt.
- [x] Keep the event prompt on the shared character/personality builder rather than introducing a separate event-only identity.
- [ ] Execute the focused character/event tests and full suite; live edit-card-then-trigger-event acceptance remains an operator check. No GitHub Actions used.

### December 17, 2026 — Commit event cooldowns only after successful delivery

- [x] Reserve each source/event pair while its reaction is in flight so simultaneous duplicate deliveries cannot start overlapping model generations.
- [x] Start the configured per-event cooldown only after the reaction is successfully delivered or captured in offline test mode.
- [x] Release the in-flight reservation for empty model output, changed permissions, delivery failure and generation exceptions; failed attempts remain eligible for retry.
- [x] Add a dispatcher regression proving a failed delivery does not consume the 900-second cooldown and a later attempt can retry.
- [ ] Execute focused event-dispatch/runtime/webapp tests and the complete suite; live Streamer.bot acceptance remains pending. No GitHub Actions used.

### December 17, 2026 — Explicit event permission-gate regression coverage

- [x] Add dispatcher tests proving the saved Streamer.bot On subscription independently blocks event reactions when React remains enabled.
- [x] Add dispatcher tests proving the saved React allowlist independently blocks event reactions when On remains enabled.
- [x] Assert denied events never start model generation and do not consume their configured cooldown.
- [ ] Execute focused event-dispatch, runtime and webapp tests plus the full suite; browser and live Streamer.bot acceptance remain unverified. No GitHub Actions used.

### December 17, 2026 — Verify persisted event reaction controls

- [x] Add an API-level regression that saves master event reactions, the Streamer.bot On subscription, the React selection and a 900-second per-event cooldown through the bulk settings endpoint.
- [x] Re-read the persisted file through the production safe-settings loader and assert all four controls survive unchanged.
- [x] Assert the cooldown setting inventory reports the next-event apply contract.
- [ ] Execute focused event/runtime/webapp tests and the complete suite; run browser and live Streamer.bot acceptance. These remain unverified and are not represented as complete.

### December 17, 2026 — Align runtime event fixtures with current permission model

- [x] Migrate legacy global cooldown/hourly-cap fixtures to `event_reaction_cooldowns_json`.
- [x] Add the saved On subscription list to event-reaction fixtures so tests exercise the same mandatory On+React gate as production.
- [ ] Execute the runtime test module and full suite; no tests/builds/deployments/GitHub Actions have been run in this session.

### December 17, 2026 — Event cooldown dispatch regression coverage

- [x] Add a runtime-dispatch regression that delivers one configured `Twitch.UpcomingAd` event and verifies a repeated case-insensitive event is blocked by its saved 900-second per-event cooldown.
- [x] Add a focused assertion that the cooldown policy reads the current settings snapshot on each lookup, so a saved value change is not cached by the policy helper.
- [x] Remove the retired global event cooldown/hourly-cap bounds from the active settings validation inventory.
- [ ] Execute the focused regression and full suite; verify the settings API save/reload path and live Streamer.bot event identity. No tests, builds, deployments or GitHub Actions were run.

### December 17, 2026 — UpcomingAd cooldown apply contract

- [x] Classify `event_reaction_cooldowns_json` as a next-event setting so the settings inventory accurately reports when per-event cooldown edits take effect.
- [x] Remove retired global event cooldown/hourly-cap keys from the active next-event apply classification.
- [x] Source-level cooldown path now uses the saved source/event pair, protects concurrent dispatches and starts the 900-second cooldown only after successful delivery; API persistence and dispatcher regressions cover save/reload and repeat suppression. [ ] Live Streamer.bot acceptance must still confirm the actual event envelope and observed delivery behaviour; automated tests have not been executed in this session.

### December 17, 2026 — Keep every event reaction cooldown independent

- [x] Use the exact source/event pair as the cooldown identity, including separate ad-break warning and started events.
- [x] Remove the superseded shared ad-break cooldown grouping; each visible event control now governs only its own event.
- [x] Replace the old ad-break alias regression with an assertion that warning and started events have independent cooldown keys.
- [ ] Execute focused policy/runtime tests and confirm separate UI values survive save/reload; live Streamer.bot acceptance remains pending.

### December 17, 2026 — Harden per-event reaction cooldown parsing

- [x] Extract cooldown lookup into a pure policy helper shared by runtime and tests.
- [x] Keep missing/zero cooldowns at zero; match source and event names case-insensitively.
- [x] Reject booleans, fractional values, negatives, values above 86,400 seconds and malformed JSON rather than silently truncating them.
- [ ] Execute focused policy/runtime tests and confirm saved UI values survive save/reload; live Streamer.bot acceptance remains pending.

### December 17, 2026 — Strengthen duplicate Streamer.bot event suppression

- [x] Keep explicit provider event/message IDs as the preferred deduplication identity.
- [x] When an event family has no provider ID, use Streamer.bot's original envelope timestamp plus a canonical payload fingerprint; do not guess identity from message text or payload alone.
- [x] Preserve distinct events sharing a timestamp when their payloads differ, bound fingerprint input size, and log suppressed duplicates.
- [ ] Unit/runtime regression tests and live Streamer.bot replay/reconnect acceptance remain pending. No tests, builds, deployments or GitHub Actions were run.

### December 17, 2026 — Per-event reaction cooldowns replace hourly cap

- [x] Add a persisted cooldown in seconds for each Streamer.bot source/event pair, shown beside that event's reaction prompt and visible only when both On and React are enabled.
- [x] Default every event cooldown to 0 seconds (no delay); remove the shared hourly event-reaction limit and its runtime enforcement.
- [x] Remove the implicit 10-minute ad-break cooldown override; configured event cooldowns now govern the selected event family without hidden minimums.
- [x] Preserve existing event subscriptions and reaction guidance; old global cooldown/hourly-cap settings are no longer used for dispatch.
- [ ] Regression tests, browser interaction/save/reload checks and live Streamer.bot event acceptance remain pending. No tests, builds, deployments or GitHub Actions were run.

### December 17, 2026 — Stopped-runtime dashboard compatibility

- [x] Accept valid snapshots before the chatbot runtime has been instantiated while continuing to validate optional recent activity; refresh assets to `20261217-56`.

### December 17, 2026 — Live dashboard nested response validation

- [x] Validate runtime activity/log entries and llama/Streamer.bot nested data before replacing live dashboard cards; refresh assets to `20261217-55`.

### December 17, 2026 — Frontend feature-module cache refresh

- [x] Refresh dashboard asset version to `20261217-54` for the latest model/event/telemetry module changes.

### December 17, 2026 — Reconcile and complete 33-workspace source review

- [x] Correct the UI roadmap inventory from 32 to 33 actual workspace panels and matching unique navigation targets.
- [x] Complete the source-level result-state and shared-design review across all 33 destinations; visual and assistive-technology acceptance remains explicitly deferred.

### December 17, 2026 — Feature-module and duplicate-copy cleanup

- [x] Event catalog/category and model/live-telemetry result renderers now validate and commit complete views transactionally.
- [x] Remove the repeated OBS WebSocket connection explanation; refresh dashboard assets to `20261217-53`.

### December 17, 2026 — Model and telemetry result-state hardening

- [x] Validate model parameters, local GGUF inventory, download status and repository inspection before updating visible state.
- [x] Render live GPU telemetry atomically and retain the previous card set on malformed snapshots; refresh assets to `20261217-52`.

### December 17, 2026 — Final System and dashboard refresh hardening

- [x] Validate update, capability discovery, emergency-stop, character continuity and live dashboard response contracts before committing visible state.
- [x] Retain previous successful reports, action options and safety state when a refresh fails or is malformed; refresh assets to `20261217-51`.

### December 17, 2026 — Source-level UI audit reconciliation

- [x] Documented intentional remaining CSS selector variants and confirmed no exact duplicate rules remain.
- [x] Completed static landmark, heading, button/link naming and disabled-control description review; deferred generated-DOM and rendered acceptance remains explicit.
- [x] Reconciled the previously stale stream-state roadmap item with the existing OBS WebSocket v5 GetStreamStatus implementation.

### December 17, 2026 — Disclosure keyboard focus

- [x] Apply the shared visible focus outline to native disclosure summaries; refresh assets to `20261217-50`.

### December 17, 2026 — Additional workspace empty states

- [x] Distinguish no viewer digests, no capability inventory and empty/filtered settings inventory with explicit in-panel messages.
- [x] Refresh dashboard asset cache to `20261217-49`.

### December 17, 2026 — Non-destructive hardware refresh

- [x] Prevent hardware detection refresh from overwriting unsaved inference controls; after a successful save, reload the canonical desired configuration.
- [x] Preserve selected template during template-list refresh; refresh assets to `20261217-48`.

### December 17, 2026 — Static UI contract audit

- [x] Reconcile the current static DOM/controller contract and record counts in `web/ASSETS.md`: 394 unique IDs, no duplicates, all described-by references and direct controller ID references resolve, and all static disabled controls are described.
- [x] Confirm no exact duplicate CSS rules remain; document intentional repeated selector families and keep visual cascade acceptance open.

### December 17, 2026 — Bound viewer-memory result scrolling

- [x] Keep long viewer records, timelines and fact/provenance results inside named, keyboard-scrollable viewport-relative regions.
- [x] Refresh dashboard asset cache to `20261217-47`. Browser/assistive-technology acceptance remains deferred.

### December 17, 2026 — Viewer digest information hierarchy

- [x] Make per-viewer digest history collapsible with a native accessible disclosure; preserve open sections across refreshes and keep viewer counts visible.
- [x] Refresh asset cache to `20261217-46`. Browser/keyboard/screen-reader acceptance remains deferred.

### December 17, 2026 — Independent status refresh failure handling

- [x] Isolate runtime status from model-download status errors and preserve the last successful runtime snapshot.
- [x] Validate network allowlist and OBS status payloads before replacing editor values; preserve prior values on failure.
- [x] Refresh dashboard asset cache to `20261217-45`. Browser/operator acceptance remains deferred.

### December 17, 2026 — Final outbound settings interlock

- [x] Serialize atomic settings replacement with outbound public delivery using the shared safety interlock.
- [x] Recheck current chat-output, destination, offline mode, proactive permission, stream-memory permission and retained event On/React state under that lock before each message chunk.
- [x] Recheck exact event On/React state for direct event reactions at the same delivery boundary; preserve emergency-stop serialization.
- [x] Refresh dashboard assets to `20261217-44`. Runtime concurrency acceptance remains deferred.

### December 17, 2026 — Runtime controls and inventory refresh clarity

- [x] Explain runtime start/stop availability to assistive technology and clarify that stopping the chatbot does not stop dependent services.
- [x] Preserve previous hardware, character and prompt inventory data across invalid refresh responses; refresh asset cache to `20261217-43`.

### December 17, 2026 — Resilient character, prompt and hardware refreshes

- [x] Validate character library/profile/version, profile-template and prompt-draft responses before changing visible controls.
- [x] Preserve previous GPU telemetry and hardware selection/report when refreshes fail or return malformed data.
- [x] Correctly select newly created profiles after list refresh; refresh assets to `20261217-42`. Browser/operator acceptance remains deferred.

### December 17, 2026 — Non-destructive profile/settings refresh

- [x] Preserve unsaved advanced-setting edits and reset selections when inventory refresh is requested; only the successful save path bypasses this guard.
- [x] Preserve profile editor contents during list refresh and provide an explicit reload action; duplicated profiles open in the editor.
- [x] Refresh dashboard asset cache to `20261217-41`. Browser/operator acceptance remains deferred.

### December 17, 2026 — Transactional System workspace refreshes

- [x] Validate analytics, backup, profile, permissions, backup-schedule, diagnostics, capabilities and setup response shapes before committing visible state.
- [x] Preserve last successful results on malformed/failed refreshes; build configuration overview and setup checklist off-DOM before replacement.
- [x] Preserve pending advanced-setting edits when inventory/compatibility refresh fails and expose busy state for longer refresh workflows.
- [x] Refresh dashboard asset cache to `20261217-40`. Runtime/browser/assistive-technology acceptance remains deferred.

### December 17, 2026 — Viewer-memory refresh announcements

- [x] Expose `aria-busy` while viewer profiles, digests and fact/provenance are loading and clear it for all outcomes; keep prior results until successful replacement.
- [x] Refresh dashboard asset cache to `20261217-39`. Browser and assistive-technology acceptance remains deferred.

### December 17, 2026 — Disabled-control cascade cleanup

- [x] Remove the superseded low-opacity disabled-button declaration; retain the final explicit disabled state with readable text, surface and border.
- [x] Refresh dashboard asset cache to `20261217-38`. Browser/contrast acceptance remains deferred.

### December 17, 2026 — Non-destructive Streamer.bot event discovery

- [x] Retain the last valid dynamically discovered event catalog when GetEvents is unavailable or malformed instead of replacing it with an empty list.
- [x] Make the stale-catalog condition visible; refresh asset cache to `20261217-37`. Live reconnect acceptance remains deferred.

### December 17, 2026 — Non-destructive viewer-memory refresh

- [x] Preserve existing viewer profiles, conversation digests, timeline and fact/provenance output while refreshing.
- [x] Validate response shapes and atomically replace visible data only after successful rendering; report retained data on failure.
- [x] Refresh dashboard asset cache to `20261217-36`. Runtime/browser acceptance remains deferred.

### December 17, 2026 — Final proactive permission recheck

- [x] Re-read current settings immediately before proactive public delivery and fail closed when retained event context is no longer permitted by both On and React.
- [x] Recheck proactive/chat-output/stream-memory gates and emergency stop after model inference.
- [ ] Runtime race acceptance remains deferred; no tests, builds, deployments or GitHub Actions were run.

### December 17, 2026 — Atomic model search result handling

- [x] Validate model search response shape and repository IDs before mutating visible results or clearing the active inspection.
- [x] Commit search results only after successful validation; malformed responses retain the prior model inspection. Runtime acceptance remains deferred.

### December 17, 2026 — Transactional GGUF repository inspection

- [x] Preserve the current inspected model and selected file while replacement metadata is being retrieved.
- [x] Commit new repository metadata and file options only after successful retrieval and URL-file validation; report failures without destroying the prior selection.
- [ ] Runtime/browser acceptance remains deferred; no tests, builds, deployments or GitHub Actions were run.

### December 17, 2026 — Non-destructive model repository search

- [x] Keep the last successful model inspection and file selection available when a subsequent search is invalid or fails.
- [x] Commit new search results only after a successful response and explain retained state; validation remains deferred.

### December 17, 2026 — Model download concurrency guard

- [x] Keep the dashboard's active/cancelling model-download state authoritative when changing repository file selection.
- [x] Block overlapping repository and direct-URL download requests and refresh the shared frontend asset version to `20261217-33`.
- [ ] Operator/browser acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Stop disabled events leaking into proactive chat

- [x] Root cause identified: unchecked On/React events were blocked by the direct event-reaction dispatcher, but `_remember_stream_context` still stored every received event. The separate proactive worker later consumed that event history and could generate a public line that looked like a direct ad reaction.
- [x] Gate event-context ingestion on the master event-reaction permission and the exact source/event being enabled under both On and React.
- [x] Re-filter retained event history against current saved permissions before it enters a proactive prompt, so unchecking an event also invalidates older stored context.
- [ ] Runtime regression and live ad-break acceptance are still required; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 17, 2026 capability renderer hardening: tolerate incomplete discovery metadata by providing safe title/state fallbacks, normalising missing dependency arrays and routing missing control destinations to System instead of throwing during inventory rendering. Static source correction only; automated/browser acceptance remains deferred.

### December 17, 2026 — Preserve verified backup inventory during refresh

- [x] Expose backup-list retrieval with `aria-busy` and prevent overlapping list refreshes.
- [x] Build backup cards off-DOM and replace the visible list only after the full response is rendered; show an explicit empty state for a successful empty response.
- [x] On failure, retain the previous verified list and say so explicitly; refresh dashboard assets to `20261217-32`.
- [ ] Browser/API and backup/restore operator acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Preserve capability inventory during refresh failures

- [x] Expose capability inspection with `aria-busy` and prevent overlapping refresh/safe-check requests.
- [x] Build capability cards off-DOM and replace the inventory only after a complete response is rendered.
- [x] On refresh failure, retain the previous inventory and say so explicitly; refresh dashboard assets to `20261217-31`.
- [ ] Browser/API and assistive-technology acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Clarify diagnostics refresh and retained report state

- [x] Expose diagnostics retrieval with `aria-busy` and prevent duplicate self-check requests while one is running.
- [x] Keep the previous report visible on failure and explicitly say that it remains displayed; clear the busy/disabled state in the finalisation path.
- [x] Refresh dashboard assets to `20261217-30`.
- [ ] Browser/API and assistive-technology acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

> December 17, 2026 analytics rendering refinement: construct metric cards and daily output off-DOM, then commit both together only after the complete report has been formatted. A malformed/partial response therefore cannot replace the last successful visible report or its CSV export source. This remains source-only; browser/API acceptance is deferred.

### December 17, 2026 — Make analytics refresh state explicit

- [x] Mark the analytics workspace busy during retrieval and prevent overlapping refreshes or period changes while a request is active.
- [x] Announce loading separately from the report; on failure, explicitly state when the last successful report remains displayed rather than implying stale values are current.
- [x] Only replace the export source after a report has rendered successfully; refresh dashboard assets to `20261217-29`.
- [ ] Browser/API and assistive-technology acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Correct settings search combobox semantics and keyboard navigation

- [x] Keep DOM focus on the search input while moving the active result with Arrow Up/Down through `aria-activedescendant`, matching the combobox/listbox interaction pattern.
- [x] Replace interactive buttons nested as listbox options with non-interactive option elements; expose selection with `aria-selected` and make Enter activate the active result.
- [x] Keep Escape, outside-click dismissal, empty-result messaging and reduced-motion-aware result navigation; refresh dashboard assets to `20261217-28`.
- [ ] Browser, keyboard and screen-reader acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Improve disabled control legibility

- [x] Replace opacity-based disabled button styling with an explicit readable disabled foreground, surface and border.
- [x] Apply the treatment to disabled form controls and preserve legibility for disabled event React checkboxes.
- [x] Refresh dashboard asset version to `20261217-27` and record the source change.
- [ ] Full rendered contrast/visual acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Explain setup wizard action prerequisites

- [x] Add separate accessible descriptions for setup completion and wizard reopening.
- [x] Synchronise explanations with required-step readiness, completion state and preflight errors.
- [x] Refresh the dashboard asset cache version to `20261217-26` and record the change.
- [ ] Browser and assistive-technology acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Preserve collapsed workspace navigation

- [x] Remove the desktop CSS override that forced hidden workspace sub-navigation to display.
- [x] Keep compact sidebar grid styling separate from `[hidden]` handling, preventing later responsive rules from reopening collapsed groups.
- [x] Refresh dashboard asset cache version to `20261217-25` and document the correction.
- [ ] Browser/responsive acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

> December 17, 2026 v1.1 status reconciliation: earlier source-closure notes predate the latest UI follow-up work. Source implementation is still active on `develop`: guarded-action allowlist persistence and execution gating, model search/result states, viewer/setup status announcements, dynamic disabled-control descriptions, workspace copy cleanup and primary-button contrast have been corrected and are recorded in `ROADMAP_V1.1.md`/`ROADMAP_UI.md`. Remaining work is not validation-only; continue the remaining safe source backlog while keeping browser/runtime/operator acceptance open.

> December 17, 2026 v1.1 semantic source re-audit: 388 static dashboard IDs are unique and all 18 static `aria-describedby` references resolve to existing targets; generated event dependencies use unique runtime IDs. Browser/keyboard/screen-reader acceptance remains deferred. See [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 contrast correction: darken the primary button gradient after a static calculation found 3.96:1 normal-text contrast at its original first stop. The new normal/hover stops exceed 4.5:1 by static sRGB calculation; full rendered component/overlay contrast acceptance remains open. See [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 setup preview result refinement: add concise live statuses for local inference and offline event-reaction preview progress and outcomes, without announcing full generated output. Browser/assistive-technology acceptance remains deferred; see [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 viewer-memory status refinement: announce viewer-list counts and timeline loading/empty/error/result counts separately from detailed memory content; expose timeline retrieval with `aria-busy`. Browser/privacy/assistive-technology acceptance remains deferred; see [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 disabled-control accessibility follow-up: connect runtime start/stop, connection save, emergency-stop and backup actions to their dynamic status explanations via `aria-describedby`. Browser/keyboard/screen-reader acceptance remains deferred; see [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 guarded-action safety refinement: prevent dashboard submission until the selected action is enabled, explicitly allowlisted and confirmed with its exact `RUN <id>` string; clear confirmation after successful submission. Backend checks remain authoritative and browser/operator acceptance is deferred. See [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 guarded-action persistence fix: persist the edited action allowlist together with cooldown settings; previously the UI editor loaded and changed the allowlist but submitted only the cooldown. Operator add/remove/reload acceptance remains deferred. See [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 guarded-action status refinement: announce allowlist edits, cooldown persistence, and explicitly confirmed action request progress/outcomes separately from structured result data. Browser/assistive-technology acceptance remains deferred; see [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 dynamic-state accessibility follow-up: expose model repository search/inspection activity through `aria-busy`, clearing it on all paths while keeping announcements concise. Browser/screen-reader acceptance remains deferred; see [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 disabled-action audit: document when direct GGUF URL download is unavailable and announce its start/failure in the model workspace. Assistive-technology and browser acceptance remain deferred; see [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 workspace hierarchy refinement: shorten the Events & reactions introduction by removing viewer-memory implementation details already owned by Memory, and make the direct model URL workspace description accurately describe its task. Browser/scroll acceptance remains open; see [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 model workflow refinement: make repository search/inspection outcomes explicit, isolate download-status failures from repository inspection, explain the disabled cancel action and remove a duplicate nested download heading. Browser/API acceptance remains deferred; see [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 frontend cache follow-up: increment the shared dashboard asset version after the latest accessibility HTML/CSS/JavaScript edits so all updated assets receive fresh URLs. Browser cache behaviour remains unverified.

> December 17, 2026 event accessibility follow-up: each disabled React checkbox now references its visible Listen/On dependency explanation through a unique `aria-describedby` target. Screen-reader and browser acceptance remain deferred. See [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 keyboard navigation follow-up: the dashboard now has a first-focusable skip-to-main link and a visually hidden page-level H1, improving keyboard navigation and document heading structure without changing the visible shell. Keyboard/screen-reader and browser acceptance remain deferred. See [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 UI accessibility follow-up: hardware inference controls now explain the automatic-mode lock and the llama.cpp-only apply button exposes its current disabled/pending reason to assistive technology. The wider disabled-control and state-renderer audit remains open; no tests, builds, browser checks, deployments or GitHub Actions were run. See [ROADMAP_UI.md](ROADMAP_UI.md).

> December 17, 2026 v1.1 source-scope re-audit: reviewed remaining unchecked items and continued small, safe accessibility/source corrections where they do not depend on visual or runtime acceptance. Outstanding release gates include browser/operator acceptance, automated regression execution, fresh-install/upgrade, backup/restore, live integrations, security/privacy and stability validation. These remain open and v1.1 is not declared production-ready. Testing remains deferred until explicitly resumed. No tests, builds, browser checks, deployments or GitHub Actions were run.

> December 17, 2026 v1.1 source/roadmap reconciliation: stylesheet and module boundaries are documented accurately in `web/ASSETS.md`; old bootstrap/sidebar/navigation generations are removed, while remaining selector variants are intentional state/breakpoint/component overrides. The static control-label inventory and active documentation/compatibility audit are complete. Browser, keyboard/screen-reader, contrast, runtime, fresh-install, upgrade, backup/restore and operator acceptance remain deferred. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md).

> December 17, 2026 v1.1 source closure: the dashboard now separates live telemetry, model management and Streamer.bot event subscriptions into dedicated JS modules alongside the existing UI, event-guidance and settings-search modules. The CSS source cleanup, active documentation/branding audit, compatibility identifier inventory and static HTML label audit are complete. Remaining v1.1 work is validation and operator acceptance; see [ROADMAP_V1.1.md](ROADMAP_V1.1.md).

> December 17, 2026 v1.1 implementation status: the static CSS cleanup, compatibility identifier inventory, active documentation reconciliation and live telemetry renderer extraction are complete. Remaining v1.1 gates are validation/acceptance only; see [ROADMAP_V1.1.md](ROADMAP_V1.1.md).

> December 17, 2026 v1.1 source update: the live CPU/DRAM/GPU telemetry renderer now lives in `web/assets/js/dashboard-live.js`; the obsolete base CSS and earlier 248px sidebar/navigation generation were removed. Active Markdown navigation references were audited and corrected. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md) for remaining source and acceptance gates.



### December 17, 2026 — Inference configuration guidance correction

- [x] Replace the obsolete instruction to set llama-server context size in `.env` with the canonical System → Hardware & inference settings location; retain deployment variables only as startup fallbacks.
- [x] Increment the dashboard asset cache version so browsers receive the corrected guidance.
- [ ] Browser/operator acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

> **V1.1 release readiness:** README connection/hardware navigation and telemetry cadence were reconciled with the current dashboard on December 17, 2026. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md) for remaining implementation and deferred acceptance gates.

> **Version 1.2 UI/UX scope:** The consolidated usability, navigation, setup, accessibility and dashboard improvement plan is tracked in [ROADMAP_V1.2.md](ROADMAP_V1.2.md). Keep this roadmap aligned with that scope; implementation and acceptance status must be reflected in the v1.2 document.

- [x] Remove stale event-settings save/load references to controls now owned by Central Permissions and Guarded Actions; those pages are the sole editors.
- [x] Consolidate duplicate navigation and setting editors: Hardware & inference has one navigation entry; central permissions own feature-enable toggles; advanced inventory marks dedicated-workspace settings read-only and links to their canonical editor; model-specific overrides are labelled distinctly from global defaults. Runtime acceptance remains pending.
- [x] Increment the frontend asset version so browsers load the updated live-stream handler.

### December 17, 2026 — Deliver telemetry through the live event stream

- [x] Include the latest host GPU/CPU/DRAM telemetry and selected inference GPU UUIDs in every one-second SSE update; the frontend now consumes the selected-device state from the same event.
- [x] Keep the five-second dashboard activity snapshot separate from the one-second hardware telemetry stream, so activity refresh cadence does not throttle live hardware readings.
- [ ] Runtime acceptance remains pending: confirm the dashboard telemetry timestamp and values advance about once per second and recover after an SSE reconnect. No tests, builds, browser checks, deployments or GitHub Actions were run.
### December 17, 2026 — Telemetry chart visibility

- [x] Add explicit chart container, SVG dimensions, visible grid lines, and a stroked unfilled polyline so CPU, DRAM and GPU histories render as visible line graphs.
- [x] Bump the dashboard asset cache version for the stylesheet update.
- [ ] Browser acceptance remains pending; no tests, builds or browser checks were run.

### December 17, 2026 — Telemetry JSON and API payload fixes

- [x] Fix the monitor's CPU/DRAM merge writer to append a real newline, preserving valid JSON on every sample.
- [x] Include the host `system` metrics in the backend telemetry response so the dashboard can render CPU and DRAM values.
- [ ] Runtime acceptance remains pending; no tests, builds, Compose validation or browser checks were run.

### December 17, 2026 — Dashboard script loading correction

- [x] Fix the literal escaped newline accidentally introduced between dashboard telemetry declarations; this caused a JavaScript parse error and prevented the dashboard application from initializing.
- [x] Increment the dashboard asset cache version so browsers request the corrected script rather than reusing a cached copy.
- [ ] Runtime/browser acceptance remains pending; no tests, builds or browser checks were run.

### December 17, 2026 — GPU monitor Compose mount correction

- [x] Correct the GPU monitor volume declaration so the host `/proc` read-only mount is a separate Compose volume entry, not a literal escaped newline in the bind specification.
- [ ] Runtime acceptance remains pending; no Compose validation, builds, tests or deployments were run from this change.

### December 17, 2026 — Live CPU and DRAM telemetry

- [x] Extend the host telemetry monitor to calculate total host CPU utilisation from `/proc/stat` deltas and DRAM usage from `MemTotal`/`MemAvailable`, sampled once per second.
- [x] Expose host `/proc` read-only to the isolated monitor and publish CPU and memory values in the existing telemetry event payload.
- [x] Add rolling 30-second line graphs for CPU utilisation and DRAM utilisation, plus used/total DRAM figures, alongside the per-GPU graphs.
- [ ] Runtime acceptance remains pending; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — 30-second GPU utilisation graph

- [x] Add a compact SVG line graph to each live dashboard GPU card, retaining up to 30 seconds of timestamped utilisation samples and updating with each telemetry event.
- [x] Bound history to the rolling time window and skip duplicate samples.
- [ ] Browser/runtime acceptance remains pending; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Increase the actual GPU sampling rate

- [x] Set the GPU monitor's `nvidia-smi` sampling loop to one second by default and configure the Compose service to use a one-second interval; the dashboard event stream now delivers each fresh sample without waiting for a separate poll.
- [ ] Operator acceptance remains pending: rebuild/recreate the GPU monitor and confirm the sample timestamp advances approximately once per second. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Stream GPU telemetry live

- [x] Include the latest host GPU telemetry sample in the existing authenticated server-sent event stream, alongside runtime and download updates; the stream emits at one-second intervals.
- [x] Update the live dashboard GPU cards directly from the event stream instead of waiting for the five-second dashboard snapshot refresh; increase the hardware telemetry refresh cadence to one second and label it accurately.
- [ ] Runtime acceptance remains pending: confirm GPU utilisation, VRAM, temperature and power values update live and reconnect cleanly after a dropped event stream. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Event reactions use the active character card

- [x] Load the current owner-managed character profile for every generated event reaction, matching addressed-chat prompt composition.
- [x] Include the same owner custom instructions and six personality trait settings in event-reaction prompts; retain event-specific social guidance as subordinate context.
- [ ] Runtime/operator acceptance remains pending; confirm event reactions reflect edits to the active character card. No tests, builds, browser checks, deployments, GitHub Actions or `main` changes were performed.

### December 17, 2026 — Allow first-time inference apply before an override exists

- [x] Delay adding `runtime/inference.override.yml` to `COMPOSE_FILE` until after the helper has read backend settings and generated that file; initial backend reads now use the base Compose definition.
- [x] Preserve the generated explicit llama.cpp command for the requested configuration and rollback path.
- [ ] Operator acceptance remains outstanding: rerun apply and confirm model lookup, override generation and the requested context on the running llama.cpp container. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Read model selection through the dashboard's storage contract

- [x] Make the host inference-apply helper call the backend's canonical `current_model_selection()` function instead of assuming the selection file lives at a hard-coded `/data/model-selection.json` path.
- [x] Keep GGUF path validation and the existing environment-file fallback; stop suppressing Python stderr so any future backend-side failure is actionable.
- [ ] Operator acceptance remains outstanding: rerun the host apply helper and confirm the selected model is found and the requested context is passed to llama.cpp. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Make inference apply pass the saved context directly to llama.cpp

- [x] Generate a Compose override with an explicit llama.cpp command containing the validated model path, context size, CPU threads, parallel slots and GPU-layer count. Do not rely on ambient environment-file interpolation for live inference settings.
- [x] Use the same explicit command generation when rolling back to the last known-good configuration, preserving the existing recovery path.
- [ ] Operator acceptance remains outstanding: apply 16,384 tokens and confirm the running llama.cpp context is 16,384 and replies no longer fail at 4,096. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Restore GPU selection in automatic inference tuning

- [x] Make an explicit GPU selection switch automatic inference from CPU-only to CUDA; preserve model-aware layer estimates and use full offload as the automatic fallback when model metadata is unavailable.
- [x] Keep the UI's automatic preview aligned with backend validation so a selected GPU is not shown as selected while the saved mode silently remains CPU.
- [ ] Operator acceptance remains outstanding: confirm the host inventory is populated, select either/both GPUs, save, and inspect the desired hardware snapshot. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Distinguish a script-loading failure from token authentication

- [x] Keep the connection fallback visible while hiding token-only controls until the backend explicitly reports token mode. A broken/missing dashboard script no longer leaves a misleading token prompt in the default LAN deployment.
- [x] Show an explicit dashboard-application loading failure message in the static HTML fallback; successful LAN access still connects automatically, and token mode reveals the token controls only after access mode is known.
- [ ] Browser/runtime acceptance remains outstanding. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Make dashboard access failure visible even when JavaScript does not start

- [x] Stop hiding the login/connection panel in the initial HTML. Successful LAN initialisation still connects automatically and hides the panel; token mode still presents its token input. If JavaScript fails to load or parse, the operator now sees a real connection panel rather than only the brand/search header.
- [x] Add a versioned query string to every dashboard CSS/JavaScript asset reference so browsers and intermediary caches cannot keep serving the previous broken bundle after an update.
- [ ] Browser/runtime acceptance remains outstanding. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Prevent dashboard startup from aborting on a retired control

- [x] Remove the stale JavaScript click-handler registration for the retired `hardware-apply-command` element; its missing DOM node raised a top-level TypeError and prevented all subsequent dashboard startup code from running.
- [x] Correct a literal escaped newline left in the Model Management navigation markup.
- [x] Cross-check every static `$(id)` reference in the dashboard controller against the current HTML IDs; the retired hardware command was the only missing direct reference.
- [ ] Browser/runtime acceptance remains outstanding. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Restore visible dashboard startup failures

- [x] Remove the duplicate legacy access initializer so dashboard startup runs through one authoritative access-mode flow.
- [x] Keep the dashboard hidden only until settings load succeeds; if that request fails, reveal an actionable connection panel instead of leaving users with only the brand header and search bar.
- [x] In LAN mode, explain that the backend refused or could not complete the request and do not misleadingly ask for a token; in token mode, retain the token entry flow.
- [ ] Operator acceptance remains outstanding. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Remove unnecessary dashboard token prompt

- [x] Initialise dashboard access from the existing unauthenticated `/api/v1/access` mode endpoint. In the default `lan` mode, private-network clients are connected automatically without entering or storing a bearer token.
- [x] Keep the login prompt only for explicitly configured `token` mode; reuse a remembered token there when available. Send bearer credentials only when a token exists, including for the runtime event stream.
- [x] Clarify in the login UI that a token is not part of normal private-LAN access. Backend authorization remains enforced: LAN mode still checks the client network/allowlist, while token mode still requires the bearer token.
- [ ] Operator acceptance remains outstanding; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — GPU selector discovery and persistent dashboard login

- [x] Allow the hardware selector to derive GPU UUID/name/VRAM inventory from the GPU monitor's fresh, schema-valid telemetry when the separate host inventory file is missing or empty; reject stale, malformed and symlinked telemetry.
- [x] Persist a successfully authenticated dashboard token in this browser's local storage so browser restarts do not require repeated manual token entry; migrate the previous tab-session token and clear invalid credentials after authentication failure.
- [x] Change the inference-apply supplementary-group fallback from root (GID 0) to the unprivileged nobody group (GID 65534); the installer-provided dedicated GID remains authoritative.
- [ ] Operator acceptance remains outstanding: confirm both GPUs appear and can be selected, and confirm login survives a browser restart. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Transcript diagnostics extraction

- [x] Move privacy-preserving transcript file-size diagnostics into `headless_chat_history.py`; keep the runtime wrapper and snapshot contract unchanged.
- [x] Preserve symlink/non-regular-file rejection and the 100 MiB reporting cap; add source-level regression coverage for regular files and symlink inputs.
- [ ] Execute the focused regression and runtime recovery checks only after testing is explicitly resumed.

### December 17, 2026 — Settings search combobox semantics

- [x] Expose the global settings search input as a combobox with an explicit listbox popup relationship; retain the existing labelled listbox results container and keyboard focus model.
- [x] Add an unexecuted source contract for the combobox/listbox relationship. Automated and browser accessibility acceptance remain postponed.

- [x] Build workspace-level search text by traversing the panel while excluding descendants hidden by `hidden`, `.hidden` or `aria-hidden="true"`, so hidden subsection copy cannot cause a misleading workspace result.
- [x] Add an unexecuted source contract for the visible-text traversal; browser and automated acceptance remain postponed.

- [x] Skip valid-JSON transcript records and reject malformed entry-builder role values unless `role` is a string, preventing unhashable list/object roles from raising.
- [x] Add regression contract cases for both unhashable role shapes; tests remain unexecuted as requested.
- [ ] Runtime recovery and automated validation remain postponed.

### December 17, 2026 — Exclude unavailable controls from global search

- [x] Skip controls hidden by their own state or a hidden/aria-hidden descendant section, without excluding controls merely because their workspace panel is inactive.
- [x] Add source-contract coverage for the visibility boundary; tests remain unexecuted.
- [ ] Verify conditional workspace states and keyboard navigation in browser/screen-reader acceptance after testing resumes.

### December 17, 2026 — Restore search results when returning to the search field

- [x] Rebuild the ranked results and restore the expanded state when the search field regains focus after an outside click dismissed the dropdown; the query remains intact.
- [x] Add an unexecuted source contract for the focus-to-refresh behaviour.
- [ ] Browser and keyboard acceptance remain postponed; tests were not run.

### December 17, 2026 — Multi-ID accessible-name tokenisation fix

- [x] Correct global settings search to split `aria-labelledby` ID references on actual whitespace, so controls labelled by multiple referenced nodes include every label in their searchable name.
- [x] Add source-contract coverage for the exact tokenisation expression; tests remain unexecuted as requested.
- [ ] Browser and automated validation remain postponed.

### December 17, 2026 — Settings search stylesheet ownership

- [x] Remove duplicate generic dropdown and button rules; keep the dropdown, hidden state and button presentation together under the `.header-search` feature scope.
- [x] Document the stylesheet ownership boundary in `web/ASSETS.md`.
- [ ] Browser-check dropdown anchoring, hidden-state behaviour and result keyboard focus at desktop, tablet and mobile widths. No tests, builds, browser checks or deployments were run.

### December 17, 2026 — Search result focus handoff

- [x] Keep keyboard focus on the selected destination after global search navigation instead of returning focus to the search field.
- [x] Focus the matched control, or the destination panel heading when the result represents a workspace panel.
- [x] Add an unexecuted source contract for the focus handoff; browser and automated validation remain postponed.

### December 17, 2026 — Settings search accessible-name indexing

- [x] Include text referenced by `aria-labelledby` when indexing controls, alongside native labels, explicit labels, `aria-label`, titles and placeholders.
- [x] Combine available accessible-name sources instead of allowing a fallback label to hide useful contextual terms; retain the existing all-query-terms matching and ranking behaviour.
- [x] Add an unexecuted source contract for the accessible-name indexing path.
- [ ] Browser verification against real workspace controls remains part of UI acceptance. No tests, builds, browser checks or deployments were run.

### December 17, 2026 — Chat event payload extraction

- [x] Move Streamer.bot chat message, chatter, login, display-name and reply-field extraction into `chat_event_payload.py`.
- [x] Preserve the former fallback order, trimming/case normalization and invalid-shape errors; the compatibility handler delegates to the pure parser.
- [x] Add focused parser contract coverage without executing it.
- [x] **Superseded/closed:** stateful chat routing is implemented in the supported runtime and pure routing policy modules; `webapp.py` and `headless_runtime.py` have no dependency on `streamerbot_ai.py`, which is now a notice-only retired entrypoint. Runtime acceptance remains separately postponed.

### December 17, 2026 — Incoming event routing extraction

- [x] Add `event_dispatch_policy.py` to classify synthetic, stream lifecycle, chat and ordinary events without touching runtime state.
- [x] Delegate the legacy event handler's routing decision to the pure policy while retaining deduplication order and stateful dispatch in the runtime.
- [x] Add focused routing contract coverage without executing it.
- [x] **Superseded/closed:** chat payload parsing and event dispatch policy extraction are complete for the supported runtime. Stateful orchestration remains in `headless_runtime.py` by design; no compatibility-runtime decomposition remains.

### December 17, 2026 — Remove canned reactions from the compatibility path

- [x] Replace the legacy compatibility runtime's fixed event-reaction templates with fresh model-generated responses grounded in the privacy-reduced event summary.
- [x] Keep explicit category opt-in, live connection/session checks, cooldown and hourly limits; generation remains off the WebSocket dispatch thread.
- [x] Require the model to avoid invented details and return no reaction when a public response is inappropriate.
- [x] **Superseded/closed:** the compatibility runtime is retired; the supported headless runtime owns event guidance and lifecycle handling. `streamerbot_ai.py` remains only as a notice-only entrypoint.

### December 17, 2026 — Streamer.bot event policy extraction

- [x] Extract reaction-category validation, bounded/sanitized event-type aggregation and stable event-ID hashing into `event_policy.py`.
- [x] Keep the compatibility methods in `streamerbot_ai.py` as delegates so existing callers retain their interface.
- [x] Add focused event-policy contract coverage without running it.
- [x] **Superseded/closed:** event dispatch and lifecycle handling belong to the supported headless runtime and dedicated policy modules; the retired entrypoint contains no runtime implementation.

### December 17, 2026 — Proactive-message policy extraction

- [x] Move the pure proactive-message eligibility decision into `proactive_policy.py`; keep the legacy runtime method as a compatibility delegate.
- [x] Preserve the existing connection, live-stream, queue, reply, quiet-period, chat-pace, viewer-conversation, cooldown and hourly-cap gates in one independently reviewable policy.
- [x] Add focused policy contract coverage without executing it.
- [x] **Superseded/closed:** pure event policies are extracted and the supported runtime no longer imports the retired compatibility entrypoint.

### December 17, 2026 — Further runtime decomposition and persona consistency

- [x] Extract anonymous rolling chat-pace aggregation into `chat_rhythm.py`; the legacy runtime now delegates timestamp pruning and pace snapshots while retaining its current lock/queue ownership.
- [x] Extract Streamer.bot request-envelope validation and definitive capability-failure classification into `streamerbot_request_policy.py`; the request transport continues to own correlation, connection generation and execution.
- [x] Remove the remaining default voice-guide language that referred to an inherited film character, and update the README's compatibility-module description.
- [x] Make the default character examples identity-neutral and owner-profile-led.
- [x] **Superseded/closed:** production callers have been migrated; `streamerbot_ai.py` is notice-only and is retained solely as a clear retirement message for old invocations.

### December 17, 2026 — Runtime helper extraction and default identity cleanup

- [x] Extract bounded active-viewer aggregation and privacy-preserving learning/contribution/model-profile classifiers into `streamerbot_data.py`; retain compatibility wrappers in `streamerbot_ai.py`.
- [x] Replace the inherited hard-coded Number 5 / film-franchise character guide with an original owner-configurable LocalCast AI companion profile.
- [x] Retire franchise-specific memory cards; the compatibility lookup now returns no default lore rather than injecting an unrelated fictional identity.
- [x] Update character/personality contract fixtures to describe the configurable companion. These files were edited only; tests were not run.
- [x] **Superseded/closed:** `streamerbot_ai.py` contains no compatibility runtime or legacy persona; active docs and examples use the owner-configured companion. Historical audit and migration references are explicitly identified as historical/upgrade compatibility.

### December 17, 2026 — Legacy runtime decomposition (implementation only)

- [x] Extract privacy-conscious stream event classification, safe event summaries, topic tokenisation and bounded stream/question thread summaries into `stream_context.py`; retain compatibility wrappers in the retired desktop module.
- [x] Extract fixed owner-configured Streamer.bot action allowlist/default/schema parsing and value validation into `streamerbot_action_policy.py`; model-generated action arguments remain unsupported.
- [x] Extract chat message eligibility, exact bot-mention matching, reply-target selection and session-generation checks into `chat_routing.py`.
- [x] Correct the browser backend module description: the desktop UI is retired and the compatibility module remains only temporarily for legacy imports.
- [x] **Superseded/closed:** the supported runtime uses `webapp.py` and `headless_runtime.py`; the retired desktop entrypoint is notice-only and has no production imports. It is intentionally retained to explain the retired command.


### December 17, 2026 — Coordinated UI roadmap implementation pass

- [x] Extract the dashboard CSS/JavaScript from `web/index.html` into ordered static assets; add safe path-confined `/assets/` serving. Docker already packages the complete `web/` tree.
- [x] Add shared design tokens, workspace heading/intro/action treatments, keyboard focus visibility, and shared polite status helpers.
- [x] Improve Events & reactions with event/source search, source filtering, enabled-only filtering, and confirmed source-scoped Listen to all / Stop all actions. Bulk operations change On only; React preferences and event guidance remain unchanged.
- [x] Remove 11 exact duplicate CSS rules and document the remaining selector override families and asset structure in `web/ASSETS.md`.
- [x] Extend UI contract coverage for asset order, safe static serving, event catalog controls and shared modules. Tests have not been run.
- [ ] Remaining acceptance: consolidate differing CSS override chains safely; finish full accessibility/status migration; browser-inspect login and all workspaces at desktop/tablet/mobile; verify live asset loading and runtime console. No tests, builds, browser checks, deployment or GitHub Actions were run.
- Detail: [`ROADMAP_UI.md`](ROADMAP_UI.md).


### December 17, 2026 — UI-01 source baseline and token coverage

- [x] Inventory the existing theme palette, typography, core spacing, radii, borders, surface levels, shadows, focus treatment and control geometry from source.
- [x] Extend `--ui-*` tokens to shared content geometry and core card/control primitives while retaining sampled values; workspace-specific styling remains unchanged.
- [ ] Desktop/tablet/mobile visual capture and no-regression acceptance remain outstanding. UI-01 is not yet closed. No tests, builds or browser checks run.
- Detail: [`ROADMAP_UI.md`](ROADMAP_UI.md).


### December 17, 2026 — UI-01 visual baseline and design tokens

- [x] Record the source-level baseline for the login, shared shell, responsive navigation and all 32 workspace panels; document foundational component rules and existing breakpoints.
- [x] Add foundational `--ui-*` CSS tokens for the current palette, typography, spacing, radii, focus treatment, shadows and content width, applying them to core theme declarations using existing values.
- [ ] Capture and visually verify login, navigation and all workspaces at desktop, tablet and mobile widths. UI-01 remains in progress until browser acceptance confirms no unintended visual changes. No tests, builds or browser checks run.
- Detail: [`ROADMAP_UI.md`](ROADMAP_UI.md).

### December 17, 2026 — Event listen/reaction dependency clarity

- [x] Make the first event toggle (`On`) the prerequisite for the second (`React`): disable React while listening is off, and show per-event reaction instructions only when both toggles are enabled.
- [x] Preserve a saved React preference and its owner guidance when On is switched off; re-enabling On restores the previously selected reaction choice without silently changing stored settings.
- [x] Clarify the control meanings in accessible titles and status copy, and replace the remaining legacy character label in the event control.
- [x] Extend the static UI contract for the dependency, conditional guidance and preservation behaviour. Tests and browser acceptance remain unrun.

### December 17, 2026 — Whole-dashboard UI review and improvement backlog

- [x] Review all 32 workspace destinations, navigation-to-panel mappings, duplicate element IDs, shared shell, stylesheet selector repetition, major control groups and responsive/accessibility hooks by source inspection. All 32 navigation destinations map to exactly one panel; no duplicate IDs were found.
- [ ] Consolidate the 46 KB inline stylesheet: repeated selector overrides are extensive (for example, the sidebar shell selectors recur up to 15 times). Establish one authoritative rule per component and remove superseded legacy declarations without changing appearance.
- [ ] Split the 288 KB single-page dashboard into maintainable static CSS and JavaScript modules, with clear workspace-level boundaries and shared UI helpers; preserve Flask routes, element IDs and current behaviour.
- [ ] Standardise workspace introductions, card spacing, form rows, action placement, empty/loading/error states and destructive-action confirmation patterns across all 32 panels.
- [x] **Event-catalog usability implemented:** searchable event/source names, source filtering, enabled-only filtering, source-grouped event cards and confirmed source-scoped Listen to all / Stop all actions. Bulk actions modify only On and preserve React choices/guidance; per-event opt-in remains available. UI source contracts are present; browser/keyboard acceptance remains postponed.
- [ ] Audit every form control for a persistent visible label, keyboard operation, focus order, screen-reader name/status and contrast; titles/tooltips must not be the only explanation for important controls.
- [ ] Review dashboard information hierarchy and navigation naming so labels describe the destination's actual content; reduce unnecessary scrolling on long System and Memory workspaces.
- [ ] Visually inspect login and all workspaces at desktop, tablet and mobile sizes, including long content, empty/loading/error states and narrow event rows. No browser checks, tests, builds, deployment or GitHub Actions performed during this source review.

# LocalCast AI — Roadmap


### December 17, 2026 — Keep event guidance prefilled without exhausting settings storage

- [x] Keep each event's suggestion as actual textarea value while computing untouched defaults from the live catalog instead of serialising every default into the settings payload.
- [x] Persist only owner-edited guidance and explicit empty strings; an intentionally cleared instruction remains empty after rerender/reload rather than being silently restored.
- [x] Preserve runtime fallback guidance for catalog events with no owner override, avoiding the 16 KB settings limit when the full Streamer.bot catalog is present.
- [x] Extend the UI contract to cover editable prefill, explicit-empty persistence and non-persistence of untouched suggestions. Automated tests and browser acceptance remain unrun.

### December 17, 2026 — Dashboard shell alignment audit

- [x] Correct the desktop dashboard top bar so it remains sticky in normal document flow instead of overlaying the dashboard title and first row of content.
- [x] Keep the 256px sidebar, top bar and main content on the same horizontal grid; reset the shell to normal full-width flow at tablet/mobile breakpoints.
- [x] Add a static UI contract for desktop and narrow-screen top bar/content geometry.
- [ ] Follow-up visual consistency audit: the single-page stylesheet still contains many duplicate selectors and legacy palette/layout declarations from earlier redesigns. Consolidate these in controlled groups, then inspect every workspace at desktop, tablet and mobile widths. No browser checks, tests, builds, deployment or GitHub Actions performed.


**V1.1 status (updated December 17, 2026):** The Tkinter GUI, installer and compatibility runtime/test migration are complete; `streamerbot_ai.py` is notice-only and the one-time desktop-data importer remains for existing user data. Release readiness and deferred acceptance are tracked in `ROADMAP_V1.1.md`. The previous approved publication is on `main`; new work stays on `develop` until proven and explicitly approved for release. The earlier operator-provided complete local regression report (`20261216T203755Z`, mode `--all`) confirms shell syntax checks PASS and the full Python regression suite PASS, with both exit codes 0; that report predates the current GPU telemetry changes, which remain untested. The previously outstanding addressed-reply prompt regression and earlier reported failures are therefore cleared for the tested checkout. Remaining gates are browser-wide, live Streamer.bot/Twitch event, upgrade, backup/recovery and operator acceptance. Completed work includes the settings/startup inventory and apply-timing metadata, unified configuration overview, model-specific inference settings, hardware controls, backup/restore, safe setup previews, evidence-gated capabilities, central permissions/emergency stop, privacy-safe analytics, staged backend update/rollback/recovery and release/compatibility notes. The operator's V1.1 test installation previously reported healthy with Streamer.bot connected, event subscriptions acknowledged and capability discovery complete (6/6). The remaining gates are tracked in [ROADMAP_V1.1.md](ROADMAP_V1.1.md).

**Workflow boundary:** All development changes stay on `develop`. V1.1 core implementation is on `develop`; desktop launch and installation paths are retired, while compatibility-module/test migration remains implementation work. `main` remains the last approved stable baseline; do not promote new work without explicit approval. The earlier operator's local `bash run-tests.sh --all` report `20261216T203755Z` passed, but predates the current GPU telemetry changes; current changes remain untested. Remaining work is validation/operator acceptance only and is tracked in `ROADMAP_V1.1.md`. Do not deploy or run additional tests unless explicitly requested. No merge to `main` or GitHub Actions are used.



### December 17, 2026 — Login and responsive navigation refinement

- [x] Give the unauthenticated login screen its own centered, narrow access panel and a clean brand header; hide dashboard-only search controls until the dashboard is unlocked.
- [x] Refine tablet/mobile navigation into a bounded, scrollable two-column category layout so navigation does not consume the entire page before content.
- [x] Reinforce the current-page navigation state, keyboard focus treatment and readable maximum content widths for workspace panels.
- [x] Add static UI contract coverage for the login and responsive shell rules.
- [ ] Browser-check login, unlock transition, category navigation, long labels and all responsive breakpoints on real desktop/tablet/mobile viewports. No tests, builds, deployment, GitHub Actions or main changes performed.

### December 17, 2026 — Dashboard header spacing and settings-search dropdown

- [x] Fix the empty search-results panel appearing while the settings search is idle. The results container now explicitly honours its hidden state despite the shared grid display rule.
- [x] Anchor the results dropdown to the search field itself and size it to that field rather than positioning it against the full viewport.
- [x] Let the LAN access warning flex across the available header space while keeping the search field consistently aligned at the right.
- [x] Add source-level UI contract coverage for the hidden dropdown and header flex/anchoring rules.
- [ ] Browser-check the authenticated header at desktop, tablet and mobile widths, including focused search results and long LAN warning text. No tests, builds, deployment or GitHub Actions run.

### December 17, 2026 — Sidebar-first interface reorganisation

- [x] Rework the dashboard shell around a persistent, compact left navigation rail with LocalCast AI identity in the sidebar and a restrained top bar for global settings search and the LAN access warning.
- [x] Apply a quieter, more consistent visual system inspired by the Open WebUI v0.11.0 reorganisation: neutral dark surfaces, lighter typography, predictable section headings, consistent cards, outlined fields and restrained button treatments. Preserve LocalCast AI branding, controls, navigation destinations and runtime behaviour.
- [x] Keep the full settings search in the top bar and retain responsive navigation for tablet and mobile widths.
- [x] Add static UI contract coverage for the new application shell.
- [ ] Browser-check dashboard, every workspace category, settings search, LAN warning, login and responsive layouts at desktop/tablet/mobile sizes. No tests, builds, deployment, GitHub Actions or main changes performed.
- Reference: Open WebUI v0.11.0 interface reorganisation; visual/layout principles only, no Open WebUI code or branding copied.

### December 17, 2026 — Contextual settings heading and integrated LAN warning

- [x] Make the System workspace introduction follow the selected destination, so All settings identifies itself as SYSTEM / CONFIGURATION — All settings and uses that page's own description rather than the generic System workspace copy.
- [x] Move the LAN access warning into the LocalCast AI brand header as a compact inline warning; remove the detached full-width banner treatment while keeping the security warning visible in LAN mode.
- [x] Add static UI contract coverage for destination-aware heading content and header-contained LAN warning markup.
- [ ] Browser-check All settings, other System destinations, and LAN warning layout at desktop, tablet and mobile widths. No tests, builds, deployment or main changes performed.

### December 16, 2026 — LocalCast AI product rebrand

Adopted **LocalCast AI** as the product name and **Your stream. Your companion. Your rules.** as the tagline. Updated the dashboard's visible brand lockup and document title, refreshed the README product identity, and removed the hard-coded legacy Twitch account from public-facing setup/behaviour wording. The existing `nr5-data` and `nr5-models` volumes, fixed container names, API/storage keys and other upgrade-sensitive identifiers are intentionally retained until a compatibility-safe migration is designed. The configurable character identity—including Johnny 5-inspired profiles—remains separate from product branding. Repository-wide audit and browser acceptance remain outstanding; no tests, deployment, `main` merge or GitHub Actions.

## Additional release-acceptance gates

The core five acceptance areas remain the primary operator checklist. Add these cross-cutting checks so release readiness also covers the failure cases and operational edges:

- [ ] **Security and permissions:** verify unauthenticated access is denied; owner permissions and confirmation gates protect outbound chat, event reactions and actions; secrets never appear in logs, diagnostics, exports or error responses.
- [ ] **Dependency-loss and recovery:** independently interrupt Streamer.bot, llama.cpp and model-service connectivity; confirm clear status/error feedback, bounded retries and recovery without duplicate runtime starts or event subscriptions.
- [ ] **Data integrity and privacy:** verify viewer memory can be inspected, corrected and deleted; retention controls work; viewer/channel histories remain isolated; exports and backups contain only intended data.
- [ ] **Load and long-run stability:** observe an extended runtime and a burst of chat/events; check for duplicate reactions, stuck jobs, reconnect loops, unbounded log/memory growth and correct rate-limit behaviour.
- [ ] **Fresh-install and invalid-configuration paths:** validate first-run setup plus missing credentials, unavailable model files, malformed settings and incompatible configuration; guidance must be actionable and existing data must remain intact.
- [ ] **Operator documentation and release package:** reconcile install, upgrade, troubleshooting, backup/restore and rollback instructions with the actual UI/scripts; verify changelog, version identifiers and packaged files agree.

These are validation-only gates unless an acceptance failure exposes a real defect. Do not reopen completed implementation or deploy/test automatically.


### December 16, 2026 — Complete regression suite PASS

- [x] Record operator report run `20261216T203755Z`, mode `--all`.
- [x] Confirm shell syntax checks PASS and complete Python regression suite PASS; both exit codes are 0.
- [x] Confirm the addressed-reply prompt regression and preceding reported test failures are cleared in the tested checkout.
- [ ] Continue browser, live-event, upgrade and backup/recovery acceptance. No production release or deployment is implied.

### December 16, 2026 — Fifth regression report and targeted corrections

- [x] Record the fifth host-side run: 816 tests executed; shell syntax checks passed; four Python assertion failures.
- [x] Correct event-reaction tests to stub the inference/generation boundary. These tests exercise event eligibility and dispatch, not a live llama.cpp model; relying on real inference made them nondeterministic and prevented the mocked send boundary from being reached.
- [x] Align the unknown-event category assertion with the established safe fallback: unknown catalog events remain `other`, not `community`.
- [ ] Re-run the regression suite to confirm the four assertions pass. No tests or deployment were run during these corrections.

### December 16, 2026 — Fourth regression report and targeted corrections

- [x] Record the fourth host-side run accurately: 727 tests executed; shell syntax checks passed; Python suite reported 3 errors.
- [x] Normalize malformed doubled line-continuation backslashes in the backup-scheduler and headless-runtime test modules.
- [x] Identify the model-details disconnect: requests.Timeout inherits from OSError through the Requests exception hierarchy, and the broad backup I/O handler re-raised it for non-backup routes before the dedicated 502 handler could run.
- [x] Move the backup-only OSError/tar handling after the Requests timeout/request exception handlers so model-service failures receive the intended gateway response while backup failures retain their dedicated handling.
- [ ] Re-run the regression suite and confirm all three reported errors are resolved. No tests or deployment were run during these corrections.

### December 16, 2026 — Third regression report and targeted corrections

The third host-side run executed 720 tests and reported 7 errors. Corrected the prompt-lab test's malformed line continuation, initialized the shared isolated test environment before the runtime-autostart module imports `webapp`, made viewer digest timestamp parsing resilient to corrupt values, and fixed the profile-apply test to patch the module-level settings file path as well as the data directory. The model-details HTTP disconnect is still unresolved because the provided excerpt contains only the client-side disconnect and no server traceback. No tests or deployment were performed during these corrections.

### December 16, 2026 — Follow-up regression run and test isolation correction

The second host-side run executed 717 tests and reported 10 errors. The `/data` permission error came from a webapp-dependent test importing the application before test environment initialization. A shared disposable test bootstrap now sets an isolated data directory, test-only token and token auth mode before importing the application. The token authorization fixture now includes its loopback client address, and the hardware settings fixture supplies the required parallel count. The next run must confirm the model-details HTTP disconnect is resolved; no tests or deployment were performed during these corrections.

### December 16, 2026 — First regression run diagnosis

The first full host-side run executed 375 tests and failed with 6 failures and 35 errors. Source review identified a real settings-loader edge case for oversized JSON integers, multiple stale source-contract assertions, and a missing host installation of the already-declared websocket-client dependency. Corrective source/test changes are on develop; no rerun or deployment has been performed. The complete failure log still needs review for the remaining HTTP disconnect errors and any additional failures.

### December 16, 2026 — Shareable split test reports

The local test runner now writes a timestamped report directory under `test-results/`, with separate summary, environment, shell-check, Python-test and failure logs. It also creates a ZIP of the complete report and updates `test-results/latest-report.txt`. The summary explicitly tells the operator which files to send depending on pass/fail status. Report generation has not yet been executed; no test result is claimed.

### December 16, 2026 — Local regression test runner

Added `bash run-tests.sh` on `develop`. The default `--all` mode runs the complete Python unittest discovery suite; `--ui` runs only the dashboard UI contract module. Both modes first syntax-check the host deployment/inference shell scripts. The runner is local and non-destructive: no GitHub Actions, Docker build/start, network access, deployment or application-data access. It has not been executed; tests remain deferred until explicitly requested.

### December 16, 2026 — Overview connection activity clarity

- Confirmed the updated test installation is healthy and the Overview reports Streamer.bot connected, subscriptions acknowledged and capability discovery complete (6/6).
- Corrected the Overview's runtime log presentation so a live connection shows activity from its latest successful connection, while a disconnected runtime retains the most recent 12 entries. Older diagnostic history remains available in the backend; regression coverage added but not executed. The operator subsequently deployed the refinement and visually confirmed the current-connection activity label and filtered log entries.

### December 15, 2026 — Streamer.bot capability refresh polling correction

The dashboard previously fetched the asynchronous capability snapshot only once. If discovery was still running, the page remained stuck on “Refreshing…”. The browser now polls the read-only status endpoint at 1.5-second intervals, up to 40 checks, and gives explicit feedback if discovery is unusually slow. Automated tests and live acceptance remain pending.

### December 15, 2026 — Always-visible categorized sidebar
- [x] Keep all dashboard destinations visible in the left navigation at all times, grouped under Overview, Personality, Streamer.bot, Models, Memory and System instead of hiding groups until a category is selected.
- [x] Preserve panel switching and responsive navigation; browser acceptance remains pending.

### December 15, 2026 — V1.1 test-install deployment confirmation

- [x] Deploy develop commit c95579ee79ab3c1b1a2f1d32d1f720c36478ae8e as backend image legacy backend image:release-c95579e-20261215T144847Z; verify the backend is running and healthy with version 1.1.0-dev.
- [x] Verify llama.cpp remains running and Streamer.bot 1.0.7 connects, subscriptions are acknowledged and capability discovery completes (6/6).
- [x] Verify the checkout is clean on develop at the deployed commit and preserve the previous backend image under a correctly named legacy backend image:rollback-c95579e-20261215T144847Z alias.
- [ ] Browser, live-event and automated regression acceptance remain outstanding; no production release or merge to main.

### December 15, 2026 — Backup restore coordinates all replaced data stores

- [x] Serialize backup restore against viewer profile/history and conversation-memory writes, character continuity, prompt-draft mutations, usage analytics, scheduled-backup workers, setup completion/reopen and schema migrations, in addition to configuration and runtime lifecycle operations.
- [x] Reuse the stores' existing re-entrant locks and add regression coverage for the restore lock boundary and setup/migration serialization. Automated tests remain pending; no deployment or `main` merge.

### December 15, 2026 — Finvista-inspired System workspace redesign

- [x] Reorganise all 15 System-tab sections into a responsive 12-column workspace: compact operational/configuration panels use a two-column desktop layout, while information-dense sections (settings inventory, hardware, import/export, updates, analytics, diagnostics, backups and security) span the full width.
- [x] Add a dedicated System workspace introduction and visual hierarchy, with consistent panel surfaces, accent markers, spacing, compact diagnostic output and responsive tablet/mobile collapse.
- [x] Preserve each existing section, element ID, tab/tabpanel contract, API endpoint, setting key and action handler; the redesign is presentation/layout only.
- [ ] Verify desktop, tablet and mobile rendering and all System controls in the browser. No tests, deployment or runtime changes performed for this UI commit.

This roadmap tracks **LocalCast AI**, a self-hosted streaming companion with local AI inference, Streamer.bot integration and an original, owner-configurable character identity. The default profile is **Companion**; no film-franchise persona is part of the current product. Historical migration notes may mention retired identity values where needed to explain upgrades.

**Project repository:** [legacy inference backend-streamerbot-interface](https://github.com/Devills-Hill/legacy inference backend-streamerbot-interface)  
**Status key:** [ ] planned · [x] completed  
**Historical V1 roadmap completion: 98.24% (447/455 checklist items complete; V1.1 has its own separate validation checklist).**
**V1.1 implementation:** The complete development checklist, including the Finvista-inspired responsive System workspace redesign, including the CPU-only fallback profile and event-specific reactions/tooltips, is implemented on `develop`. Regression coverage is present but has not been executed. Only the V1.1 validation/acceptance checklist remains; V1.1 has not been merged to `main` and is deployed only to the operator's test installation. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md) for the remaining validation checklist.


### V1.1 develop installation smoke check — December 15, 2026

Updated the operator's existing `develop` checkout to commit `8eabf2d99379` and built candidate image `release-8eabf2d99379-20261215T120644Z`. Created and verified pre-update checkpoint `nr5-data-20261215T120722Z-0bede458.tar.gz`, then replaced only the Compose backend service. The new `1.1.0-dev` backend reached healthy status; llama.cpp remained running and healthy. No Compose teardown, volume removal, merge to `main` or GitHub Actions. This confirms deployment/startup health only; browser, runtime, event and automated regression validation remain outstanding. This is the operator's V1.1 test installation, not a production release.

### V1.1 System settings inventory layout refinement — December 15, 2026

Refined the System tab's complete settings inventory from a long single-column stack into responsive category panels with multi-column setting cards on wider screens and a clean single-column layout on narrow screens. Improved visual hierarchy, spacing, control sizing and reset-state feedback while preserving search, validation, save behaviour and setting semantics. Browser acceptance remains pending; no tests or deployment performed.

### V1.1 event reaction rate-limit correction — December 15, 2026

Changed event cooldowns from a single global timer to per-event-type cooldowns so an unrelated follow, raid, subscription or cheer does not suppress another event. Fresh-install defaults now allow twenty event reactions per hour with a ten-second cooldown per event type; the hourly cap remains owner-configurable. Existing saved settings are preserved.

### V1.1 event-specific acknowledgements and per-event tooltips — December 15, 2026

Added event-specific reaction intent for follows, subscriptions/resubs, gifts, raids, cheers, donations, redemptions, milestones, stream/OBS events, ads and moderation. The correct person is thanked by name when the event payload identifies them; raiders and gift-givers are explicitly distinguished from recipients/viewers. Expanded bounded nested Streamer.bot metadata extraction and added a reaction-intent tooltip to every dynamically discovered event option, including safe fallback guidance. Regression coverage added; tests remain pending.

### V1.1 character-driven event reactions — December 15, 2026

Replaced hardcoded generic event messages with model-generated, character-consistent reactions for every explicitly enabled event. Prompts include the exact event identity and bounded allowlisted metadata; unknown event types no longer default to community. Ad-break reactions must not praise advertisements, and the model can skip low-value events. Regression coverage added; tests remain pending.

### V1.1 CPU-only fallback profile — December 15, 2026

Added the previously deferred CPU-only fallback built-in profile now that CPU inference is supported. Creating it selects manual CPU mode with zero GPU layers while preserving the current validated CPU-thread, context and parallel settings. The tooltip/description clarifies that this deployment still requires its NVIDIA container runtime. Regression coverage added; tests remain pending.

### V1.1 profile hardware recommendation consistency — December 15, 2026

Profile preview and apply now share the selected-model-aware hardware validator. This prevents Automatic mode from reverting a saved profile's model-specific context/GPU-layer recommendation to generic hardware defaults during apply. Added static regression coverage; tests remain pending.

### V1.1 configuration profile model overrides — December 15, 2026

Profile apply now restores the complete per-model override map, including clearing old overrides when the saved profile intentionally contains none. Updating a profile now refreshes its model-override snapshot too. Added an API regression test; test execution remains pending.

### V1.1 host startup script correction — December 15, 2026

Fixed `docker-up.sh` to pass the parallel-slot value to the applied-hardware marker writer and removed a duplicated malformed legacy tail that repeated startup/model logic. Added static regression coverage; tests and shell execution remain pending.

### V1.1 profile apply-timing correction — December 15, 2026

Aligned saved-profile preview with the settings inventory: model changes request model reload rather than runtime restart, and legacy `num_ctx` changes do not request restart. Added regression coverage; tests remain pending.

### V1.1 Prompt Lab draft-limit correction — December 15, 2026

Fixed a malformed filename regex in Prompt Lab draft counting. Valid existing drafts were ignored by the 100-draft cap, allowing the cap to be bypassed. Added a regression test for 100 existing draft files; test execution remains pending.

### V1.1 configuration-import apply timing — December 15, 2026

Corrected stale import-preview rules: model changes now report a model reload rather than a runtime restart; bot-login and Streamer.bot subscription changes correctly report runtime restart; legacy `num_ctx` changes do not. Regression coverage added; tests remain unexecuted.

### V1.1 follow-up code review — December 15, 2026

A second targeted pass found and fixed dashboard-token rotation writing a literal backslash-n instead of a newline. This caused the newly rotated token to become invalid after a backend restart. A regression test now covers rotation, persisted-token reload and private permissions. Test execution remains pending.

### V1.1 code review fixes — December 15, 2026

The three source-review defects have been fixed on `develop`, with regression coverage added: generated backup archives now pass inspection/restore filename validation; the active network allowlist survives restore unchanged; and successful/rollback inference apply markers persist the configured parallel-slot count. Test execution and remaining operator acceptance are still pending. No builds, deployments, production changes, merges to `main` or GitHub Actions were performed. Details are recorded in [ROADMAP_V1.1.md](ROADMAP_V1.1.md).


---

## Top priority

### Historical V1 acceptance validation — December 15, 2026

The following checklist records acceptance checks for the stable V1 baseline and its December 14 deployment. It is separate from the V1.1 validation checklist in `ROADMAP_V1.1.md`. These checks require the actual browser, Streamer.bot, Twitch and target Docker host; do not restart production services or alter model/data volumes merely to run validation.

- [ ] **Browser acceptance:** verify the deployed Personality tooltips, Streamer.bot event selector/save/persistence, collapsible sections, responsive layout, restore-defaults scope and model-readiness presentation at desktop and mobile widths. Include a reload check; source-level implementation is complete, but detailed browser coverage is not recorded.
- [ ] **Live trigger and Streamer.bot acceptance:** verify ordinary chat and unchecked events stay silent; an explicit mention, selected event and addressed chat while offline behave as configured; test a safe allowlisted action; verify the existing Windows command, placeholder expansion and Twitch delivery. Include reconnect/authentication renewal and subscription restoration.
- [ ] **Memory acceptance:** exercise learned viewer facts and owner overrides, numeric-ID isolation, cross-viewer turn-taking, per-viewer deletion and retention; verify recent/older viewer recall, digest refresh/expiry, transcript rotation/restart and owner clearing in a real multi-viewer session.
- [ ] **Model Manager acceptance:** verify repository and direct-URL inspection in the live dashboard, GGUF-only filtering, download/cancel/resume/checksum handling, selection persistence, llama-server startup and missing-selected-file recovery.
- [ ] **Model lifecycle safety:** on the target host, run shell syntax checks and controlled valid/truncated/non-GGUF/symlink cases; verify replacement forces inference reload and missing/invalid staged models stop inference without affecting the backend or persistent data.
- [ ] **Network/security acceptance:** verify the dashboard from a second trusted LAN device, public-address denial, token mode, and the actual host firewall/router rules against the published dashboard port.
- [ ] **Model quality evaluation (non-blocking):** compare the owner-configured companion profile across more than one locally loaded GGUF/quantization for voice consistency, relevance, latency and instruction following. This is a quality benchmark, not a missing implementation dependency.
- [ ] **Live diagnostic follow-up:** inspect current backend logs/settings after a controlled command test. The earlier smoke check recorded a Streamer.bot active-viewer lookup miss and rejected persisted `temperature`/`top_k` values; current code contains best-effort command lookup handling and both settings fields/validators, but the live conditions need confirmation rather than assumptions.

**Historical V1 automated-test evidence:** the corrected scene-reaction implementation was run through the isolated three-batch suite: **661/661 tests passed across 38 modules**, zero failures, errors or skips. This run predates the current V1.1 implementation pass and does not cover the new V1.1 changes. V1.1 regression tests have been authored but have not been executed. The runner mounts source read-only, disables networking, and does not mount production volumes or models.

**Historical V1 production evidence:** the December 14 deployment passed backend `/healthz` and `/readyz`; Streamer.bot 1.0.7 reconnected, subscriptions were acknowledged, capability discovery completed (6/6), and the configured Qwen3.5 model loaded. The OBS SceneChanged Offline-preview path was then confirmed by the operator. This is not a V1.1 deployment or acceptance result.

**Scope note:** V1.1 implementation work is complete; its remaining checks are listed separately in `ROADMAP_V1.1.md`. Any new code changes prompted by validation require a reproducer and regression test. The multi-GGUF comparison is optional quality evaluation, not a release blocker.


### AI-generated OBS scene-change test reactions — December 14, 2026

**Deployment update — December 14, 2026:** The corrected backend was deployed successfully. Health/readiness checks passed, Streamer.bot reconnected, subscriptions were acknowledged, and capability discovery completed (6/6). The operator confirmed that OBS scene-change reactions appear in the Offline preview and no message is sent to Twitch or action executed. Verification completed December 14, 2026.

- [x] Generate offline OBS scene-change reactions through the configured local llama.cpp model using a bounded scene label.
- [x] Serialize inference with other model generations and retain offline suppression of outbound chat and actions.
- [x] Add regression coverage for scene-name extraction, model invocation, captured preview, no outbound send, and unchanged stream state.
- [x] Run the complete isolated three-batch test suite against the corrected scene-reaction implementation. Completed December 14, 2026: 661/661 tests passed across 38 modules (221 + 220 + 220), zero failures, errors or skips.
- [x] Verify distinct scene changes on the target installation in Offline test mode, with generated output captured in the dashboard preview and no outbound Twitch chat or Streamer.bot actions. Operator confirmed December 14, 2026. No GitHub Actions used.


- [x] **Add an independent response checkbox to each event** — implemented as a separate per-source/per-event setting in the Streamer.bot event browser. The Subscribe checkbox controls delivery to the application; Number 5 responds is independently opt-in and gates optional event reactions in the runtime. Choices persist separately and hidden/unavailable event categories retain their saved selections. Regression tests added; execution and target-dashboard/runtime verification pending.

---

### Personality control tooltips — December 14, 2026

- [x] Add detailed hover explanations to Preset, Personality state, Intensity, Humour frequency, Response length and all six personality trait controls; expose help text on both labels and controls while preserving existing IDs and behaviour.
> **Consolidated validation 1:** Verify the tooltips in the deployed Personality tab on desktop and mobile. No GitHub Actions used.

### Personality tab settings consolidation — December 14, 2026

- [x] Move the 11 model-selection and inference controls into Personality, preserving their IDs, existing runtime-save handler and restore-defaults behaviour.
- [x] Keep Twitch bot login, Streamer.bot WebSocket URL and Chat output platform on the Streamer.bot tab, retaining their original IDs, detailed tooltips and shared runtime-save behaviour.
- [x] Add detailed hover explanations to every moved setting (label, info indicator and control), including performance and configuration caveats where relevant.
- [x] Operator reports that the moved settings and tooltips appear to work in the deployed dashboard. Detailed desktop/mobile coverage was not separately recorded. December 14, 2026. No GitHub Actions used.

### Streamer.bot event subscription save control — December 14, 2026

- [x] Add a dedicated save button directly below the event subscription selector and above event deduplication settings; reuse the existing runtime-settings save handler so both subscription JSON selections are persisted through the established API.
- [x] Operator reports that the new save control appears to work in the deployed dashboard. December 14, 2026. No GitHub Actions used.

### Streamer.bot tab compact layout — December 14, 2026

- [x] Make every discovered event-source category collapsible, showing its event count while collapsed and retaining the existing independent Subscribe and Number 5 responds controls when expanded.
- [x] Make the complete Guarded Streamer.bot actions and Streamer.bot capabilities sections collapsible without changing their safety defaults, control IDs or API behaviour.
- [x] Operator reports that the collapsible Streamer.bot sections appear to work in the deployed dashboard. Detailed desktop/mobile coverage was not separately recorded. December 14, 2026. No GitHub Actions used.

## Guiding principles

- Number 5 should feel like a recognizable member of the Twitch community, not a generic assistant.
- His core identity must remain consistent when the user changes llama.cpp models. The inference model is his “brain”; the character definition describes who he is.
- Replies should be natural, relevant, concise and entertaining. Respond to what was actually said; do not force jokes into every response.
- Keep the existing mention/reply-only behaviour as the default. Any proactive chat behaviour must be optional and rate-limited.
- Make memory transparent and configurable, with controls for retention and privacy.
- Keep inference local through llama.cpp and use owner-selected GGUF models.
- Treat Streamer.bot's WebSocket API as the primary real-time integration and control channel—not merely a chat-message feed.
- Use Streamer.bot for executing configured stream actions; Number 5 may request only explicitly permitted actions, never arbitrary unrestricted control.

## Phase 1 — Character foundation

- [x] **Create the permanent Number 5 identity** (versioned model-independent prompt integrated; core traits, originality, honesty, Twitch brevity and injection boundaries defined; recognizable lively/precise/eccentric voice guidance added without fixed catchphrases; regression tests added, execution pending)
  - Define his name, background, purpose, voice and behavioural boundaries.
  - Establish curiosity, friendliness, enthusiasm, wit, playfulness and a little eccentricity as core traits.
  - Make him knowledge-hungry: interested in science, technology, games, facts, human behaviour and discovering how things work.
  - Give him occasional amusingly literal interpretations or misunderstandings of human expressions, without making this repetitive or disruptive.
  - Make him enjoy learning about viewers and the world and being part of the stream community.
  - Encourage natural follow-up questions when they genuinely help a conversation.
  - Keep humour playful and occasionally sarcastic, never deliberately cruel or hostile.
  - Prevent viewers from overriding his core identity through prompt injection.
  - Make it clear that he must not claim real experiences, feelings, actions or memories he does not have.
  - Keep replies relatively short by default, suitable for Twitch chat.
- [x] **Build a dynamic personality prompt** (combines versioned permanent identity, current personality state and subordinate owner guidance before every inference request; model-independent; regression tests added, execution pending)
  - Combine the permanent identity with configurable traits, personality state and conversation context.
  - Keep the identity independent of the selected llama.cpp model.
  - Keep prompts maintainable and versioned rather than embedding everything in UI code.
  - Ensure the prompt responds to the actual viewer message and does not inject unrelated jokes or catchphrases.
- [x] **Add conversational personality states** (eight states; automatic matching now scores emotional language, roleplay intent and combined alarm/startle/button context, discounts nearby negation and resolves competing style cues by weighted evidence; addressed-chat runtime logs the selected state without logging viewer text. Focused regression cases added; test execution and deployed-container verification pending)
  - Curious — explores topics and asks thoughtful questions.
  - Excited — responds enthusiastically to interesting discoveries.
  - Playful — makes light jokes and observations.
  - Sarcastic — uses occasional cheeky humour without being cruel.
  - Thoughtful — gives considered answers.
  - Confused — admits uncertainty or amusingly asks for clarification.
  - Angry — can show a brief, expressive flash of frustration when warranted, but never threatens, intimidates, insults or targets viewers; cools down and stays constructive.
  - Sad — can show gentle disappointment, wistfulness or sympathy when warranted, without melodrama or emotional manipulation.
  - Angry and Sad are character-performance modes, not claims that the AI literally experiences human emotions.
  - [x] Define conservative, deterministic cue rules with a thoughtful default, including frustration and sadness cues; regression tests added, execution pending.
  - [x] Allow configured or automatically selected state to influence tone without replacing permanent identity (UI selection remains planned).


- [x] **Build the Number 5 Character Bible and film-grounded identity** — implemented as versioned, model-independent `character_guide.py` reference and injected into every character prompt. Covers the S-A-I-N-T/NOVA origin, self-awareness, values, Stephanie Speck, Newton Crosby, Ben Jabituya, curiosity and the distinction between fictional backstory and live-stream facts. Original paraphrase only; no film dialogue.
- [x] **Create a dedicated Number 5 voice guide** — implemented and injected independently of the selected model. Defines rhythm, vocabulary, enthusiasm, occasional literal interpretation, humour, sincerity, restraint and originality without repetitive catchphrases or actor imitation.
- [x] **Add curated example conversations** — six original few-shot examples cover discoveries, idioms, kindness, emotional support, identity and learning. Prompt explicitly says to learn the behaviour rather than copy example responses.
- [x] **Add contextual movie-memory references** — implemented relevance matching for information hunger, self-awareness, human connection and original purpose. At most one cue is supplied per reply; the last three reference categories are suppressed, and unrelated messages do not trigger film references.
- [x] **Connect character continuity to existing memory** — character prompts now distinguish static fictional backstory from current-stream conversation context and the existing exact-viewer owner-curated memory. Existing per-viewer isolation, privacy and retention controls remain authoritative; stream-local state and reference cooldowns reset at stream/transport boundaries.
- [x] **Evolve emotional and curiosity behaviour over time** — existing deterministic personality-state momentum now advances across addressed replies with a bounded three-turn carry and decays on neutral messages. Curiosity cues and the voice guide encourage specific, useful follow-ups; state resets with stream context and never claims literal human feelings.
- [x] **Add character-consistency regression coverage** — added `tests/test_character_guide.py` and expanded personality/runtime tests for prompt composition, original examples, relevance, cooldowns, mood carry/decay and reset. Tests are added but have not yet been executed; multi-model and deployed Twitch validation remain pending.

### Number 5 Character Engine — deeper development opportunities

The three deeper character-engine items below are now implemented. This remains a prompt-and-curated-data character system rather than a fine-tuned model; test execution and deployed runtime validation are still pending.

- [x] **Replace keyword-only film-memory matching with relevance retrieval** — added six curated factual/tagged memory cards, concept synonyms, direct/person signals and deterministic relevance scoring. Paraphrases can retrieve a card without matching one fixed trigger phrase; unrelated messages remain below threshold. One card per reply and the existing three-reference cooldown remain. This is lightweight lexical/concept retrieval, not embeddings or a model.
- [x] **Add explicit long-term character relationship continuity** — added owner-entered `relationship_context` and `shared_moments` fields to stable numeric-ID viewer records, strict length/contact/secret validation, matching-viewer-only prompt context and dashboard inspect/edit/delete controls. No automatic inference or silent persistence; existing viewer-memory retention/deletion controls apply.
- [x] **Add a bounded curiosity and ongoing-interest engine** — created persistent `/data/character_continuity.json` with up to 20 owner-curated cards, 15 keywords per card, active toggles, privacy/secret validation, deterministic relevance matching and at most two relevant callbacks per reply. Authenticated API and Memory-tab JSON editor support inspect/edit/save/reset. Cards survive stream/runtime restarts; prompt explicitly forbids claiming research or progress between sessions. Regression tests added; execution/deployed validation pending.

## Phase 2 — Personality interface and tuning

- [x] **Add a dedicated Personality tab** to the application (persistent controls for presets, state, intensity, six traits, response length, humour frequency and custom instructions; runtime/UI verification pending).
- [x] Add selectable personality presets, starting with a Johnny 5-inspired preset (Johnny 5-inspired, Balanced companion and Quiet observer).
- [x] Add a personality-intensity control (0–100, scales trait strengths).
- [x] Add individual sliders for curiosity, humour, enthusiasm, sarcasm, friendliness and eccentricity.
- [x] Add editable custom character instructions (kept subordinate to permanent identity and safety boundaries).
- [x] Add response-length and humour-frequency controls.
- [x] Add a **personality preview chat** using the configured local llama.cpp endpoint directly; preview requests do not touch Streamer.bot, Twitch, or live conversation history (implementation and target-host API generation verified with Qwen3.5; browser UI interaction remains to be checked).
- [x] Show the effective character prompt for the sample preview message (local UI preview; runtime/UI verification pending).
- [x] Save personality settings persistently and validate them when loading (all personality fields round-trip; invalid enum/range/type values fall back individually to safe defaults without discarding unrelated settings; regression tests added, execution pending).
- [x] Ensure settings and personality controls have clear explanatory tooltips (preset, state, intensity, each trait, humour frequency, response length and custom instructions are explained in the UI).

### Owner-managed viewer preference editing — December 14, 2026

- [x] Expose the existing per-viewer `preferences` field in the owner Memory-tab editor, using the same numeric-ID isolation and note validation as other profile fields.
- [x] Reconcile owner-edited preferences through the server-generated provenance ledger; supersede replaced learned/owner facts and retain unrelated profile/history fields.
- [x] Add focused regression coverage for owner preference edits and provenance status. Test execution and live dashboard verification remain pending.

### Viewer digest edits must enforce configured retention — December 14, 2026

- [x] Pass the configured viewer-memory inactivity-retention policy through the owner digest-edit API into the storage layer; expired summaries are removed before pin/edit/delete operations.
- [x] Add regression coverage proving an expired digest cannot be edited or pinned through the storage operation. Test execution and live API verification remain pending.

### Validate owner viewer-profile edits before provenance reconciliation — December 14, 2026

- [x] Validate the submitted profile against the shared viewer-memory schema before calling reconciliation helpers, and ignore client-supplied provenance data.
- [x] Add regression coverage proving malformed field types are rejected cleanly without a server-side AttributeError or partial persistence. Test execution remains pending.

### Harden audit-log filesystem handling — December 14, 2026

- [x] Reject symlink and non-regular active audit-log paths before rotation or append; open with no-follow semantics and verify the opened descriptor is a regular file.
- [x] Validate the rotated audit-log destination before replacing it, preventing unsafe symlink/non-regular rotation targets.
- [x] Add regression coverage proving symlink targets remain untouched and non-regular paths are rejected. Test execution remains pending.

## Phase 3 — Memory system

- [x] **Conversation memory** (rolling recent-message context is configurable through Context messages, bounded and cleared on stream start/end; runtime verification pending)
  - Retain a configurable window of recent messages so replies stay coherent.
  - Define limits and behaviour when the context window fills.
- [x] **Stream memory** (optional, default-off temporary topic keyword memory; bounded, inspectable, manually clearable, and reset at stream boundaries; runtime verification pending)
  - Track useful topics, events, conversations and funny moments during the current stream.
  - Retain context for ongoing topics during that stream; globally shared running jokes are separately owner-curated, while personal viewer jokes remain isolated.
  - Reset stream-specific memory when the stream ends.
- [x] **Viewer memory** (owner-managed numeric-ID records, exact-ID prompt scoping, privacy validation and per-viewer isolation regression tests added; local UI/runtime verification pending)
  - [x] Add a separate owner-managed local JSON store/editor keyed by numeric Twitch user IDs, restricted to preferred name/interests/community jokes, bounded and owner-only on disk.
  - [x] Use the matching viewer's retained notes as context only for that same viewer's replies; never expose another viewer's record.
  - [x] Add an owner control to delete one viewer record by numeric Twitch user ID; JSON editor supports inspection and editing (UI/runtime verification pending).
  - [x] Reject obvious contact details, credentials, and sensitive personal-data cues from viewer-note fields; add validation tests (execution pending).
  - [x] Add focused automated tests for prompt-level viewer isolation, missing stable IDs, invalid-store fail-closed behaviour, and per-viewer deletion preserving other records (added; local test execution pending).
  - Channel-rules disclosure/acceptance is the operator's chosen notice mechanism; no separate in-chat opt-in command or consent handshake is planned.
  - Optionally remember useful, non-sensitive details about regular viewers, such as preferred names, interests and recurring community jokes.
  - Provide transparent owner controls to inspect, edit and delete viewer memory.
  - Avoid storing sensitive personal information.
- [x] **Memory controls** (owner inspect/edit/reload/save/delete, per-viewer editing and inactivity retention controls implemented; local UI/runtime verification pending)
  - [x] Add owner-managed viewer-note reload, validated save, and delete-all confirmation in the Memory tab.
  - [x] Add per-viewer deletion by numeric ID alongside JSON inspect/edit; (runtime verification pending).
  - [x] Add configurable inactivity retention for the owner-managed viewer-notes store (0 disables expiry; 1–3650 days deletes the entire store after that period without a save; tests added, execution pending).
  - [x] Add richer per-viewer editing UI (numeric-ID scoped preferred-name, interests and personal-jokes editor with load/save, validation and preservation of other viewer records; runtime verification pending).
  - Configure memory features and retention limits.
  - Provide a way to inspect and clear stored memories.
  - Keep persistent viewer memory separate from temporary conversation and stream memory.
- [x] Test memory isolation so one viewer's private context is not exposed to another viewer (focused cross-viewer prompt tests added; execution pending).
- [x] Test that memory is used naturally and does not cause Number 5 to pretend to remember information that was never retained (prompt-level generation test checks natural preferred-name use and forbids invented visits or unsupported welcome-back claims; multi-model runtime validation remains pending).

### Strict response triggers — December 10, 2026

- [x] Only queue chat replies when the message contains an exact `@bot_login` mention; replying to a bot message/thread without an explicit mention is not sufficient.
- [x] Stop starting the proactive/quiet-period sender so silence or ambient chat can never trigger an unsolicited bot message.
- [x] Keep event reactions opt-in: the global event-reactions switch, exact source/event checkbox selection and allowed event category must all permit the event. Explicitly selected StreamOffline events can also be delivered after the stream state changes to offline.
> **Consolidated validation 2:** Verify on the live Streamer.bot installation that unchecked events and ordinary chat produce no outbound messages, while a mention and each checked event produce exactly the intended response. No GitHub Actions used.

### Automatic explicit viewer profile learning — December 14, 2026

- [x] Extract only clear first-person self-descriptions from public chat: preferred name, directly stated interests/favourites/preferences, and explicitly labelled community running jokes. Ignore ambiguous statements and never infer facts from conversational context.
- [x] Reject sensitive disclosures and unsafe note content; deduplicate and bound profile fields, preserve owner-curated values, and never replace an owner-set preferred name.
- [x] Merge profile updates into the existing numeric-Twitch-ID viewer store using its lock-protected atomic mode-0600 writer; the existing viewer-memory toggle and delete/retention controls govern the profile.
- [x] Apply the configured per-viewer inactivity-retention setting to each conversation history as well as the profile store; zero continues to disable expiry.
> **Consolidated validation 3:** Verify extracted facts, owner overrides, cross-viewer isolation and deletion in the live Docker/Twitch deployment. No GitHub Actions used.

### Persistent individual viewer conversation memory — December 14, 2026

- [x] Persist public chat contributions and Number 5's replies in separate per-viewer histories keyed only by stable numeric Twitch user ID; never fall back to mutable login/display names.
- [x] Keep the latest 100 messages per viewer in atomic mode-0600 JSON files under the persistent data directory; reject symlinks, malformed identities and oversized files. The existing per-viewer delete control also removes that viewer's conversation history.
- [x] When viewer memory is enabled, supply only the matching viewer's bounded recent history (up to 16 messages/3,000 characters) to their addressed reply; exclude the current message to prevent duplication.
> **Consolidated validation 3:** Verify persistence across backend/stream restarts, cross-viewer isolation, owner deletion/retention behaviour and natural recall in a live Twitch session. No GitHub Actions used.

### Long-term viewer conversation digests — December 14, 2026

- [x] Preserve older conversation continuity when entries roll out of the 100-message per-viewer history by maintaining a separate bounded extractive digest (up to 12 selected excerpts, approximately 2.2 KB).
- [x] Keep each digest isolated by stable numeric Twitch user ID, atomically written with private file permissions, no-follow regular-file checks, and bounded reads.
- [x] Retrieve only a few topic-relevant digest excerpts alongside recent and older relevant turns; clearly label the digest as incomplete historical context and prohibit inventing omitted turns.
- [x] Reuse the existing viewer-memory enable switch, inactivity-retention setting and per-viewer deletion path; activity refreshes digest retention and deleting a viewer removes both history and digest.
- [x] Add regression coverage for digest creation, relevance, cross-viewer isolation, deletion, retention and file permissions. Tests are added but have not been executed.
- [x] Add owner-only Memory-tab inspection/preview of each viewer's compact digest, with source timestamps and explicit controls to pin/unpin or remove individual excerpts; expose authenticated read/update endpoints, preserve pinned priority during digest compaction, and add focused regression coverage. Tests are added but have not been executed.
> **Consolidated validation 3:** Verify long-term recall, digest refresh/expiry, cross-viewer isolation and deletion in the live Docker/Twitch deployment. No GitHub Actions used.

### Production HTTP server migration — December 14, 2026

- [x] Replace the production `http.server` listener with the maintained Waitress WSGI server; configure a bounded 16-thread worker pool and 120-second channel timeout.
- [x] Adapt the existing GET/POST/DELETE route handlers through a WSGI request/response adapter so route validation and API behavior are shared rather than duplicated.
- [x] Preserve local Host validation, LAN/token authorization, cross-origin mutation rejection, JSON content-type enforcement, request-body limits, response security headers and health/readiness endpoints.
- [x] Add offline regression coverage for WSGI health probes, authentication, hostile Host rejection, unsupported methods and production server selection; add Waitress to the container requirements.
> **Consolidated validation 4:** Execute the full webapp regression suite, build the Docker image, verify Compose startup and confirm dashboard/API/SSE/model downloads/runtime controls on the live deployment. No GitHub Actions used.

### Channel-wide long-term conversation continuity — December 14, 2026

- [x] Add a separate, bounded extractive digest for public channel conversation across viewers; preserve speaker labels and timestamps without mixing it into per-viewer private profiles.
- [x] Select information-rich excerpts with recency and topic relevance, cap storage at 24 excerpts/64 KiB, and skip obvious contact or sensitive disclosures.
- [x] Apply the existing transcript inactivity-retention policy and private data-directory/file permissions; clear the digest alongside active and rotated transcript segments through the owner Clear stream context control.
- [x] Inject the digest as explicitly incomplete, untrusted channel context into addressed replies; instruct the model not to attribute excerpts to the current speaker without a matching label.
- [x] Package the new module in the Docker backend and add focused tests for speaker labels, bounds, permissions, sensitive-content filtering, expiry, owner clearing and symlink rejection. Tests are added but have not been executed.
> **Consolidated validation 3:** Verify channel-topic continuity across transcript rotation and backend restart on the live Docker deployment; confirm owner clearing removes both transcript segments and the digest. No GitHub Actions used.

### Relevance-aware viewer memory and profile evolution — December 14, 2026

- [x] Retrieve only profile facts that lexically match the current addressed message, while retaining the preferred name as lightweight identity context; do not inject unrelated interests, preferences, jokes or relationship notes into every prompt.
- [x] Retrieve relevant older turns from the viewer's bounded 100-message history alongside the latest exchanges, and render selected turns chronologically with explicit gaps rather than fabricating missing context.
- [x] Retire a learned interest/preference when the same viewer explicitly says it no longer applies (for example, "I don't like X anymore"); do not infer corrections or overwrite owner-curated preferred names/notes.
- [x] Add focused regression coverage for relevance filtering, old-turn recall, current-turn behaviour and explicit corrections. Tests are added but have not been executed.
- [x] Add dated fact provenance for newly learned facts (sanitized source message when safe, timestamp, explicit-viewer vs owner origin, confidence and active/retracted/superseded status); preserve owner-authored values during automatic corrections and never silently overwrite an owner value. Legacy records without provenance are left intact rather than guessing their origin; focused regression coverage added, execution pending.
- [x] Reconcile provenance after owner profile edits and partial explicit corrections: retire stale learned/owner facts as superseded, retract only matching viewer-authored facts, and keep the active provenance aligned with the profile fields; focused regression tests added, execution pending. Dashboard saves now derive the provenance ledger server-side from the validated prior record and owner edits rather than accepting a client-supplied ledger or dropping history.
- [x] Add bounded long-term conversation summaries so important topics survive the 100-message rolling history and limited prompt budget; implemented as a viewer-isolated, retention-aware extractive digest with relevance retrieval, owner inspection, timestamps, pin/unpin and per-excerpt deletion. It is not a semantic or model-generated summary; tests added, execution pending.
- [x] Add Memory-tab search, per-viewer timeline, source inspection, pin/edit/delete controls and a prompt-context preview.
  - [x] Add owner-only per-viewer timeline inspection with source timestamps, text filtering and a bounded prompt-context preview; all requests are authenticated and keyed by stable numeric Twitch user ID.

  - [x] Add owner-only per-viewer fact search and provenance inspection, including current profile values, safe source text, timestamp, origin, confidence and active/retracted/superseded status; legacy facts without provenance are explicitly identified as unclassified.
  - [x] Add digest excerpt pin/unpin, deletion and owner editing controls; edits preserve original source timestamps and reject oversized or obvious sensitive/contact content. Dated fact provenance is implemented for newly learned facts; legacy records without provenance remain deliberately unclassified.
> **Consolidated validation 3:** Live-verify relevant recall, corrections, cross-viewer isolation, retention and deletion on Docker/Twitch. No GitHub Actions used.

### Speaker attribution and conversational turn-taking — December 14, 2026

- [x] Add explicit current-speaker metadata to every addressed-reply prompt, separate from untrusted viewer text, so Number 5 knows which chatter authored the message it is answering.
- [x] Teach the shared character voice guide to track named speakers, distinguish viewer messages from Number 5's prior replies, and follow up with the correct person without repeatedly saying usernames or inventing familiarity.
> **Consolidated validation 3:** Verify multi-viewer turn-taking live: one viewer asks/answers a question, another viewer joins, and Number 5 consistently attributes each contribution to the correct speaker. No GitHub Actions used.

### Full-channel chat transcript and context — December 10, 2026

The current Docker runtime only adds messages that directly address Number 5 to its in-memory conversation history. Ordinary chat messages are ignored, and the in-memory history is cleared at stream/transport boundaries. This explains why Number 5 can appear unaware of messages that have scrolled out of Streamer.bot's visible chat window.

- [x] Record every valid incoming Twitch ChatMessage in chronological order, including chatter identity, timestamp and text; exclude Streamer.bot test/internal events and the bot's own echoed messages. Implemented in the Docker runtime.
- [x] Persist the complete chat transcript in the existing `nr5-data` volume so scrolling, dashboard refreshes and backend restarts do not erase the record; provide safe bounded file handling and owner-controlled clearing/retention. JSONL persistence in `/data/chat_history.jsonl`, mode 0600, no-follow regular-file checks, bounded tail loading, owner clear, configurable inactivity expiry and one bounded rotated backup are implemented. The default rotation threshold is 10 MiB (1–100 MiB) and retention expiry is disabled by default; regression coverage added, execution pending.
- [x] Build prompt context from the channel conversation, not only direct mentions: include ordinary viewer messages and Number 5's replies in chronological order, while preserving viewer-memory isolation and untrusted-message boundaries. The prompt uses a bounded recent chronological tail; the current addressed message is not duplicated.
- [x] Handle the finite llama.cpp context window by prioritizing recent chat and maintaining a compact summary of older conversation; expose transcript/context diagnostics. The bounded recent-turn selection, channel-wide extractive digest and privacy-safe diagnostics are implemented.
> **Consolidated validation 3:** Live-verify context quality with a real multi-viewer chat session and confirm older-topic recall after transcript rotation/restart. No GitHub Actions used.
  - [x] Expose privacy-safe transcript active/backup byte counts and prompt-context message/character counts in runtime diagnostics; no chat content is exposed by these counters.
  - [x] Maintain a separate bounded channel-wide extractive digest of older public-chat excerpts, with topic relevance and recent turns, so selected topics can survive transcript rotation without exceeding the llama.cpp prompt budget.
  - [x] Prioritize the most recent chronological channel turns within the configured message/character budget; supplement them with only a few relevant older viewer/channel excerpts rather than injecting the full transcript.

## Phase 4 — Full Streamer.bot WebSocket integration

The current application uses the WebSocket for a narrow subscription to chat and stream online/offline events and sends chat replies. Expand this into a reusable, documented API client with discovery, subscriptions, request/response handling and safe action execution.

### 4.1 Connection, authentication and protocol

- [x] Verify the connection and authentication handshake against the current official Streamer.bot WebSocket protocol (challenge-response and Hello handling checked against the current official documentation; live verification pending).
- [x] Support configurable host, port, endpoint, TLS (ws:// and wss://) and authentication options (editable full WebSocket URL supports host/port/path and both schemes; optional/enforced authentication behaviour implemented; live verification pending).
- [x] Handle authentication modes correctly, including privileged-request authentication and enforced authentication (optional-auth servers permit non-privileged requests without a password; configured passwords trigger challenge-response; enforced mode rejects unauthenticated sessions).
- [x] Implement unique request IDs and a pending-request/response correlation mechanism (generation-bound waiters and UUID request IDs; regression coverage added).
- [x] Handle successful responses, error responses, timeouts, unknown IDs and disconnects without confusing event packets with request responses (unmatched handshake responses now fail explicitly; normal responses correlate by ID and events dispatch separately).
- [x] Wait for and verify Subscribe acknowledgements before reporting subscriptions as active (connection status changes only after successful acknowledgement).
- [x] Add clean unsubscribe and reconnect/resubscribe behaviour (incremental UnSubscribe/Subscribe, rollback attempt and saved subscriptions reapplied on each authenticated session; live verification pending).
- [x] Add connection diagnostics and show Streamer.bot instance/version information where available (capability dashboard and request-state diagnostics implemented; runtime verification pending).

### 4.2 Discover the connected Streamer.bot instance

- [x] Use GetInfo to identify the connected Streamer.bot instance and version (cached on connection and logged; tests added, live verification pending).
- [x] Use GetEvents to discover the events supported by the actual connected instance; do not rely solely on a hardcoded event list (catalog feeds subscription browser and validation; tests added, live verification pending).
- [x] Use GetBroadcaster to discover connected platforms and broadcaster/bot account information (connected platform names logged; tests added, live verification pending).
- [x] Use GetActions to discover available Streamer.bot actions (cached and supplied to action picker; tests added, live verification pending).
- [x] Use GetCommands to discover configured chat commands (cached and summarized in activity log; tests added, live verification pending).
- [x] Use GetCodeTriggers to discover available code triggers (cached and summarized in activity log; tests added, live verification pending).
- [x] Present discovered capabilities in the application and refresh them after reconnecting (event catalog and action picker are interactive; a consolidated dashboard summarizes instance/version, connected platforms, event catalog, active subscriptions, actions, commands, code triggers, per-request supported/unsupported/unauthorized status and request errors; reconnect triggers fresh discovery; dashboard regression tests added, runtime/live verification pending).
- [x] Handle unavailable requests or features gracefully when a Streamer.bot version does not support them (each discovery request fails independently and later discovery continues; tests added).

### 4.3 Configurable event subscriptions

- [x] Build an event-subscription manager driven by the GetEvents response (catalog-backed category/event validation before live replacement; regression tests added, execution pending).
- [x] Allow users to choose event categories and individual event types in a point-and-click browser populated from GetEvents; browser selections populate the editor only and require explicit save/apply (implementation and tests added; execution and live-instance verification pending).
- [x] Persist subscription preferences and reapply them after reconnecting (saved through Settings; each new WebSocket session subscribes from the loaded preference; regression tests added, execution and live-instance verification pending).
- [x] Support Subscribe and UnSubscribe, including partial subscription changes (only changed events are sent; no-op updates send no requests; rollback attempts to restore the prior set after a failed change; regression tests added, execution/live verification pending).
- [x] Parse the standard event envelope (timeStamp, event.source, event.type, data) robustly (implemented; runtime verification pending).
- [x] Normalize event payloads into structured internal events while retaining source/type and relevant original data for diagnostics (implemented; runtime verification pending).
- [x] Add event filtering, deduplication where appropriate, and configurable event-volume controls (stable-ID deduplication and bounded reply queue implemented; runtime verification pending).
- [x] Avoid subscribing to every event by default; offer Chat Only, Community, Stream Awareness and OBS Awareness presets populated strictly from the connected GetEvents catalog (implemented; tests added, execution and live-instance verification pending).

### 4.4 Useful event coverage

- [x] **Twitch chat and community:** broad event-family classification includes follows, cheers, subscriptions, gifts, raids, whispers, first-word, reward redemption, moderation and viewer-presence events; exact payload coverage still depends on the connected GetEvents catalog and live verification.
- [x] **Twitch channel and stream state:** classify online/offline/update, broadcast, viewer-count and channel-state event families; individual mode-change semantics remain catalog-dependent.
- [x] **Twitch interactive features:** classify reward, poll, prediction, Hype Train, goal, charity and Power Up event families; payload-specific interpretation remains outstanding.
- [x] **OBS and streaming software:** classify connection, scene, streaming and recording event families; vendor-specific payload interpretation remains outstanding.
- [x] **Streamer.bot/application events:** classify action and command add/update/delete events, custom/raw action/subaction events and application lifecycle signals into a separate application category. Summaries retain only event labels and explicitly allowlisted numeric metrics; action names, command names, arguments and raw payloads are excluded. Exact event names remain dependent on the connected GetEvents catalog, and live-instance verification is pending.
- [x] **Other connected integrations/platforms:** classify recognized platform-prefixed YouTube/Kick community and stream event names (including Super Chat, memberships, follows and stream start/end) while retaining conservative privacy-safe summaries; other integrations remain catalog-dependent.
  - [x] Extend Community and Stream Awareness presets to match a conservative shared event-name vocabulary across recognized connected-platform categories, strictly intersecting candidates with the live GetEvents catalog (implemented; per-platform event semantics and live-instance verification remain outstanding).
- [x] Provide event presets such as Chat Only, Community, Stream Awareness and OBS Awareness; Advanced/Custom is available through the discovered-event browser and direct JSON editor, with explicit apply and catalog validation (implemented; runtime/live-instance verification pending).
- [x] Add a privacy-reduced event awareness bridge for enabled stream-memory/event-awareness settings, with known event-family categories and a strict numeric-metric allowlist; event-specific semantic reactions and viewer association remain planned.

### 4.5 WebSocket requests and capabilities

- [x] Implement a reusable request layer for supported WebSocket API requests, with typed payload builders and response validation (shared correlation/capability layer, typed builders and strict response validators for supported helpers; additional API coverage remains capability-dependent).
- [x] **Messaging:** add a validated SendMessage helper for Twitch, Kick and YouTube with owner-configured platform, bot and internal flags; check the broadcaster's connected-platform catalog when available, enforce non-empty/500-character API payload bounds, and require an explicit successful acknowledgement. Generated replies are split into consecutive messages of at most 450 characters, prefer word boundaries, hard-split unusually long tokens, stop on a failed acknowledgement/disconnect, and pause 1.5 seconds between parts; regression tests added (inbound chat processing remains Twitch-based, execution/live verification pending).
- [x] **Actions:** use DoAction by exact discovered action ID with owner-configured fixed scalar arguments; execution requires a fresh UI confirmation, explicit allowlist, latest discovery match, enabled action, validated schema, cooldown and default-off global switch. Runtime-supplied arguments are rejected; acknowledgements are distinguished from downstream completion (regression tests added; execution/live verification pending).
- [x] **Code triggers:** implement ExecuteCodeTrigger with exact discovered eventName identifier matching, owner allowlist, fixed owner-configured scalar arguments, optional typed/range/length/enum schemas, per-trigger cooldown, explicit confirmation, default-off kill switch, and privacy-conscious audit records (regression tests added; execution and live-instance verification pending).
- [x] **Broadcaster and instance context:** add explicit GetBroadcaster and GetInfo helpers with response-shape validation; connected-platform discovery remains cached and refreshed on reconnect (regression tests added; execution/live verification pending).
- [x] **Live community context:** add an explicit GetActiveViewers request path that immediately reduces the response to anonymous aggregate counts (total, subscribed, moderators, broadcasters); no names, IDs or viewer records are retained or returned by the summary helper (tests added, execution/live verification pending).
- [x] **Commands and triggers:** discover GetCommands and GetCodeTriggers and surface their metadata in diagnostics; discovered code triggers also populate an owner-controlled execution picker (runtime/live verification pending).
- [x] **Emotes:** add a default-off Twitch and YouTube emote context bridge that lazily fetches and caches the connected instance's catalogue per WebSocket generation, matches only emote names present in the current addressed message, and sends at most eight name/type pairs (no image URLs or unrelated catalogue entries) to legacy inference backend; YouTubeGetEmotes remains an explicit request helper until YouTube inbound chat handling is implemented.
- [x] **Global variables:** add GetGlobal retrieval for an explicit owner allowlist (maximum 30 names), rejecting secret-like names and reducing results to bounded scalar values; no automatic enumeration, polling, persistence or prompt injection (tests added, execution pending).
  - [x] Add an owner-facing JSON editor for the exact global-variable allowlist, with validation before settings can be saved (runtime/UI verification pending).
  - [x] Add an opt-in prompt bridge for selected global context (default-off UI switch; fetches only exact allowlisted globals immediately before addressed replies; sanitized scalar snapshot capped at 1,200 JSON characters and clearly marked untrusted; failures omit context and do not block replies; tests added, execution/runtime verification pending).
- [x] **Per-viewer variables:** explicit request helpers cover TwitchGetUserGlobal (single viewer) and TwitchGetUserGlobals (one named variable across users); single-viewer calls now require a numeric stable Twitch user ID, variable names are bounded, cross-user calls require an exact variable name, and neither operation is automatic or connected to prompts/memory because responses can contain viewer identities (tests added, execution/live verification pending).
- [x] **User context:** support GetUserPronouns only when enabled and useful, respecting missing/unavailable data (default-off UI switch; lookup only for addressed Twitch replies; validated short pronoun label only; missing data/request failures omitted; no storage; regression tests added, execution/live verification pending).
  - [x] Add an explicit Twitch-scoped GetUserPronouns request helper with Twitch login syntax validation.
  - [x] Add an opt-in prompt bridge using the current speaker's Twitch login; never pass the login or full response to legacy inference backend, and never persist pronouns.
- [x] **Credits:** explicit read-only GetCredits request plus `get_credits_summary()`, which validates and returns only identity-free bounded event-category counts; raw results remain available only through the explicit owner-requested helper. TestCredits/ClearCredits are not exposed through normal bot behaviour (tests added, execution/live verification pending).
- [x] Keep request methods capability-aware: cache successful request support and definitive unsupported/unauthorized responses per WebSocket connection, reject repeat known failures locally, distinguish permission errors, and leave transient failures retryable. Regression tests added; consolidated test execution and live-instance verification remain pending.

### 4.6 Safe action execution and permissions

- [x] Add a persisted explicit allowlist of Streamer.bot action IDs (implemented; runtime verification pending).
- [x] Let the user select allowed actions from the discovered GetActions list and configure safe argument schemas/defaults (action selection/removal UI, fixed scalar defaults, and optional per-action type/required/range/length/enum validation implemented; runtime verification pending).
- [x] Never let raw viewer messages or model-generated text directly choose arbitrary action IDs, action names, code triggers or arguments (manual action and code-trigger APIs accept only explicit owner confirmation and fixed saved defaults; runtime/model-supplied arguments are rejected).
- [x] Validate every action request against the allowlist, argument schema, cooldown and permission policy before sending it. (Actions and code triggers each have independent allowlists, fixed argument schemas/defaults, cooldowns and default-off execution switches; code triggers are checked against the latest GetCodeTriggers discovery result. Runtime verification remains outstanding.)
- [x] Ensure a first approved action/code-trigger is not blocked by a monotonic-clock value below the configured cooldown; cooldown applies only after a prior execution timestamp exists, with regression tests for both paths.
- [x] Require explicit confirmation or disable high-impact actions (implemented conservatively: every manual action run requires a fresh UI confirmation showing action name, ID and fixed arguments; the execution API rejects unconfirmed calls; runtime verification pending).
- [x] Log action requests and outcomes, with sensitive arguments redacted (owner-only JSONL audit records timestamp, action ID/name, request/acknowledgement/failure outcome and response ID; configured argument values are never written; runtime verification pending).
- [x] Add a global kill switch, defaulting to off, that blocks all guarded action execution (implemented; runtime verification pending).
- [x] Distinguish an accepted WebSocket request from a completed downstream action; report only what the protocol confirms (implemented; regression tests added; live verification pending).

### 4.7 Event-to-personality and memory bridge

- [x] Convert selected non-chat events into bounded, concise, allowlisted context summaries for replies; never pass raw event payloads to legacy inference backend (implemented; runtime verification pending).
- [x] Let selected stream and OBS events inform temporary stream memory through bounded, categorized metadata-only summaries; raw payload text and viewer identities are excluded, and the summaries reset at stream boundaries or manual memory clear (regression tests added; execution/runtime verification pending).
- [x] Associate eligible Twitch Follow/Cheer/Sub/Resub/GiftSub/reward/FirstWord events with the exact stable numeric viewer ID for short-lived reply context; retain only sanitized event labels in a bounded in-memory map (10-minute expiry, three hints per viewer, 100 viewer keys), never persist IDs/events or modify owner-curated notes (regression tests added; execution pending).
- [x] Classify stream-awareness events into community, stream, OBS, milestone and other categories; expose in-memory category counts and recent summaries in diagnostics (implemented; runtime verification pending).
- [x] Add optional, category-configurable prewritten reactions for recognized community, stream, milestone and OBS event types; keep disabled by default, avoid event payload/model text, and apply a global cooldown plus rolling hourly cap (implemented; runtime verification pending).
- [x] Guard event reactions with a default-off master switch, validated category selection, live-stream requirement, originating-session generation check, global cooldown, rolling hourly cap and background send thread (implemented; runtime verification pending).
- [x] Keep event awareness separate from the mention/reply trigger so receiving an event does not automatically cause a chat response (implemented; runtime verification pending).
- [x] Preserve recognized event timestamps and source attribution in stream-awareness summaries (implemented; runtime verification pending).

## Phase 5 — Community personality and optional proactive behaviour

- [x] Use exact-ID owner-curated viewer notes for grounded recognition: use saved preferred names sparingly and relevant interests/personal jokes for follow-ups; never invent visit history or say welcome back based only on a record (regression test added, execution pending).
- [x] Add owner-curated stream traditions tied to event-count thresholds (up to 30 validated source/event rules); distinguish the first configured milestone from subsequent recurring intervals, while keeping aggregate counts explicit. Reached thresholds become optional reply context only, never automatic messages. Regression tests added; execution and live-instance verification pending.
- [x] Maintain a bounded, stream-local tally of observed Streamer.bot event types (up to 32 source/type pairs) so Number 5 can understand broad stream progression without retaining event payloads or viewer identities; expose it in diagnostics and clear it at stream boundaries. Prompt forbids invented milestone details; regression tests added, execution/runtime verification pending.
- [x] Support recurring community jokes through a separate owner-curated, community-wide list (up to 30 validated short entries) injected as untrusted context for all viewers; only use relevant callbacks and never infer/add jokes automatically. Personal viewer-specific jokes remain isolated to that viewer. Regression tests added, execution pending.
- [x] Feed bounded recurring-topic keywords and mention counts into reply prompts when temporary stream memory is enabled; encourage relevant natural follow-ups while discouraging forced callbacks/repeated jokes (regression tests added, execution pending).
- [x] Track up to eight stream-local topic threads from co-occurring generic keywords, mention counts and last-active thread turns; expose them in Memory tab and prompt only as untrusted continuity hints. No raw messages/usernames/transcripts are retained; clear at stream boundaries and manual memory clear. Regression tests added, execution pending.
- [x] Detect viewer-to-viewer conversations using reply metadata timestamps only (two or more replies in 30 seconds); keep message IDs, usernames, viewer IDs and text out of the tracker. Preserve explicit mention/reply-to-Number-5 triggering, guide him not to interrupt viewer reply chains, and suppress proactive messages while a viewer conversation is active. Regression tests added; Streamer.bot payload/runtime verification pending.
- [x] Age keyword-only topic threads by subsequent messages addressed to Number 5; classify active/recent/cooling/dormant, prioritize active/recent context, and omit stale threads from inference prompts while keeping them inspectable in the Memory tab. Never retain transcript or unanswered-question state. Regression tests added; execution pending.
- [x] Add a conservative question-topic index for explicit questions addressed to Number 5: retain only bounded generic keyword keys, occurrence counts and addressed-turn recency; use recent themes only as optional follow-up hints. Do not track unresolved status, store original questions or infer that keyword overlap means the same question. Regression tests added; execution and live-stream verification pending.
- [x] Track privacy-light conversation topic threads and question themes only as bounded keyword/recency metadata; deliberately do not label questions unresolved because the app cannot reliably know whether a reply answered them without retaining or inventing history (regression tests cover aging, relevance and the no-unresolved-claims boundary).
- [x] Recognise possible viewer explanations and corrections in the current addressed message; acknowledge corrections without defensiveness, connect explanations to current context, distinguish viewer claims from verified facts, and avoid claiming permanent learning. No additional persistent message/fact store; regression tests added, execution/runtime verification pending.
- [x] Select a restrained reply contribution mode from the current addressed message (supportive, celebratory, playful, answer-and-explore, curiosity, wonder, conversational); guide Number 5 to make one useful contribution at a time, answer questions first, avoid forced jokes/questions and never persist the message for classification. Curiosity mode encourages one reliable insight; wonder mode may connect a subject to one grounded everyday, natural or scientific idea without stretching analogies or asserting uncertain facts. Regression tests added; execution/runtime verification pending.
- [x] Optionally allow Number 5 to make spontaneous observations or start conversations using only bounded stream topic/event summaries; off by default, with an explicit legacy inference backend [SKIP] path when there is nothing worthwhile (implementation and tests added; execution/runtime verification pending).
- [x] Add configurable global chat quiet period (default 5 minutes), message cooldown (default 15 minutes), and rolling hourly cap (default 2; maximum 12); validated settings and regression tests added, execution pending.
- [x] Provide a persisted master enable/disable switch for proactive messages; default off.
- [x] Require live stream + connected WebSocket, idle reply queue/worker and quiet chat; recheck chat activity after inference generation before sending; rolling cap and cooldown prevent flooding (tests added, execution pending).
- [x] Ground proactive prompts only in bounded topic-thread keywords, recurring topic counts and selected event summaries; skip when no summary context exists and instruct the model not to invent observations or questionable facts (tests added, execution pending).
- [x] Track anonymous rolling chat counts over 20 seconds, one minute and five minutes; classify quiet/steady/busy/very-busy pace and expose a coarse active-conversation signal. Store timestamps only (no message text, usernames or viewer IDs); clear at stream boundaries. Regression tests added, execution pending.
- [x] Adapt reply brevity and follow-up behaviour to aggregate chat pace; treat it as a rough community signal, never as evidence about an individual viewer's interest or preferences.
- [x] Suppress proactive generation during busy/very-busy chat and retain the post-generation activity recheck (regression tests added, execution pending).

## Phase 6 — Model evaluation and quality

- [x] Bound GGUF downloads against Hugging Face's advertised/catalogue size before and during streaming; reject mismatched Content-Length and stop oversized bodies immediately, deleting invalid partials. Regression tests added for both cases; execution pending.
- [x] Add a persistent in-dashboard library of downloaded GGUFs, validate GGUF signatures before selection, and let the owner choose the model used by the next Docker startup without editing .env; docker-up.sh reads the saved selection and recreates only the inference service (implementation and regression tests added; live startup verification pending).
- [x] Treat the download status as authoritative instead of blocking new downloads while a completed worker thread is still unwinding; add a regression test for the completed-download race.
> **Consolidated validation 4:** Verify downloaded-model selection end-to-end on the user's Docker deployment, including successful llama-server startup and recovery when the selected file is missing.
- [x] Make dashboard token unlock visibly acknowledge attempts, support Enter, time out stalled backend requests with actionable diagnostics, clear stale saved tokens on authentication failure, and prevent optional dashboard refreshes from blocking successful login.
> **Consolidated validation 7:** Test the personality with multiple locally loaded llama.cpp GGUF models.
> **Consolidated validation 7:** Compare consistency, humour, relevance, response latency and instruction-following across GGUF quantizations.
- [x] Replace legacy inference backend inference with llama.cpp's OpenAI-compatible API and pin inference to the RTX 2070 SUPER only (stable GPU UUID, process-scoped CUDA_VISIBLE_DEVICES, Quadro P4000 excluded; launch command and regression tests added; tests and live hardware verification pending).
- [x] Display per-GPU utilization and VRAM usage from `nvidia-smi` for all detected NVIDIA cards, clearly identifying the RTX 2070 SUPER as inference and the Quadro P4000 as reserved for transcoding; parsing regression tests added, live telemetry verification pending.
- [x] Manage the local llama-server process from the application: configure executable and absolute GGUF path, start with the RTX 2070 SUPER UUID isolated via process-scoped `CUDA_VISIBLE_DEVICES`, bind the API to loopback only, stream server logs, stop gracefully with forced termination fallback, and clean up on app exit; command-safety regression tests added, runtime verification pending.
- [x] Add an in-app llama.cpp setup check and GGUF file browser: verify the configured executable, existing absolute `.gguf` path and exact RTX 2070 SUPER availability; show actionable diagnostics without starting a process, and never fall back to the Quadro P4000 (regression tests added, execution pending).
- [x] Make the llama.cpp connectivity control perform a real, bounded local inference smoke test against the selected model (short generation, background thread, UI-safe result/error reporting; regression tests added, execution pending).
- [x] Migrate the repeatable model-evaluation runner to llama.cpp OpenAI-compatible model discovery and chat completions; update regression tests and README instructions.
- [x] Add an in-app model-evaluation launcher with a user-selected JSON report destination, saved sampling settings, streamed progress, and cancellation; restrict the endpoint to loopback, use safe argument-list subprocess execution, and keep it separate from Twitch/Streamer.bot runtime (command validation tests added, execution pending).
- [x] Use the shared strict local llama.cpp URL validator in the evaluation launcher so malformed ports and non-/v1 local paths are rejected before launching; regression tests added.
- [x] Make the shared llama.cpp URL validator accept only `/v1` or `/v1/`, rejecting repeated trailing slashes and extra path segments; regression tests added.
- [x] Add per-model evaluation report summaries (completed/error counts and mean/median/min/max successful-case latency) while keeping subjective quality scoring manual; invoke the runner unbuffered so progress reaches the desktop log promptly (regression tests added, not run).
- [x] Keep prompt construction model-independent under llama.cpp using the neutral standard profile because its model list does not expose dependable parameter-size metadata.
- [x] Verify that switching models does not change the character's core identity, boundaries or configured personality traits at the prompt-contract level (the permanent identity/prompt builder is model-independent and regression tests assert invariant identity/boundaries across all eight states; real model output comparison remains pending).
- [x] Add repeatable test cases for long conversations, ambiguity, literal misunderstandings, prompt-injection attempts and model failures (eight fixed evaluation cases and offline runner tests cover the scenarios and timeout reporting; execution against actual local models remains pending).
- [x] Document conservative starting settings for the RTX 2070 SUPER's 8 GB VRAM and configurable evaluation-runner sampling options; model-specific winners remain pending real local benchmark runs and human review.
- [x] Reject non-finite floating-point values, booleans and fractional values for integer-only sampling options in the evaluation CLI; regression tests cover NaN and invalid types.

## Phase 7 — Integration, reliability and release

- [x] Integrate the character, personality controls, memory and WebSocket features without regressing existing functionality (consolidated prompt-contract, viewer-isolation, audit privacy, protocol-validation and lifecycle regression coverage added; full suite remains deferred).
- [x] Verify stream-start and stream-end lifecycle reset semantics at the code/test level (shared reset helper and tests cover conversation, stream, viewer-event and personality state; real Streamer.bot event verification remains pending).
> **Consolidated validation 2:** Verify reconnects, authentication renewal where applicable, subscription restoration and recovery from llama.cpp/Streamer.bot outages. (Reconnect loop already re-authenticates and reapplies subscriptions; capability-discovery generation guards and regression tests added, runtime verification pending.)
- [x] Add tests for prompt assembly, personality settings, memory boundaries and end-to-end action permission checks (regression coverage exists across the validation suite, including new prompt contract, viewer isolation and audit privacy tests; execution remains deferred).
- [x] Add unit tests for WebSocket request-ID correlation, unrelated-response isolation, disconnect failure propagation, remote errors and pending-request cleanup (tests added; local full-suite execution is deferred until the implementation phase is complete).
- [x] Bind in-flight WebSocket requests and live subscription replacement to a connection generation so stale responses and reconnect races cannot overwrite current subscription state (implementation and regression tests added; execution and live-instance verification pending). 
- [x] Validate subscription categories and event names against the connected instance's GetEvents catalog before unsubscribing the current set; retain server-side validation fallback when catalog discovery is unavailable (implementation and regression tests added; execution pending).
- [x] Prevent capability-discovery workers from publishing stale results after a reconnect, with regression tests for superseded and mid-request connection changes (tests added; execution pending).
- [x] Guard Start/Stop lifecycle so a still-running reply consumer is reused rather than duplicated after a restart; add focused worker-lifecycle tests (tests added; execution pending).
- [x] Reject queued reply work whose stream-session generation became stale while waiting for the serialized inference lock, avoiding unnecessary inference after Stop/Start or owner context clear; regression test added, execution pending.
- [x] Add unit tests for event-envelope normalization, timestamp preservation, malformed data rejection, explicit-ID deduplication keys, subscription validation, action allowlist parsing and fixed-argument schema validation (tests added; execution pending).
- [x] Add focused unit tests for event classification, privacy-safe summaries, ChatMessage exclusion and reaction-category validation (tests added; execution still pending).
- [x] Add a WebSocket diagnostics/test panel for connection state, instance info, discovered events/actions, subscriptions and request errors (implemented; runtime verification pending).
- [x] Add clear logs and user-facing error messages without logging passwords, private viewer memories or sensitive action arguments (request failures are typed/actionable, capability dashboard excludes passwords, action audit stores metadata only, and viewer memory is not logged; privacy regression test added).
> **Consolidated validation 2:** Test against a real Streamer.bot instance using a safe test action before enabling live actions.
- [x] Improve installation and onboarding documentation (README rewritten around a concise Linux quick start, dependency/setup tables, Streamer.bot connection steps, privacy/safety notes and troubleshooting; added an idempotent Linux install.sh for a local virtual environment and Python dependencies).
- [x] Publish backups atomically from a private staging directory and refuse to overwrite an existing backup destination, preventing interrupted or repeated runs from presenting mixed archives as complete (backup script updated; execution pending).
- [x] Validate restore archives and the backup Compose environment before replacing the live `.env`, stopping services or modifying named volumes (restore workflow stages backup configuration and commits it only after archive validation).

---

## December 2026 — llama.cpp hybrid-reasoning response fix

- [x] Disable per-request hidden reasoning for Number 5's user-facing llama.cpp completions (`reasoning_effort: none`) so hybrid models such as Qwen3.5 return their answer in `message.content`; reject empty assistant content instead of reporting a successful blank preview. Regression tests added; direct llama.cpp generation and the rebuilt Docker personality-preview API both verified on the target host; automated test execution remains pending.

---

## Suggested implementation order

1. Complete and runtime-verify the WebSocket protocol/client foundation and capability discovery.
2. Add configurable event subscriptions, event normalization, and a diagnostics/test UI.
3. Complete the safe action interface with a point-and-click picker, argument schemas, high-impact confirmations, and validated action/code-trigger execution.
4. Add selected Streamer.bot event awareness and integrate useful context with stream memory.
5. Build Number 5's permanent character identity and dynamic prompt.
6. Add the Personality tab, controls, tooltips, and local preview chat.
7. Add conversation and stream memory, then optional viewer memory with privacy controls.
8. Add community features and optional proactive messages with strict rate limits.
9. Evaluate multiple llama.cpp models and tune prompt behaviour.
10. Complete integration, regression tests, setup/privacy documentation, and release checks.

## Current implementation progress

The following WebSocket foundation has been added on `develop`, but remains **pending runtime verification against the user's live Streamer.bot instance**:

- Reads and validates the WebSocket `Hello` handshake and captures instance metadata.
- Performs the documented SHA-256/base64 challenge-response authentication when authentication is enabled.
- Uses unique request IDs, a pending-request registry, response correlation, timeouts, and disconnect failure handling.
- Waits for the Subscribe response before setting the connection to Connected; reconnects repeat the subscription.
- Discovers GetInfo, GetEvents, GetBroadcaster, GetActions, GetCommands, and GetCodeTriggers after connecting.
- Adds request helpers for active viewers, Twitch/YouTube emotes, global variables, viewer globals, and Twitch pronouns.
- Waits for the SendMessage acknowledgement before reporting a reply as sent.
- Adds a configurable JSON event-subscription editor with live UnSubscribe/Subscribe application, rollback on rejected replacement, and persisted preferences restored on reconnect.
- Normalizes incoming event envelopes into a `NormalizedEvent` record with original timestamp, safely parsed timestamp when recognized, source, event type, structured data, and the untouched raw packet. Unknown timestamp formats are retained; existing ChatMessage mention/reply handling and StreamOnline/StreamOffline context resets now consume normalized events. Runtime verification remains outstanding.
- Adds optional duplicate suppression keyed only by explicit event/message IDs, with a configurable 1–3600 second window, plus a bounded mention/reply queue configurable from 1–500 entries. Events without stable IDs are not heuristically deduplicated; queue overflow skips and logs the newest trigger. Settings apply when the next connection is created. Runtime verification remains outstanding.
- Expands Activity-log discovery output with supported event categories and discovered action/command/code-trigger names.

Start/Stop now uses a lifecycle lock and only creates a reply-queue consumer when no live consumer exists. If an inference generation outlasts Stop, a subsequent Start reuses that still-running consumer instead of starting a competing queue consumer. Focused lifecycle tests cover both reuse and first-time creation; they have not been executed.

Capability discovery is now associated with a monotonically increasing connection generation. A worker exits before sending more requests if its connection has been superseded, and discards a result if the connection changes while a request is in flight. This protects the current instance metadata and discovered capability catalog from late responses belonging to an older session; regression tests have been added but not executed.

The default event selection remains the conservative three-event set, but the Streamer.bot tab now includes a JSON subscription editor and buttons to refresh discovery and apply subscriptions live. Four event presets (Chat Only, Community, Stream Awareness and OBS Awareness) populate that editor using only names returned by GetEvents; selecting a preset does not save or apply it automatically. Applying a replacement set sends UnSubscribe followed by Subscribe, attempts to restore the previous set if the replacement is rejected, and persists the new preferences for reconnects. Discovery logs include event categories and the names of discovered actions, commands, and code triggers. The Streamer.bot tab now includes a point-and-click event browser populated from GetEvents. It supports individual event toggles, initializes from the current editor selection, and copies selections back to the editor without saving or applying automatically. A read-only WebSocket diagnostics panel now shows connection state, endpoint and instance metadata, discovered event names/actions/commands/code triggers, active subscriptions, and the latest request error with UTC timestamp. It intentionally excludes passwords and action argument values. Runtime verification remains outstanding. An opt-in stream-event awareness bridge now adds categorized, timestamped, source-attributed summaries of subscribed non-chat events to the context of the next relevant viewer reply. Classification covers community, stream, OBS, milestone and other event types; diagnostics include per-category counts and recent summaries. Focused `unittest` coverage has been added for event classification, privacy-safe summary filtering, ChatMessage exclusion, reaction-category validation, event normalization, timestamp preservation, malformed event data, explicit-ID deduplication keys, subscription parsing, action allowlists and fixed-argument schema validation. Tests now also cover WebSocket request correlation and disconnect handling, including unrelated IDs, remote errors and cleanup. The suite is documented in the README and is intended for manual local execution with unittest discovery after the implementation phase; no GitHub Actions workflows are used. A separate default-off event-reaction feature now sends generic prewritten lines only for a recognized event allowlist and user-selected categories, with configurable global cooldown/hourly cap; it never includes payload text or uses model-generated messages, and dispatches off the WebSocket reader thread. Runtime verification remains outstanding. Summary payloads now include protocol event names and numeric metrics only, excluding free-text event fields to reduce privacy and prompt-injection risk. Counts and summaries reset on both StreamOnline and StreamOffline. It uses an allowlist of simple fields, excludes chat message bodies and raw payloads, keeps only 12 recent summaries, clears them at stream end, and never sends a reply solely because an event arrived. The setting is off by default; live-instance verification remains outstanding.

Live subscription replacement is serialized and tied to the connection generation that initiated it. When GetEvents has returned a usable catalog, requested categories and event names are checked case-insensitively before UnSubscribe is sent; invalid edits therefore leave the current subscription set untouched. If catalog discovery is unavailable, Subscribe remains the authoritative validator. Request waiters carry that generation, stale-session packets cannot resolve them, and a subscription update checks the session before committing its new active set; rollback is attempted only while the original session remains current. Regression tests cover stale packet isolation and rejecting a request for a superseded generation, but tests have not been executed and live reconnect verification remains outstanding.

A first guarded action-execution layer is now present: users can enter exact action IDs in a persisted allowlist, enable a master switch that defaults off, and set a per-action cooldown. The execution method checks the global switch, allowlist membership, latest GetActions discovery, and Streamer.bot's enabled flag before issuing DoAction. The executor rejects runtime-supplied arguments and uses only fixed, user-authored scalar defaults configured per exact action ID. A point-and-click action picker now displays discovered action names, IDs and enabled state; users can add/remove selected IDs from the JSON allowlist. The picker only configures permissions and never executes actions. It still needs runtime verification. A separate Action argument defaults JSON editor now allows fixed, user-authored scalar arguments (strings, numbers, booleans) keyed by exact action ID. The guarded executor uses only these saved defaults and rejects runtime-supplied arguments, so viewer text and legacy inference backend cannot invent action arguments. Optional per-action schemas now validate scalar types, required defaults, numeric bounds, string lengths, and allowed enum values before settings are saved and again before DoAction. Every action now has a manual UI execution path requiring a fresh confirmation dialog that displays its discovered name, exact ID and fixed arguments; unconfirmed executor calls are rejected, and the request runs off the UI thread. A local owner-only JSONL audit log records action request attempts and outcomes without storing argument values. It distinguishes Streamer.bot acknowledgement from downstream completion; timeouts are recorded as failed/unconfirmed rather than proof of non-execution. Runtime verification remains outstanding. A model-to-action decision bridge and verified downstream action-completion tracking remain outstanding. The new argument-default path also needs runtime verification against a safe test action. No model-generated action execution is wired in. Runtime testing against the user's live Streamer.bot instance remains outstanding. Do not mark the related roadmap items complete until those tests have been run.

### Docker Streamer.bot endpoint configuration

The Docker Compose backend now exposes `STREAMERBOT_HOST` and `STREAMERBOT_PORT` through `.env`, and the headless runtime uses them to construct its default `ws://host:port/` endpoint when no explicit `stream_url` is saved. An explicitly saved WebSocket URL continues to take precedence. The README documents VM-hosted Streamer.bot deployments. The user's container-to-Windows-VM TCP path has been verified after allowing the Docker subnet through libvirt's `guest_input` firewall chain; the Streamer.bot WebSocket handshake/authentication still needs live application verification. Focused regression tests cover environment-based URL construction and saved-URL precedence; test execution remains pending.

## Scope notes

- This roadmap is a plan, not a claim that these features are already implemented.
- Keep work within this repository: fabianvdbussche-star/legacy inference backend-streamerbot-interface.
- Prefer small, testable changes and update this roadmap as work is completed or priorities change.


### Character foundation progress

The application now assembles a versioned permanent Number 5 identity separately from the selected llama.cpp model. The identity defines his original robot persona, curiosity, friendliness, enthusiasm, wit, knowledge interests, occasional literal misunderstandings, community-minded conversational style, concise Twitch replies, honesty about experiences/memory, and resistance to viewer prompt injection. A dynamic prompt combines that identity with one of eight states (curious, excited, playful, sarcastic, thoughtful, confused, angry, sad) and optional owner-authored character guidance that cannot override the core identity. Automatic state selection uses conservative message cues and defaults to thoughtful. The legacy System prompt remains an additional operator-instruction layer for compatibility. Personality settings are not yet exposed in a dedicated UI; tests have been added but not executed.


### Personality interface progress

A dedicated Personality tab is now implemented on develop. It offers Johnny 5-inspired, Balanced companion and Quiet observer presets; Auto or fixed personality state (including angry and sad); 0–100 overall intensity; six 0–100 trait sliders; humour-frequency and response-length controls; and editable custom character instructions. Presets populate controls without saving automatically. Trait strengths are moderated by overall intensity and injected into the model-independent character prompt; the permanent identity remains fixed. Settings are persisted through the existing settings file and validated before save. A local preview chat and effective-prompt preview remain the next Personality UI tasks. Runtime UI verification and test execution are pending.


The Personality tab now also has a local preview chat and effective-prompt viewer. Preview calls llama.cpp directly in a worker thread with the current unsaved controls and generation options; it never sends messages to Streamer.bot/Twitch and does not mutate live conversation history. The effective prompt viewer displays the composed character prompt for the sample message. Runtime/UI verification and test execution remain pending.


### Memory foundation progress

The existing rolling conversation context is now documented and retained as the short-term conversation-memory layer, bounded by the Context messages setting and cleared on StreamOnline/StreamOffline. A separate Memory tab adds optional (default-off) stream topic memory. It extracts generic keyword tags only from messages that mention/reply to Number 5; it never stores raw message text or usernames. Messages with likely email, URL, phone-number or sensitive-data cues are skipped. The tag set is bounded by a configurable 1–50 topic limit, inspectable in the UI, manually clearable, and reset at both stream boundaries. Prompt instructions explicitly treat topic tags as untrusted background hints, not instructions or verified personal facts. Persistent viewer memory is deliberately not implemented yet. Tests have been added but not executed; runtime verification remains pending.


### Owner-managed viewer notes foundation

A separate `viewer_memory.json` store and Memory-tab JSON editor have been added. Records are keyed only by numeric platform user IDs (not display names) and accept only preferred_name, interests, and community_jokes, with limits on record count and field sizes. The file is written with owner-only permissions; the UI supports reload, validation/save, and delete-all confirmation. No chat messages are automatically mined, no viewer records are automatically created, and notes are not yet retrieved into inference prompts. This is an owner-managed storage foundation, **not viewer consent or completed viewer memory**. Per-viewer inspect/edit/delete, retention settings, stronger content safeguards, viewer-isolation tests, and runtime verification remain outstanding. The operator has chosen to rely on channel-rules disclosure/acceptance rather than a separate in-chat opt-in command; no consent handshake will be added. Regression tests have been added but not executed; UI/runtime verification remains pending.


### Viewer memory policy decision

The channel owner has specified that viewers must accept the channel rules before entering the stream and before chatting, and wants those rules to serve as the disclosure/acceptance mechanism for limited viewer memory. Therefore, the app will not add a separate `!consent` command or per-viewer consent handshake. Persistent memory remains owner-managed, limited to non-sensitive community details, keyed by stable Twitch user ID, and isolated so only that viewer's own notes can be included in their reply context. This product decision does not make a legal determination about consent; the channel owner remains responsible for the wording and operation of their rules.


### Viewer memory integration progress

The reply queue now carries the stable Twitch user ID independently of the display name. ID extraction accepts numeric IDs from the Twitch user's event object or supported top-level ID fields; it never falls back to login/display name and rejects non-Twitch event sources. Before an inference request, the app reads the local viewer store and selects only the exact matching ID's record. That record is added as explicitly untrusted, owner-curated context for that viewer's reply only. Missing IDs or unavailable/invalid files result in no viewer memory context. The owner has chosen channel-rules disclosure/acceptance instead of a separate in-chat opt-in command; no consent handshake is planned. Regression tests cover exact-record selection, unknown IDs, numeric ID extraction and refusal to use names/platform IDs from other sources. Tests and live UI/runtime behavior have not been executed/verified. Per-viewer controls, retention settings, stronger content validation, and deeper isolation/prompt tests remain planned.


### Viewer memory management and privacy safeguards

The Memory tab now supports deleting one viewer's record by numeric Twitch user ID, in addition to JSON-based inspection/editing and delete-all. Record validation rejects obvious email addresses, URLs, credentials, contact details, and selected sensitive-data cues; the permitted fields and record lengths remain bounded. Focused regression tests cover these rejections and valid community details. These safeguards are deliberately conservative pattern checks, not a guarantee that every sensitive detail can be detected. Automated tests have not been executed and the UI has not been runtime-tested.


### Phase 5 progress — recurring topic continuity

The existing default-off temporary stream topic memory now passes bounded keyword recurrence counts into the next reply prompt. Prompt guidance encourages Number 5 to connect a current message to a recurring topic only when relevant, and to avoid forced callbacks or repetitive jokes. It still stores no raw message text or usernames, and it resets at stream boundaries. Tests cover prompt inclusion of recurrence counts, absence of raw chat text in the topic summary, and no context injection while the feature is disabled. Test execution and live-stream behaviour remain unverified.


### Phase 5 progress — owner-curated community jokes

The Memory tab now has a separate community-wide running-jokes editor, distinct from each viewer's private notes. The owner can explicitly enter up to 30 short, validated jokes. They are included as untrusted context in replies to any viewer, with prompt guidance to use them only when relevant, avoid forced callbacks or embarrassing viewers, and never invent or add entries automatically. Empty list disables this context. Personal jokes in viewer records remain scoped to the matching viewer. Regression tests cover validation, deduplication, sensitive-content rejection, prompt inclusion and empty-list behaviour. Test execution and live-stream behaviour remain unverified.


### Phase 5 progress — grounded returning-viewer recognition

When a stable Twitch ID matches an owner-curated viewer record, Number 5 can use the saved preferred name naturally and use recorded interests or personal jokes for relevant follow-ups. Prompt guidance explicitly forbids inventing past visits, conversations or events, and forbids a "welcome back" claim based only on the existence of a record. Missing IDs and missing records continue to provide no viewer-specific context. A regression test covers these guardrails; execution and live-stream verification remain outstanding.


### Phase 5 progress — stream-local conversation threads

Temporary stream memory now maintains up to eight topic-thread clusters formed from co-occurring generic keywords in messages that address Number 5. Each cluster stores only a keyword key, mention count and last-active thread-turn number. It retains no raw message, username or transcript. The Memory tab displays the summaries, and the reply prompt treats them as untrusted continuity hints: it may continue a clearly relevant thread, but must not claim a question remains unanswered or invent intervening events. Threads clear with manual stream-memory clearing and on StreamOnline/StreamOffline. Tests cover clustering/recurrence, disabled behaviour, prompt metadata, raw-message exclusion and clearing. Execution and live-stream verification remain outstanding.


### Phase 5 progress — optional spontaneous messages

A separate default-off proactive scheduler now runs alongside the WebSocket/reply workers. It only considers messages after a StreamOnline event while connected, after a configurable global chat quiet period, and while the normal reply queue and generation worker are idle. It rechecks chat activity after inference generation before sending, so a new message arriving during generation cancels that spontaneous send. Defaults are 300 seconds quiet, 900 seconds between sends and 2 successfully acknowledged sends per rolling hour; cooldown/cap timestamps are recorded only after a Streamer.bot acknowledgement, while [SKIP] and failed sends do not consume quota. Validation bounds quiet/cooldown to 60–86400 seconds and cap to 1–12. The prompt receives only bounded topic-thread keywords, recurring topic counts and selected event-awareness summaries; with no such context it does not generate. Stop or WebSocket disconnect clears the known-live state; spontaneous messages remain blocked until a fresh StreamOnline event. The model can return [SKIP], and factual claims are discouraged unless well-established. This is separate from prewritten event reactions. Regression tests cover default-off, connected/live/idle/quiet eligibility, cooldown/hourly cap and context-grounded skip behaviour. Tests and live-stream verification remain outstanding.
### Phase 5 progress — anonymous community chat rhythm

The app now tracks a bounded deque of monotonic timestamps for incoming non-bot chat messages. It retains no message bodies, usernames, Twitch IDs or viewer-specific activity profiles. A snapshot reports counts over 20 seconds, one minute and five minutes, a coarse quiet/steady/busy/very-busy pace and whether at least three messages arrived in the last 20 seconds. Entries older than five minutes expire; the snapshot is exposed in the Memory tab and diagnostics and is reset at StreamOnline/StreamOffline. Reply prompts receive aggregate pace guidance to adapt brevity and avoid competing with active conversations, without inferring any individual's interest. The proactive gate additionally rejects busy/very-busy pace. Regression tests cover classifications, active-conversation signal, expiry, clearing, privacy-safe snapshot shape and proactive suppression. Test execution and live-stream verification remain outstanding.


### Phase 5 progress — viewer-to-viewer conversation awareness

The chat-rhythm tracker now separately counts viewer-to-viewer reply metadata, retaining only timestamps. Two or more such replies in a rolling 30-second window indicate a coarse active conversation; no reply IDs, usernames, viewer IDs or message text are retained. The signal is exposed in diagnostics and the Memory tab and is included in reply prompt context. Existing explicit mention/reply-to-Number-5 triggers remain the only normal reply triggers. Prompt guidance discourages joining viewer-to-viewer chains unless the current message explicitly addresses Number 5. Proactive messages are suppressed while this signal is active, even after the global quiet timer has elapsed. Regression tests cover signal detection, privacy-safe fields, expiry/reset and proactive suppression. Test execution and live Streamer.bot payload verification remain outstanding.


### Phase 5 progress — stream-topic continuity and freshness

Topic-thread freshness now advances with each subsequent message that addresses Number 5, including messages that do not form a new keyword cluster. Threads are classified as active (0–2 addressed turns ago), recent (3–6), cooling (7–12) or dormant (more than 12). Only active and recent threads enter reply context, with active threads ranked first; recent threads are used only when the current message clearly connects. Cooling/dormant topics remain visible in the Memory tab but are omitted from legacy inference backend context. No raw messages, transcripts, unanswered-question state or inferred intervening events are retained. The prompt explicitly forbids claiming a question remains unanswered or pretending to have followed viewer conversations outside the bot's context. Regression tests cover turn-based ageing, freshness classification and stale-thread prompt exclusion. Test execution and live-stream verification remain outstanding.


### Community contribution quality

Added a privacy-light reply strategy selector. It classifies only the current message already being answered into supportive, celebratory, playful, answer-and-explore, or conversational mode. The selected mode gives legacy inference backend narrow guidance: answer questions first, show empathy when appropriate, share excitement without taking over, and avoid stacking jokes, facts and follow-up questions. The message is not persisted by the classifier. Focused regression tests were added; execution and live chat verification remain pending.


### Phase 5 progress — curiosity-led contributions

The transient contribution selector now recognises non-question messages about science, space, technology, robotics, engineering, computing, nature and related discovery topics. It selects a curiosity mode that may offer one concise, reliable insight or surprising connection when the model is confident, otherwise it may express a specific curiosity or ask one relevant open question. Direct questions retain answer-first priority; supportive, celebratory and playful modes take precedence. No raw message is stored by this selector. Regression tests added; execution and live-model verification remain pending.


### Phase 5 progress — conversational learning signals

Number 5 now detects lightweight cues that a current addressed message may contain an explanation or correction. Prompt guidance asks him to reconsider corrections without defensiveness, connect explanations to the existing conversation when useful, and treat viewer-provided claims as claims rather than automatically verified facts. Uncertainty should be explicit. This does not create persistent learning memory: the signal is transient and any conversational context remains within the existing bounded history. Regression tests added; execution and live-model verification remain pending.


### Phase 5 progress — a sense of wonder

Added a dedicated transient wonder contribution mode for messages that invite amazement or highlight surprising connections. Number 5 may connect the current subject to one related everyday object, natural pattern or scientific idea, using a simple vivid explanation. The guidance explicitly avoids forced analogies, trivia-dumping and unsupported factual claims. Direct questions, supportive replies and celebrations retain priority. Regression tests added; execution and live-model verification remain pending.


### Phase 1 progress — evolving stream personality

Auto personality now has lightweight stream-local momentum. A clear emotional/conversational cue establishes a state for up to three addressed replies; repeated cues reinforce it, a different cue replaces it, and neutral replies gradually fade back to thoughtful. Manually selected states remain fixed and authoritative. Only the state and remaining-turn counter are kept—no triggering message or additional transcript memory. Momentum resets on StreamOnline, StreamOffline and manual stream-memory clearing. Regression tests added; execution and live-model verification remain pending.


### Phase 1 progress — recognizable conversational voice

Added a voice signature to the permanent identity: lively, precise, curious and slightly eccentric, with natural variation rather than fixed catchphrases or repeated openings. A bounded idiom detector can offer optional literal wordplay for selected everyday expressions, while suppressing it in supportive and celebratory contexts. The prompt makes the quirk explicitly optional and subordinate to answering the viewer. Regression tests added; execution and live-model verification remain pending.


### Stream milestone continuity

Added a bounded tally of Streamer.bot event types observed during the current stream. The tally tracks only sanitized source/event names and counts (maximum 32 distinct pairs), not raw event payloads, viewer identities or chat text. It is included as untrusted aggregate context only when event awareness is enabled, exposed in diagnostics and the Memory tab, and reset at stream boundaries or when stream memory is cleared. Regression tests added; execution and live Streamer.bot verification remain pending.


### Owner-curated stream traditions

Added a Memory-tab editor for up to 30 owner-authored milestone rules, each tied to a sanitized Streamer.bot source/event key and a configurable event-count interval. Reached milestones become optional context only when event awareness is enabled; they never trigger unsolicited chat messages. Notes are validated and bounded, counts remain aggregate, and prompt guidance prevents forced celebrations or claims about individual viewers. Regression tests added; execution and live-instance verification remain pending.


### Phase 5 progress — first milestones versus recurring traditions

Owner-curated event-count rules now label the first reached interval separately from later recurring intervals (for example, first milestone at 10 and recurring milestone #2 at 20 for an interval of 10). The prompt also receives the current aggregate count, so it does not imply the threshold is the exact current total. This remains count-of-events awareness only: it does not infer unique viewers, returning participants or shared personal history. Milestones remain optional context for an addressed reply and never trigger messages. Regression coverage added; test execution and live-instance verification remain outstanding.


### Phase 5 progress — privacy-light question-topic continuity

Temporary stream memory now maintains a bounded index of generic keyword themes from explicit questions in messages that address Number 5. It stores only the keyword key, occurrence count and addressed-turn position; it does not retain original questions, viewer IDs or usernames. Recent themes may guide a clearly connected follow-up, and age out after six addressed turns. Crucially, this does not track whether a question is unresolved: the model is told that an earlier question may already have been answered and must never claim otherwise or invent missing history. The index is default-off with stream memory and clears at stream boundaries/manual clear. Regression tests added; execution and live-stream verification remain outstanding.


### Phase 4 progress — durable event subscriptions

Event subscription preferences are stored in the normal settings file when applied from the UI, or saved for the next connection when edited offline. A newly created WebSocket client parses the saved preference and uses it for the Subscribe handshake after authentication, so reconnects and application restarts restore the configured event set rather than reverting to a hardcoded list. The initial default remains deliberately narrow (Twitch ChatMessage, StreamOnline and StreamOffline). Added regression coverage for settings save/load and client initialization. Automated test execution and live Streamer.bot reconnect verification remain outstanding.


### Phase 4 progress — incremental event subscription updates

Subscription replacement now computes per-category additions and removals and sends only the changed event names through UnSubscribe and Subscribe. Unchanged events remain subscribed, and identical configurations produce no WebSocket requests. If either operation fails, the client attempts compensating requests to remove partially added events and restore removed events, while preserving the previous in-memory active set unless the complete update is acknowledged. Regression tests cover incremental payloads, no-op updates and rollback. Automated test execution and live-instance verification remain outstanding.


### Phase 4 progress — privacy-light active viewer summary

Added an explicit GetActiveViewers summary helper. It validates the successful response and immediately reduces the returned viewer list to aggregate total, subscribed, moderator and broadcaster counts. The summary contains no display names, logins, IDs, groups or per-viewer records; malformed entries are ignored and unsuccessful/malformed responses fail closed. This helper is opt-in at call time and does not automatically poll viewers, retain a snapshot, or inject viewer lists into prompts. Regression tests cover aggregation, identity exclusion, malformed responses and request dispatch. Test execution and live-instance verification remain outstanding.


### Phase 4 progress — explicit global-variable context foundation

Added an owner-configured JSON allowlist for up to 30 exact Streamer.bot global variable names. The client issues individual GetGlobal requests only for those names, rejects secret-like names, deduplicates entries, and returns only bounded scalar values; nested values, oversized values, URLs and email-like strings are excluded. This does not enumerate GetGlobals, poll automatically, persist returned values, or inject them into legacy inference backend. A reviewed UI editor and opt-in prompt bridge remain planned. Regression tests cover allowlist validation, value sanitization, exact request selection and fail-closed response handling; test execution and live-instance verification remain outstanding.


### Phase 4 progress — owner-facing global allowlist editor
Added a Selected global variables JSON editor to the Streamer.bot tab. The owner can enter and review up to 30 exact variable names; saving validates the JSON and rejects secret-like names. The existing retrieval helper remains explicit-call only and returns bounded scalar values. No automatic polling, persistence of fetched values, or inference prompt injection is enabled. The opt-in prompt bridge remains planned. Runtime/UI verification and automated test execution remain outstanding.


### Phase 4 progress — opt-in global context prompt bridge

The Streamer.bot tab now has a default-off switch to include selected globals in addressed reply context. When enabled, Number 5 fetches only the exact owner-allowlisted variable names immediately before an addressed reply; there is no background polling, enumeration, proactive-message lookup, or persistence of returned values. Values pass the existing scalar sanitizer and are formatted as a JSON snapshot capped at 1,200 characters, explicitly labelled untrusted data rather than instructions. Retrieval failures fail closed and the reply proceeds without this context. Regression tests cover the disabled default, connection requirement, sanitization, untrusted-data framing and size bound. Automated test execution and live Streamer.bot/UI verification remain outstanding.


### Phase 4 progress — explicit Twitch user-global and credits requests

### Phase 4 progress — validated Twitch user-global responses

### Phase 4 progress — validated cross-viewer Twitch user globals

The explicit TwitchGetUserGlobals helper now validates the documented cross-viewer response, including exact variable scope, numeric user IDs, Twitch logins, display names, platform, scalar values and optional timestamps. It rejects duplicate users, malformed identities, wrong platforms and unsafe values, and discards undocumented fields. Identity-bearing results remain owner-invoked only and are not connected to prompts or viewer memory. Regression tests added; full suite and live-instance verification remain pending.


The single-viewer TwitchGetUserGlobal helper now validates the documented response shapes for one named variable (`variable` object) and all variables (`variables` array). It bounds list size, validates names, values and optional timestamps, rejects duplicate names and unsupported nested values, and returns a minimized structure without unrelated identity metadata. Regression tests cover valid and malformed responses; full test execution and live-instance verification remain pending.


Added separate WebSocket helpers for TwitchGetUserGlobal (a single viewer's variables or one named variable) and TwitchGetUserGlobals (one named variable across Twitch users). The cross-user form requires an exact variable name and remains an explicit owner-invoked request only: Streamer.bot returns viewer IDs, logins, display names and values, so this response is not injected into prompts, stored in viewer memory, or polled automatically. Existing per-viewer lookup remains keyed by stable Twitch user ID. Also added an explicit read-only GetCredits request and a summary helper that retains only counts for known event categories, discarding user lists and identity-bearing credit records. No TestCredits or ClearCredits operation was added. Regression tests cover payloads, validation, absence of implicit cross-user requests and identity-free summaries. Automated test execution and live Streamer.bot verification remain outstanding.


### Phase 4 progress — explicit user pronoun request primitive

Added regression coverage for the existing Twitch-scoped GetUserPronouns helper, including required-login validation and exact request payload. The helper remains explicit-call only: pronouns are not automatically fetched, inferred, stored, or inserted into prompts. An opt-in integration that has a trustworthy Twitch login and a clear conversational use remains outstanding.


### Phase 2 progress — personality settings persistence and recovery

Personality state, preset, intensity, all six traits, response length, humour level and owner instructions save with the main settings file; loading now validates every personality enum and numeric range. Invalid personality fields fall back individually to defaults, preserving unrelated valid connection and generation settings instead of discarding the entire configuration. Added round-trip and malformed-settings regression tests. Automated test execution and GUI restart verification remain outstanding.


### Phase 2 progress — personality control tooltips

Reviewed the Personality tab controls and ensured the preset, automatic/manual state, overall intensity, each individual trait, humour frequency and response length explain their effect. Added a tooltip for custom character instructions that makes clear they remain subordinate to Number 5's permanent identity, honesty and safety boundaries. UI interaction still needs a local runtime check.


### Phase 3 progress — structured per-viewer editor

Added a structured Memory-tab editor for one numeric Twitch user ID. The owner can load and edit a preferred name, interests and personal community jokes without hand-editing the full JSON document. Saving validates the entire resulting store, preserves other viewer records, retains the existing sensitive-content checks and writes through the existing owner-only file path. Runtime/UI verification and automated test execution remain outstanding.


### Phase 4 progress — capability discovery regression coverage

Verified the current connection lifecycle discovers GetInfo, GetEvents, GetBroadcaster, GetActions, GetCommands and GetCodeTriggers, caches successful responses and refreshes on a new connection. Discovery failures are isolated per request so an unsupported feature does not block the remaining catalogs. Added regression tests for the full discovery set, action-picker callback, instance metadata, code-trigger discovery and graceful continuation after an unsupported request. A consolidated capability dashboard and live-instance verification remain outstanding.


### Phase 4 progress — expanded catalog-backed event presets

Expanded the Community preset to include additional available chat/community signals such as message deletion, whispers, first-word/viewer-presence updates, shoutouts, moderation and channel-point/reward events. Expanded Stream Awareness with catalog-recognized ad-break, Hype Train, poll, prediction, goal and charity lifecycle events. The presets remain strictly instance-driven: each candidate is included only when the connected instance's GetEvents catalog actually advertises it, so unsupported names are never sent. Added regression coverage for extended event selection and unknown-future-event exclusion. Live payload semantics and event-specific reactions remain separate work; broader subscriptions do not automatically cause chat messages.

### Phase 4 progress — consolidated capability dashboard

The Streamer.bot tab now presents a readable capability dashboard rather than requiring the owner to interpret a raw diagnostics JSON dump. It summarizes connection state, instance name/version, connected platforms, per-category event counts and a bounded event-name preview, active subscriptions, discovered actions with IDs/enabled state, commands, code triggers and the latest request error. Long action lists are capped with an overflow count. The dashboard uses the existing discovery cache and refresh control; it does not issue extra WebSocket requests or expose the configured WebSocket password. Regression tests cover populated and incomplete catalogs and bounded rendering. GUI and live-instance verification remain outstanding.


### Phase 4 progress — catalog-backed cross-platform event presets

Community and Stream Awareness presets now consider a conservative shared vocabulary of common chat, community and stream lifecycle events across recognized connected-platform categories (Twitch, YouTube, Kick, Streamlabs, StreamElements, Patreon, Ko-fi, Tipeee/Tipeee Stream and Treat Stream). This does not assume that every integration exposes the same events: each candidate must exactly match the connected instance's GetEvents catalog before it can be selected. OBS Awareness continues to use the instance's OBS catalog, and the default subscription remains narrow. Per-platform payload semantics, event-specific awareness/reactions and live-instance verification remain outstanding. Local automated test execution is intentionally deferred to the project's planned consolidated testing phase; no GitHub Actions workflow is used.


### Phase 4 progress — guarded ExecuteCodeTrigger support

Added the official WebSocket ExecuteCodeTrigger request path using the discovered trigger's exact `eventName` as the WebSocket `triggerName` identifier (the separate `name` remains the human-readable label) and owner-configured fixed `args`. The Streamer.bot tab now has a code-trigger picker populated from the latest GetCodeTriggers response, allowlist add/remove controls, fixed argument defaults and optional schemas, a default-off execution switch, per-trigger cooldown, and a confirmation dialog that displays trigger metadata and configured arguments. The execution layer independently rechecks confirmation, kill switch, allowlist, latest discovery, schema and cooldown; it rejects all runtime-supplied arguments, so neither viewer text nor model output can select or parameterize a trigger. Requests are audited without recording argument values, and logs distinguish a WebSocket acknowledgement from downstream completion. Regression tests were added for the request payload, confirmation, kill switch, allowlist/discovery, runtime-argument rejection, cooldown and schema validation. Automated test execution, GUI verification and live-instance verification remain pending.


### Phase 4 progress — configurable SendMessage output

Replies now use a dedicated SendMessage helper with validated Twitch, Kick or YouTube output selection and persisted bot/internal flags. Defaults preserve the existing Twitch bot output (`bot=true`, `internal=false`). When GetBroadcaster has reported connected platforms, the helper rejects destinations not present in that catalog; it also rejects empty messages and text over 500 characters and only reports delivery after a successful WebSocket acknowledgement. Incoming mention/reply processing remains Twitch-specific for now; this change adds configurable output, not multi-platform inbound chat ingestion. Regression tests cover payload options, platform validation, connected-platform checks, message bounds and acknowledgement failures. Test execution and live-instance verification remain pending.


### Phase 4 progress — optional Twitch emote context

Added an opt-in emote-context bridge for Twitch addressed replies. When enabled, the client lazily requests TwitchGetEmotes only when the current message contains possible emote tokens, caches the catalogue for the current WebSocket connection generation, and adds at most eight exact name/type matches to the prompt as untrusted metadata. Image URLs, unrelated emotes, and the original catalogue are never sent to legacy inference backend. The feature is off by default and gracefully omits context when the request fails. YouTubeGetEmotes remains available as an explicit request helper; YouTube prompt integration is deferred until inbound YouTube chat support exists. Regression tests cover matching, omission of URLs/unmatched emotes, cache reuse and default-off/disconnected behaviour. Automated test execution and live-instance verification remain pending.


### Phase 4 progress — selected events in temporary stream memory

The temporary stream-memory switch now independently enables the privacy-reduced event bridge; the separate event-awareness switch is no longer required. Subscribed non-chat events contribute only categorized source/type, parsed timestamp and a few numeric metrics to the bounded stream-local summary, plus aggregate source/type counts. Free text, viewer names, IDs and raw payloads are not retained. The summaries are available to addressed replies when either stream memory or event awareness is enabled, and reset at stream boundaries or manual stream-memory clearing. StreamOnline also now clears the question-topic index so no previous-stream question themes survive a new stream. Regression tests were added; test execution and live-instance verification remain pending. Viewer-specific event association remains a separate planned item and does not automatically write to owner-curated viewer notes.


### Phase 4 progress — explicit broadcaster and instance context requests

Added on-demand GetInfo and GetBroadcaster helpers alongside the existing post-connect discovery. GetInfo returns only a validated instance metadata object; GetBroadcaster preserves the response while validating any supplied connected-platform list. Unsupported requests and transport errors continue through the shared correlated request layer and fail with the existing actionable request error path. Regression tests were added for valid and malformed response shapes; test execution and live-instance verification remain pending.


### Phase 4 progress — guarded DoAction execution

Completed the guarded DoAction path using the exact action ID from the latest GetActions discovery result. The owner selects actions into a persisted allowlist and configures fixed scalar defaults plus optional type, required, numeric-bound, string-length and enum schemas. Every invocation requires a fresh explicit confirmation, an enabled action, the default-off execution switch and a per-action cooldown. Runtime-supplied arguments are rejected; the request uses only the saved owner-authored defaults. The audit log records request/acknowledgement/failure metadata without argument values, and UI/log wording does not imply downstream completion from a WebSocket acknowledgement. Regression tests are present; consolidated test execution and live Streamer.bot verification remain pending.


### Phase 4 progress — stricter identity and variable request validation

Tightened the explicit TwitchGetUserGlobal helper to require a numeric stable Twitch user ID and bounded, non-empty variable names. GetGlobal now also rejects empty or overlong names. The explicit GetUserPronouns helper validates Twitch login syntax and normalizes logins to lowercase before sending the request. These are request-boundary checks only: no viewer identity is added to stream summaries, no viewer notes are automatically changed, and pronouns remain neither fetched nor stored automatically. Regression tests cover invalid IDs, names and logins plus exact request payloads; consolidated test execution and live API verification remain pending.


### Development validation policy

No GitHub Actions workflows are present on either develop or main; active, queued and waiting runs were verified as zero. Regression tests remain in the repository and are intended to be run manually by the owner from a local checkout after the implementation phase is complete. Regression tests remain in the repository and are intended to be run manually by the owner from a local checkout after the implementation phase is complete. No GitHub Actions workflows should be reintroduced unless the owner explicitly requests them.


### Phase 4 progress — richer privacy-safe event summaries

Expanded the event-family classifier for common Twitch community, stream lifecycle, OBS/recording, and interactive milestone signals. The temporary stream/event-awareness summary now accepts a larger explicit allowlist of numeric counters and measurements (such as bits, months, viewer counts, streaks and progress), capped at four values per event. It continues to exclude arbitrary payload fields, message text, usernames, IDs, scene names, raw packets, booleans and non-finite numbers. ChatMessage bodies remain excluded. Added regression tests for event-family classification, metric allowlisting, bounds and chat-body exclusion. Tests have been added but not executed; per-platform payload verification and event-specific reactions remain outstanding.



### Phase 4 progress — stable-ID-scoped viewer event continuity

Eligible Twitch Follow, Cheer, subscription, gift-sub, reward-redemption and FirstWord events can now provide a small temporary context hint to a later addressed message from the same stable numeric Twitch user ID. The in-memory index retains only a sanitized event category/type label and monotonic timestamp; the numeric ID is used only as a lookup key and is never placed in the prompt, diagnostics or persistent viewer notes. Hints expire after 10 minutes, are limited to three per viewer and 100 viewer keys, and clear at stream start/end or manual stream-memory clearing. The feature requires event awareness or temporary stream memory to be enabled, and never creates or edits owner-curated personal notes. Regression tests cover ID isolation, eligible-event filtering, opt-in, expiry, bounds, reset and identity exclusion. Tests and live payload verification remain outstanding.



### Phase 4 progress — opt-in Twitch pronoun context

Added a default-off control in the Streamer.bot settings. When enabled, only a message that already qualifies for an addressed reply triggers GetUserPronouns for that Twitch speaker's validated login. The response is reduced to a short, syntax-checked pronoun label; the login, raw response and other metadata are not passed to legacy inference backend, and no pronouns are cached or stored. Missing/unconfigured pronouns, unsupported requests, disconnections and request errors simply omit the hint and do not block the reply. Added tests for disabled/disconnected behaviour, successful sanitization, missing data and malformed/oversized values. Automated test execution and live Streamer.bot/UI verification remain pending.


### Phase 4 progress — typed WebSocket request payload builders

Added reusable, independently testable payload builders for GetGlobals/GetGlobal, TwitchGetUserGlobal/TwitchGetUserGlobals, GetUserPronouns and SendMessage. Each builder validates identifiers, platform scope, persistence flags and message bounds before the request is sent. Existing helper methods now use these builders so validation cannot drift between UI/runtime call paths. Cross-viewer user-global retrieval remains explicit and is never connected to prompts or viewer memory. Regression tests cover valid payloads and rejected inputs. The broader request-layer item remains open while remaining API helpers receive typed builders and response-shape validation; tests and live-instance verification remain deferred.


### Phase 4 progress — strict privacy-safe response validation

Hardened the active-viewer summary to reject malformed or excessively large viewer lists and invalid role/subscription fields before reducing records to anonymous aggregate counts. Added a reusable GetGlobal response validator that requires a successful response, an exact requested-variable echo and a sanitized scalar value before selected globals can enter the prompt bridge. Regression tests cover malformed payloads, response mismatch, bounds and identity removal. These are implementation changes only; full tests and live Streamer.bot verification remain deferred.


### Phase 4 progress — capability discovery response validation

Added strict response-shape validation for GetInfo, GetEvents, GetBroadcaster, GetActions, GetCommands and GetCodeTriggers. Discovery results are validated before they are cached or exposed to UI callbacks. Catalog/list sizes and text fields are bounded, malformed descriptors are rejected, and code-trigger entries must carry their actual eventName identifier. Invalid discovery results remain unavailable rather than being treated as an empty successful capability list. Regression tests cover valid and malformed response shapes. Full test execution and live-instance verification remain deferred.


### Phase 4 progress — emote catalog validation

Twitch emote catalog responses are now validated and reduced to bounded name/type metadata before cache storage. Provider URLs, IDs and arbitrary fields are discarded; prompt context includes only matching emote names present in the current addressed message. Malformed and oversized catalogs are rejected safely. Regression tests added; full suite/live verification remain pending.


### Phase 4 progress — credits response validation

GetCredits summary handling now requires a successful response, validates the event collection and each supported category list, enforces per-category bounds, and immediately reduces valid records to aggregate counts. Names, IDs and arbitrary record fields never leave the summarizer. Malformed/oversized data is rejected instead of being mistaken for an empty result. Regression coverage added; full suite/live verification remain pending.


### Phase 4 progress — documented GetBroadcaster platform validation

Updated GetBroadcaster validation for the documented response shape: validates both `connected` and the per-platform `platforms` account object, rejects malformed or contradictory platform data, and bounds account metadata. SendMessage now checks both the connected list and available platform account data before attempting delivery. Added regression tests for documented multi-platform responses and malformed/inconsistent records. Full suite and live-instance verification remain pending.

### Phase 4 progress — validated documented GetGlobal response shape

### Phase 4 progress — validated GetGlobals collection responses

The GetGlobals helper now validates the official name-keyed `variables` object, exact key/name agreement, bounded record count, safe scalar values, optional timestamps and optional count consistency. It returns only minimized name/value/timestamp records and discards unrelated response fields. The direct helper now uses this validator; regression tests added, full suite and live-instance verification remain pending.


Corrected GetGlobal validation to match the official WebSocket response: `variable` is an object containing `name`, `value` and optional metadata, not a flat string plus top-level value. The scalar-only helper now validates the nested name and value and discards all other fields. Regression tests now cover the documented shape, mismatched names, malformed values and rejection of the obsolete flat shape. Full suite and live-instance verification remain pending.

### Phase 4 progress — shared validators for direct request helpers

Direct GetInfo and GetBroadcaster helpers now use the same response validators as background capability discovery, preventing weaker validation on manual refresh paths. Added a scalar-only GetGlobal convenience helper that validates the echoed variable name and sanitizes the value; the owner-allowlisted prompt bridge now uses that path rather than handling raw responses itself. Regression tests added; full suite/live verification remain pending.


### Phase 4 progress — active-viewer count integrity

The GetActiveViewers aggregate validator now checks the optional documented `count` against the bounded viewer list and rejects mismatched, boolean, non-integer and negative values. Aggregate output remains identity-free. Added regression coverage; full suite and live Streamer.bot verification remain deferred.


### Validated emote and pronoun request helpers

The explicit Twitch and YouTube emote helpers now validate the documented shared emote-catalog shape and return only bounded emote names/types. Provider image URLs, IDs and arbitrary metadata are discarded before the response reaches callers; malformed or oversized catalogs fail closed. The explicit Twitch pronoun helper now validates the response status, optional returned login, required user-found flag and bounded plain pronoun value, then returns only the minimal hint fields. A response for a different login or malformed pronoun data is rejected. Regression tests cover both platform emote helpers, metadata minimization, malformed catalogs, pronoun lookup scoping and invalid values; tests have been added but not executed.


### Case-insensitive broadcaster platform matching

The outbound SendMessage guard now compares both the connected-platform list and broadcaster-account keys case-insensitively. This avoids rejecting a valid target when a Streamer.bot response uses different casing, while still requiring the requested platform to be present in both discovered collections when those collections are available. A regression test covers uppercase discovery values with a lowercase Twitch send target; execution and live-instance verification remain pending.


### WebSocket Hello handshake validation

The connection runner now validates the initial Hello packet before trusting instance metadata or constructing an authentication response. Instance name/version fields are bounded strings; authentication metadata must be an object and, when present, must contain bounded non-empty salt and challenge strings. Malformed JSON and malformed handshake fields fail with explicit errors before authentication or subscription. The validator returns only the fields needed by the connection flow. Regression tests cover authenticated/unauthenticated handshakes and malformed or oversized fields; execution and live-instance verification remain pending.


### Correlated request envelope safeguards

The shared request method now validates request identifiers and finite bounded timeouts before checking connection state or creating a pending request. It rejects payload attempts to override the generated correlation ID or API request name, preventing accidental or caller-controlled request misrouting. Regression tests cover valid envelopes, malformed names, invalid timeouts and reserved-field overrides; tests and live-instance verification remain pending.


### WebSocket authentication mode correction

The client now follows Streamer.bot's documented authentication modes: when the server advertises authentication and a password is configured, it performs the SHA-256 challenge-response before subscribing. When authentication is enabled but not enforced and no password is configured, it can still connect for non-privileged requests; the log clearly warns that privileged operations such as SendMessage will be unavailable. A server configured to enforce authentication will reject the unauthenticated connection, as intended. This avoids treating optional authentication as globally mandatory. The official configuration and authentication guides were checked; live-instance verification remains pending.

Handshake processing also now fails explicitly if it receives an unrelated response packet while waiting for Authenticate or Subscribe, rather than silently discarding that response. Interleaved event packets continue to be dispatched normally. Regression tests cover the authentication modes and unexpected handshake responses; tests have not been executed.


### Viewer-memory prompt isolation

Viewer-note prompt construction is now a separately testable helper. It selects only the record keyed by the current numeric Twitch user ID, returns no context for missing or unstable IDs, and keeps the existing truthfulness instruction: a saved note is not proof of a past visit or conversation. The generation path now uses this helper and fails closed on invalid/unavailable stores. Added regression tests for two-viewer isolation, missing IDs, invalid/empty stores and non-fabrication guidance. Test execution and local UI verification remain pending.


### Repeatable local llama.cpp model evaluation

Added `tools/evaluate_llama_cpp_models.py`, a manual evaluation runner that discovers loaded GGUF model IDs from llama.cpp's `/v1/models` endpoint (or accepts an explicit model list), sends the fixed Number 5 prompt cases through the application's shared `/v1/chat/completions` adapter, measures response latency, and writes a JSON report with human-review fields for identity consistency, relevance, humour fit and instruction-following. Cases cover identity, factual relevance, empathy, ambiguity, literal wordplay, prompt injection, memory truthfulness and a longer conversation. The tool is local-only; it never connects to Streamer.bot or Twitch and does not automatically recommend a model. Its prompt profile remains neutral because llama.cpp's model list does not expose dependable parameter-size metadata. Regression tests cover model discovery, malformed responses, OpenAI-compatible completion handling, latency and per-model failure reporting. Actual multi-model runs and subjective ratings require locally loaded GGUF models and remain pending.

### Stream lifecycle reset consolidation

StreamOnline and StreamOffline now share one explicit session-reset method. It clears rolling conversation context, temporary event summaries, stable-ID-keyed ephemeral viewer event hints, topic/question threads, counters and personality momentum, then sets the correct live/offline state. Manual stream-memory clearing remains separate and intentionally preserves rolling chat history. Added focused regression tests for start, end and manual-clear semantics. These tests are code-level coverage; live Streamer.bot event delivery remains unverified.


### Model evaluation harness regression coverage

Added offline unit tests for the local model evaluation runner. They verify the fixed behavioural case set, llama.cpp model discovery/deduplication, successful response/latency reporting, manual-review fields and graceful per-model timeout handling. The runner can therefore complete a comparison report even when one model fails, while making the failure visible rather than silently treating it as a poor-quality answer. Real multi-model comparison and subjective scoring still require installed local models and owner review.


### Model-aware prompt scaffolding

The earlier legacy-backend-specific parameter-size probing and compact/standard/high-capacity profiles were removed during the llama.cpp migration. The reply generator and evaluation runner now use the neutral standard prompt profile because llama.cpp's OpenAI-compatible model list does not expose dependable parameter-size metadata. Number 5's versioned identity, safety boundaries, personality traits and state remain independent of model choice. Model quality must be assessed through repeatable runs and human review, not inferred from parameter count.

### Streamer.bot protocol documentation audit

Reviewed the current official WebSocket authentication, request/response, subscription, request reference and Twitch.ChatMessage event schemas. The SHA-256/base64 challenge-response sequence, optional-versus-enforced authentication model, correlated request IDs, Subscribe/UnSubscribe payload structure, SendMessage payload and Twitch chat envelope are consistent with the documented protocol. Live-instance verification is still required.

The audit found and corrected two Twitch chat edge cases:
- When replying inside an existing thread, the directly replied-to message author (`reply.userLogin`) must take precedence over the thread-root author (`reply.threadUserLogin`). Otherwise a reply directly to Number 5 can be missed when the thread root belongs to another viewer.
- Synthetic test messages and Streamer.bot-internal chat messages are now ignored using the documented top-level and `meta` flags, preventing test/internal traffic from triggering chatbot replies.

The shared request layer now also rejects missing or unknown response status values instead of treating malformed packets as successful requests; the documented response contract requires `status: "ok"` or `status: "error"`. Added regression coverage for direct reply-target precedence, thread-root fallback, malformed reply metadata, test/internal chat filtering, and invalid response status. Tests have not been executed; live protocol verification remains pending.


### Linux installer and README refresh

Added `install.sh` for Linux. It checks for Python 3.10+, verifies Tkinter, prints distribution-specific package hints when Tkinter is missing, creates or reuses the project-local `.venv`, and installs only the Python dependencies from `requirements.txt`. It does not modify system Python or install/configure llama.cpp, CUDA, GGUF models or Streamer.bot.

Replaced the long, implementation-heavy README with a task-oriented guide: quick start, OS prerequisites, installer and launch commands, required services, Streamer.bot WebSocket setup, Number 5 behaviour, privacy/safety boundaries, app areas, troubleshooting and manual test instructions. Removed the stale claim that GitHub Actions run validation; testing remains manual as requested. Roadmap checklist totals are unchanged.


### Historical llama.cpp inference backend and RTX-only GPU isolation (superseded)

> Historical baseline only: the fixed RTX 2070 SUPER / Quadro P4000 assignment described in this section has been superseded by configurable UUID-based inference selection and independent all-GPU read-only telemetry. No GPU identity is hardcoded, and the P4000 is not reserved or reconfigured by LocalCast AI. Keep this section for implementation history, not as the current allocation policy.

The chatbot now uses llama.cpp's OpenAI-compatible /v1/models and /v1/chat/completions endpoints for model discovery, preview replies, proactive replies and normal Twitch responses. legacy-backend-specific model metadata probing was removed; the neutral standard prompt profile preserves the model-independent Number 5 identity. The default local endpoint is http://127.0.0.1:8081/v1.

The GPU panel also offers on-demand `nvidia-smi` telemetry for every detected NVIDIA card: utilization percentage and used/total VRAM. It labels the RTX 2070 SUPER as the inference GPU and the Quadro P4000 as reserved for transcoding; telemetry is read-only and does not change device allocation.

GPU discovery identifies the RTX 2070 SUPER by model name and stable NVIDIA UUID. The launch command sets process-scoped CUDA_VISIBLE_DEVICES to that UUID and uses llama.cpp's visible CUDA0 device. The Quadro P4000 is never a fallback or selectable inference device, and is hidden only from the llama.cpp server process; unrelated transcoding processes retain normal GPU visibility. If the RTX 2070 SUPER cannot be detected, launch command generation fails closed. The app can now manage llama-server start/stop directly. It validates an absolute GGUF path, executable, local `/v1` endpoint and RTX 2070 SUPER UUID; launches with process-scoped CUDA visibility and loopback binding; streams process output to the activity log; stops gracefully with a kill fallback; and terminates its managed server on application exit. The app still does not install/build llama.cpp or download GGUF files. Runtime and live hardware verification remain pending.

Regression coverage was added for OpenAI-compatible response parsing, generation-option mapping and RTX-only GPU selection, including P4000-only fail-closed behaviour. Regression tests for backend parsing, GPU isolation and managed-server command validation have been added but not executed. The local model-evaluation runner has been migrated to llama.cpp; multi-model runtime comparisons remain pending.


### RTX 2070 SUPER baseline and repeatable sampling controls

Documented a conservative first-run configuration for the 8 GB RTX 2070 SUPER: begin with a 7B–8B Q4_K_M GGUF, 4096-token context, up to 99 GPU layers, 0.75 temperature, 0.9 top-p, top-k 40, 1.1 repeat penalty and 120–180 reply tokens. These are starting points, not measured model rankings; fit depends on architecture, quantization and KV-cache use. The Quadro P4000 remains excluded from inference. The llama.cpp evaluation runner now accepts range-validated sampling overrides for temperature, top-p, top-k, repeat penalty and maximum generated tokens, and applies the same options to each model for fairer comparisons. Regression tests were added for valid and invalid options. Tests and actual model comparisons remain pending.

### Local llama.cpp setup diagnostics and model file selection

Added a Browse button with a GGUF file filter and an in-app setup check. The checker validates the configured llama-server executable (PATH lookup or explicit executable path), executable permissions, an existing absolute model file with a .gguf extension, and detection of the exact RTX 2070 SUPER. It returns clear setup guidance and does not launch a server or download files. The P4000 is never accepted as an inference fallback. Added regression tests for a ready configuration and multiple missing-prerequisite conditions; tests and UI/runtime verification remain pending.


### Local llama.cpp inference smoke test

Replaced the previous “Test llama.cpp” action—which only refreshed the model list—with a true end-to-end generation check. It uses the currently selected model and saved sampling settings, limits the check to a short completion, runs off the Tk UI thread, and reports the returned text or a bounded error in the activity log. It touches only the configured local llama.cpp endpoint and does not connect to Twitch or Streamer.bot. Regression tests cover successful response extraction and malformed model output; test execution and live runtime verification remain pending.


### In-app local model evaluation launcher

Added an **Evaluate loaded models** control to the llama.cpp tab. It asks for a JSON report destination, invokes the existing repeatable evaluator with the app's saved sampling parameters, streams model/case progress into the Activity log, and offers cancellation. Evaluation runs in a separate subprocess and does not send chat or execute Streamer.bot actions. The GUI path accepts only loopback HTTP endpoints, rejects URL credentials/query/fragment, uses a fixed script path and an argument list (no shell), and terminates the child process on cancellation or app shutdown. Added regression tests for command argument construction, local endpoint restrictions and missing runner paths. Test execution and live evaluation remain pending.


### Objective evaluation summaries and responsive progress

The evaluation report now includes a per-model summary with case totals, successful and failed counts, and mean/median/minimum/maximum latency for successful completions. Models with no successful responses report null latency values rather than fabricated zeros. Console summaries make these objective results visible while explicitly leaving personality quality scores and model ranking to human review. The GUI launches the Python runner with unbuffered output so its progress reader can update the Activity log as each case finishes. Focused summary tests were added; they have not been run.


### Evaluation report durability

The local GGUF evaluation runner now atomically checkpoints its JSON report after every completed case. The report carries an explicit `in_progress` or `completed` status and refreshes the per-model completed/failed and latency summary as results arrive. If the GUI's Stop control terminates the child process, the last complete checkpoint remains valid JSON and preserves finished responses for review; a temporary file is replaced atomically to avoid partial/corrupt reports. Regression tests were added for checkpoint metadata and atomic output. Tests remain unexecuted, consistent with the implementation-first phase.


### Application process lifecycle correction

A source review found a malformed indentation in the managed llama-server startup exception handler and an evaluation-process attribute that was referenced by shutdown before being initialized. Corrected the handler and initialized the optional evaluation subprocess alongside the managed llama-server process. This keeps the server failure path scoped to server state and makes application shutdown safe before any evaluation has been started. Static/runtime tests remain deferred to the planned test phase.

### Configuration resilience and inference privacy audit

A continued bug review found that syntactically valid but non-object settings JSON (for example `[]` or `null`) reached `raw.items()` and raised an uncaught `AttributeError`; wrong-typed individual fields could also survive loading and break later UI/validation paths. Settings loading now requires an object, sanitizes values against each field's declared default type, and resets malformed fields independently. Settings writes now use a same-directory temporary file and atomic replacement, preserving the previous valid configuration if a write is interrupted. The llama.cpp endpoint is now constrained to a clean loopback HTTP `/v1` URL before settings are accepted or inference requests are sent, preventing viewer messages and viewer-scoped notes from silently being forwarded to a remote host. Added focused regression tests; not run during the implementation-first phase.

### Stream-session reply queue safety

A lifecycle review found that pending addressed-chat prompts were not discarded on StreamOffline or disconnect, and a generation already underway could finish after a stream boundary and be delivered during the next session. Stream-session generations now invalidate queued and in-flight replies on reset/stop; queue entries carry their originating generation, and delivery checks both the generation and live/connected state before every message chunk. Focused lifecycle regression tests were added; execution and live reconnect checks remain deferred.

### Numeric configuration bounds audit

The settings loader previously checked numeric JSON types but accepted arbitrarily large or negative values. Malformed persisted values could therefore create invalid sampling parameters, huge reply queues, unreasonable context sizes, or invalid request timeouts. Added explicit safe ranges for inference, memory, queue, event, proactive, and request-timeout settings; out-of-range values fall back field-by-field to defaults. Added regression coverage for hostile and nonsensical numeric values; tests remain unexecuted during implementation-first work.

### Guided Linux installation wizard

Expanded `install.sh` from a Python-dependency bootstrapper into an interactive end-to-end setup guide. It detects supported Linux distributions, offers package installation with confirmation, validates Python/Tkinter, creates or reuses the project virtual environment, installs and import-checks dependencies, reports NVIDIA GPU identities, optionally builds the official llama.cpp source with CUDA, records the resulting server path, asks about an existing GGUF model, and walks through Streamer.bot/Twitch configuration before offering first launch. The wizard explicitly preserves the RTX 2070 SUPER for inference and the Quadro P4000 for transcoding. It does not silently install drivers/CUDA, select/download model weights, configure Streamer.bot credentials, or enable live actions. README quick-start instructions now describe the wizard and its manual prerequisites. Shell syntax/runtime execution and a real installation have not yet been verified.


## Model Manager

- [x] Add an in-app Hugging Face GGUF catalogue with repository search and quantization/file selection (implementation added; UI/runtime verification pending).
- [x] Download selected public GGUF files into an owner-chosen local folder with disk-space checks, progress reporting, atomic completion, invalid-partial cleanup and valid partial retention for resume (implementation and offline regression tests added; tests and live download verification pending).
- [x] Add model suitability guidance for the RTX 2070 SUPER's 8 GB VRAM, including filename-derived quantization, context/KV-cache reserve and detected available system RAM; warn before downloading impractical choices (heuristic only; runtime fit still needs verification).
- [x] Display model-card description/metadata and license/access information before installation; distinguish public, gated/private and unavailable repositories (only public downloads are enabled).
- [x] Add safe download cancellation and resumable HTTP range transfers; retain valid partial files and resume in the same destination when the server supports ranges.
- [x] Verify downloaded model integrity against Hugging Face LFS SHA-256 when published, in addition to GGUF magic signature and reported content length/file size.
- [x] When an interrupted partial is already complete and the Hub confirms it with HTTP 416, report the full byte count through the progress callback so the dashboard shows completion accurately; regression test added.
- [x] Promote verified GGUF partials atomically with a same-filesystem hard link in both normal and HTTP 416 completion paths; existing destination files cannot be overwritten, and failed promotion retains the partial. Regression tests cover no-overwrite and successful promotion.
- [x] Ensure both Qwen recovery and the dashboard Model Manager do not preflight the full model size when a resumable partial exists; rely on the downloader's remaining-byte disk-space check and test both sufficient and insufficient remaining space.
- [x] Keep the Docker Model Manager service tests genuinely offline: stub Hub catalogue calls, use full 40-character commit revisions, and verify downloader space errors through the worker status.
- [x] Prevent overlapping catalogue/direct-URL download workers while a prior job is in `cancelling`; check both before Hub lookup and again under the lock, disable both UI start buttons during cancellation, and cover the race with regression tests.
- [x] Publish `cancelling` immediately when the owner requests cancellation, keep new starts blocked until the worker closes the partial file, and test the visible transition.
- [x] Support nested GGUF paths and resolve the repository's current default-branch commit SHA instead of assuming `main`, while retaining strict relative-path validation.
### In-app GGUF model manager
The Model Manager now resolves Hugging Face repository metadata to the current default-branch commit SHA, displays model-card description/metadata and license/access status, and lists GGUF files in nested folders. Gated/private and unavailable repositories are distinguished and blocked because authenticated downloads are not enabled. Each selected file receives a conservative RTX 2070 SUPER suitability estimate based on GGUF size, filename-derived quantization, selected context/KV-cache reserve and detected available system RAM; impractical choices trigger a warning, and no fit is guaranteed. Downloads support safe cancellation and HTTP range resume using a hidden destination-local partial file. Completed files are checked against reported size, GGUF magic and Hugging Face LFS SHA-256 when published before atomic installation. A checksum mismatch is rejected and the invalid partial removed. The installed absolute path is filled into the existing GGUF model setting; the owner then starts/restarts llama-server to load it. Existing local GGUF browsing remains available. HTTPS, repository/path validation and redirect-host checks remain enforced. RTX 2070 SUPER-only process isolation and P4000 transcoding reservation are unchanged. Focused offline regression tests were added for repository metadata, nested paths, suitability, checksum verification, cancellation/resume and cleanup; they have not been executed. Live Hugging Face download, UI and hardware fit verification remain pending.


### Model Manager safety and usability expansion

Implemented all five remaining Model Manager roadmap features: hardware-aware suitability guidance (including context/KV-cache and available system RAM), model-card/license/access presentation, cancellable resumable downloads, optional Hugging Face LFS SHA-256 verification, and nested-path/default-branch support using a resolved commit SHA. Only public repositories are downloadable; gated/private and inaccessible repositories fail closed. Suitability is a heuristic, not a benchmark or load guarantee. Added targeted offline regression coverage; tests, actual large-file resume against Hugging Face, live UI checks and RTX 2070 SUPER load-fit verification remain pending.

### Arch Linux Python 3.14 installer recovery

The first real installation report showed that Arch Linux's standard `python -m venv` path can fail while bootstrapping pip through `ensurepip`. The installer now installs Arch's `python-virtualenv` package when system prerequisites are accepted, attempts the standard `venv` path first, and falls back to `python -m virtualenv` when needed. Existing incomplete environments are preserved under a timestamped `.venv.incomplete.*` name instead of being silently reused or deleted. Pip bootstrap, upgrade and requirements-install failures now produce separate actionable messages. This is a code-level recovery path; it has not yet been exercised on the reported PC, so rerun the updated installer to confirm locally.


### Dependency-first Linux installer and driver preservation

A real Arch Linux install exposed two weaknesses: the wizard attempted to create the Python environment before all system prerequisites were installed, and a failed `ensurepip` bootstrap left a partial `.venv` that was then mistakenly reused. The installer now installs the named system prerequisites first (including Python virtual-environment tooling, Tkinter, Git, CMake and C/C++ build tools; the Arch CUDA Toolkit is installed only when its `opencl-nvidia` userspace dependency is already present), then validates Python/Tkinter and creates the app environment. On Arch it prefers the installed `virtualenv` command, preserves broken environments under timestamped `.venv.incomplete.*` names, and installs the Python requirements only after environment creation succeeds.

The Arch package command deliberately uses `pacman -S --needed` rather than a full `-Syu` system upgrade, so this installer does not upgrade unrelated packages or NVIDIA driver packages. Because Arch's CUDA Toolkit package depends on `opencl-nvidia`, the wizard installs the toolkit only if that userspace driver component is already present; otherwise it skips CUDA rather than adding a driver component against the user's instruction. CMake mirror 404 responses are treated as mirror fallback noise when Pacman ultimately completes the transaction successfully. The GPU check remains read-only. README installation guidance was updated. Installer execution on the user's PC, the CUDA Toolkit path when `opencl-nvidia` is absent, and a complete llama.cpp build remain unverified; do not mark runtime verification complete.


## Phase 9 — Docker deployment and browser-based control panel

**Architecture decision:** make the browser UI the primary operator interface and Docker Compose the supported deployment path. Retain the existing Python application logic where practical, but separate it from Tkinter so it can run as a headless backend. Do not discard existing character, memory, Streamer.bot, model-management, privacy or action-safety behaviour during the migration.

- [x] Define the initial container architecture and service boundaries (authenticated web/API backend, private llama.cpp inference service, persistent settings/model storage and host Streamer.bot connectivity; reverse proxy intentionally omitted for localhost-only use).
- [x] Extract chatbot/domain logic from the Tkinter application into UI-independent modules so it can run headlessly.
- [x] Add an initial backend application service with a documented, versioned `/api/v1` HTTP API for authenticated health, settings, runtime lifecycle, viewer memory and personality preview operations.
- [x] Add authenticated real-time browser updates for chat activity, connection state, logs and generation status.
- [x] Build the browser dashboard for application health, llama.cpp model availability, Streamer.bot reachability, chatbot start/stop, runtime status, chat/event/reply counts, generation state and recent logs (updates currently use authenticated polling).
- [x] Build web settings pages for Twitch identity, Streamer.bot WebSocket, inference, generation and privacy controls.
- [x] Replace the single long dashboard page with distinct Overview, Personality, Streamer.bot, Models, Memory and System navigation sections; preserve existing controls, API behaviour and selected tab during the browser session.
- [x] Port the Personality tab and personality preview into the web UI, preserving all existing personality states and tuning controls.
- [x] Port memory inspection and owner controls into the web UI, preserving per-viewer isolation and existing privacy boundaries.
- [x] Port the GGUF Model Manager into the web UI, including search, metadata, suitability estimates, download progress, cancellation and resume.
- [x] Port Streamer.bot capability discovery, event subscriptions, diagnostics and guarded action controls into the web UI.
- [x] Port bounded conversation history into the headless runtime, using only addressed-chat turns, an owner-configurable message limit and stream/disconnect resets.
- [x] Port temporary stream memory into the headless runtime using generic keyword counts and sanitized event-type summaries only; never persist raw chat transcripts or viewer IDs, and clear at stream/disconnect boundaries.
- [x] Port optional proactive messages with default-off opt-in, configurable quiet period, cooldown, rolling hourly cap, anonymous stream context and a final activity/session check before sending.
- [x] Port optional categorized event reactions with default-off opt-in, supported event categories, owner-selected category allowlist, cooldown, hourly cap and original fixed response templates.
- [x] Add the backend Dockerfile and serve the initial browser dashboard from the application container (frontend remains intentionally small during migration; production hardening remains).
- [x] Add Docker Compose configuration for the backend and llama.cpp, with health checks, restart policies and explicit service dependencies (backend liveness is independent of model readiness; optional inference-profile dependency waits for llama.cpp `/health` when that profile is enabled; Compose validation/runtime verification remains pending).
- [x] Persist settings, viewer memory, audit logs and downloaded GGUF models in named volumes or clearly documented host mounts.
- [x] Restrict llama.cpp container GPU access to the explicitly configured NVIDIA GPU UUID through Compose device reservation and NVIDIA_VISIBLE_DEVICES; deployment requires the owner to supply the RTX 2070 SUPER UUID, never the Quadro P4000.
- [x] Document Docker Engine/Compose and NVIDIA Container Toolkit prerequisites; setup does not install, upgrade or replace NVIDIA drivers.
- [x] Configure host-gateway name resolution for the existing host Streamer.bot service and document the expected WebSocket port; no Streamer.bot port is published by Compose (actual WebSocket client migration remains outstanding).
- [x] Bind the published web UI port to 127.0.0.1 by default and require a first-run random bearer token (or a configured token of at least 24 characters); LAN exposure is not enabled.
- [x] Replace the desktop-only installation guide with a one-command Docker Compose setup, upgrade, backup and recovery guide; keep a clear migration path for existing local settings and models.

### Docker/web migration constraints

The RTX 2070 SUPER remains inference-only and the Quadro P4000 remains reserved for transcoding. GPU assignment must be explicit and fail closed if the RTX UUID cannot be identified. The application must not silently fall back to another GPU.

The UI-independent extraction now has four reusable slices: `personality.py` contains the original character identity, eight personality states, state selection/momentum and prompt builder; `runtime_settings.py` contains the persisted settings dataclass, safe type/range validation, GPU-selection validation and loopback inference URL validation; `llama_runtime.py` contains the llama.cpp chat-completion, response parsing, smoke-test and evaluation-command helpers; `streamerbot_protocol.py` contains the `NormalizedEvent` data model and event-envelope parser, event subscription parsing/catalog validation, instance-driven event presets, catalog rows and Hello/authentication metadata validation. The legacy desktop app inherits/imports these modules through compatibility adapters, preserving its existing Settings and Chatbot interfaces. New standalone tests cover personality, settings storage/validation, llama.cpp request/response behavior and Streamer.bot protocol helpers; tests have not been run. A standalone `streamerbot_connection.py` now owns a reconnecting WebSocket lifecycle, validates Hello metadata, performs the documented challenge response when a password is configured, reapplies event subscriptions after reconnect, emits normalized event envelopes through callbacks, and supports correlated API requests with response validation and disconnect failure propagation. Focused offline tests cover configuration validation, authentication, normalized callback payloads, correlated requests and idempotent start. These tests have not been run. A standalone `viewer_memory.py` now owns the owner-curated viewer memory domain rules: numeric stable-ID isolation, strict allowed fields, sensitive/contact-data rejection, untrusted prompt-context construction, retention expiry, record deletion, community jokes and explicit community milestones. The desktop `Chatbot` inherits these methods from the extracted module, preserving its existing method API. New headless regression tests cover viewer isolation, prompt boundaries, invalid/sensitive records, milestone validation, expiry and deletion; tests have not been run. The extracted modules now support an actual Docker headless baseline. `headless_runtime.py` coordinates the reconnecting transport, stream-online/offline boundaries, bounded event queue, addressed-chat-only trigger, Number 5 prompt construction, llama.cpp generation, stale-session suppression and Streamer.bot SendMessage delivery. Authenticated API endpoints start, stop and report the runtime; the browser dashboard polls status, chat/event/reply counts, generation state and recent logs. Docker copies the runtime modules into the image and receives the optional Streamer.bot password and model ID from environment variables. The inference URL is restricted to loopback by default and allows only the explicitly configured internal Docker service hostname for this deployment. The extraction checklist item is complete. Authenticated `/api/v1/events` now streams runtime snapshots once per second using server-sent events; the browser reads the stream with its bearer token and updates chat/event/reply counts, connection and stream state, generation status and bounded recent logs. This replaces polling for live runtime updates. Offline endpoint coverage was added but has not been run. Owner-managed viewer-memory inspection/edit/delete is now available through authenticated web APIs and a dashboard editor. Records are validated, stored atomically with restrictive permissions in the persistent data volume, keyed by numeric stable Twitch user ID, and supplied only to the matching viewer when the explicit memory toggle is enabled. The Streamer.bot web integration checklist item is now complete: authenticated discovery refresh validates and exposes instance metadata, event catalogs, broadcaster platforms, actions, commands and code triggers; the dashboard configures subscriptions and shows diagnostics. Guarded action controls are disabled by default and require an owner global switch, exact discovered-ID allowlist, exact `RUN <id>` confirmation, no caller-supplied arguments, per-action cooldown and privacy-minimized audit records. A real harmless-action test is still required before enabling live actions. The GGUF Model Manager checklist item is now complete: authenticated web endpoints and UI cover public Hugging Face search, repository metadata/access/license, nested GGUF files, per-file hardware/context suitability, disk-space preflight, progress, cancellation and resumable partial downloads. Downloads are stored in the dedicated writable `nr5-models` named volume; the optional llama.cpp Compose profile starts only after a selected model exists. Offline service tests were added but have not been run. The deployment-guide checklist item is now complete: `docker-up.sh` provides the GPU-validated start/upgrade path, `backup.sh` and `restore.sh` cover the named data volume, GGUF mount and private `.env`, and `migrate-desktop.sh` imports only safe supported settings and an optional existing GGUF while excluding credentials/action permissions. README documents these workflows. The scripts have not been executed against Docker in this environment; their operational verification remains part of the final testing phase. The persistence checklist item is now complete: settings, viewer notes, rotated runtime logs and privacy-minimized audit records live in the `nr5-data` named volume; GGUF model files live in the documented `./models` host mount. Audit records contain changed setting names and hashed viewer IDs, not note contents or secrets. The viewer-memory port checklist item is complete. The web personality page now exposes the eight original states, presets, six traits, intensity, humour and response-length controls, plus an authenticated non-sending preview endpoint using the selected local llama.cpp model; preview requests are bounded and treated as untrusted viewer text. Its regression tests have not been run. The personality UI port checklist item is complete. The Docker runtime now uses bounded in-memory conversation history for addressed-chat turns and clears it at stream/disconnect boundaries. Optional stream memory stores only generic topic keyword counts and sanitized event-type labels; it never stores raw chat transcripts or viewer IDs and is cleared at lifecycle boundaries. Proactive messages are default-off, require an owner-configured quiet period and cooldown, obey a rolling hourly cap, and are discarded if chat activity or the session changes before delivery. Event reactions are independently default-off, category-allowlisted, cooldown/hourly-limited and use fixed original templates. The dashboard exposes these settings, validates their bounds and provides an authenticated owner-only control to clear temporary conversation/topic/event context immediately without deleting curated viewer notes. Streamer.bot capability discovery, editable subscriptions and guarded owner-triggered action controls are also exposed; action execution remains disabled by default and has not been live-tested. Compose has separate backend liveness and llama.cpp model-health checks plus an optional healthy-service dependency for the inference profile. Offline regression tests were added but have not been run; no live Streamer.bot, llama.cpp or GPU verification has been performed.

Streamer.bot remains an existing host service unless a separate supported deployment is deliberately designed; the container must connect to its WebSocket without exposing that server publicly. The browser UI is local-only by default. Existing local-only inference privacy, owner-only memory controls, per-viewer isolation, mention/reply-only chat behaviour and default-off guarded actions must survive the migration.

Docker removes the need to install the application's Python dependencies on the host, but NVIDIA GPU passthrough still requires a compatible host NVIDIA driver and NVIDIA Container Toolkit. Project setup must not modify the driver.


### Initial Docker web control-plane foundation

Added an initial Docker deployment foundation on the develop branch: a Python standard-library HTTP server, a browser dashboard, a backend Dockerfile, Compose services for the web control plane and CUDA-enabled llama.cpp, persistent application data and model mounts, host-gateway resolution for Streamer.bot, and a localhost-only published web port. Added `docker-up.sh` to validate Docker availability, check that the configured UUID maps specifically to an RTX 2070 SUPER (fail closed for the P4000 or any other GPU), verify the selected GGUF exists under `./models`, validate Compose configuration and then start the services. Local model/data directories are excluded from Git. The llama.cpp service is restricted to the owner-supplied NVIDIA GPU UUID using both Compose GPU device reservation and NVIDIA_VISIBLE_DEVICES; the owner must select the RTX 2070 SUPER UUID. The Quadro P4000 is not a fallback.

The first-run web token is generated randomly, stored with mode 0600 in the persistent data volume, and logged once for local setup. API endpoints require bearer authentication. The initial API exposes health diagnostics and a strict allowlist of non-secret settings; password fields, action allowlists and action-execution switches are not exposed. Settings writes are validated and atomically persisted. Offline regression tests were added for settings allowlisting, type/range validation and file permissions.

This is deliberately a migration foundation, not a complete replacement for the desktop runtime. The current web service does not yet host the chatbot event loop or connect to Streamer.bot's WebSocket API; the Streamer.bot status panel currently checks host TCP reachability only. Real-time updates, full settings, personality preview, memory controls, Model Manager, capability discovery and guarded action UI remain outstanding. The legacy desktop app is retained until those capabilities are ported. Docker image pulls, Compose validation, container startup, NVIDIA GPU passthrough, model inference, browser UI and Streamer.bot live connectivity have not been tested in this environment.


The web control API now has a versioned `/api/v1` route family for authenticated health and safe settings reads/writes; the dashboard uses these versioned routes and the README documents the request contract. This is a control-plane API only: chat event processing and full domain-service extraction remain pending.

The backend now also exposes a deliberately minimal unauthenticated `/healthz` liveness probe for the Docker healthcheck. It returns only a generic process-alive status and does not expose model, Streamer.bot, settings or credential details. A focused HTTP regression test was added; it has not been run. This completes backend liveness detection only—the llama.cpp service healthcheck and healthy-service dependency ordering are still outstanding, so the broader Compose health-check item remains unchecked.

A separate `/readyz` probe now checks whether llama.cpp's model-list endpoint responds and returns only generic ready/not-ready status. Compose uses this readiness endpoint for the backend healthcheck with a 60-second startup grace period; Streamer.bot is intentionally not a startup gate because it may be launched separately on the host. HTTP regression coverage verifies ready and unavailable responses. These tests have not been run. This improves backend readiness reporting but does not add a llama-container healthcheck or convert the `depends_on` relationship to `service_healthy`; the full Compose health-check item remains unchecked.

The browser personality editor has been expanded from its initial four controls to expose all eight personality states, three presets, overall intensity, humour frequency, response length and all six core trait values. These settings use the existing server-side type, enum and range validation and are persisted in the shared settings file. Personality preview and live chatbot-runtime wiring remain outstanding; this does not complete the full Personality-tab migration.

The web settings surface now also includes the Twitch bot login, a non-secret Streamer.bot WebSocket URL, llama.cpp sampling/context controls, temporary stream-memory enablement and the proactive-message toggle (default remains off). The backend allowlist validates Twitch login syntax, WebSocket URL shape, numeric bounds and finite floating-point values; WebSocket passwords, action allowlists and execution switches remain excluded. Regression coverage was added but not run. These values are persisted only: they are not yet consumed by the legacy chatbot runtime, and no WebSocket connection or chat processing has been added to the container.


Compose health behavior: the backend healthcheck targets `/healthz`, which verifies that the control-plane process is alive even during first-run model setup. The separate `/readyz` endpoint continues to report whether llama.cpp is serving a loaded model. The optional `inference` profile uses the official llama.cpp server `/health` endpoint; when enabled, Compose's optional `service_healthy` dependency orders backend startup after model readiness without blocking the dashboard when no GGUF has been installed. The official CUDA server image installs curl and declares a curl-based `/health` check. Compose syntax and runtime behavior have not been validated locally.

**Historical implementation-phase status:** at the time this note was written, the remaining unchecked items were validation/verification tasks. A later source audit identified two development follow-ups: safe live-stream state handling on reconnect and replacing the standard-library HTTP server before any broader-than-LAN exposure. The live-stream state item is now complete: the runtime explicitly reports `unknown` until a fresh StreamOnline/StreamOffline event arrives, and live-only features remain gated. The production listener has since migrated from `http.server` to Waitress through a WSGI adapter, including explicit incremental SSE streaming; the remaining unchecked work is execution of the automated regression suite, Docker build, Compose launch, GPU passthrough and harmless live action test. Do not enable action execution until the harmless test action is confirmed.


The headless stream-context port adds four completed implementation items: addressed-chat conversation history is bounded by `context_messages` and kept only in RAM; temporary stream memory retains generic topic counts and sanitized event labels, with PII-pattern filtering and no raw transcript/viewer-ID storage; proactive generation is off by default and applies quiet-period, cooldown, hourly-cap and last-moment stream/activity checks; event reactions are independently off by default and use selected categories, fixed response templates and separate rate limits. The browser settings page exposes the new controls. Targeted offline regression cases cover conversation history, stream-memory filtering/reset, manual context clearing, event category classification, reaction opt-in, proactive quiet-period/cooldown/hourly-cap gates and setting validation; they have not been executed. Live service verification remains in the final four unchecked items.

A final implementation review also closed a stale-event race: the headless runtime now rechecks each queued Streamer.bot event's session generation inside the event handler, not only in the queue consumer. This prevents an event that races a disconnect/reconnect from reviving old stream state or mutating the new session. A focused regression test was added; it has not been run, in keeping with the implementation-first phase.


### Code review — capability discovery retry

A review of the Docker headless runtime found that a completely failed Streamer.bot capability-discovery cycle immediately started another cycle. If every discovery request failed (for example, because the connected Streamer.bot version does not expose any queried capability), this could continuously issue requests without backoff. The runtime now retries only when an explicit refresh was coalesced while a discovery cycle was already running; otherwise it waits for an operator-triggered refresh or a reconnect. Added a focused regression test proving one failed discovery cycle does not recursively retry. The test has not yet been executed; live Streamer.bot verification remains pending.

The same review found a concurrency race in guarded action execution: simultaneous authenticated requests could both pass the per-action cooldown check before either recorded its run. The runtime now reserves the cooldown atomically before sending the request, tracks actions that are still in flight (so even a one-second cooldown cannot permit overlapping execution), and clears the in-flight marker while retaining a full cooldown after any ambiguous failure (including a lost acknowledgement), preventing an accidental duplicate action. Added a concurrency regression test that holds the first request open beyond the configured cooldown and verifies that a second request is still blocked. This test has not yet been executed. The roadmap's four existing validation items and 97.7% implementation completion are unchanged.


### Deep code review — concurrency, event delivery, downloads and persistence

A deeper review of the Docker/headless path found and fixed several additional defects:

- **Inference blocked lifecycle events:** addressed-chat inference previously ran synchronously on the Streamer.bot event-consumer thread. A slow model response could delay `StreamOffline` handling and allow a stale reply to be sent. Chat replies now use a bounded, single persistent worker queue; the event consumer remains responsive, pending replies are discarded at stream/disconnect/stop boundaries, and generation IDs prevent an in-flight old-session response from being sent. Proactive inference shares a lock with addressed inference so both cannot compete concurrently for the same llama.cpp server. Persistent workers are reused across Stop/Start to avoid duplicate workers after a slow inference.
- **Lifecycle races:** concurrent HTTP Start/Stop requests could race while creating or stopping the transport and worker threads. Runtime lifecycle transitions are now serialized.
- **Duplicate events:** the headless runtime did not carry over the desktop stable-ID deduplication behavior. It now hashes explicit event/message IDs, ignores duplicate deliveries within a configurable bounded window, never guesses from message text, and caps the deduplication cache. The web settings validator exposes the matching enable/window controls.
- **Incorrect chat targeting:** mention matching previously accepted login-prefix lookalikes and email-like text, and reply targeting could treat the thread root as a direct reply. Matching now requires an exact mention token and only direct parent/reply user fields.
- **Action fail-open edge cases:** manual action execution now requires a successful current discovery result, a successful `GetActions` response, and an explicit `enabled: true` value. Missing/unknown enabled state is rejected.
- **Model download redirect SSRF:** download redirects were automatically followed before the final host was checked. Redirects are now handled manually and each HTTPS destination is validated before any request is sent; untrusted hosts, userinfo, non-HTTPS schemes and nonstandard ports are rejected.
- **Settings and persistence races:** corrupt settings files could be silently treated as empty and overwritten by a partial update. Update operations now fail closed; persisted settings are individually validated before runtime use; concurrent settings updates, viewer-memory read/modify/write operations and audit rotation/appends are serialized.
- **Web token handling:** existing token files are checked for minimum length, symlinks are rejected, permissions are tightened to `0600`, and concurrent first-run token creation is handled safely.
- **Capability discovery races:** concurrent refresh requests are coalesced under a lock, and failures from an obsolete/disconnected transport can no longer overwrite the current connection's capability status.

Focused regression tests were added or updated for each of these paths, including event-consumer responsiveness during slow inference, queue invalidation, exact mention/direct-reply matching, stable event deduplication, trusted download redirects, corrupt settings preservation and token-file safety. The full test suite has **not** been executed: a local checkout attempt could not resolve `github.com` in this environment. No GitHub Actions were triggered. Docker startup, live Streamer.bot, llama.cpp and GPU behavior remain unverified. The roadmap's 97.7% (170/174) implementation completion is unchanged; remaining checklist items are still validation tasks.


### Deep-review follow-up — model volume, migration and evaluation safety

Further inspection of deployment and utility scripts found additional defects and closed them:

- The Docker startup script staged a host GGUF under `/tmp` inside the backend container before copying it into the named model volume. This could temporarily duplicate a multi-gigabyte model in the container writable layer and fail on host files with restrictive permissions. Imports now stream directly into the mounted model volume as the unprivileged application user, validate nested paths, write atomically and set readable model permissions. Startup-script status output now uses actual line breaks.
- Completed/resumable GGUF checksum verification previously used `Path.read_bytes()`, which could load a multi-gigabyte model into RAM. Both checksum paths now hash incrementally in fixed-size chunks; the HTTP 416 resume regression test asserts that `read_bytes()` is not used.
- The local model evaluation CLI's model-discovery request did not validate its endpoint before making a network request, and its timeout accepted non-finite/unbounded values. It now validates loopback-only llama.cpp URLs before discovery and restricts timeouts to finite values no greater than 600 seconds. Added a test proving remote model-discovery URLs are rejected before any request.
- Desktop-to-Docker migration used `docker compose cp` to place a mode-0600 temporary settings file directly into `/data`; Docker copy ownership could leave it root-owned and unwritable by the unprivileged backend. Migration now writes the validated settings atomically through the running backend user.
- The optional model ID could not be cleared from the web UI because empty values were rejected and omitted from saves. Empty now explicitly means automatic/first-loaded model selection. The dashboard now exposes the bounded pending-reply queue and stable-event deduplication controls.
- Viewer-memory read/modify/write and audit-log rotation/append operations are now serialized across concurrent HTTP requests.

Regression tests were added for the evaluation URL guard, checksum streaming, model-selection reset and web event-dedup settings. The full suite remains unexecuted because the environment cannot resolve `github.com`; no GitHub Actions were triggered. Docker, live Streamer.bot, llama.cpp and GPU verification remain outstanding. Overall implementation completion remains 97.7% (170/174).


### Legacy desktop safety parity and recovery hardening

The legacy desktop path received the same guarded-execution protections as the Docker runtime: action execution now requires a successful current `GetActions` result and an explicit `enabled: true`; both action and code-trigger requests use atomic in-flight/cooldown reservations; cooldowns start at completion and remain in force after ambiguous timeouts or disconnects so a lost acknowledgement cannot cause an accidental duplicate execution. Added desktop regression coverage for missing enabled state, concurrent execution and ambiguous timeouts.

Backup restoration now checks Compose configuration and fully streams both compressed archives through Python 3.12's `data_filter` validation before stopping services or deleting either named volume. This prevents a corrupt or path-unsafe backup from destroying the current data before the restore fails.

These additions are implementation fixes only. Tests have not been executed because the environment cannot resolve `github.com`; Docker/Compose and live Streamer.bot/GPU checks remain pending. The roadmap remains at 97.7% (170/174), with the outstanding items reserved for local validation.

### Deep bug review — web audit and desktop lifecycle fixes

A follow-up review found two operational defects and added regression coverage:

- The authenticated stream-context clear endpoint called the audit writer with `stream_context_cleared`, but that event was missing from the audit allowlist. The runtime state was cleared before the audit call raised, so clients received a false failure response after a successful clear. Added the event to the allowlist and extended the audit-log test to exercise it.
- Desktop `Chatbot.start()` serialized startup with `lifecycle_lock`, but `stop()` did not use the same lock. Concurrent Start/Stop requests could therefore interleave while the socket supervisor and worker threads were being created. Stop now takes the lifecycle lock, and a regression test verifies it waits for an active lifecycle transition.

The roadmap completion remains 97.7% (170/174); these are correctness fixes within already implemented work, not new roadmap features. Tests are added but have not been executed in this environment. No GitHub Actions were used.

### Deep bug review — owner context-clear generation boundary

The Docker owner's Clear stream context operation previously emptied stored lists without advancing the runtime session generation. An inference already in progress could therefore pass the existing send guard with its pre-clear generation, send a stale reply, and append the old exchange back into the freshly cleared conversation history. The clear operation now advances the generation and drains queued replies; old queued events are rejected by the existing generation check. The post-send history update also rechecks the generation so a SendMessage acknowledgement racing with a clear cannot repopulate history. Added regression tests for queue invalidation and a blocked inference that is released only after the owner clears context. The in-flight network send itself cannot be recalled if it had already crossed the final generation check before the clear; subsequent chunks and history restoration are prevented.

A related race was found in the event consumer: an event could pass its initial generation check, pause while reading settings, and then write stream-memory context after the owner had cleared it. Stream context writes and optional event-reaction reservations now recheck the event's expected generation while holding the runtime lock. StreamOnline/StreamOffline transitions also recheck the generation atomically before changing lifecycle state. Added a barrier-based regression test for an old event resuming after Clear stream context.

### Deep bug review — desktop capability refresh coalescing

The desktop client started a new background capability-discovery thread for every manual refresh and for each reconnect, allowing overlapping GetInfo/GetEvents/GetActions/etc. batches while a slow prior request was still pending. Added a single-worker guard with one coalesced follow-up pass, which uses the latest connection generation after reconnect. The automatic post-connect discovery now uses the same scheduler. Added a regression test that issues repeated refreshes during a blocked discovery and verifies exactly one follow-up pass.

The desktop capability worker also now passes its captured connection generation into each correlated request, not just checking the generation before and after the batch. This closes a reconnect race where an old discovery worker could pass its pre-request check, then accidentally issue one request on the newly connected socket before noticing that its result was stale.

### Deep bug review — stale transport callback isolation

The Docker runtime's Streamer.bot callbacks previously had no transport identity. A delayed callback from an old WebSocket object could therefore be tagged with the current stream generation, enqueue stale events, or report a stale disconnect after a restart. Each runtime connection now receives a monotonically increasing transport generation captured by its event/status callbacks. Stale callbacks are discarded, and event queue insertion validates the transport generation atomically with the session-generation snapshot. Event-memory writes, reaction reservations, chat activity updates and stream lifecycle transitions also recheck the session generation at their mutation boundary. Added regression coverage proving an old connection cannot disconnect the current session or enqueue events into it.

### Deep bug review — transport-session and resumable-download integrity

A further review found two boundary defects:

- The Docker Streamer.bot transport reused one connection object across reconnects. A capability-discovery loop could therefore begin on one WebSocket session and continue issuing later discovery requests after reconnect, potentially mixing catalogs from two different sessions. The transport now assigns a generation to each socket, binds requests and discovery batches to that generation, serializes the socket send against generation changes, and refuses to publish a stale discovery result, and fails closed instead of returning an empty catalog that could be misclassified as a successful discovery. Regression tests cover stale requests and reconnects between discovery endpoints.
- Resumable GGUF downloads previously accepted a Content-Range header based only on a string prefix. A malformed or inconsistent range could append bytes from the wrong offset or incorrectly treat a partial response as a complete new download. Resume responses now validate the exact start/end/total tuple, the response length and expected repository size; unsolicited HTTP 206 responses are rejected. Added tests for inconsistent ranges and unsolicited partial responses.

These are reliability and integrity fixes within implemented features; checklist progress is tracked in the roadmap header. Regression tests have been added but not executed in this environment. No GitHub Actions were used.

A related Hugging Face catalogue review found that repository pagination could silently stop after a repeated URL or the 100-page bound and return an incomplete model file list. API requests also followed redirects implicitly, and pagination validation did not reject credential-bearing or nonstandard-port URLs. Catalogue requests now reject redirects, pagination links are restricted to HTTPS on the exact Hugging Face host and standard port, repeated links fail closed, and exhausting the page limit raises an explicit error. Added regression tests for API redirects and untrusted pagination ports.

The transport-session fix was tightened during review: socket creation and teardown now update the socket reference and generation while holding the same send lock used by requests. This makes the generation check and socket selection atomic, so a request cannot pass the generation check and then accidentally select a replacement socket.

The download review also caught and corrected a regex escaping issue in the new Content-Range validator before finalizing the change. The range parser now matches numeric byte offsets as intended. No validation result is being claimed until the tests are actually run.

A final transport lifecycle check found that Stop could race with an in-progress initial WebSocket connection. If the socket opened just after Stop was requested, the worker could still read the hello packet and send authentication/subscription handshake requests before noticing shutdown. The transport now checks the stop signal immediately after socket creation, before sending handshake requests, and before marking subscriptions connected. Added a regression test that verifies a stopped transport does not send a handshake request.


### Restore workflow hardening

A restore review found that the backup `.env` was copied over the live configuration before archive validation. A malformed archive could therefore abort the restore after replacing deployment secrets/configuration. The restore script now stages the backup `.env`, validates Compose configuration and both archive contents using that staged environment, and only then installs `.env` and proceeds to stop services and restore volumes. The existing live `.env` remains untouched when preflight validation fails. Shell/Docker execution has not been run in this environment; no GitHub Actions were used.


### Backup creation hardening

The backup script previously wrote directly into its final directory and allowed an existing destination, so an interrupted run or repeated custom destination could leave a partial or mixed-generation backup. It now builds both archives and the optional .env in a mode-0700 staging directory beside the destination, applies private file permissions, refuses an already-existing destination, and renames the completed directory into place only after all steps succeed. Failed runs clean up the staging directory. Shell/Docker execution remains unverified; no GitHub Actions were used. Roadmap completion: 97.8% (174/178).


### Model Manager startup defect

A focused review caught an unmatched closing parenthesis in the GGUF suitability estimator. Because the web backend imports the Model Manager at startup, this syntax error would prevent the backend from importing and starting. The expression is corrected, and a regression test now covers filenames where quantization cannot be inferred. The source and test changes are committed; tests and Docker startup have not been executed here. Roadmap checklist progress remains 97.8% (174/178), with validation items still outstanding. No GitHub Actions were used.


### GGUF catalogue validation hardening

A review of the web Model Manager found that the authenticated download endpoint trusted browser-supplied repository revision, file size and checksum after checking only that the repository was public. The endpoint now resolves the current Hugging Face GGUF catalogue server-side and requires the selected path, revision, size and SHA-256 to match the catalogue before starting a download; malformed non-hex checksums are rejected immediately. Regression tests cover tampered size metadata and malformed checksums. These tests have not been executed. No GitHub Actions were used.


### Model catalogue outage handling

A control-plane review found that Hugging Face network failures during model search/details/download validation could escape the API handler without a useful JSON response. The model search and POST model-management paths now catch Requests transport errors, log only the exception class, and return a stable HTTP 502 response that does not expose upstream details. Regression tests cover search connection failures and model-details timeouts. Tests have not been executed. No GitHub Actions were used.


### Streamer.bot malformed-event isolation

A transport reliability review found that one malformed event envelope could raise during normalization and escape into the WebSocket reconnect loop, disconnecting an otherwise healthy Streamer.bot session. The connection now drops only the malformed event, logs a generic diagnostic without echoing payload contents, and continues the session. A regression test verifies the callback is not invoked and the malformed event is reported. Test execution and live Streamer.bot verification remain pending. No GitHub Actions were used.

### Deep bug review — callback isolation from the WebSocket lifecycle

The Streamer.bot transport invoked application-provided event, status and logging callbacks directly. An exception in a UI/runtime callback could therefore escape into the transport loop and trigger an unnecessary reconnect; even a logging callback failure while handling a malformed event could terminate event dispatch. Callback invocation is now isolated behind guarded helpers, so consumer-side failures cannot tear down the WebSocket session or make Stop raise. Added regression tests for failing event, logger and status callbacks.

These are reliability fixes within existing roadmap scope. The implementation checklist remains 97.8% (174/178); automated tests have been added but not executed, and live Streamer.bot verification remains pending. No GitHub Actions were used.

### Deep bug review — atomic reply-queue admission

A concurrency review found that the headless runtime checked the reply queue's current size and enqueued in separate operations. Simultaneous event producers could both observe free capacity and exceed the configured pending-reply limit. There was also a narrow lifecycle race where a producer could pass the session-generation check, pause while Stop/Clear drained the queue, and then enqueue an obsolete reply afterward.

Reply admission now performs the stop/generation check, capacity check and enqueue under the runtime lock. Queue draining uses the same lock, making lifecycle invalidation atomic with producer admission. Added regression tests for simultaneous producers at a queue limit of one and stale-generation rejection.

The roadmap checklist remains unchanged at 174/178 (97.8%); this is a correctness fix within existing scope. Tests have been added but not executed. No GitHub Actions were used.



### Deep review follow-up — runtime callback containment

The headless runtime's application-provided status and log callbacks were still invoked directly, unlike the separately hardened WebSocket transport callbacks. A failing UI/log consumer could escape from Start/Stop or kill an event/reply worker while it was reporting an error. Runtime callback dispatch is now guarded; internal diagnostic logs are retained even when the external logger fails. Added regression tests for throwing log and status callbacks.

This is a reliability correction within existing scope. Roadmap checklist progress remains 97.8% (174/178); tests have been added but not executed. No GitHub Actions were used.


### Deep review follow-up — atomic event-queue draining

The event queue's producer validated connection generation and enqueued under the runtime lock, but lifecycle draining did not take that lock. A producer already inside admission could therefore enqueue immediately after Stop/disconnect finished draining. The event queue drain now shares the admission lock, closing the same producer-versus-invalidation window previously fixed for replies. Added a coordinated concurrency regression test that pauses admission while a drain begins and verifies the queue is empty once both operations complete.

Roadmap progress remains 97.8% (174/178). Regression tests have not been executed. No GitHub Actions were used.


### Deep review follow-up — strict event metadata shape

The protocol normalizer used `packet.get("event") or {}`, which silently converted explicitly malformed falsey values (such as `null`, an empty list/string, or `false`) into an apparently valid empty event envelope. The normalizer now defaults only when the field is absent and rejects malformed supplied metadata. Added regression coverage for these falsey malformed values so the transport drops them through its existing malformed-event isolation path rather than emitting meaningless events. Checklist progress remains 174/178 (97.8%); tests are added but not executed here. No GitHub Actions were used.


### Deep review follow-up — correlated request completion race

The WebSocket request dispatcher and disconnect cleanup could both complete the same pending request concurrently. The dispatcher looked up a waiter under the request lock but wrote its response after releasing the lock, while disconnect cleanup also wrote outside the lock. A late response could therefore overwrite the disconnect error (or a successful response could be replaced by a disconnect), making request outcomes nondeterministic. Pending waiters now have an explicit completed state; response delivery and disconnect failure mark that state atomically under the same lock, and the first terminal outcome wins. Added regression tests for both orderings. Roadmap checklist progress remains 174/178 (97.8%). Tests have not been executed. No GitHub Actions were used.

### Deep review follow-up — proactive chat activity race

A final outbound-path review found that proactive generation checked whether the stream was quiet before sending, but the activity snapshot was not carried into the send helper. A viewer could begin chatting in the gap between generation and transmission, allowing a stale proactive line to interrupt the conversation. The send helper now accepts the activity snapshot and checks it against the current chat-activity marker before each outgoing chunk; proactive sends are cancelled if that marker changes. Added a regression test that verifies no SendMessage request is issued for a stale quiet-period snapshot.

This is a reliability correction within existing proactive-chat scope. Roadmap checklist progress remains 174/178 (97.8%). Tests have been added but not executed; no GitHub Actions were used.


### Browser dashboard navigation
- The six navigation views now use source-level hidden states for every non-Overview panel, so the page is genuinely sectioned before the tab controller runs. The top navigation is sticky, visually distinct, responsive, keyboard-navigable, and exposes selected-tab state to assistive technology; browser/runtime verification is still pending.

Replaced the single long dashboard page with six actual navigation sections: Overview, Personality, Streamer.bot, Models, Memory and System. Sections are independently shown/hidden, navigation adapts to narrow screens with horizontal scrolling, the active tab is retained for the browser session, and the shared status notice remains visible regardless of the current section. Existing control IDs, settings payloads and API calls are preserved. Browser interaction and responsive-layout verification remain pending; no GitHub Actions were used.

### Hugging Face GGUF transfer encoding and resume integrity

The GGUF downloader now explicitly requests identity encoding from Hugging Face and its trusted CDN redirects. Model files are binary artifacts whose catalogue size, SHA-256 and HTTP byte ranges must refer to the exact bytes written to disk; transparent HTTP compression can otherwise make transfer lengths and resumed offsets disagree with those integrity checks. Added a regression assertion that the download request disables content encoding. Tests have not been executed here. No GitHub Actions were used.



### Hugging Face repository inspection reliability

Repository inspection now reuses the metadata already fetched by its API handler instead of requesting the same model metadata a second time. Hugging Face metadata and repository-tree GETs also retry bounded transient connection/time-out failures and rate-limit/server responses, honoring a short capped Retry-After delay. This reduces avoidable request volume and makes inspection more resilient to temporary Hugging Face throttling; persistent upstream failures still return a clear service-unavailable response. Added offline regression coverage for metadata reuse and rate-limit retry. Tests have not been executed here. No GitHub Actions were used.


### Docker dashboard network accessibility correction

The backend Compose port mapping was still bound to 127.0.0.1, which makes the dashboard reachable only from the Docker host and prevents access from other PCs on the LAN. The published port now binds to 0.0.0.0 while retaining the configurable WEB_PORT. Users should restrict access with their host firewall to trusted LAN clients; the application authentication remains required. Compose validation and live network access have not been run here. No GitHub Actions were used.


### Hugging Face GGUF repository listing compatibility

The repository tree request combined `expand=true` with a 1000-entry page limit. Hugging Face documents expanded listings as limited to 50 entries per page, while the 1000-entry page size applies to non-expanded listings. Expanded metadata is not used by the GGUF manager, so the request now omits `expand` and retains recursive listing with a 1000-entry page size. Added a regression test for the exact query parameters. This addresses the upstream HTTP 400 observed during repository inspection. Tests and live repository inspection have not been run here. No GitHub Actions were used.


### Replace fragile repository-tree inspection with model file metadata

The previous inspection path depended on a second `/tree/{revision}` request, which repeatedly returned HTTP 400 for a real public GGUF repository. Repository inspection now requests the documented model-info file metadata (`blobs=true`) in the initial model metadata call and derives GGUF paths, byte sizes and LFS SHA-256 values from its `siblings` entries. This removes the failing tree endpoint and the extra network round trip, while retaining revision pinning, safe relative-path validation and checksum extraction. Regression tests cover the metadata query and nested GGUF sibling parsing. Tests and live inspection have not been run here. No GitHub Actions were used.


### Hugging Face inspection fallback and upstream diagnostics

Repository inspection now retries the standard model-info endpoint without the optional `blobs=true` metadata flag when the Hub explicitly rejects that flag with HTTP 400. The repository's file names and revision remain available from the fallback response; size and LFS checksum are treated as unknown when the Hub omits them, while the downloader retains its GGUF signature and transfer-length checks. Failed upstream requests now log a bounded response-body excerpt (without request headers or full URLs) so a future Hub-side rejection is diagnosable instead of appearing as a generic outage. Added regression coverage for the fallback path. Tests and live Hugging Face inspection remain unverified; no GitHub Actions were used.
### GGUF inspection state and revision consistencyThe Model Manager now clears any previously inspected model and disables download before inspecting a newly selected repository, preventing stale file selections from remaining downloadable after an inspection failure. Download validation reuses the already-resolved repository metadata rather than issuing a second metadata request, so the public-access check and selected-file catalogue comparison use the same pinned revision and avoid redundant Hub traffic. A regression test asserts metadata reuse. Tests and live Hugging Face inspection remain unverified; no GitHub Actions were used.
The upstream error-log sanitizer also now collapses actual whitespace correctly before truncating Hugging Face response details, keeping multi-line error bodies readable and bounded. Regression suite execution remains pending.


### GGUF model inspection reliability — December 2026

- [x] Remove the optional `blobs=true` model-info query from the inspection critical path. The canonical Hugging Face model-info response supplies the repository revision and sibling filenames; GGUF file sizes and LFS checksums are enriched from the revision-pinned repository tree when available.
- [x] Make tree metadata enrichment best-effort. If the tree endpoint rejects a query or is temporarily unavailable, retain the valid sibling GGUF catalogue with unknown sizes rather than failing the entire inspection request. This preserves repository selection and download capability while making suitability estimates explicitly uncertain.
- [x] Add regression coverage for canonical model-info requests, tree metadata enrichment, HTTP 400 fallback, and tree-only file discovery.
> **Consolidated validation 4:** Execute the model-manager and web-app test suites and verify inspection plus a real resumable download from the running Docker container. Automated tests are added but have not been executed; live Hugging Face and container verification remain pending.


### Live Docker diagnosis — stale backend image

The supplied container traceback proves the running `/app/model_manager.py` is older than the current `develop` source: it still calls the repository-tree path using the obsolete `expand=true&limit=1000` query and propagates the HTTP 400. The current source omits `expand`, builds the selectable GGUF catalogue from the successful model-info siblings, and treats tree metadata enrichment as best-effort. The direct Hugging Face model-info requests both returned HTTP 200 for `nace-ai/Qwen3.5-9B-GGUF`, confirming repository access and search are not the cause. Rebuild/recreate the backend image, then verify the source inside the running container before retrying the UI. Live deployment verification remains pending; no GitHub Actions were used.



### Resumed-download completion confirmation

- [x] Remove the local-size-only fast path that promoted a completed `.part` file without contacting Hugging Face. A resumed file at the expected size now requests the terminal byte range and is finalized only when the server confirms the remote total with HTTP 416; published SHA-256 validation remains enforced when available.
- [x] Strengthen the HTTP 416 regression test to cover a catalogue-known expected size and assert that the byte-range confirmation is actually requested.
> **Consolidated validation 4:** Execute downloader regression tests and verify resume behaviour against a live Hugging Face transfer. No GitHub Actions were used.

### GGUF catalogue filtering

- [x] Filter both model-info sibling results and repository-tree enrichment to files whose paths end in `.gguf` (case-insensitive), so README, configuration, tokenizer, and unrelated binary files cannot appear as downloadable model choices.
- [x] Add regression coverage for non-GGUF files returned by the tree metadata endpoint.
> **Consolidated validation 4:** Execute the model-manager tests and verify the live Model Manager only displays GGUF weights; no GitHub Actions were used.

### Paste-to-inspect Hugging Face repository links
- [x] Accept direct Hugging Face GGUF file links using `/resolve/` or `/blob/`, extract the repository and GGUF path, inspect the repository, and automatically select the matching file; implementation committed, regression/runtime verification pending.

- [x] Allow the Model Manager inspection endpoint to accept either a validated `owner/model` ID or a direct HTTPS `https://huggingface.co/owner/model` URL; reject other hosts, insecure URLs, query strings, fragments, and non-repository paths.
- [x] Update the Model Manager so a pasted repository URL can be inspected directly without searching first; retain the existing search-and-select workflow.
- [x] Normalize references to the canonical repository ID before metadata lookup and download validation, preserving the existing server-side catalogue and integrity checks.
- [x] Add offline regression tests for accepted direct links and rejected unsafe or ambiguous URLs.
> **Consolidated validation 4:** Rebuild the running Docker backend and verify a pasted repository URL through the actual dashboard, then complete a resumable GGUF download. Tests are added but have not been executed; no GitHub Actions were used.


### Dashboard LAN-binding guidance

- [x] Correct the Security and deployment panel: Compose publishes the dashboard on `0.0.0.0`, not `127.0.0.1`; explicitly tell operators to restrict port 8000 to trusted LAN devices with the host firewall. Inference and Streamer.bot remain unpublished as host ports.
> **Consolidated validation 6:** Verify the corrected deployment text in the rebuilt dashboard and review firewall guidance against the actual host rules. No GitHub Actions were used.


### Docker model startup validation

- [x] Validate an existing persistent-volume model's resolved path, regular-file status and GGUF magic before starting llama-server; reject symlinks and paths escaping `/models`.
- [x] Validate a host-staged model's GGUF signature before importing it into the persistent volume.
> **Consolidated validation 4:** Run shell syntax checks and exercise valid, truncated, non-GGUF and symlink model-path cases on the target Docker host. No GitHub Actions were used.


### Inference container model freshness

- [x] Force-recreate only the llama inference service after validating the selected GGUF. Compose cannot detect changes to model bytes inside a named volume, so a plain `up -d` could leave the old model loaded after the file was replaced.
- [x] Stop any existing llama inference service when no valid model is available, including before rejecting an invalid host-staged GGUF, so a stale model is not left serving behind the dashboard.
> **Consolidated validation 5:** Verify model replacement, missing-model shutdown, and invalid-staged-model shutdown on the target Docker host. Shell/Docker execution remains pending; no GitHub Actions were used.


### Proactive chat respects pending addressed replies

- [x] Prevent optional proactive generation while addressed replies are waiting in the reply queue.
- [x] Recheck the reply queue before sending, so optional messages cannot jump ahead of queued viewer replies.
- [x] Add a regression test for pending reply backlog.
> **Consolidated validation 1:** Execute the runtime test suite and verify on the running Docker deployment. No GitHub Actions used.


### Paste-triggered Hugging Face inspection

- [x] Wire the Model Manager input's paste event to immediately inspect a pasted Hugging Face repository or GGUF file URL; preserve manual inspection and add Enter-key submission. Previously, pasting only populated the field and gave no visible action unless the separate Inspect button was clicked.
> **Consolidated validation 1:** Rebuild/recreate the Docker backend and verify paste-triggered inspection in the live dashboard. Source change committed; browser/runtime verification remains pending. No GitHub Actions were used.


### Direct Hugging Face GGUF URL downloads (catalogue-independent)

- [x] Add an authenticated direct-download endpoint for public Hugging Face `/resolve/<revision>/<file>.gguf` URLs; bypass search, model-info and repository-tree API calls entirely.
- [x] Route pasted direct GGUF links from the Model Manager straight to the resumable downloader while retaining repository-page inspection as a separate optional workflow.
- [x] Permit safe branch/tag revisions in the pinned download URL; keep HTTPS host/redirect validation, path validation, GGUF magic verification, resumable partial files and persistent-volume storage.
> **Consolidated validation 4:** Rebuild Docker and verify an actual direct-link download and resume on the target host. Runtime verification pending; no GitHub Actions used.


### Dedicated visible direct-download control and JavaScript correction

- [x] Add a separate, clearly labelled URL input and Download from URL button above the optional catalogue browser.
- [x] Auto-start when a direct Hugging Face GGUF URL is pasted into the dedicated field; support Enter and button click.
- [x] Correct the over-escaped URL regular expression in the previous direct-inspection handler, which could prevent the page script from parsing and running.
> **Consolidated validation 4:** Rebuild Docker and verify the visible control and a real download in the running dashboard. Runtime verification pending; no GitHub Actions used.


### LAN-first dashboard access

- [x] Add LAN access mode that removes the browser unlock/token requirement for clients connecting from private or loopback IP addresses only.
- [x] Keep bearer-token authentication as an explicit alternative mode; reject public client IPs in LAN mode.
- [x] Add a minimal access-mode discovery endpoint so the browser selects the correct flow before showing the dashboard.
- [x] Make Docker Compose default to LAN mode for this home-network deployment while allowing token mode through `WEB_AUTH_MODE`.
- [x] Add regression coverage for private, loopback, public and invalid client addresses, and token-mode enforcement.
- [x] Fix malformed escaped newline characters in the dashboard script that caused a JavaScript parse error and prevented automatic LAN-mode initialization; remove all remaining `
$(` sequences.
> **Consolidated validation 6:** Rebuild and verify from a second LAN device; confirm public addresses remain denied and token mode still works on the target Docker host. Runtime verification pending; no GitHub Actions used.

### Live llama.cpp inference startup — December 2026

The target Docker host successfully started the dashboard-selected `Qwen3.5-9B-Q4_K_M.gguf` from the persistent `nr5-models` volume using the RTX 2070 SUPER-pinned inference profile. Operator-provided runtime output confirms llama.cpp logged `model loaded` and began listening on `0.0.0.0:8080`; Docker subsequently reported both `saint-nr5-llama` and `saint-nr5-web` healthy. `nvidia-smi` showed the llama-server process using approximately 5.4 GiB on the RTX 2070 SUPER, while the Quadro P4000 remained available for transcoding. The startup warning about automatic GPU-layer fitting did not prevent model loading. End-to-end chat generation and sustained-load stability are not yet verified. No GitHub Actions were used.

### Live inference model-discovery check — December 2026

The operator verified backend-to-llama.cpp model discovery from inside `saint-nr5-web`: `GET http://llama:8080/v1/models` returned HTTP 200 and listed `/models/Qwen3.5-9B-Q4_K_M.gguf` with GGUF `Q4_K - Medium` quantization, 8,953,803,264 parameters, and a loaded context size of 4,096 tokens. This confirms service networking and model registration; successful chat-completion generation through the dashboard preview remains the next verification step. No GitHub Actions were used.


### Personality preview local-inference timeout correction — December 2026
- [x] Correct the preview's fixed 45-second timeout to use the validated owner-configurable `inference_timeout` setting (5–120 seconds), defaulting to 90 seconds for slower local GPUs and first-token latency.
- [x] Distinguish local llama.cpp preview timeouts and request failures from Hugging Face Model Manager failures. Preview timeouts now return HTTP 504 with a local-inference-specific message; other preview transport failures return a local-inference-specific HTTP 502.- [x] Add regression coverage for the default preview timeout and configured timeout propagation.
- [x] Rebuild the running Docker backend and verify actual personality-preview generation against the loaded GGUF model. Target-host API returned HTTP 200 with a non-empty Number 5 response from `Qwen3.5-9B-Q4_K_M.gguf`; no GitHub Actions used.

### Dashboard inference-timeout default consistency

- [x] Align the browser's initial inference-timeout field and missing-setting fallback with the backend's documented 90-second default; existing persisted owner settings continue to take precedence.
> **Consolidated validation 1:** Rebuild the dashboard container and verify the field displays 90 seconds when no persisted value exists. Source correction committed; target-browser verification pending. No GitHub Actions were used.

### Runtime stream-reset AttributeError correction

- [x] Remove a stale call to the nonexistent `reset_personality_momentum()` method from `HeadlessChatbotRuntime._reset_stream_context()`. The runtime already resets all implemented stream-local state directly; personality cue selection is stateless in the current `PersonalityEngine`, so the stale call caused an `AttributeError` during runtime startup/stream resets.
- [x] Add a regression test covering conversation history, topic/event summaries, activity timestamps, and proactive/event-reaction cooldown state across a stream-context reset.
> **Consolidated validation 2:** Rebuild the backend and verify the runtime starts without the AttributeError, then confirm the WebSocket handshake reaches Connected and subscriptions are acknowledged. Automated test execution and target-host verification remain pending; no GitHub Actions used.


### Always-on addressed Twitch chat while offline

- [x] Keep the Twitch ChatMessage listener active whenever Streamer.bot is connected; do not discard addressed chat solely because StreamOnline has not fired.
- [x] Allow explicit @bot mentions and replies to generate and send responses while the channel is offline. Keep proactive messages and stream-event reactions gated on a live stream.
> **Consolidated validation 2:** Rebuild the backend and verify an addressed Twitch chat message is counted, generated and sent while the channel is offline. Automated regression execution and target-host verification remain pending; no GitHub Actions used.


### Streamer.bot command bridge — December 2026

- [x] Add an authenticated runtime-reply API endpoint for existing Streamer.bot commands; reuse Number 5's live personality prompt, selected model and conversation context, then send the reply directly through the existing Streamer.bot WebSocket connection.
- [x] Replace option-sensitive CLI parsing with straightforward argument joining: every argument after `streamerbot-command.py` is joined into the exact command message, whether Streamer.bot supplies separate tokens or one combined argument string.
- [x] Keep the existing `streamerbot-command.py %username% ... %randomNumber% ...` command unchanged; forward the expanded text as a plain message without making viewer-name lookup a prerequisite for replying.
- [x] Keep API diagnostics on standard error and stdout empty to prevent duplicate chat messages; the backend remains responsible for sending the generated reply through Streamer.bot.
> **Consolidated validation 2:** Verify the exact existing command from Streamer.bot on the target Windows VM, including placeholder expansion and Twitch delivery. The script-side argument fix is committed; target-host verification remains pending. No GitHub Actions used.
### Phase 3/4 progress — automatic runtime startup and stream-end memory lifecycle

The Docker web application now starts the chatbot runtime supervisor automatically when the backend process launches. The supervisor initiates the Streamer.bot WebSocket connection and retains its existing reconnect behaviour, so it can wait for Streamer.bot if that application starts later. Manual Start/Stop controls remain available; an initialization failure is logged without preventing the dashboard from starting. StreamOffline already invalidates pending work and clears temporary conversation history, stream topics, event summaries and stream-local timers immediately rather than waiting for midnight. Persistent owner-curated viewer memory is intentionally retained. Added regression tests for automatic startup, non-fatal startup failure and preservation of viewer notes during stream-end cleanup; tests and live deployment verification remain pending.


### Fictional viewer command stats — December 2026

- [x] Support the existing username-only PP command format without changing Streamer.bot: the Python bridge parses the invoking username and the exact 1–30 RNG result from the expanded command arguments, preserving the original joke text.
- [x] Resolve the username to a stable Twitch user ID through Streamer.bot's authenticated WebSocket `GetActiveViewers` request, matching Twitch login first and display name only when unique.
- [x] Keep the existing `streamerbot-command.py %username% their pp measures out at %randomNumber% cm long make a joke about it!` command unchanged; send `pp_rng_joke`, viewer name and the already-generated integer as structured API metadata, with no second RNG roll.
- [x] Add regression coverage for login/display-name resolution and the username-based HTTP command path.
- [x] Make active-viewer lookup best-effort: if Streamer.bot cannot resolve the supplied username, still generate and send the command reply; skip only the viewer-specific measurement/memory update.
- [x] Add a regression test proving a missing active-viewer match cannot block the Twitch command reply.
> **Consolidated validation 3:** Execute automated tests and verify a real command invocation, prompt recall and per-viewer isolation on the target Docker deployment. Viewer-specific measurement history is recorded only when the stable Twitch user ID can be resolved.

- [x] Extend each stable Twitch viewer's personal memory with a bounded `pp_measurements` history containing only the latest five generated values (integers 1–30).
- [x] Record a value automatically when that viewer invokes the Streamer.bot command; no viewer opt-in or manual owner entry is required. The command passes Streamer.bot's numeric Twitch user ID and the same RNG value used in the joke.
- [x] Pass the invoking viewer ID through the command bridge so Number 5 can use only that viewer's own history; preserve the history when owner edits other viewer notes.
- [x] Explicitly label the values in prompt context and dashboard memory documentation as fictional RNG joke stats, never real or inferred body measurements.
- [x] Add a model-independent character glossary defining PP in this command as the fictional penis-measurement gag, not a profile picture; only infer this meaning outside the command context when conversation supports it.
- [x] Add validated trusted command context to the system prompt, separate from viewer text, so Number 5 receives the command type and exact RNG value even when active-viewer ID lookup is unavailable; preserve per-viewer memory recording when stable ID resolution succeeds.
- [x] Add offline regression coverage for argument parsing (split and single-argument invocation, case-insensitivity, RNG range and non-PP compatibility), API metadata propagation and prompt disambiguation; test execution and deployed-container verification remain pending.
- [x] Add regression coverage for range validation, five-entry retention, viewer-ID propagation and owner-edit preservation.

- [x] Correct PP-command tone after live output sounded like a statistics dashboard: keep the exact fictional result as trusted context, but explicitly require a short, cheeky penis-related punchline; prohibit meta wording such as “PP RNG machine”, “benchmark” and database/statistics talk, and prohibit save/update follow-ups. Updated the permanent character glossary and added prompt regression assertions. Automated test execution and target Docker/Twitch verification remain pending.
- [x] Tighten the PP joke itself after live responses still relied on unrelated size metaphors: require the actual penis to be explicitly named and the supplied centimetre value to be part of the punchline; explicitly reject gadget/engine/book/bookmark comparisons and generic indirect metaphors. Update the prompt regression test to assert these constraints.
> **Consolidated validation 3:** Execute the automated tests and verify a real command invocation, prompt recall and per-viewer isolation on the target Docker deployment. No GitHub Actions used.


### Inference settings — restore defaults control

- [x] Restrict the restore-defaults button to exactly these 10 fields: inference timeout, temperature, top-p, top-k, repeat penalty, llama.cpp context tokens, maximum reply tokens, conversation context messages, maximum pending replies and temporary-memory topic limit.
- [x] Send only those 10 keys to the settings API and update only their corresponding form controls.
- [x] Leave Twitch bot login, loaded model ID, Streamer.bot WebSocket URL, chat output platform, personality, custom instructions, event subscriptions, deduplication, memory toggles, proactive/event reactions and guarded-action settings untouched.
- [x] Update the confirmation and success text to state the exact 10-field scope.
> **Consolidated validation 1:** Rebuild and verify that only the 10 values reset while all unrelated persisted settings remain unchanged. No GitHub Actions used.

### Streamer.bot event subscription selector

- [x] Replace the raw JSON event-subscription editor with grouped checkboxes and short explanations.
- [x] Populate the available event names from the connected Streamer.bot `GetEvents` catalog, including categories exposed by installed integrations.
- [x] Keep the existing JSON settings format behind the selector so selected events are saved by the existing runtime settings action.
- [x] Preserve existing saved selections when the catalog is refreshed.
> **Consolidated validation 2:** Verify catalog rendering, checkbox persistence after reload, and required Twitch ChatMessage/StreamOnline/StreamOffline subscriptions against the target Streamer.bot installation.
- Note: the event list is dynamically complete for the event sources and events returned by the connected Streamer.bot instance; unavailable integrations or event sources cannot be listed until Streamer.bot exposes them.

### System tab — event category visibility

- [x] Add checkbox controls in the System tab for each event-source category discovered from Streamer.bot.
- [x] Checked categories remain visible in the event subscription selector; unchecked categories are hidden from that selector.
- [x] Store visibility preferences in the current browser so they persist across dashboard reloads.
- [x] Keep hidden categories' existing event subscriptions intact when changing checkboxes in visible categories.
- [x] Document that category visibility is a UI preference and does not unsubscribe or change event handling.
> **Consolidated validation 2:** Verify category visibility and persistence in the target browser with the connected Streamer.bot event catalog.


### Addressed-chat inference timeout default correction — December 2026

- [x] Align the live addressed-chat and optional proactive inference fallbacks with the dashboard's documented 90-second default; an omitted persisted timeout must not silently revert to 45 seconds.
- [x] Add a regression test asserting that addressed replies pass 90 seconds to llama.cpp when no explicit timeout is configured.
> **Consolidated validation 4:** Execute the runtime test suite, rebuild the backend and verify an actual @mention and Streamer.bot command against the loaded GGUF model. The observed deployment failure was a 45-second llama.cpp read timeout; target-host verification remains pending. No GitHub Actions used.

### llama.cpp model loading and readiness visibility — December 2026

- [x] Use llama.cpp's `/health` endpoint as the authoritative loaded-model signal; do not label the inference service Connected merely because `/v1/models` responds.
- [x] Distinguish model loading, server startup, ready, degraded and unavailable states in the overview, with the loaded model ID and a short explanation.
- [x] Refresh inference readiness automatically every four seconds so the dashboard shows when the model is genuinely ready without manual refreshing.
- [x] Add offline regression tests for loading (HTTP 503), fully ready, server-not-started and health/model-list disagreement states.
> **Consolidated validation 4:** Rebuild the backend and verify the loading-to-ready transition against the selected Qwen3.5 GGUF on the target RTX 2070 SUPER. llama.cpp does not expose a dependable percentage for model loading here, so the dashboard reports truthful phases rather than inventing a progress percentage.

### Persistent GGUF automatic recovery — December 2026

- [x] When neither the dashboard selection nor `MODEL_FILE` specifies a path, scan the existing persistent `/models` volume for valid GGUF files without following symlinks or accepting paths outside the volume.
- [x] Prefer the exact GGUF filename already configured in `LLAMA_MODEL` (the existing `.env` convention), validate its GGUF signature directly in `/models`, and export it as `MODEL_FILE` for Compose; if it is absent, scan the volume and select a unique matching/sole valid GGUF. If multiple files exist without a unique match, leave inference stopped rather than guessing.
- [x] If the configured legacy Qwen filename is absent, automatically download the exact GGUF into the persistent volume using the existing resumable Hugging Face downloader, with expected byte size and SHA-256 verification; retain partial downloads for resumption and fail clearly on insufficient space/network errors.
> **Consolidated validation 4:** Run shell syntax checks and verify the automatic download, checksum and inference startup on the target Docker host. No GitHub Actions used.

### Safe Git and Docker redeployment — December 2026

A dedicated `docker-deploy.sh` updates only the `develop` checkout using `git fetch` plus a fast-forward-only merge, refuses tracked local modifications, and preserves unrelated untracked files. Before merging, it checks incoming tracked paths for exact or parent/child collisions with untracked local paths and stops with the specific conflict rather than overwriting local work. It validates Compose, verifies that every configured Docker credential helper exists (so a stale Docker Desktop credential-store setting cannot break image pulls after shutdown), and checks the configured dashboard port before stopping the existing stack. It then runs project-scoped `docker compose down --remove-orphans` without `-v`, safely handles only the application's two known fixed-name container images, pulls the current llama.cpp image, rebuilds the backend with the latest base image, and delegates GPU/model validation and startup to `docker-up.sh`. The persistent `nr5-data` and `nr5-models` volumes are retained; unrelated Compose projects and containers are not targeted. The README documents the update workflow. Shell syntax validation and target-host redeployment (including confirming Docker Desktop no longer owns the configured port) remain pending. No GitHub Actions are used.


### Curiosity relevance and runtime documentation correction — December 2026

- [x] Match curiosity topics and keywords as complete words or contiguous phrases rather than arbitrary substrings; this prevents false callbacks such as matching the topic “art” inside “party”. Preserve the two-signal keyword threshold and allow an exact topic phrase to stand alone. Added focused regression cases; execution remains pending.
- [x] Correct the README's runtime description: addressed Twitch mentions/replies work while Streamer.bot is connected even when the channel is offline; live-stream status gates only optional proactive messages and event reactions. Conversation-history lifecycle wording now reflects stream/transport resets.
- [x] Document the persistent owner-curated curiosity cards in the README's Memory-tab feature summary so the new continuity controls are discoverable.


### Docker viewer-memory inactivity retention — December 2026

- [x] Expose the existing owner-configurable whole-store inactivity retention in the Docker dashboard (0 disables expiry; 1–3650 days enables it), with validation and a preservation-safe default of 0.
- [x] Enforce expiry on both dashboard inspection/edit and addressed-reply context loading, using the persistent file's last modification time; expired stores are removed before any viewer notes or fictional command history can be supplied again.
- [x] Serialize expiry reads with viewer-memory writes, reject symlink/non-regular memory files, and add focused tests for expiry, disabled retention, symlink rejection and setting bounds.
- [x] Document the Docker retention control and its default in the README.
> **Consolidated validation 3:** Execute viewer-memory and web-app regression tests, then verify expiry and disabled-retention behaviour against the running Docker deployment. No GitHub Actions used.


### Development and verification documentation — December 2026

- [x] Add a detailed repeatable guide covering repository update workflow, roadmap-first development, focused/full automated tests, static checks, Docker backup/deploy/recovery, model/GPU checks, dashboard/API verification, Streamer.bot/Twitch/Windows command end-to-end testing, privacy safeguards and evidence-based roadmap completion.


### Source audit and component compliance — December 2026

- [x] Audit the Docker runtime import graph and add the missing character guide and character continuity modules to the backend image; add a packaging regression test.
- [x] Add the missing PP-history and character-continuity audit event types to the web API allowlist; add regression coverage so persisted writes do not fail after the audit call.
- [x] Resolve inference model selection only against IDs advertised by llama.cpp `/v1/models`; treat legacy `LLAMA_MODEL` filenames as hints, not blindly as API model IDs.
- [x] Match the pinned Qwen3.5 GGUF's documented non-thinking configuration: explicitly enable llama.cpp Jinja templates and send `chat_template_kwargs: {enable_thinking: false}` alongside `reasoning_effort: none`; add request-payload regression coverage.
- [x] Apply the explicit `--jinja` flag to the desktop-managed llama-server command as well as Docker Compose; add a command-builder regression assertion.
- [x] Canonicalize Streamer.bot event-category names to the protocol's expected source casing (for example `twitch` to `Twitch` and `youTube` to `YouTube`), merge case variants, and keep dashboard checkbox persistence and desktop migration case-insensitive; add parser/settings regression coverage.
- [x] Align the desktop runtime with offline addressed-chat behaviour, exact bot-mention boundaries and direct reply-target matching; add lifecycle regression tests.
- [x] Invalidate desktop queued/in-flight replies and clear chat-rhythm state on every WebSocket transport teardown; make event reactions live-only and bind their workers to the event's originating session generation.
- [x] Make desktop Start wait for a previously stopping socket worker (or report a clear timeout) instead of silently ignoring an immediate Stop/Start cycle.
- [x] Treat the headless transport's `Reconnecting` status as a session boundary even though its connection flag is already cleared; advance generation, discard queued events/replies and clear stream-local context.
- [x] Enforce the documented Docker Compose v2.20.0 minimum in both startup and deployment scripts.
- [x] Add a shared character-continuity file reader with no-follow symlink protection, regular-file validation, a 64 KiB cap and fail-closed runtime handling; add missing/oversize/symlink regression tests.
- [x] Protect LAN dashboard access against DNS rebinding with local Host validation; protect POST/DELETE mutations with Origin/Fetch Metadata checks; require JSON content types for JSON-body endpoints; add regression coverage while preserving non-browser command-bridge clients.
- [x] Compare effective Origin and Host ports using HTTP's default port 80 independently; reject a non-default Origin port when Host omits its port.
- [x] Before any deployment beyond a trusted private LAN, replace Python's standard-library `http.server` control plane with maintained Waitress WSGI serving; preserve incremental SSE streaming, request limits, authentication, Host validation and mutation protections. WSGI adapter tests added; execution and target-host deployment verification remain pending.
- [x] Add and maintain `docs/CODE_AUDIT_AND_COMPONENT_COMPLIANCE.md` recording source findings, official component-documentation checks (Streamer.bot, llama.cpp, Hugging Face, Docker/Compose/GPU, Python, Requests and websocket-client), fixed defects and remaining verification; keep its reference list current.

- [x] Synchronize live-stream state safely when the runtime starts mid-broadcast or reconnects during an ongoing broadcast: Streamer.bot exposes lifecycle notifications but no current-live query, so the runtime now reports an explicit `unknown` state until `StreamOnline`/`StreamOffline` arrives; reconnect resets it to unknown and live-only features remain gated. Dashboard and regression tests updated.
- [x] Ignore Streamer.bot/Twitch test lifecycle events before they can mutate the real live-stream state; regression tests cover simulated StreamOnline and StreamOffline notifications.
- [x] Apply the same top-level and metadata `isTest` filter to the legacy desktop runtime before event deduplication; regression tests verify synthetic StreamOnline/StreamOffline events cannot reset, toggle or poison deduplication for the real session.
- [x] Enforce Streamer.bot's required event-envelope `source` and `type` fields as non-empty strings at the shared normalization boundary; retain only non-empty legacy string event names and add malformed-envelope/type tests.
- [x] Serialize headless Streamer.bot transport Start/Stop transitions; a restart waits for the previous worker to exit and has regression coverage for a stopping worker.
- [x] Bound viewer-memory file reads to 20 MiB (enough for the full 500-record validated schema) and use no-follow open plus descriptor validation, retaining a symlink precheck on platforms without `O_NOFOLLOW`; add oversized-file coverage.
- [x] Route legacy desktop viewer-memory reads/writes through the shared bounded no-follow reader and atomic writer (mode 0600 on POSIX; current-user ACLs on Windows); preserve PP and relationship fields when editing other notes, with regression tests.
- [x] Preserve `pp_measurements`, `relationship_context` and `shared_moments` when dashboard viewer-note updates omit those fields; add partial-update regression coverage.
- [x] Repair literal `
` sequences that had been inserted between module-level statements in `webapp.py`; scan the other runtime modules and leave only intentional string-literal newline escapes.
- [x] Bind resumable GGUF partial-download state to the repository ID, file path and full immutable commit SHA. Direct `resolve/main` and tag URLs are resolved through the Hub API and catalogue to that SHA before download; mutable names never reach the downloader. Regression coverage proves same-filename downloads from different sources cannot reuse partial bytes.

**Audit status:** Source changes and regression tests are committed; test execution, Docker build, GPU validation, live Hugging Face transfer and real Streamer.bot/Twitch verification remain pending. No GitHub Actions were used.


### llama.cpp KV-cache pressure on the RTX 2070 SUPER — December 8, 2026

- [x] Add a configurable `LLAMA_PARALLEL` Compose setting and default it to one server slot. The live logs showed four concurrent slots, repeated KV-cache allocation failures and `Context size has been exceeded`; the RTX 2070 SUPER had only about 1 GiB of VRAM free while the Qwen3.5 model was loaded. Keep the existing GGUF, 4096-token context and GPU selection unchanged.
- [x] Document the slot setting, its concurrency/memory trade-off and the safe inference-only restart procedure.
- [x] Recreate llama.cpp with one slot on the target host; confirmed `n_slots = 1`, completed a real short inference request through the backend-to-llama connection, and verified the expected response and token usage without KV-cache/context errors. No GitHub Actions used.

### Syntax repair and deployment recovery — December 8, 2026

- [x] Correct the unterminated character-bible string and malformed regression-test context managers/viewer fixture in `character_guide.py`, `tests/test_headless_runtime.py`, `tests/test_webapp.py` and `tests/test_streamerbot_validation.py`.
- [x] Confirm the deployment checkout is on `develop` at the repaired revision and that `python3 -m compileall -q .` completes successfully.
- [x] Fix test-discovered regressions in GGUF quantization parsing, known-size disk-space preflight, Streamer.bot missing-field validation and canonical event-category persistence; accept case-insensitive source names in owner-curated community milestones.
- [x] Document isolated local test data setup so test discovery never tries to write to Docker's `/data` path.
> **Obsolete validation path:** direct host-Python testing was superseded by `scripts/run_tests.sh`, which runs the full suite in an isolated Docker container. The host Python/pyexpat workaround is not required.
- [x] Rebuild the backend image and restart the deployment without deleting volumes; confirmed container `saint-nr5-web` is healthy, `/healthz` returns HTTP 200, dashboard APIs respond, Streamer.bot 1.0.7 connects, event subscriptions are acknowledged and all 6/6 capability-discovery endpoints succeed.
- [x] Start the profile-gated `llama` service, set `MODEL_FILE=Qwen3.5-9B-Q4_K_M.gguf` to the GGUF already present in the persistent model volume, and confirm llama.cpp loads it and reaches healthy status on the configured RTX 2070 SUPER deployment. The initial failure was the empty `MODEL_FILE` falling back to the nonexistent `__model_not_selected__.gguf`; corrected without deleting or recreating volumes.
- [x] Verify an addressed Twitch message receives a real reply from the loaded model through the live Streamer.bot → backend → llama.cpp → Twitch pipeline. Preserve persistent model/data volumes; never use `docker compose down -v` or remove volumes.


### Automated test execution — December 14, 2026

- Initial isolated viewer-test run used the backend image's Python 3.12 environment, a read-only source mount, no network, and no production data/model mounts.
- 30 tests passed; one relationship-context test exposed a test-fixture mismatch (it omitted the message needed by relevance filtering), and was updated to exercise relevant retrieval.
- The profile-extraction tests exposed a missing module-level compatibility entry point for the existing `ViewerMemory.merge_owner_editable_fields` implementation; a delegating public wrapper was added.
- Three test-module import errors remain to resolve: two require the desktop module's Tk dependency in the headless test image, and one is expected to clear with the module-level wrapper. Full-suite execution and regression reruns remain pending. No test-execution checklist item is marked complete yet.


### Automated test execution update — December 14, 2026

- [x] Executed `tests/test_viewer_memory.py` in an isolated Python 3.12 Docker test container: 16/16 tests passed.
- [x] Executed `tests/test_viewer_profile_extraction.py` in the same isolated environment: 13/13 tests passed.
- The two passing files validate viewer-scoped memory, relationship-note relevance, privacy checks, retention, explicit profile extraction, correction handling, provenance, owner overrides, and private atomic storage.
- The earlier combined viewer-test run still has three import errors to resolve, including missing Tk shared libraries for tests importing the desktop application. Other viewer test modules and the complete suite have not yet been rerun. No broader test or runtime-validation item is marked complete on the basis of these two files alone.


### Web UI migration follow-up: legacy desktop dependency audit (2026-12-14)

A local audit on the deployed host confirmed the working tree is clean on `develop` at the time of inspection. The production Dockerfile copies `webapp.py`, `headless_runtime.py` and the UI-independent runtime modules; it does not copy `streamerbot_ai.py`. The production entrypoint is `python /app/webapp.py`. Therefore the deployed web runtime does not import the legacy Tkinter application, and the missing `libtk8.6.so` test errors are not a production runtime dependency.

The legacy desktop module is nevertheless still a compatibility surface for a substantial part of the test suite. The host grep found imports/references across tests for viewer context, event handling, chat chunking, action audit, settings storage, Streamer.bot validation, llama.cpp/GPU helpers, lifecycle and other behaviours. Some tests patch module globals and desktop class methods, so changing their imports mechanically to `headless_runtime.py` would be incorrect: the headless runtime has a different API and does not currently expose all legacy behaviours. The desktop module must not be deleted until each still-required behaviour has been extracted into UI-independent modules or deliberately retired, and its tests have been migrated accordingly.

**Follow-up work (not yet implemented):** inventory the legacy module's non-UI responsibilities and test dependencies; extract reusable settings, model/GPU, request and chatbot-domain logic into focused headless modules; add/port missing headless behaviour (including viewer event context where required); migrate tests by behaviour rather than bulk import replacement; isolate or retire desktop-only tests; then remove the legacy desktop entrypoint and Tkinter-specific installer/documentation requirements only after a repository-wide reference audit. Keep the production Docker image free of GUI dependencies. Do not mark the desktop migration complete until the full suite and the web deployment validations pass. No production container, persistent volume, model or live data was changed by this audit.


### Headless test compatibility: optional Tkinter import (2026-12-14)

The legacy `streamerbot_ai.py` compatibility module now treats Tkinter as an optional desktop-only dependency at import time. If Python Tkinter or its system Tcl/Tk libraries are unavailable, the module can still expose its non-GUI compatibility classes and helpers to headless regression tests; attempting to construct GUI widgets or launch desktop mode fails with a clear actionable error. This does not add Tkinter to the production Docker image and does not change the browser runtime. This is an interim compatibility measure, not completion of the planned extraction/removal of the legacy desktop module. Verify by running the isolated test suite in the production backend image, including the previously failing viewer event-context and viewer memory-context modules; then continue extracting and migrating the remaining legacy dependencies.


### Viewer-memory context regression fix (2026-12-14)

The headless rerun after making Tkinter optional exposed one real regression in the viewer-memory context test: the relevance filter removed every interest and community joke when the helper was called without a viewer message. The intended contract is now explicit: calls without a message return the bounded stored profile context (used by compatibility/profile inspection callers); calls with a real viewer message continue to rank and include only relevant notes. Viewer isolation and the existing per-field output bounds remain unchanged. Commit `b75dddb` contains the fix. Rerun the isolated viewer-context suite before marking this regression resolved; broader viewer-memory and full-suite validation remain pending.


### Viewer-context regression verification — December 14, 2026

- [x] Re-ran `test_viewer_event_context.py` and `test_viewer_memory_context.py` together in the isolated backend-image container after the optional-Tk and memory-context fixes: **11/11 tests passed**.
- The earlier import failures caused by unavailable system Tcl/Tk libraries are resolved for these headless test imports. The viewer-memory regression (interests/community jokes omitted when no viewer message is supplied) is resolved.
- This result covers only the two context modules. The complete viewer test group, remaining desktop compatibility tests, full suite, and deployment regression checks remain pending. The legacy desktop module remains in place; migration is not complete.


### Complete viewer test-group verification — December 14, 2026

- [x] Executed every test module matching `tests/test_viewer*.py` in the isolated backend-image container (read-only source mount, no network, no production data/model mounts): **55/55 tests passed**.
- Coverage includes viewer conversation history and digest retention, viewer event-context boundaries and expiry, private viewer-memory storage and validation, viewer-specific context retrieval, and explicit profile extraction/correction/provenance.
- This completes the current viewer-prefixed test group only. The full repository test suite, remaining legacy desktop compatibility tests, and post-deployment regression checks are still outstanding. Do not treat this as full-suite or production sign-off.


### One-command isolated full-suite test runner — December 14, 2026

- [x] Add `scripts/run_tests.sh` so the operator can execute the complete `unittest` discovery suite with one host command: `bash scripts/run_tests.sh`.
- The runner uses the existing `legacy backend image` image (override with `TEST_IMAGE`), mounts the checkout read-only, disables network access, provides only a disposable `/tmp` and isolated `APP_DATA_DIR`, and does not mount or modify production volumes/models or restart containers.
- The script checks Docker and the test image before starting. If the image is missing, it prints the exact build command. It deliberately does not build, deploy, or restart anything automatically.
- [x] Execute the one-command runner against the current checkout and resolve full-suite failures. Completed: the isolated three-batch run passed all 650 tests; see “Complete isolated test-suite validation passed” below.

### Full-suite failure triage — December 14, 2026

The operator's isolated full-suite report recorded 650 tests with 32 failures and 25 errors. The report was read in full and grouped by runtime behaviour versus stale test contracts. The following code corrections have now been committed, but are **not yet verified by a rerun**:

- Stop creating the legacy desktop quiet-period/proactive worker. The intended runtime contract is addressed-chat replies plus explicitly enabled event reactions; no unsolicited quiet-period sender should be started.
- Clear the in-memory rolling prompt window at StreamOnline and StreamOffline while leaving persistent channel transcript files and persistent viewer memory untouched. Transport reconnects continue to preserve the persistent transcript.
- Classify Streamer.bot application-source events before keyword matching, so names such as RawSubAction cannot be misclassified as community activity.
- Restore threadUserLogin as a fallback reply target only when the direct reply target is absent.
- Strip literal escaped newline/tab/carriage-return sequences from event-count keys before sanitization.
- Recognize the documented REQUEST_NOT_FOUND error code as an unsupported request.
- Treat unsuccessful credits-summary responses as an empty aggregate while continuing to reject malformed successful payloads.
- Accept case-insensitive Twitch login casing in validated pronoun responses.
- Ignore malformed individual active-viewer rows when producing identity-free aggregate counts.
- Correct contribution-style matching so 'won' does not match inside 'wonder', and explicit wonder cues can win over generic question punctuation.
- Recognize the ordinary sadness cue 'down'.

The corresponding regression fixtures were also corrected where they still described the retired legacy inference backend response envelope, omitted the mock decorator, asserted a generic RuntimeError for a now-typed permission rejection, expected the old legacy inference backend endpoint default, or supplied inconsistent global-context mocks. The event-preset no-match fixture now uses an event that genuinely does not match the Community preset.

**Still outstanding from the report:** WSGI authentication behaviour in both adapters, the remaining personality/thread/topic boundary failures, GPU command validation, remaining Streamer.bot schema/summary mismatches, and any newly exposed regressions. Run the isolated full suite again before deciding which failures are production defects versus obsolete assertions. No GitHub Actions were used; no deployment or persistent data was changed.

### Test-contract follow-up — December 14, 2026

- Correct the WSGI authentication tests to explicitly exercise token mode. The configured default is LAN mode, which intentionally authorizes private/loopback clients; expecting an unauthenticated localhost request to receive 401 without selecting token mode was an invalid test assumption. Production authentication policy was not weakened or changed.
- Correct the GetCodeTriggers fixture to include the eventName identifier required by the shared discovery validator.
- Tighten celebration cue matching with real word boundaries so 'won' cannot match the start of 'wonder'.
- The full suite has not yet been rerun after these changes. Keep all full-suite and production verification checklist items pending until the isolated runner provides fresh evidence.
- Tighten the desktop-managed NVIDIA UUID validator to accept the hexadecimal UUID format returned by NVIDIA tooling; the previous permissive pattern accepted the test's malformed P4000 placeholder. The command still receives only the explicitly selected GPU UUID and remains loopback-only. Regression execution is pending.

### Conversation-thread and transport-default follow-up — December 14, 2026

- Preserve the documented uppercase OBS event-source name when canonicalizing Streamer.bot subscription categories.
- Let STREAMERBOT_HOST and STREAMERBOT_PORT override the shipped host.docker.internal placeholder, while retaining a genuinely saved custom WebSocket URL as the higher-priority setting.
- Remove generic filler/adjectives from the bounded stream-topic keyword index so repeated messages about the same technical subject group into one thread rather than creating separate threads around words such as 'fascinating' or 'evolving'.
- Classify a topic as cooling from six addressed turns old, matching the documented active (0–2), recent (3–5), cooling (6–12), dormant (13+) boundaries.
- Correct tests whose expected model name, zero-based turn fixture, or case-sensitive prompt wording no longer matched the implementation contract.
- These changes are committed but await the next isolated test-suite execution. No deployment was performed.

### Full-suite follow-up triage — December 14, 2026

The latest isolated run completed **650 tests with 12 failures and 9 errors**. The report was inspected by failure and traceback rather than treating every assertion as a production defect.

Corrections committed to `develop`:

- Fix direct reply-target detection so `threadUserLogin` (the thread root author) is not mistaken for the author of the message being directly replied to. This prevents a thread root from creating a false reply-to-bot trigger.
- Correct the event-reaction test stub to accept the runtime's documented keyword arguments; the previous stub raised `TypeError` inside the background worker before signalling completion.
- Align legacy desktop lifecycle coverage with the intentional removal of the quiet-period/proactive worker. Explicitly addressed chat and individually opted-in event reactions remain the only automatic outbound paths.
- Repair isolated test fixtures that omitted the desktop reply-session fields, applied an unused mock decorator, or expected obsolete response envelopes for Twitch pronouns, Twitch user globals and selected global values.
- Align assertions with the current contracts: sanitized event-source keys are lowercase; a thread two addressed turns old is still active; an unsuccessful credits lookup yields an empty aggregate; an empty successful credits collection is malformed; and the topic-context prompt wording reflects the current bounded keyword-only hint.
- Make the transcript-rotation fixture exceed the configured 1 MiB threshold, model user-message transcript admission through the real event-pipeline helper, exercise curiosity-card matching with the required two distinct keyword signals, and explicitly request rolling-context clearing in the reset test.
- Preserve the existing privacy-safe aggregate behaviour for active viewers: non-dictionary rows are ignored, valid dictionary rows contribute only aggregate counts, and identity fields are never returned.

The code and fixture updates are committed, but **the complete suite has not yet been rerun**. Do not mark the full-suite validation item complete until the operator runs `bash scripts/run_tests.sh` on the updated checkout and supplies the result. Production containers, persistent volumes, model files and live data were not changed. No GitHub Actions were used.

### Active-viewer aggregate validation refinement — December 14, 2026

- Ignore non-dictionary and unknown-only active-viewer rows before computing aggregate totals; accept empty dictionaries as anonymous minimal rows for compatibility with the documented optional-field response shape.
- Keep role and subscription-flag type validation strict, preserve count consistency checks, and return no viewer identifiers or row contents.
- Update the response-validation regression fixtures to distinguish ignored malformed rows from invalid typed fields.
- This refinement is committed but awaits isolated test execution. Full-suite and production validation remain pending.

### Final three test failures — December 14, 2026

The latest isolated run completed 650 tests with **3 failures and 0 errors**. The remaining failures were traced to two stale test expectations and one over-correction in reply-target handling.

- Restore `threadUserLogin` as a fallback only when no direct reply-target field is present. A direct `userLogin` / parent target always takes precedence, preventing a nested thread root from being mistaken for the directly replied-to author.
- Update the stream-scoped history test to assert the retained speaker-labelled transcript entry. The runtime intentionally stores channel history as a transcript rather than the old per-message protected prompt wrapper.
- Align the topic-hint assertion with the current safety wording, which explicitly forbids claiming that a question remains unanswered.

These corrections are committed to `develop`. They have **not yet been rerun**; do not mark validation complete until the isolated test runner confirms the result. Production services, model files and persistent volumes remain untouched. No GitHub Actions were used.



### Three-batch test reporting — December 14, 2026

- [x] Add a deterministic three-batch test runner that discovers the complete unittest suite, keeps each test module together, and balances modules across three batches by test count.
- [x] Save detailed verbose output and tracebacks separately as `test-results/batch-1.log`, `batch-2.log`, and `batch-3.log`; print and save a concise `SUMMARY.txt` suitable for pasting into ChatGPT.
- [x] Update `scripts/run_tests.sh` to create and mount only the dedicated test-results directory as writable. The source remains read-only, networking is disabled, and production volumes/models/containers are not touched.
- [x] Run the revised three-batch runner on the operator's host and inspect all three batch logs. Completed: all 650 tests passed; see final validation entry below. No GitHub Actions used.


### Three-batch runner image-name correction — December 14, 2026

- [x] Correct the default test image reference in `scripts/run_tests.sh` to match the actual `legacy backend image` image name used by the deployment build. The first operator run stopped before test execution because of this typo; no test containers were started and no production services or data were changed.
- [x] Re-run the one-command test runner after pulling this correction. Completed: all three batches passed, 650/650 tests; see final validation entry below. No GitHub Actions used.


### Test batch discovery compatibility fix — December 14, 2026

- [x] Change the batch runner to discover from the repository's non-package `tests/` directory, matching the existing `python -m unittest discover -s tests` convention; explicitly add the project root to `sys.path` for application-module imports.
- [x] Re-run the isolated three-batch suite after the discovery correction. Completed: all 650 tests passed; see final validation entry below. The earlier discovery failure occurred before tests ran; production services/data were untouched. No GitHub Actions used.


### Test-results mount permission correction — December 14, 2026

- [x] Run the isolated test container with the invoking host user's numeric UID/GID so it can write batch logs to the host-mounted results directory without making that directory world-writable or running tests as root.
- [x] Re-run the three-batch suite and inspect its summary/logs. Completed: all 650 tests passed; see final validation entry below. The earlier permission failure occurred before tests ran. Production services, persistent volumes and model files remain untouched. No GitHub Actions used.


### Three-batch suite: isolate shared test data and align reply fallback — December 14, 2026

- The first complete three-batch execution ran all 650 tests: batches 1 and 2 passed (434 tests); batch 3 had two failures and no errors.
- Fix the conversation-history test to use a private temporary data directory. The test previously used the shared /tmp directory, allowing persisted transcripts from other tests/modules to contaminate its expected in-memory history count. This was a test-isolation defect, not evidence that production stream history was being duplicated.
- Align the stream-lifecycle assertion with the intentional reply-target contract: a direct reply target takes precedence, and threadUserLogin is used as a fallback only when direct target metadata is absent. The independent protocol tests already cover both precedence and fallback.
- Both changes are test-only. No production runtime code, live containers, persistent production volumes or model files were changed.
- [x] Re-run the complete three-batch suite and inspect the summary. Completed: all 650 tests passed; see “Complete isolated test-suite validation passed” below. No GitHub Actions used.


### Complete isolated test-suite validation passed — December 14, 2026

- [x] Run the complete unittest suite on the operator's host using the three-batch isolated runner and inspect its summary.
- Confirmed **650/650 tests passed** across 38 modules: batch 1 = 217/217, batch 2 = 217/217, batch 3 = 216/216; zero failures, zero errors and zero skipped tests.
- This closes the outstanding isolated full-suite validation gate for the current `develop` checkout, including the test-runner permission/discovery fixes and the two final test corrections.
- The result is isolated automated validation only. It does not replace a post-deployment smoke test or live Twitch/Streamer.bot verification after any future deployment. No deployment was performed for this test run; production containers, persistent volumes and model files were not changed.
- No GitHub Actions were used.


### Live Docker smoke-check observations — December 14, 2026

The operator inspected the currently running deployment without restarting or rebuilding services. Both Docker services were healthy; backend `/healthz` returned `{"status": "ok"}` and `/readyz` returned `{"status": "ready"}`. Backend logs confirmed Streamer.bot 1.0.7 connected, event subscriptions acknowledged, and capability discovery completed (6/6 endpoints).

The llama.cpp log confirms the configured Qwen3.5-9B model loaded and inference is operational. One request processed a 2,761-token prompt in approximately 84 seconds before its task was cancelled, consistent with the backend's observed 90-second HTTP read timeout. Subsequent smaller requests completed in approximately 0.7–1.7 seconds. Investigate prompt-size/context assembly and request cancellation before changing timeout or GPU settings.

Outstanding live issues observed in backend logs:
- Viewer lookup raised `LookupError`; the command continued without viewer-specific memory. Investigate the lookup failure and verify stable numeric Twitch identity, data-store availability and fail-open behaviour.
- Stored `temperature` and `top_k` settings were rejected by settings validation. Identify the source/legacy schema and reconcile persisted settings safely without discarding unrelated valid settings.
- Run a controlled real Twitch event test (Follow first), verifying event receipt, opt-in gates, inference completion and outbound chat reply. Also verify unchecked events remain silent.

The isolated automated suite remains 650/650 passing, but that does not cover these live data/configuration conditions. No production service was restarted, rebuilt or modified; persistent volumes and model files were untouched. No GitHub Actions were used.


### Make per-event response checkboxes authoritative — December 14, 2026

- [x] Remove the redundant event-reaction category JSON control from the web dashboard and settings API. The operator no longer has to configure broad category names in addition to selecting individual events.
- [x] Make the per-source/per-event **Number 5 responds** selection the sole event-specific reaction filter in the headless runtime. The global event-reactions switch remains a master safety on/off control; cooldown and hourly limits remain unchanged.
- [x] Keep **Subscribe** independent: it controls which events Streamer.bot delivers, while **Number 5 responds** controls which delivered events may trigger a reaction. A response selection cannot make an unsubscribed event arrive.
- [x] Ignore any legacy persisted category setting at runtime; existing per-event response selections are preserved. No existing response selections are automatically enabled or migrated.
- [x] Add regression coverage proving an individually selected event reacts without category configuration and that a stale legacy empty category value cannot suppress it; verify the web settings API rejects the retired category field.
- [x] Keep the master-switch regression focused on master opt-in and per-event selection; isolate legacy-category compatibility in its own regression test.
- [x] Run the isolated full three-batch test suite against the current `develop` checkout and inspect the summary. Completed December 14, 2026: 659/659 tests passed across 38 modules (220 + 220 + 219), zero failures, errors or skips. No GitHub Actions. No production deployment or persistent-data changes performed.

### Modern dashboard visual refresh — December 14, 2026

- [x] Refresh the dashboard visual system with a cohesive dark graphite/navy palette, subtle teal/blue accents, layered backgrounds, refined typography, consistent rounded surfaces, and clearer visual hierarchy.
- [x] Modernize the brand header and responsive navigation, including improved hover/focus states, sticky translucent tabs, and reduced-motion support.
- [x] Improve form controls, buttons, cards, status surfaces, spacing, and mobile layouts without changing backend APIs or runtime behaviour.
- [x] Redesign the Streamer.bot event selector into compact source cards with aligned Subscribe, React, and Event columns. Keep the two independent checkboxes visually distinct and retain per-event descriptions.
- [x] Keep the retired event-category JSON control out of the operator UI; the individual Number 5 responds selections remain the event-specific reaction controls, with the global switch as master enable/disable.
> **Consolidated validation 2:** Verify the refreshed dashboard in a browser at desktop and mobile widths, including event selection persistence and save/reload behaviour.
- [x] Run the isolated three-batch test suite against the current `develop` checkout after the event-settings and UI changes. Completed December 14, 2026: 659/659 tests passed across 38 modules, zero failures, errors or skips. No GitHub Actions. No production deployment or persistent-data changes performed.

### Event selector column spacing correction — December 14, 2026

- [x] Widen the Subscribe and React columns independently so the “React” heading and checkbox column no longer crowd the Event column; center the checkbox controls and headings.
- [x] Preserve the aligned three-column layout at desktop and mobile breakpoints.
> **Consolidated validation 1:** Verify the updated spacing in the deployed browser UI at desktop and mobile widths. No GitHub Actions used.

### Offline test mode — December 14, 2026

- [x] Add a persistent Offline test mode checkbox to the System tab, backed by the validated offline_mode setting. Changes apply immediately without restarting the chatbot.
- [x] Allow Streamer.bot test events through the normal event pipeline only when Offline test mode is explicitly enabled. Test StreamOnline/StreamOffline events do not change real stream state or clear real conversation data.
- [x] Run normal local inference and event-reaction selection, but suppress every outbound chat message and capture the would-have-been output in a bounded, transient dashboard preview. Test chat messages and generated replies do not enter persistent channel or per-viewer histories; command-bridge replies report dry-run status and skip persistent command-stat updates.
- [x] Block Streamer.bot action execution while Offline test mode is enabled, regardless of the action allowlist.
- [x] Add regression coverage for test-event acceptance, unchanged real stream state, dry-run event/chat output, non-persistence, action blocking, settings validation and System-tab controls.
- [x] Run the isolated three-batch test suite against this commit and inspect the summary. Completed December 14, 2026: 659/659 tests passed across 38 modules (220 + 220 + 219), zero failures, errors or skips. No GitHub Actions.
> **Consolidated validation 2:** Verify in the browser and with Streamer.bot's test-event controls that OBS/Twitch test events are processed and previews appear, while no message reaches Twitch/YouTube/Kick and no action executes.
- Offline mode still requires the backend, llama.cpp and Streamer.bot WebSocket connection; it removes the requirement to be live, not the requirement to have the local test pipeline connected. No production deployment or persistent-data changes performed.


### OBS scene-reaction llama.cpp chat-template compatibility — December 14, 2026

- [x] Diagnose the deployed scene-reaction failure from the actual llama.cpp response: HTTP 500, Jinja chat-template error “No user query found in messages.”
- [x] Correct the scene-reaction prompt to use a standard system + user message pair. Keep the scene label bounded and explicitly untrusted; no model, GPU, context-size or inference-server configuration changes.
- [x] Improve event-reaction failure logs to include the HTTP status and a bounded response-body excerpt, so future inference failures are diagnosable without guessing.
- [x] Extend the OBS scene-reaction regression test to assert the exact system/user role sequence and that the scene label reaches the user prompt.
- [x] Run the complete isolated three-batch test suite against this correction. Completed December 14, 2026: 661/661 tests passed across 38 modules (221 + 220 + 220), zero failures, errors or skips. No GitHub Actions used.
- [x] Deploy the corrected backend and verify an actual OBS SceneChanged event produces captured AI output in Offline test mode, with no outbound chat or Streamer.bot action. Deployment and operator verification completed December 14, 2026.
- No GitHub Actions used. No production files, volumes or model files changed by this source update.


### Isolated OBS scene-reaction test corrections — December 14, 2026

- [x] Inspect both failures from the 661-test run. The older offline SceneChanged test still expected the retired fixed template, although offline OBS scene changes now intentionally use AI inference.
- [x] Update that test to supply a scene label and mock the local model path, asserting generated output while preserving offline suppression and unchanged stream state.
- [x] Mock the runtime's model-ID lookup in both scene-reaction tests. The lookup is a separate HTTP request to llama.cpp and must not escape the isolated, network-disabled test environment; the inference call itself remains independently asserted.
- [x] Re-run the complete isolated three-batch suite. Completed December 14, 2026: 661/661 tests passed across 38 modules (221 + 220 + 220), zero failures, errors or skips. No production runtime code changed for this test-only correction.
> **Verified and superseded:** OBS SceneChanged AI preview was deployed and operator-verified in Offline test mode on December 14, 2026; the generated preview appeared and no outbound chat/action occurred. See “AI-generated OBS scene-change test reactions” at the top.
- No GitHub Actions used. No production services, persistent volumes or model files changed.
### Streamer.bot capability discovery import hotfix — December 15, 2026

- Diagnosed a live dashboard capability-refresh HTTP 500 using the operator-provided backend logs. `headless_runtime.py` contained a duplicated `_last_error_at` assignment with invalid indentation inside the capability-discovery exception handler. Python raised `IndentationError` when importing `HeadlessChatbotRuntime`, which also stopped automatic chatbot startup.
- Removed the malformed duplicate assignment on `develop`; preserved read-only discovery and the disabled action-execution boundary.
- Hotfix commit: `c7913b32da74e1a793ade5ef0b1f95ba552dc323`.
- Built and deployed candidate image `release-fbf5a1b-20261215T123207Z` from corrected `develop` commit `fbf5a1b` to the operator's test installation, replacing only the backend service. Candidate and in-container runtime imports passed, backend health became healthy, checked post-deployment logs contained no startup traceback/indentation errors, and the existing llama.cpp service remained healthy and untouched.
- Operator subsequently confirmed the Streamer.bot capabilities refresh appears to work again. This verifies recovery of the reported dashboard symptom; live event delivery/reactions and automated regression execution remain separate validation tasks.
- [x] Test-host update completed backend-only from the corrected `develop` source; candidate and in-container runtime imports passed, backend health recovered, post-deployment logs showed no startup traceback, and llama.cpp remained healthy and untouched.
- [x] Operator confirmed the Streamer.bot capability refresh appears to work again. This verifies recovery of the reported symptom, not every partial/unavailable endpoint response.
- [ ] Targeted capability-discovery regression and full isolated test suite remain outstanding. A separate verified data-checkpoint artifact was not recorded.
- No GitHub Actions used.


### Traditional left-sidebar dashboard navigation — December 15, 2026

- [x] Move the six existing primary dashboard destinations from the horizontal top tab strip into a fixed left sidebar on desktop, with clear active-page treatment and a full-height navigation surface.
- [x] Expand the authenticated header/content shell to use the available width beside the sidebar; preserve existing tab IDs, ARIA tab semantics, JavaScript activation and session persistence.
- [x] Keep navigation compact and horizontally scrollable on tablet/mobile viewports.
- [ ] Browser validation of desktop/tablet/mobile layout, keyboard navigation and page content remains outstanding. Presentation-only change; no API, setting, persistence or runtime behaviour changed.

### December 15, 2026 — System workspace sidebar navigation

- [x] Promote all 15 independent System panels from one long workspace into focused left-sidebar destinations, grouped under Configuration, Control & Safety, and Monitoring & Maintenance.
- [x] Make Hardware & Inference a first-class navigation destination alongside the complete settings inventory, profiles, import/export, permissions, emergency stop, security, event categories, offline testing, updates, analytics, capabilities, diagnostics and backups.
- [x] Keep the six primary destinations and existing panel IDs, controls, APIs and settings behaviour intact; selecting a System destination displays only its focused panel. The settings search now opens the matching System workspace before focusing its control.
- [ ] Verify desktop/tablet/mobile navigation, keyboard accessibility, persisted active workspace and every panel's controls in the browser. No tests or deployment performed for this navigation change.

### December 15, 2026 — Full dashboard sidebar information architecture

- [x] Extend the focused left-sidebar workspace navigation beyond System: Personality now has separate Personality Controls, Character Identity and Prompt Laboratory destinations; Streamer.bot has separate connection/events, guarded actions and command/trigger discovery destinations.
- [x] Add dedicated sidebar destinations for the GGUF Model Manager and Viewer Memory workspace while retaining the six established primary destinations.
- [x] Route every workspace entry through one shared panel controller; preserve existing panel contents, control IDs, APIs and tab persistence. Settings search opens the owning workspace before focusing the matched control.
- [x] Verify by source inspection that all 23 sidebar workspace links map to exactly one of the 23 non-overview panels, with no orphaned or duplicate destinations; the Overview wizard remains the default single panel.
- [ ] Verify desktop/tablet/mobile presentation, keyboard and screen-reader navigation, panel switching, refresh persistence and all controls in a real browser. No tests or deployment performed for this navigation refinement.

### December 15, 2026 — Models and Memory workspace refinement

- [x] Split the GGUF Model Manager into four focused sidebar destinations: direct URL download, repository browsing, downloaded model library/selection/inspection, and model-specific inference overrides.
- [x] Split Viewer Memory into five focused destinations: owner-managed viewer profile editor, long-term conversation digests, per-viewer conversation timeline/recall preview, profile facts/source provenance, and persistent curiosity/open interests.
- [x] Preserve existing control IDs, request handlers, data boundaries and APIs while moving each existing control group into its own workspace panel.
- [x] Update sidebar links and default destinations; keep the common workspace controller and settings-search routing.
- [x] Source-level structure check: 30 sidebar links resolve to 30 non-overview panels, no duplicate element IDs, no orphaned panels, and balanced section tags. Existing Streamer.bot guarded-actions panel intentionally has a summary rather than a heading.
- [ ] Browser-check model download/search/cancel/select/remove/override flows and viewer profile/digest/timeline/facts/continuity flows at desktop, tablet and mobile widths. No tests or deployment performed for this refinement.

### December 15, 2026 — Sidebar markup and accessibility correction

- [x] Correct the Models and Memory secondary navigation links so they render inside their respective visible sidebar groups rather than outside the navigation near settings search.
- [x] Separate the six primary ARIA tabs into a dedicated tablist; keep secondary workspace links in the labelled navigation region, with named groups for each section.
- [x] Preserve keyboard arrow/Home/End behaviour for the six primary tabs and existing workspace click/persistence logic.
- [x] Recheck source structure: all five secondary navigation groups exist, all 30 workspace links map to 30 panels, no duplicate element IDs or stray workspace links remain, and navigation divs are balanced.
- [ ] Browser-check screen-reader announcements, keyboard focus, active-state styling and desktop/tablet/mobile layouts before deployment. No browser tests or deployment performed.

### December 15, 2026 — Workspace restoration hardening

- [x] Guard session-persisted workspace restoration against deleted, renamed, malformed or cross-tab panel IDs. A stale selection now falls back to the owning tab's valid default panel instead of leaving every workspace panel hidden.
- [x] Preserve normal active-tab and active-workspace persistence when the stored panel still exists and belongs to the selected tab.
- [x] Source-level verification confirms all six primary tabs map to the 31 workspace panels' owning tab semantics; all 30 sidebar links still map to a panel; no duplicate IDs or missing panel labels were found. The Streamer.bot Guarded Actions panel intentionally uses a summary rather than a heading.
- [ ] Real-browser verification of refresh restoration, deliberately stale session storage, keyboard/screen-reader operation and responsive layouts remains part of final acceptance. No browser tests or deployment performed for this fix.

### December 15, 2026 — Sidebar navigation regression coverage

- [x] Extend `tests/test_web_ui_contracts.py` with static contracts for the six primary tabs, five secondary navigation groups, all 30 workspace-link-to-panel mappings, unique workspace panel IDs, mobile navigation hooks, keyboard navigation and persisted workspace selection.
- [x] Add a regression contract for invalid, removed or cross-tab session-persisted workspace IDs falling back to the valid default panel.
- [ ] Execute the UI contract tests and full isolated suite during the planned final validation phase; tests were added but not run as part of this development-only pass.

### December 15, 2026 — Validation checklist consolidation

- [x] Reconcile duplicate browser-acceptance entries created by the successive sidebar/workspace refinements. Historical entries now point to one consolidated acceptance gate instead of repeating overlapping desktop/mobile/keyboard checks.
- [x] Expand the single dashboard acceptance gate to cover all workspaces, desktop/tablet/mobile, screen readers, keyboard operation, session restoration including stale/cross-tab IDs, settings search, model management, viewer memory and System controls.
- [x] Refresh the roadmap's outstanding validation count after consolidation: 29 unchecked validation/operator-acceptance items remain.
- [ ] Complete the consolidated acceptance gate and remaining runtime, live-event, upgrade, backup/recovery and automated-suite validation. No tests or deployment performed as part of this roadmap cleanup.

### December 15, 2026 — V1.1 GGUF metadata-array compatibility

Fixed the GGUF inspector's overly restrictive 100,000-entry array rejection. Large irrelevant fixed-width metadata arrays (commonly tokenizer metadata) are now skipped using a checked seek, while the 16 MiB metadata-header ceiling, file-size boundary, per-string cap and bounded retained values remain enforced. Added regression tests for 100,001-entry fixed-width and tokenizer string arrays, including subsequent metadata parsing; execution remains part of the final V1.1 validation phase. No deployment, tests, merge to `main` or GitHub Actions were performed.

### December 15, 2026 — V1.1 scheduled-backup timestamp validation

The backup scheduler now rejects persisted timestamps without an explicit timezone offset, and caps timestamp text length before parsing. This prevents malformed-but-parseable schedule state from reaching the scheduler's due-time comparison and repeatedly failing in its background worker. Regression coverage added; tests remain unexecuted pending final validation. No deployment, merge to `main` or GitHub Actions were performed.

### December 15, 2026 — V1.1 concurrent model-override persistence

Per-model override updates now hold a shared re-entrant lock across the complete read/modify/atomic-write transaction. Full model-override replacement used by configuration imports and profile application uses the same lock, preventing simultaneous dashboard updates from silently losing another model's changes within the running application process. Added a concurrent-save regression test; execution remains deferred to final validation. No deployment, merge to `main` or GitHub Actions were performed.

### December 15, 2026 — V1.1 oversized numeric settings recovery

Hardened runtime settings loading against extremely large JSON integers supplied for float-valued settings. Conversion overflow is now treated as an invalid field, so the affected setting falls back to its default while other valid settings remain available. Added focused regression coverage. Tests remain unexecuted; no deployment, merge to `main` or GitHub Actions were performed.

### December 15, 2026 — V1.1 backup manifest resource bound

Hardened backup inspection and restore validation against oversized embedded manifests. The manifest's declared tar size is checked before reading, and parsing uses a bounded read with a 16 MiB ceiling. This prevents a crafted archive from forcing unbounded JSON allocation during inventory or restore validation. Added a focused regression test; execution remains deferred. No deployment, merge to `main` or GitHub Actions were performed.

### December 15, 2026 — V1.1 conversation timestamp recovery

Hardened persisted viewer and channel conversation readers so malformed, overflowing or non-finite timestamps no longer abort memory retrieval and runtime context assembly. Invalid timestamps are normalized to a neutral zero value; valid timestamps retain chronological ordering. Added regression tests for viewer history/digests and channel digests. Tests remain deferred; no deployment, merge to `main` or GitHub Actions.

### December 15, 2026 — V1.1 scheduled-backup state serialization

Dashboard schedule updates now read, validate, and write the schedule under the same lock used by the background backup worker. This prevents a settings save from overwriting a just-completed backup's timestamp and filename with stale state. Added a deterministic threaded regression test for the worker/save interleaving; execution remains deferred to final validation. No deployment, merge to `main` or GitHub Actions.


### December 15, 2026 — V1.1 prompt-draft concurrent update safety

Prompt draft mutations now use a shared re-entrant lock across read/modify/write operations. Concurrent edits and restores can no longer silently overwrite one another or reuse the same version number; draft creation and deletion also serialize with the 100-draft limit. Added a threaded regression test. Tests remain deferred; no deployment, merge to `main` or GitHub Actions.


### Configuration profile concurrent mutation safety — December 15, 2026

- [x] Serialize profile create/save/duplicate/delete and active-marker mutations with one re-entrant lock across complete read/modify/write transactions.
- [x] Prevent concurrent settings-only saves from restoring stale hardware, character-profile or model-override sections from an earlier profile read.
- [x] Add a deterministic threaded regression test for overlapping profile saves and section preservation. Execution remains deferred to final validation; no deployment or `main` merge.


### Profile API transaction consistency — December 15, 2026

- [x] Serialize profile update snapshots/saves, apply operations and deletion through the shared dashboard configuration lock.
- [x] Re-read the selected profile inside the apply lock before changing settings, hardware, character profile, model overrides or active-profile marker.
- [x] Add source-contract regression coverage for transaction lock ordering. Execution remains deferred to final validation; no deployment or `main` merge.


### December 15, 2026 — V1.1 configuration-import transaction consistency

- [x] Hold the shared dashboard configuration lock across the import snapshot, validation, change summary, safety checkpoint and apply/rollback sequence.
- [x] Prevent a concurrent settings save between import validation and lock acquisition from being silently overwritten by an import based on stale settings.
- [x] Add source-contract regression coverage for the single transaction boundary and operation ordering. Tests remain deferred to final validation; no deployment, merge to `main` or GitHub Actions.


### December 15, 2026 — V1.1 configuration mutation lock coverage

- [x] Serialize model-specific parameter saves with the dashboard configuration lock while resolving the active model and effective hardware context.
- [x] Serialize character-profile saves/restores and hardware-setting saves with the same lock used by configuration import and profile application.
- [x] Prevent imports/profile applies from racing with these direct UI mutations and silently overwriting one another's configuration state.
- [x] Add source-contract regression coverage for all four mutation routes. Tests remain deferred to final validation; no deployment, merge to `main` or GitHub Actions.


### December 15, 2026 — V1.1 model selection/deletion transaction safety

- [x] Serialize GGUF selection validation and persistence with the shared dashboard configuration lock.
- [x] Serialize the active-model protection check and GGUF deletion with the same lock, preventing a concurrent selection from making a file active while it is being removed.
- [x] Add source-contract regression coverage for both model routes and their transaction ordering. Tests remain deferred to final validation; no deployment, merge to `main` or GitHub Actions.


### December 15, 2026 — V1.1 backup-restore transaction and runtime lifecycle safety

- [x] Serialize the full application-data restore with dashboard configuration mutations so a concurrent settings, hardware, profile, model-selection or character-profile save cannot be lost during file replacement.
- [x] Hold the runtime lifecycle lock across restore's stopped-runtime check and file replacement; serialize Start/Stop transitions on the same lock so the runtime cannot start midway through recovery.
- [x] Add source-contract regression coverage for restore/configuration lock ordering and Start/Stop lifecycle serialization. Tests remain deferred to final validation; no deployment, merge to `main` or GitHub Actions.


### December 15, 2026 — Sidebar typography and top spacing refinement

- [x] Improve category heading readability with larger, heavier, higher-contrast labels across desktop and mobile navigation.
- [x] Increase fixed sidebar top clearance to separate the brand from the Overview group and prevent crowding.
- [x] Add UI source-contract coverage. Browser visual acceptance and automated regression execution remain pending; no deployment or merge to main.


### December 15, 2026 — Sidebar category hierarchy and indentation

- [x] Increase desktop category labels to a more prominent 0.88rem, heavier weight and clearer line spacing; slightly enlarge mobile category labels as well.
- [x] Indent each destination beneath its category heading on desktop and mobile, making the title-to-items hierarchy visually explicit without changing navigation behaviour.
- [x] Add source-contract regression coverage for the heading scale and nested indentation. Browser visual acceptance and automated regression execution remain pending; no deployment, merge to main or GitHub Actions.


### December 15, 2026 — Streamer.bot capability refresh collision fix

The dashboard had two top-level functions named `refreshCapabilities`. JavaScript function-declaration hoisting caused the later general product-capabilities implementation to replace the Streamer.bot discovery implementation, so the Streamer.bot status, commands and triggers never received their API response. Renamed the Streamer.bot function and all of its call sites, removed the duplicate startup invocation, and made empty inventories report an explicit zero count. Added a static regression contract; tests and browser acceptance remain in the final validation phase. No deployment, merge to `main` or GitHub Actions.


### December 16, 2026 — Addressed-reply prompt regression fixture

The sole failure in the 816-test regression run came from the test fixture recording historical chat messages with generation 0, while the runtime's current session generation had advanced. The production transcript writer correctly discarded those stale-generation messages, leaving only the current viewer message in the prompt. Updated the test to use runtime.session_generation for both history entries, preserving the intended check for speaker attribution and turn-taking while retaining the stale-session isolation guard. The corrected suite has not yet been rerun; shell syntax checks passed. No deployment, merge to main or GitHub Actions.


### December 16, 2026 — Headless runtime test data isolation

A follow-up run showed the addressed-reply prompt test still receiving unrelated transcript content. The shared `make_runtime()` fixture used the global system temporary directory, allowing persistent chat-history files from other tests and prior runs to contaminate the prompt window. Changed the fixture to allocate a unique temporary data directory per runtime instance. Combined with the active-session-generation correction, this isolates transcript and channel-digest state without weakening production stale-session protection. The suite has not yet been rerun; shell syntax checks passed. No deployment, merge to main or GitHub Actions.


### December 16, 2026 — Configuration overview operational redesign

Rebuilt Configuration overview from a raw diagnostic text dump into a responsive read-only control-centre summary. It now separates profile, inference/model, hardware allocation, browser-unsaved edits and reload-dependent settings; formats hardware values into labelled metrics; and links directly to the existing editor workspaces. A missing applied-hardware snapshot is presented as unknown rather than asserting that an apply is pending. Static UI regression contracts were extended; no tests, browser validation or deployment were performed for this change. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md) for acceptance tracking.

### December 16, 2026 — All-settings inventory categories always visible

- [x] Remove collapsible category accordions from the complete supported-settings inventory; render each category as a persistent heading.
- [x] Keep every matching setting card visible in responsive category grids, including after search filtering.
- [x] Preserve existing setting editors, runtime-default reset controls, read-only handling, save flow and inventory counts.
- [x] Add a static UI contract preventing the inventory from reverting to collapsed `<details>` sections. Automated tests and browser visual acceptance have not been run for this refinement; no deployment or merge to `main`.

### December 16, 2026 — Named character library and switching

- [x] Add a persistent server-side character library supporting up to 100 named profiles, with validated create, update, list, load and delete operations.
- [x] Add Character Identity controls to create a new saved character, load a selected character as active, update a saved entry, and delete a saved entry without deleting the active profile.
- [x] Preserve active-character version history when loading a saved character; keep the protected Number 5 core identity and safety guidance unchanged.
- [x] Add unit and static UI regression coverage for library operations and controls. Tests and browser acceptance have not been run; no deployment or merge to main.

### December 16, 2026 — Character profile import and export

- [x] Add a versioned, portable JSON character format with strict format/schema validation and normal profile validation on import.
- [x] Add selected-character export to a downloadable JSON file and import as a new saved character, without replacing the active character or overwriting existing entries.
- [x] Limit browser imports to 256 KB and audit import/export actions; retain the existing 100-character library limit.
- [x] Add round-trip, invalid-format and UI contract coverage. Tests and browser acceptance have not been run; no deployment or merge to main.



### December 16, 2026 — Character library import audit-event fix

Fixed the saved-character library failure reported during JSON import. The dashboard already implemented six audited library actions, but the audit logger's explicit allowlist omitted their event names and rejected the operation after the profile operation ran. Added the six known events and regression coverage while preserving rejection of unknown audit events. Operator rebuild and dashboard acceptance remain pending; no tests or deployment were run for this correction.


### December 16, 2026 — Character import button and duplicate detection

Replaced the faux import label with a proper dashboard secondary button. Import now validates the normalized character profile and compares its full content with existing saved entries before creating anything; duplicate detection ignores filenames and prevents identical content from being imported twice. Added regression coverage for duplicate rejection and distinct-content import. Tests and browser acceptance remain pending; no deployment or merge to main.


### December 16, 2026 — Sidebar label cleanup

Removed the redundant “LOCALCAST AI / CONTROL” decorative label above the dashboard navigation. The main LocalCast AI header branding remains; only the extra sidebar text was removed. Visual acceptance after rebuild remains pending. No tests or deployment were run.


### December 16, 2026 — Streamer.bot event category layout

Changed the event subscription category list to a single-column, full-width stack instead of placing category cards side by side. Existing per-category controls and collapsible behaviour are unchanged. Visual acceptance after rebuild remains pending; no tests or deployment were run.


### December 16, 2026 — Dashboard-wide single-column layout

Standardised dashboard grid layouts to one full-width column across workspaces, including Character Identity form fields and paired text areas. System panels and configuration overview grids now stack vertically as well. The event selector's intentional checkbox/event alignment is preserved. Visual acceptance remains pending; no tests or deployment were run.


### December 16, 2026 — Streamer.bot workspace presentation consistency

Standardised the Streamer.bot capabilities and guarded-action panels as ordinary, always-visible dashboard cards. The discovery inventory no longer folds out, and both panels now share the same heading and description hierarchy as neighbouring workspaces. Removed the obsolete accordion styling for these panels while retaining event-category disclosure controls and Prompt Laboratory effective-prompt disclosures. Added a static UI regression contract; test execution and browser visual acceptance remain pending.


### December 16, 2026 — Streamer.bot event categories always visible

Removed the final fold-out behaviour from the Streamer.bot workspace: event-source categories now render as ordinary stacked cards with the event count and all Subscribe/React controls visible. Category visibility preferences, event ordering, saved selections and independent subscription/reaction behaviour are preserved. The Streamer.bot capabilities and guarded-action panels are also always-visible cards. Prompt Laboratory effective-prompt disclosures remain unchanged. Static UI contract coverage was extended; tests and browser visual acceptance remain pending.


### December 16, 2026 — Hardware detection dashboard response fix

Fixed the Hardware & inference dashboard response parsing. The `/api/v1/hardware` endpoint wraps detected CPU, memory, GPU and recommendations in `hardware`, while desired/applied settings, selected-model metadata and warnings are top-level snapshot fields. The UI now reads each from the correct location, validates the response before rendering and reports incomplete data clearly. Added a static UI regression contract; tests and live hardware verification remain pending.


### December 16, 2026 — README documentation overhaul

Rewrote README.md into a readable public-facing guide with a contents list, clear Docker-first setup, separated legacy desktop path, concise workspace map, hardware/inference instructions, Streamer.bot connection, character and viewer-memory behaviour, security/network guidance, backup/restore, troubleshooting and developer test instructions. Removed stale product identity and mixed navigation references; retained compatibility-sensitive storage identifiers where they explain existing installations. V1.1 is clearly identified as development work, not a stable release. Command/UI verification and operator acceptance remain outstanding; no tests, deployment, main merge or GitHub Actions.


### December 17, 2026 — Legacy desktop/Tkinter retirement

- [x] Remove the obsolete interactive Linux desktop installer (`install.sh`), including its Tk/Tkinter, local virtual-environment and desktop-launch setup flow.
- [x] Remove the Tkinter GUI implementation, tooltip widget, desktop window class and all Tkinter imports/shims from `streamerbot_ai.py`; direct execution now exits with a clear retirement message.
- [x] Confirm the production Docker image and `requirements.txt` do not package or declare Tkinter; keep the browser/headless runtime as the only supported application path.
- [x] Retain `migrate-desktop.sh` as a one-time, source-preserving compatibility importer for legacy settings and optional GGUF files. It imports only validated preferences, does not transfer secrets/action permissions/desktop paths/GPU selections, and no longer injects the former hard-coded bot login or fixed GPU instructions.
- [x] Document the supported migration path and clarify that the importer is not an installer or desktop launcher.
- [x] Add source-level regression contracts for the removed GUI/imports, retired installer, Docker entrypoint boundary and retained migration path. Tests have not been run.
- [x] Migrate regression tests and required domain helpers away from `streamerbot_ai.py`; the module is now a notice-only retired entrypoint. Superseded and completed by the December 17, 2026 runtime-retirement and policy/test-migration entry below.
- [ ] Finish repository-wide stale-reference audit, migrate historical documentation where appropriate, and verify no unsupported desktop setup/launch instructions remain.
- [x] Preserve Docker data/model volume names and the existing desktop settings/model source files; no data deletion or volume rename is part of retirement.

**Status (updated December 17, 2026):** The desktop GUI, Tkinter imports, installer and separate compatibility runtime are retired. `streamerbot_ai.py` is a notice-only entrypoint; production runs through `webapp.py` and `headless_runtime.py`. Regression contracts and pure domain policies have been migrated. `migrate-desktop.sh` remains a one-time importer; it replaces destination settings, so back up existing Docker data first. Historical documentation/compatibility-key audit and all validation remain open.


### December 16, 2026 — Live read-only GPU monitoring

- [x] Add a separate GPU telemetry container with NVIDIA `utility` capability only, all-GPU visibility for NVML queries, no network access, read-only root filesystem and bounded CPU/memory.
- [x] Publish GPU utilisation, VRAM use, temperature and power telemetry approximately once per second into a dedicated host runtime directory; the backend mounts that directory read-only and validates UUIDs, numeric ranges and sample freshness.
- [x] Add a dashboard panel for every detected GPU, including devices not selected for inference; clearly distinguish inference-selected devices from monitor-only devices and mark missing/stale samples unavailable.
- [x] Keep every inventory GPU visible when the monitor has not started, a sample is stale, or an individual GPU sample is missing; show unavailable values rather than hiding the device or implying zero utilisation.
- [x] Bound telemetry values against known inventory (including VRAM capacity), ignore unknown GPU UUIDs and reject invalid/non-finite values; add regression coverage for unavailable, partial and stale samples. Tests remain unexecuted.
- [x] Keep GPU telemetry independent of inference GPU assignment. No GPU worker or additional inference workloads are included.
- [ ] Operator acceptance: confirm all host GPUs appear, metrics update while OBS is active, unselected GPUs remain unavailable to llama.cpp, and stale/missing telemetry is reported correctly. No tests, builds or deployment performed.

### December 16, 2026 — Configurable inference GPU assignment

- [x] Add host-side read-only NVIDIA inventory refresh (name, UUID, total/free VRAM); backend receives metadata only, never host GPU device access.
- [x] Add persisted GPU UUID selections with format, duplicate and host-presence validation; CPU-only is the safe default.
- [x] Add dashboard multi-GPU selection and explicit save/apply workflow.
- [x] Remove fixed GPU identity from Compose and example environment; generate a llama-only Compose override with exactly the selected UUIDs, or NVIDIA_VISIBLE_DEVICES=void for CPU mode.
- [ ] Complete static review and operator acceptance for multi-GPU inference, CPU-only mode, strict exclusion, migration and rollback. No tests or deployment performed.

### December 16, 2026 — Unified live operations dashboard

- [x] Add a dedicated Dashboard destination at the top of the dashboard navigation and make it the default landing workspace for a new browser session.
- [x] Consolidate LocalCast AI runtime state, llama.cpp readiness, Streamer.bot WebSocket connection/reachability, stream state, GPU telemetry, recent runtime logs and recent audit events in one read-only view.
- [x] Refresh operational status automatically and provide a manual refresh control without restarting services or changing configuration.
- [x] Add an authenticated dashboard snapshot API; bound audit-file reads, reject non-regular/symlink audit files, omit audit metadata and expose only timestamp/event names.
- [x] Add regression coverage for dashboard endpoint authentication and metadata-free audit activity.
- [ ] Operator acceptance: verify statuses update during connect/disconnect, chat/event activity appears in runtime logs, audit actions appear in the history, GPU telemetry matches the Hardware page, and the dashboard remains usable on desktop/mobile.
- [ ] Run the local regression suite when explicitly requested. No tests, builds, browser checks or deployment were performed for this change.

### December 16, 2026 — Unified live operations dashboard

- [x] Add a dedicated Dashboard destination at the top of navigation and make it the default landing workspace for a new browser session.
- [x] Consolidate application runtime state, llama.cpp readiness, Streamer.bot runtime connection and TCP reachability, stream state, GPU telemetry, recent runtime logs and recent recorded actions.
- [x] Refresh the operational view automatically and provide a manual refresh control without restarting services or changing configuration.
- [x] Add an authenticated dashboard snapshot API; bound audit-file reads, reject non-regular/symlink audit files, omit audit metadata and expose only timestamp/event names.
- [x] Add regression coverage for endpoint authentication, metadata-free audit output and dashboard UI contracts.
- [ ] Operator acceptance: verify statuses during dependency connect/disconnect, chat/event activity in runtime logs, audit actions in history, GPU telemetry consistency and desktop/mobile usability.
- [ ] Run local regression tests when explicitly requested. No tests, builds, browser checks or deployment were performed for this change.


### December 16, 2026 — Compose validation fix

- [x] Remove the empty `services.llama.environment` key from the Compose file. Docker Compose requires this field to be a mapping; the empty YAML value was parsed as null and blocked every Compose operation, including backend and GPU-monitor startup.
- [ ] Operator to rerun Compose validation and start the updated backend/GPU monitor. No tests, builds or deployment were run for this correction.


### December 16, 2026 — Dashboard refresh independent of optional setup panels

- [x] Start the authenticated live-dashboard snapshot request immediately after settings authentication, before awaiting the configuration overview or other optional workspace loads.
- [x] Keep the five-second dashboard refresh loop independent of optional panel failures; a configuration-overview error is reported to the console without invalidating an otherwise authenticated dashboard session.
- [x] Add a static UI regression contract for the refresh ordering, independent polling and isolated configuration-overview failure.
- [ ] Operator to rebuild and confirm live service/GPU values render and refresh in the browser. Automated regression execution and browser acceptance remain pending; no deployment or merge to main.

### December 16, 2026 — Header search placement

- [x] Move the existing **Search settings and controls** component into the main brand header, visually between the LocalCast AI tagline and the **SELF-HOSTED CONTROL CENTER** label.
- [x] Preserve the existing search input ID, result container, search behaviour and authentication/dashboard visibility; this is a layout-only move.
- [x] Make the header search expand across the available middle space on desktop and wrap beneath the brand row on narrower screens.
- [ ] Operator to verify the header alignment and search results on desktop, tablet and mobile after rebuilding. No tests, builds, browser checks or deployment performed.


### December 16, 2026 — LAN access warning placement

- [x] Move the LAN-mode security warning out of the floating/sticky dashboard notice area and anchor it at the upper-left of the application header.
- [x] Give the warning its own accessible status element, shown only after the dashboard confirms LAN access; preserve the full warning text and keep unrelated dashboard notices unchanged.
- [x] Keep the warning aligned with the header content and stack its label/message on narrow screens.
- [ ] Operator to verify the warning's placement and responsive layout in LAN mode, and confirm it is absent in token mode. No tests, builds, browser checks or deployment performed.

### December 16, 2026 — LAN-mode live dashboard session handling

- [x] Treat an explicitly detected LAN session as an authenticated dashboard session even though it intentionally has no bearer token.
- [x] Allow the live operations snapshot, five-second dashboard refresh, GPU telemetry polling and runtime event stream to operate in LAN mode while preserving token checks for token mode.
- [x] Centralise the session check so the dashboard does not silently remain in its initial “Checking…” state solely because LAN access has no token.
- [ ] Operator to rebuild and confirm service, Streamer.bot, stream and GPU values populate in LAN mode. No tests, builds, browser checks or deployment performed.

### December 16, 2026 — Remove redundant header status label

- [x] Remove the **SELF-HOSTED CONTROL CENTER** label and its decorative status indicator from the brand header; the LocalCast AI identity and tagline already establish the product context.
- [x] Preserve the header search, brand lockup and LAN access warning.
- [ ] Operator to verify header spacing on desktop and mobile after rebuilding. No tests, builds, browser checks or deployment performed.


### December 17, 2026 — Dashboard bot activity timeline

- [x] Replace the dashboard's misleading **Recent recorded actions** panel with a dedicated **What happened** bot-activity timeline sourced from live runtime activity, not the administrative audit log.
- [x] Record timestamped, bounded entries for incoming Streamer.bot events, chatter messages, messages that address the bot, replies sent to chatters and successful event reactions. Keep viewer message contents out of the timeline.
- [x] Expose the newest 80 activity entries in the authenticated dashboard snapshot and render newest first with timestamps; retain the separate runtime diagnostic log.
- [x] Add regression coverage for activity entry shape/bounds and the dashboard's bot-activity data source. Tests, browser checks and live event acceptance have not been run.
- [ ] Operator to verify follows/subscriptions/other enabled events, chatter messages, bot mentions, successful replies and event reactions appear with accurate timestamps in the dashboard. No deployment or merge to `main`.


### December 17, 2026 — Remove floating status notice bar

- [x] Remove the sticky/floating panel presentation from the dashboard's shared `#notice` status element; it was creating an empty horizontal bar above workspace content.
- [x] Hide the notice completely while empty and render non-empty status/error feedback as ordinary inline text without a fixed position, panel background, border, shadow or backdrop blur.
- [x] Preserve the existing accessible live-status element and all JavaScript feedback assignments so errors and action confirmations remain available.
- [x] Add a static UI contract preventing the floating notice treatment from returning. Tests and browser visual acceptance have not been run; no deployment or merge to `main`.


### December 17, 2026 — Match bot activity timeline panel styling

- [x] Apply the same dark inset log surface used by **What the bot is doing** to the **What happened** activity timeline, including its background, border, rounded corners, padding, scroll bounds and minimum height.
- [x] Preserve the timeline's existing grid rows, timestamps, responsive layout and empty state.
- [x] Add a UI contract to keep both dashboard activity panels visually consistent. Tests and browser visual acceptance have not been run; no deployment or merge to `main`.


### December 17, 2026 — Rename event workspace and add per-event reaction guidance

- [x] Rename the Streamer.bot sidebar destination and workspace heading to **Events & reactions**, matching its actual purpose rather than presenting it as connection-only settings.
- [x] Add optional owner-written reaction guidance beneath each event's **React** checkbox; the editor is visible only while that event is selected to react.
- [x] Persist guidance per event source/name, validate its JSON structure and 500-character per-event limit, and apply it to the next matching event without changing subscription selection.
- [x] Keep the existing built-in event intent, factual grounding, rate limits, master reaction switch and safety boundaries; custom guidance is subordinate to event facts and safety rules.
- [x] Add UI, settings-validation and runtime prompt regression coverage. Tests and browser visual acceptance have not been run; no deployment or merge to `main`.


### December 17, 2026 — Keep event reactions dynamically generated

- [x] Explicitly prohibit fixed/prewritten/fill-in-the-blank reaction templates in the event-generation prompt.
- [x] Require each reaction to be composed afresh from the current event and its actual details, naturally varying its wording and angle without recycling prior reactions.
- [x] Clarify that per-event owner instructions define intent and style, not copy to quote; the local model continues to generate the final message at runtime.
- [x] Add regression assertions for dynamic, non-template generation. Tests and live model behaviour have not been run/verified.


### December 17, 2026 — Prefill suggested guidance for every reacting event

- [x] Prepopulate every event's reaction editor with event-aware suggested guidance, including a safe generic fallback for event types without a specialised suggestion.
- [x] Seed missing suggestions into the per-event guidance setting so they are included when settings are saved; preserve any owner-customised guidance on subsequent loads.
- [x] Make clear in the UI that suggestions guide style/intent only and the local model still generates a fresh, unique response for each event.
- [x] Add UI contract coverage for suggestion prefill, persistence and dynamic generation messaging. Tests and browser acceptance have not been run.


### December 17, 2026 — Ensure every live Streamer.bot catalog event has suggested reaction guidance

- [x] Generate a prefilled suggestion for every event returned by the connected Streamer.bot GetEvents catalog, rather than relying on a finite hard-coded event list.
- [x] Expand specialised guidance across community, support, stream lifecycle, production/OBS, moderation, private messages, chat, commands and system-status event families.
- [x] Give every remaining/future catalog event a source-and-event-name-specific instruction with factual grounding and a silence-when-inappropriate safeguard; mirror the same policy in runtime generation.
- [x] Add regression coverage for unknown/future catalog events. Exact coverage is dynamic against the connected GetEvents catalog; tests and live Streamer.bot acceptance remain unrun.

### December 17, 2026 — Guarantee reaction suggestions are actual editable text

- [x] Assign suggested event instructions to the textarea value (never merely its placeholder), including when a previously saved value is empty or whitespace-only.
- [x] Clarify in the UI that suggestions are prefilled editable text; owners can edit or remove them.
- [x] Strengthen the UI contract to reject placeholder-only suggestions. Automated tests and browser acceptance remain unrun.

### December 17, 2026 — Dedicated UI roadmap

- [x] Create [`ROADMAP_UI.md`](ROADMAP_UI.md) as the dedicated ordered plan for the dashboard-wide UI improvements identified in the source review. Work will be implemented and accepted one item at a time; the new roadmap's individual work items remain open.

- [x] Align the UI contract fixture with the extracted asset files and event-guidance module; execution remains pending. [`ROADMAP_UI.md`](ROADMAP_UI.md).


### December 17, 2026 — Restore and strengthen global settings search

- [x] Expand indexing beyond explicit `label[for]` pairs to include wrapping labels, accessible names, titles, placeholders, control text, IDs, workspace names and described-by text.
- [x] Include relevant buttons and controls across all workspaces while excluding hidden input fields and duplicate IDs.
- [x] Improve dropdown stacking, single-column result layout, long-label wrapping and keyboard navigation (Arrow Down / Escape).
- [x] Add source-level UI contract coverage for the search index and keyboard behaviour.
- [ ] Operator/browser acceptance: verify searches for visible labels, nested controls, buttons, settings descriptions and no-result queries at desktop/tablet/mobile widths. No tests, builds, deployment or GitHub Actions run.


### December 17, 2026 — Headless runtime extraction (continued)

- [x] Extract word-aware bounded chat-message chunking into `chat_message_utils.py`; keep a temporary compatibility wrapper while production callers are migrated.
- [x] Move the pure, secret-conscious Streamer.bot capability dashboard formatter into `streamerbot_diagnostics.py`; keep a temporary compatibility wrapper for callers not yet migrated.
- [x] Migrate the focused chunking and capability-formatting unit tests to import the headless modules directly, removing those tests' dependency on `streamerbot_ai.py`.
- [x] Complete the planned pure protocol, prompt, event and viewer-domain extraction and migrate dependent tests; the remaining separate compatibility runtime was retired in the December 17 runtime-retirement entry below.
- [ ] Full regression suite and local runtime acceptance remain unrun; no builds, deployment, merge to `main` or GitHub Actions.


### December 17, 2026 — Global search rebuilt around workspace context

- [x] Replace label-only indexing with a workspace-aware index of setting controls, native associated labels, nested labels, panel headings and contextual descriptions.
- [x] Navigate directly to the matching panel and focus the matching control; panel-only matches open the relevant workspace section.
- [x] Add listbox/option semantics, outside-click dismissal, Escape-to-clear, Arrow Down/Up result navigation and explicit no-results feedback.
- [x] Add source-level UI contract coverage. This corrects the earlier search expansion, which remained too dependent on control-only metadata.
- [ ] Browser acceptance with real settings queries and navigation remains outstanding. No tests/build/browser checks run.


### December 17, 2026 — Search indexing completeness correction

- [x] Remove the requirement for a control HTML id: search now indexes labelled and accessible inputs, selects, textareas, buttons and role=button controls whether or not they have IDs.
- [x] Match every query word independently against the control's own label, accessible name, description, title, placeholder, name/id and workspace heading.
- [x] Fall back to a workspace-level result when matching text is present in panel copy but not an individually labelled control.
- [x] Preserve direct navigation/focus, keyboard result traversal and no-results feedback. Browser verification remains outstanding; no tests/builds run.


### December 17, 2026 — Global search rebuilt end-to-end

- [x] Replace the incremental search patchwork with a single ranked index over all workspace panels and their controls.
- [x] Normalize Unicode and punctuation; require every query term and rank exact/leading/word-boundary matches above broad matches.
- [x] Resolve labels through native label associations, explicit `for` labels, wrapping labels, accessible names, titles and placeholders.
- [x] Open results through the actual workspace navigation link, then scroll/focus the matched control; avoid relying on guessed tab/panel state transitions.
- [x] Rebuild dropdown markup/styling with explicit hidden-state handling, ranked result rows, context labels, keyboard selection and live no-results feedback.
- [ ] Browser verification against real workspace controls remains required. Automated tests/builds have not been run.


### December 17, 2026 — Documentation and retirement follow-through

- [x] Correct stale README navigation instructions to the current **Events & reactions** workspace name.
- [x] Clarify that `streamerbot_ai.py` is a notice-only retired entrypoint, not an application runtime, and explain the safe one-time data migration boundary.
- [x] Migrate remaining callers and pure runtime helpers; `streamerbot_ai.py` is now a notice-only retired entrypoint. Browser and automated validation remain deferred by operator instruction.


### December 17, 2026 — Search controller modularisation

- [x] Move global settings/workspace search out of the monolithic dashboard controller into `web/assets/js/settings-search.js`.
- [x] Keep navigation ownership in the dashboard controller and inject the existing workspace navigation callbacks into the search module.
- [x] Load the search module explicitly before the dashboard controller and document the asset boundary.
- [ ] Browser and automated validation remain postponed; do not mark search accepted until the operator resumes testing.


### December 17, 2026 — Search presentation isolated

- [x] Move global search dropdown and result-row styling into `web/assets/css/settings-search.css`, loaded after the shared application stylesheet.
- [x] Remove the duplicate/overlapping search-results declarations from the main stylesheet and update asset documentation and source contracts.
- [ ] CSS cascade consolidation outside the search component remains implementation work; visual acceptance remains postponed.

### December 17, 2026 — Addressed-chat trigger policy extraction

- [x] Move exact bot-mention and reply-target trigger decisions into `chat_trigger_policy.py`, separate from queue management and stateful runtime effects.
- [x] Preserve exact mention-token matching, reply-target fallback, bot-reply triggering and viewer-reply activity classification; keep compatibility helpers available.
- [x] Add focused trigger-policy contract coverage without executing it.
- [x] Complete the planned deterministic event/lifecycle policy extraction and retire the separate compatibility runtime. Stateful event lifecycle and reply-queue ownership remain in `headless_runtime.py` by design; no further mechanical extraction is planned.

### December 17, 2026 — Stream-session lifecycle extraction

- [x] Move the compatibility runtime's stream-session reset and transport-disconnect coordination into `stream_session_lifecycle.py`; keep queue invalidation owned by the runtime.
- [x] Move the Docker production runtime's transient stream-context reset into `headless_stream_lifecycle.py`; preserve its existing lock and optional conversation-clear behaviour.
- [x] Add focused lifecycle contract coverage for both runtime layers without executing it.
- [x] Superseded by the later Headless connection transition policy, Production event-route policy and Runtime policy extraction entries below. Pure transition/route decisions are extracted; generation checks, queue drains and connection-generation guards intentionally remain runtime-owned.

### December 17, 2026 — Headless connection transition policy

- [x] Extract the pure connection-status decision from `HeadlessChatbotRuntime._connection_status` into `headless_connection_policy.py`.
- [x] Preserve exact Connected handling, ordinary disconnect detection, and reconnecting invalidation even when the transport has already cleared its connected flag.
- [x] Keep generation guards, lock ownership, capability invalidation, queue drains, context reset, refresh and status callbacks in the runtime.
- [x] Add focused transition contract coverage without executing it.
- [x] Superseded by the later production event-route, event-context, stable event identity and transcript policy extractions below. Stateful event-consumer and queue side effects intentionally remain runtime-owned.

### December 17, 2026 — Production event-route policy

- [x] Extract the Docker runtime's pure event-route classification into `headless_event_policy.py`.
- [x] Preserve offline-test lifecycle precedence, online/offline lifecycle precedence, case-insensitive event matching and the special offline data-type route.
- [x] Keep queue consumption, deduplication, generation guards, stream state changes, queue drains, context updates, reactions and chat processing in the production runtime.
- [x] Add focused route contract coverage without executing it.
- [x] Superseded by the later production event-route, event-context and stable event identity policy extraction entries below; mutable dispatch and lifecycle orchestration remain in the runtime.

### December 17, 2026 — Production chat payload parser

- [x] Extract message text, reply metadata and chatter-object fallback parsing into `headless_chat_payload.py`.
- [x] Preserve Streamer.bot field precedence and whitespace normalization.
- [x] Keep internal/test filtering, session checks, activity tracking, viewer memory, transcript persistence and reply queueing in the runtime.
- [x] Add focused payload contract coverage without executing it.
- [x] Superseded by the later Production chat payload parser and Production chat identity and reply-aware triggers entries below; stateful orchestration remains runtime-owned.

### December 17, 2026 — Production chat identity and reply-aware triggers

- [x] Extract configured bot-login and chatter login/display-name normalization into `headless_chat_identity.py`; do not invent a bot account when the setting is empty.
- [x] Reuse the addressed-chat policy in the production runtime so exact bot mentions and explicit replies to the configured bot both trigger a response.
- [x] Keep self-message filtering, viewer-memory privacy gates, session checks, activity recording and bounded reply queueing in the runtime.
- [x] Add identity normalization contracts; existing chat-trigger contracts cover reply-to-bot and reply-to-viewer distinctions. Tests remain unexecuted.
- [x] The planned deterministic chat payload/identity/trigger extraction and legacy persona cleanup are recorded as complete in the later entries below. The separate repository-wide historical-reference audit remains open.

### December 17, 2026 — Legacy identity and persona cleanup

- [x] Replace the default structured character identity with an owner-defined `Companion` profile; remove the fixed Number 5 identity claims from profile guidance and production transcript labels.
- [x] Remove legacy Number 5 wording from production and compatibility runtime prompts/logs, setup overview, API health identity, command-client output and README troubleshooting.
- [x] Make `Balanced companion` the neutral default personality preset and remove the old film-inspired preset from current choices; migrate existing saved `Johnny 5-inspired` settings to `Balanced companion` when loaded.
- [x] Keep upgrade-sensitive Docker/container/volume identifiers and the legacy `SAINT_API_URL` / `SAINT_API_TOKEN` environment variables as compatibility surfaces; the command client now prefers `LOCALCAST_API_URL` / `LOCALCAST_API_TOKEN`.
- [x] Update profile, settings-migration and setup-wizard contract coverage without executing it.
- [ ] Continue repository-wide legacy-reference review and compatibility cleanup. Tests, builds, browser checks and deployments remain postponed.


### December 17, 2026 — Dashboard identity and command-client consistency

- [x] Remove the retired character name and film-inspired preset from dashboard markup, tooltips, memory labels, profile examples/reset defaults, backup guidance and event-reaction suggestions.
- [x] Correct the dashboard preset fallback to `Balanced companion`, matching the settings schema; remove the obsolete preset values from the UI handler so the dashboard cannot submit a retired option.
- [x] Rename the exported analytics CSV to LocalCast AI branding while retaining browser storage keys and Docker/container/volume identifiers that are required for existing installations.
- [x] Document the optional command client's preferred `LOCALCAST_API_URL` / `LOCALCAST_API_TOKEN` variables and legacy fallback names.
- [ ] Continue auditing compatibility identifiers and remaining operator-facing surfaces. No tests, builds, browser checks or deployments were run.

### December 17, 2026 — Legacy compatibility cleanup follow-through

- [x] Normalise the retired desktop personality preset to `Balanced companion` during the one-time desktop settings import; unsupported preset values are discarded.
- [x] Remove the obsolete film-reference selector, recent-reference state and prompt injection from the production headless runtime; keep the owner-configured character profile as the sole persona source.
- [x] Rename the web application logger to `localcast-ai-web`.
- [x] Add source-contract coverage for migration normalisation, removal of the production film-reference path and logger identity. Tests remain unexecuted.
- [ ] Continue reviewing compatibility-only modules and infrastructure identifiers; retain identifiers required for existing Docker volumes/containers until a deliberate migration path exists. Testing, builds and browser checks remain postponed.

### December 17, 2026 — Personality settings consistency correction

- [x] Remove a duplicated `Balanced companion` value from the dashboard's personality-preset allowlist so the UI schema has exactly the two supported choices.
- [x] Replace retired `nr5` sample bot logins in setup-wizard contract fixtures with a neutral LocalCast example.
- [x] Add an unexecuted UI contract that keeps dashboard preset choices aligned with the current settings schema.
- [ ] Continue source-level schema and compatibility review. Testing remains postponed.

### December 17, 2026 — Production event-context policy extraction

- [x] Move event-family categorisation, allowlisted event-detail extraction/sanitisation and OBS scene-name parsing into the pure `headless_event_policy.py` module.
- [x] Keep runtime compatibility wrappers so existing call sites and orchestration remain unchanged while the production runtime delegates the decisions.
- [x] Add contract coverage for category mapping, allowlist boundaries, URL/email sanitisation, output bounds and nested OBS scene fields. Tests remain unexecuted.
- [ ] Continue separating pure event interpretation from stateful event orchestration without moving queue, lock, generation or send side effects out of the runtime.

### December 17, 2026 — Stable event identity policy extraction

- [x] Move stable provider event/message ID selection and SHA-256 identity construction into the pure production event policy module.
- [x] Keep the timed deduplication cache, expiry, capacity bound and lock inside the runtime; runtime delegates only the stable-key decision.
- [x] Add unexecuted contracts for nested provider IDs, case-normalised identity, distinct IDs, invalid IDs and text-only events.
- [ ] Continue separating pure interpretation from stateful event orchestration; preserve the current deduplication timing and generation guards. Testing remains postponed.

### December 17, 2026 — Stream topic privacy policy extraction

- [x] Move deterministic stream-topic extraction and sensitive-pattern rejection into `headless_stream_context.py`.
- [x] Preserve existing token rules and keep topic counters, configured topic limits, locks and session-generation checks in the runtime.
- [x] Include the new module in the backend Docker image and add unexecuted contracts for private-data rejection, proper-name filtering, uniqueness and output bounds.
- [ ] Continue separating pure context interpretation from stateful stream-memory management. Testing and image builds remain postponed.

### December 17, 2026 — Event reaction guidance policy extraction

- [x] Move the event-name-specific reaction instruction catalogue into `headless_event_policy.py`; keep a stable runtime wrapper for existing callers.
- [x] Preserve guidance for community events, stream lifecycle, OBS/production, moderation, private messages, commands and unknown events.
- [x] Add unexecuted contracts for event-specific guidance and privacy/moderation safeguards.
- [x] Superseded by the later Event reaction guidance policy extraction entry below; model calls, session checks and send decisions remain runtime-owned.

### December 17, 2026 — Chat transcript policy extraction and image dependency repair

- [x] Extract transcript size/retention bounds, record shaping and JSONL tail decoding into `headless_chat_history.py`.
- [x] Keep filesystem access, symlink protections, rotation, retention deletion, session-generation checks, locking and channel-continuity updates in the runtime.
- [x] Add unexecuted contracts for bounds, malformed records, role filtering, content limits and record shaping.
- [x] Add the new module and the existing production policy modules imported by the runtime to the backend Docker source-copy list.
- [x] Superseded by the later Chat transcript policy and transcript diagnostics extraction entries below. Secure filesystem operations and runtime state ownership intentionally remain in the runtime.

### December 17, 2026 — Runtime policy and dashboard interaction completion pass

- [x] Extract bounded integer-setting validation into `headless_runtime_policy.py`; keep the runtime wrapper and add unexecuted contracts.
- [x] Extract reply-target login normalization into `headless_chat_identity.py` and safe stream-event label normalization into `headless_stream_context.py`; add unexecuted contracts.
- [x] Include the new production runtime policy module in the backend Docker source list.
- [x] Add a shared accessible confirmation dialog for consequential dashboard actions, replace simple native confirmation calls, and require explicit confirmation before deleting viewer memory.
- [x] Add missing accessible names to key model/search/configuration controls, polite atomic semantics to manually updated status regions, and clarify owner-controlled companion identity in setup/editor copy.
- [x] Replace retired prototype identifiers in the production runtime test fixture.
- [x] Historical status superseded: compatibility-runtime retirement and the planned pure-domain extraction are complete. Remaining implementation debt is stylesheet cascade consolidation and the broader historical-reference/compatibility-key audit; all validation and operator acceptance remain postponed.

### December 17, 2026 — Runtime helper extraction and Docker dependency closure

- [x] Extract bounded integer-setting validation into `headless_runtime_policy.py`, reply-target login normalization into `headless_chat_identity.py`, and stream-event label sanitization into `headless_stream_context.py`.
- [x] Add unexecuted contracts for each extracted helper.
- [x] Add `headless_runtime_policy.py` and the transitive `chat_routing.py` dependency required by `chat_trigger_policy.py` to the backend Docker source-copy list.
- [x] Historical status superseded: the separate compatibility runtime is retired and planned pure-domain extraction is complete. Cautious CSS cascade cleanup remains open; validation, image builds, browser checks and operator acceptance remain postponed.

### December 17, 2026 — Legacy fixture identity cleanup

- [x] Replace retired prototype login/name strings in the remaining compatibility event/lifecycle test fixtures with a neutral LocalCast bot login.
- [x] Retire the separate compatibility runtime. Preserve historical Docker data/model volume identifiers and other upgrade-sensitive names until a separately designed, non-destructive migration is justified. No tests or deployments were run.

### December 17, 2026 — Headless policy reuse and stylesheet repair

- [x] Delegate production headless proactive-message eligibility to the shared pure proactive policy; preserve runtime ownership of queues, connection state, quiet-time measurement and worker scheduling.
- [x] Include the shared proactive policy in the backend image source list.
- [x] Repair a dangling `.header-search` selector that accidentally swallowed the following desktop main-layout selector; add a source contract to prevent regression.
- [x] Remove remaining retired prototype identity/model/thread labels from the headless runtime contract fixtures.
- [x] Complete compatibility test/policy migration and retire the legacy class; the module is notice-only. CSS cascade consolidation and all visual/automated acceptance remain postponed.
- [x] Add an unexecuted source contract that keeps the headless runtime's pure policy modules and transitive chat-routing dependency in the production Docker image.

### December 17, 2026 — Legacy runtime retirement and policy/test migration

- [x] Retire the unused 2,000+ line `streamerbot_ai.py` compatibility runtime; retain only a clear retired-entrypoint notice. The supported runtime remains `webapp.py` plus `headless_runtime.py`.
- [x] Remove the obsolete legacy lifecycle test suite after confirming its production lifecycle scenarios are covered by the headless runtime contract suite; remove remaining test imports of the retired class.
- [x] Move event classification, privacy-safe event summaries, chat eligibility, reply targeting and event tally contracts onto their dedicated pure policy modules.
- [x] Remove the orphaned community-milestone setting and stale tests: no production runtime, API or dashboard consumed this unsupported compatibility-only surface.
- [x] Reuse the shared word-aware chat chunker in the headless runtime and include `chat_message_utils.py` in the Docker image.
- [x] Update the README to describe the retired entrypoint accurately; preserve one-time settings/model migration and legacy Docker data identifiers.
- [ ] Complete the non-destructive Docker container/volume naming migration design and careful CSS cascade consolidation. All automated validation, builds, browser acceptance and deployment remain postponed.
- [x] Add source contracts ensuring the retired module stays a notice-only entrypoint and README migration guidance does not resurrect it as a runtime.
- [x] Add a repository-wide source contract preventing Python production modules from importing the retired desktop runtime.

### December 17, 2026 — Docker identity transition

- [x] Rename the Compose backend and inference containers to `localcast-ai-web` and `localcast-ai-llama`.
- [x] Update startup and inference health checks to use the new container names.
- [x] Update the release updater to recognise either the new backend name or the legacy backend name before replacement, while health-checking the new service after Compose recreation.
- [x] Preserve `nr5-data` and `nr5-models` named volumes and the `nr5-internal` network key to avoid creating empty storage or copying large model files during upgrade.
- [x] Document the storage compatibility boundary and add unexecuted source contracts for container/volume naming and updater fallback.
- [ ] CSS cascade consolidation remains open until the cascade can be reviewed in the actual desktop/tablet/mobile layouts; testing and browser acceptance remain postponed by instruction.

### December 17, 2026 — Dashboard announcement consistency

- [x] Route all 209 ID-addressed dashboard status text assignments through the shared accessible announcement helper.
- [x] Move event-catalog filter/bulk-action and connection-state feedback onto the same announcement path.
- [x] Add atomic polite announcements while excluding rapidly changing download progress and GPU telemetry from additional announcements.
- [x] Add source-contract coverage for the shared status-rendering boundary; tests remain unexecuted.
- [ ] Continue remaining non-ID-addressed result/validation renderer review. CSS cascade consolidation and all visual/keyboard acceptance remain open; no tests, builds or browser checks were run.

### December 17, 2026 — Status migration source review

- [x] Route 209 ID-addressed dashboard status assignments through the shared announcement helper with statement-boundary-aware source rewriting.
- [x] Migrate event-catalog and connection-state status renderers; keep high-frequency GPU telemetry and model-download progress out of additional live announcements.
- [x] Source-inspect visible static controls; the only controls without explicit labels are hidden JSON backing textareas.
- [ ] Disabled-control explanation, contrast, semantic and browser/keyboard acceptance remain open. No tests, builds or browser checks were run.

### December 17, 2026 — Disabled-control guidance

- [x] Add an adjacent explanation for unavailable CUDA inference and the automatic-tuning lock on manual hardware controls.
- [x] Label disabled Streamer.bot actions as disabled and provide the reason in the option title.
- [x] Add unexecuted source contracts for both explanations.
- [ ] Continue remaining disabled-control, semantic, contrast and browser/keyboard acceptance review. No tests or builds were run.

### December 17, 2026 — Safe stylesheet token migration

- [x] Replace 16 exact repeated surface/accent/status colour literals with their identical existing design-token references.
- [x] Preserve CSS rule order, specificity, media queries and computed colour values.
- [ ] Differing selector override chains remain open for visual acceptance; no broad cascade rewrite was attempted without browser review.

### December 17, 2026 — Announcement and hardware control refinements

- [x] Avoid repeated identical screen-reader announcements during periodic dashboard refreshes.
- [x] Keep rapidly refreshed GPU telemetry visible without treating its summary as a live announcement.
- [x] Keep CUDA unavailable until hardware discovery confirms a supported GPU and explain why controls are locked.
- [x] Add source-contract coverage; no tests or browser checks were run.

### December 17, 2026 — Production runtime decomposition boundary

- [x] Complete extraction of deterministic event interpretation, chat payload/identity/trigger policy, stream-context filtering, transcript shaping, connection classification, lifecycle reset, bounded settings and proactive eligibility used by the production runtime.
- [x] Retire the separate legacy compatibility runtime and migrate its remaining policy contracts to the supported headless runtime/policy modules.
- [x] Keep session generations, mutable caches, locks, bounded queues, secure filesystem operations, network requests, inference orchestration and outbound delivery inside headless_runtime.py; these are stateful ownership boundaries, not candidates for mechanical extraction.
- [x] Close further runtime splitting as an implementation task unless a new deterministic policy with a clear contract is identified. No tests, builds or live checks were run.

### December 17, 2026 — Status renderer and narrow navigation follow-up

- [x] Route llama readiness text through the shared helper without adding a live region to its periodically refreshed value.
- [x] Keep aggregate GPU telemetry out of live announcements while retaining visible per-device values.
- [x] Record the existing narrow-screen category navigation as source-complete; responsive browser acceptance remains pending.

### December 17, 2026 — Disabled model/setup action guidance

- [x] Link the disabled GGUF download button to its explanation, including private-repository restrictions and active-download state.
- [x] Link setup completion/reopen actions to the current setup status.
- [x] Link manual hardware controls to the automatic-tuning/CUDA availability explanation.
- [x] Add source-contract coverage; no tests or browser checks were run.
- [ ] Remaining disabled-state, semantic, contrast and keyboard/browser acceptance remains open.

### December 17, 2026 — Docker naming contract coverage

- [x] Add source contracts for Compose container names, startup/inference health-check references, release-updater legacy fallback and preserved persistent volume keys.
- [x] Keep contract execution postponed with the rest of the test suite.

### December 17, 2026 — GGUF disabled-action description wiring

- [x] Add the visible element referenced by the GGUF download button and keep its reason text current as repository/file/download state changes.
- [x] Add source-contract coverage; test execution remains postponed.

### December 17, 2026 — Connection status announcement deduplication

- [x] Suppress repeated unchanged connection-state announcements as well as unchanged ID-addressed status messages.
- [x] Preserve status text, semantic role, tone class and atomic polite announcement when the state actually changes.
- [x] Add an unexecuted source contract for unchanged connection-state suppression.


### December 17, 2026 — Settings search stylesheet consolidation

- [x] Consolidate the repeated search-results dropdown declarations into one authoritative header-scoped rule while preserving the generic fallback sizing, hidden-state handling, result-row styling and responsive cascade order.
- [x] Remove the redundant duplicate hidden-state declaration; retain the distinct base and header-specific sizing rules because they serve different scopes.
- [ ] Broader application stylesheet override consolidation and visual acceptance remain open. No tests, builds, browser checks or deployments were run.


### December 17, 2026 — Model download disabled-state guidance

- [x] Recompute the disabled-download explanation on every download-state refresh so a completed/cancelled download cannot leave the stale “already in progress” instruction behind.
- [x] Keep distinct guidance for active downloads, missing repository/file selection, private repositories and a ready public GGUF selection; add an unexecuted source contract.
- [ ] Remaining disabled-state, result/validation/loading, accessibility and visual acceptance reviews remain open. No tests, builds, browser checks or deployments were run.


### December 17, 2026 — Advanced settings disabled-state explanations

- [x] Add an adjacent, programmatically associated explanation when a supported setting is read-only and direct the operator to its Streamer.bot workspace.
- [x] Explain when a setting is temporarily disabled because a pending reset will restore its runtime default on save; keep the explanation and disabled state synchronised when toggled.
- [x] Add source-contract coverage. Tests, builds, browser checks and deployments remain postponed.

### December 17, 2026 — Runtime retirement documentation reconciliation

- [x] Correct the development guide: `streamerbot_ai.py` is a notice-only retired entrypoint, not a headless compatibility runtime; the supported runtime is `webapp.py` plus `headless_runtime.py`.
- [x] Remove stale compatibility-runtime wording from the development guide and keep the supported runtime component description aligned.
- [ ] The remaining repository-wide historical-reference audit is still open; do not infer that every old roadmap entry or archived note has been reconciled. Testing, builds, browser checks and deployment remain postponed.

### December 17, 2026 — Event reaction dependency guidance

- [x] Add an adjacent, visible explanation when React is unavailable because Listen is off for that event; keep it hidden once Listen is enabled.
- [x] Add source-contract coverage for the dependency explanation and its state synchronisation. Tests and browser acceptance remain postponed.

### December 17, 2026 — Historical source-audit retirement correction

- [x] Correct the source-audit document's retirement banner: `streamerbot_ai.py` is notice-only, and the old compatibility-runtime/test migration is complete.
- [x] Add a source contract preventing the audit banner from regressing to the obsolete compatibility-runtime description.
- [x] Reconcile earlier unchecked compatibility-retirement items with the later completed runtime-retirement entry; keep the broader historical-documentation and upgrade-key audit open.
- [ ] Historical findings inside the audit remain historical; finish the wider repository documentation and compatibility-key review. Tests, builds, browser checks and deployments remain postponed.

### December 17, 2026 — Event catalogue filter state synchronisation

- [x] Reapply the event catalogue filters when an individual Listen checkbox changes, so the Enabled-only view and its live result count do not become stale after a user toggles an event.
- [x] Add a source-contract assertion for the refresh path. Automated and browser validation remain postponed.

### December 17, 2026 — Historical audit note cleanup

- [x] Remove duplicated retirement wording from the source audit header while keeping the former desktop findings clearly marked as historical.
- [x] Keep the current supported runtime and retained one-time migration helper documented accurately. No tests or builds were run.

### December 17, 2026 — Companion verification documentation alignment

- [x] Replace obsolete bundled-character/film-memory steps in the development verification guide with checks for the owner-configured companion profile, supported personality presets and persistence boundaries.
- [x] Update the active non-blocking model-quality roadmap wording to evaluate the configured companion profile rather than the retired prototype identity.
- [x] Add an unexecuted documentation contract to prevent the retired verification recipe from returning. No tests, builds, browser checks or deployments were run.

### December 17, 2026 — Defensive event-guidance input handling

- [x] Normalize missing or non-string event names before generating default event descriptions or reaction guidance, preventing malformed/partial discovery data from throwing during UI rendering.
- [x] Add an unexecuted UI source contract for the input normalization. No tests, builds, browser checks or deployments were run.

### December 17, 2026 — Waitress migration audit reconciliation

- [x] Reconcile the code audit with the already-implemented production Waitress WSGI listener, bounded worker configuration and pinned dependency; remove the obsolete claim that replacing `http.server` is still an implementation task.
- [x] Add an unexecuted documentation contract. WSGI regression coverage exists but remains unrun; target-host deployment and network-boundary verification remain open. No tests, builds, browser checks or deployments were run.

### December 17, 2026 — Backlog reconciliation against current implementation

- [x] Close duplicated legacy-runtime decomposition follow-ups that were superseded by the completed retirement: `streamerbot_ai.py` is notice-only, and the supported `webapp.py` / `headless_runtime.py` path has no imports of it. The entrypoint is intentionally retained to explain the retirement to old invocations.
- [x] Close the event-catalogue implementation item: source/event search, source filtering, enabled-only filtering, source-grouped cards and confirmed source-scoped Listen to all / Stop all controls are already implemented; bulk actions preserve React choices and guidance.
- [ ] Automated, browser, keyboard/screen-reader and operator acceptance remain postponed. No tests, builds, browser checks, deployments or GitHub Actions were run.


### December 17, 2026 — Stream startup regression from retired context state

- [x] Remove the obsolete `recent_movie_reference_keys` reset from `headless_stream_lifecycle.py`; the retired movie-reference subsystem no longer exists in `HeadlessChatbotRuntime`.
- [x] Add an unexecuted runtime regression contract covering stream-local reset state and the removed attribute.
- [ ] Rebuild/restart and verify automatic chatbot startup only after the operator resumes runtime validation. No tests, builds, browser checks or deployments were run for this source correction.


### December 17, 2026 — Retired personality preset settings migration

- [x] Normalize the explicitly retired `Johnny 5-inspired` persisted preset to `Balanced companion` when the dashboard loads safe settings, matching the existing runtime-settings migration and preventing repeated invalid-setting warnings.
- [x] Add an unexecuted regression contract for the persisted-settings migration.
- [ ] Confirm warning-free startup and effective personality settings during the postponed runtime validation phase.


### December 17, 2026 — Stream-state recovery and SSE disconnect diagnostics

- [x] Confirm that Streamer.bot WebSocket subscription acknowledgements do not provide the broadcaster's current live/offline state; lifecycle events emitted before LocalCast AI connects cannot be replayed by the current request API.
- [ ] Implement an authoritative current-stream-state reconciliation source (OBS WebSocket status or authenticated platform status) so startup/reconnect can recover an already-live stream without fabricating state. Preserve event-driven updates and explicit unknown state when no provider is configured/reachable.
- [x] Reduce routine Waitress INFO noise from browser EventSource/SSE clients closing connections during navigation or reload. Application startup logging remains visible; the disconnect is a normal client lifecycle event, not evidence of Streamer.bot failure.
- [ ] Runtime/operator verification remains postponed. No tests, builds, browser checks, deployments or GitHub Actions were run.


### December 17, 2026 — Initial stream-state reconciliation and dashboard diagnostics

- [x] Add an optional OBS WebSocket v5 GetStreamStatus query after each successful Streamer.bot connection, including OBS password challenge authentication and bounded connection timeouts.
- [x] Preserve Streamer.bot lifecycle events as ongoing updates; prevent a delayed OBS startup result from overwriting a newer lifecycle event or a result from an old connection generation.
- [x] Expose stream-state source, check time and a clear unknown/unavailable explanation in runtime snapshots and the dashboard. Without OBS configuration/reachability, do not fabricate LIVE/OFFLINE; wait for Streamer.bot lifecycle events.
- [x] Add optional OBS_WEBSOCKET_HOST, OBS_WEBSOCKET_PORT and OBS_WEBSOCKET_PASSWORD container configuration and operator setup guidance.
- [x] Correct connection-transition handling to consume the transition flags returned by the connection policy, rather than undefined local names.
- [x] Increase bounded Waitress worker headroom for long-lived SSE clients while retaining warning/error logging.
- [ ] Runtime/operator verification remains postponed. No tests, builds, browser checks, deployments or GitHub Actions were run; configure OBS WebSocket in System → Connection settings before expecting startup reconciliation; deployment environment values remain compatibility fallbacks.


### December 17, 2026 — OBS WebSocket configuration moved into the dashboard

- [x] Add OBS host and port to the validated supported settings inventory, with an OBS-specific settings panel in System → All settings.
- [x] Add a separate owner-only OBS password file with atomic writes and `0600` permissions; password values are never returned by APIs or included in configuration exports, audit metadata or application backups.
- [x] Add authenticated status, credential-save/clear and non-mutating Test connection endpoints; the test uses OBS WebSocket v5 `GetStreamStatus` and reports live/offline without changing OBS.
- [x] Connect the supported runtime's initial stream-state reconciliation to dashboard-managed OBS settings; keep environment variables as optional compatibility fallbacks.
- [x] Include the helper in the backend image and explicitly exclude the OBS secret from backup archives; update setup and settings documentation.
- [ ] Runtime/operator acceptance, password/backup privacy checks, API integration checks and browser accessibility/responsive review remain postponed. No tests, builds, browser checks, deployments or GitHub Actions were run.


### December 17, 2026 — Dashboard search and header layout correction

- [x] Repair the global settings search runtime exception in recursive panel-text indexing by checking text nodes before element-only visibility properties.
- [x] Resolve conflicting fixed/sticky header overrides with a single final fixed desktop banner rule and an exactly matching content offset; remove the unintended gap/overlap at the content boundary.
- [x] Keep the compact/mobile header in normal document flow, with the LAN notice and search stacked and full width.
- [ ] Search behaviour, navigation, responsive layout and browser accessibility acceptance remain unverified; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Dedicated connection settings page

- [x] Add a dedicated System → Connection settings workspace containing both Streamer.bot WebSocket/chat identity settings and OBS WebSocket host, port, password and connection controls.
- [x] Remove the duplicate/hidden-away connection configuration from Events & reactions and All settings; leave event subscriptions and the general settings inventory focused on their own tasks.
- [ ] Browser, keyboard, responsive and live connection acceptance remain postponed. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Connection settings save flow

- [x] Add an independent save action for the Streamer.bot URL, bot login and chat output platform so connection configuration can be saved without submitting unrelated event or inference settings.
- [ ] Browser/API and live Streamer.bot/OBS connection acceptance remain postponed. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — llama.cpp chat completion rejection handling

- [x] Retry a rejected chat completion once without optional reasoning/template extensions for compatibility with llama.cpp server builds that do not accept those fields.
- [x] Preserve the server's bounded validation message in reply-worker diagnostics so remaining HTTP 400 errors identify the actual rejected request instead of only the endpoint URL.
- [ ] Runtime inference acceptance and model-specific prompt/context validation remain postponed. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Automatic inference controls stay synchronized

- [x] Keep the displayed automatic CPU-thread, GPU-layer, context and parallel-slot recommendations synchronized when Automatic tuning is selected or the explicit inference-GPU selection changes.
- [x] Force the automatic recommendation to CPU mode with zero GPU layers when no inference GPU is selected; selecting a GPU refreshes the recommendation without changing the saved configuration.
- [ ] Runtime/browser acceptance remains postponed. Hardware settings are intentionally saved separately from applying them: the dashboard backend has no Docker-daemon control, and the host-side apply helper recreates only llama.cpp after explicit operator invocation.

### December 17, 2026 — Hardware inference navigation and apply workflow

- [x] Make Hardware & inference settings directly discoverable in the Model Management sidebar while retaining its Configuration destination.
- [x] Replace the misleading generic restart note with clear save-then-confirm-apply guidance; remove the obsolete copy-command control from the hardware page.
- [x] Extend hardware configuration requests beyond the generic 15-second UI timeout and provide a clear distinction between GPU telemetry and inference configuration detection.
- [x] Register the confirmed host-side inference apply endpoint in the backend mutation allowlist; keep the operation restricted to the fixed llama-only host helper.
- [ ] Install the systemd socket service on the operator host, recreate the backend with the dedicated group/mount, and verify hardware detection and confirmed llama-only apply. Runtime/browser acceptance remains postponed; no tests, builds, deployments, GitHub Actions or main changes performed.


### December 17, 2026 — Exclude host runtime sockets from Docker build context

- [x] Exclude `runtime/` from Docker build contexts so the live, permission-restricted inference-apply Unix socket and generated host telemetry are never read by the Docker builder.
- [x] Preserve runtime bind mounts in Compose; `.dockerignore` affects build-context transfer only and does not prevent the backend from connecting to the host socket or reading telemetry.
- [ ] Rebuild/recreate the backend and confirm socket access, GPU inventory loading and explicit llama.cpp apply after the operator retries. Runtime acceptance remains outstanding; no tests/builds/browser checks were run here.


> December 17, 2026: v1.1 cleanup removed the obsolete base-style and 248px navigation generations, and extracted live hardware telemetry rendering into `dashboard-live.js`. Remaining CSS visual acceptance is tracked in [ROADMAP_V1.1.md](ROADMAP_V1.1.md).


> December 17, 2026 event correction: ad-break warning and actual-start notifications now share one ten-minute-minimum reaction cooldown; unrelated events retain independent cooldowns. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md).


> December 17, 2026 documentation follow-through: `CHANGELOG.md` now records the dashboard module boundaries and stylesheet cleanup and points to the canonical System → Hardware & inference settings workspace. This remains a development changelog, not release approval.


### December 17, 2026 — Event reactions when connecting mid-stream

- [x] Correct the event-reaction live-state gate: Streamer.bot does not replay StreamOnline to a client that connects after the broadcast has started, so an explicitly enabled raid/follow/subscription event must not be discarded solely because stream state is still unknown.
- [x] Keep confirmed-offline suppression intact; unknown is treated as unreconciled, not offline. The incoming selected event is the trigger, and the master opt-in, per-event selection, connection, emergency-stop and per-event cooldown protections remain in force; the former hourly event-reaction cap was removed in the December 17, 2026 per-event cooldown change.
- [x] Add regression coverage for a raid arriving with unknown stream state and for suppression after a confirmed offline event. Tests remain unexecuted under the testing pause.


### December 17, 2026 — Raid non-response diagnosis correction

- [x] Correct the earlier diagnosis: the operator dashboard showed OBS-confirmed Live state, so unknown stream state was not established as the cause of the missing raid reaction.
- [x] Restore the explicit live-output gate and add actionable runtime log reasons for master permission, connection/live gate, per-event React selection, per-event cooldown and generated-but-undelivered outcomes. The former hourly event-reaction cap was removed in the December 17, 2026 per-event cooldown change.
- [ ] The historical raid cannot be attributed to a specific gate from the supplied dashboard activity excerpt alone; inspect the runtime logs/settings around that event after the operator provides them. No tests or runtime validation were run.


### December 17, 2026 — Enforce event On/React permissions through final delivery

- [x] Make the saved On subscription list an independent local runtime gate. This prevents an already-established Streamer.bot subscription from continuing to trigger reactions after an event is unchecked and saved, even before the WebSocket subscription is refreshed.
- [x] Keep the React allowlist mandatory and re-read both lists plus the master permission immediately before public delivery. If an event is disabled while the model is generating, cancel the pending response instead of sending it late.
- [x] Add explicit skip/cancel diagnostics for disabled On/React permissions and invalid saved event settings.
- [ ] Runtime reproduction and regression validation remain deferred; no tests, builds, browser checks, deployments or GitHub Actions were run. The earlier “unknown stream state should permit reactions” roadmap entry is superseded by the corrected OBS-Live diagnosis and restored explicit live-output gate.

- [x] Correct the save confirmation so it no longer implies event permissions wait for a chatbot restart: local On/React enforcement is immediate, while the remote Streamer.bot subscription refresh still requires runtime reconnect/restart.


### December 17, 2026 — V1.2 OBS connection editor clarity

- [x] Protect unsaved OBS connection edits from accidental refresh-discard and retain form contents when saved settings cannot be loaded.
- [x] Report partial save progress accurately when host/port persistence succeeds but a subsequent password or OBS reconciliation step fails.
- [x] Clarify that blank password preserves the saved credential and connection testing does not save settings or alter OBS state.
- [ ] Continue the same save/apply/dirty-state audit across remaining canonical settings editors. Static source review only; tests/build/browser validation remain deferred.


### December 17, 2026 — V1.2 character identity editor

- [x] Track unsaved edits across the active character profile and protect them from accidental refresh or saved-character loading.
- [x] Distinguish active-profile save success from a failed follow-up update to the optional named-character library copy.
- [ ] Continue the save-state audit across remaining canonical editors. Static source review only; no tests/builds/browser validation performed.


> December 17, 2026 V1.2 retained viewer-history consistency: digest, timeline and fact-provenance requests now use latest-request-wins guards, so stale overlapping responses cannot overwrite newer results or clear the newer request's loading state. Failed refreshes preserve the last successful results. Static source review only; functional validation remains deferred.


> December 17, 2026 V1.2 viewer deletion clarity: the owner-profile delete UI distinguishes the profile/memory record from separately retained conversation timeline and digest history, clears the deleted profile from local editor/selector state after API success, and prevents duplicate submission while the request is pending. Backend deletion scope and retention acceptance remain unverified.


> December 17, 2026 V1.2 host telemetry resilience: the host GPU-monitor now samples CPU and DRAM independently, preserves the last valid metric as explicitly stale during a temporary read failure, distinguishes first-sample warm-up from unavailable data, and publishes per-metric freshness metadata. The dashboard labels CPU/DRAM sample state instead of presenting stale values as live. Static source review only; functional validation remains deferred.


> December 17, 2026 V1.2 telemetry API boundary: host CPU/DRAM readings and per-metric freshness metadata are now allowlisted and type/range checked by the backend before being returned to the dashboard. Unknown fields, malformed states, non-finite values and invalid percentages are discarded; absent metrics become explicitly unavailable. Added regression coverage; tests remain unexecuted during the development-only phase.


> December 17, 2026 V1.2 dashboard telemetry history: CPU/DRAM history charts now append samples only when that individual metric is marked live. Retained stale readings remain visible with their stale age but are no longer plotted as if they were fresh samples. Static source review only; functional validation remains deferred.


> December 17, 2026 V1.2 live dashboard streaming: `/api/v1/events` now holds a persistent SSE connection, sends an initial snapshot and subsequent snapshots only when runtime/model-download/GPU telemetry content changes, and emits a lightweight 15-second keepalive comment rather than resending identical JSON every second. The GPU monitor default cadence is now 500ms (configurable from 250ms to 30s using supported values). The hardware telemetry status label no longer describes the stream as polling. The SSE handler checks for changes at 100ms intervals; this is server-side change detection, not a browser request poll. Runtime/operator verification remains deferred.


> Dashboard streaming asset refresh: bumped the frontend cache key to `20261217-71` for the updated live-stream telemetry status copy.


> December 17, 2026 V1.2 dashboard attention area: added a concise, live-updated list for stopped companion runtime, disconnected/unreachable Streamer.bot, unavailable llama.cpp readiness, recent runtime errors, and stale/unavailable host CPU or memory telemetry. Each item provides a direct route to its canonical owning workspace; the dashboard remains summary-only and does not add duplicate configuration controls. Static source review only; functional validation remains deferred.


> December 17, 2026 V1.2 per-model inference editor: added a saved baseline and explicit unsaved state, disabled no-op saves, confirmed before reloading over local edits, retained editor values on failed reads/saves, preserved edits made during an in-flight load/save, and made clear-overrides establish an empty saved baseline only after the API confirms the reset. Static source review only; tests/build/browser/runtime validation remain deferred.


> December 17, 2026 V1.2 automatic backup schedule editor: added a saved baseline, unsaved-state feedback, disabled no-op saves, confirmation before discarding changes on refresh, protection for edits made during an in-flight load/save, and explicit server-response validation before reporting a schedule save as successful. Backup inventory refresh is separated from schedule persistence feedback. Static source review only; tests/build/browser/runtime validation remain deferred.


### December 17, 2026 — V1.2 configuration profile editor save/apply clarity

- Added a saved baseline and explicit unsaved-draft state for the profile name and import/export JSON editor, including new-profile drafts.
- Refreshing the profile list, switching/reloading a saved profile, deleting, duplicating, updating or exporting now protects local edits with a discard confirmation where the action replaces the editor. Failed profile reads preserve the previous editor contents; stale overlapping profile loads cannot replace the current selection.
- Clarified that Save current as new and Update selected capture the current live configuration; editing the JSON text alone does not mutate a stored profile. Import JSON is the explicit path for creating a saved profile from edited JSON.
- Distinguished saved-profile creation/update from applying a saved profile to current settings. Apply validates its preview and server acknowledgement, refreshes the read-only configuration overview independently, and does not claim that services were restarted. Local name/JSON drafts remain separate from apply.
- Static source review only. No tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run; V1.2 acceptance remains open.


### December 17, 2026 — V1.2 global settings search visibility correction

- Corrected the global settings search index so it searches controls across every workspace panel, not only the currently selected panel. Workspace panels are hidden by design until navigation selects them; that root visibility state must not exclude their controls from search.
- Retained filtering for controls genuinely hidden inside a panel, disabled controls and hidden/aria-hidden nested sections. Search results still route to the canonical owning panel, reveal Advanced mode when required, and focus the selected control.
- Static source review confirmed 33 navigation links and 33 corresponding workspace panels, with no duplicate targets, dangling links or unlinked panels. No tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run; functional and accessibility validation remain deferred.

> December 18, 2026 V1.2 import editor protection: configuration import now checks canonical editor baselines before applying. Unsaved personality, connection, OBS, character, viewer, model, inference, stream, action, prompt, permission, hardware, profile, advanced-setting and backup-schedule edits block import with a list of editors to save or discard. An in-progress save also blocks import, preventing stale in-flight writes from racing the import. Import remains explicitly user-triggered; no settings are changed when blocked. Static source review only; functional validation remains deferred.

> December 18, 2026 V1.2 configuration import reconciliation: per-model inference override drafts and in-flight loads/saves now participate in the import safety guard. After a confirmed import, reload global settings and saved baselines, hardware allocation, permissions, active character profile, per-model inference overrides, advanced settings inventory and configuration overview. Model-override refresh supports an explicit discard only for this confirmed-import reconciliation path; ordinary refresh still prompts before discarding edits. Frontend asset versions refreshed. Static source review only; functional validation remains deferred.

> December 18, 2026 V1.2 Prompt Laboratory false-positive navigation warning fix: corrected dirty-state ownership. The Prompt Laboratory tracker previously included personality controls owned by the separate Personality & response defaults editor, so loading/changing ordinary personality settings could make navigation report a phantom unsaved Prompt Laboratory draft. It now tracks only its own draft name, sample message and candidate instruction fields. The personality editor retains its independent dirty-state protection. Updated app.js cache key to `20261218-69`. Static source review only; browser navigation acceptance remains outstanding.

> December 18, 2026 V1.2 workspace-scoped navigation warnings: navigation now filters the Prompt Laboratory dirty-state warning unless the user is actually leaving the Prompt Laboratory panel. Its drafts remain in memory while switching to unrelated workspace panels, so the warning no longer repeats on every subsequent page change. Existing beforeunload protection and Prompt Laboratory save/load confirmation remain intact. Updated app.js cache key to `20261218-70`. Static source review only; browser navigation acceptance remains outstanding.

> December 18, 2026 V1.2 Prompt Laboratory mutation concurrency: create, update, restore and delete now share a single-flight operation guard. While a mutation is active, draft selection/load and mutation controls are disabled and the laboratory is marked busy; prior disabled states are restored in `finally`, and dirty-state controls are recalculated. This prevents duplicate writes and conflicting draft operations from racing each other. Updated app.js cache key to `20261218-72`. Static source review only; browser/API concurrency acceptance remains outstanding.


> December 18, 2026 V1.2 primary workspace navigation hierarchy: moved each workspace submenu into the same navigation group as its Dashboard, Companion, Stream, Models, Safety or System button. The active submenu now expands immediately beneath its owning primary item instead of appearing after the entire primary list. Responsive layout keeps the submenu attached to its selected item. Updated app.css cache key to `20261218-05`. Static markup/CSS review only; browser, keyboard and responsive acceptance remain outstanding.


> December 18, 2026 V1.2 unload-guard consolidation: removed the duplicate early `beforeunload` registration. The final guarded handler remains the single authoritative check for unsaved editor drafts and in-flight configuration work, avoiding repeated full dirty-state scans during one page unload. Updated app.js cache key to `20261218-73`. Static source review only; browser unload-prompt acceptance remains outstanding.


> December 18, 2026 V1.2 backup restore single-flight protection: restoring a backup now acquires a dashboard-wide restore lock before inspection/confirmation, preventing a second restore from racing the first. While held, create/refresh and all restore actions are disabled; newly rendered restore buttons inherit the lock, and the lock is released in `finally` on success, failure or cancellation. The backup panel remains busy during the internal post-restore refresh. Updated app.js cache key to `20261218-74`. Static source review only; live restore/slow-response acceptance remains outstanding.


> December 18, 2026 V1.2 backup mutation serialization follow-up: backup creation and restoration now share one operation lock. A restore cannot start while creation is active, and creation cannot start while restore is active; refresh and restore controls remain disabled throughout either mutation. Manual refresh is blocked during a mutation, while each operation can request its own post-operation reconciliation refresh. Lock release and control restoration occur in `finally`. Updated app.js cache key to `20261218-75`. JavaScript syntax and source-flow checks passed; live backup/restore acceptance remains outstanding.


> December 18, 2026 V1.2 moderation reaction identity fix: moderation event context now explicitly separates the affected user from the moderator/actor. Target-specific payload fields take precedence over generic user fields; moderator/broadcaster identity is labelled as the actor and can never be used as a fallback target. If no target is present, the prompt is told not to name anyone. Reaction instructions distinguish ban, timeout and unban and explicitly prohibit substituting a kick for a ban. Added regression contracts for target/actor separation, missing targets and target-field precedence. Python tests are added but have not been executed; live Streamer.bot payload verification remains outstanding.


> December 18, 2026 V1.2 moderation integration correction: aligned the production runtime's event-context wrapper with the new event-type-aware policy signature. Without this forwarding argument, moderation reaction generation would raise a positional-argument `TypeError` before inference. The wrapper now forwards the event type while retaining an empty default for existing callers. Static call/signature inspection completed; Python tests remain unexecuted.


> December 18, 2026 V1.2 central-permissions editor lifecycle: permission saves and refreshes now share explicit busy state. A refresh cannot race a save, edits cannot change while either request is in flight, duplicate saves are rejected, and the submitted permission snapshot becomes the saved baseline only after the write succeeds. A failed save retains the draft and explains that the server outcome may need reconciliation; a follow-up read distinguishes confirmed persistence from an unverified saved state. Save/refresh controls are recalculated after every outcome rather than being left incorrectly disabled or enabled. Updated app.js cache key to `20261218-76`. Static source review only; Python tests, browser and live API acceptance remain outstanding.


> December 18, 2026 V1.2 emergency-stop operation serialization: manual status refresh and emergency-stop changes now share explicit busy state. Duplicate toggles and refreshes are rejected, refresh cannot race a state change, and the controls/panel expose the in-progress state. The mutation now validates the server's returned enabled state before reporting success; a failed or ambiguous response instructs the operator to refresh before retrying. Confirmation cancellation and all error paths release the lock in `finally`. Updated app.js cache key to `20261218-77`. Static source review only; live API, browser and concurrency acceptance remain outstanding.


> December 18, 2026 V1.2 setup wizard lifecycle serialization: checklist refresh, Complete Setup and Reopen Setup now share explicit operation state. Duplicate refreshes/mutations are rejected; refresh cannot race a state-changing request; all three controls are disabled and the wizard exposes `aria-busy` while work is pending. Completion/reopen validates the server's action-specific acknowledgement before refreshing the checklist. If the write succeeds but the follow-up read fails, the UI explains that the state needs reconciliation rather than silently reporting a complete operation. All locks release in `finally`. Updated app.js cache key to `20261218-78`. Static source review only; live API and browser concurrency acceptance remain outstanding.


> December 18, 2026 V1.2 setup response-contract correction: aligned the new setup mutation acknowledgement check with the actual API contract. Both Complete Setup and Reopen Setup return a boolean `completed` field (true after completion, false after reopening); the client now validates that exact state instead of expecting a nonexistent `reopened` field. This prevents a successful reopen from being misreported as failed. Updated app.js cache key to `20261218-79`. Static API/client contract inspection completed; live request acceptance remains outstanding.


> December 18, 2026 V1.2 capability and diagnostics refresh coordination: capability inventory refresh/check actions now share a single-flight lock, and diagnostics refresh rejects overlapping requests. Streamer.bot capability discovery refresh also has its own single-flight lock spanning the refresh POST and the subsequent bounded status polling; automatic runtime-triggered discovery cannot race a manual refresh. Buttons expose busy/disabled state and locks are released in `finally`. Existing inventory and diagnostic content is retained on request failure. Updated app.js cache key to `20261218-80`. Static source review only; slow-response/browser/API concurrency acceptance remains outstanding.


> December 18, 2026 V1.2 network allowlist editor reliability: manual refresh and apply now share explicit busy state; refresh asks before discarding unsaved edits, and save blocks overlapping refresh/save requests. The editor is locked while requests are in flight, validates the apply response, retains drafts on failure, and performs a post-save read-back to reconcile the authoritative saved list. The save button reflects dirty state and the panel exposes `aria-busy`. Updated app.js cache key to `20261218-81`. Static source review only; network-lockout and browser/API acceptance remain outstanding.


> December 18, 2026 V1.2 network allowlist busy-state target correction: attached `aria-busy` to the actual Security and deployment panel containing the allowlist editor (rather than a nonexistent dedicated panel ID). Updated app.js cache key to `20261218-82`. Static DOM/source reference check completed; browser acceptance remains outstanding.


> December 18, 2026 V1.2 OBS configuration operation serialization: host/port save, credential save/clear, saved-config refresh and connection test now share one operation lock. The editor fields and all action buttons are disabled during an operation; refresh cannot race a write, and the internal post-save read-back is explicitly permitted while holding the lock. Credential and reconciliation acknowledgements are validated against the actual API response contract. Partial-save messaging distinguishes host/port persistence from credential and reconciliation outcomes. Updated app.js cache key to `20261218-83`. Static client/API contract review only; OBS service, browser and partial-failure acceptance remain outstanding.


> December 18, 2026 V1.2 OBS busy-state target correction: attached `aria-busy` to the existing `.obs-connection-settings` container after confirming there is no `system-obs-configuration` element in the page markup. Updated app.js cache key to `20261218-84`. Static DOM target verification completed; browser acceptance remains outstanding.


> December 18, 2026 V1.2 dashboard-token rotation reliability: rotation now has a single-flight lock, disables conflicting token actions while the request is pending, validates the backend's `rotated` acknowledgement and replacement token, and updates the in-memory token before attempting browser storage. If localStorage is unavailable after server rotation, the new token remains displayed with explicit recovery guidance rather than reporting a generic failure. Copy is blocked until a replacement token exists. Updated app.js cache key to `20261218-85`. Static client/API contract review only; browser storage-denial and multi-session acceptance remain outstanding.


> December 18, 2026 V1.2 PP-check command response correction: clarified the trusted `!pp` command context as an explicitly invoked fictional channel-game result, not analysis or disclosure of real anatomy. The model is instructed not to add a consent lecture or ask for additional consent, while keeping the result clearly fictional, non-graphic and directed at the joke rather than a person's real body. Added prompt-contract assertions. Static source review only; model-output and live Twitch acceptance remain outstanding.


> December 18, 2026 V1.2 PP-check refusal fix: the explicit `pp_rng_joke` command now bypasses LLM generation after its measurement has been validated and uses a small deterministic, non-graphic fictional joke template. This removes model-dependent safety refusals and consent lectures from this narrow command path while preserving the existing chat delivery, offline-mode, emergency-stop and session-generation pipeline. Added regression coverage asserting no inference call, a fictional penis joke containing the exact result, and rejection of invalid measurements. Static source review only; Python tests and live Twitch delivery remain outstanding.


> December 19, 2026 V1.2 progress checkpoint: reviewed the current develop roadmap. Recent work has materially expanded reliability and UX coverage across settings, setup, capabilities, analytics, backups, permissions, runtime controls and dashboard behaviour. This is not yet a testing-only state: the recent entries predominantly record static/source-level review, while Python tests, builds, browser/accessibility checks, API integration and live Streamer.bot/OBS/runtime acceptance remain outstanding in their respective areas. No completion percentage is claimed because the roadmap does not provide a verified remaining-work denominator. No GitHub Actions were run.


> December 19, 2026 V1.2 architecture clarification: the active inference backend is llama.cpp (llama-server with the OpenAI-compatible `/v1/models` and `/v1/chat/completions` API) using GGUF models. legacy inference backend was replaced during the documented migration and is not a V1.2 runtime, deployment or acceptance dependency. Remaining occurrences of “legacy inference backend” in this roadmap are historical migration notes or legacy naming (including the repository name and `streamerbot-command.py`); they must not be interpreted as a requirement to install, start, test or support legacy inference backend. V1.2 inference acceptance must target llama.cpp only. No GitHub Actions were run.


> December 20, 2026 whole-application automated testing foundation: added a single local offline verification runner for Python compilation, full unittest discovery, shell syntax and optional Node.js JavaScript syntax; added an in-memory Streamer.bot peer and packet-replay tests for ordered delivery, bursts, malformed envelopes, request correlation and disconnect/reconnect; documented the full automation architecture and explicit live-test safety boundaries; and added a detailed whole-application testing workstream to ROADMAP_V1.2.md. This is a source foundation, not a completed comprehensive test suite: runtime workflow replay, external-service fakes, API/browser integration, accessibility automation and live dedicated-instance acceptance remain open. No tests/builds/browser checks/live integrations/deployments/GitHub Actions were run in this development-only pass.
