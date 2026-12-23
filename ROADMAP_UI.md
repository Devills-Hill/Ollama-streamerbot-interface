> December 23, 2026 V1.3 planned workspace: add a first-class **Commands & Redeems** entry under Stream → STREAM & INTEGRATIONS. It will own command/redeem discovery, selection, per-item reaction profiles, prompt/template/built-in modes, offline preview, explicit enablement, cooldown/permission controls and diagnostics. It replaces the discovery-only Commands & triggers destination as the focused authoring workflow; generic Events & reactions remains separate. Native handling will use the existing Streamer.bot WebSocket and internal dispatch/inference/output path, with no Python passthrough process. Planned only; see ROADMAP_V1.3.md for architecture, migration and acceptance criteria.

> December 18, 2026 V1.2 Setup Wizard empty-state busy-state refinement: the retry action now participates in the shared setup operation-state renderer, so it is disabled during refresh/mutation and re-enabled when those operations finish rather than remaining stuck disabled after the initial empty response. Static source review only.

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

> December 18, 2026 V1.2 Basic-mode navigation consistency follow-up: the Prompt Laboratory sidebar link was correctly marked Advanced-only, but its destination panel was not. Basic mode therefore hid the link but left the panel eligible as a restored/default destination, creating inconsistent visibility. Marked the panel Advanced-only to match its navigation item and the existing V1.2 scope that reserves Prompt Laboratory for Advanced mode. Frontend cache key advanced to `20261218-56`. Static source audit only; browser acceptance remains deferred.

### December 18, 2026 — Basic-mode character identity navigation

- [x] Make the Character identity editor available in Basic mode to match its always-visible sidebar link and the everyday character setup workflow.
- [x] Remove the contradictory Advanced-only marker from the target panel and refresh the frontend cache key to `20261218-55`.
- [ ] Continue the full Basic-mode curation audit across all workspaces; this targeted fix does not close that item.

### December 18, 2026 — Reduce host CPU/RAM/GPU monitor polling pressure

- [x] Confirmed host monitor was configured for 500 ms polling; each cycle invokes `nvidia-smi` and reads CPU/RAM counters from host `/proc`.
- [x] Changed `docker-gpu-monitor.sh` default and Compose environment to a 2-second interval.
- [x] Added a single-flight guard to dashboard GPU telemetry requests so a slow request cannot overlap the next refresh.
- [x] Refreshed app.js cache key to `20261218-54`.
- [ ] Observe monitor/backend timeout frequency and sample freshness after deployment; investigate further if timeouts persist.

### December 18, 2026 — CPU/RAM monitor polling reliability

- [ ] Investigate repeated CPU/RAM monitor request timeouts reported by the operator.
- [ ] Inspect actual poll cadence, backend sampling latency, request timeout and whether slow requests can overlap or queue.
- [ ] Evaluate a polling interval of at least 500 ms (or slower if collection latency requires it); do not treat cadence as the confirmed root cause before inspecting measurements.
- [ ] Confirm monitor stability and useful update frequency in the running dashboard.

### December 18, 2026 — Improve dynamically generated settings help

- [x] Generated Advanced Settings controls now reference persistent purpose, impact, change-guidance and apply-timing descriptions through `aria-describedby` and expose the same combined information in native control help.
- [x] Dynamic read-only and pending-reset messages are appended without removing the permanent setting descriptions.
- [x] Added explicit action help to generated canonical-editor and runtime-default reset buttons; refreshed app.js cache key to `20261218-53`.
- [ ] Review remaining dynamically generated controls (GPU choices, viewer digest actions, setup/capability/diagnostic/backup actions) and perform rendered keyboard/screen-reader acceptance.

### December 18, 2026 — Complete static editor contextual help coverage

- [x] Added contextual descriptions to the remaining 25 static inputs, selects and textareas, including access-token handling, raw event JSON, action allowlists, viewer memory, read-only timeline/fact lookups and import/export JSON.
- [x] Static inventory now reports zero unannotated input/select/textarea controls in `web/index.html`.
- [ ] Review dynamically generated controls, verify that help is discoverable by keyboard and assistive technology, and assess whether native `title` tooltips need persistent inline help for critical actions.

### December 18, 2026 — Expand canonical editor contextual help

- [x] Added purpose and impact tooltips to 70 previously undocumented controls across character/profile editing, prompt comparison, event and action safeguards, model management, viewer memory, OBS, hardware/inference, configuration profiles, permissions, analytics, backups, offline mode and security.
- [x] Kept the change descriptive only; no control IDs, setting keys, validation or save behaviour changed.
- [ ] Full control-by-control tooltip consistency, recommended-default guidance, and browser/keyboard/screen-reader acceptance remain open.

### December 18, 2026 — Distinguish backend-only updates from inference startup

- [x] Identified operational cause of dashboard's llama.cpp `Starting` state: the supplied backend-only rebuild command did not include the Compose `inference` profile.
- [x] Recorded safe recovery through `bash docker-apply-inference.sh`; it validates saved model/GPU assignment and recreates only the inference container.
- [ ] Operator execution and dashboard confirmation of a loaded model remain outstanding.

### December 18, 2026 — Restore missing primary workspace navigation

- [x] Root cause: the sidebar retained workspace-specific sub-navigation groups but had lost the primary workspace navigation list. CSS and `activateTab()` already supported `.primary-tab-list` and `[data-tab-button]`; no such buttons existed in the HTML.
- [x] Restored Dashboard, Companion, Stream, Models, Safety and System navigation buttons with accessible selected state and existing delegated click handling.
- [x] Advanced app.js cache key to `20261218-52`.
- [ ] Browser acceptance of switching all six workspaces and confirming each matching sub-navigation group appears remains outstanding.

### December 18, 2026 — Fix first-visit Advanced mode regression

- [x] Root cause: the initializer's fallback expression treated every missing or invalid localStorage preference as `basic`, overriding the intended Advanced default. This hid Advanced-only workspaces and settings on first visit.
- [x] Default to Advanced when no valid preference exists; preserve only explicit saved `basic`/`advanced` choices.
- [x] Refresh `app.js` cache key to `20261218-51`.
- [ ] Browser acceptance of first visit, explicit Basic/Advanced switching, and restored specialist workspace visibility remains outstanding.

### December 18, 2026 — Service restart behaviour

- [x] Corrected backend, llama.cpp and GPU-monitor Compose restart policies from `unless-stopped` to `always`. Manual stops now survive only until Docker daemon/host restart, after which previously started services are brought back automatically.
- [ ] Verify on the operator's host after pulling the Compose change and rebooting; confirm all expected containers return healthy.
### December 18, 2026 — Existing-user visibility and GPU incident review

- [ ] Review the current Basic/Advanced persistence behaviour: existing saved Basic preferences remain active, so changing only the first-visit default does not restore hidden options for existing users. Make the intended visibility behaviour explicit and ensure users can reach every setting without losing the simplified view.
- [ ] The attached GPU diagnostics show CUDA assignment is present but llama.cpp exited 137. Confirm Docker OOMKilled/kernel evidence and distinguish stopped inference from live GPU telemetry in the dashboard before closing the incident.
- [ ] Browser and operator acceptance remain outstanding.

### December 18, 2026 — Full configuration visibility and GPU assignment safety

- [x] Make Advanced the first-visit configuration view so specialist options are visible by default; retain Basic as an explicit user choice and preserve saved preferences.
- [x] Refresh host GPU inventory before controlled inference apply and refuse to silently apply CPU-only settings when the saved GPU UUID is absent from the refreshed inventory.
- [x] Apply the same saved-GPU preflight to host startup so stale inventory cannot silently mask an assigned CUDA device.
- [ ] Browser acceptance of first-visit mode and operator acceptance of the GPU recovery path remain outstanding. This does not claim successful CUDA model offload; inspect llama.cpp startup logs and host VRAM after updating.

### December 17, 2026 — Accept valid pre-start dashboard snapshots

- [x] Keep the live dashboard refresh compatible with the backend's valid stopped-runtime payload, where recent activity is not yet present; validate the field when supplied.
- [x] Refresh assets to `20261217-56`.
- [ ] Browser/operator acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Validate nested live dashboard payloads

- [x] Require complete runtime activity/log, llama model and Streamer.bot reachability fields before committing the live dashboard refresh.
- [x] Preserve the last successful dashboard view on malformed nested data; refresh assets to `20261217-55`.
- [ ] Browser/SSE and assistive-technology acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Feature-module asset cache refresh

- [x] Refresh dashboard assets to `20261217-54` after transactional model, event and telemetry renderer changes.
- [ ] Browser asset-load acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Complete feature-module result renderer audit

- [x] Make event subscription and category-visibility rendering transactional, with an explicit empty event-catalog state.
- [x] Complete source review of model-manager and live GPU telemetry result states; validate model metadata, downloaded model inventory, model parameters, download progress and GPU samples before visible replacement.
- [x] Remove the duplicated OBS WebSocket connection introduction; the section now has one heading and one explanation.
- [x] Refresh assets to `20261217-53`.
- [ ] Browser/SSE/keyboard/screen-reader acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Finish model and live telemetry result states

