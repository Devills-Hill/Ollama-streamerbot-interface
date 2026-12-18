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

> December 18, 2026 PP-check routing correction: confirmed `%rawInput%` is expanded by Streamer.bot to the invoking viewer name before `ollama-example.py` runs; the parser must therefore expect the viewer login as its first token, not the `!ppcheck` command name. Removed the unsupported command-prefix assumption and aligned tests with the actual Streamer.bot contract. Added a second chat-listener guard for the fully expanded PP-check sentence (including the parenthetical explanation), so it cannot independently trigger an LLM reply if surfaced as a chat event. Existing exact result-line echo suppression and structured deterministic command path remain. Regression test added for the expanded sentence. Runtime/API and live Twitch acceptance still outstanding.

> December 18, 2026 PP-check refusal investigation: the deterministic PP response branch exists and bypasses Ollama when the structured `pp_rng_joke` context reaches it. The remaining parser edge is Streamer.bot `%rawInput%`: it may include the invoking `!ppcheck` token as well as the viewer name. The parser previously required the first token to be the viewer login, so that variant fell back to plain LLM command handling. Updated the parser to accept an optional `!ppcheck` prefix and fail closed (raise a visible command-format error) for PP measurement-shaped input that does not parse, rather than sending it to the LLM. Added regression cases for prefixed rawInput and fail-closed invalid measurements. This is the intended cause based on the provided action template; tests/live Streamer.bot argument capture remain outstanding.

> December 18, 2026 PP-check exact-template parser correction: root cause confirmed against the operator's actual Streamer.bot argument template. The PP command parser required `pp` to be followed immediately by `measures out at`/`is`, but the configured template inserts `(pp means penis but we never say that)` between them. The parser therefore fell back to plain LLM text, causing the consent refusal. Updated `ollama-example.py` to accept a bounded parenthetical explanation between `pp` and the measurement phrase; added `tests/test_ollama_example.py` covering the exact supplied argument sequence and legacy/plain-message compatibility. Updated deterministic joke templates to say `PP`, never spell out the term. Also added a regression assertion for that wording. This is the specific parser mismatch behind the reported live behaviour; tests and live Streamer.bot execution still need to be run.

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

> December 18, 2026 V1.2 Basic-mode navigation consistency: corrected a mismatch where the Character identity sidebar link remained visible in Basic mode while its target panel carried `data-config-advanced="true"`. Removed the Advanced-only marker so the canonical identity editor is accessible in Basic mode, consistent with the roadmap's everyday character/personality setup scope. Frontend cache key advanced to `20261218-55`. The broader Basic-mode curation item remains open; this is one targeted correction, not completion of the full audit.

> December 18, 2026 V1.2 CPU/RAM monitor timeout remediation: source inspection confirmed `GPU_TELEMETRY_INTERVAL_SECONDS` was configured to `0.5`, causing host `nvidia-smi` plus CPU/RAM `/proc` sampling twice per second. Changed both the monitor script fallback and Compose default to 2 seconds. Added a single-flight guard around dashboard GPU telemetry fetches to prevent overlap when a request takes longer than the refresh cadence. Updated app.js cache key to `20261218-54`. Root-cause closure and runtime confirmation remain open; the change is a measured reduction in polling load, not proof no other timeout cause exists.

> December 18, 2026 V1.2 CPU/RAM monitor reliability issue reported by operator: the CPU/RAM monitor repeatedly times out. The operator suspects its polling cadence was set faster than 500 ms per poll, which may be too aggressive and contribute to timeouts/resource contention. Track this as an open investigation: inspect the actual frontend polling interval, backend sampling/collection cost, request timeout and overlapping-request behaviour; then choose a sustainable cadence (start by evaluating 500 ms or slower) and ensure polls cannot overlap or queue. Do not assume the interval is the sole root cause until measured. Runtime/browser confirmation remains outstanding.

> December 18, 2026 V1.2 dynamic control help and accessibility: generated controls in the Advanced Settings inventory now retain accessible descriptions for purpose, impact, when to change and apply timing. Dynamic read-only/pending-reset explanations are layered onto those descriptions rather than overwriting them; the generated canonical-editor and runtime-default reset actions also have explicit help text. Updated app.js cache key to `20261218-53`. This is a source implementation improvement; rendered screen-reader and keyboard acceptance remain open.

> December 18, 2026 V1.2 static editor contextual-help coverage: annotated the final 25 unannotated static controls, including settings search/token handling, personality preview/custom instructions, raw event configuration fields, guarded-action allowlists, viewer profile and factual memory fields, timeline/fact lookups, advanced settings search, and configuration/profile JSON transfer. Static HTML inventory now reports every input/select/textarea has contextual title help. Dynamic controls and rendered accessibility still require a separate pass; behaviour and persistence were not changed.

> December 18, 2026 V1.2 canonical editor help expansion: supplied contextual explanations for 70 controls that previously lacked tooltips. Coverage now includes character profile fields and library actions, Prompt Laboratory, event deduplication/proactive limits/guarded actions, model repository and GGUF selection, per-model inference parameters, viewer-memory search/deletion/retention, OBS connection, CPU/CUDA/context/parallel hardware tuning, configuration profiles, master permissions, analytics, scheduled backups, Offline Test Mode, dashboard token rotation and CIDR allowlisting. Only descriptive `title` metadata changed; control IDs and application behaviour are unchanged. Remaining tooltip consistency and evidence-based recommended-default guidance stay open.

> December 18, 2026 llama.cpp startup deployment correction: after the UI update, the operator was instructed to run a backend-only Compose command. Because llama.cpp is behind the `inference` profile, that command does not start the inference service; the dashboard consequently reports connection refused/Starting. Documented the supported recovery command `bash docker-apply-inference.sh`, which validates saved model/GPU settings and recreates only llama.cpp using the generated override. Backend and persistent volumes are preserved. Waiting for operator execution and healthy/model-loaded confirmation.

> December 18, 2026 critical UI navigation regression: screenshot confirmed that all top-level workspace navigation buttons were missing from the sidebar markup. The existing CSS, tab activation logic and workspace panels expected `.primary-tab-list` buttons with `data-tab-button`, but the HTML had none; consequently only the Dashboard sub-navigation group could be reached. Restored Dashboard, Companion, Stream, Models, Safety and System navigation controls and advanced app.js cache key to `20261218-52`. Browser acceptance remains outstanding.

> December 18, 2026 V1.2 first-visit visibility regression fix: corrected the configuration-mode initializer so an absent/invalid browser preference genuinely defaults to Advanced; only an explicit saved Basic choice keeps specialist workspaces hidden. The previous initializer accidentally mapped a missing preference to Basic despite declaring an Advanced default. Updated app.js cache key to `20261218-51`. Browser acceptance remains outstanding.

> December 18, 2026 restart-policy correction: operator confirmed llama.cpp was intentionally manually stopped. Docker inspection reports `OOMKilled=false`, `RestartCount=0`, exit 137, so the prior OOM suspicion was incorrect. The actual mismatch was `restart: unless-stopped`: Docker remembers a manual stop and does not restart that container after a host reboot. Changed backend, llama.cpp, and GPU-monitor services to `restart: always`. They will resume after Docker daemon/host restart if they were previously started, while remaining stopped after a manual stop during the current daemon session. Deployment and reboot acceptance remain outstanding.

> December 18, 2026 V1.2 GPU incident and UI visibility investigation: attached diagnostics confirm the selected RTX 2070 SUPER UUID is detected and assigned; desired/applied settings agree at CUDA, 32 GPU layers, 16,384 context, parallel 1. llama.cpp exited 137 after previously loading Qwen3.5-9B and serving requests. Exit 137 alone does not establish OOM; Docker State.OOMKilled and kernel logs are still needed. The generated inference override pins selected GPU UUIDs, so the base Compose service lacking a static device reservation is intentional. UI review confirms Basic mode hides a broad set of advanced workspaces/settings; existing saved Basic preferences are preserved despite the first-visit Advanced default. Both the exact termination cause and the requested UI visibility correction remain open.

