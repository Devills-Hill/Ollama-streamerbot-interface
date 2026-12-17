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

### December 17, 2026 — Preserve valid stopped-runtime dashboard snapshots

- [x] Treat recent activity as optional when the chatbot has not been instantiated; the backend's valid stopped-runtime snapshot omits that field. Continue validating it when present.
- [x] Refresh dashboard assets to `20261217-56`.
- [ ] Browser and operator acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Validate nested live dashboard activity data

- [x] Validate runtime state booleans, recent log strings, activity-entry messages, llama model inventory and Streamer.bot reachability before rendering dashboard cards.
- [x] Keep the previous live dashboard snapshot visible if any nested result data is malformed; refresh assets to `20261217-55`.
- [ ] Browser/SSE/operator acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Refresh feature-module assets

- [x] Increment all dashboard asset URLs to `20261217-54` after the latest model-manager, event-subscription and live telemetry renderer changes.
- [ ] Browser cache and operator acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Close the source-level 33-workspace UI review

- [x] Reconcile the dashboard inventory: 33 workspace panels and 33 unique navigation targets (the earlier roadmap count of 32 was stale); every panel has a workspace H2.
- [x] Complete source-level empty/loading/success/warning/error review across the dashboard controller and feature modules, including model manager, event subscriptions, live telemetry, settings search and shared UI.
- [x] Confirm no exact duplicate explanatory paragraphs remain in static workspace markup; remove the repeated OBS WebSocket introduction.
- [x] Close UI-04 result-state source review, UI-06 non-ID-addressed renderer review and UI-09 shared-design source review; keep browser/visual/keyboard/screen-reader acceptance open.
- [ ] UI-08 visual, responsive, contrast and operator acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Complete feature-module result rendering pass

- [x] Event subscription and category visibility renderers now build off-DOM, commit only after a complete render, and provide explicit no-catalog/empty states.
- [x] Model manager and live telemetry renderers validate complete API/SSE snapshots and retain previous visible state when malformed data arrives.
- [x] Remove the duplicate OBS WebSocket introduction paragraph; keep one concise description under the connection section.
- [x] Refresh dashboard assets to `20261217-53`.
- [ ] Browser, SSE, keyboard and screen-reader acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Harden model and live telemetry renderers

- [x] Model-parameter refresh validates the complete override map before changing fields or model identity; malformed responses retain the prior editor state.
- [x] Downloaded-model inventory validates every GGUF path/size, builds options off-DOM, preserves a valid unsaved picker selection and retains the prior inventory on failure.
- [x] Model download status validates state and counters before updating progress or disabling controls; invalid SSE/API snapshots leave the previous download state intact.
- [x] Repository inspection now requires valid details and a complete GGUF file array, including per-file suitability metadata, before replacing the previous repository inspection.
- [x] Live dashboard GPU rendering validates host/GPU telemetry and builds all cards off-DOM before replacement; unavailable host-system samples remain representable as N/A.
- [x] Refresh dashboard assets to `20261217-52`.
- [ ] Browser, SSE and operator acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Harden remaining System and live-dashboard result states

- [x] Update status now validates the complete report before replacing its details; numeric configuration-schema versions are accepted and the previous report survives malformed refreshes.
- [x] Streamer.bot capability discovery now validates the response, builds action options off-DOM, preserves prior action/capability details on failure and retains the last valid event catalog when GetEvents is unavailable.
- [x] Emergency-stop status fails closed at the UI boundary: malformed status responses no longer display an inactive state or overwrite the last known state.
- [x] Character-continuity refresh validates the interests list before replacing the editor; live-dashboard refresh validates its runtime/service/GPU envelope before rendering.
- [x] Refresh dashboard assets to `20261217-51`.
- [ ] Browser/API and assistive-technology acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Close completed source-level UI audit items

- [x] Record zero exact duplicate CSS rules and the 23 intentionally retained repeated selector families; no further consolidation is source-safe without a rendered baseline.
- [x] Static semantic review confirms one page H1, H2/H3 hierarchy, named header/main/navigation landmarks, all 146 static buttons and the skip link named, and no table markup requiring header associations.
- [x] Static disabled-control audit confirms all five disabled HTML controls have valid accessible descriptions; dynamic disabled states have contextual help or busy/status feedback for the audited runtime, event, action, hardware, setup and profile controls.
- [x] Close the stale UI roadmap item for stream-state reconciliation: OBS WebSocket v5 GetStreamStatus is implemented, lifecycle events remain authoritative, and unknown is preserved when OBS cannot reconcile.
- [x] Document the remaining visual, generated-DOM, keyboard and screen-reader exceptions in web/ASSETS.md and ROADMAP_UI.md.
- [ ] Rendered contrast, focus order, responsive cascade, generated controls, keyboard and screen-reader acceptance remain outstanding; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Keyboard focus for disclosure controls

- [x] Include native `summary` disclosure controls in the shared visible `:focus-visible` treatment so collapsed viewer digests can be operated and located by keyboard.
- [x] Refresh dashboard assets to `20261217-50`.
- [ ] Keyboard and screen-reader acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Complete additional workspace empty states

- [x] Viewer digests show an explicit empty message when no long-term digest records exist.
- [x] Capability manager shows an actionable empty state when the manifest contains no capabilities.
- [x] Advanced settings distinguishes an empty inventory from a filter with no matching settings.
- [x] Refresh dashboard assets to `20261217-49`.
- [ ] Browser and assistive-technology acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Preserve unsaved hardware and template choices

- [x] Hardware detection refresh now compares the visible controls with the last saved desired configuration and refuses to overwrite unsaved inference edits; successful Save explicitly reloads the canonical saved snapshot.
- [x] Profile-template refresh preserves the currently selected template when it still exists.
- [x] Refresh dashboard assets to `20261217-48`.
- [ ] Browser/operator acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Reconcile final static UI contracts and stylesheet debt

- [x] Re-audit current HTML/JS references: 394 unique static IDs, no duplicates, all 23 `aria-describedby` references resolve, all 289 distinct direct controller ID references resolve, and all five statically disabled controls have accessible descriptions.
- [x] Re-audit current stylesheet: 408 rule blocks, 23 repeated selector families, zero exact duplicate selector/declaration rules. Record the result and why remaining variants are intentionally retained in `web/ASSETS.md`.
- [ ] Rendered contrast, focus order, responsive cascade, generated controls, keyboard and screen-reader acceptance remain outstanding; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Bound long viewer-memory result regions

- [x] Bound the viewer profile record, conversation timeline and fact/provenance result areas to a viewport-relative scroll region rather than extending the whole workspace indefinitely.
- [x] Make each result region keyboard-focusable and expose a descriptive region name; retain a visible focus outline.
- [x] Refresh dashboard assets to `20261217-47`.
- [ ] Responsive, keyboard and screen-reader acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Reduce long viewer-memory scrolling

- [x] Render per-viewer long-term digests as native accessible disclosure sections, collapsed by default with viewer ID and excerpt count visible.
- [x] Preserve each viewer section's expanded/collapsed state when the digest list refreshes successfully.
- [x] Validate digest entry content before rendering and retain the prior list on malformed data; refresh assets to `20261217-46`.
- [ ] Browser, keyboard and screen-reader acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Isolate runtime and service status refreshes

- [x] Runtime status refresh validates the runtime envelope and retains the previous runtime snapshot on failure; a separate model-download status failure can no longer overwrite runtime details.
- [x] Network allowlist refresh validates its list and client address before changing the editor; malformed responses retain the previous contents.
- [x] OBS connection refresh validates host, port and credential-source metadata before changing controls; malformed responses retain the previous settings display.
- [x] Refresh dashboard assets to `20261217-45`.
- [ ] Browser/API/operator acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Serialize permission changes with outbound delivery

- [x] Use the shared outbound-effect interlock for every atomic durable settings save and the final public send boundary.
- [x] Re-read current settings while holding the interlock immediately before each public message chunk; a saved chat-output, destination or Offline Test Mode change cannot slip between the final check and the send request.
- [x] Recheck proactive master permission, temporary stream memory and every retained event's current On/React state at the final send boundary; direct event reactions recheck their exact source/event On+React selection there too.
- [x] Preserve emergency-stop serialization through the same interlock; offline-mode changes route remaining chunks to local previews instead of public chat.
- [x] Refresh dashboard assets to `20261217-44`.
- [ ] Runtime concurrency/regression acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Runtime control accessibility and inventory preservation

- [x] Add persistent accessible explanations for Start chatbot and Stop chatbot; the text updates with runtime state and clarifies that stopping the chatbot does not stop llama.cpp or Streamer.bot.
- [x] Ensure telemetry/hardware, character and prompt-library refreshes preserve previous successful results on malformed responses; GPU and hardware replacement controls are built off-DOM.
- [x] Refresh dashboard assets to `20261217-43`.
- [ ] Remaining cross-workspace source audit and all browser, keyboard, screen-reader and operator acceptance remain open. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Character, prompt and hardware inventory refreshes

- [x] Saved character library, active character/version history, profile templates and prompt-draft lists validate response shapes and construct replacement options off-DOM before committing.
- [x] Invalid character-profile responses no longer partially overwrite the character editor; failed library/draft refreshes retain their previous options.
- [x] GPU telemetry validates its snapshot and builds cards off-DOM, retaining the previous sample if a malformed refresh arrives.
- [x] Hardware detection validates the inventory before replacing GPU selector controls and retains the last successful hardware report on failure.
- [x] Corrected profile create/template/duplicate flows to select the newly created profile only after refreshed options exist.
- [x] Refresh dashboard assets to `20261217-42`.
- [ ] Browser, operator and accessibility acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Protect unsaved configuration edits

- [x] Advanced-settings refresh now refuses to overwrite unsaved field edits or pending reset selections; the successful save flow explicitly permits its own post-save refresh.
- [x] Profile-list refresh preserves the selected profile editor contents instead of silently reloading over unsaved JSON/name edits; if the selected profile disappears, stale editor content is cleared and explained.
- [x] Added an explicit Reload selected profile action with an accessible disabled-state explanation; duplicating a profile now loads the newly created copy into the editor.
- [x] Refresh dashboard assets to `20261217-41`.
- [ ] Browser and operator acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — System workspace response contracts and transactional refreshes

- [x] Analytics now validates the report envelope before changing displayed totals, daily output or the enabled setting; failed/malformed refreshes retain the last successful report.
- [x] Backup inventory validates each entry before replacing the list; malformed data cannot clear a working inventory.
- [x] Configuration overview validates its response and renders into a detached fragment before committing; failed refreshes preserve the previous overview and expose `aria-busy` while loading.
- [x] Advanced settings inventory and compatibility warnings are validated together before replacing the inventory; pending edits are not discarded on failed refresh, and the workspace exposes `aria-busy`.
- [x] Profiles, permissions and backup schedule refreshes now validate response shapes before changing controls; profile lists are assembled off-DOM and failed refreshes preserve prior selections.
- [x] Diagnostics, capability inventory and setup preflight validate response structure before replacing visible results. Setup checklist is built off-DOM, keeps the previous checklist on failure and announces loading state.
- [x] Corrected setup loading-state target to the actual `setup-wizard` workspace panel.
- [x] Dashboard asset cache refreshed to `20261217-40`.
- [ ] Remaining source-level UI audit and all runtime/browser/keyboard/screen-reader acceptance remain open. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Announce viewer-memory refresh activity

- [x] Expose `aria-busy` on viewer profile, digest and fact/provenance results while their requests are active; clear it in every success, failure and invalid-input path.
- [x] Keep the prior successful data visible while refreshes run or fail; refresh dashboard assets to `20261217-39`.
- [ ] Browser and assistive-technology acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Remove superseded disabled-button opacity styling

- [x] Remove the legacy low-opacity disabled-button declaration that was already overridden by the authoritative final disabled-control rule; disabled text retains its explicit readable foreground, surface and border.
- [x] Refresh dashboard asset URLs to `20261217-38`.
- [ ] Rendered contrast and browser acceptance remain deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Retain the last valid Streamer.bot event catalog

- [x] Update the event subscription UI only when the latest GetEvents discovery result is successful and contains a valid catalog.
- [x] On partial/failed discovery, keep the last successfully discovered event names and controls visible and explain that a refresh is needed after reconnection; event names remain the exact names supplied by GetEvents.
- [x] Refresh dashboard asset URLs to `20261217-37`.
- [ ] Live reconnect and event-catalog acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Preserve viewer workspace data during refresh

- [x] Viewer profile refresh now retains the last successful profile list on request or response-shape failure.
- [x] Conversation digests, timeline results and fact/provenance results are built off-DOM and committed only after valid responses; invalid viewer IDs and failed refreshes no longer erase prior results.
- [x] Refresh dashboard asset URLs to `20261217-36`.
- [ ] Browser/API and accessibility acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Recheck proactive permissions at the delivery boundary

- [x] Re-read durable settings after proactive inference and immediately before public delivery; do not rely on the pre-inference settings snapshot.
- [x] Require proactive output, chat output and stream memory to remain enabled, and fail closed if any retained event context is no longer enabled under both On and React; also recheck emergency stop.
- [ ] Runtime race/regression acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Validate model search responses before replacing state

- [x] Require a well-formed model result array and discard malformed entries before changing the current repository/file selection.
- [x] Build search options off-DOM and commit the new results and clear the previous inspection only after a valid response; malformed/error responses preserve the prior working inspection.
- [x] Refresh dashboard assets to `20261217-35`.
- [ ] Browser/API acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Make repository inspection transactional

- [x] Keep the previous successful repository details and GGUF selection visible while a replacement inspection is pending.
- [x] Validate the replacement repository and any URL-selected GGUF path before committing new details/files to the UI; failed inspection leaves the previous working selection intact and explains that it was retained.
- [x] Render the new GGUF option list off-DOM and replace the current list only after inspection succeeds; refresh dashboard assets to `20261217-34`.
- [ ] Browser/API and model-download workflow acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Preserve inspected model state when search fails

- [x] Keep the last successfully inspected repository and GGUF selection intact while a new repository search is pending or fails; invalid/failed searches no longer clear usable model state.
- [x] Clear the prior inspection only after a new search succeeds, and provide explicit feedback when the previous inspection remains available.
- [ ] Browser/API acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Prevent overlapping model downloads

- [x] Keep the model-download lock authoritative across repository file selection changes; selecting another GGUF can no longer re-enable a second download while one is active or cancelling.
- [x] Guard both repository-based and direct-URL download entry points and keep the active-download explanation synchronised; refresh dashboard asset URLs to `20261217-33`.
- [ ] Browser/API and download-resume operator acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.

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

### December 17, 2026 — Keep disabled controls legible

- [x] Replace the global low-opacity disabled-button treatment with an explicit readable disabled surface, foreground and border.
- [x] Apply the same legible disabled styling to disabled form controls and remove the reduced-opacity treatment from dependent event React checkboxes.
- [x] Refresh dashboard assets to `20261217-27` and document the correction.
- [ ] Full component contrast and rendered-state acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Explain setup completion prerequisites

- [x] Give Mark setup complete and Reopen wizard independent accessible descriptions rather than pointing both at a generic status message.
- [x] Keep each explanation synchronised with preflight readiness, completion state and preflight failure.
- [x] Refresh dashboard assets to `20261217-26` and record the source change in the changelog.
- [ ] Browser and assistive-technology acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Preserve hidden workspace navigation state

- [x] Correct the desktop sidebar rule that forced `[hidden]` workspace sub-navigation to display.
- [x] Separate compact-layout grid styling from the hidden-state selector so responsive rules cannot re-show collapsed navigation groups.
- [x] Refresh all dashboard asset URLs to `20261217-25` and record the correction in the changelog.
- [ ] Browser/responsive navigation acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Re-audit static dashboard ID and description contracts

- [x] Re-scan the updated dashboard markup: 388 static IDs are unique, with no duplicate IDs.
- [x] Confirm all 18 static `aria-describedby` references resolve to existing static targets; generated event-control descriptions are separately created with unique IDs by the event catalog renderer.
- [ ] Runtime-generated DOM, keyboard and screen-reader acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Improve primary button text contrast

- [x] Correct the primary button gradient: the previous first stop produced only 3.96:1 contrast with the normal dashboard text colour, below the 4.5:1 normal-text target.
- [x] Darken both gradient stops so the normal and brightness-hover states remain above 4.5:1 against the button text (static sRGB calculation); preserve the existing button shape, spacing and interaction treatment.
- [x] Increment the shared frontend asset version to `20261217-24`.
- [ ] Full component/overlay/focus contrast and visual acceptance remain deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Announce setup preview outcomes separately from generated text

- [x] Add concise status regions for the local inference preview and offline event-reaction preview.
- [x] Announce progress, success and failure without making the potentially long generated preview body a live region.
- [x] Keep the explicit guarantee visible that setup previews do not send public chat or execute Streamer.bot actions.
- [x] Increment the shared frontend asset version to `20261217-23`.
- [ ] Browser and assistive-technology acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Make viewer-memory results easier to understand

- [x] Add a concise polite result status for the owner-only viewer profile list without announcing the full record dump.
- [x] Report timeline loading, invalid viewer IDs, matching/retained turn counts and request failures separately from the detailed context preview.
- [x] Expose timeline loading through `aria-busy` and clear it for invalid input, success and failure.
- [x] Increment the shared frontend asset version to `20261217-22`.
- [ ] Browser, privacy and assistive-technology acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Associate dynamic controls with their current status

- [x] Associate Start/Stop chatbot controls with the current runtime status so disabled state is explained by the live runtime state.
- [x] Associate Streamer.bot connection save with its saving/result status.
- [x] Associate emergency-stop management with its current status and explanatory text.
- [x] Associate application backup creation with its backup progress/result status.
- [x] Increment the shared frontend asset version to `20261217-21`.
- [ ] Browser, keyboard and screen-reader acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Gate guarded action execution in the dashboard

- [x] Keep Execute disabled until an enabled action from the latest capability list is selected, its exact ID is present in the allowlist, and the owner types `RUN ` followed by that exact ID.
- [x] Explain each unmet prerequisite beside the control and update the explanation as selection, allowlist and confirmation input change.
- [x] Clear the typed confirmation after a successful request to reduce accidental repeat execution; backend permission, emergency-stop and cooldown checks remain authoritative.
- [x] Increment the shared frontend asset version to `20261217-20`.
- [ ] Browser/operator acceptance remains deferred, including disabled/enabled state and denied-request behaviour. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Persist guarded action allowlist edits

- [x] Correct the guarded-action save handler to submit the edited `action_allowlist_json` together with the action cooldown; previously the handler submitted only the cooldown despite loading and editing the allowlist in the UI.
- [x] Keep backend validation authoritative for JSON shape, unique exact action IDs and cooldown bounds; reject a non-array before submitting.
- [x] Announce allowlist and cooldown save progress and the combined persisted result.
- [x] Increment the shared frontend asset version to `20261217-19`.
- [ ] Runtime/operator acceptance remains deferred; verify allowlist add/remove survives reload and that only discovered exact action IDs are accepted. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Announce guarded action workflow outcomes

- [x] Add a concise polite status region separate from the structured action-result output.
- [x] Announce local allowlist additions/removals and distinguish unsaved local edits from persisted settings.
- [x] Announce action cooldown save progress, success and failure.
- [x] Announce explicitly confirmed action request progress and its returned success/failure while keeping the detailed result separate.
- [x] Increment the shared frontend asset version to `20261217-18`.
- [ ] Browser and assistive-technology acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Expose model discovery busy state

- [x] Set `aria-busy` on the model repository workspace while searching or inspecting and clear it in every success/error path.
- [x] Keep the detailed result output separate from the polite status announcement so assistive technology receives concise state changes rather than full metadata dumps.
- [x] Increment the shared frontend asset version to `20261217-17`.
- [ ] Screen-reader and browser acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Explain direct model-download availability

- [x] Give the direct Hugging Face GGUF download button an accessible description explaining URL requirements and why it becomes unavailable during another active download.
- [x] Keep the direct-download description synchronised with active/cancelling download state.
- [x] Announce direct URL download start and failure through the model workspace status region.
- [x] Increment the shared frontend asset version to `20261217-16`.
- [ ] Browser and assistive-technology acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Reduce duplicated workspace explanations

- [x] Remove unrelated viewer-memory retention and transcript implementation details from Events & reactions; keep the event subscription, reaction, connection, proactive-limit and credential ownership guidance that belongs there.
- [x] Correct the Download from URL introduction so it describes direct URL downloads rather than repository search/inspection.
- [x] Increment the shared frontend asset version to `20261217-15`.
- [ ] Browser review of workspace scanability and long-page scrolling remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Make model discovery states explicit and isolate failures