- [x] Validate model parameter maps, downloaded-model inventories and download status snapshots before updating controls/progress; retain previous values on malformed responses.
- [x] Require complete repository details and GGUF suitability data before committing a new inspection; previous inspection remains available on failure.
- [x] Validate live GPU telemetry and render the complete host/GPU card set in a detached fragment before replacing the visible dashboard cards.
- [x] Refresh assets to `20261217-52`.
- [ ] Browser, SSE, keyboard and screen-reader acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Finish additional result and safety status renderers

- [x] Validate update-status payloads and construct the complete report before replacing the visible update details.
- [x] Preserve capability/action discovery results on failed or malformed refreshes; commit action options only after a valid discovery response and keep the last valid event catalog.
- [x] Validate emergency-stop state before updating the safety banner/toggle; malformed responses retain the last known state instead of appearing inactive.
- [x] Validate character continuity and live dashboard snapshots before replacing visible controls/cards.
- [x] Refresh dashboard assets to `20261217-51`.
- [ ] Full cross-workspace result-state, browser and assistive-technology acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Visible focus for native disclosures

- [x] Extend the shared focus-visible outline to native `summary` elements used by collapsible viewer digests.
- [x] Refresh assets to `20261217-50`.
- [ ] Keyboard/screen-reader acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Clarify empty workspace states

- [x] Add explicit empty states for no viewer digests, no discovered capabilities and no supported settings/no filter matches.
- [x] Refresh assets to `20261217-49`.
- [ ] Browser and screen-reader acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Prevent destructive hardware refreshes

- [x] Preserve unsaved inference mode, GPU UUID, CPU thread, GPU layer, context and parallel-slot edits when hardware detection is refreshed; successful save explicitly reloads the saved desired values.
- [x] Preserve the selected profile template across successful template-list refreshes.
- [x] Refresh assets to `20261217-48`.
- [ ] Hardware workflow and browser acceptance remain deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Static UI contract and cascade re-audit

- [x] Current source has 394 unique static IDs, zero duplicates, all 23 `aria-describedby` references resolved, all 289 distinct direct app-controller ID references resolved, and all five static disabled controls described.
- [x] Current stylesheet has 408 rule blocks, 23 repeated selector families and zero exact duplicate selector/declaration rules. Remaining repeated families are context/media/state variants; merging them without a rendered baseline risks changing the cascade. Details are in `web/ASSETS.md`.
- [ ] UI-02 rendered cascade acceptance and UI-06 dynamic DOM/focus/keyboard/contrast/screen-reader acceptance remain open; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Reduce long Memory workspace scrolling

- [x] Bound viewer records, timeline and fact/provenance output in viewport-relative scroll regions.
- [x] Expose each region with a descriptive accessible name, keyboard focus and visible focus outline.
- [x] Refresh assets to `20261217-47`.
- [ ] Responsive/keyboard/screen-reader acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Make long viewer digests easier to scan

- [x] Collapse each viewer's long-term digest into a native `details`/`summary` disclosure with viewer ID and excerpt count, reducing the default vertical footprint.
- [x] Preserve expanded viewer sections across successful refreshes; validate digest entries before replacing the list.
- [x] Refresh dashboard assets to `20261217-46`.
- [ ] Keyboard/screen-reader and visual acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Separate runtime and connection status failures

- [x] Keep runtime telemetry visible when the independent model-download status request fails; validate runtime and download envelopes separately.
- [x] Validate network allowlist and OBS status payloads before replacing their controls; retain previous values on malformed responses.
- [x] Refresh assets to `20261217-45`.
- [ ] Full workspace acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Outbound permission changes are serialized

- [x] Add state-aware profile reload help and ensure the reload action is disabled/explained when no profile is selected or the selected profile disappears.
- [x] Backend settings writes now share the outbound-effect interlock with final delivery; the runtime re-reads current output, destination, proactive and event On/React permissions immediately before sending.
- [x] Refresh assets to `20261217-44`.
- [ ] Runtime concurrency and operator acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Runtime control state explanations

- [x] Give runtime start/stop controls dedicated accessible descriptions that explain why each control is unavailable and the exact scope of stopping the chatbot.
- [x] Complete another source-level pass over hardware, character and prompt inventory refreshes; malformed data no longer destroys the last successful display.
- [x] Refresh assets to `20261217-43`.
- [ ] Full keyboard/focus/contrast and browser acceptance remain deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Transactional character, prompt and hardware lists

- [x] Validate and atomically replace saved-character, character-version, profile-template and prompt-draft options; preserve previous options on failed or malformed responses.
- [x] Validate active character data before updating editor fields or version history.
- [x] Build GPU telemetry cards off-DOM and retain the previous snapshot on failure; validate hardware discovery before replacing GPU selection controls.
- [x] Fix profile create/template/duplicate selection ordering so newly created profiles are selected after their options have been loaded.
- [x] Refresh dashboard assets to `20261217-42`.
- [ ] UI-04's remaining result-state audit, UI-06 semantic/keyboard/contrast audit and UI-07 long-page hierarchy review remain in progress. Browser acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Prevent destructive configuration refreshes

- [x] Do not refresh the advanced settings inventory over unsaved field changes or pending resets; allow the explicit post-save refresh to reload canonical server values.
- [x] Preserve profile editor contents when refreshing the profile list; clearly handle a selected profile that has disappeared.
- [x] Add an explicit accessible Reload selected profile action; after duplication, load the new profile into the editor.
- [x] Refresh assets to `20261217-41`.
- [ ] UI-07's broader long-page hierarchy and UI-08 browser acceptance remain open. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — System and setup result-state hardening

- [x] Validate analytics envelopes before updating totals/daily output or settings; retain the last successful report on malformed/failed refresh.
- [x] Validate backup inventory entries before committing a replacement list.
- [x] Render configuration overview into a detached fragment and commit only after a valid response; preserve the last successful overview and expose `aria-busy`.
- [x] Validate settings inventory and compatibility warnings together before replacing settings; preserve pending edits on failure and expose `aria-busy`.
- [x] Validate profiles, central permissions and backup-schedule responses before changing visible controls; construct profile options off-DOM.
- [x] Validate diagnostics and capability response contracts before committing output; preserve prior results on failures.
- [x] Make setup preflight transactional, validate step/warning fields, preserve the previous checklist on failure, and announce busy state on the actual wizard panel.
- [x] Refresh dashboard assets to `20261217-40`.
- [ ] UI-04's complete cross-workspace state audit, UI-06's full semantic/keyboard/contrast audit and UI-07's long-page information-hierarchy cleanup remain in progress. Browser/assistive-technology acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Viewer-memory busy-state semantics

- [x] Expose and clear `aria-busy` for viewer profiles, conversation digests and fact/provenance refreshes, including failure and invalid-input paths.
- [x] Preserve previous successful results while requests are pending; refresh assets to `20261217-39`.
- [ ] Screen-reader and browser acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Remove redundant disabled-state cascade

- [x] Remove the obsolete `button:disabled` opacity rule superseded by the final shared disabled-control treatment; the explicit readable disabled foreground/background/border remains authoritative.
- [x] Refresh assets to `20261217-38`.
- [ ] Rendered contrast and responsive acceptance remain deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Preserve event controls across partial discovery failures

- [x] Keep the last successful GetEvents catalog and subscription controls when a later capability refresh cannot provide a valid event catalog.
- [x] Explain the stale-catalog condition and request a refresh after Streamer.bot recovers; refresh assets to `20261217-37`.
- [ ] Browser/reconnect acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Transactional viewer-memory refreshes

- [x] Keep previously loaded viewer profiles, digests, timeline and fact/provenance results visible while refreshing or when a refresh fails.
- [x] Validate response shapes and render replacement lists off-DOM before committing them; invalid IDs do not erase existing results.
- [x] Increment dashboard asset URLs to `20261217-36`.
- [ ] Browser and assistive-technology acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Proactive event permission delivery guard

- [x] Re-read current outbound/proactive settings after inference rather than trusting the initial worker snapshot.
- [x] Block delivery when retained event context no longer passes both On and React, or when chat/proactive/memory settings or emergency stop prohibit output.
- [ ] Runtime acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Make model search replacement atomic

- [x] Validate the response shape and usable repository identifiers before replacing the result list or clearing the inspected GGUF selection.
- [x] Construct result options off-DOM and preserve the previous model inspection on malformed responses or request failures; refresh assets to `20261217-35`.
- [ ] Browser and assistive-technology acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Non-destructive model repository inspection

- [x] Keep the last successful repository inspection and GGUF selection available during a new inspection request.
- [x] Validate URL hints and build the replacement file list before committing UI state; failed inspection no longer blanks or disables the previous usable model selection.
- [x] Announce that the previous inspection remains available after failure; increment dashboard assets to `20261217-34`.
- [ ] Browser and assistive-technology acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Keep model search failures non-destructive

- [x] Preserve the last successful repository inspection and selected GGUF files while a subsequent search is pending or returns an error.
- [x] Replace the old inspection only after a successful search response; explain when the previous selection remains available.
- [ ] Browser and model-workflow acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Keep model download controls locked consistently

- [x] Preserve the active/cancelling download lock when the operator changes the selected GGUF file; selection changes can no longer re-enable a second download.
- [x] Apply the same guard to repository and direct-URL download actions, and remove the duplicate direct-download disabled-state assignment.
- [ ] Browser, keyboard and download workflow acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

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

> December 17, 2026 UI-06 disabled-state contrast follow-up: disabled buttons and form controls now use an explicit readable foreground/surface/border rather than global opacity reduction; disabled event React checkboxes remain legible. This is a source-level correction, not a full rendered contrast audit.

