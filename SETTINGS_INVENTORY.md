# Settings and setup inventory

This document is the review reference for the dashboard's supported configuration surface. The authenticated **System → Complete supported settings inventory** endpoint is generated directly from `SAFE_SETTINGS`, so adding a persisted application setting automatically adds it to the UI inventory. Dedicated controls remain authoritative where raw editing would be confusing or unsafe.

## Advanced inventory help contract

The live inventory is generated from all 49 supported application-setting keys. Each entry supplies a human-readable label, exact key, plain-language purpose, category-specific impact explanation, a practical example of when to change it, backend-defined apply timing, runtime default, value bounds/options, and restart dependency where applicable. Dedicated-owner settings remain read-only in this fallback editor and link to their canonical workspace. Runtime defaults describe application behaviour; they are not universal recommendations. The UI intentionally keeps these concepts separate so an operator can distinguish the stored default, current saved value, expected impact and apply boundary.

The help metadata is grouped by privacy, safety/output, event handling, inference, personality, proactive behaviour, connections and chat-output routing. Search indexes purpose and impact text in addition to setting names, allowing discovery by task or expected effect.

## Application settings

| Setting key | Category | Type | Dashboard control / behaviour |
|---|---|---:|---|
| `bot_login` | Native Twitch identity | text | Legacy bot identity field; Twitch broadcaster identity is resolved from the connected OAuth account |
| `obs_websocket_host` | OBS connection | text | Stream → Connections; blank disables OBS reconciliation unless an environment fallback is configured |
| `obs_websocket_port` | OBS connection | integer | Stream → Connections; 1–65535, default 4455 |
| `stream_url` | Retired connection field | text | Legacy field; native Twitch connectivity is managed through Twitch OAuth and EventSub |
| `stream_events_json` | Native Twitch events | JSON string | Read-only in advanced inventory; managed by native Twitch event subscription selectors |
| `event_response_events_json` | Native Twitch events | JSON string | Read-only in advanced inventory; managed by native Twitch event reaction selectors |
| `event_reaction_guidance_json` | Event reaction guidance | JSON string | Read-only in advanced inventory; managed by Stream → Events & reactions selectors and guidance editor |
| `event_reaction_cooldowns_json` | Event reaction cooldowns | JSON string | Read-only in advanced inventory; managed by Stream → Events & reactions per-event cooldown editor |
| `send_platform` | Chat output | enum | Stream → Connections; Twitch, YouTube or Kick |
| `chat_output_enabled` | Permissions | boolean | Central permissions |
| `consent_prompts_enabled` | Consent and privacy | boolean | Companion → Personality & response defaults; controls unsolicited consent reminders across chat replies, event reactions and proactive messages; off by default and does not disable privacy protections or safety boundaries. |
| `inference_timeout` | Inference | number | Models & hardware → Hardware & inference settings; 5–120 seconds |
| `model` | Model | text | Models & hardware → Downloaded models / selected llama.cpp model |
| `custom_instructions` | Character guidance | text | Companion → Character identity; additional owner-written guidance alongside the character profile. Core identity and safety rules remain protected. |
| `personality_state` | Personality | enum | Companion → Personality & response defaults |
| `personality_preset` | Personality | enum | Companion → Personality & response defaults |
| `personality_intensity` | Personality | integer | Companion → Personality & response defaults; 0–100 |
| `trait_curiosity` | Personality | integer | Companion → Personality & response defaults; 0–100 |
| `trait_humour` | Personality | integer | Companion → Personality & response defaults; 0–100 |
| `trait_enthusiasm` | Personality | integer | Companion → Personality & response defaults; 0–100 |
| `trait_sarcasm` | Personality | integer | Companion → Personality & response defaults; 0–100 |
| `trait_friendliness` | Personality | integer | Companion → Personality & response defaults; 0–100 |
| `trait_eccentricity` | Personality | integer | Companion → Personality & response defaults; 0–100 |
| `response_length` | Personality | enum | Companion → Personality & response defaults |
| `humour_level` | Personality | integer | Companion → Personality & response defaults; 0–100 |
| `temperature` | Global response generation | number | Companion → Personality & response defaults (global default); 0–2. Per-model value is a separate optional override. |
| `top_p` | Global response generation | number | Companion → Personality & response defaults (global default); greater than 0 and at most 1. Per-model value is a separate optional override. |
| `top_k` | Global response generation | integer | Companion → Personality & response defaults (global default); 0–1000. Per-model value is a separate optional override. |
| `repeat_penalty` | Global response generation | number | Companion → Personality & response defaults (global default); 0.5–2. Per-model value is a separate optional override. |
| `num_ctx` | Model suitability | integer | Companion → Personality & response defaults; legacy model-suitability context target used for model search and compatibility checks. It is not the active llama.cpp context capacity, which is separately owned by Models & hardware → Hardware & inference. |
| `num_predict` | Global response generation | integer | Companion → Personality & response defaults (global reply-token default); 1–8192. Per-model value is a separate optional override. |
| `context_messages` | Conversation context | integer | Companion → Personality & response defaults; 0–200 recent messages included in response context |
| `max_pending_replies` | Queue | integer | Companion → Personality & response defaults; 1–1000 queued replies |
| `deduplicate_events` | Native Twitch events | boolean | Stream → Events & reactions; repeated-event filtering |
| `event_dedup_window_seconds` | Event deduplication | integer | Stream → Events & reactions; 1–3600. |
| `stream_memory_enabled` | Stream memory permission | boolean | Safety & permissions → Central permissions; master permission for temporary stream memory |
| `stream_memory_max_topics` | Stream memory | integer | Stream → Events & reactions; 1–50 temporary topic summaries for the current stream. |
| `event_reactions_enabled` | Event reactions | boolean | Safety & permissions → Central permissions is the canonical master enable/disable control; Stream → Events & reactions configures individual event subscriptions |
| `offline_mode` | Offline testing | boolean | Safety & permissions → Offline Test Mode; suppresses outbound chat/actions while retaining local preview |
| `proactive_quiet_period_seconds` | Proactive behaviour | integer | Stream → Events & reactions; 60–86400. |
| `proactive_cooldown_seconds` | Proactive behaviour | integer | Stream → Events & reactions; 60–86400. |
| `proactive_max_per_hour` | Proactive behaviour | integer | Stream → Events & reactions; 0–12. |
| `viewer_memory_enabled` | Viewer memory permission | boolean | Safety & permissions → Central permissions; master permission for viewer-memory writes |
| `viewer_memory_retention_days` | Viewer memory retention | integer | Companion → Viewer profile editor; inactivity expiry for owner-managed viewer profiles and conversation context. |
| `action_execution_enabled` | External actions | boolean | Central Permissions; disabled by default |
| `action_allowlist_json` | External actions | JSON string | Read-only in advanced inventory; managed through discovered-action add/remove controls in Stream → Guarded actions |
| `action_cooldown_seconds` | External actions | integer | Stream → Guarded actions; 1–3600. |
| `proactive_enabled` | Proactive behaviour | boolean | Safety & permissions → Central permissions is the canonical enable/disable control; Companion → Personality controls behaviour style only |
| `usage_analytics_enabled` | Analytics/privacy | boolean | System analytics; opt-in and off by default |

