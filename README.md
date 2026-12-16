# LocalCast AI

The audit log is treated as untrusted persistent storage: symlinks and non-regular paths are rejected, active writes use no-follow file opening, and rotation validates its destination before replacement.

Viewer profile updates are validated against the shared profile schema before provenance reconciliation. Client-supplied provenance is discarded; the server remains the source of truth for fact history.

Viewer conversation digests obey the configured viewer-memory inactivity-retention period for reads and owner edits alike. An expired digest is removed before a pin, edit or delete operation can act on it.

LocalCast AI is a self-hosted streaming companion: local AI inference, Streamer.bot integration and owner-controlled operation. Configure the character, connect your streaming services and keep control of your data and runtime. The existing desktop app uses llama.cpp and Streamer.bot; the Docker-based browser deployment now includes the headless addressed-chat runtime and the core stream-context and optional chat-reaction features, with final live-instance verification still outstanding. The character identity, personality states, and prompt builder are extracted into a standalone, Tkinter-free `personality.py` domain module shared by the desktop chatbot. Persisted configuration and its validation live in `runtime_settings.py`, loopback-by-default llama.cpp request/response helpers with an explicit trusted Docker-service host allowlist live in `llama_runtime.py`, and Streamer.bot event-catalog, subscription, normalized event-envelope and Hello/authentication protocol helpers live in `streamerbot_protocol.py`. `streamerbot_connection.py` adds a UI-independent reconnecting WebSocket transport with challenge authentication, subscription restoration and normalized event callbacks and correlated request/response support. `viewer_memory.py` contains owner-curated viewer-note validation, stable Twitch-ID isolation, relevance-filtered profile context, conservative explicit-interest corrections, retention and deletion helpers. `viewer_conversation_memory.py` retrieves topically relevant older turns alongside the latest per-viewer exchanges, while preserving chronological order and exact-ID isolation. `headless_runtime.py` now orchestrates the Docker chatbot baseline: it starts/stops the reconnecting transport, tracks stream boundaries, accepts only addressed Twitch chat, generates with the shared character personality through llama.cpp, supplies the current chatter's display name as separate turn metadata, uses named channel history to distinguish speakers and track follow-up questions, discards stale replies and sends chat output through correlated Streamer.bot `SendMessage` requests. The authenticated web API and dashboard expose Start/Stop and live runtime diagnostics through a bearer-authenticated server-sent event stream. The browser deployment is now an operational headless chatbot: it supports bounded conversation history and optional anonymous stream-topic/event summaries. Outbound chat is restricted to explicit `@bot_login` mentions or event reactions whose global switch, exact source/event selection and category are enabled; it does not send unsolicited quiet-period/proactive messages. Replying to a bot message without mentioning it does not trigger a response. These controls sit alongside Streamer.bot capability discovery, editable subscriptions and guarded owner-triggered actions. The desktop chatbot composes the extracted domain modules through compatibility inheritance/adapters.

> **Current status:** Active development. The roadmap tracks implementation and remaining live-instance verification.

Owner-curated preferences are editable alongside a viewer's preferred name, interests and community jokes in the Memory tab. Changes are reconciled into the server-generated fact-provenance ledger, so replaced learned preferences are marked superseded rather than silently retained.

## Docker and browser dashboard (new deployment path)

The Docker deployment is being built as the replacement for the desktop installer. It avoids installing the application's Python dependencies on the host. GPU inference still requires a compatible existing NVIDIA driver and NVIDIA Container Toolkit; the project does not install or modify drivers.

### V1.1 operator controls

The System tab includes a complete supported-settings inventory with search, backend validation, bulk save and reset-to-runtime-default controls. It also provides secret-filtered configuration import/export; imports are previewed, validated and checkpointed with an application-data backup before they are applied. No import or settings save restarts a service automatically.

Configuration profiles support built-in Normal Streaming, Quiet Stream, High Energy, Offline Testing and Low Resource templates, plus create/update/duplicate/import/export/delete and a before/after apply preview. Profiles contain only allowlisted non-secret application settings and validated hardware preferences.

