# Number 5 — Version 1.1 Roadmap

**Status:** Proposed scope — planning only.  
**Target:** Make normal application setup and supported runtime configuration manageable from the dashboard, without requiring routine edits to `.env`, JSON, Python files or Docker Compose.  
**Repository:** `fabianvdbussche-star/Ollama-streamerbot-interface`  
**Policy:** This roadmap adds planned work; none of the items below are claimed as implemented or validated. Do not use GitHub Actions.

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

**Planning note:** This is a proposed V1.1 scope document. It does not change the current V1 implementation, production deployment, running containers, persistent volumes or model files.