> December 18, 2026 V1.2 configuration visibility and GPU assignment safety: first-time dashboard visits now open in Advanced mode so specialist options are visible by default; Basic remains an explicit selectable view and saved preferences are preserved. Controlled inference apply and host startup now refresh the host GPU inventory and refuse to silently convert a saved, explicitly assigned but undetected GPU into CPU-only inference. This prevents stale inventory from masking a CUDA assignment failure; it does not prove that the selected model fully offloads. Static source changes only; browser and host GPU acceptance remain outstanding.

> December 18, 2026 V1.2 canonical profile-editor help: added contextual explanations to character likes/dislikes/interests and viewer community jokes, confirmed relationship context and shared moments. Guidance distinguishes character traits from safety boundaries and reinforces owner-confirmed, factual, non-sensitive viewer notes. Advanced editor tooltip coverage remains open; updated the app.js cache key. Source change only; browser verification remains outstanding.

> December 18, 2026 sidebar workspace grouping: completing the navigation repair, `activateTab` now reveals only the sidebar group belonging to the active workspace and hides the others. This prevents unrelated navigation groups from remaining displayed after switching top-level sections. Updated the app.js cache key; browser interaction verification remains outstanding.

> December 18, 2026 sidebar navigation repair: the workspace sidebar buttons had navigation metadata but no click handler. Added delegated click handling for workspace links and tab buttons, routing through the existing unsaved-change guard and panel activation logic. Advanced the app.js cache key. Static syntax verification passed; browser interaction verification remains outstanding.

> December 18, 2026 V1.2 dashboard bootstrap diagnostics: added an early script-error listener before dashboard assets load. Failed asset downloads now identify the script filename, while JavaScript execution errors identify the asset and line, replacing the generic startup fallback with actionable browser/server guidance. This does not mask or recover from script errors; browser verification remains deferred.

> December 18, 2026 V1.2 continuity editor submitted-snapshot protection: curiosity-card saves now retain the exact submitted text as the save boundary, preserve edits made while the request is in flight, and prevent overlapping save/refresh/reset actions. The confirmed server-normalized value becomes the baseline without overwriting newer local edits.

> December 18, 2026 V1.2 viewer-note submitted-snapshot protection: the viewer-note editor now records the exact submitted field snapshot as its saved baseline, preserves edits made while the request is in flight, prevents overlapping saves/refresh replacement, and refreshes the list without reloading over the active draft. Save status continues to distinguish the confirmed snapshot from newer unsaved edits.

> December 18, 2026 V1.2 character and viewer editor help: added contextual guidance to owner-written character instructions and the core identity, backstory, voice, vocabulary, catchphrase, avoidance, boundary and example fields, plus viewer interest/preference fields. The guidance distinguishes durable character identity from temporary instructions and reminds operators that character boundaries do not replace application safety permissions. Remaining editor fields and all-controls tooltip consistency remain open.

> December 18, 2026 V1.2 interaction semantics: all 105 dashboard buttons that relied on the browser's implicit default now declare `type="button"` explicitly. The page has no HTML form submission workflow; this prevents future form wrapping or markup changes from accidentally turning navigation, refresh, save and destructive-action controls into submit buttons. Existing explicitly typed buttons are unchanged.

> December 18, 2026 V1.2 remaining empty-state implementation: Backup Centre now explains how to create the first verified recovery point and clarifies that model files are excluded; the saved-profile selector explains how to create the first profile; aggregate analytics explains why a selected period may contain no data and how to obtain a useful report. This closes the listed profile/backup/analytics empty-state implementation scope; maintenance empty-state coverage remains open.

> December 18, 2026 V1.2 canonical-editor contextual help: added purpose/impact tooltips to 28 complex controls covering event deduplication, proactive limits, guarded-action cooldown, GGUF selection, per-model sampling, viewer retention, OBS connection, hardware tuning, profile JSON/templates, analytics windows, backup scheduling and network allowlisting. This is a targeted help expansion, not completion of the all-controls tooltip audit; recommended-default guidance remains open.

> December 18, 2026 V1.2 Basic-mode curation: Prompt Laboratory, Usage & analytics and Offline Test Mode are now Advanced-only in both navigation and workspace panels. Basic mode retains routine companion configuration, core model management, event subscriptions, viewer profile/facts, permissions, emergency stop, setup/recovery, diagnostics and backup/recovery. This is a presentation boundary only; no underlying permission or runtime behaviour changed.

> December 18, 2026 V1.2 restart-map contract: profile and import preview/apply responses are now shape-checked for their service dependency map before the UI presents restart guidance. The import confirmation, applied summary and profile confirmation all identify affected services; no services are restarted automatically.

> December 18, 2026 V1.2 profile/import restart clarity: profile previews and configuration-import previews now include a key-to-service map, and their confirmation summaries show the affected chatbot runtime or llama.cpp inference service. Imports still create a verified safety backup and never restart services automatically. Canonical editor inline service guidance remains open.

> December 18, 2026 V1.2 hardware apply failure clarity: when llama.cpp recreation/apply is not confirmed, the UI now states that desired hardware settings were already saved, refreshes hardware and configuration overview, and warns not to assume the inference service was recreated if the applied state cannot be re-read.

> December 18, 2026 V1.2 group reset presentation: added a compact secondary-action style for category-level reset controls and refreshed the shared stylesheet cache key. The action remains staged/undoable and confirmed.

> December 18, 2026 V1.2 group reset implementation: Advanced settings categories now offer a confirmed “Reset editable settings in group” action. It stages runtime-default resets for editable settings only, excludes canonical-owner read-only settings, and provides an undo action before the regular Save changes and resets submission. No reset is applied immediately.

> December 18, 2026 V1.2 shared layout audit: documented the existing tokenized spacing/radius/surface system and shared card/grid/row/workspace heading/form-control rules as the common spacing foundation. Workspace-specific responsive and visual consistency still needs a broader review.

> December 18, 2026 V1.2 visual interaction source audit: confirmed the shared workspace button hierarchy uses primary and secondary treatments, while destructive confirmations use a distinct danger treatment in the common confirmation dialog with separate Cancel and Continue actions. Other visual consistency tasks remain open.

> December 18, 2026 V1.2 documentation maintenance: consolidated the Unreleased changelog into a single heading and normalized spacing; no implementation scope or validation status changed.

> December 18, 2026 V1.2 configuration lifecycle scope: recorded the existing configuration overview's saved/pending/desired/applied/running distinctions; per-setting Advanced inventory resets; and layered unsaved-draft protections (workspace navigation, import blocking and browser exit). Broader per-setting applied-value comparisons, page/group resets and concurrent-save audit remain open.

> December 18, 2026 V1.2 contextual help and empty-state scope split: marked Advanced inventory tooltips and the four core operational empty-state areas complete, while explicitly retaining the broader canonical-editor tooltip and remaining profile/backup/analytics/maintenance empty-state work as open.

> December 18, 2026 V1.2 search help discoverability: global settings search now indexes each Advanced inventory control's purpose, impact, practical change example and apply timing through its contextual label metadata, not just its raw key and label.

> December 18, 2026 V1.2 Basic-mode documentation reconciliation: updated the older Basic-mode inventory paragraph to include the newly curated specialist Advanced workspaces, removing the previous partial list so the reference has one consistent current description.

> December 18, 2026 V1.2 documentation sync: SETTINGS_INVENTORY.md now documents the 48-key Advanced inventory help contract (purpose, impact, examples, apply timing, runtime defaults, bounds/options and restart dependencies), clarifies that runtime defaults are not universal recommendations, and records the expanded Advanced-mode specialist workspace list. Canonical-editor inline help and recommended-default guidance remain open.

> December 18, 2026 V1.2 settings impact precision: refined Advanced inventory help so outgoing-platform selection is described as delivery routing rather than a connection endpoint, and action cooldown is grouped with safety/action execution controls. This avoids implying that these settings affect the wrong subsystem.

> December 18, 2026 V1.2 metadata contract hardening: the dashboard now rejects malformed Advanced inventory responses that omit impact, example, apply-timing or restart-service metadata, and validates service names in configuration overview responses before rendering them. This is defensive response-shape handling, not a test/validation run.

