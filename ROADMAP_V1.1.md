# Number 5 — Version 1.1 Roadmap

**Status:** Active development on `develop`; not production-released.  
**Target:** Make normal application setup and supported runtime configuration manageable from the dashboard, without requiring routine edits to `.env`, JSON, Python files or Docker Compose.  
**Repository:** `fabianvdbussche-star/Ollama-streamerbot-interface`  
**Policy:** Checklist items are marked complete only when their implementation is present in `develop`; validation status is tracked separately. Do not use GitHub Actions.

## V1.1 implementation log

### December 15, 2026 — baseline alignment and first safety audit

- [x] Align `develop` with the newly promoted stable `main` baseline. Fast-forwarded `develop` from `6ffea078bcaad7b55a7e428bd6ee3eebea430ad8` to `42c72e85288e23a297c88921273df3973938afea`; GitHub comparison subsequently reported the branches identical. No files in `main` were changed by this operation.
- [x] Inspect the existing host-level `backup.sh` and `restore.sh` before designing dashboard backup controls. The current backup script archives both `/data` and `/models`; the restore script stops the Compose deployment and replaces the contents of both named volumes. These scripts are operator tools, not safe dashboard actions.
- [x] Confirm the backend already has read/write access to the `/data` and `/models` mounts, but no Docker socket or Docker-control integration. Dashboard backup/restore must therefore operate on explicitly supported application data and must not shell out to Compose or stop services.
- [x] Implement the first non-disruptive Backup Centre slice: authenticated inventory and on-demand application-data backup, atomic archive publication, mode-0700 backup directory/mode-0600 archive permissions, a versioned manifest with per-file SHA-256 digests verified on creation and inventory, gzip/tar readability validation, symlink exclusion, bounded file/size limits, and recursive-backup exclusion. Models are deliberately excluded. UI, API and focused regression tests added; test execution and target-browser verification remain pending.
- [x] Implement guarded restore: authenticated archive inspection verifies the schema, safe member paths and every file SHA-256; restore requires the chatbot runtime to be stopped and an explicit typed confirmation, creates a verified pre-restore checkpoint, stages and transactionally replaces application-data files with rollback on installation failure, preserves the backups folder and model volume, and never restarts services implicitly. UI and API controls added; execution and target-host acceptance remain pending.

**Current V1.1 implementation status:** stable baseline aligned; Backup Centre implementation now includes authenticated creation, verified inventory/inspection, and guarded transactional restore with a pre-restore checkpoint. Models and the backups directory are preserved; restore requires the chatbot runtime stopped and never restarts services. Focused/full automated test execution and browser/target-host acceptance remain pending. No V1.1 code has been deployed to production.

---

## Product goal

Make the dashboard the primary, understandable control surface for Number 5. Every application setting and supported setup choice should be discoverable in the UI, documented in plain language, validated, persisted, and clearly indicate whether it takes effect immediately or requires a controlled service restart.

The UI must distinguish application configuration from host/container infrastructure. Do not expose unsafe controls or imply that a dashboard can install host drivers, change operating-system configuration, or safely rewrite arbitrary Docker settings.

## V1.1 — Configuration experience

### 1. System and hardware

- [ ] Add a System/Hardware configuration area covering the supported inference hardware options.
- [ ] Expose CPU/GPU/backend selection where supported by the installed llama.cpp build and host hardware.
- [ ] Expose GPU offload/layer count with detected capability limits and safe validation.
- [ ] Expose CPU thread count with a detected/sensible default.
- [ ] Expose context size with model and available-memory-aware limits/warnings.
- [ ] Show detected CPU, GPU, available RAM/VRAM, selected inference backend and current allocation where the host/container can report them reliably.
- [ ] Show inference performance/diagnostics such as prompt and generation throughput, latency, context use and resource use when available.
- [ ] Expose supported llama.cpp server/runtime options with descriptions, defaults, validation and compatibility checks.
- [ ] Clearly identify hardware settings that require llama.cpp restart; apply them through a controlled llama-only restart/reload path where possible, without unnecessarily restarting the backend or disconnecting unrelated services.
- [ ] Never delete or recreate model/data volumes as part of applying hardware settings.