Types, effective defaults and supported enum values are served from the backend schema at runtime. The API validates values on write and again when persisted settings are loaded. The generic editor compares against the effective default, preserves unrelated settings, supports reset-to-runtime-default, and reports the exact apply timing (next inference/event/message/memory/action, model reload, llama-only apply or chatbot runtime restart). The event-subscription JSON fields are intentionally not raw-editable in the inventory.

## Other dashboard-managed configuration

| Area | Supported controls |
|---|---|
| Inference hardware | Automatic/Manual mode, backend selection, CPU threads, GPU layers, context size and parallel inference slots (1–4, default 1); hardware detection, selected-GGUF context limit checks, desired/applied state and controlled llama-only apply |
| Model lifecycle | Discover/search GGUF repositories, inspect local GGUF metadata, download/resume/cancel, integrity validation, select model, protect active model, remove only an inactive confirmed GGUF file; per-model sampling/context/output-token/timeout overrides are stored separately; blank fields inherit global defaults and model context remains metadata-bounded |
| Character identity | Display name, descriptions, backstory, voice/style, vocabulary, catchphrases, avoid-list, likes/dislikes/interests, boundaries and example conversations; bounded version history and restore |
| Configuration profiles | Built-in and owner profiles; settings, hardware, character profile and per-model inference overrides; preview, apply, import/export, duplicate, rename and delete |
| Backups | On-demand and scheduled application-data backups, verified inventory/inspection, retention and guarded restore with a pre-restore checkpoint |
| Setup | Resumable first-run/recovery wizard and preflight status |
| Capabilities | Read-only versioned capability catalogue, dependencies, health and permission scope |
| Diagnostics | Read-only health, resource and sanitized recent-error report |
| Prompt laboratory | Saved drafts, bounded version history, effective prompt, local inference preview and sequential A/B comparison |