> December 17, 2026 UI-06 setup-control follow-up: completion and reopen actions now have separate accessible explanations tied to preflight readiness/completion; failed preflight refreshes replace stale guidance. Browser and assistive-technology acceptance remains deferred.

> December 17, 2026 UI-07 navigation correction: the desktop and compact sidebar cascades now preserve the semantic `[hidden]` state for workspace sub-navigation; grid styling applies only to visible groups. Browser/responsive acceptance remains deferred.

> December 17, 2026 UI status reconciliation: the earlier source-closure entries describe the state at that time and are superseded by the later UI-04/UI-06/UI-07 follow-ups at the top of this file. Source work remains active for result/validation renderers, keyboard/semantic/contrast coverage, disabled controls, information hierarchy and safe stylesheet consolidation; visual/browser acceptance remains deferred.

> December 17, 2026 static semantic re-audit: the updated dashboard contains 388 unique static IDs and all 18 static `aria-describedby` references resolve to existing targets. Event-catalog dependency descriptions are generated with unique IDs at render time. This does not replace runtime DOM, keyboard or screen-reader acceptance.

> December 17, 2026 UI-06 contrast source correction: primary button foreground/background contrast was 3.96:1 at the original gradient's first stop. Darken both gradient stops so static sRGB contrast exceeds 4.5:1 in normal and hover states. This is a token/component source calculation, not a full rendered-page contrast audit; overlays, disabled opacity and other component colours remain to be checked.

> December 17, 2026 UI-04/UI-06 setup result follow-up: local inference and offline event-reaction previews now announce progress/success/failure through concise status regions, separately from their potentially long generated output. The no-public-output/no-action guarantee remains visible. Browser/screen-reader acceptance remains open.

> December 17, 2026 UI-04/UI-06 viewer-memory result follow-up: viewer profile loading now reports a concise count/error status without announcing full owner-only records; the timeline separately announces loading, invalid ID, matching/retained turn counts and failures, and marks its results busy during retrieval. Browser/privacy/screen-reader acceptance remains open.

> December 17, 2026 UI-06 dynamic disabled-control follow-up: Start/Stop chatbot, Streamer.bot connection save, emergency-stop management and backup creation now reference their live status/explanation regions with `aria-describedby`. Hardware, model, setup and event controls retain their existing explanations. Browser/keyboard/screen-reader acceptance remains open.

> December 17, 2026 UI-06 guarded-action safety follow-up: the Execute control now stays disabled until an enabled discovered action is selected, its exact ID is allowlisted, and the exact `RUN <id>` confirmation is typed. The adjacent explanation identifies the missing prerequisite; successful requests clear the confirmation. Backend safety checks remain authoritative. Browser/operator acceptance remains open.

> December 17, 2026 guarded-action persistence correction: the save handler now submits the edited exact-ID allowlist alongside the cooldown instead of silently saving only the cooldown. The backend remains authoritative for unique-ID and schema validation. Runtime persistence/reload acceptance remains open.

> December 17, 2026 UI-04/UI-06 guarded-action result follow-up: add a concise polite status channel separate from the detailed result output. Allowlist edits, save progress/outcomes and explicitly confirmed action-request progress/outcomes are now announced without forcing assistive technology to read the full result payload. Browser/screen-reader acceptance remains open.

> December 17, 2026 UI-06 dynamic-state follow-up: the model repository workspace now exposes its active search/inspection state with `aria-busy` and reliably clears it on success and failure. Concise status announcements remain separate from detailed metadata. Screen-reader/browser acceptance remains open.

> December 17, 2026 UI-06 disabled-action follow-up: the direct GGUF URL download button now references an accessible reason/help element, updates it while another download is active, and reports direct-download start/failure through the workspace status region. Browser and assistive-technology acceptance remains open.

> December 17, 2026 UI-07 copy/scroll refinement: remove duplicated and unrelated viewer-memory persistence details from Events & reactions, retain only the event workspace's own settings ownership and safety guidance, and correct the direct model URL workspace description. Visual/scroll acceptance remains deferred.

> December 17, 2026 UI-04/UI-06 model workflow follow-up: model search and repository inspection now announce loading, empty, result-count and failure states separately from verbose metadata. A failed download-status lookup no longer invalidates a successful repository inspection. The disabled/cancelling download action explains its state, and duplicate download headings were removed. Browser/API acceptance remains open.

> December 17, 2026 UI asset-cache follow-up: bump the shared dashboard asset version after the latest markup, stylesheet and event-control script changes. Browser cache-refresh acceptance remains deferred.

> December 17, 2026 UI-06 event-control follow-up: disabled React checkboxes now programmatically reference the visible Listen/On dependency explanation, with unique IDs per event. Screen-reader/keyboard acceptance remains open; no tests or browser checks were run.

> December 17, 2026 UI-06 semantic navigation follow-up: add a keyboard-first skip link to the main dashboard and a visually hidden page-level H1; the link becomes visible on focus. This is source implementation only; keyboard, screen-reader and responsive acceptance remains open.

> December 17, 2026 UI-06 source follow-up: explain why automatic tuning disables manual inference fields and expose the llama.cpp-only apply button's pending/no-op state through an accessible description. The broader disabled-control and result/validation/loading audit remains open; no browser, keyboard or screen-reader acceptance was performed.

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
### December 17, 2026 — Visible live telemetry charts

- [x] Style the telemetry chart SVGs with fixed display dimensions, contrasting grid lines and a visible line stroke; previously the chart elements had no chart-specific CSS and the SVG line had no visible stroke.
- [x] Force stylesheet refresh through the frontend asset version.
- [ ] Browser/runtime acceptance remains outstanding; no browser checks or tests were run.

### December 17, 2026 — Restore complete telemetry payload

- [x] Correct the host monitor's JSON writer so its atomic CPU/DRAM update does not corrupt the GPU telemetry document.
- [x] Forward the host system metrics through the backend response to the dashboard.
- [ ] Runtime/browser acceptance remains outstanding; no tests or builds were run.

### December 17, 2026 — Dashboard JavaScript load fix

- [x] Correct the malformed JavaScript declaration separator that blocked the dashboard application script from parsing.
- [x] Bump the dashboard application asset version to force browsers to retrieve the corrected file.
- [ ] Runtime acceptance remains outstanding; no browser checks or tests were run.

### December 17, 2026 — Telemetry Compose mount correction

- [x] Fix the malformed GPU monitor volume declaration that prevented Compose from parsing the telemetry service configuration.
- [ ] Compose/runtime acceptance remains outstanding; no validation or build was run.

### December 17, 2026 — Host CPU and DRAM charts

- [x] Add one-second host CPU and DRAM sampling to the GPU telemetry monitor using read-only host `/proc` data.
- [x] Display live CPU and DRAM usage with rolling 30-second line graphs and used/total memory figures on the dashboard.
- [ ] Browser/runtime acceptance remains outstanding. No tests, builds or browser checks were run.

### December 17, 2026 — GPU utilisation history chart

- [x] Add a compact live line graph per GPU showing the rolling last 30 seconds of utilisation, fed by the one-second telemetry event stream.
- [ ] Visual/browser acceptance remains pending. No tests, builds or browser checks were run.

### December 17, 2026 — One-second host GPU sampling

- [x] Configure the GPU monitor container and its script to sample host GPU metrics every second, matching the one-second event-stream delivery and dashboard rendering cadence.
- [ ] Runtime acceptance remains pending after the operator recreates the GPU monitor; no tests, builds or browser checks were run.

### December 17, 2026 — Live GPU telemetry updates

- [x] Push GPU telemetry through the authenticated one-second event stream so the live dashboard updates without waiting for its slower status snapshot.
- [x] Refresh the hardware workspace telemetry once per second and update its displayed polling interval.
- [ ] Browser/runtime acceptance remains pending, including stream reconnect and stale-sample behaviour. No tests, builds or browser checks were run.

### December 17, 2026 — Character consistency across event reactions

- [x] Event-reaction generation now reads the active character profile and owner custom instructions, matching the character guidance used for chat replies.
- [x] Apply the same six configured personality traits to event reactions while preserving event-specific reaction guidance.
- [ ] Runtime acceptance of character-card consistency remains pending; no tests, builds or browser checks were run.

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

- [x] Make the hardware workspace's automatic preview switch to CUDA when at least one GPU checkbox is selected; keep CPU-only mode when the selection is empty.
- [x] Keep the GPU layer preview consistent with backend automatic-save behaviour, including full-offload fallback when model-aware metadata is unavailable.
- [ ] Browser acceptance remains outstanding. No tests, builds, browser checks, deployments or GitHub Actions were run.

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

### December 17, 2026 — Automatic dashboard access in LAN mode

- [x] Use the backend's public access-mode endpoint during page startup and automatically enter the dashboard for the default private-LAN mode.
- [x] Keep the token login only for explicitly selected token mode, including remembered-token recovery; remove empty bearer headers from normal LAN API and event-stream requests.
- [x] Explain the distinction in the access panel so ordinary users are not instructed to retrieve a first-run token.
- [ ] Browser acceptance of direct LAN entry, explicit token-mode login and denied clients remains pending. No tests, builds, browser checks or deployments were run.

### December 17, 2026 — Login persistence and hardware selector recovery