### 2. Model management

- [ ] Provide UI selection and switching for installed GGUF models.
- [ ] Provide model discovery/inspection, download, progress, cancellation, resume, checksum/integrity validation and safe removal controls.
- [ ] Expose quantization/model metadata and explain relevant quality, memory and performance trade-offs.
- [ ] Display each model's known context limits and validate configured context against the selected model.
- [ ] Expose model-specific supported parameters and distinguish model metadata from global inference settings.
- [ ] Show model loading, readiness, failure and recovery status.
- [ ] Make model selection persistent and provide clear recovery guidance if the selected file is missing or invalid.
- [ ] Protect the active model and persistent model directory from accidental destructive operations; require explicit confirmation for removal and never remove a model merely because another model is selected.

### 3. Character definition and identity

- [ ] Add a dedicated Character/Identity editor for the model-independent Number 5 character definition.
- [ ] Expose character name and short description.
- [ ] Expose full character description, background and backstory.
- [ ] Expose voice, speech style, vocabulary and tone guidance.
- [ ] Expose optional catchphrases and phrases/behaviours to avoid, with repetition safeguards.
- [ ] Expose likes, dislikes, interests and conversational preferences.
- [ ] Expose explicit behavioural boundaries: what Number 5 should and should not do.
- [ ] Support original example conversations/few-shot examples through a manageable UI.
- [ ] Preserve the permanent core identity and safety boundaries as protected/system-owned instructions; owner customisation must remain subordinate and must not be able to disable safety constraints.
- [ ] Preview the effective character definition and a sample response using the configured local model before saving/applying.
- [ ] Version or back up character edits and provide restore-defaults/restore-previous-version controls.

### 4. Twitch and Streamer.bot setup

- [ ] Audit every Twitch and Streamer.bot setup value and expose all safe, application-owned settings in the dashboard.
- [ ] Provide clear Twitch bot identity/login and credential setup/status, storing secrets securely and never displaying secret values after saving.
- [ ] Expose Streamer.bot WebSocket connection configuration and connection diagnostics.
- [ ] Expose chat output platform selection and explain the effects.
- [ ] Expose event subscriptions and per-event Number 5 responds choices, preserving their independent meanings.
- [ ] Expose command/trigger configuration and supported placeholders with examples.
- [ ] Expose guarded action allowlists, permission controls and safety defaults.
- [ ] Expose Offline test mode and explain exactly which outbound messages/actions are suppressed.
- [ ] Provide connection/test controls that do not send unintended public chat or execute real actions.
- [ ] Keep secrets, authentication and action execution protected by validation, least privilege and explicit confirmation where appropriate.

### 5. Memory and viewer intelligence

- [ ] Audit all memory-related configuration and expose supported settings in the dashboard.
- [ ] Expose short-term and long-term memory enablement and behaviour.
- [ ] Expose memory retention/inactivity periods and explain expiry behaviour.
- [ ] Expose per-viewer memory limits and bounded storage settings.
- [ ] Expose summarisation/digest refresh and expiry behaviour where supported.
- [ ] Expose recall behaviour and relevant-memory controls with understandable explanations.
- [ ] Expose owner-curated facts, preferences, relationship context and continuity controls.
- [ ] Provide clear per-viewer inspect/edit/delete controls and explain identity isolation.
- [ ] Provide privacy controls, deletion/retention explanations and safe defaults.
- [ ] Make it clear which memory settings affect existing stored data and require confirmation before destructive changes.

### 6. AI behaviour and response generation

- [ ] Audit all inference and response-generation settings and expose supported controls in the UI.
- [ ] Expose temperature, Top P, Top K and repetition penalty with ranges, defaults and tooltips.
- [ ] Expose inference timeout and explain the impact of longer requests.
- [ ] Expose maximum response length/token limits.
- [ ] Expose context-history sizing and explain its interaction with model context size.
- [ ] Provide a safe, advanced prompt-configuration area for owner guidance while protecting system identity and safety instructions.
- [ ] Expose event-reaction behaviour, master enablement, cooldowns and rate/hourly limits.
- [ ] Expose supported proactive behaviour only where implemented, disabled by default and with rate limits.
- [ ] Show the effective prompt/configuration in a privacy-safe diagnostic preview.
- [ ] Validate cross-setting compatibility and explain when a setting is ignored or constrained by the model/backend.