- [x] Add an announced search status for model discovery, including empty queries, active search, result counts and API errors.
- [x] Report repository inspection progress, available GGUF file counts and inspection failures separately from the detailed metadata output.
- [x] Keep a successful repository inspection usable when the separate current-download-status request fails; report that secondary failure without incorrectly invalidating the inspected repository.
- [x] Explain when the Cancel download control is unavailable, active or already cancelling; retain safe partial-download/resume messaging.
- [x] Remove the duplicate nested download heading and correct duplicated wording in the model and Streamer.bot help copy.
- [x] Increment the shared frontend asset version to `20261217-14`.
- [ ] Browser/API acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Refresh asset cache after accessibility source updates

- [x] Increment the shared dashboard asset version after the latest HTML, CSS and JavaScript changes so clients request the updated files rather than reusing the previous cached URLs.
- [ ] Browser cache-refresh acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Expose the event React dependency to assistive technology

- [x] Associate each disabled React checkbox with its visible explanation that Listen/On must be enabled first.
- [x] Give each event's dependency explanation a unique stable-per-render DOM ID so `aria-describedby` never points at a missing or duplicate target.
- [ ] Keyboard/screen-reader acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Add keyboard skip navigation and a page-level heading

- [x] Add a first-focusable skip link that moves keyboard users past the shared header to the main dashboard content.
- [x] Add a single visually hidden page-level H1 so workspace H2 headings sit under a meaningful document heading without changing the visual layout.
- [x] Keep the skip link visibly styled on keyboard focus and preserve the existing dashboard shell.
- [ ] Keyboard/screen-reader and responsive acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Explain disabled inference controls and apply state

- [x] Give the llama.cpp apply button an explicit accessible description for both pending and no-op states; clarify that applying affects llama.cpp only.
- [x] Expand the shared hardware-control description so automatic tuning clearly explains why the manual inference fields are disabled and how to unlock them.
- [x] Increment the dashboard asset cache version.
- [ ] Continue the wider disabled-control, empty/loading/error-state and accessibility source audit. Browser, keyboard and screen-reader acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 17, 2026 v1.1 source-scope re-audit: reviewed remaining unchecked items and continued small, safe accessibility/source corrections where they do not depend on visual or runtime acceptance. Outstanding release gates include browser/operator acceptance, automated regression execution, fresh-install/upgrade, backup/restore, live integrations, security/privacy and stability validation. These remain open and v1.1 is not declared production-ready. Testing remains deferred until explicitly resumed. No tests, builds, browser checks, deployments or GitHub Actions were run.

- [x] Remove stale event-settings save/load references to controls now owned by Central Permissions and Guarded Actions; those pages are the sole editors.
- [x] Consolidate duplicate navigation and setting editors: Hardware & inference has one navigation entry; central permissions own feature-enable toggles; advanced inventory marks dedicated-workspace settings read-only and links to their canonical editor; model-specific overrides are labelled distinctly from global defaults. Runtime acceptance remains pending.
- [x] Increment the frontend asset version so browsers load the updated live-stream handler.

### December 17, 2026 — Deliver telemetry through the live event stream

- [x] Include the latest host GPU/CPU/DRAM telemetry and selected inference GPU UUIDs in every one-second SSE update; the frontend now consumes the selected-device state from the same event.
- [x] Keep the five-second dashboard activity snapshot separate from the one-second hardware telemetry stream, so activity refresh cadence does not throttle live hardware readings.
- [ ] Runtime acceptance remains pending: confirm the dashboard telemetry timestamp and values advance about once per second and recover after an SSE reconnect. No tests, builds, browser checks, deployments or GitHub Actions were run.
### December 17, 2026 — Telemetry chart rendering

- [x] Add chart-specific CSS for the CPU, DRAM and GPU line graphs, including explicit SVG sizing and visible polyline/grid styling.
- [x] Increment frontend cache-busting version.
- [ ] Runtime/browser acceptance remains outstanding; no tests, builds or browser checks were run.

### December 17, 2026 — Telemetry data integrity correction

- [x] Fix invalid JSON output in the monitor's system telemetry update.
- [x] Pass CPU and DRAM metrics through the backend telemetry reader to the live dashboard.
- [ ] Runtime acceptance remains outstanding; no tests, builds or browser checks were run.

### December 17, 2026 — Dashboard application loading fix

- [x] Remove the unintended literal `\\n` from the dashboard script declaration, restoring valid JavaScript syntax.
- [x] Update the frontend cache-busting version for the dashboard script.
- [ ] Runtime/browser acceptance remains outstanding; no tests or builds were run.

### December 17, 2026 — Telemetry mount syntax fix

- [x] Split the GPU telemetry output and read-only host `/proc` bind mounts into separate valid Compose volume entries.
- [ ] Runtime acceptance remains outstanding; no tests, builds or Compose validation were run.

### December 17, 2026 — CPU and DRAM monitoring

- [x] Extend the isolated host telemetry monitor to report CPU utilisation and DRAM usage once per second.
- [x] Add 30-second CPU and DRAM line graphs and current DRAM used/total values to the live dashboard.
- [ ] Operator acceptance remains outstanding; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Rolling GPU utilisation graph

- [x] Add a small line chart to each dashboard GPU card, plotting up to 30 seconds of GPU utilisation samples as live telemetry arrives.
- [ ] Operator visual acceptance remains outstanding; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — One-second GPU sensor sampling

- [x] Change the host GPU monitor's configured sampling interval from three seconds to one second, matching the live SSE delivery and UI update cadence.
- [ ] Operator acceptance remains outstanding after the GPU monitor image is rebuilt and recreated. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Live GPU telemetry delivery

- [x] Add GPU samples to the existing authenticated SSE stream and render dashboard GPU cards as samples arrive (one-second delivery cadence).
- [x] Set the hardware workspace's telemetry polling cadence to one second and make its status label match.
- [ ] Operator acceptance remains outstanding: verify live values and reconnection after a network interruption. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Event-reaction character-card parity

- [x] Inject the active saved character profile and owner custom instructions into event-reaction prompts, as already done for addressed chat replies.
- [x] Apply the same configured curiosity, humour, enthusiasm, sarcasm, friendliness and eccentricity traits to event reactions.
- [ ] Operator acceptance remains pending: edit the active character card, trigger an enabled event and confirm the reaction uses the updated character voice. No tests, builds, browser checks, deployments or GitHub Actions were run.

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

- [x] Restore automatic CUDA selection when explicit inference GPU UUIDs are checked; the backend and browser preview now agree on CUDA mode and GPU-layer fallback.
- [ ] Operator/browser acceptance remains outstanding. No tests, builds, browser checks, deployments or GitHub Actions were run.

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

### December 17, 2026 — Dashboard authentication should be transparent by default

- [x] Correct the frontend startup flow to read the backend's existing access mode and automatically connect in default `lan` mode; no manual token entry or browser token storage is used for LAN access.
- [x] Preserve explicit `token` mode as an opt-in security configuration, with remembered-token login where configured; only attach Authorization headers when a token is present.
- [x] Preserve backend private-network and allowlist enforcement in LAN mode and bearer-token enforcement in token mode.
- [ ] Operator/browser acceptance remains pending, including LAN auto-entry and explicit token-mode behavior. No tests, builds, deployments or GitHub Actions were run.

### December 17, 2026 — GPU inventory fallback and dashboard authentication persistence

- [x] Use the existing GPU monitor telemetry as a safe fallback source for hardware selection when the standalone GPU inventory file is absent/empty; only accept fresh schema-versioned samples and derive available VRAM from total minus used memory.
- [x] Persist dashboard bearer-token authentication across browser restarts, migrate the previous sessionStorage value, and remove rejected credentials.
- [x] Ensure a missing inference-apply GID never adds the backend to the root group; retain the dedicated installer-managed group when configured.
- [ ] Validate GPU discovery/selection, inference apply permissions and remembered token behaviour during the deferred operator test phase. No tests, builds, browser checks, deployments or GitHub Actions were run.

### December 17, 2026 — Transcript diagnostics extraction

- [x] Move privacy-preserving transcript file-size diagnostics into `headless_chat_history.py`; keep the runtime wrapper and snapshot contract unchanged.
- [x] Preserve symlink/non-regular-file rejection and the 100 MiB reporting cap; add source-level regression coverage for regular files and symlink inputs.
- [ ] Execute the focused regression and runtime recovery checks only after testing is explicitly resumed.

- [x] Skip valid-JSON transcript records and reject malformed entry-builder role values unless `role` is a string, preventing unhashable list/object roles from raising.
- [x] Add regression contract cases for both unhashable role shapes; tests remain unexecuted as requested.
- [ ] Runtime recovery and automated validation remain postponed.

### December 17, 2026 — Chat event payload extraction

- [x] Extract chat payload parsing into `chat_event_payload.py` and retain the runtime's existing behavior through delegation.
- [x] Add unexecuted contract coverage for message variants, reply fallback and invalid shapes.
- [x] **Superseded/closed:** supported-runtime chat routing and lifecycle policies are implemented; the retired desktop entrypoint has no production callers. Runtime validation remains postponed.

### December 17, 2026 — Incoming event routing extraction

- [x] Extract pure incoming event classification to `event_dispatch_policy.py`; keep deduplication and lifecycle effects in the runtime.
- [x] Add unexecuted contract coverage for test-event filtering and event route precedence.
- [x] **Superseded/closed:** the compatibility runtime has been retired to a notice-only entrypoint; supported event/chat orchestration lives in `headless_runtime.py` and dedicated policy modules.

### December 17, 2026 — Legacy event reactions are no longer canned

- [x] Replace fixed template replies in the compatibility event path with fresh model generation grounded in the event summary.
- [x] Preserve opt-in, session, cooldown and hourly-cap guards; do not generate on the WebSocket dispatch thread.
- [x] **Superseded/closed:** `streamerbot_ai.py` is notice-only, with no production imports; retained solely to direct old invocations to the supported Docker/browser app.

### December 17, 2026 — Streamer.bot event policy extraction

- [x] Isolate event category validation, bounded event counts and stable event-key generation in `event_policy.py`.
- [x] Retain legacy method signatures as delegates and add unexecuted contract coverage.
- [x] **Superseded/closed:** event dispatch and lifecycle responsibilities are in the supported headless runtime and dedicated policy modules; no compatibility runtime remains.

### December 17, 2026 — Proactive-message policy extraction

- [x] Extract the pure proactive eligibility decision to `proactive_policy.py` and retain a compatibility delegate in the legacy runtime.
- [x] Add focused policy contract coverage; tests remain unexecuted.
- [x] **Superseded/closed:** supported imports have migrated to `webapp.py` and `headless_runtime.py`; retired entrypoint is notice-only.

### December 17, 2026 — Runtime policy and chat rhythm extraction

- [x] Extract anonymous chat rhythm aggregation and timestamp-window pruning into `chat_rhythm.py`.
- [x] Extract request envelope validation and capability failure classification into `streamerbot_request_policy.py`, retaining runtime wrappers.
- [x] Remove remaining inherited-franchise phrasing from default voice guidance/examples and clarify the README's temporary compatibility module.
- [x] **Superseded/closed:** production imports are migrated. The file remains as a notice-only entrypoint rather than being deleted, to give existing invocations a clear retirement message.

### December 17, 2026 — Runtime helper extraction and persona ownership

- [x] Extract active-viewer aggregation and message classification helpers into `streamerbot_data.py` while retaining temporary runtime compatibility wrappers.
- [x] Remove the inherited franchise-specific default identity and lore. The default companion is now original and owner-configurable; retired lore lookup fails safe with no result.
- [x] Update affected test contracts without executing them.
- [x] **Superseded/closed:** runtime retirement and active documentation reconciliation are complete; historical audit and migration references remain explicitly historical/upgrade compatibility. Validation remains postponed.

### December 17, 2026 — Legacy runtime decomposition (implementation only)

- [x] Move privacy-conscious stream context extraction/classification and chat routing/session rules into standalone modules, preserving compatibility wrappers.
- [x] Move fixed owner-approved Streamer.bot action argument policy parsing and validation into `streamerbot_action_policy.py`; execution guards remain in the runtime.
- [x] Correct the backend module description so it no longer claims the desktop application remains supported.
- [x] **Superseded/closed:** no production caller depends on the retired compatibility module; supported runtime uses `webapp.py` and `headless_runtime.py`.


### December 17, 2026 — Coordinated UI roadmap implementation pass

- [x] Extract CSS and JavaScript into ordered static assets; add safe backend asset serving and document the asset structure.
- [x] Implement shared workspace styling/focus/status hooks and Events & reactions search, filtering and confirmed source-scoped listen controls. Bulk changes preserve React preferences and guidance.
- [x] Remove exact duplicate stylesheet rules and add static UI contract coverage for the new asset and event behaviour.
- [x] Source-side CSS consolidation and accessibility/status inventory were completed in the later whole-dashboard review below: obsolete layout generations removed, remaining variants mapped to their owning contexts, and all visible controls have accessible names. Operator/browser visual acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.
- Detailed status: [`ROADMAP_UI.md`](ROADMAP_UI.md).


### December 17, 2026 — UI-01 source baseline and token coverage

- [x] Complete source-level inventory of the current theme and core component values; extend foundational tokens to shared layout and control primitives without a planned visual redesign.
- [ ] Operator/browser visual acceptance at desktop, tablet and mobile remains outstanding. UI-01 stays open. No tests, builds, deployments or GitHub Actions.
- Detailed status: [`ROADMAP_UI.md`](ROADMAP_UI.md).


### December 17, 2026 — UI roadmap progress: UI-01

- [x] Source-level baseline and foundational component rules recorded; initial shared CSS design tokens added on `develop` using existing visual values.
- [ ] Desktop/tablet/mobile browser review and visual-equivalence acceptance remain outstanding. No tests, builds, deployments or GitHub Actions.
- Detailed task status: [`ROADMAP_UI.md`](ROADMAP_UI.md).

### December 17, 2026 — Event listen/reaction dependency clarity

- [x] Make the first event toggle (`On`) the prerequisite for the second (`React`): disable React while listening is off, and show per-event reaction instructions only when both toggles are enabled.
- [x] Preserve a saved React preference and its owner guidance when On is switched off; re-enabling On restores the previously selected reaction choice without silently changing stored settings.
- [x] Clarify the control meanings in accessible titles and status copy, and replace the remaining legacy character label in the event control.
- [x] Extend the static UI contract for the dependency, conditional guidance and preservation behaviour. Tests and browser acceptance remain unrun.

### December 17, 2026 — Whole-dashboard UI review and improvement backlog

- [x] Review all 32 workspace destinations, navigation-to-panel mappings, duplicate element IDs, shared shell, stylesheet selector repetition, major control groups and responsive/accessibility hooks by source inspection. All 32 navigation destinations map to exactly one panel; no duplicate IDs were found.
- [x] Consolidate the stylesheet in controlled groups: remove the bootstrap-era base palette, obsolete 248px sidebar shell and superseded navigation generation; keep only responsive/state-specific selector variants where they express distinct breakpoints or states. Shared workspace rules remain authoritative for headings, descriptions, rows, buttons, focus and status feedback. Visual acceptance remains deferred.
- [x] Split high-churn dashboard responsibilities into static modules with explicit boundaries: shared UI helpers, event guidance, global search, live telemetry, model management and Streamer.bot event subscriptions. Keep API/authentication, workspace routing and cross-workspace orchestration in the main controller; preserve Flask routes and existing element IDs.
- [x] Standardise shared workspace introductions/descriptions, card surfaces, form rows, action sizing, status feedback, keyboard focus and destructive-action confirmation through shared workspace CSS and UI helpers; retain panel-specific layouts where their content requires it.
- [x] **Event-catalog usability implemented:** searchable event/source names, source filtering, enabled-only filtering, source-grouped event cards and confirmed source-scoped Listen to all / Stop all actions. Bulk actions modify only On and preserve React choices/guidance; per-event opt-in remains available. UI source contracts are present; browser/keyboard acceptance remains postponed.
- [x] Static source audit found all 120 visible HTML form controls have a visible/wrapping label or explicit accessible name; generated event controls also set accessible names, and shared focus/status patterns are present. Keyboard, screen-reader and contrast acceptance remain deferred to testing.
- [x] Reconcile workspace navigation with actual panel ownership, remove duplicate destinations/editors, make Advanced settings a read-only index for dedicated controls, and route global search directly to owning controls. System destinations remain category-grouped; no further source-level duplicate route/editor was identified.
- [ ] Visually inspect login and all workspaces at desktop, tablet and mobile sizes, including long content, empty/loading/error states and narrow event rows. No browser checks, tests, builds, deployment or GitHub Actions performed during this source review.

# LocalCast AI — Version 1.1 Roadmap


### December 17, 2026 — Keep event guidance prefilled without exhausting settings storage

- [x] Keep each event's suggestion as actual textarea value while computing untouched defaults from the live catalog instead of serialising every default into the settings payload.
- [x] Persist only owner-edited guidance and explicit empty strings; an intentionally cleared instruction remains empty after rerender/reload rather than being silently restored.
- [x] Preserve runtime fallback guidance for catalog events with no owner override, avoiding the 16 KB settings limit when the full Streamer.bot catalog is present.
- [x] Extend the UI contract to cover editable prefill, explicit-empty persistence and non-persistence of untouched suggestions. Automated tests and browser acceptance remain unrun.

### December 17, 2026 — Dashboard shell alignment audit

- [x] Correct the desktop dashboard top bar so it remains sticky in normal document flow instead of overlaying the dashboard title and first row of content.
- [x] Keep the 256px sidebar, top bar and main content on the same horizontal grid; reset the shell to normal full-width flow at tablet/mobile breakpoints.
- [x] Add a static UI contract for desktop and narrow-screen top bar/content geometry.
- [x] Complete the static visual-consistency source pass: remove obsolete CSS generations and centralise shared workspace treatment. Browser inspection of every workspace at desktop, tablet and mobile remains a deferred acceptance task.


**Status (updated December 17, 2026):** The Tkinter GUI, installer and compatibility runtime/test migration are complete; `streamerbot_ai.py` is notice-only and `migrate-desktop.sh` remains solely as a one-time data importer. V1.1 implementation is on `develop`; the original dashboard/module/branding/compatibility scope is complete, but subsequent December 17 source review identified and is addressing additional UI result-state, disabled-control, guarded-action persistence/safety, workspace hierarchy and contrast defects. These source follow-ups are tracked above and in `ROADMAP_UI.md`; they must not be described as validation-only. Release readiness also remains blocked by deferred browser, live integration, fresh-install, upgrade, backup/restore, security/privacy and operator acceptance. The implementation checklist records completed code separately from outstanding operator acceptance. The operator's test installation is on the V1.1 development build and has previously reported healthy, with Streamer.bot connected, event subscriptions acknowledged and capability discovery complete (6/6). The earlier complete local regression run (`--all`) passed: shell syntax checks PASS, full Python regression suite PASS, both exit codes 0 (report run `20261216T203755Z`). This confirms those regressions were resolved in the checkout tested by that report; the report predates the current GPU telemetry changes, which remain untested. Remaining work is browser-wide, live Streamer.bot/Twitch event, upgrade, backup/recovery and operator acceptance; automated regression validation is complete only for that earlier checkout. Not production-released.  
**Target:** Make normal application setup and supported runtime configuration manageable from the dashboard, without requiring routine edits to `.env`, JSON, Python files or Docker Compose.  
**Repository:** `Devills-Hill/Ollama-streamerbot-interface`  
**Policy:** Checklist items are marked complete only when their implementation is present in `develop`; validation status is tracked separately. Do not use GitHub Actions. Keep all remaining work in the validation checklist; do not deploy or run tests until explicitly requested.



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

- [x] Adopt **LocalCast AI** as the product name and **Your stream. Your companion. Your rules.** as the product tagline.
- [x] Update the dashboard document title, visible product lockup, control-centre label and README product identity on `develop`.
- [x] Update public-facing README and Linux installer guidance to describe the configured character and bot login rather than presenting the legacy Twitch account as a fixed product identity.
- [x] Rebrand the desktop installer label and application window, and core character prompt so the character identity is Number 5 without carrying the former product name; retain the Johnny 5-inspired configurable preset and character-guide material.
- [x] Add static UI contract coverage for the LocalCast AI dashboard title, brand heading, tagline and absence of the former product name.
- [x] Remove the former product-derived Twitch username as the fresh-install default; new installs must enter their own bot login, while previously saved settings remain untouched. Removed the legacy username fallback from the dashboard as well.
- [x] Audit active README, dashboard, backend, setup, character/profile and deployment-facing source/documentation for the retired product/character identity; correct the stale built-in High Energy profile preset and config_profiles module description. Retain old names only in migration mappings, explicitly historical roadmap entries and compatibility identifiers.
- [ ] Verify the rebrand in the browser at desktop, tablet and mobile sizes as part of operator acceptance. No tests or deployment performed for this branding pass.