The Personality tab includes a structured character identity editor (description, backstory, voice, vocabulary, preferences, boundaries and examples) with a 20-version restore history, plus a prompt laboratory with saved drafts, effective-prompt inspection and sequential local A/B response previews. A read-only Update Centre reports the installed build and can create verified pre-update checkpoints; remote release checks remain disabled until an authenticated private-repository release source is configured. These previews are local inference only and do not send public chat or execute actions. The System tab also contains a resumable setup wizard, capability/dependency manager, safe connection checks, a complete supported-settings inventory, a secret-filtered configuration transfer centre, an update status/pre-update checkpoint centre and optional privacy-preserving 30-day aggregate usage analytics. Analytics collection is off by default and can be deleted from the dashboard. Local GGUF inspection reports architecture, quantization and declared context limits; the active model is protected from removal.

### Dashboard-managed hardware and inference settings

The System tab detects the CPU model, container CPU quota, memory limits and the host-verified inference GPU. It exposes CPU thread count, context size, GPU offload layers and Automatic/CPU/CUDA inference modes. CPU mode sets GPU offload to zero; the current CUDA container still requires the configured RTX 2070 SUPER host runtime. The Quadro P4000 remains reserved for transcoding and is never selectable.

Saving hardware settings writes a protected desired configuration to the persistent application-data volume. It does not restart a service. When ready to apply, run:

```bash
bash docker-apply-inference.sh
```

This helper requires the backend to already be running, validates the selected GGUF and RTX 2070 SUPER, recreates **only** the llama.cpp container, waits for its health check, and restores the last known-good inference settings if the new configuration fails. It does not rebuild/restart the backend or delete/recreate either persistent volume. The regular `docker-up.sh` deployment helper also reads the dashboard-managed settings and records them as applied only after llama.cpp becomes healthy.

### First run

1. Install Docker Engine and Docker Compose plugin v2.20 or newer, plus NVIDIA Container Toolkit for GPU inference. Configure the toolkit for Docker and verify that Docker can see the GPU.
2. Copy the example environment file and edit it:
   ```bash
   cp .env.example .env
   nvidia-smi --query-gpu=name,uuid --format=csv
   ```
   Set `NVIDIA_GPU_UUID` to the **RTX 2070 SUPER** UUID, never the Quadro P4000 UUID. `MODEL_FILE` is an optional fallback for an existing GGUF; you can also leave it empty, download a model in the dashboard, and select the active GGUF there. Set `STREAMERBOT_HOST` and `STREAMERBOT_PORT` to the WebSocket server address reachable from the backend container; for a Windows VM on libvirt default NAT networking, use `192.168.122.17` and `8080` (replace the IP if your VM address differs). If Streamer.bot WebSocket authentication is enabled, set `STREAMERBOT_PASSWORD` in `.env` to the matching password; do not put it in browser settings. Optionally set `LLAMA_MODEL` to an exact ID from llama.cpp `/models` (otherwise the first loaded model is selected).
3. If you already have a GGUF, put it in `./models` and set `MODEL_FILE` as a fallback. Otherwise leave it empty; `docker-up.sh` starts the browser backend so you can download a model, select it under **Downloaded models** in the dashboard, then run `bash docker-up.sh` again. The selected model is saved in the persistent `nr5-data` volume, so you do not need to edit `.env` for later model changes.
4. Start the services:
   ```bash
   bash docker-up.sh
   docker compose logs backend
   ```