### 7. Networking, access and security

- [ ] Audit application-owned networking/security settings and expose safe supported options.
- [ ] Expose dashboard access/authentication configuration and current access status.
- [ ] Provide secure token management, including create/rotate/revoke flows where supported; never reveal stored tokens again.
- [ ] Explain allowed network access and provide clear LAN-only/public-access warnings.
- [ ] Expose supported API endpoint configuration and diagnostics without allowing arbitrary unsafe endpoint injection.
- [ ] Expose connection and security diagnostics useful for troubleshooting.
- [ ] Provide guidance for host firewall/router rules, but do not claim the dashboard can change host firewall or router configuration unless a separately secured, explicitly supported integration exists.
- [ ] Ensure secrets are stored securely, masked in responses/logs, and excluded from exports unless the owner explicitly requests a secure secret migration.

## Cross-cutting requirements

### Settings inventory and completeness

- [ ] Audit every setting, environment variable, persisted configuration field, startup option and setup prerequisite in the repository.
- [ ] Classify each item as: UI-editable application setting; advanced UI setting; secret; derived/read-only status; or host/container infrastructure that must remain outside the application UI.
- [ ] Add an inventory/reference so future settings cannot be added silently without deciding how they are exposed and documented.
- [ ] Ensure every supported application setting is visible in an appropriate dashboard section, including settings currently represented only by defaults or configuration files.
- [ ] Do not expose obsolete, duplicated, unsupported or dangerous settings merely to achieve a superficial “everything” claim.

### Consistent setting behaviour

- [ ] Give every editable setting a clear name, plain-language description/tooltip, default, validation rules and sensible bounds.
- [ ] Persist settings reliably and validate them both at the API boundary and when loading persisted configuration.
- [ ] Indicate whether a change applies immediately, on the next inference, on reconnect, or after a service restart.
- [ ] Provide explicit Save/Apply behaviour with clear success and failure feedback; avoid ambiguous silent saves.
- [ ] Provide per-section and/or per-setting reset-to-default controls with confirmation where data may be lost.
- [ ] Preserve unrelated settings when one setting is changed, reset, invalid or migrated.
- [ ] Show the effective value when a configured value is overridden by hardware/model capability or a higher-priority setting.
- [ ] Provide safe configuration export/import with schema versioning, validation, secret redaction and migration handling.
- [ ] Keep configuration changes backward-compatible with existing installations and existing `.env`/persisted settings during migration.
- [ ] Do not require the operator to hand-edit JSON for normal configuration.

### UI organisation and usability

- [ ] Organise configuration into clear sections: System/Hardware, Models, Character, Personality/AI, Twitch, Streamer.bot, Memory, Network/Security and Diagnostics.
- [ ] Use collapsible advanced sections so common settings remain approachable.
- [ ] Add search/filter across settings, with results linking to the relevant control.
- [ ] Add contextual help, examples, warnings and links between dependent settings.
- [ ] Make all settings usable at desktop and mobile widths, keyboard accessible and compatible with existing dashboard styling.
- [ ] Clearly distinguish editable controls from detected/read-only status.
- [ ] Add a configuration overview showing unsaved changes, active configuration and restart-required changes.

### Safe application and infrastructure boundaries

- [ ] Apply settings using the narrowest affected component; changing llama.cpp options must not restart the backend unless technically unavoidable and explicitly explained.
- [ ] Provide a staged apply/rollback mechanism for settings that can make the inference service unavailable.
- [ ] Validate candidate configuration before applying it and retain the last known-good configuration for rollback.
- [ ] Never remove Docker volumes, model files, viewer data or backups during ordinary settings changes.
- [ ] Keep Docker Compose topology, volume mounts, container privileges, host drivers, OS packages, firewall/router configuration and other host-level infrastructure outside ordinary application settings.
- [ ] Where an infrastructure value has a safe application-level equivalent, expose only that supported abstraction and explain its limits.
- [ ] Never imply that selecting a GPU in the UI installs drivers or changes host hardware support.