## Additional release-acceptance gates

The core five acceptance areas remain the primary operator checklist. Add these cross-cutting checks so release readiness also covers the failure cases and operational edges:

- [ ] **Security and permissions:** verify unauthenticated access is denied; owner permissions and confirmation gates protect outbound chat, event reactions and actions; secrets never appear in logs, diagnostics, exports or error responses.
- [ ] **Dependency-loss and recovery:** independently interrupt Streamer.bot, llama.cpp and model-service connectivity; confirm clear status/error feedback, bounded retries and recovery without duplicate runtime starts or event subscriptions.
- [ ] **Data integrity and privacy:** verify viewer memory can be inspected, corrected and deleted; retention controls work; viewer/channel histories remain isolated; exports and backups contain only intended data.
- [ ] **Load and long-run stability:** observe an extended runtime and a burst of chat/events; check for duplicate reactions, stuck jobs, reconnect loops, unbounded log/memory growth and correct rate-limit behaviour.
- [ ] **Fresh-install and invalid-configuration paths:** validate first-run setup plus missing credentials, unavailable model files, malformed settings and incompatible configuration; guidance must be actionable and existing data must remain intact.
- [ ] **Operator documentation and release package:** reconcile install, upgrade, troubleshooting, backup/restore and rollback instructions with the actual UI/scripts; verify changelog, version identifiers and packaged files agree.

These are validation-only gates unless an acceptance failure exposes a real defect. Do not reopen completed implementation or deploy/test automatically.


## V1.1 implementation log

### December 16, 2026 — Complete regression suite PASS

- [x] Record operator report run `20261216T203755Z`, mode `--all`.
- [x] Confirm shell syntax checks PASS and complete Python regression suite PASS; both exit codes are 0.
- [x] Confirm the previously outstanding addressed-reply prompt test now passes as part of the full suite.
- [x] Mark the automated regression gate complete for this reported checkout. The report is operator-provided; no test command was run by the assistant.
- [ ] Continue remaining browser, live-event, upgrade and backup/recovery acceptance. This does not constitute a production release or deployment.

### December 16, 2026 — Fifth regression report and targeted corrections

- [x] Record the fifth host-side run: 816 tests executed; shell syntax checks passed; four Python assertion failures.
- [x] Correct event-reaction tests to stub the inference/generation boundary. These tests exercise event eligibility and dispatch, not a live llama.cpp model; relying on real inference made them nondeterministic and prevented the mocked send boundary from being reached.
- [x] Align the unknown-event category assertion with the established safe fallback: unknown catalog events remain `other`, not `community`.
- [x] Confirmed by the subsequent complete `--all` regression report: Python suite and shell syntax checks both pass.


### December 16, 2026 — Fourth regression report and targeted corrections

- [x] Record the fourth host-side run accurately: 727 tests executed; shell syntax checks passed; Python suite reported 3 errors.
- [x] Normalize malformed doubled line-continuation backslashes in the backup-scheduler and headless-runtime test modules.
- [x] Identify the model-details disconnect: requests.Timeout inherits from OSError through the Requests exception hierarchy, and the broad backup I/O handler re-raised it for non-backup routes before the dedicated 502 handler could run.
- [x] Move the backup-only OSError/tar handling after the Requests timeout/request exception handlers so model-service failures receive the intended gateway response while backup failures retain their dedicated handling.
- [x] Confirmed by the subsequent complete `--all` regression report: Python suite and shell syntax checks both pass.


### December 16, 2026 — Third host-side regression report and targeted corrections

- [x] Record the third host-side result accurately: 720 tests executed with 7 errors.
- [x] Fix the malformed explicit line continuation in the prompt-lab concurrency test so unittest can import the module.
- [x] Initialize the shared disposable test environment before `webapp` is imported by the runtime-autostart test, removing its remaining host-side `/data` permission failure.
- [x] Normalize corrupt/non-finite timestamps in viewer digest summaries using the same safe timestamp helper already used for history records.
- [x] Correct the profile-apply test to patch both the data directory and the module-level settings-file path, so assertions inspect the temporary settings file actually written by the route.
- [ ] Diagnose the model-details test's `RemoteDisconnected`; the current excerpt does not include the server-side exception. Do not mark the HTTP error-response contract fixed until the next report confirms it.
- [x] Confirmed by the subsequent complete `--all` regression report: Python suite and shell syntax checks both pass.


### December 16, 2026 — Follow-up regression run and test isolation correction

- [x] Record the second host-side full-suite result accurately: 717 tests executed with 10 errors.
- [x] Trace the `/data` permission failure to `test_web_model_manager.py` importing `webapp` before the test environment was initialized; add a shared disposable test bootstrap imported before `webapp` in both webapp-dependent test modules.
- [x] Correct the token authorization test's missing loopback client address and the hardware fixture's missing required `parallel` setting.
- [x] Confirmed by the subsequent complete `--all` regression report: Python suite and shell syntax checks both pass.

### December 16, 2026 — First full regression run diagnosis

- [x] Record the first host-side full-suite result accurately: 375 tests executed; 6 failures and 35 errors. This is a failed validation run, not a release or deployment failure.
- [x] Identify confirmed deterministic test issues: stale route-block boundaries in lock-contract tests, stale preview response expectations, escaped backup filename regex, outdated inference marker count and mismatched deployment-recovery wording.
- [x] Fix runtime settings JSON parsing so an oversized integer is rejected as an individual invalid value without discarding otherwise valid settings.
- [x] Correct the affected regression assertions and keep the websocket-client dependency requirement explicit in requirements.txt; the operator's host test environment did not have the declared websocket-client package installed.
- [x] Correct the test-discovery import side effect by establishing one shared disposable `APP_DATA_DIR`, test-only dashboard token and token auth mode before either webapp-importing test module imports `webapp`; this prevents host tests from attempting to write to `/data`.
- [x] Complete the token-mode authorization fixture with a loopback client address and include the required `parallel` field in the manual hardware-settings fixture.
- [x] Confirmed by the subsequent complete `--all` regression report: Python suite and shell syntax checks both pass.

### December 16, 2026 — Shareable split test reports

- [x] Extend `bash run-tests.sh` to save each run under a UTC timestamped directory in `test-results/`.
- [x] Produce separate `summary.txt`, `environment.txt`, `shell-checks.txt`, `python-tests.txt` and `failures.txt` files, plus a ZIP containing the complete report.
- [x] Print the report directory and ZIP path, and write `test-results/latest-report.txt` for easy discovery. Keep generated reports ignored by Git.
- [x] Make the summary tell the operator exactly which files to send: summary and failures first on failure, relevant detailed logs as needed, or the complete ZIP.
- [x] Report generation is implemented but has not been executed; no test result is being claimed.

### December 16, 2026 — Local regression test runner

- [x] Add `bash run-tests.sh` on `develop`: the default `--all` mode runs the complete `unittest` discovery suite; `--ui` runs the focused static dashboard contract module.
- [x] Run host-side `bash -n` syntax checks for the deployment and inference-apply scripts before the Python tests.
- [x] Keep the runner local and non-destructive: no GitHub Actions, Docker startup/build, network access, deployment, or application-data mounts/writes.
- [x] Document that the runner is available; execution remains deferred until explicitly requested. Browser, live Streamer.bot/Twitch and host acceptance remain manual gates.

### December 16, 2026 — Overview connection activity clarity

- [x] Confirm from the operator's updated test installation that the backend is healthy, Streamer.bot is connected, event subscriptions are acknowledged and all 6 capability endpoints are available.
- [x] Trace the Overview's confusing error wall to its use of the last 30 runtime log entries without separating prior reconnect attempts from the active connection session.
- [x] Update the Overview to show activity from the latest successful Streamer.bot connection while connected, and the last 12 runtime entries while disconnected; preserve the backend diagnostic log history and add a static UI regression contract. Tests remain unexecuted; the operator subsequently deployed this change and visually confirmed the current-connection activity label and filtered log entries.


### December 15, 2026 — Streamer.bot capability refresh polling correction

- [x] Fix the dashboard's one-shot capability read: the backend performs discovery asynchronously, so the browser now polls while the status is refreshing instead of leaving the UI permanently stuck on that intermediate state.
- [x] Bound browser polling to 40 checks at 1.5-second intervals and show an explicit long-running message if discovery does not finish; discovery remains read-only and action execution remains disabled.
- [x] Add a static UI contract for polling and timeout feedback. Automated test execution and live Streamer.bot acceptance remain pending.


### December 15, 2026 — Sidebar typography and top spacing refinement

- [x] Increase all always-visible sidebar category headings (Overview, Personality, Streamer.bot, Model Management, Viewer Memory, Configuration, Control & Safety, Monitoring & Maintenance) to a clearer, high-contrast, heavy-weight hierarchy on desktop and mobile.
- [x] Reserve additional vertical space above the first navigation group so the Overview heading cannot crowd the fixed sidebar brand.
- [x] Add source-contract coverage for the category typography and top clearance. Automated tests and browser visual acceptance remain pending; this change is on develop only.

### December 15, 2026 — Always-visible categorized sidebar
- [x] Replace click-to-reveal category navigation with a persistent, category-first sidebar: Overview, Personality, Streamer.bot, Models, Memory and System groups and every workspace link remain visible together.
- [x] Keep workspace panel switching and remembered last-selected panel behaviour; selecting a link changes the content area without collapsing or hiding other navigation categories.
- [x] Keep the full navigation usable on smaller screens by stacking category groups and using a compact two-column link layout. Browser visual/responsive acceptance remains in the outstanding validation checklist; no tests or deployment performed.


### December 15, 2026 — V1.1 test-install deployment confirmation (commit c95579e)

- [x] Deploy the exact develop commit c95579ee79ab3c1b1a2f1d32d1f720c36478ae8e to the operator's test installation by building and replacing only the backend service with candidate image ollama-streamerbot-interface-backend:release-c95579e-20261215T144847Z.
- [x] Verify the backend container is running and Docker health is healthy; confirm /app/VERSION reports 1.1.0-dev.
- [x] Verify llama.cpp remains running, Streamer.bot 1.0.7 connects, event subscriptions are acknowledged, and capability discovery completes with 6/6 endpoints available.
- [x] Verify the source checkout is clean on develop at the deployed commit and create the correctly named rollback alias ollama-streamerbot-interface-backend:rollback-c95579e-20261215T144847Z; both rollback aliases resolve to the preserved previous image ID sha256:6a63b730fb099a3b1fcf31bd8fb50f7be0cfd15392a55b0217a22b5bd59a08a2.
- [x] Record the successful backend-only test-install deployment and health smoke check. Browser, runtime, live-event and automated regression validation remain tracked in the consolidated outstanding checklist; deployment health is not full V1.1 acceptance. This remains a test installation, not a production release.

### December 15, 2026 — Finvista-inspired System workspace redesign

- [x] Reorganise all 15 System-tab sections into a responsive 12-column workspace: compact operational/configuration panels use a two-column desktop layout, while information-dense sections (settings inventory, hardware, import/export, updates, analytics, diagnostics, backups and security) span the full width.
- [x] Add a dedicated System workspace introduction and visual hierarchy, with consistent panel surfaces, accent markers, spacing, compact diagnostic output and responsive tablet/mobile collapse.
- [x] Preserve each existing section, element ID, tab/tabpanel contract, API endpoint, setting key and action handler; the redesign is presentation/layout only.
- [x] Superseded by the consolidated dashboard browser-acceptance gate in the V1.1 validation checklist; retain this historical entry without duplicating the same browser task.

### December 15, 2026 — System settings inventory layout refinement

- [x] Replace the single vertical stack of advanced setting cards with responsive category panels and multi-column setting grids; wide screens use multiple columns, narrower screens collapse cleanly to one column.
- [x] Improve setting-card hierarchy, spacing, control sizing, category expand/collapse affordance and reset-state feedback without changing setting keys, validation, save semantics or apply timing.
- [x] Keep search behaviour, read-only routing and pending reset/edit tracking intact. Browser visual/responsive acceptance remains pending; no tests or deployment performed.

### December 15, 2026 — V1.1 develop installation smoke check

- [x] Update the operator's existing `develop` checkout to commit `8eabf2d99379` and build the versioned V1.1 backend candidate image `release-8eabf2d99379-20261215T120644Z`.
- [x] Create and verify the pre-update application-data checkpoint `nr5-data-20261215T120722Z-0bede458.tar.gz` before replacing the backend.
- [x] Replace only the Compose `backend` service using `--no-deps --no-build`; the new `1.1.0-dev` backend reached healthy status. The existing llama.cpp container remained running and healthy. No Compose teardown, volume removal, `main` merge or GitHub Actions were used.
- [ ] Continue browser, runtime, Streamer.bot/Twitch event and full regression validation. This is an operator test installation, not a V1.1 production release; automated tests have not been run as part of this deployment.

### December 15, 2026 — CPU-only fallback profile completion

- [x] Add the previously deferred CPU-only fallback built-in profile now that CPU inference mode is implemented and safely applicable.
- [x] Apply CPU mode with zero GPU layers while preserving the current validated CPU-thread, context and parallel settings; the template clearly explains that this deployment still requires its NVIDIA container runtime.
- [x] Add regression coverage for CPU-only hardware selection and preservation of unrelated hardware tuning. Tests remain unexecuted pending final validation.

### December 15, 2026 — Event reaction rate-limit correction

- [x] Make the cooldown apply per event type rather than globally, so a follow does not suppress an unrelated raid/subscription/cheer reaction.
- [x] Raise fresh-install defaults from two reactions per hour and a two-minute global cooldown to twenty per hour and a ten-second per-event cooldown. The existing hourly cap remains an explicit owner-controlled safety limit.
- [x] Add regression coverage for independent event cooldown keys. Existing saved owner settings are not silently overwritten; test execution remains deferred.


### December 15, 2026 — Event-specific acknowledgements and per-event help

- [x] Add distinct reaction intent for follows, subscriptions/resubs, gifted subscriptions, raids, cheers/Bits, Super Chats/Stickers, donations, channel-point redemptions, Hype Trains, polls/goals, stream lifecycle, OBS, ad breaks and moderation events.
- [x] Thank the correct person by name when identified: follower, subscriber, resubscriber, gift-giver, raider, cheerer, donor or redeemer. Distinguish raid host from incoming viewers and gift-giver from recipient.
- [x] Expand bounded metadata extraction for common Streamer.bot identity, gift, recipient, amount and viewer-count fields, including nested eventData objects. Emit only allowlisted scalar details.
- [x] Add a reaction-intent tooltip to every dynamically discovered event row and both event controls, with safe fallback guidance for unknown integrations.
- [x] Add regression coverage for event-specific acknowledgement intent and nested event identity extraction. Tests remain unexecuted by request; no build, deployment or production restart.


### December 15, 2026 — Recovery boundary regression coverage

- [x] Extend deployment recovery source-contract coverage for the stable-main checkout guard, backend-only Compose replacement, health verification and explicit absence of Compose teardown or volume removal.
- [x] Confirm all capability implementation and test evidence paths registered by the capability manager exist in the repository.
- [x] No tests were executed; these checks remain part of final validation.

### December 15, 2026 — Deployment checkpoint compatibility correction

- [x] Run the pre-update checkpoint command from the staged candidate image, not the currently running backend. This allows upgrades from stable V1 installations that predate the V1.1 backup/update modules while keeping the live backend online.
- [x] Add source-contract regression coverage that prevents the deployment script from depending on V1.1 Python modules being present in the old running container.
- [x] No deployment, build, test execution or production restart was performed.

### December 15, 2026 — Effective context compatibility correction
- [x] Keep the compatibility endpoint available if optional hardware telemetry is unavailable, falling back to the legacy context target rather than failing the report.

- [x] Compare response-token limits against the selected model's effective context first, then applied/desired hardware context, with the legacy global context only as a fallback.
- [x] Add regression coverage for applied hardware context and a selected model with a lower effective context. Execution remains in final validation.

### December 15, 2026 — Regression test inventory complete

- [x] Add targeted backend unit/API regression coverage alongside each implemented subsystem, including settings, migration, import/export, backups, model parameters, capability support, setup preview, analytics and update recovery.
- [x] Add static UI contract coverage for required dashboard controls, accessibility feedback, apply timing, responsive breakpoints and the new setup/security/update surfaces.
- [x] Leave test execution, browser interaction and host acceptance entirely in the final validation phase as requested.

### December 15, 2026 — Release notes and compatibility preflight

- [x] Add a V1.1 development changelog with explicit compatibility, migration, deployment and known-limitation notes.
- [x] Display the installed build's changelog in the update manager/dashboard.
- [x] Require and print `CHANGELOG.md` from fetched `origin/main` before the host deployment script merges/builds/replaces the backend; refuse an update if candidate notes are missing.
- [x] Add regression coverage for bounded release-note loading and the pre-deployment changelog gate. Tests and host update acceptance remain deferred.

### December 15, 2026 — Interrupted deployment recovery

- [x] Persist an atomic, mode-0600 host-side state file containing candidate/rollback image tags, prior build identity and the verified checkpoint.
- [x] Detect incomplete or corrupt state before a new deployment; refuse to proceed until the operator explicitly recovers.
- [x] Add `docker-deploy.sh --recover`, which restores only the retained backend image, verifies health and records the recovery result without touching llama.cpp or volumes.
- [x] Ignore the local recovery state file in Git and document the recovery command in the update manager/dashboard.
- [x] Add source-contract regression coverage. Recovery execution remains deferred to final validation.

### December 15, 2026 — Hardware option scope and setup validation

- [x] Reconcile the llama.cpp settings scope against the actual Compose/server arguments: expose the verified CPU/CUDA mode, CPU threads, GPU layers, context size and parallel slots only.
- [x] Explicitly exclude arbitrary/unverified llama-server flags; additional options require version-specific validation before being added.
- [x] Complete the setup wizard's safe offline event-reaction preview implementation; the remaining check is execution during final validation.

### December 15, 2026 — Capability support evidence and prompt privacy

- [x] Require every built-in supported capability to have an explicit implementation module and regression-test module mapping; unknown capabilities default to unsupported.
- [x] Include support evidence in the capability manifest and dashboard cards, and add tests that every built-in manifest points to real source/test files.
- [x] Confirm prompt laboratory previews and sample messages are transient; only bounded secret-free prompt drafts and version history are stored, with explicit delete/restore controls.
- [x] Keep future integrations out of the supported catalogue until their implementation and regression coverage are registered.

### December 15, 2026 — Unified configuration overview

- [x] Add an authenticated overview endpoint summarising the active profile, saved setting count, restart-dependent settings, selected model context, per-model effective inference overrides and desired/applied hardware configuration.
- [x] Add the System-tab overview card and refresh control; track unsaved generic-editor edits and pending resets locally without sending them to the backend.
- [x] Refresh the overview after settings/profile/hardware changes and keep model/hardware values explicitly unavailable when telemetry or selection data is missing.
- [x] Add API-level regression coverage for active profile, restart dependencies, model overrides and hardware apply state. UI/browser acceptance remains deferred.

### December 15, 2026 — Settings apply timing and roadmap reconciliation

- [x] Expose per-setting apply timing and explanation in the authenticated inventory, plus apply metadata in bulk save/reset API responses.
- [x] Distinguish runtime reconnect, model reload, model-suitability-only, next inference, event, message, proactive check, memory operation, action and analytics sample.
- [x] Correct the legacy global `num_ctx` classification: it is used for model suitability/compatibility, while actual llama.cpp server context is managed by the dedicated Hardware/Inference controls; it no longer falsely reports a service restart requirement.
- [x] Reconcile roadmap entries against the existing settings inventory, validation, persistence, reset, import/export, model/hardware apply and deployment boundaries. Remaining implementation gaps are tracked separately from final validation.

### December 15, 2026 — Explicit response outcome analytics
### December 15, 2026 — Resource trend analytics

- [x] Sample system 1-minute load average and container cgroup memory at inference boundaries only when aggregate analytics are enabled.
- [x] Store daily aggregates and expose average/max memory utilisation only when a finite cgroup memory limit is actually reported; do not estimate GPU or llama-server utilisation.
- [x] Add resource trend fields to the dashboard totals, daily summaries and privacy-safe CSV export; missing telemetry is shown as unavailable.
- [x] Add regression coverage for aggregate resource calculations and unavailable-memory-limit behaviour. Test execution and live performance impact checks remain deferred.