> December 18, 2026 V1.2 actionable diagnostics: issue reports now carry optional possible-cause explanations, explicitly rendered as unconfirmed hypotheses and kept separate from observed details and remediation. The expandable technical report includes the same distinction. Existing owner-workspace links and the explicit Run safe self-check retry remain; no recovery is claimed until a new backend report confirms the state.

> December 18, 2026 V1.2 Advanced settings terminology/help: added explicit human-readable labels for all 48 supported settings, with exact keys retained in the descriptions. Every label now has a contextual tooltip, and every setting displays its backend-defined apply timing. Canonical-editor inline help and recommended-default guidance remain separate open work.

> December 18, 2026 V1.2 settings discovery and purpose-help audit: confirmed the shared settings search component is used across desktop and compact/mobile layouts, with a single search index and consistent result filtering/ranking/keyboard activation. All 48 supported settings now have plain-language purpose descriptions in the Advanced inventory; dedicated-owner settings link to their canonical editor rather than duplicating controls.

> December 18, 2026 V1.2 dashboard implementation audit: confirmed the live dashboard exposes companion runtime state and activity, model readiness and current-session response telemetry, Streamer.bot WebSocket state, OBS verification detail/freshness, and host/GPU telemetry with stale/unavailable states. The Needs attention panel links reported conditions to their owning workspaces. This completes the dashboard implementation scope by source review; live-data/browser acceptance remains deferred.

> December 18, 2026 V1.2 unsaved-draft protection: added a browser beforeunload guard backed by the shared pending-editor tracker. Reloading or closing the dashboard now triggers the browser's native leave warning when tracked configuration drafts are dirty or an editor save/import is still in progress. Existing workspace navigation warnings and import blocking are retained. Coverage of every editor remains an open audit item.

> December 18, 2026 V1.2 configuration overview restart dependencies: the read-only overview now lists each persisted restart-dependent setting with its affected service (chatbot runtime or llama.cpp inference service). Hardware apply remains separately identified as llama.cpp-only recreation. The remaining rollout is to expose the same exact service guidance beside every canonical editor's save controls.

> December 18, 2026 V1.2 empty-state source audit: reviewed model library/repository search, host GPU inventory/telemetry, Streamer.bot event subscriptions and diagnostic guidance. Each no-data state now explains the likely condition and a next step; refresh failures retain prior visible data in the affected model/diagnostic workflows. This closes source-level implementation only; failure-path behaviour remains untested by design.

> December 18, 2026 V1.2 restart dependency clarity: restart-required entries in the Advanced settings inventory now identify the affected service explicitly. Bot identity, Streamer.bot URL and event subscription changes identify the chatbot runtime; model selection identifies the llama.cpp inference service. The broader canonical-editor rollout remains open. Static source review only.

> December 18, 2026 V1.2 Basic-mode curation expansion: specialist per-model inference overrides, guarded Streamer.bot actions, read-only Streamer.bot capability discovery, and long-term viewer digests/timeline now require Advanced mode. Basic retains core downloaded-model management, event subscriptions, everyday personality controls, central permissions and emergency stop. This is presentation/accessibility curation only; it does not change underlying permissions or data. Remaining workspace review stays open.

> December 18, 2026 V1.2 empty-state improvements: the model library now distinguishes an empty models volume and explains how to search or download a GGUF. Event subscriptions now distinguish an unavailable catalog from a valid catalog whose categories are all hidden by browser preferences, and explain how to restore visibility. Script cache keys refreshed. Hardware and diagnostics empty/error-state coverage remains open.

> December 18, 2026 V1.2 contextual settings help: the Advanced settings inventory now includes structured impact and practical “when to change” guidance for every supported setting. The help is grouped by privacy, safety/output, event handling, inference, personality, proactive behaviour and connections. Search indexes these help fields too, so users can find settings by purpose or impact. Existing apply-timing descriptions and runtime defaults remain separate.

> December 18, 2026 V1.2 response telemetry session scope: reset last-response timestamp and inference latency when the chatbot runtime starts, so the dashboard's “No successful model response recorded this runtime” state is accurate and stale metrics from a prior run are not carried into a new session.

> December 18, 2026 V1.2 diagnostics technical detail: confirmed the Diagnostics workspace retains sanitized raw report output in an expandable Technical report section and exposes a separate Copy report action. The concise recovery guidance remains separate from technical detail, and sensitive credentials/viewer/chat content are excluded. Static source review only.

> December 18, 2026 V1.2 Advanced settings defaults clarity: each supported-setting card now displays its backend-provided runtime default separately from the current saved value and apply timing. Boolean defaults are rendered as Enabled/Disabled; unspecified defaults are identified rather than guessed. These are runtime defaults, not universal recommendations. Frontend cache key refreshed.

> December 18, 2026 V1.2 Advanced inventory help coverage: added the missing per-event cooldown description and clearer human-readable labels for OBS WebSocket fields, event JSON owners, action allowlists and the legacy model-suitability target. All 48 supported settings now have explicit description metadata (including read-only dedicated-owner entries); full purpose/impact/recommended-default help remains an open wider task.

> December 18, 2026 V1.2 OBS dashboard diagnostic detail: the OBS card now displays the runtime's actual last stream-state check detail and timestamp, including the safe error-type/configuration explanation when OBS cannot be confirmed. It still does not claim a live OBS socket based only on configuration or an old successful check. Updated the app.js cache key. Static source review only.

> December 18, 2026 V1.2 Basic-mode curation follow-up: moved the technical Capability manager destination and panel into Advanced mode. It remains available without data loss or capability changes when Advanced is selected; safety permissions and emergency-stop controls remain visible in Basic. Broader workspace curation and safe-default review remain open.

> December 18, 2026 V1.2 settings search/index source audit: confirmed search skips hidden/disabled controls and deduplicates results by control identity. Reconciled the documented settings list to the exact backend supported-key set (48/48) and confirmed navigation targets/panels have no duplicates or stale destinations. Cross-device search usability remains open. Static source review only.

> December 18, 2026 V1.2 canonical settings ownership audit: compared the backend's 48 supported application settings with the owner map and workspace markup. Every supported key is assigned to one owner panel, all 11 owner panels exist, and the Advanced inventory marks dedicated-owner settings read-only instead of offering a competing editor. The settings reference now matches all 48 backend keys exactly. Static source review only; functional owner-routing validation remains deferred.

> December 18, 2026 V1.2 settings inventory cleanup: removed obsolete global event-reaction cooldown and per-hour limit entries from the supported-settings reference and Advanced inventory owner metadata. Current event throttling is managed through the per-event `event_reaction_cooldowns_json` editor; this prevents retired setting names from appearing as supported editable settings. Static source review only; the wider canonical-owner audit remains open.

> December 18, 2026 V1.2 settings terminology correction: corrected the Advanced inventory descriptions for owner-written character guidance and the legacy `num_ctx` model-suitability target. The latter now explicitly distinguishes its compatibility/search purpose from actual llama.cpp context capacity. Updated the settings inventory reference; universal help-text coverage remains open. Static source review only.

> December 18, 2026 V1.2 mobile navigation refinement: increased narrow-screen navigation label sizing, set workspace destinations to a 44px minimum touch target, and expanded the scrollable navigation area. Updated the stylesheet cache key. This implements the navigation-specific responsive improvement; full responsive acceptance across every workspace remains deferred.

> December 18, 2026 V1.2 response latency precision: resolve the active llama.cpp model before starting the inference timer, so the dashboard's latency excludes the separate model-list discovery request and measures the model completion call. Static source review only.

> December 18, 2026 V1.2 navigation structure audit: reviewed all 33 workspace destinations and panels. Every navigation target resolves to exactly one panel, every panel has a navigation destination, and the HTML contains no duplicate IDs. This closes the structural duplicate/dangling-link audit only; canonical setting ownership and narrow-screen usability remain separate open items. Static source review only.

> December 18, 2026 V1.2 dashboard response telemetry: runtime snapshots now expose the last non-empty successful model response timestamp and measured inference latency. The dashboard labels these as model-generation metrics, not chat-delivery confirmation, so offline previews and suppressed replies are not misrepresented as sent messages. Frontend cache key refreshed. Static source review only; functional/runtime validation remains deferred.