Prompt laboratory editing state: draft loading and version restore protect unsaved edits with confirmation; saving/updating records a new version, and preview output/sample messages remain transient.

## Per-model inference override fields

The Model inference overrides editor supports exactly the following optional fields. Bounds are enforced by the backend schema in `model_parameters.py`; a blank field removes that model-specific override and inherits the corresponding global setting.

| Field | Supported range | Meaning |
|---|---:|---|
| `temperature` | 0–2 | Sampling randomness; lower values are more constrained, while higher values allow more variation. |
| `top_p` | Greater than 0 and up to 1 | Nucleus-sampling probability threshold; lower values narrow the candidate token pool. |
| `top_k` | 0–1000 | Maximum candidate-token count; 0 leaves top-k filtering disabled. |
| `repeat_penalty` | 0.5–2 | Penalty applied to repeated tokens; values around 1 leave repetition unpenalised. |
| `num_ctx` | 256–131072 | Model context capacity in tokens; the saved value cannot exceed the selected GGUF's declared context limit. |
| `num_predict` | 1–8192 | Maximum generated tokens for a response. |
| `inference_timeout` | 5–120 seconds | Maximum inference wait for a response before timing out. |

These are validation bounds, not universal recommended values. Start with inherited global settings unless a particular model demonstrates a repeatable need for a per-model adjustment; change one parameter at a time so its effect can be evaluated.
| Permissions | Chat, event reactions, actions, proactive output, memory writes, Offline Test Mode and persistent emergency stop |
| Security | Dashboard token rotation (unless environment-managed), optional IPv4/IPv6 CIDR allowlist with current-client lockout prevention, and host-firewall guidance |
| Updates/migrations | Installed build metadata, versioned additive data migration status, verified pre-update checkpoint; remote release checks remain disabled until a private-repository release source is authenticated |
| Analytics | Opt-in aggregate counts, selectable 7/14/30-day trends, CSV export, 30-day retention and confirmed deletion |

## Environment variables, startup options and setup prerequisites

The following deployment inputs were reconciled against `.env.example`, `docker-compose.yml`, the Dockerfile and the host-side startup/apply scripts. They are intentionally not generic dashboard settings: they either define deployment topology, secrets, host hardware binding, or values consumed only during container startup/recreation.

| Variable / input | Classification | Owner-facing treatment |
|---|---|---|
| Retired external Streamer.bot credentials | Removed integration | No external Streamer.bot credential is consumed by the supported application. Remove obsolete values from private deployment environments. |
| `OBS_WEBSOCKET_HOST`, `OBS_WEBSOCKET_PORT`, `OBS_WEBSOCKET_PASSWORD` | Optional legacy/deployment fallback | Normal configuration belongs in Stream → Connections. Dashboard host/port values and the separately stored OBS password take precedence; environment values remain available for existing deployments and emergency operator overrides. |
| `WEB_UI_TOKEN` | Secret | Environment-managed token is rotated at its deployment secret source; otherwise the dashboard manages its protected token file. |
| `NVIDIA_GPU_UUID` | Host hardware binding | Required host-side GPU selection; startup preflight verifies the configured RTX 2070 SUPER. Not a dashboard-editable setting. |
| `NVIDIA_GPU_NAME`, `NVIDIA_GPU_MEMORY_MB` | Derived/read-only | Populated by host preflight and consumed for hardware reporting/recommendations. |
| `MODEL_FILE`, `LLAMA_MODEL` | Startup compatibility/fallback | Used by host startup to recover/select a model when no dashboard selection exists. Normal model selection belongs in Model Manager. |
| `LLAMA_CONTEXT_SIZE`, `LLAMA_THREADS`, `LLAMA_GPU_LAYERS`, `LLAMA_PARALLEL` | Startup/apply inputs | Consumed by the Compose llama.cpp command; dashboard hardware settings are persisted in `/data` and the controlled host helper translates them into these runtime inputs. |
| Retired external Streamer.bot host/port | Removed integration | No backend-to-external Streamer.bot network route or WebSocket client connection is supported. Remove obsolete values from deployment environments. |
| `WEB_PORT`, `WEB_HOST` | Host/container network binding | Host-published dashboard port and process bind address; require an operator-controlled deployment change. |
| `WEB_AUTH_MODE` | Deployment security policy | Selects LAN or token authentication policy at process startup; the active mode is shown read-only in the dashboard. Changing it requires a private deployment-environment update and backend recreation; it is not dynamically editable. |
| `CHAT_HISTORY_MAX_BYTES`, `CHAT_HISTORY_RETENTION_DAYS` | Deployment transcript policy | Documented in the deployment guide and passed by Compose; changes require container recreation. Not generic browser-editable settings. |
| `APP_DATA_DIR`, `MODEL_DIR` | Fixed storage mount paths | Must remain aligned with the named-volume mounts; never expose as editable settings. |
| `LLAMA_BASE_URL` | Internal service routing | Fixed to the Compose-internal llama service; validated to the trusted internal hostname. Not a user-facing model setting. |
| `APP_VERSION`, `APP_BRANCH`, `APP_COMMIT` | Derived build metadata | Supplied by the host deployment script and displayed read-only in update/diagnostics status. |
| `LOG_LEVEL` | Operator diagnostics option | Optional process logging verbosity; deployment-managed, not part of bot behaviour. |
| `docker compose --profile inference`, GPU device reservation, named volumes and network declarations | Infrastructure/startup topology | Host/operator responsibility. No dashboard editing or arbitrary Compose generation is supported. |
| Docker Compose v2.20+, Docker Engine, NVIDIA Container Toolkit, `nvidia-smi`, validated GPU identity and a valid GGUF | Setup prerequisites | Checked or explained by host preflight/setup guidance; installation and host mutation remain operator responsibilities. |