- [x] Preserve zero-valued outcome counters in historical daily rows and calculate the period's maximum latency as a maximum rather than a sum of daily maxima.
- [x] Add runtime-level regression coverage proving an emergency-stop suppression and a failed SendMessage transport are counted separately without recording message contents.

- [x] Separate generated responses, successfully delivered messages, permission/emergency-stop/Offline-suppressed outputs and delivery failures from inference failures.
- [x] Record delivery outcomes at the actual SendMessage boundary for addressed chat, event reactions and proactive messages; count remaining chunks when a response is suppressed or abandoned.
- [x] Expose the new aggregate counters in dashboard totals, daily summaries and CSV export without recording message contents or viewer identifiers.
- [x] Backfill new counters into existing daily analytics rows without changing the existing schema or discarding historical totals.
- [x] Add regression coverage for outcome accounting and old-row compatibility. Test execution and live delivery checks remain deferred.

### December 15, 2026 — Staged backend update and rollback path

- [x] Give the backend a version-selectable image tag so a candidate can be built without retagging or stopping the running backend.
- [x] Replace the destructive full-project deployment sequence with a staged backend-only update: validate the existing Compose backend, preserve its exact image under a rollback tag, build the candidate while production remains online, and create/verify an application-data checkpoint before replacement.
- [x] Replace only the backend service with `--no-deps --no-build`; leave the llama.cpp service untouched and never run Compose down, remove containers or alter named volumes.
- [x] Wait for backend health and automatically restore the retained previous backend image if candidate startup or health validation fails. Keep the rollback image instead of deleting it.
- [x] Add source-contract regression coverage for staging, checkpointing, rollback and the no-volume/no-llama-restart boundaries. Tests and shell syntax/host acceptance remain deferred; this script was not executed.

### December 15, 2026 — Emergency-stop concurrency regression coverage

- [x] Add a deterministic threaded regression case for the shared outbound-effect lock: an already-started SendMessage request completes before stop activation can persist, then the stop blocks subsequent delivery.
- [x] Verify queued replies are drained and cannot be sent after the durable stop becomes active.
- [x] Add the deterministic concurrency regression; execution and reconnect/action-in-flight acceptance are deferred to the final validation checklist.

### December 15, 2026 — Optional capability-discovery failure isolation

- [x] Reconcile the per-endpoint exception boundary in Streamer.bot capability discovery: each optional discovery request reports its own unavailable state without aborting remaining discovery.
- [x] Add regression coverage proving a failed GetCommands request does not hide healthy GetInfo, GetEvents or GetCodeTriggers results.
- [x] Add the per-endpoint failure-isolation regression; execution is deferred to the final validation checklist.


### December 15, 2026 — Cross-setting compatibility diagnostics

- [x] Add a read-only compatibility report to the authenticated settings API and dashboard inventory.
- [x] Explain combinations that can appear contradictory or silently constrain behaviour: response-token limit versus context size, disabled recent-message context, selected reactions missing from Streamer.bot subscriptions, enabled reactions with no selected events, proactive messaging with a zero hourly limit, action execution with an empty allowlist, indefinite viewer-memory retention and Offline Test Mode outbound suppression.
- [x] Keep findings non-blocking and never auto-change the owner's configuration; add regression tests for representative combinations and event-subscription mismatch.
- [x] Add regression coverage for representative conflicts and event-subscription mismatch; execution and dashboard presentation are deferred to final validation.


### December 15, 2026 — Streamer.bot command and trigger visibility

- [x] Reconcile the existing read-only Streamer.bot `GetCommands` and `GetCodeTriggers` discovery calls and protocol validation.
- [x] Add dedicated dashboard inventories for discovered commands and code triggers, with clear unavailable/empty states and safe text rendering of the returned metadata.
- [x] Document the Number 5 runtime-reply request fields and the supported structured `pp_rng_joke` payload, including its validated measurement range.
- [x] Clarify that Streamer.bot owns command/trigger authoring and its own placeholder expansion; the dashboard does not pretend to edit external command definitions or invent a second placeholder syntax.
- [x] Complete read-only discovery and supported request-field documentation; installed-version placeholder examples and Windows command mapping are explicitly tracked as final operator validation, while external command editing remains a Streamer.bot task.


### December 15, 2026 — baseline alignment and first safety audit

- [x] Align `develop` with the newly promoted stable `main` baseline. Fast-forwarded `develop` from `6ffea078bcaad7b55a7e428bd6ee3eebea430ad8` to `42c72e85288e23a297c88921273df3973938afea`; GitHub comparison subsequently reported the branches identical. No files in `main` were changed by this operation.
- [x] Inspect the existing host-level `backup.sh` and `restore.sh` before designing dashboard backup controls. The current backup script archives both `/data` and `/models`; the restore script stops the Compose deployment and replaces the contents of both named volumes. These scripts are operator tools, not safe dashboard actions.
- [x] Confirm the backend already has read/write access to the `/data` and `/models` mounts, but no Docker socket or Docker-control integration. Dashboard backup/restore must therefore operate on explicitly supported application data and must not shell out to Compose or stop services.
- [x] Implement the first non-disruptive Backup Centre slice: authenticated inventory and on-demand application-data backup, atomic archive publication, mode-0700 backup directory/mode-0600 archive permissions, a versioned manifest with per-file SHA-256 digests verified on creation and inventory, gzip/tar readability validation, symlink exclusion, bounded file/size limits, and recursive-backup exclusion. Models are deliberately excluded. UI, API and focused regression tests added; test execution and target-browser verification remain pending.
- [x] Implement guarded restore: authenticated archive inspection verifies the schema, safe member paths and every file SHA-256; restore requires the chatbot runtime to be stopped and an explicit typed confirmation, creates a verified pre-restore checkpoint, stages and transactionally replaces application-data files with rollback on installation failure, preserves the backups folder and model volume, and never restarts services implicitly. UI and API controls added; execution and target-host acceptance remain pending.

**Current V1.1 implementation status:** stable baseline aligned. Backup Centre (including opt-in scheduled backups/retention), privacy-safe diagnostics, central permission controls, persistent global emergency stop and secret-free configuration profiles/templates are implemented on `develop`. Focused/full automated test execution and browser/target-host acceptance remain pending by operator request. No V1.1 code has been deployed to production.

---

### December 15, 2026 — Backup Centre, Diagnostics and Safety Controls implementation

- [x] Complete authenticated backup inventory, creation, integrity inspection and guarded restore UI/API on `develop`.
- [x] Restore requires a stopped chatbot runtime, validates every archive member and SHA-256 digest, creates a pre-restore checkpoint, stages replacement and rolls back on installation failure. It preserves model files, existing backups, the dashboard token, runtime log and current emergency-stop state; it never restarts services.
- [x] Add privacy-safe diagnostics API/UI with backend, llama.cpp, Streamer.bot, runtime, capability, storage and container-memory status; include generated timestamps, recent safe audit events, warnings and copyable report.
- [x] Add central permission overview and controls for chat output, event reactions, allowlisted actions, proactive messages, viewer-memory writes and stream context.
- [x] Add persistent global emergency stop with a dashboard-wide alert. Shared outbound-effect locking serializes stop activation with SendMessage/DoAction requests; queued work is invalidated/drained, in-flight inference is blocked at its send boundary, and offline local previews remain available.
- [x] Add focused backup, diagnostics, permission, emergency-stop and runtime regression tests. **No tests have been executed**, as requested; all execution/browser/target-host acceptance remains in the final validation phase.
- [x] Package new modules in the backend image definition. No image was built, no service was deployed/restarted, and no production data/model volume was accessed.

### December 15, 2026 — Model-aware hardware apply persistence

- [x] Preserve model-aware Automatic/Recommended values in persisted settings and last-applied markers; the host apply helper reads the saved recommendation instead of silently reverting to generic hardware defaults.
- [x] Validate persisted automatic values against currently detected hardware, fall back to a fresh safe recommendation when desired settings become incompatible, and treat stale applied markers as unknown.
- [x] Add regression coverage for automatic recommendation persistence across the host apply read/write path. Tests remain unexecuted by request.

### December 15, 2026 — Model-aware hardware recommendations

- [x] Extend GGUF inspection to report transformer block count alongside file size and context metadata.
- [x] Calculate conservative GPU layer-offload estimates from selected GGUF size, layer count and exposed VRAM while reserving VRAM headroom; missing metadata falls back to zero forced GPU layers.
- [x] Cap automatic context recommendations to the selected GGUF's context limit and apply the same recommendation during automatic settings validation.
- [x] Keep the estimate explicitly labelled as approximate; first-load validation is still required. Add regression coverage for context capping and missing-metadata fallback. Tests remain unexecuted by request.

### December 15, 2026 — Capability contracts and manifest architecture

- [x] Define internal Protocol contracts for inference, model management, chat platforms, event sources, memory providers and action handlers.
- [x] Add schema-validated, versioned built-in capability manifests with compatibility ranges, dependencies, declarative configuration schema and allowlisted permission scopes.
- [x] Drive dashboard capability metadata from the validated built-in manifest registry; expose type, version, compatibility, dependencies and permissions.
- [x] Reject unknown manifest fields, executable entrypoints, unknown permission scopes, malformed versions and unresolved dependencies. Manifests cannot execute code or grant permissions.
- [x] Add regression coverage for manifest validation, compatibility, dependency resolution and registry metadata. Tests remain unexecuted by request.

### December 15, 2026 — Hardware-aware diagnostics

- [x] Add detected CPU, logical cores, visible memory/container limit, GPU availability/name/VRAM, desired/applied inference allocation and restart-required state to the privacy-safe diagnostics report.
- [x] Include bounded runtime context usage, temporary stream-topic count and transcript storage size without exposing conversation content, model identifiers or GPU UUIDs.
- [x] Keep diagnostics operational if analytics or hardware settings cannot be read; those optional sections fall back to unavailable/empty values.
- [x] Add regression coverage for hardware/context reporting and privacy boundaries. Tests remain unexecuted by request.

### December 15, 2026 — Setup and recovery wizard reconciliation

- [x] Confirm the guided setup overview covers hardware/inference, model readiness, Number 5 identity, Twitch bot identity, Streamer.bot, event reactions, memory and Offline Test Mode.
- [x] Confirm preflight status, required/optional step classification, operator-facing detail and direct links to relevant dashboard sections.
- [x] Confirm the wizard reports existing-installation state, does not overwrite existing configuration, and allows incomplete setup to be revisited; only required steps block completion.
- [x] Confirm the wizard's local inference preview is isolated from Twitch and Streamer.bot actions. A dedicated automated Offline event-reaction exercise remains outstanding.
- [x] Existing setup wizard regression coverage is present; tests remain unexecuted by request.

### December 15, 2026 — Analytics reporting and export

- [x] Add selectable 7-, 14- and 30-day reporting periods and a privacy-safe CSV export generated in the browser.
- [x] Record aggregate incoming chat counts, inference requests/successes/failures, outbound chat, event/proactive messages, actions and Offline-suppressed previews; token/latency values are included only when available.
- [x] Keep analytics opt-in, aggregate-only, bounded to 30 days and deletable with exact confirmation. No chat text, prompts, viewer IDs or names are recorded.
- [x] Add regression coverage for incoming and suppressed counters. Tests remain unexecuted by request.

### December 15, 2026 — Prompt laboratory versioning

- [x] Add update-in-place for saved prompt drafts while retaining a bounded history of the previous ten versions.
- [x] Add exact typed-confirmation restore that restores a previous draft as a new version instead of rewinding or destroying history.
- [x] Expose version metadata/history in the API and Personality-tab UI, including update and restore controls.
- [x] Add regression coverage for update, restore, bounded history and secret-field rejection. Tests remain unexecuted by request.

### December 15, 2026 — Versioned capability catalogue

- [x] Expand the read-only capability catalogue to include the GGUF model manager and expose versioned manifest metadata, dependency readiness, configured/enabled state, health, control destination and explicit permission scope.
- [x] Distinguish active, disabled, not-configured, disconnected, unavailable and safety-blocked states; show the metadata in the System-tab capability cards.
- [x] Keep the catalogue descriptive only: capability metadata cannot execute shell commands or grant permissions. Safe connection checks remain read-only; permissions remain managed separately.
- [x] Add regression coverage for manifest versioning, state distinctions, permission scopes and emergency-stop blocking. Tests remain unexecuted by request.

### December 15, 2026 — Timestamped diagnostic errors

- [x] Record the timestamp of the most recent runtime error in the runtime snapshot.
- [x] Surface a bounded sanitized recent-error entry with timestamp, component, severity, error type and remediation guidance; raw exception text and private runtime logs remain excluded.
- [x] Add regression coverage for timestamp propagation and privacy. Tests remain unexecuted by request.

### December 15, 2026 — Diagnostics inference telemetry

- [x] Feed the existing opt-in, privacy-preserving aggregate analytics into the read-only diagnostics report.
- [x] Show request/success/failure counts, average and maximum inference latency, token totals and reporting coverage; flag elevated latency and repeated inference failures with operator guidance.
- [x] Keep diagnostics free of model IDs, prompts, viewer identifiers and chat content; add regression coverage. Tests remain unexecuted by request.

### December 15, 2026 — Scheduled backup automation

- [x] Add an opt-in background scheduler with 6-hour, 12-hour, daily, 2-day and weekly intervals; scheduling remains disabled by default and the first run occurs only after the configured interval.
- [x] Add configurable retention (3–60 verified archives) that prunes only validated application-data backup archives; it never touches model files, Docker volumes or unrelated files.
- [x] Add authenticated schedule read/save API, audit metadata, System-tab controls, atomic private schedule persistence and a daemon scheduler that does not stop or restart the bot.
- [x] Add focused scheduler regression coverage and backend image packaging coverage. Tests remain unexecuted by request; no build or deployment performed.

### December 15, 2026 — Configuration profiles

- [x] Add secret-free profile storage with a strict setting allowlist, schema version, atomic writes and protected file permissions.
- [x] Add create, update, duplicate, import/export, list, delete, active-profile marker, whole-profile validation, apply preview and explicit apply confirmation.
- [x] Add built-in Normal Streaming, Quiet Stream, High Energy, Offline Testing and Low Resource templates. CPU-only template remains deferred until the backend can actually be selected safely.
- [x] Add profile manager UI and backend packaging/test coverage. Tests remain unexecuted by request; no deployment performed.

### December 15, 2026 — Context-size and model-limit reconciliation

- [x] Reconcile the context-size roadmap entries against the existing implementation rather than duplicating it: the hardware UI exposes a bounded context control; `inspect_gguf_file()` reads the architecture-specific GGUF context length; the hardware dashboard displays selected-model metadata and memory warnings; and `/api/v1/hardware` rejects a saved context above a known selected-model limit.
- [x] Mark both the user-facing context-size control and strict known-model-limit enforcement complete based on source evidence. Regression execution and browser/target-host acceptance remain pending by operator request.

### December 15, 2026 — Network/access controls reconciliation

- [x] Verify the existing dashboard-token rotation flow, one-time token display, external-environment-token limitation, optional IPv4/IPv6 CIDR allowlist, current-client lockout prevention, and explicit host-firewall boundary.
- [x] Reconcile the corresponding roadmap entries as implemented. Full authentication-mode editing, endpoint injection/configuration and a complete secret-management audit remain outstanding; no claim that all networking/security work is complete.

### December 15, 2026 — Per-model inference settings completion

- [x] Reconcile the existing model-parameter storage, authenticated API, model-manager UI, import/export/profile support and context-bound validation against the roadmap.
- [x] Ensure the active model's overrides are consistently applied to addressed chat inference, proactive generation, offline OBS scene-reaction previews and the local prompt preview; invalid stored overrides fall back to global settings with a safe log message.
- [x] Add regression coverage proving selected-model overrides merge over global defaults and do not leak to another model. Test execution remains deferred until the final validation phase.

### December 15, 2026 — Inference performance diagnostics reconciliation

- [x] Verify that the analytics collector records llama.cpp prompt/generation throughput when `timings` are returned, token counts when usage is returned, and request latency/success/failure aggregates.
- [x] Verify that diagnostics surfaces those aggregates alongside bounded runtime context use and detected hardware/container/disk resource information, with unavailable measurements left unset rather than fabricated.
- [x] Mark the performance/diagnostics checklist complete based on existing implementation. Analytics resource-trend graphs remain a separate outstanding item.

### December 15, 2026 — Hardware optimisation wiring correction

- [x] Reconcile the existing hardware optimisation implementation: selected-GGUF metadata (including block count, file size and context limit) feeds the explainable VRAM/context recommendation; Automatic mode consumes the recommendation, Manual mode preserves owner values, and the dashboard displays detected/recommended/desired/applied values and resource warnings.
- [x] Fix the missing `recommend_for_selected_model` import in `webapp.py`, which otherwise caused the selected-model hardware dashboard/validation path to raise `NameError`. No build, test, deployment or runtime restart performed.

### December 15, 2026 — Capability state and manifest validation reconciliation

- [x] Verify capability states explicitly distinguish unsupported, unhealthy, not-configured, disabled, policy-blocked, disconnected, unavailable and active conditions.
- [x] Verify built-in capability manifests are schema-validated at registry construction, including version/type/dependency/compatibility/permission constraints; unknown permissions and executable manifest fields are rejected.
- [x] Reconcile the corresponding roadmap checklist entries. Failure isolation between optional integrations remains separate development work; regression execution and acceptance remain deferred.

### December 15, 2026 — Settings inventory surface reconciliation

- [x] Verify `SETTINGS_INVENTORY.md`, the authenticated generated settings inventory, and the dashboard's settings search/advanced inventory UI. The generated list is sourced from `SAFE_SETTINGS` and includes defaults, descriptions, types, enum options, bounds, read-only status, dedicated tab and restart metadata.
- [x] Confirm secrets and host/container infrastructure are excluded from generic editable settings; event subscriptions and action allowlists remain controlled by purpose-built validated UI.
- [x] Complete the repository-wide audit of environment variables, startup options and setup prerequisites in `SETTINGS_INVENTORY.md`, including Compose/Docker inputs, host startup/apply scripts, secrets, derived values and infrastructure boundaries.

### December 15, 2026 — Repository-wide settings and startup-input audit

- [x] Reconcile the persisted `SAFE_SETTINGS` surface, dedicated dashboard controls, `.env.example`, Docker Compose environment, Dockerfile defaults, host startup/apply scripts and documented setup prerequisites.
- [x] Expand `SETTINGS_INVENTORY.md` with a classified environment/startup/prerequisite matrix covering secrets, derived hardware/build metadata, model fallback values, inference startup inputs, Streamer.bot routing, web binding/auth policy, storage mounts, internal service routing, logging and host infrastructure.
- [x] Confirm that only supported application settings belong in the dashboard editor; secrets, deployment topology, host GPU binding, mount paths and host prerequisites remain outside it. No arbitrary Compose or host-shell control is exposed.
- [x] Add explicit operator-facing apply timing to the generated settings inventory and save/reset API responses; the dashboard distinguishes next inference/event/message/memory/action, model suitability/reload and chatbot runtime restart.
- [x] V1.1 exposes the verified llama.cpp controls already used by the deployment (CPU/CUDA mode, CPU threads, GPU layers, context size and parallel slots); no unverified raw CLI flags are exposed. Additional options require version-specific evidence and are intentionally out of scope.

## Product goal

Make the dashboard the primary, understandable control surface for Number 5. Every application setting and supported setup choice should be discoverable in the UI, documented in plain language, validated, persisted, and clearly indicate whether it takes effect immediately or requires a controlled service restart.

The UI must distinguish application configuration from host/container infrastructure. Do not expose unsafe controls or imply that a dashboard can install host drivers, change operating-system configuration, or safely rewrite arbitrary Docker settings.

## V1.1 — Configuration experience

### 1. System and hardware

- [x] Add a System/Hardware configuration area covering the supported inference hardware options.
- [x] Expose CPU/GPU/backend selection where supported by the installed llama.cpp build and host hardware, with CUDA disabled when no configured GPU is detected.
- [x] Expose GPU offload/layer count with detected GPU availability, bounded layer validation and CPU-mode zero-offload enforcement.
- [x] Expose CPU thread count with a container-aware detected default and bounded validation.
- [x] Expose context size with selected-GGUF context-limit validation and available-memory-aware warnings.
- [x] Show detected CPU, GPU, visible/container memory and VRAM where exposed; report desired/applied inference backend and allocation separately.
- [x] Show inference performance/diagnostics when reported: prompt/generation throughput and token usage from llama.cpp timing/usage fields, aggregate latency and failures, bounded context usage, and CPU/GPU/container/disk resource indicators. Unreported token/timing fields remain explicitly unavailable rather than estimated.
- [x] Expose the verified llama.cpp server controls used by this build: CPU/CUDA mode, CPU threads, GPU layers, context size and parallel slots, with defaults, validation, compatibility checks and explicit apply requirements. Raw/unverified flags are intentionally not exposed.
- [x] Clearly identify hardware settings that require llama.cpp restart and provide the controlled llama-only apply helper; the dashboard never restarts the backend or unrelated services.
- [x] Never delete or recreate model/data volumes as part of applying hardware settings.