- [x] Keep token-mode login authenticated across browser restarts by remembering the token in browser local storage after successful authentication; migrate the existing session-only token and clear rejected tokens.
- [x] Keep the hardware GPU selector populated from fresh host GPU telemetry when the separate inventory-refresh file has not been generated, with freshness/schema/symlink safeguards.
- [ ] Browser acceptance remains open: verify remembered login, invalid-token recovery, GPU checkbox interaction and responsive presentation. No tests, builds or browser checks were run.

### December 17, 2026 — Settings search accessibility semantics

- [x] Add the missing combobox role and explicit listbox popup semantics to the global settings search input; the existing results container already provides the labelled listbox.
- [x] Add source-contract coverage for the input-to-listbox relationship; tests and screen-reader/browser acceptance remain postponed.
- [ ] Verify announcements, arrow-key navigation and focus behaviour with assistive technology after testing resumes.

- [x] Build workspace-level search text by traversing the panel while excluding descendants hidden by `hidden`, `.hidden` or `aria-hidden="true"`, so hidden subsection copy cannot cause a misleading workspace result.
- [x] Add an unexecuted source contract for the visible-text traversal; browser and automated acceptance remain postponed.

### December 17, 2026 — Exclude unavailable controls from global search

- [x] Skip controls hidden by their own state or a hidden/aria-hidden descendant section, without excluding controls merely because their workspace panel is inactive.
- [x] Add source-contract coverage for the visibility boundary; tests remain unexecuted.
- [ ] Verify conditional workspace states and keyboard navigation in browser/screen-reader acceptance after testing resumes.

### December 17, 2026 — Restore search results when returning to the search field

- [x] Rebuild the ranked results and restore the expanded state when the search field regains focus after an outside click dismissed the dropdown; the query remains intact.
- [x] Add an unexecuted source contract for the focus-to-refresh behaviour.
- [ ] Browser and keyboard acceptance remain postponed; tests were not run.

### December 17, 2026 — Accessible-name reference parsing

- [x] Correctly tokenize whitespace-separated `aria-labelledby` references so multiple accessible-name sources are all indexed by global settings search.
- [x] Add an unexecuted source contract to prevent regression.
- [ ] Keyboard and screen-reader acceptance remains open pending the postponed validation phase.

### December 17, 2026 — Settings search stylesheet ownership

- [x] Consolidate dropdown container, hidden-state and result-button styling into the dedicated search stylesheet; remove redundant generic overrides while preserving the feature's current scoped presentation.
- [x] Record the feature stylesheet ownership in `web/ASSETS.md`.
- [ ] Confirm visual equivalence and keyboard focus behaviour in a browser at supported widths; acceptance remains postponed.

### Implementation sequencing note — chat event parsing

- [x] Separate chat event payload parsing from the compatibility runtime as part of ongoing backend maintainability work.
- [ ] UI source cleanup and visual/accessibility acceptance remain outstanding and are not affected by this extraction.

### Implementation sequencing note — event dispatch decomposition

- [x] Move pure event-routing classification out of the compatibility runtime while preserving existing UI/runtime contracts.
- [ ] Outstanding UI source cleanup and operator/browser acceptance remain open. No UI acceptance status changes from this backend work.

### Implementation sequencing note — reaction-generation consistency

- [x] Remove canned event-reaction copy from the remaining compatibility path; optional reactions are now composed from event context rather than selected from fixed strings.
- [ ] UI roadmap acceptance remains separate and open; this runtime change does not constitute visual or accessibility verification.

### Implementation sequencing note — additional runtime decomposition

- [x] Isolate pure Streamer.bot event policy alongside the proactive-message policy while the dashboard remains in implementation-only mode.
- [ ] All outstanding UI source cleanup and operator/browser acceptance items remain open; runtime extraction does not count as UI acceptance.

### Implementation sequencing note — runtime work while UI acceptance is postponed

- [x] Continue non-visual runtime decomposition on `develop` while browser-based UI acceptance remains postponed; the proactive-message eligibility policy is now isolated from the compatibility runtime.
- [ ] UI-02 stylesheet consolidation, UI-04 status/confirmation consistency, UI-06 accessibility, UI-07 information hierarchy and UI-08 visual acceptance remain open as recorded below. No UI acceptance status is changed by runtime-only work.

### Character identity copy consistency

- [x] Remove inherited franchise-character references from the default voice guide and make default examples defer to the active owner-configured profile.
- [ ] Review the character editor/onboarding copy for the same owner-controlled identity model. Browser and automated acceptance remain postponed.

### Additional product identity cleanup

- [x] Replace the legacy hard-coded fictional persona with an original owner-configurable LocalCast AI companion default; character configuration remains the source of truth.
- [x] Retire the built-in franchise memory-card lookup so unrelated film lore cannot appear in default prompts.
- [x] Update character editor and setup-wizard copy to state that the owner defines the companion identity and that the starting profile is neutral and editable.

### Implementation work while acceptance is postponed

- [x] Rebuild global settings search as a dedicated `settings-search.js` module and isolate its dropdown styling in `settings-search.css`; navigation callbacks remain owned by the dashboard controller.
- [x] Continue source-level asset modularisation and document the new search asset boundary.
- [ ] Continue safe stylesheet cascade consolidation and accessibility/status renderer migration. Do not mark visual, browser or automated acceptance complete while testing is postponed.

# LocalCast AI — UI Roadmap

**Branch:** `develop`  
**Scope:** Dashboard, login, navigation, workspace layouts, visual design, accessibility and responsive behaviour.  
**Working method:** Implement the nine work packages as a coordinated pass when explicitly requested. Keep changes on `develop`. Do not use GitHub Actions. Separate source implementation from operator/browser acceptance; do not mark visual acceptance complete without it.

## Principles

- Preserve existing functionality, backend contracts, routes, setting names and element IDs unless a deliberate migration is documented.
- Keep the existing LocalCast AI visual identity; use Open WebUI v0.11.0 only as broad layout and usability inspiration, not as branding or copied implementation.
- Prefer consistent, calm, information-dense layouts over decorative elements.
- Make important actions, state and safety consequences clear. Avoid floating status bars and unnecessary persistent overlays.
- Keep user changes explicit; do not introduce automatic restarts or implicit destructive actions.
- Make each step small enough to review and accept before moving to the next.

## Ordered work

### UI-01 — Establish a visual baseline and design tokens
- [x] Record a source-level baseline for the login, shared shell, navigation and all 33 workspace panels, including existing responsive breakpoints and interaction hooks.
- [ ] Capture and visually verify login, shared shell, navigation and all 33 workspaces at desktop, tablet and mobile widths; this requires operator/browser acceptance.
- [x] Identify the existing colours, typography, spacing, radii, borders, shadows, surface levels, focus styles and control sizes from the source baseline.
- [x] Define a foundational shared set of CSS custom properties for the current palette, typography, spacing scale, radii, focus treatment, shadows and content width; apply them to foundational theme rules without changing their sampled values.
- [x] Record component-level baseline rules before changing individual workspaces: shared shell/sidebar, workspace cards, form controls, primary/secondary buttons, focus states and responsive navigation.

- **Acceptance:** Source baseline and component rules are documented and foundational tokens are in place. Final visual-equivalence acceptance remains open until desktop/tablet/mobile browser review confirms no unintended changes.

### UI-02 — Consolidate the stylesheet
- [x] Audit the extracted approximately 48 KB stylesheet and map repeated/overridden selectors to their owning components; inventory 451 rules, 262 selector strings and the most repeated shell/component families in `web/ASSETS.md`.
- [x] Complete the source-level cascade consolidation audit: remove exact duplicates (11 copies) and document the remaining 23 repeated selector families as intentional component/state/media-query variants. Current audit finds zero exact duplicate selector/declaration rules; no further merge is source-safe without a rendered baseline. Visual cascade acceptance remains open under UI-08.
- [x] Replace foundational repeated design values with UI-01 tokens where appropriate; continue migrating component-specific values during the remaining consolidation.
- [x] Preserve existing responsive breakpoints, state selectors and intentional workspace-specific exceptions during extraction and exact-duplicate cleanup.
- **Acceptance:** No unexplained duplicate override chains remain; all 33 workspaces retain their established layout and interaction states.

### UI-03 — Split the monolithic page into maintainable assets
- [x] Move CSS into `web/assets/css/tokens.css` and `web/assets/css/app.css`.
- [x] Move JavaScript into ordered static assets: `ui-core.js`, `event-guidance.js` and `app.js`; isolate shared status helpers and the event-guidance feature boundary while preserving classic-script globals.
- [x] Add a path-confined `/assets/` route to the Flask backend; Docker already copies the complete `web/` directory, so no additional image packaging rule is needed.
- [x] Preserve DOM IDs, data attributes, API routes, event wiring and settings contracts; load scripts in explicit dependency order.
- [x] Document the asset structure and remaining stylesheet cascade debt in `web/ASSETS.md`.
- **Acceptance:** The page is materially easier to navigate and maintain; assets load in the packaged Docker deployment; no feature or API behaviour is lost.

