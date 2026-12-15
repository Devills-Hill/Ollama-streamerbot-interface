# Settings and setup inventory

This document is the review reference for the dashboard's supported configuration surface. The authenticated **System → Complete supported settings inventory** endpoint is generated directly from `SAFE_SETTINGS`, so adding a persisted application setting automatically adds it to the UI inventory. Dedicated controls remain authoritative where raw editing would be confusing or unsafe.

## Application settings

| Setting key | Category | Type | Dashboard control / behaviour |
|---|---|---:|---|
| `bot_login` | Streamer.bot | text | Streamer.bot tab; reconnect required |
| `stream_url` | Streamer.bot | text | Streamer.bot tab; validated URL; reconnect required |
| `stream_events_json` | Streamer.bot events | JSON string | Read-only in advanced inventory; managed by event subscription selectors |
| `event_response_events_json` | Streamer.bot events | JSON string | Read-only in advanced inventory; managed by event reaction selectors |
| `send_platform` | Chat output | enum | Streamer.bot tab; Twitch, YouTube or Kick |
| `chat_output_enabled` | Permissions | boolean | Central permissions |
| `inference_timeout` | Inference | number | Model/inference settings; 5–120 seconds |
| `model` | Model | text | Model manager / selected llama.cpp model |
| `custom_instructions` | Character | text | Personality tab; owner instructions remain subordinate to protected identity and safety |
| `personality_state` | Personality | enum | Personality tab |
| `personality_preset` | Personality | enum | Personality tab |
| `personality_intensity` | Personality | integer | Personality tab; 0–100 |
| `trait_curiosity` | Personality | integer | Personality tab; 0–100 |
| `trait_humour` | Personality | integer | Personality tab; 0–100 |
| `trait_enthusiasm` | Personality | integer | Personality tab; 0–100 |
| `trait_sarcasm` | Personality | integer | Personality tab; 0–100 |
| `trait_friendliness` | Personality | integer | Personality tab; 0–100 |
| `trait_eccentricity` | Personality | integer | Personality tab; 0–100 |
| `response_length` | Personality | enum | Personality tab |
| `humour_level` | Personality | integer | Personality tab; 0–100 |
| `temperature` | Inference | number | Model/inference settings; 0–2 |
| `top_p` | Inference | number | Model/inference settings; greater than 0 and at most 1 |
| `top_k` | Inference | integer | Model/inference settings; 0–1000 |
| `repeat_penalty` | Inference | number | Model/inference settings; 0.5–2 |
| `num_ctx` | Inference | integer | Model/inference settings; model/context validation applies |
| `num_predict` | Inference | integer | Model/inference settings; 1–8192 |
| `context_messages` | Conversation context | integer | Advanced settings; 0–200 |
| `max_pending_replies` | Queue | integer | Advanced settings; 1–1000 |
| `deduplicate_events` | Streamer.bot events | boolean | Event controls |
| `event_dedup_window_seconds` | Streamer.bot events | integer | Advanced settings; 1–3600 |
| `stream_memory_enabled` | Stream memory | boolean | Memory tab |
| `stream_memory_max_topics` | Stream memory | integer | Memory tab; 1–50 |
| `event_reactions_enabled` | Event reactions | boolean | Streamer.bot / Central Permissions |
| `offline_mode` | Offline testing | boolean | System tab; suppresses outbound chat/actions while retaining local preview |
| `event_reaction_cooldown_seconds` | Event reactions | integer | Advanced settings; 1–86400 |
| `event_reaction_max_per_hour` | Event reactions | integer | Advanced settings; 0–60 |
| `proactive_quiet_period_seconds` | Proactive behaviour | integer | Advanced settings; 60–86400 |
| `proactive_cooldown_seconds` | Proactive behaviour | integer | Advanced settings; 60–86400 |
| `proactive_max_per_hour` | Proactive behaviour | integer | Advanced settings; 0–12 |
| `viewer_memory_enabled` | Viewer memory | boolean | Memory tab |
| `viewer_memory_retention_days` | Viewer memory | integer | Memory tab; 0–3650 |
| `action_execution_enabled` | External actions | boolean | Central Permissions; disabled by default |
| `action_allowlist_json` | External actions | JSON string | Read-only in advanced inventory; managed through discovered-action add/remove controls in Streamer.bot tab |
| `action_cooldown_seconds` | External actions | integer | Advanced settings; 1–3600 |
| `proactive_enabled` | Proactive behaviour | boolean | Central Permissions / Personality |
| `usage_analytics_enabled` | Analytics/privacy | boolean | System analytics; opt-in and off by default |