Legacy values in `.env` may remain for compatibility, but a value is not a supported dashboard setting merely because Compose accepts it. The generated UI inventory is authoritative for persisted application settings; this table is authoritative for deployment inputs and their boundaries.

## Secrets and externally managed values

The following must not be exposed as ordinary editable settings or included in configuration exports:

- `WEB_UI_TOKEN` when supplied through the environment; otherwise the owner-only `/data/web-ui-token` file is used. The dashboard can rotate the file-backed token; environment-managed tokens must be rotated through the deployment secret source.
- Private Twitch OAuth credentials and other platform credentials remain server-side secrets. No external Streamer.bot authentication material is used.
- API bearer tokens, authorization headers and other secret-bearing URL/query parameters.

## Deployment environment variables

The repository's `.env.example`, Compose file and startup helpers use these deployment inputs. They are intentionally not treated as ordinary application settings; the dashboard manages supported inference values through the persistent hardware/model configuration and displays derived values where possible.

| Variable | Classification | Dashboard relationship |
|---|---|---|
| `MODEL_FILE` / legacy `LLAMA_MODEL` | Model fallback | Model Manager selection takes precedence; startup helper validates the GGUF in the persistent model volume |
| `LLAMA_THREADS` | Hardware fallback | Superseded by dashboard CPU-thread setting |
| `LLAMA_GPU_LAYERS` | Hardware fallback | Superseded by dashboard GPU-layer setting |
| `LLAMA_CONTEXT_SIZE` | Hardware fallback | Superseded by dashboard context setting and model metadata checks |
| `LLAMA_PARALLEL` | Hardware fallback | Superseded by dashboard parallel-slot setting (1–4) |
| `NVIDIA_GPU_UUID` | Physical hardware binding | Fixed host-selected GPU; dashboard reports it but does not change device binding |
| `NVIDIA_DRIVER_CAPABILITIES` | Container runtime | Fixed Compose GPU capability |
| `WEB_PORT` | Network deployment | Host port mapping; change through deployment/Compose, not the dashboard |
| `WEB_AUTH_MODE` | Authentication deployment | Selects token or LAN auth mode; deployment-managed |
| `WEB_UI_TOKEN` | Secret | Environment-managed bearer token; rotate at the secret source, not through the dashboard |
| Retired external Streamer.bot host/port | Removed integration | No integration routing values are supported. |
| Retired external Streamer.bot password | Removed integration | No external Streamer.bot password is read, stored, or exported by the supported runtime. |
| `DATA_DIR`, `MODEL_DIR` | Persistent storage paths | Fixed container mounts; never changed by the dashboard |
| `APP_VERSION`, `APP_BRANCH`, `APP_COMMIT` | Build metadata | Injected by the host update/startup process; read-only in Update Manager |

## Derived/read-only status

CPU/GPU/RAM/VRAM detection, model GGUF metadata and declared context limits, model readiness, inference service health, native Twitch provider health and capability discovery, runtime connection state, current resource use, backup integrity, update build metadata and migration status are displayed as derived/read-only status. They are not editable configuration values.

## Host/container infrastructure — intentionally outside the dashboard

Host OS/kernel/BIOS changes, NVIDIA driver installation, CUDA toolkit installation, Docker daemon configuration, Compose topology/privileges/mounts, named volume lifecycle, physical GPU selection/driver binding, host firewall/router mutation and arbitrary host shell commands remain operator-managed infrastructure. The dashboard may explain these dependencies and report detected state; it must not imply it can safely mutate them.