### UI-04 — Standardise the shared workspace shell
- [x] Standardise top-level workspace heading, introductory copy and content spacing through shared panel rules while retaining System's contextual intro.
- [x] Apply shared heading, card, action-row and responsive event-catalog layout rules; workspace-specific grids remain intact.
- [x] Reinforce the existing primary/secondary button hierarchy and consistent secondary action treatment.
- [x] Route ID-addressed status renderers and event-catalog/connection feedback through the shared polite announcement helper; preserve non-announced high-frequency telemetry/download progress.
- [x] Complete the source-level empty/loading/success/warning/error-state pass across all 33 workspace destinations, including dashboard, setup, personality/character/prompt, Streamer.bot, model management, viewer memory and all System panels. API/SSE renderers validate responses, retain last-successful data and expose empty/busy/error states where appropriate; browser/operator acceptance remains under UI-08.
- [x] Standardise consequential-action confirmation with one accessible dialog; explain consequences, style destructive confirmation distinctly, and retain typed confirmation for high-impact operations.
- **Acceptance:** Shared patterns look and behave consistently across all workspaces without flattening genuinely different workflows.

### UI-05 — Improve Events & reactions catalog navigation
- [x] Add live search across event names and source names.
- [x] Add source filtering and retain clear source-level grouping.
- [x] Add source-scoped Listen to all / Stop all actions with explicit confirmation.
- [x] Keep individual On (listen) and React (AI response) controls distinct; React remains dependent on On.
- [x] Preserve per-event guidance and explicit opt-in; bulk actions change On only and never alter React preferences.
- [x] Add responsive search/filter controls and source-level bulk actions for the full dynamic catalog; live visual acceptance remains in UI-08.
- **Acceptance:** Users can quickly find and manage events; bulk operations are predictable, scoped and do not override reaction preferences unexpectedly.

### UI-06 — Accessibility and interaction audit
- [x] Source-audit visible static and generated event/settings controls for persistent labels and accessible names; the remaining unlabeled JSON backing textareas are hidden implementation fields.
- [x] Add explicit accessible names to the visible search, model-selection, JSON-transfer, token and character-version controls that previously lacked one.
- [ ] Complete keyboard-only navigation and focus-order review for every workspace; visible focus styling and keyboard-operable event controls are implemented.
- [x] Migrate all ID-addressed dynamic status renderers plus event-catalog and connection-state messages to the shared polite announcement helper; 209 direct status assignments were routed through it. High-frequency download progress and GPU telemetry are deliberately excluded.
- [x] Complete the source-level review of non-ID-addressed result, validation and loading renderers across the main controller and feature modules (model manager, event subscriptions, live telemetry, settings search and shared UI). Malformed refreshes retain previous successful views; rendered and assistive-technology acceptance remains under UI-08.
- [x] Add polite atomic status semantics to the remaining manually updated workspace result regions; high-frequency telemetry/progress values are deliberately excluded to avoid noisy announcements.
- [ ] Check text, control and focus contrast; do not rely on colour alone to convey state.
- [x] Add explicit explanations for disabled CUDA selection/automatic hardware tuning and Streamer.bot actions disabled at the source.
- [x] Audit disabled-state explanations: all five statically disabled controls have resolved `aria-describedby` targets; runtime start/stop, profile reload, hardware apply, setup readiness, event React, action execution and transient busy states expose state-specific help or status. Dynamic browser/screen-reader acceptance remains part of UI-08.
- [x] Complete the static semantic markup review: one page H1, workspace H2 and nested H3 hierarchy, named header/main/navigation landmarks, no table markup requiring headers, all 146 static buttons and the skip link have accessible names. Generated controls and assistive-technology operation remain subject to UI-08.
- **Acceptance:** All important workflows can be completed by keyboard; controls and changing states have usable accessible names/announcements; contrast issues are resolved or documented.

### UI-07 — Information architecture and navigation clarity
- [x] Review all 31 visible navigation labels against their workspace IDs and task purpose; no misleading destination labels were found.
- [x] Confirm related destinations are grouped under the existing Dashboard, Overview, Personality, Streamer.bot, Model Management, Viewer Memory and System categories.
- [x] Preserve the shared workspace heading/intro pattern and System's destination-aware context; active destinations expose `aria-current="page"`.
- [x] Reduce long Memory workspace scrolling with per-viewer collapsible digests and bounded, keyboard-scrollable viewer record/timeline/fact regions. System destinations remain separated into focused panels; the advanced-settings inventory has category grouping and search filtering. Remaining visual scanability acceptance is part of UI-08.
- [x] Implement narrow-screen navigation with a bounded, scrollable two-column category layout and compact controls; browser acceptance remains part of UI-08.
- **Acceptance:** Users can predict where a task lives, current location is clear, and long workspaces are easier to scan.

### UI-08 — Responsive and visual acceptance pass
- [ ] Inspect login and every workspace at representative desktop, tablet and mobile viewport sizes (operator/browser acceptance required).
- [x] Add responsive event-catalog toolbar and source action wrapping.
- [ ] Inspect long labels, wide tables, nested cards and all remaining multi-column forms in browser.
- [ ] Browser-check the dashboard header's flexible LAN warning, right-aligned search field and correctly anchored/hidden search-results dropdown at desktop/tablet/mobile widths.
- [ ] Inspect empty, loading, success, warning, validation and error states.
- [ ] Check text zoom/reflow, overflow, sticky/fixed elements and touch target sizing in browser.
- [ ] Record and fix visual regressions found during the operator/browser pass.
- **Acceptance:** No clipped/overlapping controls or unintended horizontal scrolling at supported widths; primary workflows remain usable at each viewport.

### UI-09 — Final consistency and regression review
- [x] Revisit all 33 workspace destinations against shared source-level design rules: each has a unique navigation target and a workspace H2; the static page has one H1, no duplicate IDs, and no exact duplicate explanatory paragraphs. Responsive and visual acceptance remains under UI-08.
- [x] Add/retain source-level navigation mapping and asset-loading contract coverage; browser console/runtime and live asset-load acceptance remain outstanding.
- [x] Extend UI contract coverage for external assets, safe static serving, event filtering/bulk semantics and shared UI modules. Execution remains pending explicit test authorisation.
- [x] Record intentional stylesheet variants, generated-DOM/accessibility limitations and deferred visual/operator polish in `web/ASSETS.md` and this roadmap; UI-08 remains the explicit acceptance gate.
- **Acceptance:** UI roadmap items are either accepted or explicitly deferred with reasons; no known regressions are left undocumented.

## UI-01 baseline and token notes

- Source baseline: the login uses a centred access panel; the authenticated desktop shell uses a fixed left navigation rail with the workspace content offset to its right; tablet/mobile switch to horizontal, wrapping navigation and a full-width content area. The dashboard has 33 workspace panels and matching navigation destinations.
- Shared theme baseline: dark navy page (`#090e18`), layered blue/navy surfaces (`#172234`, `#1c2b40`, `#0d1726`), cool blue-grey borders, near-white primary text (`#edf3ff`), muted blue-grey secondary text (`#9eafc5`), teal/blue accents (`#65d8d0`, `#3977d4`), 11–18px common radii, and restrained card/focus shadows. Typography is Inter with system fallbacks.
- Core geometry baseline: main content max-width 1180px; standard page inset 22px; workspace card padding 22px; controls use 11px vertical / 13px horizontal padding; common spacing steps are 4, 8, 12, 16 and 22px. Compact cards commonly use 12px radii; primary workspace cards use 18px.
- Control baseline: dark inset input surface, 11px control radius, cool-blue border, teal focus border/ring; primary buttons use a blue gradient, secondary buttons use slate surfaces; checkboxes retain native accent-colour styling and 17px dimensions.
- Responsive source breakpoints include 860px for the sidebar-to-compact-navigation transition, 850px for the System workspace grid, 700px for event/control density and 640px/520px for narrower layouts. Workspace-specific breakpoints remain intentional until the consolidation pass.
- Foundational tokens are defined in `web/assets/css/tokens.css` (`--ui-*`). Their initial values are sampled from existing declarations; no palette redesign is part of UI-01. Core typography, page background, content width, primary card geometry, control padding, compact preformatted surface radius and focus treatment now consume tokens. Workspace-specific declarations remain untouched pending later work.
- Component baseline rules: workspace cards use layered surfaces and borders; controls use dark inset fields and a visible focus ring; primary actions use blue gradients while secondary actions use subdued slate surfaces; navigation uses a distinct active state; disabled controls reduce opacity and block interaction; responsive navigation changes form rather than disappearing.
- Visual screenshots and live interaction checks have not been performed. The source-level baseline is not a substitute for browser acceptance; do not mark UI-01 complete until the remaining visual review is done.

### December 17, 2026 — Dashboard header spacing and settings-search dropdown

- [x] Fix the empty search-results panel appearing while the settings search is idle. The results container now explicitly honours its hidden state despite the shared grid display rule.
- [x] Strengthen search indexing to include explicit and wrapping labels, accessible names, titles, placeholders, control text, IDs, workspace names and described-by text; include buttons and other useful controls.
- [x] Anchor the results dropdown to the search field itself and size it to that field rather than positioning it against the full viewport.
- [x] Let the LAN access warning flex across the available header space while keeping the search field consistently aligned at the right.
- [x] Add source-level UI contract coverage for the hidden dropdown and header flex/anchoring rules.
- [x] Add keyboard result navigation (Arrow Down) and Escape-to-clear; ensure the dropdown is a single-column, high-stacking-context list with wrapped labels.
- [ ] Browser-check actual search results, selection/navigation, no-result feedback and the authenticated header at desktop, tablet and mobile widths, including long LAN warning text. No tests, builds, deployment or GitHub Actions run.