> December 18, 2026 V1.2 dashboard Streamer.bot connection history: the runtime snapshot now retains UTC timestamps for the last successful WebSocket connection and last disconnect/reconnect transition. The dashboard displays connection history when connected or disconnected and continues to distinguish the runtime WebSocket from the independent TCP reachability check. Frontend cache key refreshed. Static source review only; functional/runtime validation remains deferred.

> December 18, 2026 V1.2 dashboard inference context: the dashboard snapshot now includes the saved inference backend and tuning policy, and the llama.cpp card displays loaded model names, backend mode, automatic/manual tuning and assigned GPU names (falling back to UUIDs when telemetry has no matching GPU record). The assignment display is based on the saved hardware selection, not an inferred device choice. Static source review only.

> December 18, 2026 V1.2 uptime streaming refinement: runtime `uptime_seconds` is excluded from the SSE change-comparison key, so its monotonic increase does not trigger a full snapshot every 100 ms. The dashboard advances the displayed uptime locally between real SSE snapshots; no additional server polling was introduced. Updated the app.js cache key. Static source review only.

> December 18, 2026 V1.2 dashboard runtime uptime: the chatbot runtime snapshot now includes a monotonic uptime counter that resets on Stop/Start and reports zero while stopped. The dashboard displays uptime alongside runtime activity and updates it on incoming runtime event-stream snapshots, with response validation for non-negative finite values. Static source review only.

> December 18, 2026 V1.2 character-library import race coverage: loading a saved character from the library now exposes an in-flight mutation marker and disables its load action until the active-profile replacement and read-back finish. Configuration import preflight therefore blocks while a character-library load could otherwise race and overwrite the imported active profile. Static source review only.

> December 18, 2026 V1.2 implementation ledger follow-up: source-backed completion is now recorded for settings search across labels/keys/available synonyms/help, freshness-aware CPU/DRAM/GPU telemetry, and the actionable diagnostics presentation. The dashboard OBS card deliberately reports last successful OBS-sourced status rather than claiming a continuously verified socket connection; live OBS connection state remains open.

> December 18, 2026 V1.2 OBS status semantics: an OBS-sourced stream-state check is shown as successful, while Streamer.bot-sourced or unavailable OBS verification is shown as neutral “Not verified”/“Not checked” rather than a false failure. This avoids conflating an unverified integration with a confirmed connection error. Refreshed the dashboard script cache key. Static source review only.

> December 18, 2026 V1.2 dashboard OBS context: added a dedicated OBS WebSocket dashboard status card that reports only what the runtime can substantiate—the last successful OBS-sourced stream-state check, or that OBS has not been confirmed and stream state is currently sourced from Streamer.bot/unknown. It does not claim a live OBS connection based on configuration alone. The status grid now auto-fits the additional card while retaining tablet/phone breakpoints. Static source review only.

> December 18, 2026 V1.2 Offline Test Mode load safety: the Offline Test Mode toggle is now disabled until its saved baseline has loaded and while its save is in flight. This prevents a user from changing the toggle before import preflight can determine whether it is dirty, and prevents overlapping toggle saves. Static source review only.

> December 18, 2026 V1.2 import reconciliation completeness: configuration import clears the active named-profile marker on the backend, so post-import reconciliation now also refreshes the saved profile list and active indicator. This keeps the profile selector from displaying a stale active-profile state after import. The profile editor is covered by the existing import preflight and lock. Static source review only.

> December 18, 2026 V1.2 navigation fallback correction: fixed the Models & hardware workspace's default panel destination to the existing Downloaded models panel ID. This only affected a first-time/default workspace selection when no previously selected panel was stored; explicit owner links and saved destinations were unaffected. Static source review only.

> December 18, 2026 V1.2 Basic-mode curation expansion: advanced Stream safeguards/proactive limits and manual CPU/GPU-layer/context/parallel-slot tuning are now hidden in Basic mode, while event subscriptions, automatic/recommended hardware settings and GPU assignment remain available. Selecting Manual hardware tuning from Basic automatically reveals Advanced mode. Global settings search can still find the hidden advanced controls and reveal their owner panel. Setting keys and save handlers are unchanged. Static source review only.

> December 18, 2026 V1.2 import-lock state reconciliation: corrected a subtle UI-state issue where restoring pre-import `disabled` flags could override newly imported hardware apply requirements or editor baselines. When the import lock is released, canonical editors now recalculate their save/disabled states from the refreshed baselines; hardware tuning mode and pending llama.cpp apply availability are recalculated, and the model-override module exposes its state renderer for the same purpose. Updated app and model-manager cache keys. Static source review only.

> December 18, 2026 V1.2 implementation ledger update: marked only source-backed implementation items complete for workspace grouping, global/per-model setting distinction, page-location context, unsaved-navigation warnings, change-driven live updates, dashboard attention links, search owner routing/keyboard support, actionable diagnostics, setup/preflight and protected configuration import/export. Broader ownership audit, full Basic-mode curation, universal help/save-state coverage, responsive/accessibility acceptance and all functional/browser/operator validation remain open. No validation criteria have been checked off.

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
> December 17, 2026 V1.2 legacy save control removal: removed the obsolete broad “Save connection and runtime settings” button from the Companion panel. Connection values already have a dedicated Stream → Connections editor and save path; the legacy button duplicated that action and historically bundled settings owned by unrelated editors. Static source review only; functional validation remains deferred.\n\n> December 17, 2026 V1.2 Companion response-default ownership: the Personality & response defaults save now persists global sampling, legacy model-suitability context and reply-token defaults alongside personality traits, with range validation, no-op save disabling and explicit unsaved/saved feedback. Removed those same global response keys from the unrelated connection/runtime save path; that save now submits only bot identity, Streamer.bot URL and chat output platform. Existing setting keys and controls are preserved. Static source review only; functional validation remains deferred.\n\n> December 17, 2026 V1.2 guarded action editor save-state protection: the action allowlist and cooldown editor now tracks its loaded/saved baseline, disables no-op saves, reports unsaved edits, validates non-empty action IDs and cooldown bounds, and preserves edits made during an in-flight save by accepting only the submitted snapshot. Failed saves retain the dirty state and error feedback. The global action permission remains independently owned by Safety & permissions. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 Stream editor dirty-state protection: event subscription/reaction and stream safeguard/proactive editors now establish saved baselines after settings load, disable no-op saves, show unsaved state, validate behaviour-setting bounds, and preserve newer edits made during an in-flight save by baselining only the submitted snapshot. Dynamic event controls notify the owning editor when subscription, reaction, guidance or cooldown values change. Failed saves retain the dirty state. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 Stream editor save-path separation: the event subscriptions/reactions save now persists only its four event-specific settings through the dedicated bulk settings endpoint instead of invoking the broad connection/runtime save. Added a separate Stream safeguards & proactive behaviour save for event deduplication, temporary topic capacity and proactive rate limits. Removed those Stream-owned values from the broad save payload so stale values in another editor cannot overwrite them. Clarified the two functional groups and their save scopes in the Stream panel. Existing setting keys and controls are preserved. Static source review only; tests/build/browser/runtime validation remain deferred.