## V1.1 — Operator experience, reliability and extensibility

The following capabilities extend the configuration work above. Their checklist state reflects implementation in `develop`; test and operator acceptance remain separate. Priority labels guide sequencing; they do not imply that lower-priority work is optional.

### 8. Configuration profiles and presets — High

- [ ] Create named configuration profiles for common operating modes, including Normal Streaming, Quiet Stream, High Energy, Offline Testing, CPU-only fallback and Low Resource.
- [ ] Allow a profile to bundle supported model/hardware choices, character/personality settings, inference parameters, event reactions, cooldowns and memory behaviour.
- [ ] Support creating, duplicating, renaming, editing, exporting and deleting profiles with clear confirmation.
- [ ] Keep Twitch/Streamer.bot credentials and other secrets separate from profiles; never include secrets in ordinary profile exports.
- [ ] Show a before/after summary and identify settings that take effect immediately versus those requiring a controlled restart.
- [ ] Validate a profile as a whole before applying it; preserve the last known-good configuration and provide rollback.
- [ ] Provide a safe default profile and make the active profile visible throughout the dashboard.

### 9. Hardware detection and automatic optimisation — High

- [ ] Detect and display available CPU, GPU, RAM and VRAM information where the host/container exposes it reliably.
- [ ] Offer an explainable recommended configuration for backend, CPU threads, GPU offload and context size based on detected hardware and selected model.
- [ ] Provide distinct Automatic/Recommended and Manual modes; manual choices must never be silently overwritten.
- [ ] Explain trade-offs between response quality, context capacity, speed and resource consumption.
- [ ] Warn before applying settings likely to exceed available memory or make the inference service unstable.
- [ ] Provide conservative fallback guidance when GPU support is unavailable or fails, including CPU-only operation where supported.
- [ ] Show detected values, recommended values, effective values and the reason for any enforced limit separately.
- [ ] Never attempt to install drivers, change host operating-system settings or modify physical hardware.

### 10. Backup and restore centre — Critical

- [ ] Provide a dashboard view of available backups, timestamps, sizes, included data and backup status.
- [ ] Support on-demand backups of application configuration, character definition, profiles and supported viewer-memory/continuity data.
- [ ] Support optional scheduled backups with configurable frequency and retention limits.
- [ ] Provide restore-point selection and a pre-restore summary of what will be replaced.
- [ ] Validate backup format/schema and compatibility before restore; offer a dry-run/inspection step where practical.
- [ ] Create a safety backup of current state before any restore operation.
- [ ] Preserve current data if backup validation or restore fails; provide a clear recovery path.
- [ ] Redact or separately protect credentials, tokens and other secrets; never expose them in backup listings, logs or ordinary exports.
- [ ] Exclude model binaries by default to avoid needless duplication; make model inclusion an explicit, clearly explained optional choice.
- [ ] Never delete Docker volumes, model directories or unrelated backups as part of backup rotation or restore.

### 11. Integration and capability manager — High

- [ ] Add a capability overview for supported components and integrations, initially covering local inference/model management, Twitch, Streamer.bot, OBS-related event handling and viewer memory where implemented.
- [ ] Show each capability's availability, enabled/disabled state, connection/health state, required dependencies, permission scope and last successful operation where known.
- [ ] Distinguish unavailable, unsupported, not configured, disconnected, disabled and unhealthy states instead of presenting them as the same error.
- [ ] Explain which dashboard features depend on each capability and link to the relevant setup/diagnostic section.
- [ ] Provide safe enable/disable and connection-test controls where supported, with no unintended public messages or real actions.
- [ ] Make permission grants and action scopes explicit and least-privilege by default.
- [ ] Do not claim an integration is supported until its implementation and acceptance tests exist.
- [ ] Keep future integrations modular; do not allow arbitrary third-party code or unrestricted execution through a capability manifest.

### 12. Diagnostics and troubleshooting centre — Critical