## Coordinated UI implementation pass — 2026-12-17

- Externalised the inline CSS/JavaScript and added a safe, read-only `/assets/` serving route. The Dockerfile already copies `web/` recursively, so the existing packaging contract remains valid.
- Added shared status announcement helpers and isolated event descriptions/reaction guidance from the main dashboard controller.
- Added event/source search, source filtering, enabled-only filtering and source-scoped bulk listen controls. Bulk changes require confirmation and modify only the On subscription state; React preferences and guidance remain untouched.
- Standardised shared workspace heading/intro/action treatments and keyboard focus visibility; added accessible names to generated event controls and live status announcements.
- CSS cleanup removed 11 exact duplicate rules in the same cascade context. Remaining differing override chains are documented in `web/ASSETS.md`; they are not blindly collapsed because specificity and media-query order still determine layout.
- No tests, builds, browser checks, deployment or GitHub Actions were run. UI-01/UI-08 visual acceptance, remaining UI-02 cascade consolidation, and the full UI-06 audit remain open.

## Review notes

- Initial source inspection found 32 navigation destinations, each mapped to one workspace panel, and no duplicate element IDs.
- The inline stylesheet was approximately 46 KB and contained extensive repeated selector overrides; some shared sidebar selectors appeared up to 15 times.
- The dashboard HTML file was approximately 288 KB at the time of review.
- These are source-inspection observations, not browser-verified visual findings. Baseline screenshots and live responsive acceptance are still required.
- The existing project roadmaps remain the high-level product plans. This file is the dedicated, ordered UI implementation plan.

## Change log

- **2026-12-17:** Created the dedicated UI roadmap from the whole-dashboard source review. No UI roadmap item is marked complete by this creation.

- **2026-12-17:** UI-01 started. Recorded the source-level shell/workspace/component baseline and introduced foundational `--ui-*` tokens using existing theme values. Desktop/tablet/mobile visual capture and no-regression acceptance remain open; no tests, builds or browser checks were run.

- **2026-12-17:** Extended UI-01 token use to shared content geometry and core control/card primitives; documented concrete baseline values. Browser review is still outstanding, so UI-01 remains in progress.

- **2026-12-17:** Coordinated UI-01–UI-09 implementation pass started/completed at source level where marked. External assets, event catalog controls, shared styling/accessibility hooks and source contracts are implemented. Remaining tasks are explicitly left open for cascade cleanup and operator/browser acceptance; no tests/builds/browser checks were run.

- **2026-12-17:** Updated the UI contract fixture to read the extracted CSS/JavaScript assets and aligned the event-guidance assertions with the new module boundary. Tests remain unrun.


### Global settings search — follow-up correction

- [x] Search all workspace panels using control labels, contextual text, headings and descriptions rather than relying only on explicit label associations.
- [x] Navigate directly to matching controls and panels; add result keyboard traversal, listbox semantics and outside-click dismissal.
- [ ] Verify actual query results and navigation in the browser after the owner updates the installation.


### Global settings search — index completeness correction

- [x] Index controls regardless of whether they have an HTML id; include labelled controls, buttons and role=button actions.
- [x] Match all query terms across accessible names and setting metadata, and provide panel-level results for explanatory copy.
- [ ] Verify searches against real settings and confirm navigation in browser.

### Global settings search — keyboard focus handoff

- [x] Keep focus on the selected control after navigating from a search result; for workspace-level results, focus the destination heading.
- [x] Add an unexecuted source contract; actual keyboard/browser acceptance remains pending.

### Global settings search — accessible-name completeness

- [x] Include `aria-labelledby` references and combine available label, accessible-name, title and placeholder text when indexing controls.
- [x] Preserve contextual metadata and all-term matching so controls with icon/short visible labels remain discoverable through their accessible descriptions.
- [ ] Verify representative labelled-by controls and result navigation in the browser; automated validation remains postponed.


### December 17, 2026 — Global search rebuilt end-to-end

- [x] Replace the incremental search patchwork with a single ranked index over all workspace panels and their controls.
- [x] Normalize Unicode and punctuation; require every query term and rank exact/leading/word-boundary matches above broad matches.
- [x] Resolve labels through native label associations, explicit `for` labels, wrapping labels, accessible names, titles and placeholders.
- [x] Open results through the actual workspace navigation link, then scroll/focus the matched control; avoid relying on guessed tab/panel state transitions.
- [x] Rebuild dropdown markup/styling with explicit hidden-state handling, ranked result rows, context labels, keyboard selection and live no-results feedback.
- [ ] Browser verification against real workspace controls remains required. Automated tests/builds have not been run.


### Implementation work before UI acceptance

- [x] Keep search, header, navigation and responsive source implementation changes tracked separately from browser acceptance.
- [ ] Continue stylesheet consolidation and complete the source-level accessibility/status audit; visual/browser acceptance remains postponed.


### December 17, 2026 — Search controller modularisation

- [x] Move global settings/workspace search out of the monolithic dashboard controller into `web/assets/js/settings-search.js`.
- [x] Keep navigation ownership in the dashboard controller and inject the existing workspace navigation callbacks into the search module.
- [x] Load the search module explicitly before the dashboard controller and document the asset boundary.
- [ ] Browser and automated validation remain postponed; do not mark search accepted until the operator resumes testing.


### December 17, 2026 — Search presentation isolated

- [x] Move global search dropdown and result-row styling into `web/assets/css/settings-search.css`, loaded after the shared application stylesheet.
- [x] Remove the duplicate/overlapping search-results declarations from the main stylesheet and update asset documentation and source contracts.
- [ ] CSS cascade consolidation outside the search component remains implementation work; visual acceptance remains postponed.

### Implementation sequencing note — addressed-chat policy

- [x] Separate pure addressed-chat trigger decisions from the compatibility runtime while preserving existing UI/runtime contracts.
- [ ] Outstanding UI stylesheet, accessibility and operator/browser acceptance work remains unchanged. No UI validation was performed.

### Runtime implementation note — stream-session lifecycle

- [x] Extract stream-context reset responsibilities from the Docker runtime without changing UI/API contracts.
- [ ] All UI stylesheet, accessibility and operator/browser acceptance items remain as previously tracked. No UI validation was performed.

### Runtime implementation note — connection transition policy

- [x] Extract pure connection-status classification without changing connection status callbacks or dashboard contracts.
- [ ] Remaining stylesheet, accessibility and operator/browser acceptance work remains unchanged. No UI validation was performed.

### Runtime implementation note — production event routing

- [x] Extract pure event-route classification from the Docker runtime without changing dashboard/API contracts.
- [ ] Remaining stylesheet, accessibility and operator/browser acceptance work remains unchanged. No UI validation was performed.

### Runtime implementation note — production chat payload

- [x] Extract pure chat payload parsing without changing dashboard/API contracts.
- [ ] Remaining stylesheet, accessibility and operator/browser acceptance work remains unchanged. No UI validation was performed.

### Runtime implementation note — production chat identity and triggers

- [x] Extract chat identity normalization and connect the existing addressed-chat policy to the production runtime; no dashboard/API contract changes.
- [ ] Remaining stylesheet, accessibility and operator/browser acceptance work remains unchanged. No UI validation was performed.

### Runtime and setup identity consistency — December 17, 2026

- [x] Remove legacy character identity wording from setup overview, settings explanations, API health identity and operator-facing runtime messages.
- [x] Use the neutral companion preset and owner-managed character profile as the source of character identity.
- [ ] Remaining stylesheet, accessibility and operator/browser acceptance work remains unchanged. No UI validation was performed.


### December 17, 2026 — UI identity and settings consistency

- [x] Replace remaining legacy character labels in dashboard markup, tooltips, memory timelines, profile examples/reset flow, backup status and event guidance with neutral companion language.
- [x] Remove the retired personality preset from the UI and align the initial selected value with the backend's current default.
- [ ] Browser-inspect all affected Personality, Memory, Overview and Events workspaces after the testing phase resumes. No tests or browser checks were run.

### December 17, 2026 — Dashboard/runtime identity follow-through

- [x] Align the web application logger identity with LocalCast AI.
- [x] Ensure the one-time desktop migration maps the retired personality preset to the current neutral preset instead of reintroducing a removed dashboard option.
- [ ] Continue source-level UI/runtime identity consistency review. Browser, accessibility and visual acceptance remain postponed; no UI validation was performed.

### December 17, 2026 — Personality workspace schema alignment

- [x] Correct the dashboard's personality-preset allowlist so it exposes only the two unique backend-supported options.
- [x] Add a source contract to guard against future UI/backend preset drift.
- [ ] Browser inspection and runtime acceptance remain postponed; no UI validation was performed.

### December 17, 2026 — Production event context modularisation

- [x] Move pure event-context and scene metadata interpretation out of the production runtime without changing dashboard/API contracts.
- [x] Keep runtime call signatures stable through delegating wrappers; add unexecuted source-level policy contracts.
- [ ] UI/browser acceptance remains postponed; no UI validation was performed.

### December 17, 2026 — Event identity policy modularisation

- [x] Move stable event identity interpretation into the pure event policy module while retaining runtime deduplication state and timing.
- [x] No dashboard/API contract changes; add unexecuted policy contracts.
- [ ] UI/browser acceptance remains postponed; no UI validation was performed.

### December 17, 2026 — Stream context modularisation