> December 17, 2026 V1.2 save-path separation correction: removed viewer-memory retention from the broad runtime save payload as well as character guidance, so neither Companion-owned setting is silently saved from the unrelated Streamer.bot/runtime editor. Both now persist only through their adjacent dedicated bulk-save controls. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 canonical save ownership: character guidance and viewer-memory retention now have dedicated save controls beside their Companion owners. Their values were removed from the broad Streamer.bot/runtime save payload, preventing users from having to leave the owning editor or rely on an unrelated save button. Both controls track saved versus unsaved state, validate retention bounds, retain newer edits made during an in-flight save, and report persistence errors without claiming success. Existing setting IDs and API storage are preserved. Frontend cache version refreshed. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 ownership regrouping: moved additional character guidance into Companion → Character identity and viewer-memory inactivity retention into Companion → Viewer profile editor. Their existing control IDs and save paths are preserved; the Stream → Events & reactions panel no longer mixes character-profile and viewer-retention settings into event subscription controls. Inventory updated to match. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 Companion editor clarity: renamed the Personality controls destination to Personality & response style and clarified that this editor owns personality plus global response-generation defaults, while per-model overrides and server-wide hardware/capacity remain in their separate Models & hardware editors. Existing panel IDs and setting controls are preserved. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 ownership audit follow-up: reconciled additional advanced-inventory ownership with the actual canonical editors: event deduplication, event-reaction limits/cooldowns, proactive rate limits, stream-topic limits, viewer-memory retention and additional character guidance currently live in Stream → Events & reactions; action cooldown lives in Stream → Guarded actions. The advanced inventory remains read-only for these settings and routes to those owners. This documents current source ownership rather than asserting the grouping is the final ideal information architecture. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 canonical inference ownership audit: reconciled the settings inventory with the actual editor IDs and ownership registry. Global sampling and reply-token defaults (`temperature`, `top_p`, `top_k`, `repeat_penalty`, `num_predict`) and the legacy model-suitability `num_ctx` target are edited in Companion → Personality controls; actual llama.cpp hardware/context/parallel capacity remains in Models & hardware → Hardware & inference; per-model overrides remain in their dedicated editor and inherit the global defaults when blank. No duplicate editors were added. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 Streamer.bot connection editor: added explicit unsaved/saved feedback for bot login, WebSocket URL and output platform, disabled no-op saves, preserved edits made during an in-flight save, and separated persistence confirmation from the follow-up health refresh so a refresh failure cannot imply that the save failed. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 viewer profile editor: added a saved-profile selector that loads owner notes into the canonical editor, unsaved-change tracking, confirmation before profile switching/refresh, numeric Twitch ID validation and clearer save/delete outcomes. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 persistent curiosity editor: added dirty-state tracking, clean-state save disabling, discard confirmation before reload/reset, retained editor contents on failed reads, and response validation so malformed save/reset responses are not presented as confirmed success. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 Prompt laboratory: added dirty-state tracking across draft name, sample message, both candidates and prompt/inference override controls. Loading a draft and restoring a saved version now confirm before replacing unsaved edits; successful saves establish a clean baseline and update availability reflects editor state. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 character identity editor: added dirty-state tracking across profile fields, clean-state save disabling, discard confirmation before refresh/library load, retained editor contents on failed reads, and truthful partial-save reporting when the active profile persists but the selected library copy does not. Static source review only; functional validation remains deferred.

> December 17, 2026 V1.2 OBS connection editor: added dirty-state detection, confirmation before refresh discards unsaved host/port/password input, retention of editor contents on failed refresh, and save-state handling that distinguishes host/port persistence from a later credential/reconciliation failure. Blank password preserves the saved credential; Test connection remains non-persistent. Static source review only; validation remains deferred.

> December 17, 2026 V1.2 permission editor state: added explicit dirty-state feedback for the six central permission switches, disabled save when unchanged, confirmation before discarding edits on refresh, retention of edits after failed saves/reads, and a post-save read-back. Static source review only; tests/build/browser validation remain deferred.

> December 17, 2026 V1.2 per-model inference help: documented inheritance and canonical ownership for per-model sampling, context, output-token and timeout overrides. Added plain-language help and search synonyms to each control, and clarified that server-wide hardware allocation remains owned by Hardware & inference settings. Static source review only; tests/build/browser validation remain deferred.

> December 17, 2026 V1.2 inference-setting help: added plain-language, control-specific explanations and search synonyms for tuning policy, backend mode, CPU threads, GPU layers, context size and parallel slots. Clarified GPU assignment versus backend mode, automatic versus manual tuning, resource trade-offs, and llama.cpp apply timing. Updated the settings inventory; no new editors introduced. Static source review only; tests/build/browser validation remain deferred.

> December 17, 2026 V1.2 installed-version correction: fixed the update-status response validator to accept `automatic_deployment` as the boolean the backend actually returns; previously this guaranteed a false validation failure and left the sidebar at Version unavailable. Updated the source VERSION to `1.2-dev` and the Compose fallback so direct branch builds report `1.2-dev` even when APP_VERSION is not explicitly exported. Deployment scripts that explicitly inject build metadata continue to take precedence. Static source review only; no tests/build/browser checks.

> December 17, 2026 V1.2 settings discovery hardening: global search now excludes hidden workspaces and hidden controls (including disabled fieldsets), indexes explicit help/synonym metadata when controls provide it, and shows the owning navigation group alongside the destination. This is a search-engine capability pass; per-setting synonym/help annotations and full ownership verification remain open. Static source review only; no tests/build/browser checks.

> December 17, 2026 V1.2 sidebar version fallback: when the authenticated update-status request fails or returns an invalid response, replace the indefinite “Version loading…” placeholder with “Version unavailable” and expose the failure reason as a hover/focus title. Successful responses continue to display the installed version. Static source review only; no tests/build/browser checks.

> December 17, 2026 V1.2 configuration modes: added a persistent Basic/Advanced presentation preference. Basic is the default and hides only the fallback Advanced settings inventory; dedicated Companion, Stream, Models & hardware and Safety controls remain available. Advanced restores the inventory without changing stored settings. Global search can open an Advanced result and switch the view automatically. This is a UI preference stored in the browser, not a backend setting. Static source review only; no tests/build/browser checks.

> December 17, 2026 V1.2 settings inventory alignment: updated `SETTINGS_INVENTORY.md` to use the six new workspace names and clarify master permission ownership versus feature-specific configuration. The broader control-by-control ownership audit remains open; this documentation pass does not claim that every control has been independently verified in-browser. No tests/build/browser checks.

> December 17, 2026 V1.2 routing hardening: centralised panel activation so every sidebar, settings-search and dashboard shortcut switches the active workspace before showing its target panel. Added legacy workspace aliases for saved `personality`, `memory` and `streamerbot` session values, and redirected offline-mode/emergency-stop shortcuts to Safety and Streamer.bot shortcuts to Stream. This avoids panels appearing alongside stale workspace content when opened from cross-workspace links. Static source review only; no tests/build/browser checks.

> December 17, 2026 V1.2 navigation follow-up: all former Personality and Streamer.bot panels now use their new `companion` and `stream` workspace keys. This keeps every panel reachable through the six-workspace router rather than leaving legacy tab-section values behind. Static source review only; no tests/build/browser checks.

> December 17, 2026 V1.2 navigation regrouping: replaced implementation-oriented sidebar categories with Dashboard, Companion, Stream, Models & hardware, Safety & permissions, and System. Viewer-memory panels now live in Companion; Streamer.bot events/actions and connection settings live in Stream; hardware/inference settings live in Models & hardware; permission, emergency-stop, offline-mode and security panels live in Safety. Existing panel IDs and dedicated editors are preserved. The broader setting-ownership audit remains open; this is a source/navigation pass only. No tests/build/browser checks.

> December 17, 2026 V1.2 follow-up: the remaining legacy System overview summary wrappers are now explicitly hidden and tagged as compatibility-only status markup. The operational Dashboard is the sole visible overview destination; old DOM IDs remain intact because the existing refresh routines still populate them. No active navigation or route points to this legacy markup. Static review only; validation remains deferred.

> December 17, 2026 V1.2 navigation correction: Setup & recovery now belongs to the System workspace in both its panel metadata and accessibility relationship. Removed the obsolete `overview` tab from the router and changed invalid/unknown tab fallback to the operational Dashboard. The old overview-only status markup remains inert/hidden rather than being exposed as an unlinked navigation destination; its existing DOM IDs are retained for compatibility with the current refresh code. Static source review only; no tests/build/browser checks.

> December 17, 2026 V1.2 navigation update: removed the redundant Overview sidebar category, moved Setup & recovery into Monitoring & maintenance, and added the installed application version beneath the sidebar brand using the existing update-status response. Static source change only; browser/runtime validation remains deferred.

> December 17, 2026 v1.1 source/roadmap reconciliation: stylesheet and module boundaries are documented accurately in `web/ASSETS.md`; old bootstrap/sidebar/navigation generations are removed, while remaining selector variants are intentional state/breakpoint/component overrides. The static control-label inventory and active documentation/compatibility audit are complete. Browser, keyboard/screen-reader, contrast, runtime, fresh-install, upgrade, backup/restore and operator acceptance remain deferred. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md).