5. Copy the first-run web token printed by the backend and open [http://127.0.0.1:8000](http://127.0.0.1:8000).

The `docker-up.sh` helper validates that the supplied GPU UUID belongs to an RTX 2070 SUPER before starting anything; it refuses to launch if the UUID identifies the P4000 or another card. It validates the Compose configuration, starts the browser backend first, and checks the `nr5-models` volume for the configured model. A matching legacy file staged under `./models` is imported into that volume; if no model is available, the backend starts without llama.cpp so the browser Model Manager can download one. The System tab also exposes authenticated backup inventory/creation/inspection/guarded restore, privacy-safe diagnostics, central permission controls, a persistent global emergency stop, named configuration profiles and setup preflight. Hardware settings are stored separately and applied through the llama-only helper described above. The dashboard is served by the maintained Waitress WSGI server (16 worker threads; 120-second channel timeout), replacing Python's development `http.server`. Existing route handlers are retained behind a small WSGI adapter so authentication, Host validation, cross-origin mutation checks, request limits and API behavior stay in one place. The dashboard is published on port 8000 for trusted home-LAN clients. Docker Compose defaults `WEB_AUTH_MODE` to `lan`: requests from private or loopback IP addresses can use the dashboard without a token, while public client IP addresses are rejected by the application. Keep port 8000 blocked from the public internet with your host firewall/router. Its versioned API is rooted at `/api/v1` and provides authenticated `GET /api/v1/health`, `GET /api/v1/settings`, `POST /api/v1/settings`, `GET /api/v1/runtime`, authenticated streaming `GET /api/v1/events`, `POST /api/v1/runtime/start`, `POST /api/v1/runtime/stop`, `POST /api/v1/runtime/stream-context/clear`, `GET /api/v1/viewers`, `POST /api/v1/viewers`, `DELETE /api/v1/viewers/{numeric-twitch-user-id}`, `POST /api/v1/personality/preview`, `GET /api/v1/streamerbot/capabilities`, `POST /api/v1/streamerbot/capabilities/refresh` and `POST /api/v1/actions/execute`, `GET /api/v1/models/search?q=...`, `POST /api/v1/models/details`, `GET /api/v1/models/download`, `POST /api/v1/models/download` and `POST /api/v1/models/cancel` endpoints. The preview generates locally but never sends a chat message. In the default `lan` access mode, API requests from private/loopback client IPs do not need a token. Set `WEB_AUTH_MODE=token` in the Compose environment to require the first-run bearer token instead; it is stored in the persistent `nr5-data` volume with restrictive file permissions. The browser discovers the selected mode automatically. LAN mode is intended only for a trusted private network and must not be exposed directly to the internet. The backend exposes a minimal unauthenticated `/healthz` liveness probe (process alive only) and a `/readyz` readiness probe for Docker. `/readyz` returns only a generic ready/not-ready status and requires llama.cpp's model-list endpoint to respond; it does not disclose model names, dependency details, configuration or credentials. Compose uses `/healthz` for backend liveness, independent of model availability, and retains `/readyz` for model readiness diagnostics. The backend has a 30-second startup grace period. Streamer.bot is deliberately not a startup gate, because it may be started separately on the host. The inference service has no published host port and receives only the configured GPU UUID. It is an optional Compose profile named `inference`, allowing first-run model downloads before llama.cpp is started. The backend has a liveness healthcheck at `/healthz`; llama.cpp has a `/health` healthcheck with a 120-second startup grace period. Both services restart unless stopped. When the optional inference profile is enabled, the backend's non-required `service_healthy` dependency waits for llama.cpp readiness; with no model selected, the backend can still start alone for first-run downloads. The Quadro P4000 is not passed to llama.cpp. The backend uses `STREAMERBOT_HOST` and `STREAMERBOT_PORT` for its connection diagnostic and as the runtime default WebSocket endpoint. The default is `host.docker.internal:8080`; set the host to the VM IP when Streamer.bot runs in a separate VM.

To stop the current deployment without deleting its data:
```bash
docker compose down
```

To update and redeploy the stable production build from the latest `main` branch:
```bash
bash docker-deploy.sh
```

The deployment helper refuses to overwrite tracked or untracked local work, fetches `origin/main` and fast-forwards only, validates the Compose configuration and checks the dashboard port **before** stopping anything. It then runs `docker compose down --remove-orphans` for this project only (never `-v`), removes only stale fixed-name containers whose images match this application, pulls the current llama.cpp image, rebuilds the backend with the latest base image, and invokes `docker-up.sh` for RTX 2070 SUPER validation and model selection. V1.1 work on `develop` is not deployed by this production helper; merge it into `main` only after implementation and validation are complete. The `nr5-data` and `nr5-models` volumes are preserved. Other Compose projects and unrelated containers are not stopped. If another process (including Docker Desktop) owns the configured web port, deployment stops safely before taking the current stack down.
Settings, owner-managed viewer notes (with configurable whole-store inactivity expiry; 0 disables expiry), the complete chronological Twitch chat transcript (`chat_history.jsonl`, mode 0600) and its bounded recent prompt context, a bounded private runtime log (`runtime.log`, mode 0600 with rotation) and a privacy-minimized `audit.jsonl` (mode 0600, rotated at 5 MB) in the `nr5-data` volume persist across container rebuilds. The transcript records ordinary viewer messages as well as addressed messages and Number 5's replies; only a bounded recent slice is sent to llama.cpp because the model context window is finite. The transcript rotates to one private `.1` backup at `CHAT_HISTORY_MAX_BYTES` (default 10 MiB, bounded 1–100 MiB) and can expire inactive segments with `CHAT_HISTORY_RETENTION_DAYS` (0 disables expiry). Both segments are restored in chronological order after backend restart. A separate bounded channel-wide extractive digest (`channel_conversation_digest.json`) preserves selected public-chat topics across transcript rotation from the point this feature is deployed (it does not backfill older transcript entries), uses relevance plus recent excerpts in addressed prompts, and does not replace per-viewer private memory. It stores at most 24 short excerpts, skips obvious contact/sensitive disclosures, uses mode 0600 in the private data directory, and follows the same transcript inactivity-retention setting. The authenticated **Clear stream context** control clears the active and rotated transcript plus this channel digest; GGUF model files persist in the `nr5-models` named volume. The audit log records settings-key changes, runtime start/stop, hashed viewer-record identifiers and hashed action IDs, never note contents, action arguments or passwords. The dashboard exposes discovered Streamer.bot capabilities, event-subscription configuration and manually confirmed allowlisted actions. Action execution remains off by default; keep it disabled until a harmless test action has been verified on your own Streamer.bot instance.

### Backup, restore and desktop migration

Back up the running deployment (data volume, GGUF files and private `.env`):

```bash
bash backup.sh
# or choose a destination:
bash backup.sh /secure/path/localcast-ai-backup
```

Restore a backup (this replaces the current data volume, models and, when present, `.env`):

```bash
bash restore.sh /secure/path/localcast-ai-backup
```

Do not use `docker compose down -v` when you want to preserve application data; `-v` deletes the named volume. Backups contain the bearer token, settings, viewer notes, audit data and Streamer.bot password, so keep the backup directory private.

To migrate from the Linux desktop installation, first create and configure `.env` as described above, then run:

```bash
bash migrate-desktop.sh
# Optional: provide a non-default settings file and an existing GGUF:
bash migrate-desktop.sh /path/to/settings.json /path/to/model.gguf
```

The migration helper imports only the supported non-secret settings, rewrites loopback Streamer.bot URLs to the Docker host gateway, stages an optional GGUF in `./models` for import into `nr5-models`, and uses `docker-up.sh` so the RTX 2070 SUPER UUID is checked before startup. It deliberately does not import WebSocket passwords, action permissions, local llama.cpp paths or GPU selections. Set `STREAMERBOT_PASSWORD` in `.env` yourself. Existing viewer notes are not copied automatically; review and re-enter only appropriate owner-curated notes through the dashboard. If a model is supplied, the script copies it into `./models` and updates `MODEL_FILE` in `.env`. Back up the volume before changing or deleting deployment data.

**Migration status:** the Docker browser deployment now includes the headless addressed-chatbot runtime, authenticated live dashboard updates, personality tuning and preview, owner-managed viewer memory, and the GGUF Model Manager. The dashboard also discovers the connected Streamer.bot instance, event catalog, connected platforms, actions, commands and code triggers; lets the owner edit and persist the event-subscription JSON; shows the discovered capability data; and provides guarded manual action execution. Actions require a global opt-in switch, an exact owner-maintained discovered-ID allowlist, a fresh typed `RUN <action-id>` confirmation and a per-action cooldown. Calls pass no caller-supplied arguments, and audit records retain only a hash of the action ID. Execution is off by default. The runtime responds to Twitch chat messages that mention the configured bot login or directly reply to that account whenever Streamer.bot is connected, whether the channel is live or offline. A StreamOnline event is not required for addressed replies; live-stream status is required only for optional proactive messages and event reactions. It uses llama.cpp and the shared Number 5 personality, authenticates to Streamer.bot using the configured environment password, restores subscriptions after reconnect, and sends replies through Streamer.bot. Owner-managed viewer notes are supplied only to the matching numeric Twitch user ID when explicitly enabled. Conversation history is bounded by the owner-selected message count, contains only addressed-chat turns, is held in RAM, and is cleared at stream/transport lifecycle boundaries. Optional stream memory stores only bounded generic topic keywords and sanitized event-type labels—never raw chat transcripts or viewer IDs—and clears on stream end or transport disconnect. Proactive messages remain off by default and require temporary stream memory to be enabled, a configured quiet period, cooldown, hourly cap and available anonymous stream context; a generated message is discarded if chat activity resumes before delivery. Event reactions are independently off by default, use owner-selected categories, fixed original short templates, cooldown and hourly caps, and require the relevant Streamer.bot event subscriptions to be enabled. These controls are exposed in the browser settings. The owner can also clear the current temporary conversation and stream summaries immediately through an authenticated dashboard control; this does not delete owner-curated viewer notes. The legacy desktop app remains available.

## Guided installation (Linux)

The guided installer installs the system prerequisites first (Python tooling, Tkinter, Git, CMake, C/C++ build tools and the CUDA Toolkit on Arch Linux when its NVIDIA userspace runtime dependency is already installed), then creates the Python app environment, checks NVIDIA GPUs without changing their drivers, offers a llama.cpp build, and guides Streamer.bot configuration and first launch. Once the app is open, its built-in Model Manager can search, choose and download public GGUF models from Hugging Face.

From the project directory:

```bash
bash install.sh
```

The wizard:
1. Installs the system prerequisites before creating the Python environment. On Arch Linux this includes `python`, `python-virtualenv`, `tk`, `git`, `cmake`, `base-devel` and `base-devel`. If `opencl-nvidia` is already installed, it also installs Arch's CUDA Toolkit package; otherwise it skips that package rather than pulling in a missing NVIDIA driver component. Pacman installs only named packages; the wizard does not run a full system upgrade.
2. Checks Python 3.10+ and Tkinter, preserves any broken `.venv` as `.venv.incomplete.*`, creates a fresh environment (preferring `virtualenv` when available), and installs the app dependencies.
3. Detects NVIDIA GPUs and explicitly identifies the RTX 2070 SUPER and Quadro P4000.
4. Offers to clone and build the official llama.cpp source with CUDA support. This requires a working NVIDIA driver, CUDA Toolkit (`nvcc`), CMake and a C++ compiler. You can skip this if you already have `llama-server`.
5. Explains how to choose a GGUF model in the app and connect Streamer.bot and the Twitch bot account.
6. Offers to launch the application.

The installer never installs, upgrades, removes or replaces NVIDIA driver packages. On Arch Linux it installs the CUDA Toolkit only when its `opencl-nvidia` userspace dependency is already present; otherwise it skips the toolkit to avoid adding NVIDIA driver components. It never runs a full system upgrade. It does not choose or download a model, configure Streamer.bot, or enable live actions. Those steps depend on your hardware, model choice and channel configuration. It never selects the Quadro P4000 for inference. If you prefer to do the steps manually, the sections below provide the configuration details.

To start the app later:

```bash
.venv/bin/python streamerbot_ai.py
```

The installer currently supports Linux. Windows/macOS setup must be performed manually.

## What you need running

| Component | Purpose |
| --- | --- |
| **llama.cpp (`llama-server`)** | Runs a local GGUF model through its OpenAI-compatible HTTP API. Build/install it separately with CUDA support. |
| **Streamer.bot** | Connects the app to your Twitch channel and sends approved chat messages/actions. |
| **Twitch bot account** | The account Streamer.bot uses to read and send chat messages. |

### llama.cpp setup and GPU isolation

1. Build or install **llama.cpp with CUDA support** so the `llama-server` executable is available.
2. Open **Model Manager** in the app's **llama.cpp** tab. Search Hugging Face for a model family/name, choose a repository, inspect its GGUF files and quantizations, including files in nested repository folders, choose a download folder, and confirm the download. The manager shows file size, checks free disk space, verifies the GGUF signature and, when Hugging Face publishes an LFS SHA-256, verifies that checksum too. Transfers can be cancelled safely and resumed from a retained partial file. Repository metadata shows the model card, license and whether access is public, gated or private/unavailable. A hardware-aware estimate warns when a file is likely to exceed the RTX 2070 SUPER's 8 GB VRAM budget at the selected context; estimates account for approximate KV-cache overhead and detected system RAM, but cannot guarantee a successful load.
3. The downloaded GGUF path is filled into the model-file field automatically. Keep the server URL at `http://127.0.0.1:8081/v1` unless you have a specific local port configuration. The app accepts only loopback HTTP endpoints (`localhost`, `127.0.0.1`, or `::1`) because chat messages and private viewer notes must not be sent to a remote inference service.
4. Set the **llama-server executable** (defaults to `llama-server`). You can use **Browse…** to select an existing local GGUF file instead of downloading one.
5. Click **Check setup**. The app reports actionable issues with the executable, model file and RTX 2070 SUPER detection without launching anything.
6. Click **Start llama-server (RTX 2070 SUPER)**. The app launches the process with the RTX UUID in `CUDA_VISIBLE_DEVICES` and uses `CUDA0` inside that isolated process. Use **Stop managed server** to stop it. The app also stops a server it started when the application closes.
7. Press **Refresh models** and select the loaded model.
8. Click **Test inference** to send a short prompt to the selected local model and confirm that generation—not just the HTTP model-list endpoint—works. The result appears in the activity log.

**GPU isolation is deliberate:** the managed server sees only the RTX 2070 SUPER. The Quadro P4000 is not a selectable fallback and is not visible to the llama.cpp process. The environment variable is process-scoped, so unrelated transcoding applications retain their normal GPU visibility. If the RTX 2070 SUPER cannot be identified, server startup is blocked. The managed server binds to loopback only; it will not expose the inference API to your LAN.

The server uses `--n-gpu-layers 99`, the configured context size and `LLAMA_PARALLEL` request slots (default 1 to limit KV-cache pressure on 8 GB GPUs; increase only after checking VRAM headroom). Actual model fit depends on GGUF quantization, context/KV cache, and available VRAM. The GPU panel also provides on-demand utilization and used/total VRAM readings for both cards through `nvidia-smi`; it is read-only and does not change allocation. The app manages the llama-server process. The guided installer installs the CUDA Toolkit on Arch Linux but never installs or changes NVIDIA driver packages. It can optionally build llama.cpp with CUDA and does not download GGUF model files.

## RTX 2070 SUPER model and generation starting point

The RTX 2070 SUPER has 8 GB of VRAM. Start conservatively and measure on your own machine; these are **baseline settings, not benchmark results or a claim that one model has already won**:

| Setting | Starting point | Why |
| --- | --- | --- |
| GGUF size | 7B–8B class, Q4_K_M quantization | A practical first fit target for an 8 GB card; actual fit varies by architecture and metadata |
| Context size | 4096 tokens | Leaves more room for model weights and KV cache than an 8K/16K context |
| GPU layers | 99 (`--n-gpu-layers 99`) | Requests offload of all layers that llama.cpp can place on the visible RTX 2070 SUPER |
| Temperature | 0.75 | Balanced conversational variation |
| Top P / Top K | 0.9 / 40 | Conservative general-purpose sampling starting point |
| Repeat penalty | 1.1 | Helps limit repeated phrases |
| Maximum reply | 120–180 tokens | Keeps Twitch replies reasonably short |

If the model fails to load or VRAM is exhausted, try a smaller GGUF quantization/model or reduce context to 2048 before changing other settings. Increase context only after checking GPU memory with the app's telemetry. The Quadro P4000 is intentionally unavailable to llama.cpp, regardless of free VRAM, because it is reserved for transcoding. The best-performing model and quantization still need to be established by running the local evaluation harness and reviewing the actual responses.

### Model Manager safety notes

The suitability indicator is a conservative planning aid, not a benchmark or fit guarantee. GGUF file size is only a proxy for resident model weights: architecture, tensor placement, CUDA/runtime allocation, context length, KV-cache type, and other GPU workloads affect actual VRAM. A larger context increases the estimated KV-cache reserve. System RAM is detected where the operating system exposes it; CPU offload can need substantial RAM and may be much slower. Start with a 7B–8B Q4_K_M model and 4096-token context, then verify actual memory use on the RTX 2070 SUPER. The Quadro P4000 remains reserved for transcoding and is never selected for inference.

The downloader stores an interrupted transfer in a hidden `.part` file in the chosen destination. Retrying the same repository file in the same folder attempts an HTTP range resume. A server that does not support a valid range response causes the partial transfer to restart safely. Hugging Face LFS SHA-256 is checked when available; otherwise the manager still checks file length (when reported) and GGUF magic. A checksum mismatch is rejected and its partial file removed. The manager uses the resolved default-branch commit SHA so nested paths and non-`main` default branches are supported.

## Connect Streamer.bot

1. Open Streamer.bot and enable its **WebSocket Server**.
2. Note the WebSocket address and port. The usual local address is `ws://127.0.0.1:8080/`.
3. Set a WebSocket password in Streamer.bot. The app uses the documented challenge-response authentication; `SendMessage` requires authentication.
4. In the app's **Streamer.bot** tab, enter the WebSocket URL, password and your bot account's Twitch login.
5. Save settings, connect, then use **Refresh capabilities** to load the events, platforms, actions, commands and code triggers available from that Streamer.bot instance.

For the Docker deployment, set `STREAMERBOT_HOST` and `STREAMERBOT_PORT` in `.env` to the address reachable from the backend container. For example, when Streamer.bot runs in a Windows VM on the libvirt `default` network, set `STREAMERBOT_HOST=192.168.122.17` and `STREAMERBOT_PORT=8080`. The host must be reachable from the container and allowed by the VM firewall. If a WebSocket URL is already saved in the dashboard settings, that explicit URL takes precedence over the environment fallback; clear or update that saved URL to use the `.env` endpoint. After changing `.env`, recreate the services with `docker compose down` followed by `bash docker-up.sh` (do not add `-v`, which deletes persistent volumes). Do not expose the WebSocket server directly to the public internet.

## How the configured character behaves

- Replies only when a viewer mentions `@bot_login` or directly replies to that account.
- Uses a persistent, model-independent character identity. Changing llama.cpp models does not replace his personality.
- Includes eight conversational states: curious, excited, playful, sarcastic, thoughtful, confused, angry and sad.
- Keeps a bounded conversation context and clears stream-session context at stream boundaries.
- Offers optional stream topics, owner-curated community jokes and owner-managed per-viewer notes. When viewer memory is enabled, it also keeps the latest 100 public chat contributions per stable Twitch user ID, including the character's replies, and supplies a bounded recent excerpt only when that same viewer is addressed. A conservative rule-based extractor adds only explicit, non-sensitive self-descriptions (preferred name, stated interests, preferences and clearly labelled running jokes) to that viewer's profile; new learned facts retain a sanitized source message when safe, timestamp, origin, confidence and active/retracted/superseded status. Explicit corrections retract only matching viewer-learned facts; owner profile edits supersede stale learned and prior owner facts while preserving the active provenance for the current profile. Legacy facts without provenance are not guessed or silently removed. It does not infer facts from ambiguous messages or use an extra model call.
- Supports configurable Streamer.bot event subscriptions and privacy-reduced event awareness.
- Can send replies through Streamer.bot to supported connected platforms. Incoming chat triggering is currently Twitch-based.

## Safety and privacy

- Viewer notes are owner-managed, keyed by numeric Twitch user ID, and only supplied to the matching viewer's reply context. When viewer memory is enabled, the latest 100 public chat contributions per numeric Twitch user ID are also retained in separate mode-0600 files under the persistent data directory; only that viewer's bounded recent excerpt is supplied to their replies. Conversation excerpts are not mined into inferred personal facts. The separate profile extractor only accepts clear first-person statements and explicit running-joke declarations; it rejects sensitive disclosures and never overwrites an existing owner-curated preferred name. Deleting a viewer record also deletes that viewer's conversation history. The feature is off by default and is controlled by the existing viewer-memory setting. Its inactivity-retention setting applies to both the profile store and each viewer's conversation file; 0 disables expiry.
- The channel owner uses the channel rules as the viewer notice mechanism; there is no separate chatbot opt-in command.
- Streamer.bot action execution is **off by default**. It requires an explicit allowlist, fixed owner-configured arguments, cooldown checks and a fresh confirmation for each manual run. Discovering an action does not execute it.
- WebSocket passwords and local settings are stored on your machine. Keep your configuration directory private.

Local data is stored under:

```text
~/.config/ollama-streamerbot-interface/
```

This includes settings, owner-managed viewer memory and the action audit log. Existing installations retain the established `~/.config/ollama-streamerbot-interface/` path and `nr5-*` Docker volumes during this branding change so upgrades do not silently create an empty data store.

## Useful app areas

| Area | What it controls |
| --- | --- |
| **llama.cpp / Model Manager** | Search Hugging Face GGUF repositories, inspect available quantizations, download a model with progress, and select its local file. |
| **llama.cpp / Generation** | Loaded model selection, NVIDIA GPU selection, generation settings and context limits. |
| **Streamer.bot** | WebSocket connection, event subscriptions, capability discovery, chat output and guarded manual execution. |
| **Personality** | Presets, personality state/intensity, traits, response length, humour and preview chat. |
| **Memory** | Temporary stream memory, owner-managed viewer notes, community running jokes and persistent owner-curated curiosity cards. |

## Troubleshooting

**No llama.cpp models appear**
- Download a GGUF in Model Manager or choose an existing file, then start/restart the managed llama-server so it loads that file.
- Confirm `llama-server` is running and listening on port 8081.
- Check `http://127.0.0.1:8081/v1/models` in a browser.
- Start `llama-server` with a valid GGUF file if the model list is empty, then press **Refresh models**.

**The app cannot connect to Streamer.bot**
- Confirm the WebSocket server is enabled.
- Check the URL, port, password and network/firewall rules.
- If authentication is enforced, make sure the password is entered in the app.

**The bot does not reply**
- Confirm the configured bot login matches the Twitch account.
- The trigger must mention the configured Twitch bot login or be a direct reply to that account.
- Check the Activity log and WebSocket diagnostics for rejected events or send errors.

**The installer reports missing Tkinter**
- Install the Tkinter package for your Linux distribution using the commands above, then run `bash install.sh` again.

## Evaluate local GGUF models

With `llama-server` running, compare its loaded model using the same eight character-behaviour cases:

```bash
.venv/bin/python tools/evaluate_llama_cpp_models.py
```

You can also launch this runner from the app's **Evaluate loaded models** button on the llama.cpp tab. Choose where to save the JSON report; the app passes its current sampling settings, streams case/model progress to the Activity log, and provides **Stop evaluation**. The GUI launcher restricts the endpoint to loopback and runs the evaluator separately from Twitch/Streamer.bot activity. Reports require human review; latency alone is not a quality score. The runner discovers model IDs from `/v1/models`, uses the same OpenAI-compatible `/v1/chat/completions` adapter as the app, records per-case latency and writes `llama_cpp_model_evaluation.json`. It atomically checkpoints after every case, so stopping the GUI run or interrupting the process leaves a parseable partial report marked `in_progress`; a fully finished run is marked `completed`. You can override the endpoint, model IDs, timeout, report path and generation settings with `--url`, `--models`, `--timeout`, `--output`, `--temperature`, `--top-p`, `--top-k`, `--repeat-penalty` and `--max-tokens`. Each option is range-validated and applied consistently to every model in that run. The server's context size is configured when launching `llama-server`; the evaluation runner does not attempt to change it. The report includes per-model completed/failed case counts plus mean, median, minimum and maximum successful-case latency; it does not rank model quality. Human quality scores remain blank for manual review, and no model is ranked automatically. The runner is local-only and does not connect to Twitch or Streamer.bot.

## Run the tests manually

From the project root:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

The unit tests use mocked services; they do not send Twitch messages or execute live Streamer.bot actions. Live verification against your own Streamer.bot instance is still required. No GitHub Actions workflows are used.

## Project progress

See [ROADMAP.md](ROADMAP.md) for the full feature plan, implementation notes and remaining work.

## License

MIT


## Viewer memory and long-term continuity

When viewer memory is enabled, The character receives the current viewer's preferred name plus only profile facts that match the current message; once older turns roll out of the 100-message per-viewer window, a small persistent extractive digest keeps up to 12 useful excerpts for topic-aware recall. The digest is stored separately per numeric Twitch user ID, capped at roughly 2.2 KB, refreshed with viewer activity, and deleted or expired with that viewer's history. It is not a semantic/model-generated summary and never invents facts; only matching excerpts plus the latest entries are supplied to replies; unrelated interests, preferences, jokes and relationship notes are left out of the prompt. Per-viewer conversation retrieval combines the latest exchanges with up to six older topically relevant turns from that same viewer's bounded history, then presents them chronologically. If a viewer explicitly says a previously learned interest or preference no longer applies (for example, "I don't like X anymore"), that learned item is retired rather than kept indefinitely. These corrections are conservative and do not infer changes or overwrite owner-curated fields. Older-turn retrieval is lexical and deterministic, not semantic embedding search. Newly learned facts retain safe source text, observation time, origin, confidence and status; the Memory tab provides owner-only per-viewer fact search and source inspection. Legacy profile facts created before provenance tracking remain unclassified rather than having their origin guessed. The Memory tab now exposes the bounded long-term digest with source timestamps and owner controls to pin, unpin, edit or remove individual excerpts. Edited text is limited to 180 characters, retains its original source timestamp, and is checked for obvious contact/sensitive content before saving. It also provides an owner-only per-viewer timeline, text filtering and a preview of the bounded conversation context selected for a supplied topic. All memory remains scoped to stable numeric Twitch IDs and governed by the existing enable, retention and deletion controls.