### 2. Model management

- [x] Provide UI selection and switching for installed GGUF models.
- [x] Provide model discovery/inspection, download progress, cancellation/resume, integrity validation and confirmed safe removal controls.
- [x] Expose quantization/model metadata and explain suitability, memory and performance trade-offs.
- [x] Display each selected GGUF's known context limit, warn when desired settings exceed it, and reject saving hardware settings whose context exceeds the selected model limit.
- [x] Expose model-specific supported parameters separately from global inference settings, with blank fields inheriting global values, per-GGUF persistence, strict range/type validation, and context limits bounded by both GGUF metadata and the configured llama.cpp server context.
- [x] Show model loading, readiness, failure and recovery status.
- [x] Make model selection persistent and provide clear recovery guidance if the selected file is missing or invalid.
- [x] Protect the active model and persistent model directory; removal requires exact path confirmation and cannot remove the active model or a directory.

### 3. Character definition and identity

- [x] Add a dedicated Character/Identity editor for the model-independent Number 5 character definition.
- [x] Expose character name and short description.
- [x] Expose full character description, background and backstory.
- [x] Expose voice, speech style, vocabulary and tone guidance.
- [x] Expose optional catchphrases and phrases/behaviours to avoid, with prompt safeguards against repetitive use.
- [x] Expose likes, dislikes, interests and conversational preferences.
- [x] Expose explicit behavioural boundaries: what Number 5 should and should not do.
- [x] Support original example conversations/few-shot examples through a manageable UI.
- [x] Preserve the permanent core identity and safety boundaries as protected/system-owned instructions; owner customisation remains subordinate.
- [x] Preview the effective character definition and sample response using the configured local model before applying.
- [x] Version character edits and provide restore-defaults/restore-previous-version controls.

### 4. Twitch and Streamer.bot setup

- [x] Audit every Twitch and Streamer.bot setup value and expose all safe, application-owned settings in the dashboard; deployment-only secrets and host routing are classified in `SETTINGS_INVENTORY.md`.
- [x] Expose the Twitch bot login identity and Streamer.bot connection status. Twitch/Streamer.bot authentication material remains managed by Streamer.bot or the private deployment environment and is never returned to the browser.
- [x] Expose Streamer.bot WebSocket connection configuration and connection diagnostics.
- [x] Expose chat output platform selection and explain the effects.
- [x] Expose event subscriptions and per-event Number 5 responds choices, preserving their independent meanings.
- [x] Provide read-only command/trigger discovery, document the supported Number 5 request fields and direct the operator to Streamer.bot for command authoring and placeholder expansion; the dashboard does not claim to edit external definitions.
- [x] Expose guarded action allowlists, central permission controls and safety defaults.
- [x] Expose Offline Test Mode and explain exactly which outbound messages/actions are suppressed.
- [x] Provide read-only connection checks and local preview controls that do not send unintended public chat or execute real actions.
- [x] Keep secrets outside browser responses, validate settings, default action execution off, and require explicit allowlisting and typed confirmation.

### 5. Memory and viewer intelligence

- [x] Audit memory-related configuration and expose supported settings in the dashboard.
- [x] Expose temporary stream memory and persistent per-viewer/long-term memory enablement and behaviour.
- [x] Expose memory retention/inactivity periods and explain expiry behaviour.
- [x] Expose per-viewer history limits and bounded digest/storage settings.
- [x] Expose owner-managed digest refresh, pin/remove and retention/expiry behaviour.
- [x] Expose recall behaviour and a per-viewer timeline/context preview with understandable explanations.
- [x] Expose owner-curated facts, preferences, relationship context and character-continuity controls.
- [x] Provide per-viewer inspect/edit/delete controls and explain numeric-ID identity isolation.
- [x] Provide privacy controls, deletion/retention explanations and safe defaults.
- [x] Explain which memory settings affect existing stored data and require confirmation before destructive deletion/reset operations.

### 6. AI behaviour and response generation

- [x] Audit inference and response-generation settings and expose supported controls in the UI.
- [x] Expose temperature, Top P, Top K and repetition penalty with ranges, defaults and tooltips.
- [x] Expose inference timeout and explain the impact of longer requests.
- [x] Expose maximum response length/token limits.
- [x] Expose context-history sizing and explain its interaction with model context size.
- [x] Provide a safe prompt laboratory and owner-guidance editor while protecting system identity and safety instructions.
- [x] Expose event-reaction behaviour, master enablement, cooldowns and hourly limits.
- [x] Expose supported proactive behaviour only where implemented, disabled by default and with rate limits.
- [x] Show the effective prompt in an owner-only local preview without secrets or private viewer data.
- [x] Add authenticated, read-only cross-setting compatibility diagnostics with explanations for output/context limits, missing event subscriptions/selections, zero proactive limits, empty action allowlists, viewer-memory expiry and Offline Test Mode suppression. Warnings are informational and do not silently rewrite or block valid settings; regression coverage added, execution deferred.

### 7. Networking, access and security

- [x] Audit application-owned networking/security settings and expose safe supported options: dashboard access policy, token rotation, application CIDR allowlist and the validated Streamer.bot WebSocket endpoint; deployment-only bindings remain documented in `SETTINGS_INVENTORY.md`.
- [x] Show the active dashboard authentication mode (LAN or token) and explain that changing `WEB_AUTH_MODE` is a private deployment-environment operation, not a dashboard setting.
- [x] Provide secure dashboard-token rotation where supported; the new token is shown once in the authenticated session, the previous token is invalidated, and environment-managed tokens require an external secret update. Separate create/revoke controls are not applicable to the current single-token model.
- [x] Explain allowed network access and provide clear LAN-only/public-access warnings, including the distinction between the application CIDR allowlist and the host firewall.
- [x] Expose diagnostics for the supported fixed internal llama.cpp endpoint and configurable Streamer.bot WebSocket endpoint without allowing arbitrary unsafe endpoint injection.
- [x] Expose connection and security diagnostics useful for troubleshooting through the diagnostics overview and network/access status controls.
- [x] Provide guidance for host firewall/router rules without claiming the dashboard can change host firewall or router configuration.
- [x] Store dashboard tokens with private file permissions, never return stored token values, redact sensitive data from diagnostics/logs and exclude secrets from configuration exports.

## Cross-cutting requirements

### Settings inventory and completeness

- [x] Audit every persisted application setting, environment variable, Compose/Docker input, host startup/apply option and documented setup prerequisite; reconcile the complete classification in `SETTINGS_INVENTORY.md`.
- [x] Classify each item as UI-editable application setting, advanced/dedicated UI control, secret, derived/read-only status, deployment-managed value or host/container infrastructure; document why deployment inputs are intentionally not editable in the dashboard.
- [x] Add `SETTINGS_INVENTORY.md` and a generated authenticated inventory endpoint; its maintenance rule requires classification, UI mapping, validation, regression coverage and roadmap updates for every new setting.
- [x] Ensure every supported persisted application setting in `SAFE_SETTINGS` appears in the generated dashboard inventory, with dedicated controls remaining authoritative for structured/event/security settings.
- [x] Keep obsolete/unsupported/secret/host-infrastructure values out of the editable allowlist; structured event/action fields remain read-only in the generic editor and use their dedicated validated controls.

### Consistent setting behaviour

- [x] Give every editable setting a clear name, plain-language description, effective default, validation rules and sensible numeric/string bounds in the generated inventory.
- [x] Persist settings atomically and validate them at the API boundary and when persisted configuration is loaded into the runtime.
- [x] Indicate apply timing for every setting: next inference/event/message/memory/action, model suitability/reload or chatbot runtime restart.
- [x] Provide explicit Save/Apply behaviour with clear success/failure feedback; no service is restarted automatically by a settings save.
- [x] Provide per-setting reset-to-runtime-default controls in the complete inventory, with structured/read-only settings routed to their dedicated controls.
- [x] Preserve unrelated settings when one setting is changed or reset; strict reads refuse to overwrite corrupt persisted JSON.
- [x] Show effective values where they differ from global settings, including per-model inference overrides, selected-model context limits and desired-versus-applied hardware configuration; unavailable values remain explicitly unknown.
- [x] Provide safe configuration export/import with schema versioning, validation, secret redaction, pre-import backup and migration handling.
- [x] Keep configuration changes backward-compatible through additive data migrations and compatibility handling for existing persisted settings and deployment `.env` values.
- [x] Do not require the operator to hand-edit JSON for normal configuration; structured event/action settings use dedicated controls.

### UI organisation and usability

- [x] Organise configuration into clear tabs/sections for System/Hardware, Models, Character, Personality/AI, Twitch/Streamer.bot, Memory, Network/Security and Diagnostics.
- [x] Use collapsible advanced inventory sections so common controls remain approachable.
- [x] Add search/filter across the complete settings inventory; filtered results contain the corresponding editable control or a direct link to its dedicated tab.
- [x] Add contextual descriptions, compatibility warnings, safety explanations and links to dedicated controls for structured settings.
- [x] Implement responsive layouts and keyboard-labelled controls across the dashboard; desktop/mobile browser acceptance remains in the final validation checklist.
- [x] Clearly distinguish editable controls from detected/read-only status and disable generic editing for structured/external settings.
- [x] Add a unified configuration overview showing the active named profile/custom configuration, unsaved generic-editor changes, restart-dependent settings, selected-model effective overrides and desired/applied hardware state.

### Safe application and infrastructure boundaries

- [x] Apply inference settings using the narrowest affected component: the host helper recreates only llama.cpp and leaves the backend untouched; ordinary saves never restart services automatically.
- [x] Provide a staged inference apply/rollback mechanism that restores the last known-good llama.cpp settings when candidate startup or health validation fails.
- [x] Validate the selected model, GGUF signature, context limit and candidate hardware settings before applying; retain and restore the last known-good applied settings on failure.
- [x] Never remove Docker volumes, model files, viewer data or backups during ordinary settings changes.
- [x] Keep Docker Compose topology, volume mounts, container privileges, host drivers, OS packages, firewall/router configuration and other host-level infrastructure outside ordinary application settings.
- [x] Where an infrastructure value has a safe application-level equivalent, expose only the supported hardware/model abstraction and explain its limits.
- [x] Never imply that selecting a GPU in the UI installs drivers or changes host hardware support.

## V1.1 — Operator experience, reliability and extensibility

The following capabilities extend the configuration work above. Their checklist state reflects implementation in `develop`; test and operator acceptance remain separate. Priority labels guide sequencing; they do not imply that lower-priority work is optional.

### 8. Configuration profiles and presets — High

- [x] Create named configuration profiles and built-in templates for Normal Streaming, Quiet Stream, High Energy, Offline Testing, Low Resource and CPU-only Fallback.
- [x] Allow profiles to bundle supported model selection, character/personality settings, inference parameters, event reactions, cooldowns, output permissions, memory behaviour, hardware settings, character profile and per-model overrides.
- [x] Support creating, duplicating, renaming, editing, secret-free JSON export/import and deleting profiles with clear confirmation.
- [x] Keep Twitch/Streamer.bot credentials and other secrets separate from profiles; profile schema uses a strict allowlist and rejects secret/unsupported fields.
- [x] Show changed-setting and restart-required summaries before applying a profile; no service is restarted automatically.
- [x] Validate every profile field through the shared settings validator before applying; settings are atomically persisted and the previous settings file is retained if active-profile bookkeeping fails.
- [x] Provide a Normal Streaming built-in template and show the active saved profile in the profile selector.

### 9. Hardware detection and automatic optimisation — High

- [x] Detect and display available CPU, GPU, RAM and VRAM information where the host/container exposes it reliably.
- [x] Offer an explainable recommendation for backend, CPU threads, GPU offload and context size using detected hardware plus selected GGUF size, layer count and context limit.
- [x] Provide distinct Automatic/Recommended and Manual modes; manual choices are preserved and never silently overwritten.
- [x] Explain the approximate GPU offload/VRAM trade-off and context-size/resource trade-off alongside the recommendation.
- [x] Warn about high offload with limited VRAM, large contexts and container memory pressure before settings are applied.
- [x] Provide conservative no-forced-GPU fallback and an explicit CPU-only inference mode where supported.
- [x] Show detected values, recommended values, desired/applied values and the reason for model/hardware limits separately.
- [x] Never install drivers, change host operating-system settings or modify physical hardware; the dashboard only changes application-owned inference configuration.

### 10. Backup and restore centre — Critical

- [x] Provide a dashboard view of available backups, timestamps, sizes, included data and integrity status, with per-backup inspection.
- [x] Support on-demand backups of persisted application configuration/personality guidance and supported viewer-memory/continuity data. Profiles will join the backup inventory when the profile feature is implemented.
- [x] Support optional scheduled backups with configurable frequency (6 hours to 7 days) and bounded retention (3–60 verified archives); disabled by default, first run after the selected interval. Scheduler and retention regression tests added; execution pending.
- [x] Provide restore-point selection and a pre-restore inspection/confirmation summary of archived files.
- [x] Validate backup format/schema, safe paths and every file digest before restore; provide a read-only inspection step.
- [x] Create and verify a safety backup of current state before any restore operation.
- [x] Stage restore contents and preserve the previous application-data tree for rollback if installation fails; expose the safety-checkpoint filename for recovery.
- [x] Exclude the dashboard bearer-token file and runtime log from backups and preserve the currently installed token/emergency-stop state during restore; runtime/host secrets remain outside the application-data archive.
- [x] Exclude model binaries by default; model volume and active model files are never modified by application-data restore.
- [x] Never delete Docker volumes, model directories or unrelated backups as part of backup/restore.

### 11. Integration and capability manager — High

- [x] Add a read-only capability overview covering local inference/model management, Twitch chat output, Streamer.bot, OBS-related event handling, viewer memory, stream memory, proactive messages and safety controls.
- [x] Show each capability's availability, enabled/disabled state, connection/health state, required dependencies and permission scope; last-successful-operation is represented as unavailable until a subsystem exposes trustworthy evidence.
- [x] Distinguish unavailable, unsupported, not configured, disconnected, disabled, policy-blocked and unhealthy states instead of presenting them as the same error.
- [x] Explain which dashboard features depend on each capability and link to the relevant setup/diagnostic section.
- [x] Provide safe permission controls through Central Permissions and read-only connection checks; no test sends public messages or executes actions.
- [x] Make permission scopes explicit and least-privilege by default; action execution remains disabled until explicitly enabled with a strict allowlist and per-action confirmation.
- [x] Gate the Supported state on an explicit implementation-module and regression-test evidence mapping; unknown/future capability IDs are unsupported until both are registered.
- [x] Keep the catalogue metadata-only; it cannot load arbitrary third-party code, execute shell commands or grant permissions.

### 12. Diagnostics and troubleshooting centre — Critical

- [x] Provide a consolidated read-only health view for the backend, llama.cpp/model readiness, Streamer.bot reachability/capabilities and chatbot runtime.
- [x] Show connection/reachability, authenticated runtime connection and capability-discovery state, plus model readiness; detailed inference-failure history remains a follow-up.
- [x] Surface the most recent runtime error with its actual recorded timestamp, affected component, severity, sanitized error type and operator-focused remediation guidance. Raw exception text remains withheld; tests added, execution pending.
- [x] Include resource and inference bottleneck indicators when reliable measurements are available: load, disk/container memory, aggregate latency, request failures and token reporting coverage. Metrics remain opt-in and privacy-safe; tests added, execution pending.
- [x] Provide a safe diagnostic report in the dashboard with a copy-to-clipboard action.
- [x] Redact credentials, tokens, authorization headers, viewer identifiers, chat text, model IDs and raw exception text from diagnostic output.
- [x] Timestamp each generated diagnostic snapshot and separate current component state from recent audit events.
- [x] Include an authenticated, read-only self-check of supported service readiness and connectivity; it does not send chat, execute actions or interrupt the runtime.
- [x] Keep diagnostics read-only; no repair action is exposed in the diagnostics centre.

### 13. Prompt laboratory and response preview — High

- [x] Provide a sandbox for drafting character instructions and supported personality/inference settings without immediately changing the live bot.
- [x] Preview the effective prompt with protected system identity/safety instructions; previews exclude secrets and private viewer data.
- [x] Run test prompts against the selected local model and show generated responses without posting to Twitch or triggering real actions.
- [x] Support sequential comparison of two candidate prompts using the same sample input and shared generation settings.
- [x] Show the effective generation settings alongside each result so comparisons are reproducible.
- [x] Save named drafts and explicitly copy a candidate into Personality settings; a separate Save personality action is required to persist it live.
- [x] Support draft deletion/discard, bounded ten-version history, and exact-confirmation restore as a new version.
- [x] Keep prompt previews transient and never persist sample messages or generated transcripts; only secret-free named prompt drafts are stored locally, bounded to 100 drafts and 10 versions each, with explicit deletion and restore controls.

### 14. Central permissions, action controls and emergency stop — Critical

- [x] Provide one central view of chat output, event reactions, allowlisted Streamer.bot actions, proactive messages, viewer-memory writes, stream context, Offline Test Mode and emergency-stop state.
- [x] Show the scope/effect of each central permission; action execution remains disabled by default and restricted to explicit allowlist entries.
- [x] Provide a persistent global emergency stop with a dashboard-wide warning banner; it blocks outbound chat and external Streamer.bot actions.
- [x] Keep emergency stop distinct from Offline Test Mode; Offline mode may still produce local previews, while emergency stop overrides every outbound permission.
- [x] Persist emergency-stop state in its own protected application-data file, independent of runtime reconnects and ordinary settings changes.
- [x] Show active state in the System controls and persistent dashboard-wide alert; blocked operations are logged without exposing message content.
- [x] Keep diagnostics and Offline local preview generation available while outbound effects are blocked.
- [x] Add deterministic regression coverage for in-flight SendMessage serialization, queued-message draining and stop persistence; execution plus reconnect/action-in-flight acceptance remain final validation gates.
- [x] Require exact typed confirmation to clear emergency stop; Streamer.bot actions retain per-action typed confirmation and allowlist checks.

### 15. Application update and migration manager — High

- [x] Display the installed application version, branch, commit and current/pending data-schema migration status in the dashboard; report that remote release checks are not configured rather than implying an update check occurred.
- [x] Maintain `CHANGELOG.md` with release and compatibility notes; the host deployment script displays the versioned notes from fetched `origin/main` before building/replacing the backend, while the dashboard shows notes for the installed build.
- [x] Provide an explicit pre-update checkpoint action that creates and verifies a safety backup before data migrations or operator-managed updates.
- [x] Validate the existing Compose backend identity and deployment prerequisites before replacement; stage a uniquely tagged candidate image and identify the affected component (backend only).
- [x] Support a controlled, operator-initiated host-side update path that does not depend on GitHub Actions or expose the Docker socket to the dashboard.
- [x] Keep model files, viewer data, configuration and backups intact during application updates; deployment replaces only the backend container and never removes or recreates volumes.
- [x] Retain the previous backend image under a rollback tag and automatically restore it if the candidate fails to start or become healthy. A manual recovery walkthrough and compatible data-schema rollback policy remain final validation gates.
- [x] Persist a private, atomic host-side deployment state before replacing the backend; refuse another update while state is incomplete and provide `./docker-deploy.sh --recover` to restore the retained previous image and verify health.
- [x] Never silently update production: the deployment script runs only when explicitly invoked by the operator and replaces only the backend service.

### 16. Usage and performance analytics — Medium

- [x] Provide aggregate counts for incoming/outgoing chat, event/proactive messages, inference latency, token usage when reported, actions, Offline-suppressed previews and inference failures.
- [x] Show daily trends over selectable 7-, 14- and 30-day ranges; report token and latency limitations where the model does not expose usage data.
- [x] Include available system-load and container-memory trends sampled at inference boundaries; GPU and llama-server per-process utilisation remain explicitly unavailable when the backend cannot access trustworthy telemetry.
- [x] Distinguish generated responses, Offline/permission/emergency-stop suppressed messages, inference failures, delivery failures and successfully delivered messages; preserve older daily analytics rows when the new counters are introduced.
- [x] Make collection optional through a dashboard toggle and explain that only aggregate counters/tokens/latency are stored.
- [x] Store no viewer identifiers, names, chat text, prompts or model responses; analytics are aggregate-only.
- [x] Enforce 30-day rolling retention, provide exact-confirmation deletion and export aggregate CSV without private conversation data.
- [x] Keep resource sampling low-cost and inference-boundary-only, with analytics optional and disabled by default; benchmark impact remains a final validation gate.