> December 17, 2026 v1.1 source closure: the dashboard now separates live telemetry, model management and Streamer.bot event subscriptions into dedicated JS modules alongside the existing UI, event-guidance and settings-search modules. The CSS source cleanup, active documentation/branding audit, compatibility identifier inventory and static HTML label audit are complete. Remaining v1.1 work is validation and operator acceptance; see [ROADMAP_V1.1.md](ROADMAP_V1.1.md).

> December 17, 2026 v1.1 implementation status: the static CSS cleanup, compatibility identifier inventory, active documentation reconciliation and live telemetry renderer extraction are complete. Remaining v1.1 gates are validation/acceptance only; see [ROADMAP_V1.1.md](ROADMAP_V1.1.md).

> December 17, 2026 v1.1 source update: the live CPU/DRAM/GPU telemetry renderer now lives in `web/assets/js/dashboard-live.js`; the obsolete base CSS and earlier 248px sidebar/navigation generation were removed. Active Markdown navigation references were audited and corrected. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md) for remaining source and acceptance gates.



> V1.1 carry-over: the inference-context helper copy was corrected in the v1.1 dashboard; see [ROADMAP_V1.1.md](ROADMAP_V1.1.md).
# LocalCast AI — Version 1.2 Roadmap

**Scope:** A complete usability, navigation and interface-clarity improvement pass. This roadmap captures the UI improvements agreed on December 17, 2026. It is a planning document, not a claim that the features are implemented.

**Development constraints**
- Keep all work on the `develop` branch.
- Do not use GitHub Actions.
- Keep the existing single-owner rule: every setting has one canonical editing location; other screens may link to it but must not create competing editors.
- Preserve advanced functionality while making common workflows understandable to non-technical streamers.
- Testing and runtime/browser acceptance remain deferred until explicitly resumed. Until then, perform development and static source review only.

## 1. Navigation and information architecture

- [x] Reorganise primary navigation around user goals rather than internal implementation details (initial pass: removed the redundant Overview category and moved Setup & recovery into Monitoring & maintenance).
  - [x] Dashboard — operational overview and current system health.
  - [x] Companion — character card, personality, behaviour, memory and response style.
  - [x] Stream — Streamer.bot, OBS, events, reactions and guarded actions.
  - [x] Models & hardware — model library/downloads, GPU selection, inference configuration and telemetry.
  - [x] Safety & permissions — output permissions, action permissions, privacy and offline mode.
  - [x] System — network/access, advanced settings, diagnostics and maintenance.
- [x] Audit the current navigation structure: 33 destinations map one-to-one to 33 workspace panels; no duplicate navigation targets, dangling targets, unlinked workspace panels or duplicate HTML IDs remain. The canonical settings-owner audit is tracked separately below; narrow-screen usability/acceptance remains open.
- [x] Enforce one canonical editor for every supported application setting: all 48 `SAFE_SETTINGS` keys have exactly one declared owner panel, every owner panel exists, and the Advanced inventory marks dedicated-owner settings read-only. Secondary links route to the owner; full interactive acceptance remains deferred.
- [x] Keep global inference defaults and per-model overrides distinct, with explicit inheritance/override explanations.
- [x] Provide consistent page titles and equivalent location context through the selected workspace, active destination and page heading.
- [x] Improve narrow-screen workspace navigation labels and touch targets: mobile destinations use larger readable type, 44px minimum control height and a more generous scroll area. Broader small-screen acceptance across all controls remains open.

## 2. Basic and Advanced configuration modes

- [x] Introduce a clear Basic/Advanced configuration distinction (persistent browser presentation preference; first visit defaults to Advanced to expose specialist controls, while an existing saved preference is preserved).
- [x] Complete the panel-level Basic/Advanced curation audit across all workspaces: all 33 workspace panels have exactly one matching navigation destination, with 23 Basic-visible and 10 Advanced-only; all 33 navigation links and panel markers agree, with no dangling, unlinked or mode-mismatched destinations. Basic retains everyday personality/character controls, event subscriptions, downloaded-model management, viewer profile/facts, central permissions, emergency stop, setup/recovery, diagnostics and backup/recovery. Advanced owns Prompt Laboratory, long-term viewer digests/timeline, guarded actions, command discovery, per-model inference overrides, manual hardware tuning, capability management, usage analytics and Offline Test Mode. This closes the destination-level curation audit only; the separate nested-control and safe-default review remains open.
- [x] Advanced mode exposes the full existing fallback settings inventory; switching modes does not change saved settings or capabilities.
- [x] Make the current mode visible; switching modes changes presentation only and does not touch form values or pending edits.
- [x] Keep the Advanced inventory searchable and categorised; mark its navigation destination as Advanced. (Per-setting technical classification remains open.)
- [x] Explain when model-specific settings override global defaults and when blank values inherit them in the per-model editor; full coverage across all other setting groups remains open.

## 3. Setting descriptions and contextual help

- [x] Add contextual explanations and search synonyms to the canonical hardware/inference controls (tuning policy, backend mode, CPU threads, GPU layers, context size and parallel slots).
- [x] Add contextual explanations and search synonyms to all per-model inference override controls, including explicit blank/inherit and next-inference behaviour. Remaining settings still need coverage.
- [ ] Standardise help text for every user-facing setting:
  - [x] Provide a plain-language purpose description for every supported application setting in the Advanced inventory (48/48 keys); dedicated-owner settings remain read-only there and link to their canonical editor.
  - [x] When or why a user would change it is now supplied as structured, category-specific guidance with practical examples on Advanced settings cards.
  - [x] Its impact (performance, VRAM/RAM, privacy, output, safety or behaviour) is now supplied as structured metadata and displayed on each Advanced settings card.
  - [x] Provide apply timing for all 48 supported settings in the Advanced inventory, distinguishing next inference/event/message, runtime reconnect, model selection and other apply boundaries.
- [x] Advanced inventory setting labels provide contextual tooltips combining purpose, impact, practical example and apply timing.
- [ ] Extend contextual tooltips to every canonical editor and technical term outside the Advanced inventory.
- [x] Replace raw key-derived labels with human-readable names for all 48 supported settings in the Advanced inventory while retaining exact keys in the card detail for reference.
- [ ] Add recommended defaults and explain what they optimise for; never imply recommendations are universal.
- [x] Provide actionable empty states for model inventory/search, host GPU inventory, event subscriptions and diagnostics.
- [ ] Extend the same empty-state pattern to remaining profile, backup, analytics and maintenance lists.
  - [x] Update & migrations now explain the no-pending-migrations, no-verified-backup and no-installed-release-notes states, including appropriate next steps and the model-volume boundary; other maintenance-list empty states remain open.
  - [x] Repair the dashboard bootstrap-blocking JavaScript syntax error in the diagnostics response validation; split nested validation into explicit checks and refresh the app asset cache key. All seven dashboard JavaScript files pass parser checks; browser/runtime verification remains open.

## 4. Save, apply and runtime state clarity

- [x] Configuration overview separates the saved configuration/profile, unsaved editor drafts, hardware desired-versus-applied state and current runtime state shown on the live dashboard.
- [ ] Extend applied-versus-saved value comparison beyond hardware to every setting whose saved value is not yet consumed by the running service.
- [x] Advanced settings inventory identifies the exact affected service for restart-required settings (chatbot runtime versus llama.cpp inference service), rather than showing a generic restart warning.
- [x] Configuration profile and import previews/confirmations now map each restart-dependent setting or hardware change to the affected service.
- [ ] Extend the same explicit service-level restart/recreation guidance to every canonical settings editor.
- [ ] Make apply/restart behaviour predictable and automatic where safe; ask for confirmation only when an operation is disruptive or risks interrupting a live stream.
- [ ] Provide consistent save success/failure feedback on every settings page.
- [x] Add dirty-state protection and truthful partial-save reporting to the OBS connection editor; password preservation and test-without-save behaviour are explicit. Remaining editors still need the same audit.
- [x] Warn before navigating away from unsaved changes; preserve drafts when the user confirms navigation.
- [x] Block configuration import while editor drafts are pending, warn before leaving a workspace with unsaved drafts, and warn before browser reload/close for tracked drafts or in-progress saves. Canonical settings ownership remains one-editor-per-key.
- [ ] Audit submitted-snapshot and concurrent-save protection across every canonical editor.
- [x] Provide per-setting reset-to-runtime-default in the Advanced inventory with pending-reset feedback and save confirmation through the normal bulk-save response.
- [x] Add confirmed group reset-to-runtime-default actions to each Advanced inventory category. Resets are staged, never applied immediately, and can be undone before the normal bulk save.
- [x] Hardware apply failures now state that desired settings were saved before the apply attempt, distinguish unconfirmed applied state, and direct the operator to refreshed desired-versus-applied values before retrying.
- [ ] Extend explicit saved-versus-applied failure wording to every canonical settings editor and import/profile workflow.