## Maintenance rule

Whenever a new setting, environment variable, persisted field, startup option or integration prerequisite is introduced:

1. Classify it as application-editable, advanced, secret, derived/read-only or host/container infrastructure.
2. Add or update the backend schema and this inventory.
3. Ensure the dashboard exposes it in the appropriate dedicated control or generated settings inventory.
4. Add validation and regression coverage.
5. Update `ROADMAP_V1.1.md` and the main roadmap.

## Retained compatibility identifiers — do not rename as cosmetic cleanup

The following names are historical implementation details with persisted-data or upgrade consequences. Their presence does not indicate that the retired desktop runtime remains supported:

- Docker named volumes `nr5-data` and `nr5-models`, plus the `nr5-internal` network: existing installations depend on these exact Compose resource names to retain application data and model files.
- Deployment state file `.nr5-deploy-state` and legacy container fallback `saint-nr5-web`: the deployment helper uses these to recover/roll back installations created under the former project identity.
- Persisted retired-provider URL and GPU-selection fields are migration-only compatibility inputs; they do not configure a runtime service and are not part of the active inference path. The `MODEL_FILE` startup selection and `LLAMA_MODEL` GGUF-filename fallback are different: `docker-up.sh` still honours them to recover existing GGUF installations, so they are active deployment compatibility inputs and must not be described as migration-only or removed without a coordinated model-selection migration. The Docker image/project identifiers and historical settings-directory fallback are compatibility identifiers.
- The retired `Johnny 5-inspired` personality value: imported values are normalised to the supported `Balanced companion` preset; the retired preset is not offered by the dashboard.
- Browser storage keys beginning with `nr5-`: retained so existing browser preferences are not silently discarded.
- `streamerbot_ai.py`: a notice-only retired entrypoint, not a compatibility runtime. `migrate-desktop.sh` is a one-time data importer only.

Change any of these only with an explicit, versioned migration that preserves existing volumes, deployment recovery state, settings and browser preferences.


## V1.2 workspace ownership note

The sidebar uses six goal-oriented workspaces: Dashboard, Companion, Stream, Models & hardware, Safety & permissions, and System. The locations above use those names. Where a feature has both a master permission and detailed configuration, the master permission is the canonical enable/disable owner; the feature workspace contains only its detailed selectors or behaviour settings. This distinction does not create a second editor for the master switch.

## Settings search metadata

Global settings search indexes each control's visible label, technical key/ID, associated `aria-describedby` / `aria-description` text, and optional `data-description`, `data-help`, and `data-search-terms` metadata. It also searches static explanatory text in workspace panels. It never reads live input values, including populated credentials, tokens, private URLs or other operator-entered configuration. Use the metadata attributes to add plain-language synonyms and concise help terms without creating another settings editor. Search results identify the owning workspace and destination panel. Inactive workspace panels remain searchable, while controls hidden within a panel and controls inside disabled fieldsets are excluded. This describes the search engine's supported inputs; per-control metadata coverage is still being populated.

## Response sampling recommended starting point

For a general chat-oriented starting point, operators may try temperature 0.7, Top P 0.9, Top K 40 and repeat penalty 1.1. This is optional tuning guidance aimed at varied but reasonably focused replies; it is not the runtime default, a performance optimisation, or a universal recommendation. Model families and prompts differ, so preserve working values and adjust one control at a time while comparing previews. Per-model overrides remain separate and blank values inherit global settings.

## Hardware and inference contextual help

The Models & hardware → Hardware and inference settings page is the canonical editor for host inference tuning. Its controls now explain:

- **Tuning policy:** Automatic populates hardware/model-aware values; Manual is for operator-managed tuning.
- **Inference mode:** chooses automatic backend selection or CPU-only; GPU assignment remains a separate control.
- **CPU threads:** CPU worker concurrency; higher values are not universally faster.
- **GPU layers:** model layers offloaded to selected GPUs. Automatic GGUF estimates and VRAM warnings use only the assigned devices’ reported VRAM, reserving at least 1536 MiB or 20% per selected device before combining remaining budgets; unassigned GPUs do not contribute. VRAM warnings are withheld when assigned-device inventory is incomplete or inference is CPU-only. This remains an estimate, not a fit guarantee; zero means no layer offload.
- **Context size:** token window, with increased memory cost and possible model-specific limits.
- **Parallel slots:** simultaneous inference capacity, trading concurrency against shared resources; default 1.