### 17. First-time setup and recovery wizard — High

- [x] Provide a guided first-run setup for hardware/inference, model selection, character identity, Twitch, Streamer.bot, event reactions and memory.
- [x] Include preflight checks for required services, model readiness, connection state and detected hardware where exposed by the host.
- [x] Validate required setup readiness and explain each step's state with direct links to relevant dashboard sections.
- [x] Include a safe local inference test and synthetic Offline OBS scene-change reaction preview before enabling live outbound behaviour; the preview forces offline settings and never dispatches Streamer.bot messages/actions or mutates viewer/stream state.
- [x] Summarise existing/new installation state, completion status and unresolved required-step warnings before allowing completion.
- [x] Keep optional steps non-blocking, permit manual configuration through linked dashboard sections and allow the live preflight checklist to be revisited.
- [x] Detect existing installations and offer a non-destructive setup/recovery overview without overwriting existing settings or data.
- [x] Never require a live Twitch message or real external action to complete the wizard; local inference preview is isolated. Dedicated Offline event-reaction simulation remains a follow-up.

### 18. Modular capability architecture — Architectural priority

- [x] Define internal Protocol interfaces for inference backends, model management, chat platforms, event sources, memory providers and action handlers.
- [x] Drive capability-card metadata from a validated built-in manifest registry; live runtime state remains derived from the connected subsystems.
- [x] Define versioned capability manifests describing app compatibility ranges, dependencies, declarative configuration schema and required permissions.
- [x] Validate built-in manifests, compatibility metadata, dependency IDs and permission scopes before registering/exposing a capability; reject executable/unknown manifest fields.
- [x] Isolate each optional Streamer.bot capability-discovery request; one failed endpoint is recorded as unavailable while independent event, action, command and trigger discovery continues. Added a regression test for a failed command endpoint alongside healthy discovery results; execution deferred to final validation.
- [x] Make capability status, manifest version, compatibility range, dependency list, permission scope and declarative config schema discoverable through the capability API/dashboard.
- [x] Establish extension boundaries that reject executable manifest fields and unknown permissions; manifests cannot invoke host shell commands, access arbitrary filesystem paths or grant privileges.
- [x] Keep future Discord and additional platform integrations out of the supported built-in manifest until their own implementation and regression-test evidence is registered; architectural extensibility alone does not mark them supported.

## Priority and delivery order

The recommended delivery order is:

1. **Critical foundation:** backup/restore, diagnostics/troubleshooting, central permissions and emergency stop.
2. **High-value operator controls:** configuration profiles, hardware detection/optimisation, capability manager and first-time setup wizard.
3. **Configuration quality:** prompt laboratory and update/migration manager.
4. **Longer-term visibility and extensibility:** privacy-preserving analytics and modular capability architecture.

Dependencies should be respected: establish reliable settings/schema and backup/restore foundations before profile import/export or automated migrations; establish permission boundaries before adding more external capabilities; build diagnostics alongside each subsystem rather than postponing all diagnostics to the end.

## Code review findings — December 15, 2026

A source-level review of the V1.1 delta against `main` identified three implementation defects. All three code fixes and regression tests are now committed on `develop`; execution and operator acceptance remain in the final validation phase.

- [x] **Backup inspection and restore filename validation:** corrected the raw regex in both `inspect_backup()` and `restore_backup()` to match the generated `.tar.gz` suffix. Added a regression test that creates, inspects and restores a generated archive.
- [x] **Preserve network allowlist during restore:** added `allowed-networks.json` to the restore-preservation boundary so the active CIDR allowlist is neither replaced by archive content nor moved into cleanup staging. Added a regression test proving the current allowlist survives restore unchanged.
- [x] **Persist the applied parallel-slot value:** both successful apply and rollback paths now pass `sys.argv[6]` into `mark_hardware_applied()`. Added a hardware-settings round-trip test for parallel=3 and a static script contract test covering both marker paths.

**Validation status:** Regression tests have been authored but deliberately not executed. No build, deployment, production restart or merge to `main` was performed. No GitHub Actions were used.

---

## Follow-up code review — December 15, 2026

A second targeted pass over authentication and deployment code found and fixed an additional dashboard-token persistence defect.

- [x] **Dashboard token rotation newline:** corrected `rotate_dashboard_token()` to write a real newline, matching the first-run token writer. Previously the literal backslash-n was persisted, so the newly rotated token worked only until backend restart. Added regression coverage that rotates, reloads the token as a fresh process would, and checks private file permissions.
- [x] No tests executed; this regression remains in the final validation run.

## Configuration import apply-timing correction — December 15, 2026

- [x] Align configuration-import preview/apply metadata with the settings inventory: changing the selected model is flagged as requiring a model reload, not a runtime restart; changing the bot login or Streamer.bot subscriptions is runtime-restart dependent; the legacy `num_ctx` suitability target is not a restart trigger.
- [x] Add regression coverage for model reload, bot-login restart and non-restarting legacy context changes.
- [x] No tests executed; execution remains in final validation.

## Additional storage and configuration review — December 15, 2026

- [x] Corrected the Prompt Lab draft-count filename matcher. Its doubled raw-string escape previously caused valid draft files to be ignored, allowing the configured 100-draft limit to be bypassed.
- [x] Added regression coverage proving 100 existing draft files block creation of another draft.
- [x] Corrected configuration-import apply metadata: model reload is distinguished from runtime restart, bot login/subscription changes are restart-dependent, and legacy `num_ctx` is not.
- [x] Added regression coverage for all three import timing cases. Test execution remains deferred to final validation.

## Configuration profile apply-timing correction — December 15, 2026

- [x] Align saved-profile preview metadata with the settings inventory: a changed selected model requires a model reload, not a chatbot/llama runtime restart; the legacy `num_ctx` suitability target is not a restart trigger; Streamer.bot subscription changes remain restart-dependent.
- [x] Add regression coverage for model-only and legacy-context-only profile changes.
- [x] Test execution remains deferred to final validation.

## Host startup script correction — December 15, 2026

- [x] Fix `docker-up.sh` applied-hardware persistence to pass all six arguments, including `LLAMA_PARALLEL`, matching the Python marker writer.
- [x] Remove a duplicated legacy script tail after the completed startup flow. The stale tail contained malformed shell text and duplicated model discovery/startup logic.
- [x] Add static regression coverage for all six persisted hardware values and absence of the duplicated tail.
- [x] Tests and shell execution remain deferred to final validation.

## Configuration profile model-override completeness — December 15, 2026

- [x] Make profile apply restore the complete model-override map, including an intentionally empty map that clears previous overrides; preview reports the same effective change.
- [x] Make profile update/save refresh the stored model-override snapshot along with settings, hardware and character profile.
- [x] Add an API regression test proving an empty imported profile clears previously saved model overrides. Test execution remains deferred.

## Configuration profile hardware recommendation consistency — December 15, 2026

- [x] Make profile apply use the same selected-model-aware hardware validator as profile preview. Previously apply used generic hardware recommendations for Automatic mode, which could discard the profile's model-aware context/GPU-layer recommendation and disagree with the preview.
- [x] Add static regression coverage ensuring preview/apply use the same validator.
- [x] Test execution remains deferred to final validation.

## Character-driven event reaction correction — December 15, 2026

- [x] Remove canned category-wide event responses. Every explicitly enabled event now receives a model-generated reaction grounded in its source, exact event type and bounded allowlisted event details.
- [x] Use the configured Number 5 character/personality prompt and current model-specific inference settings for event reactions in both live and Offline test modes.
- [x] Prompt for original, natural chat phrasing; prohibit robotic status announcements, stock phrases and invented observations. Ad-break reactions must not celebrate or praise advertisements; the model may skip an event when it has nothing useful to add.
- [x] Classify ad-break/commercial events as stream events and unknown event types as `other`, never silently as community events.
- [x] Add regression coverage for ad-break classification, unknown event classification, event-data allowlisting, live model-generated reactions and event-specific prompt context. Execution remains deferred to final validation.

## V1.1 validation and acceptance

- [ ] Execute the emergency-stop concurrency regression, then verify reconnect, queued-message and action-in-flight behaviour with the stop enabled.
- [ ] Execute the optional Streamer.bot capability-discovery failure-isolation regression.
- [ ] Execute cross-setting compatibility diagnostic tests and verify the dashboard warning presentation.
- [ ] Verify placeholder examples and Windows command mapping against the actual installed Streamer.bot version.
- [ ] Run the synthetic setup OBS scene-change preview and confirm no public output, Streamer.bot action, viewer-history write or live stream-state change occurs.
- [ ] Benchmark analytics enabled versus disabled and confirm inference latency/throughput is not materially degraded.
- [ ] Exercise the host deployment recovery command on a disposable test installation, including interrupted candidate startup and previous-image health restoration.
- [ ] Verify the deployment preflight prints candidate release/compatibility notes from fetched `origin/main` and refuses a missing changelog.
- [ ] Validate backup creation, archive integrity, restore checkpointing and preservation of model files/backups.
- [ ] Validate the additive data-migration and rollback policy using a representative copy of an existing installation.
- [x] Add targeted unit/API regression coverage for new settings, validation boundaries, persistence, migrations and reset behaviour; execution is deferred to final validation.
- [x] Add static dashboard UI contract tests for control visibility, accessibility hooks, help/apply feedback, setup preview, security status, capability evidence, update notes and responsive breakpoints; real browser interaction remains final validation.
- [ ] Test configuration export/import, secret redaction and backward compatibility using representative existing configurations.
- [ ] Test CPU inference mode (zero GPU layers) on the supported NVIDIA-container host; this release still requires the configured NVIDIA container runtime even when llama.cpp offloads zero layers.
- [ ] Test GPU selection/offload on supported hardware, including unavailable GPU, invalid layer count and fallback behaviour.
- [ ] Verify llama.cpp-only setting changes do not unnecessarily restart the backend or interrupt unrelated services.
- [ ] Test model switching, download cancellation/resume, integrity failures and missing/invalid model recovery without deleting persistent volumes.
- [ ] Test character-description editing, prompt preview, persistence, rollback and protection of core identity/safety instructions.
- [ ] Test Twitch/Streamer.bot credentials, connection settings, event selections, command configuration and action safety.
- [ ] Test memory retention, per-viewer isolation, owner deletion and privacy controls after configuration changes.
- [ ] Test AI parameter validation, model-specific limits and effective-value diagnostics.
- [ ] Test authentication/token rotation, LAN access boundaries and secret handling.
- [ ] Perform one consolidated desktop, tablet and mobile browser-acceptance pass across all dashboard workspaces and controls. Include primary/secondary navigation, active states, keyboard and screen-reader operation, panel switching, refresh persistence, stale/cross-tab session recovery, search routing, model download/management, viewer-memory workflows and System controls.
- [ ] Complete a documented end-to-end setup using the dashboard on a clean test installation, without manually editing application configuration files.
- [ ] Complete an upgrade test from the existing installation, preserving current settings, data, models and working deployment.
- [ ] Execute the static UI contract module and full isolated test suite; report exact discovered/passed/failed/skipped counts.
- [ ] Perform staged deployment and rollback validation without risking the running production bot.

## Explicitly out of scope for ordinary dashboard configuration

These remain host/operator responsibilities unless a future, separately secured infrastructure-management feature is designed and approved:

- Installing/updating GPU drivers, kernel modules or operating-system packages.
- Changing BIOS/UEFI settings or physical hardware.
- Arbitrary Docker Compose topology, privileged container settings or host volume mounts.
- Deleting/recreating persistent Docker volumes.
- Editing host firewall/router rules directly.
- Unrestricted shell execution or arbitrary host command execution from the dashboard.

## Completion definition

V1.1 is not complete merely because controls exist. It is complete when the repository-wide settings inventory has been reconciled, every supported application setting has an appropriate UI surface, changes persist and validate safely, restart requirements are explicit and narrowly applied, existing installations upgrade without losing configuration/data, and the acceptance suite plus clean-install/upgrade walkthrough pass.

**Release note:** V1.1 development remains on `develop` and has been deployed to the operator's separate test installation. It has not been merged to `main` or production-released; the production bot and its persistent data remain untouched.

## Capability discovery runtime import hotfix — December 15, 2026

- [x] Diagnose the deployed capability-refresh HTTP 500 from the backend logs: a duplicated `_last_error_at` assignment in `headless_runtime.py` had excess indentation, raising `IndentationError` while importing `HeadlessChatbotRuntime`. This also prevented automatic chatbot startup.
- [x] Remove the malformed duplicate assignment. Keep the existing capability-discovery failure isolation and read-only discovery contract unchanged; action execution remains disabled.
- [x] Pull the hotfix on the test host, build the backend candidate, preserve a rollback image, deploy backend-only and confirm the runtime starts. A separate verified data-checkpoint artifact was not recorded; do not mark that checkpoint step complete.
- [x] Confirm backend health, successful in-container runtime import, clean post-deployment startup logs, unchanged healthy llama.cpp service, and operator-reported recovery of the Streamer.bot capability refresh.
- [ ] Verify structured partial/unavailable endpoint results against the installed Streamer.bot version and run the targeted capability-discovery regression plus full isolated test suite. Automated tests remain unexecuted.


### December 15, 2026 — Traditional left-sidebar navigation

- [x] Replace the desktop horizontal top tab strip with a fixed, full-height left navigation sidebar; keep the six existing dashboard destinations and tab semantics intact.
- [x] Rebalance the authenticated application shell so the header and selected-page content use the remaining width instead of remaining constrained to the old centred top-navigation layout.
- [x] Retain a compact horizontal, scrollable navigation treatment on tablet/mobile widths; no routes, APIs, settings, or handlers are changed.
- [x] Superseded by the consolidated dashboard browser-acceptance gate in the V1.1 validation checklist.

### December 15, 2026 — System workspace sidebar navigation

- [x] Promote all 15 independent System panels from one long workspace into focused left-sidebar destinations, grouped under Configuration, Control & Safety, and Monitoring & Maintenance.
- [x] Make Hardware & Inference a first-class navigation destination alongside the complete settings inventory, profiles, import/export, permissions, emergency stop, security, event categories, offline testing, updates, analytics, capabilities, diagnostics and backups.
- [x] Keep the six primary destinations and existing panel IDs, controls, APIs and settings behaviour intact; selecting a System destination displays only its focused panel. The settings search now opens the matching System workspace before focusing its control.
- [x] Superseded by the consolidated dashboard browser-acceptance gate in the V1.1 validation checklist.

### December 15, 2026 — Full dashboard sidebar information architecture

- [x] Extend the focused left-sidebar workspace navigation beyond System: Personality now has separate Personality Controls, Character Identity and Prompt Laboratory destinations; Streamer.bot has separate connection/events, guarded actions and command/trigger discovery destinations.
- [x] Add dedicated sidebar destinations for the GGUF Model Manager and Viewer Memory workspace while retaining the six established primary destinations.
- [x] Route every workspace entry through one shared panel controller; preserve existing panel contents, control IDs, APIs and tab persistence. Settings search opens the owning workspace before focusing the matched control.
- [x] Verify by source inspection that all 23 sidebar workspace links map to exactly one of the 23 non-overview panels, with no orphaned or duplicate destinations; the Overview wizard remains the default single panel.
- [x] Superseded by the consolidated dashboard browser-acceptance gate in the V1.1 validation checklist.

### December 15, 2026 — Models and Memory workspace refinement

- [x] Split the GGUF Model Manager into four focused sidebar destinations: direct URL download, repository browsing, downloaded model library/selection/inspection, and model-specific inference overrides.
- [x] Split Viewer Memory into five focused destinations: owner-managed viewer profile editor, long-term conversation digests, per-viewer conversation timeline/recall preview, profile facts/source provenance, and persistent curiosity/open interests.
- [x] Preserve existing control IDs, request handlers, data boundaries and APIs while moving each existing control group into its own workspace panel.
- [x] Update sidebar links and default destinations; keep the common workspace controller and settings-search routing.
- [x] Source-level structure check: 30 sidebar links resolve to 30 non-overview panels, no duplicate element IDs, no orphaned panels, and balanced section tags. Existing Streamer.bot guarded-actions panel intentionally has a summary rather than a heading.
- [x] Superseded by the consolidated dashboard browser-acceptance gate in the V1.1 validation checklist, including model and viewer-memory flows.

### December 15, 2026 — Sidebar markup and accessibility correction

- [x] Correct the Models and Memory secondary navigation links so they render inside their respective visible sidebar groups rather than outside the navigation near settings search.
- [x] Separate the six primary ARIA tabs into a dedicated tablist; keep secondary workspace links in the labelled navigation region, with named groups for each section.
- [x] Preserve keyboard arrow/Home/End behaviour for the six primary tabs and existing workspace click/persistence logic.
- [x] Recheck source structure: all five secondary navigation groups exist, all 30 workspace links map to 30 panels, no duplicate element IDs or stray workspace links remain, and navigation divs are balanced.
- [x] Superseded by the consolidated dashboard browser-acceptance gate in the V1.1 validation checklist.

### December 15, 2026 — Workspace restoration hardening

- [x] Guard session-persisted workspace restoration against deleted, renamed, malformed or cross-tab panel IDs. A stale selection now falls back to the owning tab's valid default panel instead of leaving every workspace panel hidden.
- [x] Preserve normal active-tab and active-workspace persistence when the stored panel still exists and belongs to the selected tab.
- [x] Source-level verification confirms all six primary tabs map to the 31 workspace panels' owning tab semantics; all 30 sidebar links still map to a panel; no duplicate IDs or missing panel labels were found. The Streamer.bot Guarded Actions panel intentionally uses a summary rather than a heading.
- [x] Superseded by the consolidated dashboard browser-acceptance gate in the V1.1 validation checklist, which explicitly includes stale-session recovery.

### December 15, 2026 — Sidebar navigation regression coverage

- [x] Extend `tests/test_web_ui_contracts.py` with static contracts for the six primary tabs, five secondary navigation groups, all 30 workspace-link-to-panel mappings, unique workspace panel IDs, mobile navigation hooks, keyboard navigation and persisted workspace selection.
- [x] Add a regression contract for invalid, removed or cross-tab session-persisted workspace IDs falling back to the valid default panel.
- [ ] Execute the UI contract tests and full isolated suite during the planned final validation phase; tests were added but not run as part of this development-only pass.

### December 15, 2026 — Validation checklist consolidation

- [x] Reconcile duplicate browser-acceptance entries created by the successive sidebar/workspace refinements. Historical entries now point to one consolidated acceptance gate instead of repeating overlapping desktop/mobile/keyboard checks.
- [x] Expand the single dashboard acceptance gate to cover all workspaces, desktop/tablet/mobile, screen readers, keyboard operation, session restoration including stale/cross-tab IDs, settings search, model management, viewer memory and System controls.
- [x] Refresh the roadmap's outstanding validation count after consolidation: 29 unchecked validation/operator-acceptance items remain.
- [ ] Complete the consolidated acceptance gate and remaining runtime, live-event, upgrade, backup/recovery and automated-suite validation. No tests or deployment performed as part of this roadmap cleanup.

### December 15, 2026 — GGUF large metadata-array compatibility

- [x] Correct the GGUF header inspector so large irrelevant tokenizer arrays are skipped safely instead of rejected solely for exceeding a fixed 100,000-entry count.
- [x] Keep the 16 MiB header boundary, per-string size limit, file-bound checks and bounded retention of at most 64 array values; fixed-width arrays are skipped by a checked seek without allocating their contents.
- [x] Add regression cases for 100,001-entry fixed-width and tokenizer string arrays followed by required metadata, verifying parser alignment and continued inspection. Test execution remains deferred to final validation.

### December 15, 2026 — Scheduled-backup timestamp validation

- [x] Reject timezone-naive persisted `last_run_at` values during schedule validation, before they can trigger an aware/naive datetime comparison failure in the background worker.
- [x] Bound timestamp text length and require an explicit UTC offset while retaining valid ISO-8601 timestamps.
- [x] Add regression coverage for a parseable timezone-naive schedule timestamp. Test execution remains deferred to final validation.

### December 15, 2026 — Concurrent model-override persistence

- [x] Serialize model-override read/modify/write updates with a process-local re-entrant lock so simultaneous dashboard saves cannot overwrite each other's model entries.
- [x] Serialize full configuration/profile model-override replacement with the same lock.
- [x] Add a concurrent-save regression test that verifies independent model entries both survive simultaneous updates. Test execution remains deferred to final validation.