Types, effective defaults and supported enum values are served from the backend schema at runtime. The API validates values on write and again when persisted settings are loaded. The generic editor compares against the effective default, preserves unrelated settings, supports reset-to-runtime-default, and reports reconnect/restart requirements. The event-subscription JSON fields are intentionally not raw-editable in the inventory.

## Other dashboard-managed configuration

| Area | Supported controls |
|---|---|
| Inference hardware | Automatic/Manual mode, backend selection, CPU threads, GPU layers, context size and parallel inference slots (1–4, default 1); hardware detection, selected-GGUF context limit checks, desired/applied state and controlled llama-only apply |
| Model lifecycle | Discover/search GGUF repositories, inspect local GGUF metadata, download/resume/cancel, integrity validation, select model, protect active model, remove only an inactive confirmed GGUF file; per-model sampling/context overrides are stored separately and context-bounded |
| Character identity | Display name, descriptions, backstory, voice/style, vocabulary, catchphrases, avoid-list, likes/dislikes/interests, boundaries and example conversations; bounded version history and restore |
| Configuration profiles | Built-in and owner profiles; settings, hardware, character profile and per-model inference overrides; preview, apply, import/export, duplicate, rename and delete |
| Backups | On-demand and scheduled application-data backups, verified inventory/inspection, retention and guarded restore with a pre-restore checkpoint |
| Setup | Resumable first-run/recovery wizard and preflight status |
| Capabilities | Read-only versioned capability catalogue, dependencies, health and permission scope |
| Diagnostics | Read-only health, resource and sanitized recent-error report |
| Prompt laboratory | Saved drafts, bounded version history, effective prompt, local inference preview and sequential A/B comparison |
| Permissions | Chat, event reactions, actions, proactive output, memory writes, Offline Test Mode and persistent emergency stop |
| Security | Dashboard token rotation (unless environment-managed), optional IPv4/IPv6 CIDR allowlist with current-client lockout prevention, and host-firewall guidance |
| Updates/migrations | Installed build metadata, versioned additive data migration status, verified pre-update checkpoint; remote release checks remain disabled until a private-repository release source is authenticated |
| Analytics | Opt-in aggregate counts, selectable 7/14/30-day trends, CSV export, 30-day retention and confirmed deletion |

## Secrets and externally managed values

The following must not be exposed as ordinary editable settings or included in configuration exports:

- `WEB_UI_TOKEN` when supplied through the environment; otherwise the owner-only `/data/web-ui-token` file is used. The dashboard can rotate the file-backed token; environment-managed tokens must be rotated through the deployment secret source.
- Streamer.bot WebSocket password/authentication material and any private Twitch/platform credentials. These remain server-side environment/deployment secrets.
- API bearer tokens, authorization headers and other secret-bearing URL/query parameters.

## Derived/read-only status

CPU/GPU/RAM/VRAM detection, model GGUF metadata and declared context limits, model readiness, inference service health, Streamer.bot reachability/capability discovery, runtime connection state, current resource use, backup integrity, update build metadata and migration status are displayed as derived/read-only status. They are not editable configuration values.

## Host/container infrastructure — intentionally outside the dashboard

Host OS/kernel/BIOS changes, NVIDIA driver installation, CUDA toolkit installation, Docker daemon configuration, Compose topology/privileges/mounts, named volume lifecycle, physical GPU selection/driver binding, host firewall/router mutation and arbitrary host shell commands remain operator-managed infrastructure. The dashboard may explain these dependencies and report detected state; it must not imply it can safely mutate them.

## Maintenance rule

Whenever a new setting, environment variable, persisted field, startup option or integration prerequisite is introduced:

1. Classify it as application-editable, advanced, secret, derived/read-only or host/container infrastructure.
2. Add or update the backend schema and this inventory.
3. Ensure the dashboard exposes it in the appropriate dedicated control or generated settings inventory.
4. Add validation and regression coverage.
5. Update `ROADMAP_V1.1.md` and the main roadmap.