These controls are saved as desired settings and take effect only after the inference apply operation recreates llama.cpp. The selected GPU list remains separately responsible for device visibility. Model-specific inference overrides remain owned by Models & hardware → Model inference overrides; this help does not introduce duplicate editors.


### V1.2 per-model inference ownership and inheritance

The **Models & hardware → Model inference overrides** panel is the sole editor for model-specific temperature, Top P, Top K, repeat penalty, context target, maximum generated tokens and inference timeout. Blank fields inherit the corresponding global value; clearing overrides restores inheritance. These values affect the selected model on the next inference. The **Models & hardware → Hardware & inference settings** panel remains the sole editor for server-wide backend/device allocation, CPU threads, GPU layers, context capacity and parallel slots; changing those settings requires the controlled llama.cpp apply. The model-specific context value is bounded by GGUF metadata and does not replace server-wide context allocation.


### V1.2 permission editor save state

Safety & permissions → Central permissions and outbound controls is the sole editor for the six master permission switches. Edits are local until saved; the panel identifies unsaved changes, prevents accidental refresh-discard without confirmation, retains edits after failed saves/reads, and confirms a successful save with a fresh read of effective permissions. Event-specific selectors, action allowlist details, Offline Test Mode and Emergency Stop remain owned by their dedicated panels.


### V1.2 OBS connection editor state

Stream → Connection settings → OBS WebSocket connection is the canonical editor for OBS host, port and dashboard-stored password. Host/port and password are saved through separate backend operations; the editor reports partial progress honestly if a later credential or reconciliation step fails. A blank password preserves the existing credential. After host/port or credential saves, the editor requests a one-time OBS stream-state reconciliation when the chatbot runtime is connected; while disconnected, the saved settings are consumed on the next native Twitch connection or reconnection. Refresh confirms before discarding dirty host/port/password input and retains editor contents if loading fails. Test connection uses the current editor values without saving them. The OBS connection test is diagnostic only and does not change OBS or stream state.


### V1.2 active character editor save state

Companion → Character identity editor is the canonical editor for the active model-independent character profile. The editor tracks changes across all profile fields, disables Save when clean, and confirms before refresh or loading a different saved character discards edits. Failed profile loads retain the existing editor contents. Saving the active profile and updating an optional selected library copy are separate operations; if the active save succeeds but the library update fails, the UI reports that partial success rather than claiming the active profile was not saved.


### V1.2 persistent curiosity editor state

Companion → Persistent curiosity & open interests is the sole editor for owner-curated continuity cards. Edits remain local until saved; the panel disables Save when unchanged, confirms before reload/reset discards unsaved work, retains the current editor contents on failed reads, and validates save/reset responses before presenting a clean state.

### V1.2 viewer profile editor ownership and save state

Companion → Viewer profile editor is the canonical editor for owner-authored viewer notes keyed by numeric Twitch user ID. Saved records can be selected and loaded into the editor; edits remain local until saved. The editor tracks dirty state, confirms before refreshing or switching profiles over unsaved changes, validates numeric IDs and distinguishes confirmed save/delete operations from failures. Retained conversation digests, timeline and fact provenance remain separate read-only/history workflows, not duplicate editors for the same notes.

### V1.2 retained viewer-history request consistency

Companion → Long-term conversation digests, Viewer conversation timeline and Viewer profile facts & source provenance remain inspection/history surfaces, not competing editors. Each view uses latest-request-wins handling so an older overlapping response cannot replace newer results; failed refreshes preserve the last displayed data. Functional race-condition validation remains deferred.


### V1.2 viewer deletion scope

The Companion viewer delete control removes the owner-managed viewer profile and associated viewer-memory record through the viewer-record DELETE endpoint. The UI distinguishes that record from separately retained conversation timeline and long-term digest history; do not imply deleting the profile also erases those separate history stores. After confirmed API success, remove the deleted ID from the local saved-profile cache/selector and clear the active editor when it targets that ID. Server-side deletion scope and retention behaviour still require functional verification.


## Host resource telemetry source and freshness

Dashboard CPU utilisation and DRAM usage are collected by the isolated host GPU-monitor service from the host `/proc/stat` and `/proc/meminfo` mounts, not inferred from the backend container's cgroup usage. CPU and memory sampling are independent: a failure reading one source must not suppress the other metric. Each metric reports its own `live`, `stale`, `warming_up` or `unavailable` state; stale values retain their last sample timestamp and age rather than being presented as current. GPU telemetry snapshot freshness is not a substitute for per-metric freshness. These are derived/read-only host measurements, not dashboard-editable settings.


### Host telemetry API contract