### December 15, 2026 — Oversized numeric settings recovery

- [x] Make persisted float-setting validation safely reject integers too large to convert to a finite float, instead of allowing an `OverflowError` to abort the settings load.
- [x] Preserve other valid settings from the same file when one numeric value is malformed or out of range.
- [x] Add a regression test using an extremely large JSON integer; test execution remains deferred to final validation.

### December 15, 2026 — Backup manifest resource bound

- [x] Reject backup archives whose manifest exceeds a fixed 16 MiB inspection ceiling before JSON parsing.
- [x] Read the manifest through a bounded stream, independently enforcing the limit rather than trusting only the tar header size.
- [x] Add regression coverage for an oversized manifest archive. Test execution remains deferred to final validation.

### December 15, 2026 — Defensive conversation timestamp parsing

- [x] Make viewer-history, viewer-digest and channel-digest readers tolerate malformed, overflowing and non-finite persisted timestamps by normalizing invalid values instead of aborting the memory read.
- [x] Add focused regression coverage for invalid text, huge integers and non-finite timestamps. Test execution remains deferred to final validation.

### December 15, 2026 — Scheduled-backup state serialization

- [x] Serialize dashboard schedule updates with the background backup worker across the complete read/validate/write transaction.
- [x] Preserve the worker's newly recorded completion timestamp and filename when the owner changes retention settings during a backup.
- [x] Add a deterministic threaded regression test for the worker/save interleaving. Test execution remains deferred to final validation.


### December 15, 2026 — Prompt-draft concurrent update safety

- [x] Serialize draft creation, updates, restores and deletion under a shared store lock.
- [x] Prevent concurrent edits from assigning the same version number or overwriting one another's bounded history.
- [x] Add a deterministic threaded regression test proving concurrent updates become sequential versions. Test execution remains deferred to final validation.


### December 15, 2026 — V1.1 configuration-profile mutation serialization

Profile creation, saves, duplication, deletion and active-profile marker changes now share a re-entrant store lock across their complete mutation transactions. This prevents a settings-only save from restoring stale hardware/character/model sections after another save, and serializes save/delete/activation operations. Added a threaded regression test that holds the first save during validation and verifies the second save retains the first save's hardware section. Tests remain deferred to final validation; no deployment, merge to `main` or GitHub Actions.


### December 15, 2026 — V1.1 profile API transaction boundary

Profile update, apply and delete now coordinate through the dashboard configuration lock. Apply re-reads the profile after acquiring that lock, so it cannot apply an outdated snapshot after a concurrent edit or deletion. Profile updates take their configuration snapshot and persist it within the same boundary; deletion cannot remove a profile midway through apply. Added a source-contract regression test for lock ordering. Test execution remains deferred; no deployment, merge to `main` or GitHub Actions.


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


### December 15, 2026 — V1.1 backup-restore data-store coordination

- [x] Extend the restore transaction boundary to the stores it replaces: viewer profile/history, per-viewer and channel conversation memory, character continuity, prompt drafts, usage analytics, scheduled-backup state, setup completion/reopen and schema migrations.
- [x] Reuse each store's own re-entrant mutation lock so live chat/runtime writes, setup/migration operations and background workers pause until the restore commits or rolls back; retain the established configuration and runtime lifecycle lock ordering.
- [x] Add source-contract regression coverage for all restore-coordinated stores plus setup/migration serialization. Tests remain deferred to final validation; no deployment, merge to `main` or GitHub Actions.

### December 15, 2026 — V1.1 backup-restore transaction and runtime lifecycle safety

- [x] Serialize the full application-data restore with dashboard configuration mutations so a concurrent settings, hardware, profile, model-selection or character-profile save cannot be lost during file replacement.
- [x] Hold the runtime lifecycle lock across restore's stopped-runtime check and file replacement; serialize Start/Stop transitions on the same lock so the runtime cannot start midway through recovery.
- [x] Add source-contract regression coverage for restore/configuration lock ordering and Start/Stop lifecycle serialization. Tests remain deferred to final validation; no deployment, merge to `main` or GitHub Actions.


### December 15, 2026 — Sidebar category hierarchy and indentation

- [x] Increase desktop category labels to a more prominent 0.88rem, heavier weight and clearer line spacing; slightly enlarge mobile category labels as well.
- [x] Indent each destination beneath its category heading on desktop and mobile, making the title-to-items hierarchy visually explicit without changing navigation behaviour.
- [x] Add source-contract regression coverage for the heading scale and nested indentation. Browser visual acceptance and automated regression execution remain pending; no deployment, merge to main or GitHub Actions.


### December 15, 2026 — Streamer.bot capability dashboard refresh name collision

- [x] Rename the Streamer.bot discovery refresh routine and its callers so it no longer collides with the separate product-capabilities panel's later function declaration (which previously shadowed it through JavaScript function hoisting).
- [x] Remove the duplicate Streamer.bot discovery request during dashboard unlock.
- [x] Render explicit discovery totals, including a clear `0 code triggers discovered.` state.
- [x] Add static UI regression coverage for the distinct refresh entry points and zero-result state. Execution remains deferred to final validation; no deployment performed.


### December 16, 2026 — Addressed-reply prompt regression fixture

- [x] Correct the addressed-reply prompt test to record its two historical chat messages against the runtime's active session generation.
- [x] Preserve the production stale-session guard: messages from an earlier generation must not leak into a new stream/session prompt.
- [x] Keep the assertion that the prior named speaker and the assistant's previous turn are both present in the prompt. The 816-test run reported this single fixture failure; the corrected suite has not yet been rerun. Shell syntax checks passed. No deployment, merge to main or GitHub Actions.


### December 16, 2026 — Headless runtime test data isolation

- [x] Give each `HeadlessRuntimeTests.make_runtime()` instance a unique temporary data directory instead of sharing the host-wide temporary directory.
- [x] Prevent persistent chat transcripts and channel digests from unrelated tests/runs contaminating the addressed-reply prompt history.
- [x] Retain the active-session-generation fixture correction and assertions for named speaker attribution and turn-taking. Latest report still showed one failure; the isolated fixture has not yet been rerun. Shell syntax checks passed. No deployment, merge to main or GitHub Actions.


### December 16, 2026 — Configuration overview rebuilt as an operational workspace

- [x] Replace the raw preformatted configuration dump with a structured, responsive read-only overview: active profile, saved settings, selected model/effective context, per-model overrides, desired hardware allocation, applied-state confidence, unsaved edits and reload-dependent settings.
- [x] Add clear navigation actions into the existing settings, hardware, profiles and import/export workspaces; keep editing and apply operations in their existing dedicated destinations.
- [x] Format hardware values as readable metrics instead of JSON. Do not claim an apply is pending when the applied-state snapshot is unavailable; show the comparison as unknown instead.
- [x] Extend static UI regression contracts for the new overview structure and unknown hardware-state handling. Tests and browser visual acceptance have not been run for this refinement; remain in the acceptance phase.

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

- [x] Trace the reported “Unsupported audit event” import failure to the dashboard audit logger's explicit event allowlist.
- [x] Add the six existing character-library events (create, save, load, delete, export and import) to the allowlist without weakening rejection of unknown events.
- [x] Add regression coverage for all six accepted events and continued rejection of arbitrary event names.
- [ ] Operator to rebuild the backend and verify character JSON import/export and the other saved-character actions in the dashboard. No tests or deployment were run for this correction.


### December 16, 2026 — Character import button and content-level duplicate protection

- [x] Replace the styled text label with a real secondary button that opens the hidden JSON file picker, matching the rest of the dashboard's button controls.
- [x] Validate and normalize the incoming profile, then compare its complete structured content against every valid saved character before writing. An identical profile is rejected with the existing character's name; filename and file path are not used for duplicate detection.
- [x] Keep distinct profiles importable even when their filenames match, and ensure a duplicate attempt leaves the library unchanged.
- [x] Update profile and UI contract regression coverage. Tests and browser acceptance have not been run; no deployment or merge to main.


### December 16, 2026 — Remove redundant sidebar control label

- [x] Remove the decorative “LOCALCAST AI / CONTROL” pseudo-element above the dashboard navigation; it duplicated the product identity and visually crowded the sidebar.
- [x] Keep the primary LocalCast AI header branding intact.
- [ ] Operator to visually confirm the sidebar spacing on desktop and mobile after rebuilding. No tests or deployment were run for this presentation-only change.


### December 16, 2026 — Stack Streamer.bot event categories vertically

- [x] Change the event subscription category container from an auto-fitting multi-column grid to a single full-width column, so categories such as “Streamer.bot and events” and “Other” appear one below another.
- [x] Preserve each category's existing collapsible behaviour, event controls, counts and subscription/response settings.
- [ ] Operator to visually confirm the stacked layout after rebuilding. No tests or deployment were run for this presentation-only change.


### December 16, 2026 — Consistent stacked layouts across the dashboard

- [x] Apply a single-column layout to dashboard grid-based forms and content groups across workspaces, preventing side-by-side field/card columns throughout the web UI.
- [x] Stack Character Identity editor fields, paired text areas, saved-character controls' surrounding content, and other `.grid` groups vertically.
- [x] Make System workspace panels full-width and stack configuration overview and hardware metric grids, while retaining the intentional internal alignment of event subscription controls.
- [ ] Operator to visually review the full dashboard, especially Character Identity, at desktop and mobile widths after rebuilding. No tests or deployment were run for this presentation-only change.


### December 16, 2026 — Streamer.bot workspace presentation consistency

- [x] Remove the fold-out accordion treatment from **Streamer.bot capabilities**; discovery content is now visible immediately in the same full-width card style as the rest of the workspace.
- [x] Make **Guarded Streamer.bot actions** use the same always-visible heading, description and card structure instead of a second, visually inconsistent fold-out.
- [x] Remove obsolete accordion styling for these panels and the event-source category list; every Streamer.bot event category and its controls now remain visible in the same stacked card layout. Preserve the unrelated Prompt Laboratory effective-prompt disclosures.
- [x] Add a static UI contract preventing the Streamer.bot panels from regressing to fold-outs. Tests and browser visual acceptance have not been run; no deployment or merge to main.


### December 16, 2026 — Streamer.bot event categories always visible

- [x] Replace each event-source `<details>` accordion with a standard stacked card containing its category heading, event count and complete Subscribe/React event list.
- [x] Keep the existing event ordering, category visibility preferences, checkbox state, independent Subscribe/React semantics and save behaviour unchanged.
- [x] Remove the now-unused event-category disclosure styling. All Streamer.bot workspace content is visible without expanding cards; Prompt Laboratory prompt disclosures remain unrelated and unchanged.
- [x] Extend the static UI contract to prevent event-category foldouts from returning. Tests and browser visual acceptance have not been run; no deployment or merge to main.


### December 16, 2026 — Hardware detection dashboard response fix

- [x] Read CPU, memory, GPU and recommendations from the API response's nested `hardware` object; read desired/applied settings and selected-model metadata from their documented top-level fields.
- [x] Validate the response shape before rendering and show a useful incomplete-snapshot error rather than a JavaScript property-access error.
- [x] Add a static UI regression contract covering the nested response shape. Regression tests and live host detection remain pending; no deployment or merge to main.


### December 17, 2026 — Legacy desktop/Tkinter retirement

- [x] Remove the Tkinter GUI implementation, tooltip widget, desktop window class and all Tkinter imports/shims; direct execution of the remaining compatibility module exits with an explicit retirement message.
- [x] Remove the obsolete Linux desktop installer and its Tkinter/local-venv setup flow.
- [x] Keep Tkinter out of the production Docker image and Python runtime requirements.
- [x] Review and retain the one-time, source-preserving desktop settings/model importer; it replaces the destination settings file, so existing Docker data must be backed up first. Remove obsolete fixed-GPU instructions and the former hard-coded login fallback.
- [x] Document the supported Docker-only application and the retained one-time migration path.
- [x] Migrate tests/domain helpers off `streamerbot_ai.py` and retire the legacy module to a notice-only entrypoint; `headless_runtime.py` remains the supported production runtime.
- [x] Add source-level retirement regression coverage for the installer, launcher, Docker entrypoint and retained migration path; tests have not been run.
- [x] Repository-wide active documentation and compatibility-key audit completed in the December 17 source closure entries below. Historical references remain labelled as history; upgrade-sensitive storage/environment aliases are documented and preserved. Clean-install/operator acceptance remains deferred.
- [x] Preserve persistent Docker volumes and original desktop settings/model files.

**Status (superseded by the December 17 runtime-retirement entry below):** The desktop GUI, Tkinter imports and installation paths are removed. `streamerbot_ai.py` is now a notice-only retired entrypoint; the supported production runtime is `webapp.py` plus `headless_runtime.py`. `migrate-desktop.sh` remains as a deliberate one-time data-compatibility path; it replaces destination settings and requires a backup of existing Docker data. No tests, builds, deployment or GitHub Actions were run.

### December 16, 2026 — README documentation overhaul

- [x] Replace the wall-of-text README with a scannable public-facing guide: project summary, contents, installation choice, Docker quick start, dashboard map, hardware controls, Streamer.bot setup, character behaviour, viewer memory, safety, backup/restore, troubleshooting, Docker-only installation instructions and development/testing notes.
- [x] Separate the current Docker dashboard path from the legacy Linux desktop application and clearly label V1.1 as development work rather than a stable production release.
- [x] Remove stale Number 5 product identity and old dashboard navigation labels from the README while preserving upgrade-sensitive storage/container identifiers where they are relevant to existing installations.
- [ ] Verify every command and UI label against a clean installation and complete operator acceptance; documentation update only, no tests or deployment performed.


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

- [x] Keep static UI contract coverage aligned with the extracted frontend assets; no test execution performed. See [`ROADMAP_UI.md`](ROADMAP_UI.md).


### December 17, 2026 — Global settings search reliability

- [x] Expand global search beyond explicit label associations to accessible names, nested labels, placeholders, control text, descriptions, IDs and workspace names.
- [x] Include buttons and controls across workspaces; add keyboard result navigation and a predictable single-column dropdown.
- [x] Add source-level regression contract. Tests and browser verification have not been run.
- [ ] Operator acceptance across desktop/tablet/mobile remains outstanding.


### December 17, 2026 — Headless helper extraction

- [x] Extract chat-message chunking into `chat_message_utils.py` and migrate its pure unit tests off the legacy compatibility module.
- [x] Extract the secret-conscious Streamer.bot capability formatter into `streamerbot_diagnostics.py` and migrate its tests off the legacy module.
- [x] Migrate the remaining legacy test and shared-domain dependencies and retire `streamerbot_ai.py` to a notice-only entrypoint; see the later runtime-retirement entry. No tests or deployment run.


### December 17, 2026 — Global settings search reliability follow-up

- [x] Rebuild search indexing around workspace panels, labels, descriptions, headings and controls; route matches directly to the matching control/panel.
- [x] Add listbox semantics, keyboard result traversal, Escape clearing and outside-click dismissal.
- [x] Add source-level UI contract coverage; browser verification remains outstanding.


### December 17, 2026 — Search index completeness

- [x] Include controls without HTML IDs, and match multi-word queries token-by-token across labels, accessible names, descriptions and panel headings.
- [x] Add a workspace-level fallback for matching explanatory text; keep direct navigation to control or panel.
- [ ] Browser acceptance and automated regression execution remain outstanding.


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
- [x] Superseded base, sidebar and navigation CSS generations were removed in the later stylesheet consolidation. Remaining variants are intentional responsive/state/component overrides; browser visual acceptance remains postponed.

### December 17, 2026 — Addressed-chat trigger policy extraction

- [x] Extract pure mention/reply trigger decisions into `chat_trigger_policy.py`; queue insertion and runtime activity tracking remain in the compatibility handler.
- [x] Preserve reply-to-bot versus reply-to-viewer distinction and exact mention matching; add unexecuted contract coverage.
- [x] Superseded by the later connection-transition, event-route, chat-payload and compatibility-retirement entries below. Mutable lifecycle/queue orchestration remains runtime-owned.

### December 17, 2026 — Stream-session lifecycle extraction

- [x] Extract compatibility stream-session reset/disconnect coordination while retaining queue ownership and generation invalidation in the runtime.
- [x] Extract the Docker runtime's transient stream-context reset into `headless_stream_lifecycle.py`; conversation history is cleared only when the existing explicit flag requests it.
- [x] Add unexecuted lifecycle contracts for both layers.
- [x] Superseded by the later Headless connection transition policy and Production event-route policy entries below; generation guards, queues and lifecycle side effects remain runtime-owned.

### December 17, 2026 — Headless connection transition policy

- [x] Move pure connection-status classification to `headless_connection_policy.py`; state mutation and lifecycle side effects remain in `HeadlessChatbotRuntime`.
- [x] Preserve reconnect invalidation semantics when Streamer.bot has already cleared its transport connected flag.
- [x] Add unexecuted connection transition contracts.
- [x] Superseded by the later production event-route, event-context and stable event identity policy entries below; stateful queue consumption remains runtime-owned.

### December 17, 2026 — Production event-route policy

- [x] Extract pure production event-route classification into `headless_event_policy.py`; retain lifecycle and dispatch side effects in `HeadlessChatbotRuntime`.
- [x] Preserve offline test mode and stream lifecycle precedence.
- [x] Add unexecuted event-route contracts.
- [x] Superseded by the later event-route, event-context and stable event identity policy extractions below; stateful dispatch remains runtime-owned.

### December 17, 2026 — Production chat payload parser

- [x] Extract pure chat payload interpretation into `headless_chat_payload.py` while retaining validation and side effects in `HeadlessChatbotRuntime`.
- [x] Preserve message/reply/chatter fallback precedence and add unexecuted contracts.
- [x] Superseded by the later production chat payload and chat identity policy extractions below; stateful chat processing remains runtime-owned.

### December 17, 2026 — Production chat identity and addressed replies

- [x] Extract optional bot-login and chatter identity normalization into a pure helper.
- [x] Enable production replies to explicit replies-to-bot as well as exact @mentions, reusing the existing trigger policy.
- [x] Preserve runtime ownership of privacy, session, transcript and queue side effects; add unexecuted identity contracts.
- [x] Planned deterministic production runtime policy extraction and legacy persona cleanup are complete in the later entries below. The wider historical-reference audit remains open.

### December 17, 2026 — Legacy identity and persona cleanup

- [x] Replace the hard-coded default character identity with an owner-defined companion profile and remove fixed legacy identity wording from production runtime and API surfaces.
- [x] Set the neutral `Balanced companion` preset as default; map existing saved `Johnny 5-inspired` values to it during settings load so upgrades retain valid settings.
- [x] Update command-client naming while preserving legacy API environment-variable aliases and upgrade-sensitive infrastructure identifiers.
- [x] Add/update unexecuted contracts for profile defaults, preset migration and setup overview.
- [x] Compatibility-reference audit completed in the December 17, 2026 source/documentation reconciliation; retired identity references remain only in explicit import/migration mappings and historical records. Validation remains postponed.


### December 17, 2026 — Dashboard identity consistency follow-up

- [x] Remove the retired character name and preset from dashboard copy, dynamic memory/profile labels, event guidance and profile reset defaults.
- [x] Align the dashboard preset fallback/handler with the current settings enum; the obsolete preset is no longer offered or submitted.
- [x] Document the optional command client's preferred LocalCast environment variables and compatibility aliases.
- [x] Compatibility-reference audit completed; active UI/docs no longer present the retired identity. Historical records and migration mappings are intentionally retained. No tests, builds, browser checks or deployments were run.

### December 17, 2026 — Compatibility cleanup follow-through

- [x] Map the retired desktop personality preset to `Balanced companion` during one-time import rather than carrying the retired option into the current dashboard.
- [x] Remove the no-op film-reference selection path and its transient state from the production headless runtime.
- [x] Align the web server logger name with LocalCast AI and add unexecuted source contracts for these boundaries.
- [x] Compatibility-only module review completed for the supported runtime and deployment boundary; Docker volume/network names, deployment state path, legacy container fallback, settings aliases and browser storage keys are documented as migration-sensitive and intentionally unchanged. Automated/live validation remains postponed.

### December 17, 2026 — Personality preset schema consistency

- [x] Correct the dashboard preset allowlist to contain exactly `Balanced companion` and `Quiet observer`; remove the accidental duplicate entry.
- [x] Refresh setup-wizard sample bot logins and add unexecuted contract coverage for dashboard/schema alignment.
- [x] Configuration contract source review completed for the retained personality preset mapping and supported dashboard enum; upgrade aliases remain documented. Automated/live validation remain postponed.

### December 17, 2026 — Production event-context policy extraction