- [ ] Provide a consolidated health view for the backend, llama.cpp/model, Twitch, Streamer.bot and other implemented capabilities.
- [ ] Show actionable connection details such as WebSocket connectivity, authentication state, subscription status, model readiness and recent inference failures where available.
- [ ] Surface recent errors with timestamps, affected component, severity and operator-focused remediation guidance.
- [ ] Include resource and inference bottleneck indicators when reliable measurements are available.
- [ ] Provide a safe diagnostic report that can be copied/exported for support.
- [ ] Redact Twitch credentials, WebSocket/API tokens, authorization headers, private viewer content and other sensitive values from diagnostic output.
- [ ] Distinguish current failures from historical warnings and avoid presenting stale status as live.
- [ ] Include a safe self-check/test action for each supported subsystem; tests must not unexpectedly send public chat, execute real Streamer.bot actions or interrupt the running bot.
- [ ] Keep diagnostics read-only by default; any repair action must describe its effect and require explicit operator initiation.

### 13. Prompt laboratory and response preview — High

- [ ] Provide a sandbox for drafting character instructions, owner guidance and supported prompt components without immediately changing the live bot.
- [ ] Preview the effective prompt with system-owned identity/safety instructions protected and secrets/private viewer data excluded.
- [ ] Run test prompts against the selected local model and show generated responses without posting to Twitch or triggering real actions.
- [ ] Support comparison of candidate prompts and, where practical, models/settings using the same test inputs.
- [ ] Show relevant generation settings alongside each result so comparisons are reproducible.
- [ ] Allow successful drafts to be saved as named presets or promoted to the active character/configuration through an explicit apply action.
- [ ] Support discard, restore and version history for drafts.
- [ ] Keep test transcripts local, bounded and subject to clear retention/deletion controls.

### 14. Central permissions, action controls and emergency stop — Critical

- [ ] Provide one central view of permissions and outbound capabilities, including Twitch chat output, event reactions, Streamer.bot actions, OBS-related actions, commands and memory writes where supported.
- [ ] Show the scope and effect of every permission, with conservative defaults and explicit opt-in for potentially disruptive actions.
- [ ] Provide a prominent global emergency stop that immediately blocks all outbound messages and external action side effects.
- [ ] Keep the emergency stop distinct from Offline Test Mode: Offline mode is for controlled testing, while emergency stop is an operator override that takes precedence over normal operating modes.
- [ ] Ensure the emergency stop remains active across reconnects and configuration/profile changes until the operator explicitly clears it.
- [ ] Show clearly when the stop is active and which operations are being suppressed.
- [ ] Ensure internal diagnostics and safe local testing remain available while outbound effects are blocked.
- [ ] Test races, reconnects, queued messages and pending actions so the stop cannot be bypassed by work already in progress.
- [ ] Require explicit confirmation for clearing the emergency stop and for expanding high-impact permissions.

### 15. Application update and migration manager — High

- [ ] Display the installed application version and, where a supported release source is configured, whether a newer version is available.
- [ ] Present release notes, compatibility information and required configuration/data migrations before an update.
- [ ] Provide a pre-update backup checkpoint and verify it before proceeding.
- [ ] Validate update prerequisites and report the exact planned application changes and affected components.
- [ ] Support a controlled, operator-initiated update path that does not depend on GitHub Actions.
- [ ] Keep model files, viewer data, configuration and backups intact during application updates.
- [ ] Provide a documented rollback path to the previous application version where technically safe, including compatible configuration restoration.
- [ ] Detect interrupted or incomplete updates and preserve a recoverable last-known-good state.
- [ ] Never silently update production or restart services without clear operator consent and an explanation of impact.

### 16. Usage and performance analytics — Medium

- [ ] Provide an overview of messages received/responded to, event reactions, inference latency, token usage and failures where those metrics are available.
- [ ] Show trends over selectable time ranges without implying precision beyond the underlying measurements.
- [ ] Include model/backend utilisation and resource trends where supported by reliable telemetry.
- [ ] Distinguish generated, suppressed, failed and successfully delivered responses.
- [ ] Make collection optional/configurable where appropriate and explain what is recorded.
- [ ] Minimise viewer-identifying data; do not turn analytics into unnecessary viewer profiling or expose private conversation content.
- [ ] Provide bounded retention, clear deletion controls and privacy-safe exports.
- [ ] Ensure analytics collection does not materially degrade inference or the running bot.