## 5. Overview dashboard redesign

- [x] Make the dashboard answer immediately:
  - [x] Is the companion/runtime running?
  - [x] Is the selected model loaded and responding? The current-session last successful response timestamp and inference latency are shown separately from delivery confirmation.
  - [x] Are Streamer.bot and OBS connected? Streamer.bot WebSocket state is distinguished from TCP reachability; OBS verification source and last check detail/time are explicit.
  - [x] Is inference hardware healthy and performing as expected? CPU/DRAM and GPU metrics include live/stale/unavailable freshness states.
- [x] Present a clear chatbot/runtime state and uptime; uptime is sourced from the runtime's monotonic start counter.
- [x] Show the active model, saved inference backend/tuning mode and selected GPU(s).
- [x] Show Streamer.bot connection state with last-connected and last-disconnected timestamps; the dashboard distinguishes WebSocket state from TCP reachability. The OBS card now includes the last stream-state check detail and timestamp; continuously verified OBS socket state remains open.
- [x] Show the last successful model response timestamp and inference latency in the dashboard. The metric describes successful model generation, not guaranteed chat delivery; offline previews and suppressed outputs are therefore not mislabelled as sent replies.
- [x] Present CPU, DRAM, GPU utilisation, VRAM, temperature and power telemetry with clear units and per-metric freshness states/timestamps.
- [x] Keep live telemetry/runtime updates on the change-driven event stream rather than browser polling.
- [x] Add a central actionable warning/attention area with links to the owning configuration page.
- [x] Avoid duplicating detailed configuration controls on the dashboard; use concise summaries and links.

## 6. Search and settings discovery

- [x] Retain the global settings search across dedicated workspace controls and the fallback inventory; selecting an Advanced result reveals Advanced mode. (Full synonym/help-text coverage remains open.)
- [x] Search indexes available control help/synonym metadata, excludes hidden/disabled controls and workspaces, and displays the owning navigation group. (Per-setting metadata coverage remains open.)
- [x] Search by human-readable label, technical key, available synonyms and contextual help text.
- [x] Show the owning page/category for every result.
- [x] Route search results directly to the canonical editor and focus the relevant control where practical.
- [x] Exclude hidden/disabled controls and deduplicate search results by control identity. The supported-settings reference is reconciled to the backend's exact 48-key schema, and navigation/owner audits found no stale destinations or duplicate IDs.
- [x] Implement keyboard navigation, clear focus states, screen-reader semantics and sensible empty/no-result states; accessibility acceptance remains deferred.
- [x] Use one shared settings-search component and result index across desktop and mobile layouts, with the same filtering, ranking, keyboard navigation, advanced-mode visibility rules and result activation.

## 7. Actionable errors and diagnostics

- [x] Replace raw errors as the primary user-facing explanation with an actionable error presentation:
  - [x] What failed.
  - [x] Diagnostic issues now include a separately labelled “Possible cause (not confirmed)” field for uncertain explanations; observed facts remain distinct from hypotheses.
  - [x] Which feature/functionality is affected.
  - [x] Concrete next steps.
  - [x] A direct link to the relevant configuration or diagnostics page.
- [x] Preserve sanitized technical diagnostic metadata, error types/details and raw report output in an expandable Technical report section with a separate Copy report action.
- [x] Create a coherent diagnostics workspace for service status, connection checks, recent sanitized errors and safe audit events.
- [x] Provide a safe, copyable diagnostic report with credentials, tokens, viewer identifiers, chat text and raw exception messages excluded.
- [x] Diagnostic guidance separates the observed condition, possible cause and explicit next step, and links to the owning workspace. The safe self-check remains an explicit manual retry; the UI does not claim that a condition was recovered until a fresh backend report confirms it.

## 8. First-time setup and preflight

- [x] Create an optional guided first-run setup wizard with resumable/skippable steps:
  1. Connect services — configure and check Streamer.bot and OBS.
  2. Choose a model — browse available models, show resource estimates where supported, download/select a model.
  3. Configure hardware — detect GPUs, select inference hardware and apply recommended settings.
  4. Configure the companion — character card, personality and response behaviour.
  5. Review permissions — chat output, memory, reactions and action execution permissions.
  6. Preflight — check configuration and clearly list blockers, warnings and optional recommendations before going live.
- [x] Allow users to skip optional steps and return later; wizard checks do not overwrite existing configuration.
- [x] Show setup completion state and outstanding recommended steps.
- [x] Ensure preflight checks are read-only; OBS reachability checks do not change OBS state.
- [x] Make preflight results link to canonical editors, with secondary links for related permission/profile owners.

## 9. Visual consistency and interaction design

- [ ] Establish and apply a consistent visual system across every workspace:
  - [x] Establish a shared primary/secondary button hierarchy and a distinct destructive confirmation treatment for modal confirmation actions.
  - [x] Apply shared spacing, radius and surface tokens with common card, grid, row, workspace heading and form-control rules across the dashboard shell.
  - [ ] Consistent typography, headings and terminology.
  - [ ] Consistent status badges, connection states and warning treatments.
  - [ ] Consistent placement and wording of save/apply actions.
  - [x] Keep destructive confirmation visually separate from routine controls through the shared confirmation dialog, explicit Cancel/Continue actions and destructive styling.
- [ ] Remove redundant headings, repeated descriptions, decorative clutter and unexplained icons.
- [ ] Ensure controls have clear labels, descriptions, disabled states and feedback.
- [ ] Keep dense technical information visually structured without overwhelming the default view.
- [ ] Use confirmation and undo/recovery patterns for destructive or disruptive actions where feasible.

## 10. Responsive design and accessibility

- [ ] Audit all workspaces at desktop, tablet and phone widths.
- [ ] Ensure navigation, tables, forms, charts, dialogs and search remain usable on small screens.
- [ ] Support keyboard-only navigation with visible focus and logical tab order.
- [ ] Verify accessible names, labels, descriptions, roles and status announcements.
- [ ] Do not rely on colour alone to communicate status or severity.
- [x] Respect reduced-motion preferences and avoid unnecessary animation.
- [ ] Ensure adequate contrast and practical touch-target sizes.

## 11. Quality-of-life and configuration management

- [x] Add configuration export/import with validation, preview and explicit impact/conflict handling.
- [x] Ensure exports redact secrets by default and imports never silently overwrite credentials.
- [x] Warn before browser reload/close when any tracked configuration editor has unsaved drafts or an in-progress save; existing workspace navigation prompts and import blocking remain in place.
- [ ] Complete the unsaved-change/save-feedback audit for every editor, including any controls not yet represented by the shared pending-editor tracker.
- [ ] Add recommended defaults and contextual explanations to complex configuration areas.
- [x] Improve empty states for the downloaded-model inventory and event subscriptions: missing GGUF files now explain how to search/download a model, and a fully hidden event catalog is distinguished from a disconnected/unavailable catalog with a direct route to visibility preferences.
- [x] Complete source-level empty-state coverage across model lists, hardware inventory, event lists and diagnostics: missing GGUFs explain how to acquire a model; hardware without detected GPUs explains host discovery/refresh; event subscriptions distinguish disconnected catalogs from hidden categories; diagnostics explain when no actionable issues were reported. Failed refreshes preserve prior model/backup/diagnostic data where implemented. Functional failure-path verification remains deferred.
- [ ] Add useful keyboard shortcuts only where discoverable and non-conflicting.
- [ ] Keep terminology consistent across navigation, settings search, help text and documentation.