The backend allowlists host CPU and DRAM percentage/size fields and only the `live`, `stale`, `warming_up` and `unavailable` metric states. It validates numeric ranges, finite values, sample ages and timestamps; unknown collector fields are not forwarded. Missing system metrics are returned as unavailable rather than omitted. The host collector remains the source of truth; backend validation does not infer or fabricate missing measurements.


### V1.2 per-model inference editor save state

Models & hardware → Model inference overrides now distinguishes saved values from local edits. Save is disabled until a loaded editor has changes; reloading confirms before discarding them; failed reads/saves retain the current editor; and edits made while a load/save is in flight are not overwritten. Clear overrides is an explicit confirmed operation and is considered complete only after the API confirms an empty override set. Blank fields continue to inherit global inference settings.


### V1.2 automatic backup schedule editor save state

System → Backup centre owns automatic backup scheduling. The editor tracks the saved enabled/frequency/retention values, disables unchanged saves, confirms before refresh discards edits, preserves edits across in-flight requests, and only reports persistence after the API confirms the exact submitted values. Backup-list refresh is ancillary and cannot change the schedule-save result. Scheduler cadence and verified-backup retention semantics are unchanged.


### V1.2 configuration profile editor ownership and save/apply state

System → Configuration profiles is the sole editor for named operating-configuration snapshots. “Save current settings as new” and “Update from current settings” capture the current application configuration; they do not persist edits made only in the import/export JSON text area. Import JSON is the explicit operation that creates a saved profile from JSON. The profile name/JSON editor tracks local unsaved drafts and confirms before refresh, reload, selection changes, duplicate/update/export or delete replaces those drafts. Applying a saved profile is a separate operation: preview shows the changes, explicit confirmation applies the saved snapshot to current settings and marks it active, and no service is restarted automatically. The configuration overview is read-only and reflects the resulting saved configuration after refresh. Functional validation remains deferred.


### V1.2 global settings search coverage

The header-level **Search settings and controls** is a cross-workspace discovery tool, not a separate settings editor. It indexes all workspace panels, including panels hidden because another workspace is currently selected, while excluding controls that are genuinely hidden or disabled inside their panel. Results route to the existing canonical panel and focus the selected control; advanced-only destinations reveal Advanced mode. It must not create duplicate setting controls or ownership. Search behaviour has only received static source review; keyboard, screen-reader and browser validation remain deferred.


### V1.2 Stream editor save ownership

Stream → Events & reactions has two independent save scopes. **Save event subscriptions & reactions** owns `stream_events_json`, `event_response_events_json`, `event_reaction_guidance_json` and `event_reaction_cooldowns_json`; subscription changes apply after runtime reconnect. **Save stream safeguards & proactive limits** owns event deduplication, its time window, temporary stream-topic capacity and proactive quiet/cooldown/hourly limits. These values are no longer submitted by the broad connection/runtime save action, preventing an unrelated editor snapshot from overwriting them. The master proactive and event-reaction enable switches remain in Safety & permissions.


### V1.2 Stream editor unsaved-state protection

The event subscriptions/reactions and stream safeguards/proactive settings each track an independent saved baseline. Save is disabled when the editor is clean; edits update an accessible unsaved status; failed saves leave the editor dirty; and a successful in-flight save accepts only the submitted snapshot, so edits made while the request is pending remain unsaved. Event catalog controls notify the event editor when On, React, reaction guidance or per-event cooldown changes. Stream behaviour values are validated against their UI bounds before persistence. Functional validation remains deferred.


### V1.2 guarded external Streamer.bot action editor save state

Stream → native Actions is the sole editor for the exact action-ID allowlist and per-action cooldown. The editor distinguishes saved from unsaved changes, disables unchanged saves, validates non-empty IDs and the 1–3600 second cooldown range, and retains edits across in-flight saves and failures. The global permission to execute external actions remains separately owned by Safety & permissions; saving an allowlist does not enable execution.


### V1.2 Companion response-default save ownership
The Personality & response defaults editor is the canonical save path for the consent-prompt preference, personality traits, global response-generation defaults (`temperature`, `top_p`, `top_k`, `repeat_penalty`, `num_ctx` legacy model-suitability target and `num_predict`), conversation context and pending-reply queue limits. Its saved baseline covers every editor control; dirty-state feedback disables no-op saves, numeric values are range/integer validated, and saves submit an optimistic expected-values snapshot. A confirmed response advances only the submitted snapshot, leaving newer in-flight edits unsaved. A stale `409` or uncertain submitted outcome performs canonical settings read-back without replacing the live draft; an unavailable read-back marks the baseline unknown and blocks another save until refresh. Personality preview is a separate, unsaved operation and is mutually exclusive with saving. The Stream → Connections save path is restricted to bot identity, native Twitch connection and chat output platform; it no longer submits global response-generation values. Per-model overrides remain in their separate editor. The legacy model identifier is saved separately in Models & hardware → Downloaded models; the selected GGUF remains controlled by the model-library Set as active model operation. The global inference request timeout is saved separately in Models & hardware → Hardware & inference settings.