- [x] Move stream-topic privacy filtering into a dedicated runtime policy module; no dashboard/API behaviour was intentionally changed.
- [x] Include the module in the backend image and add unexecuted policy contracts.
- [ ] Browser and UI acceptance remain postponed; no UI validation was performed.

### December 17, 2026 — Event guidance modularisation

- [x] Move deterministic event reaction guidance into the event policy module; dashboard/API contracts remain unchanged.
- [x] Add unexecuted contracts for event-specific and privacy-sensitive guidance.
- [ ] UI/browser acceptance remains postponed; no UI validation was performed.

### December 17, 2026 — Runtime transcript policy modularisation

- [x] Extract deterministic transcript policy/record shaping without changing dashboard or API behaviour.
- [x] Repair the backend Docker source list to include the new helper and existing production runtime policy dependencies.
- [x] Add unexecuted helper contracts; browser/UI acceptance remains postponed.

### December 17, 2026 — Accessible confirmations and workspace feedback

- [x] Add one reusable native-dialog confirmation surface with accessible title/description, Escape cancellation, focus handling and a distinct destructive-action treatment.
- [x] Replace all simple `window.confirm()` uses in the dashboard controller; preserve typed confirmations for high-impact operations.
- [x] Add an explicit confirmation before deleting viewer memory, including the permanent data consequence.
- [x] Add accessible names to previously unnamed visible model/search/configuration controls and polite atomic status semantics to manually updated workspace result regions.
- [x] Clarify in the character editor and setup wizard that companion identity is owner-defined and the starting profile is editable.
- [ ] UI-02 cascade consolidation, the remaining full accessibility audit and all desktop/tablet/mobile visual/browser acceptance remain open. No tests, builds or browser checks were run.

### December 17, 2026 — Dashboard source accessibility and interaction pass

- [x] Implement the shared confirmation dialog, improve control names and status announcements, and clarify owner-controlled companion identity.
- [x] Require confirmation before viewer memory deletion and preserve typed confirmations for high-impact changes.
- [ ] Remaining stylesheet cascade consolidation and the complete accessibility, keyboard, contrast and responsive acceptance passes remain open. No tests, builds or browser checks were run.

### December 17, 2026 — Dashboard source and runtime identity follow-up

- [x] No dashboard behaviour changes; the related compatibility fixtures now use the LocalCast identity.
- [ ] UI cascade, accessibility and responsive acceptance remain open as recorded above.

### December 17, 2026 — Dashboard shell selector repair

- [x] Repair the dangling `.header-search` selector that prevented the following desktop main-layout rule from being parsed as intended.
- [x] Add a source-level regression contract for the dashboard shell selector.
- [ ] Continue careful CSS cascade consolidation; desktop/tablet/mobile visual acceptance, keyboard review, contrast review and browser checks remain postponed.
- [x] No additional UI changes in this follow-up; the dashboard selector repair remains tracked above.

### December 17, 2026 — Runtime retirement follow-up

- [x] No visual/UI behaviour changes in this pass; README now accurately distinguishes the retired desktop entrypoint from the supported web/headless runtime.
- [ ] UI-02 CSS cascade consolidation and the complete accessibility, keyboard, contrast and responsive acceptance passes remain open. No tests or browser checks were run.
- [x] No dashboard changes; the retirement source contract protects product documentation consistency only.
- [x] No dashboard behaviour changes; retirement source contracts are documented in the product and v1.1 roadmaps.

### December 17, 2026 — Infrastructure follow-up

- [x] Container naming now reflects LocalCast AI; this does not change dashboard presentation.
- [ ] UI-02 cascade consolidation remains open. The stylesheet contains ordered legacy and final shell overrides; reordering/removing them without desktop/tablet/mobile visual acceptance could regress the layout. No browser checks were run.

### December 17, 2026 — Shared dashboard status announcements

- [x] Route all 209 ID-addressed status text assignments in app.js through the shared announcement helper.
- [x] Migrate event-catalog filtering/bulk-action feedback and connection-state status rendering to the same helper.
- [x] Make shared announcements atomic for assistive technology.
- [x] Keep rapidly changing download progress and GPU telemetry out of additional live announcements to avoid excessive screen-reader output.
- [x] Add an unexecuted source contract preventing ID-addressed status updates from bypassing the helper.
- [ ] Finish the wider result/validation/loading audit and visual/keyboard acceptance. CSS cascade consolidation remains open because the remaining repeated rules have different specificity and media-query behaviour.

### December 17, 2026 — Status migration source review

- [x] Correct the announcement helper boundary so all 209 ID-addressed status assignments close their helper calls at the actual JavaScript statement boundary, including expressions containing semicolons in text.
- [x] Migrate the event-catalog renderer's local status node and connection-status renderer; only the high-frequency GPU telemetry status remains a direct status-node update.
- [x] Source-inspect static controls: the only controls without explicit labels are four hidden JSON backing textareas, not visible user controls.
- [ ] Disabled-control explanation audit, semantic/landmark review, contrast review and browser keyboard acceptance remain open. No tests or builds were run.

### December 17, 2026 — Disabled-control explanation pass

- [x] Explain why CUDA is unavailable when no supported GPU is detected, and explain why automatic tuning locks manual inference controls.
- [x] Explain disabled Streamer.bot actions directly in the option label and title.
- [x] Add unexecuted source contracts for both explanations.
- [ ] Continue the remaining disabled-control explanation, contrast, semantic and keyboard review. No tests or browser checks were run.

### December 17, 2026 — Safe CSS token consolidation

- [x] Replace 16 remaining exact occurrences of existing shared surface, accent and status colour literals with their identical `--ui-*` token references.
- [x] Preserve every selector, declaration order, media query, specificity and original colour value.
- [ ] Differing selector override chains remain open for a deliberate cascade rewrite after visual acceptance; no CSS rules were merged or reordered. No browser checks were run.

### December 17, 2026 — Announcement noise and hardware control safeguards

- [x] Skip unchanged announcement text so periodic dashboard polling does not repeatedly announce an identical state.
- [x] Remove live-region semantics from the rapidly refreshed GPU telemetry summary while retaining visible telemetry.
- [x] Disable CUDA selection until hardware discovery has confirmed GPU availability; explain the initial, unavailable and automatic-tuning states.
- [x] Add source contracts for the initial CUDA guard and quiet telemetry region; tests remain unexecuted.

### December 17, 2026 — Status renderer completion and narrow navigation source review

- [x] Route llama readiness state through the shared status helper without turning its frequently refreshed value into a live announcement.
- [x] Keep only per-GPU telemetry card text as direct dynamic telemetry output; the aggregate telemetry summary remains visible but not a live region.
- [x] Record the existing narrow-screen navigation implementation as source-complete: bounded scroll area, two-column category groups and compact touch-sized controls.
- [ ] Browser acceptance of navigation, focus order and responsive layout remains open.

### December 17, 2026 — Disabled model/setup action explanations

- [x] Associate the GGUF download action with a visible/accessibly referenced explanation covering repository inspection, public-access requirements, selected-file readiness and active downloads.
- [x] Associate setup completion/reopen actions with their current setup-status explanation.
- [x] Associate manual hardware controls with the automatic-tuning/CUDA availability explanation.
- [x] Add source-contract coverage for disabled model/setup actions; tests remain unexecuted.
- [ ] Remaining disabled-control audit for other dynamic states and full browser/keyboard acceptance remains open.

### December 17, 2026 — GGUF disabled-action description wiring

- [x] Add the actual visible explanation element referenced by the GGUF download button's aria-describedby attribute.
- [x] Keep the explanation text synchronised with repository inspection, public-access eligibility, selected-file readiness and active-download state.
- [x] Add source-contract coverage for the referenced element and its dynamic reason text; tests remain unexecuted.

### December 17, 2026 — Connection status announcement deduplication

- [x] Suppress repeated unchanged connection-state announcements as well as unchanged ID-addressed status messages.
- [x] Preserve status text, semantic role, tone class and atomic polite announcement when the state actually changes.
- [x] Add an unexecuted source contract for unchanged connection-state suppression.


### December 17, 2026 — Search dropdown CSS source cleanup

- [x] Merge the duplicated header search-results dropdown rule into one declaration and remove a redundant repeated hidden-state rule without changing the responsive breakpoint order.
- [x] Preserve the generic dropdown sizing fallback separately from the header-specific rule.
- [ ] Remaining app-shell cascade consolidation, full accessibility audit and desktop/tablet/mobile visual acceptance remain open; no tests, builds or browser checks were run.


### December 17, 2026 — Model download state explanation consistency

- [x] Keep the disabled Download selected GGUF explanation synchronized with current download activity and repository/file selection, including clearing stale active-download guidance after completion or cancellation.
- [x] Add source-contract coverage; automated validation remains postponed.
- [ ] Continue the broader disabled-control and result/validation/loading audit; browser, keyboard, contrast and responsive acceptance remain open. No tests or browser checks were run.


### December 17, 2026 — Advanced settings control guidance

- [x] Explain read-only advanced settings and link the operator's next step to the Streamer.bot workspace.
- [x] Explain why a setting becomes disabled while a pending reset-to-default is queued, using an `aria-describedby` association that updates with the control state.
- [x] Add source-contract coverage; no tests or browser checks were run.
- [ ] Full keyboard, screen-reader, contrast and responsive acceptance remains open.

### December 17, 2026 — Runtime documentation consistency