### 17. First-time setup and recovery wizard — High

- [ ] Provide a guided first-run setup for hardware/inference, model selection, character identity, Twitch, Streamer.bot, event reactions and memory.
- [ ] Include preflight checks for required services, model availability, connection settings and supported hardware.
- [ ] Validate each step and explain errors in operator-friendly language with links to relevant settings.
- [ ] Include a safe local inference test and Offline event-reaction test before enabling live outbound behaviour.
- [ ] Summarise the resulting configuration and show unresolved warnings before completion.
- [ ] Allow users to skip optional steps, use manual configuration and resume an incomplete setup later.
- [ ] Detect existing installations and offer a non-destructive setup/recovery path rather than overwriting working settings.
- [ ] Never require a live Twitch message or real external action to complete the wizard.

### 18. Modular capability architecture — Architectural priority

- [ ] Define clear internal interfaces for inference backends, model management, chat platforms, event sources, memory providers and action handlers.
- [ ] Keep the dashboard capability catalogue driven by supported capability metadata rather than hard-coded assumptions wherever practical.
- [ ] Define versioned capability manifests describing compatibility, dependencies, configuration schema and required permissions.
- [ ] Validate manifests and permission scopes before enabling a capability.
- [ ] Isolate failures so an unavailable optional integration does not take down core inference or unrelated integrations.
- [ ] Make capability status, compatibility and configuration discoverable in the dashboard.
- [ ] Establish extension boundaries that prohibit arbitrary host shell execution, unrestricted filesystem access or implicit privilege escalation.
- [ ] Treat future Discord, YouTube and additional OBS/platform integrations as separate planned capabilities requiring their own implementation and acceptance tests; do not imply they are included in V1.1 merely because the architecture supports extension.

## Priority and delivery order

The recommended delivery order is:

1. **Critical foundation:** backup/restore, diagnostics/troubleshooting, central permissions and emergency stop.
2. **High-value operator controls:** configuration profiles, hardware detection/optimisation, capability manager and first-time setup wizard.
3. **Configuration quality:** prompt laboratory and update/migration manager.
4. **Longer-term visibility and extensibility:** privacy-preserving analytics and modular capability architecture.

Dependencies should be respected: establish reliable settings/schema and backup/restore foundations before profile import/export or automated migrations; establish permission boundaries before adding more external capabilities; build diagnostics alongside each subsystem rather than postponing all diagnostics to the end.

## V1.1 validation and acceptance

- [ ] Add unit/API tests for every new setting, validation boundary, persistence path, migration and reset behaviour.
- [ ] Add UI tests for visibility, control interaction, help text, save/apply feedback and responsive layout.
- [ ] Test configuration export/import, secret redaction and backward compatibility using representative existing configurations.
- [ ] Test CPU-only configuration on supported hardware.
- [ ] Test GPU selection/offload on supported hardware, including unavailable GPU, invalid layer count and fallback behaviour.
- [ ] Verify llama.cpp-only setting changes do not unnecessarily restart the backend or interrupt unrelated services.
- [ ] Test model switching, download cancellation/resume, integrity failures and missing/invalid model recovery without deleting persistent volumes.
- [ ] Test character-description editing, prompt preview, persistence, rollback and protection of core identity/safety instructions.
- [ ] Test Twitch/Streamer.bot credentials, connection settings, event selections, command configuration and action safety.
- [ ] Test memory retention, per-viewer isolation, owner deletion and privacy controls after configuration changes.
- [ ] Test AI parameter validation, model-specific limits and effective-value diagnostics.
- [ ] Test authentication/token rotation, LAN access boundaries and secret handling.
- [ ] Perform desktop and mobile browser acceptance for every configuration section.
- [ ] Complete a documented end-to-end setup using the dashboard on a clean test installation, without manually editing application configuration files.
- [ ] Complete an upgrade test from the existing installation, preserving current settings, data, models and working deployment.
- [ ] Run the full isolated test suite and report exact discovered/passed/failed/skipped counts.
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

**Release note:** V1.1 is under active development on `develop`. These changes are not in `main` and have not been deployed; the current production bot, running containers, persistent volumes and model files remain untouched.