The obsolete broad runtime-save button has been removed; Stream → Connections is the sole save location for bot login, native Twitch connection and chat output platform.\n

### V1.2 legacy cross-workspace defaults reset removal

Removed the old external Streamer.bot “Restore defaults” action because its single bulk request reset values owned by multiple workspaces: Companion response defaults, inference timeout and conversation/queue controls, and Stream safeguards. It could bypass each editor’s saved baseline and report a reset without updating those editors’ state. Defaults must instead be restored through the canonical owner for each setting. The ownership audit remains open for other legacy controls; model identifier, inference timeout, conversation context and pending-reply queue now have explicit owners. Do not reintroduce a combined reset action. Static source review only; functional validation remains deferred.


### V1.2 Companion conversation and queue defaults

Companion → Personality & response defaults is also the canonical editor for `context_messages` and `max_pending_replies`. Conversation context is bounded to 0–200 recent messages; pending reply capacity is bounded to 1–1000 queued replies. Both participate in the editor’s saved baseline, unsaved feedback and submitted-snapshot handling, and are saved with the Companion response defaults. The model identifier and inference timeout have since been moved to their canonical Models & hardware editors.


### V1.2 model identifier and global inference timeout ownership

- `model` (optional llama-server model identifier) is now saved only in Models & hardware → Downloaded models. It is distinct from the selected GGUF file path; use Set as active model to change the GGUF that the server loads on its controlled update.
- `inference_timeout` (5–120 seconds) is now saved only in Models & hardware → Hardware & inference settings. It governs backend request wait time and applies to subsequent inference requests; it does not alter llama.cpp hardware allocation or require a llama-server restart.
- Both controls have dedicated save actions and independent dirty-state feedback. The Companion personality editor no longer visually groups these global model/service controls with personality and response-generation defaults. Prompt Laboratory no longer edits or persists these global controls; previews use the saved global model identifier and request timeout.


### V1.2 canonical ownership reconciliation — December 18, 2026

The inventory now matches the active editor implementation: `context_messages` and `max_pending_replies` belong to Companion → Personality & response defaults, not Advanced settings; `stream_memory_enabled`, `viewer_memory_enabled`, `event_reactions_enabled` and `proactive_enabled` are master permission switches owned by Safety & permissions → Central permissions; `deduplicate_events` belongs to Stream → Events & reactions. Personality setting destinations use the current Personality & response defaults page name. This is a source-backed correction of the inventory, not completion of the full setting-by-setting ownership audit.

### V1.2 advanced settings save lifecycle

System → Advanced settings is the fallback editor only for settings without a dedicated owner. During a bulk save, its editable controls, search, refresh and save actions are disabled so the submitted snapshot cannot be overwritten by in-flight edits. A save response is shape-checked before being described as confirmed. A failed or unverifiable save retains the current draft and pending reset selections; the operator is instructed to refresh before retrying. After confirmed persistence, inventory refresh establishes the new saved baseline, while ancillary permission/profile/hardware/overview refreshes cannot turn a successful settings save into a reported failure. Dedicated-owner settings remain read-only with links to their canonical editors.


### V1.2 expanded Advanced workspace curation

Advanced mode also contains specialist per-model inference overrides, native Actions, read-only capability discovery, the capability manager, and long-term viewer digests/timeline. Basic mode retains downloaded-model selection, core event subscriptions, everyday character controls, central permissions and emergency stop. The mode changes visibility only; it does not change permissions, persisted values or data ownership.

### V1.2 Basic-mode curation

The default Basic presentation retains everyday personality/response controls, event subscriptions, downloaded-model management, central permissions and emergency stop. Advanced response sampling, model-suitability context and reply-queue tuning; Stream safeguards/proactive limits; manual CPU/GPU-layer/context/parallel-slot tuning; specialist per-model inference overrides; native Actions; read-only capability discovery; the capability manager; and long-term viewer digests/timeline are hidden until Advanced mode. Selecting Manual hardware tuning reveals Advanced mode. Global settings search still indexes these advanced controls and reveals Advanced when a result is selected. Actual llama.cpp context capacity remains owned by Models & hardware → Hardware & inference. This is presentation-only; setting keys and canonical save owners are unchanged.