- [x] Extract pure event categorisation, bounded allowlisted payload summarisation and OBS scene-name interpretation into the existing production event policy module.
- [x] Preserve runtime wrappers and keep session state, queueing, deduplication, inference and outbound delivery in `HeadlessChatbotRuntime`.
- [x] Add unexecuted contracts for sanitisation, payload bounds and nested scene metadata.
- [x] **Architecture boundary closed:** pure event categorisation, payload summarisation and stable identity policies are extracted. Generation guards, queues, deduplication caches and lifecycle side effects remain owned by the runtime; moving those mutable concerns would weaken the existing safety boundary. Validation remains postponed.

### December 17, 2026 — Stable event identity policy extraction

- [x] Extract provider-issued event/message ID validation and stable hash generation into `headless_event_policy.py`.
- [x] Retain the runtime-owned deduplication cache, lock, expiry and capacity policy.
- [x] Add unexecuted contracts for supported ID locations and rejection of missing, boolean, blank and oversized IDs.
- [x] **Architecture boundary closed:** pure production policies are extracted; stateful session/cache/queue orchestration remains in its single runtime owner by design. No further safe stateless extraction was identified in this pass. Validation remains postponed.

### December 17, 2026 — Stream topic privacy policy extraction

- [x] Extract the production stream-memory topic filter into a dedicated pure module.
- [x] Keep all mutable counters, retention limits, locks and generation checks in `HeadlessChatbotRuntime`.
- [x] Add the module to the Docker build and add unexecuted privacy/behaviour contracts.
- [x] **Architecture boundary closed:** stream topic filtering is extracted as a pure policy; counters, retention, locks and generation checks remain runtime-owned. Further decomposition would split state ownership without a clear benefit. Validation remains postponed.

### December 17, 2026 — Event reaction guidance policy extraction

- [x] Extract the pure event-specific reaction guidance catalogue from the production runtime.
- [x] Retain the runtime wrapper and preserve source-aware instructions and safeguards for private, moderation and unknown event types.
- [x] Add unexecuted policy contracts.
- [x] Superseded by the later event guidance, transcript and runtime policy extraction entries below; inference and stateful delivery remain runtime-owned.

### December 17, 2026 — Chat transcript policy extraction and image dependency repair

- [x] Extract pure chat transcript configuration, JSONL tail decoding and entry shaping into `headless_chat_history.py`.
- [x] Preserve runtime ownership of secure file operations, retention, rotation, locks, generation checks and continuity updates.
- [x] Add unexecuted transcript-policy contracts.
- [x] Ensure the Docker image copies the new module and the production policy modules imported by the headless runtime.
- [x] Superseded by the later Chat transcript policy and transcript diagnostics extraction entries below; persistence safety and lifecycle state remain runtime-owned.

### December 17, 2026 — Runtime policy and dashboard interaction completion pass

- [x] Extract bounded runtime setting validation, reply-target identity normalization and stream-event label sanitization into pure production policy helpers.
- [x] Add the new runtime policy module to the backend image source list and add unexecuted helper contracts.
- [x] Standardise simple consequential-action confirmations through an accessible dialog; keep typed confirmation for high-impact changes and add confirmation before viewer-memory deletion.
- [x] Improve accessible names and polite status semantics for manually updated workspace controls/results; clarify owner-controlled companion identity in onboarding and character editing.
- [x] Remove the retired prototype login/temp-directory values from the production runtime test fixture.
- [x] Historical status superseded: compatibility-runtime retirement and planned pure-domain extraction are complete. Stylesheet cascade consolidation remains implementation work; all validation and operator acceptance remain postponed.

### December 17, 2026 — Runtime helper extraction and Docker dependency closure

- [x] Extract bounded runtime setting policy, reply-target identity normalization and safe stream-event label normalization into pure modules.
- [x] Add unexecuted helper contracts and include the new runtime policy plus `chat_routing.py` transitive dependency in the backend image.
- [x] Compatibility-runtime retirement and planned pure-domain extraction are complete. Remaining stylesheet cleanup is still implementation work; all tests, builds and operator/browser acceptance remain postponed.

### December 17, 2026 — Legacy fixture identity cleanup

- [x] Remove retired prototype identity strings from the remaining compatibility event/lifecycle fixtures.
- [x] Retire the separate compatibility runtime after migrating its consumers; preserve existing Docker container/volume identifiers until a safe, non-destructive migration path is designed. Validation remains postponed.

### December 17, 2026 — Headless policy reuse and stylesheet repair

- [x] Reuse the shared proactive eligibility policy in the production headless runtime and add the policy to Docker image contents.
- [x] Repair the malformed dashboard shell selector and add a stylesheet source contract.
- [x] Replace retired prototype identity and model/thread names in headless runtime contract fixtures.
- [x] Migrate compatibility event/lifecycle contracts and retire the legacy module to a notice-only entrypoint. Remaining CSS cascade consolidation and all validation/visual acceptance remain postponed.
- [x] Add an unexecuted Docker source contract for headless runtime policy dependencies, including the shared proactive policy and chat routing.

### December 17, 2026 — Legacy runtime retirement and policy/test migration

- [x] Replace the unused compatibility chatbot module with a retired-entrypoint notice; production remains the web/headless runtime.
- [x] Remove obsolete lifecycle tests tied only to the retired runtime; production headless lifecycle, stale-generation and queue contracts remain in the headless suite.
- [x] Move event classification/summary, chat eligibility/reply-target and event-count contracts onto extracted policy modules.
- [x] Remove the unused community-milestone setting and stale compatibility-only tests because no production runtime/API/dashboard path consumed them.
- [x] Delegate headless chat chunking to the shared bounded word-aware helper and add the helper to Docker image contents.
- [x] Update migration documentation while preserving the one-time desktop data migration.
- [x] Document the migration-sensitive Docker/browser/settings identifiers and their preservation policy; remove obsolete base-style and 248px sidebar/navigation generations while retaining intentional responsive variants. No tests, builds or browser checks were run.
- [x] Add source contracts for the notice-only legacy entrypoint and accurate migration documentation.
- [x] Guard the retirement boundary with a source contract that rejects production imports of `streamerbot_ai.py`.

### December 17, 2026 — Docker identity transition

- [x] Adopt LocalCast AI names for the backend and inference containers.
- [x] Preserve existing named data/model volumes and internal network identity; no data-copy migration is needed for container renaming.
- [x] Make the release updater accept the previous backend container name for the transition and use the new name for post-update health checks.
- [x] Update startup/inference scripts and README compatibility notes; add source contracts (not executed).
- [x] Complete the static CSS cleanup pass: remove obsolete bootstrap-era base rules and superseded sidebar/navigation generations; remaining repeated selectors are intentional breakpoint/state variants. Browser visual acceptance remains deferred. No tests, builds or browser checks were run.

### December 17, 2026 — Dashboard status announcement migration

- [x] Route 209 ID-addressed dashboard status assignments through the shared announcement helper.
- [x] Migrate event-catalog and connection-state status updates; announcements are atomic.
- [x] Exclude high-frequency download progress and GPU telemetry from additional live announcements.
- [x] Add an unexecuted source contract for the renderer boundary.
- [x] Source-level result/loading/status and CSS ownership review completed in the subsequent dashboard source audit. Remaining visual, keyboard and runtime acceptance is validation-only; no tests, builds or browser checks were run.

### December 17, 2026 — Status renderer source review

- [x] Complete the ID-addressed status renderer migration and event/connection feedback migration to the shared atomic announcement helper.
- [x] Source-inspect visible static control labels; remaining unlabeled textareas are hidden JSON backing fields.
- [x] Disabled-control explanations were added in the subsequent hardware, Streamer.bot and model/setup follow-ups. Remaining semantic, contrast and browser acceptance is validation-only; no tests or builds were run.

### December 17, 2026 — Disabled-control guidance

- [x] Explain CUDA unavailability and automatic hardware-control locking in the Hardware workspace.
- [x] Explain why Streamer.bot actions marked disabled cannot be selected.
- [x] Add source-contract coverage; execution remains postponed.
- [x] Source-level disabled-control guidance is complete in the subsequent model/setup follow-up. Semantic, contrast and operator/browser acceptance remain deferred validation.

### December 17, 2026 — Safe stylesheet token migration

- [x] Replace 16 repeated exact colour literals with existing `--ui-*` tokens without changing values or cascade order.
- [x] Static cascade review completed for the superseded layout generations; remaining selector variants are retained where they express distinct breakpoints, states or component contexts. Browser visual acceptance remains deferred.

### December 17, 2026 — Accessibility and hardware safeguards

- [x] Suppress duplicate unchanged live announcements during periodic status refresh.
- [x] Keep GPU telemetry visible but outside live announcements.
- [x] Disable CUDA mode until supported GPU discovery and explain disabled/automatic states.
- [x] Add source contracts; execution and browser acceptance remain pending.

### December 17, 2026 — Production runtime decomposition boundary

- [x] Complete the planned deterministic policy extraction from the production headless runtime: event interpretation, chat parsing/identity/triggering, stream context, transcript shaping, connection classification, lifecycle reset, bounded settings and proactive eligibility.
- [x] Retire the separate legacy runtime and migrate its remaining policy contracts.
- [x] Deliberately retain session state, generations, caches, locks, queues, secure file operations, network I/O, inference and outbound delivery in headless_runtime.py to preserve lifecycle and concurrency ownership.
- [x] No further mechanical runtime decomposition is planned; future extraction requires a distinct pure policy and an explicit contract. Testing and runtime acceptance remain pending.

### December 17, 2026 — Status renderer and narrow navigation follow-up

- [x] Route llama readiness updates through the shared non-live status path.
- [x] Preserve visible GPU telemetry without announcing every polling update.
- [x] Record responsive category navigation as implemented in source; browser acceptance remains pending.

### December 17, 2026 — Disabled model/setup action guidance

- [x] Link the disabled GGUF download button to its explanation, including private-repository restrictions and active-download state.
- [x] Link setup completion/reopen actions to the current setup status.
- [x] Link manual hardware controls to the automatic-tuning/CUDA availability explanation.
- [x] Add source-contract coverage; no tests or browser checks were run.
- [x] Source-level disabled-state guidance is complete in the subsequent model/setup follow-up. Semantic, contrast and keyboard/browser acceptance remain deferred validation.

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


### December 17, 2026 — Advanced settings disabled-control guidance

- [x] Provide a live, associated explanation for read-only settings and pending reset-to-runtime-default states.
- [x] Keep the control's disabled state and explanatory text synchronised as reset intent changes; add source-contract coverage.
- [ ] Validation, browser accessibility and operator acceptance remain postponed.

### December 17, 2026 — Runtime retirement documentation reconciliation

- [x] Align the development guide with the notice-only `streamerbot_ai.py` retirement and the supported `webapp.py` / `headless_runtime.py` runtime.
- [x] Broader historical-reference and compatibility-key audit completed in the later December 17 source closure; migration-sensitive Docker identifiers are documented and preserved. Validation and operator acceptance remain postponed.

### December 17, 2026 — Event reaction dependency guidance

- [x] Make the Listen → React dependency visible next to each event while Listen is off, and synchronise the explanation when Listen changes.
- [x] Add an unexecuted dashboard source contract; browser and automated validation remain postponed.

### December 17, 2026 — Historical source-audit retirement correction

- [x] Correct the source-audit banner to identify `streamerbot_ai.py` as notice-only and the old runtime/test migration as complete.
- [x] Add source-contract coverage and reconcile superseded compatibility-retirement checklist entries.
- [x] Broader historical-documentation and internal compatibility-key audit completed in the later December 17 source closure; upgrade-sensitive aliases and resource identifiers are documented and preserved. Validation remains postponed.

### December 17, 2026 — Event catalogue filter state synchronisation

- [x] Refresh event search/filter results after individual Listen toggles so Enabled-only and result-count feedback remain accurate.
- [x] Add an unexecuted source contract. No tests or browser checks were run.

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
- [x] **Superseded/closed:** the subsequent OBS WebSocket v5 `GetStreamStatus` implementation provides authoritative startup/reconnect reconciliation when configured; Streamer.bot lifecycle events remain authoritative ongoing updates, and state remains explicitly unknown when OBS is unavailable and no lifecycle event has arrived.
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

### December 17, 2026 — Automatic inference recommendation synchronization

- [x] Synchronize CPU threads, GPU layers, context size and parallel slots whenever Automatic tuning is active and the inference-GPU selection changes.
- [x] Keep automatic mode fail-closed to CPU-only with zero GPU layers when no inference GPU is explicitly selected.
- [ ] Runtime and browser validation remain postponed. Saving desired hardware settings does not restart containers; applying remains a host-side explicit operation so the web backend does not need Docker-daemon access.

### December 17, 2026 — Hardware inference navigation and apply workflow

- [x] Make Hardware & inference settings directly discoverable in the Model Management sidebar while retaining its Configuration destination.
- [x] Replace the misleading generic restart note with clear save-then-confirm-apply guidance; remove the obsolete copy-command control from the hardware page.
- [x] Extend hardware configuration requests beyond the generic 15-second UI timeout and provide a clear distinction between GPU telemetry and inference configuration detection.
- [x] Register the confirmed host-side inference apply endpoint in the backend mutation allowlist; keep the operation restricted to the fixed llama-only host helper.
- [ ] Install the systemd socket service on the operator host, recreate the backend with the dedicated group/mount, and verify hardware detection and confirmed llama-only apply. Runtime/browser acceptance remains postponed; no tests, builds, deployments, GitHub Actions or main changes performed.


### December 17, 2026 — Hardware inference apply socket build-context fix

- [x] Ignore host-generated `runtime/` files in Docker build contexts, preventing Docker from attempting to read the permission-restricted systemd Unix socket.
- [x] Retain Compose runtime mounts for telemetry and the restricted apply socket; build exclusion does not disable runtime access.
- [ ] Operator must recreate the backend and confirm GPU inventory selection and explicit inference apply. Runtime acceptance remains pending; no tests/builds were run.


### December 17, 2026 — V1.1 documentation and release-readiness reconciliation

- [x] Align the README with the current dashboard ownership: Streamer.bot and OBS connection details live in System → Connection settings; event subscriptions/reactions remain in the Streamer.bot workspace; hardware settings are in System → Hardware & inference settings.
- [x] Correct the documented GPU telemetry cadence to approximately one second, matching the live SSE delivery and host monitor configuration.
- [x] Close the previously stale stream-state reconciliation implementation item against the later OBS WebSocket v5 startup query and lifecycle-generation safeguards.
- [x] Audit all current Markdown documentation for active references to retired navigation/configuration paths; correct the README, settings inventory and development guide, and retain explicitly historical references as history.
- [x] Audit the core persisted/deployment/browser compatibility identifiers and document the migration boundary in SETTINGS_INVENTORY.md; preserve existing aliases and resource names until an explicit versioned migration exists.
- [ ] Remaining fresh-install, invalid-configuration, upgrade, backup/restore, live integration and browser/operator acceptance remain deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.


### December 17, 2026 — Inference configuration guidance correction

- [x] Replace the obsolete instruction to set llama-server context size in `.env` with the canonical System → Hardware & inference settings location; retain deployment variables only as startup fallbacks.
- [x] Increment the dashboard asset cache version so browsers receive the corrected guidance.
- [ ] Browser/operator acceptance remains deferred; no tests, builds, browser checks, deployments or GitHub Actions were run.


### December 17, 2026 — Stylesheet and live-dashboard module consolidation

- [x] Remove the obsolete bootstrap-era base style block that duplicated the token-driven component styles; retain only reset, structural utility and status classes.
- [x] Remove the superseded 248px sidebar shell and earlier category-navigation generation; retain the current 256px shell and its responsive layout rules.
- [x] Extract the bounded CPU, DRAM and GPU telemetry renderer/history from the monolithic dashboard controller into `web/assets/js/dashboard-live.js`; keep data fetching, API/authentication and navigation ownership in `app.js`.
- [x] Load the live-dashboard module before the main controller and refresh the asset cache version.
- [x] Reconcile active README, settings inventory and development-guide hardware navigation references with System → Hardware & inference settings; document the new JS asset boundary.
- [x] Static review of remaining selector variants completed: they are distinct breakpoint, state or component-context overrides, not obsolete layout generations. Browser visual acceptance remains deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.


### December 17, 2026 — Live telemetry extraction correction and source audit

- [x] Correct the extracted telemetry module so its renderer executes directly rather than remaining nested inside an uncalled inner function; the dashboard controller delegates to the exported renderer.
- [x] Confirm statically that the module is loaded before `app.js`, all dashboard renderer call sites retain the wrapper, and the asset cache version is consistent.
- [x] Search all current Markdown documents for active retired hardware/OBS navigation references; none remain after the README, inventory and development-guide corrections. Historical roadmap/audit notes remain intentionally historical.
- [x] Internal compatibility-key review and static CSS cascade review completed in the subsequent source closure entries. Testing and browser/operator acceptance remain deferred; no tests/builds/browser checks/deployments/GitHub Actions run.


### December 17, 2026 — V1.1 non-validation implementation closure review

- [x] Close the remaining compatibility audit against the supported runtime, migration helper, Compose volumes/network, deployment rollback state, legacy container fallback, persisted Ollama aliases, personality preset mapping and browser storage keys. Record the preserve-until-versioned-migration rule in `SETTINGS_INVENTORY.md`.
- [x] Correct the web backend module description: the desktop application is retired; `webapp.py` and `headless_runtime.py` are the supported runtime.
- [x] Reconcile the remaining historical OBS and hardware navigation references; no active Markdown documentation points users to the retired settings paths.
- [x] Close remaining pure-policy decomposition tasks with an explicit ownership boundary: stateful queues, locks, caches, generations and lifecycle side effects remain in the runtime owner.
- [x] Complete the source-side CSS cleanup and live telemetry module extraction; keep visual/keyboard/browser acceptance in the deferred validation phase.
- [ ] Fresh-install, invalid-configuration, upgrade, backup/restore, live Streamer.bot/OBS/Twitch, security/privacy, performance and browser/operator acceptance remain unrun by instruction.


### December 17, 2026 — Dashboard workspace module boundaries and final source audit

- [x] Extract model discovery/download/selection and per-model inference override workflows into `model-manager.js`; retain a small compatibility wrapper in `app.js` for existing control wiring.
- [x] Extract Streamer.bot event catalogue, subscription/reaction rendering, filtering and source-level bulk actions into `event-subscriptions.js`; configure it from the main controller when capability discovery returns the live catalog.
- [x] Keep module dependencies explicit and ordered: shared UI, event guidance, settings search, live telemetry, model manager, event subscriptions, then the main dashboard controller.
- [x] Correct the built-in High Energy profile to use the supported `Balanced companion` preset; remove the stale Number 5 product wording from the profile module docstring.
- [x] Update the developer verification guide to inspect the current `localcast-ai-web` container while documenting the old container name as a rollback compatibility fallback.
- [x] Perform a static accessibility-label inventory of the current HTML: 120 visible form controls, zero missing explicit/wrapping labels or accessible names. Dynamic event controls set explicit accessible labels.
- [ ] Browser, keyboard/screen-reader, contrast, runtime and end-to-end acceptance remain deferred. No tests, builds, browser checks, deployments or GitHub Actions were run.


### December 17, 2026 — Ad-break event-family deduplication (superseded)

- [x] Historical implementation grouped ad-break warning and start variants and imposed a hidden ten-minute minimum.
- [x] Superseded by per-event cooldown controls: each exact source/event pair now has its own cooldown, with a default of zero and no hidden minimum. Duplicate-delivery protection is handled separately by event identity deduplication.


### December 17, 2026 — Roadmap status reconciliation after final source review

- [x] Reconcile the earlier UI-02 and CSS work items with the later whole-dashboard audit: the bootstrap-era base palette and superseded sidebar/navigation generations are removed; the remaining repeated selectors are intentional breakpoint, state or component-context variants. Their ownership and the reason not to flatten them without a visual baseline are documented in `web/ASSETS.md`.
- [x] Reconcile the earlier accessibility/status backlog with the later static inventory: all 120 visible HTML controls have a visible/wrapping label or explicit accessible name; dynamic event controls set accessible names; shared status and focus patterns are implemented.
- [x] Reconcile the module-load documentation with the actual script order: `ui-core`, `event-guidance`, `settings-search`, `dashboard-live`, `model-manager`, `event-subscriptions`, `app`.
- [x] Mark superseded source-only checklist items complete where later entries already implemented the work; retain browser, keyboard/screen-reader, contrast, runtime, fresh-install, upgrade, backup/restore, live integration and operator acceptance as explicitly deferred validation.
- [ ] No tests, builds, browser checks, deployments or GitHub Actions were run. Do not mark v1.1 production-ready until the deferred acceptance gate is completed.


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