- [x] Correct the development guide so it no longer describes the retired `streamerbot_ai.py` notice as an active compatibility runtime.
- [ ] Remaining visual, keyboard, contrast and responsive acceptance remains open; no browser checks or tests were run.

### December 17, 2026 — Event reaction dependency guidance

- [x] Explain directly beside the event description that Listen must be enabled before React can be selected; remove the explanation when the dependency is satisfied.
- [x] Add source-contract coverage. Keyboard, screen-reader and responsive visual acceptance remain open; no tests or browser checks were run.

### December 17, 2026 — Event catalogue filter state synchronisation

- [x] Keep the Enabled-only filter and live result count synchronised when an individual Listen preference changes; the filter remains a view-only control and does not alter saved preferences.
- [x] Add source-contract coverage. Browser/keyboard acceptance remains postponed.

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
- [x] Superseded by the implementation below: optional authenticated OBS WebSocket v5 `GetStreamStatus` reconciliation is already implemented, with lifecycle events remaining authoritative and unknown preserved when OBS is unavailable/unconfigured.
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


### December 17, 2026 — Global search failure and top-banner geometry correction

- [x] Fix the global search indexer crash caused by accessing element-only properties on text nodes; text nodes are now handled before element visibility checks.
- [x] Establish one final desktop header rule: fixed top banner at 68px, with main content beginning immediately below it and no duplicate top margin.
- [x] Restore normal in-flow header positioning on compact screens; show the brand and stack the LAN notice and search without the desktop sidebar offset.
- [ ] Browser-check real search queries, result selection/navigation, empty results, fixed-header scrolling and desktop/tablet/mobile spacing. No tests, builds, browser checks, deployments or GitHub Actions were run.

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

### December 17, 2026 — Automatic hardware tuning feedback

- [x] Refresh all automatic values, including parallel slots, when Automatic tuning is selected and whenever the explicit inference-GPU selection changes.
- [x] Keep CPU-only automatic fallback visible when no inference GPU is selected, including zero GPU layers.
- [ ] Browser acceptance of recommendation updates and the save/apply messaging remains postponed. Automatic container recreation is not exposed to the web backend because it would require granting the dashboard Docker-daemon control; the host-side apply helper remains an explicit operation.

### December 17, 2026 — Hardware inference navigation and apply workflow

- [x] Make Hardware & inference settings directly discoverable in the Model Management sidebar while retaining its Configuration destination.
- [x] Replace the misleading generic restart note with clear save-then-confirm-apply guidance; remove the obsolete copy-command control from the hardware page.
- [x] Extend hardware configuration requests beyond the generic 15-second UI timeout and provide a clear distinction between GPU telemetry and inference configuration detection.
- [x] Register the confirmed host-side inference apply endpoint in the backend mutation allowlist; keep the operation restricted to the fixed llama-only host helper.
- [ ] Install the systemd socket service on the operator host, recreate the backend with the dedicated group/mount, and verify hardware detection and confirmed llama-only apply. Runtime/browser acceptance remains postponed; no tests, builds, deployments, GitHub Actions or main changes performed.


### December 17, 2026 — Hardware apply installer build-context compatibility

- [x] Exclude host `runtime/` state from Docker build contexts so the protected inference-apply socket cannot make backend image builds fail with a permission error.
- [x] Keep the existing runtime bind mounts intact; host telemetry and the restricted apply socket remain runtime-only resources.
- [ ] Operator rebuild and dashboard GPU-selector acceptance remain outstanding. No tests, builds or browser checks were run.


> December 17, 2026: v1.1 cleanup removed the obsolete base-style and 248px navigation generations, and extracted live hardware telemetry rendering into `dashboard-live.js`. Remaining CSS visual acceptance is tracked in [ROADMAP_V1.1.md](ROADMAP_V1.1.md).


> December 17, 2026 event correction: ad-break warning and actual-start notifications now share one ten-minute-minimum reaction cooldown; unrelated events retain independent cooldowns. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md).


> December 17, 2026 documentation follow-through: `CHANGELOG.md` now records the dashboard module boundaries and stylesheet cleanup and points to the canonical System → Hardware & inference settings workspace. This remains a development changelog, not release approval.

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


### December 23, 2026 — V1.4 Commands & Redeems workspace foundation
- [x] Add a normal Stream → STREAM & INTEGRATIONS navigation entry for Commands & Redeems.
- [x] Add an initial command-profile editor for discovered commands, per-item prompt/template, disabled-by-default activation, role selection, cooldown and a named integer RNG value.
- [x] Connect the editor to authenticated profile list/save/delete/preview APIs; offline preview is no-send.
- [ ] Complete redeem event observation, typed live dispatch, richer profile controls, diagnostics/history, accessibility/responsive review and live acceptance. The old Commands & triggers destination and Python passthrough remain until parity is proven.


### December 23, 2026 — V1.4 typed command adapter
- [x] Strictly validate the documented Command.Triggered event shape and resolve only one exact matching command profile.
- [ ] Connect the typed adapter to the dedicated native dispatch worker after provider identity and delivery-deduplication contracts are verified. No live command/redeem response path is enabled yet.


### December 23, 2026 — V1.4 dispatch policy foundation
- [x] Add a transport-independent eligibility gate for disabled/observe-only profiles, explicit permission checks, profile/per-user cooldowns and rolling rate limits.
- [ ] Live worker integration, provider role mapping verification, event deduplication, output delivery, browser acceptance and test execution remain outstanding. Legacy passthrough remains required.


### December 23, 2026 — V1.4 asynchronous dispatch foundation
- [x] Add a bounded asynchronous handoff primitive with mandatory provider event identity and duplicate suppression; snapshot queued context to avoid mutation races.
- [ ] Runtime worker integration, verified provider identity, persistent idempotency, delivery, diagnostics and UI acceptance remain outstanding. Legacy passthrough remains in place.


### December 23, 2026 — V1.4 dispatch orchestration foundation
- [x] Add a validated orchestration service that normalizes profiles, bounds typed context and applies eligibility checks before handler handoff.
- [ ] No live event intake, inference or output is connected. Provider event identity and schema acceptance remain prerequisites; legacy passthrough stays active.


### December 23, 2026 — Command identity matching foundation
- [x] Add backend catalog normalization and conservative exact-trigger matching to canonical per-command profile identity, with ambiguity and collision rejection.
- [ ] UI discovery still needs to expose identity provenance and distinguish provider-ID-backed entries from name-only fallback entries. No live event or output path is connected.


### December 23, 2026 — Command subscription planning foundation
- [x] Backend planner can determine when a verified Command.Triggered subscription is needed for enabled native command profiles while preserving existing subscriptions.
- [ ] Runtime/reconnect reconciliation and UI visibility of effective native subscriptions remain outstanding. No live dispatch or output path is connected.


### December 23, 2026 — Runtime subscription reconciliation
- [x] Runtime now reconciles enabled native command profiles against the live Streamer.bot event catalog after capability discovery, including reconnects, and requires a matching Subscribe acknowledgement.
- [ ] The workspace does not yet display effective/acknowledged native subscription state or trigger immediate reconciliation after profile edits. Typed event handling and output remain disconnected.


### December 23, 2026 — Native command event observation
- [x] Runtime now observes and correlates incoming `Command.Triggered` events against the discovered command catalog and saved profiles, without sending output.
- [ ] UI still needs bounded observation/acknowledgement diagnostics and clear delivery-identity status. Do not expose raw event payloads. Live responses remain disabled pending verified provider delivery identity.


> December 23, 2026 V1.4 runtime import integrity repair: restored the two native command modules imported by the headless runtime after branch inspection found them missing. The observer remains no-output and the subscription planner only adds the documented command event when an enabled response-capable profile and validated catalog entry both exist. Focused tests and runtime import/smoke validation are still required; no live response path is enabled and the Python passthrough remains active.


> December 23, 2026 V1.4 GetEvents contract correction: the subscription planner now consumes the actual category-keyed GetEvents catalog (string event names or name descriptors), rather than an assumed flat list. Added observer/planner regression coverage for redaction, ambiguity, catalog validation, preserving existing subscriptions and disabled/observe-only profiles. Tests are committed but unexecuted; live response handling remains disabled and the Python passthrough remains active.


> December 23, 2026 V1.5 platform independence direction: added `ROADMAP_V1.5.md` on `develop`. The long-term UX will support native platform connections and application-owned commands/redeems, with Streamer.bot as an optional provider rather than a requirement. V1.4 remains the current delivery scope and still uses Streamer.bot as its initial transport. No direct Twitch/Kick/YouTube connection or runtime behavior is implemented by this roadmap entry.


### December 23, 2026 — Commands & Redeems multi-source RNG controls
- [x] Commands & Redeems editor now supports multiple named RNG sources (up to the backend limit), integer/decimal types, inclusive min/max and decimal precision.
- [x] Loading and saving a profile preserves all configured RNG sources rather than only the first entry.
- [ ] Improve validation feedback and verify full browser save/reload/preview behavior. This is profile editing only; it does not activate live dispatch or retire the Python passthrough.


### December 23, 2026 — RNG editor validation
- [x] Added pre-submit checks for variable names, duplicate names, bounded finite ranges, integer bounds and decimal precision; dynamically generated controls have associated labels.
- [ ] Full browser save/reload/preview verification remains outstanding, as does live command event/output integration.