## 12. Implementation sequence

1. [ ] Complete navigation/information-architecture audit and define canonical ownership for every setting.
2. [ ] Implement Basic/Advanced mode and settings discovery/search improvements.
3. [ ] Standardise setting help, save/apply states, unsaved-change warnings and reset behaviour.
4. [ ] Redesign the overview dashboard around operational health and actionable attention items.
5. [ ] Improve diagnostics and actionable error presentation.
6. [ ] Implement the optional first-run wizard and preflight flow.
7. [ ] Apply visual consistency, responsive and accessibility improvements across all workspaces.
8. [ ] Implement configuration export/import and remaining quality-of-life features.
9. [ ] Once testing is explicitly resumed, perform focused functional, browser, accessibility and operator acceptance for each completed area; record results and regressions here.

## 13. Acceptance criteria

- [ ] A new user can identify where to configure the companion, stream connections, models/hardware, permissions and system settings without consulting external documentation.
- [ ] Every setting has one canonical editing location; no duplicate navigation destinations or competing editors remain.
- [ ] Basic mode exposes common tasks without removing access to advanced capabilities.
- [ ] Every complex setting explains purpose, impact and when changes take effect.
- [ ] Users can distinguish saved, pending, applied and running configuration at a glance.
- [ ] Restart requirements identify the affected service and the UI accurately reflects apply outcomes.
- [ ] The dashboard communicates runtime, model, integrations and hardware health with current/freshness-aware data.
- [ ] Errors provide actionable recovery guidance while preserving technical details for troubleshooting.
- [ ] Setup can be skipped/resumed and preflight identifies blockers before going live.
- [ ] Core workflows remain usable on mobile and with keyboard/screen-reader interaction.
- [ ] Export/import protects secrets and makes conflicts explicit.
- [ ] Functional, browser, accessibility and operator acceptance are recorded only after testing is explicitly resumed.

## 14. Deferred validation

- [ ] No tests, builds, browser checks, deployments or GitHub Actions are part of the current development-only phase.
- [ ] Keep implementation and static source review moving while validation is postponed.
- [ ] Do not mark any item complete based solely on planning or source edits; completion requires implementation evidence, and acceptance criteria require the deferred validation phase.


> December 17, 2026 documentation follow-through: `CHANGELOG.md` now records the dashboard module boundaries and stylesheet cleanup and points to the canonical System → Hardware & inference settings workspace. This remains a development changelog, not release approval.


> December 17, 2026 V1.2 information-architecture audit started: static review of `web/index.html`, `web/assets/js/app.js`, `web/assets/css/app.css` and `SETTINGS_INVENTORY.md`. The current sidebar exposes Dashboard, Personality, Streamer.bot, Model Management, Viewer Memory and System groups. It contains 33 workspace-panel links and 33 corresponding panels, with no dangling or unlinked panel targets. However, the Setup & recovery panel is still internally assigned to the legacy `overview` tab section even though its navigation entry now sits under Monitoring & maintenance in System; this mismatch needs correction as part of the navigation ownership pass. The current grouping also separates Viewer Memory from Personality and splits Streamer.bot/OBS connection configuration into System, so canonical ownership and user-goal grouping need a complete pass before marking the audit done. Static review only; no tests/build/browser checks.


### December 17, 2026 — V1.2 retained viewer-history request consistency

- [x] Add latest-request-wins guards to digest, conversation timeline and fact-provenance loads so stale overlapping responses cannot overwrite newer results.
- [x] Preserve the last successful result set and avoid stale requests clearing the active loading state after a newer request starts.
- [x] Clarify refresh and failure behaviour in the three Companion history panels and document their read-only/history ownership boundary.
- [ ] Verify overlapping requests, failures and empty states in functional/browser validation when validation is explicitly resumed. Static source review only; no tests/builds/browser checks.


### December 17, 2026 — V1.2 viewer deletion clarity

- [x] Clarify that the delete action targets the owner-managed viewer profile and associated viewer-memory record, not necessarily separate conversation timeline or digest history.
- [x] After the DELETE request succeeds, remove the ID from the local profile cache and selector and clear the active editor when it displays that ID.
- [x] Prevent repeat submission while deletion is in progress and restore the control on all outcomes.
- [ ] Verify backend deletion scope, retention interactions, failed requests and multi-viewer isolation during functional validation. Do not mark privacy acceptance complete before that evidence exists.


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


### December 17, 2026 — V1.2 remove cross-workspace defaults reset

- Removed the legacy Streamer.bot “Restore defaults” action. Its bulk payload reset Companion response defaults, inference timeout, conversation/queue limits and a Stream-owned topic limit together, crossing canonical editor boundaries and bypassing their dirty-state baselines.
- Defaults are no longer presented as one combined operation; each setting must be reset through its canonical owner. The remaining ownership migration for model selection, inference timeout, conversation context and pending-reply queue controls stays open.
- Updated the frontend asset cache version. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run. Deferred validation remains open.


### December 17, 2026 — V1.2 Companion conversation and queue save ownership

- Added `context_messages` and `max_pending_replies` to the canonical Companion → Personality & response defaults editor. Both now participate in dirty-state tracking, no-op save disabling and the submitted-snapshot baseline, with integer/range validation (0–200 messages; 1–1000 pending replies).
- Clarified the owner in the page introduction and settings inventory. Model selection and inference timeout remain open in the broader legacy ownership audit.
- Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run. Deferred validation remains open.


### December 17, 2026 — V1.2 model identifier and inference timeout ownership

- Moved the optional llama-server model identifier into Models & hardware → Downloaded models, alongside the selected GGUF workflow, while keeping the identifier distinct from the GGUF file selection. It now has its own save action and dirty-state feedback.
- Moved the global inference request timeout into Models & hardware → Hardware & inference settings. It has a dedicated save action, validates whole seconds from 5–120, and clearly states that it applies to subsequent requests without restarting llama.cpp.
- Removed these controls from the Companion personality/response-defaults panel. Prompt Laboratory retains the ability to submit explicit per-preview overrides. Updated the settings inventory and frontend cache version.
- Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run. Deferred validation remains open.


### December 17, 2026 — V1.2 isolate prompt drafts from global model controls

- Removed the global model identifier and request timeout from Prompt Laboratory draft fields and preview override payloads. Loading a saved prompt draft can no longer modify the separate Model Manager or Hardware & inference editors, and prompt previews use the saved global model/service settings.
- Refreshed the frontend asset cache and updated the settings inventory. Static source review only; functional validation remains deferred.


### December 17, 2026 — V1.2 protect the advanced settings bulk-save lifecycle

- Paused editing, search, refresh and repeat-save controls while the Advanced settings bulk request is in flight, preventing the submitted values from being silently overwritten by edits or inventory reloads.
- Validate the bulk-save response shape before reporting persistence. If the save is failed or unverifiable, preserve the current editor draft and pending reset selections and direct the operator to refresh before retrying. After confirmed persistence, inventory refresh establishes the new baseline; ancillary permission/profile/hardware/overview refreshes are non-blocking and cannot misreport a successful save as failed.
- Corrected the settings inventory's escaped-newline formatting while documenting the fallback-editor boundary. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run. Deferred validation remains open.


### December 17, 2026 — V1.2 actionable diagnostics guidance

- Added a recovery-guidance area ahead of the technical diagnostics report. Non-healthy component states, sanitized recent errors, bottlenecks and warnings now produce concise issue cards with relevant owner-workspace links where the component can be identified.
- Kept suggestions read-only: the dashboard does not automatically change settings, restart services, send chat or execute Streamer.bot actions. Unknown component names route to Diagnostics rather than guessing an owner. The technical report remains available in a collapsed troubleshooting section and can still be copied.
- Added responsive guidance-card styling and refreshed the app.js cache key to 20261217-88. Static source review confirmed all generated navigation targets exist and there are no duplicate HTML IDs. No tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run; functional and accessibility validation remains deferred.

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
