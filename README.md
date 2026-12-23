# LocalCast AI

**Your stream. Your companion. Your rules.**

LocalCast AI is a self-hosted streaming companion that connects a locally run language model to [Streamer.bot](https://streamer.bot/). It gives you control over the character, model, stream events, viewer memory, permissions and the data your installation keeps.

- **Self-hosted:** run the application on your own hardware.
- **Local inference:** use GGUF models through [llama.cpp](https://github.com/ggml-org/llama.cpp).
- **Streamer.bot integration:** connect over its WebSocket server for chat, events and explicitly guarded actions.
- **Owner-controlled:** configure the character, event subscriptions, memory, safety controls and runtime from the dashboard.
- **Persistent:** keep application data and downloaded models in Docker volumes across container rebuilds.

> **Project status:** V1.2.0 is the stable release on `main`. V1.3 development on `develop` focuses on complete Streamer.bot event coverage and identity correctness; see [the V1.3 roadmap](ROADMAP_V1.3.md). Other proposals remain in [Future Ideas](FUTURE_IDEAS.md). `develop` is not a stable release.

---

## Contents

- [Docker dashboard installation](#docker-dashboard-installation)
  - [Requirements](#requirements)
  - [First-time setup](#first-time-setup)
  - [Open the dashboard](#open-the-dashboard)
  - [Hardware and inference settings](#hardware-and-inference-settings)
  - [Update an installation](#update-an-installation)
- [Connect Streamerbot](#connect-streamerbot)
- [Character and chat behaviour](#character-and-chat-behaviour)
- [Viewer memory](#viewer-memory)
- [Safety and network access](#safety-and-network-access)
- [Back up and restore](#back-up-and-restore)
- [Troubleshooting](#troubleshooting)
- [Development and tests](#development-and-tests)
- [Roadmap and license](#roadmap-and-license)

---

## Docker dashboard installation

### Requirements

Before starting, make sure you have:

- A Linux host with Docker Engine and the Docker Compose plugin **v2.20 or newer**.
- Git and a shell.
- An NVIDIA GPU, compatible NVIDIA driver and NVIDIA Container Toolkit only if you want GPU inference or live GPU telemetry; CPU-only inference does not require NVIDIA tooling.
- Streamer.bot running on a machine the backend container can reach.
- A Twitch bot account if you want the companion to read and send Twitch chat.
- Sufficient disk space for the application, Docker images and GGUF model files.

GPU inference is configurable. LocalCast AI discovers host GPUs by UUID and lets you select one or multiple devices, or use CPU-only inference. Only the selected UUIDs are exposed to the llama.cpp container; every unselected GPU remains outside that container. A separate utility-only monitor reads live host GPU telemetry for all devices without granting CUDA compute access to the backend or changing OBS/desktop assignments. GPU monitoring and GPU inference require a working host driver and NVIDIA Container Toolkit; LocalCast AI does not install or change drivers or host GPU assignments.

### First-time setup

1. Clone the repository and enter the project directory:

   ```bash
   git clone <repository-url> localcast-ai
   cd localcast-ai
   ```

2. Create your private environment file:

   ```bash
   cp .env.example .env
   ```

3. Refresh the host GPU inventory:

   ```bash
   bash docker-detect-gpus.sh
   ```

   This records GPU names, UUIDs and VRAM metadata for the dashboard when NVIDIA tooling is available. Without `nvidia-smi`, it records an empty inventory and CPU-only setup can continue. It does not assign devices or change host configuration. GPU selection is made later in **System → Hardware and inference settings**; `.env` does not pin a GPU.

4. Configure the Streamer.bot address in `.env`:

   ```dotenv
   STREAMERBOT_HOST=host.docker.internal
   STREAMERBOT_PORT=8080
   ```

   Use the address that is reachable **from inside the backend container**. For a Windows VM on the libvirt default network, the example address is `192.168.122.17`; replace it if your VM has a different address. If Streamer.bot WebSocket authentication is enabled, set `STREAMERBOT_PASSWORD` in `.env`. Do not put this password in a public screenshot, issue or chat message.

    To recover the current live/offline state when LocalCast AI connects after a stream is already underway, configure OBS WebSocket v5 in **System → Connection settings**. Enter the OBS host/IP reachable from the backend container (for example, `host.docker.internal` when OBS runs on the Docker host), the OBS WebSocket port (default `4455`), and optionally the password. The password is stored in a separate owner-only file (`0600`) and is never returned by the API, included in configuration exports/backups, or written to audit logs. Use **Test connection** to verify authentication and read the current stream state without changing OBS. The `OBS_WEBSOCKET_HOST`, `OBS_WEBSOCKET_PORT` and `OBS_WEBSOCKET_PASSWORD` environment variables remain optional deployment-level fallbacks for existing installations; dashboard values take precedence. Enable OBS WebSocket in OBS and allow connections from the backend container's network. If OBS is not configured or unavailable, stream state remains explicitly unknown until a Streamer.bot lifecycle event arrives.

5. Start the deployment:

   ```bash
   bash docker-up.sh
   ```

   The helper refreshes host GPU inventory, starts the browser backend, starts the separate utility-only telemetry monitor when NVIDIA GPUs are detected, and applies the dashboard-saved inference configuration. Only explicitly selected GPU UUIDs are exposed to llama.cpp; the telemetry monitor can observe all GPUs but cannot run CUDA workloads. If no model is staged, use the dashboard Model Manager to download one before starting inference.

6. Open the dashboard at:

   **[http://127.0.0.1:8000](http://127.0.0.1:8000)**

   The backend prints the first-run web token when token authentication is enabled. Keep it private. In the default LAN access mode, private-network clients are allowed without a bearer token; see [Safety and network access](#safety-and-network-access).

7. In the dashboard:
   - Open **Model Management → Browse repositories** to find a GGUF model.
   - Download it, then select it under **Downloaded models**.
   - Open **System → Connection settings** to configure Streamer.bot and OBS; use **Streamer.bot → Events & reactions** to choose subscriptions and reactions.
   - Review **Configuration**, **Control & Safety** and **Monitoring & Maintenance** before enabling any optional behaviour.

The selected model and application settings are stored in persistent Docker volumes. You do not need to put a model download URL or a changing model path into `.env` for normal model changes.

### Migrating an older desktop installation

The former Tkinter desktop interface and guided installer have been removed. `streamerbot_ai.py` is now a small retired-entrypoint notice; the supported runtime is `webapp.py` plus `headless_runtime.py`. Existing desktop settings and an optional GGUF model can still be imported once into the Docker application with the one-time migration helper.

1. Check out the stable `main` deployment branch and create/configure `.env` as described above.
2. Run the helper with the old settings file and, optionally, the existing model file:

   ```bash
   bash migrate-desktop.sh "" "/absolute/path/to/model.gguf"
   ```

   Omit the second argument if you do not want to import a model. The helper starts the Docker deployment and imports only validated, supported preferences. It deliberately does not import passwords, action permissions, local desktop paths or GPU selections; configure those in the dashboard. It leaves the original desktop settings/model files untouched, but replaces the destination `/data/settings.json`. Back up existing Docker application data first and use this migration path only when you intend to replace the target settings.

The migration helper is a one-time data-compatibility path, not an alternative installer or a way to launch the old desktop application. It imports only supported, non-secret preferences; configure credentials, permissions, network access and hardware allocation in the dashboard.

### Open the dashboard

The dashboard is grouped into these workspaces:

| Workspace | What you'll find |
| --- | --- |
| **Dashboard** | Live service health, bot activity, GPU telemetry, recent runtime logs and recorded actions |
| **Overview** | Setup status and recovery guidance |
| **Personality** | Character identity, personality controls and prompt laboratory |
| **Streamer.bot** | Connection, event subscriptions, guarded actions, commands and triggers |
| **Model Management** | Model downloads, repository browsing, downloaded models and inference overrides |
| **Viewer Memory** | Viewer profiles, conversation history, facts, provenance and interests |
| **Configuration** | Hardware and inference settings, advanced settings, profiles, import and export |
| **Control & Safety** | Permissions, emergency stop, security, event categories and offline test mode |
| **Monitoring & Maintenance** | Updates, analytics, capabilities, diagnostics and backups |

Settings are saved explicitly. Install the restricted host-side inference apply socket once with `bash install-inference-apply-service.sh` from the repository directory (the installer uses sudo to create a dedicated host group and systemd socket). Then recreate the backend so its supplementary group and socket mount take effect. The dashboard can subsequently request the fixed llama-only apply operation after an explicit confirmation; the backend is not given the Docker socket or arbitrary command execution. The host helper recreates only llama.cpp and waits for its health check/rollback logic. To keep manual control, `bash docker-apply-inference.sh` remains available on the host.

### Hardware and inference settings

Open **System → Hardware & inference settings**.

The live GPU panel refreshes approximately once per second and reports GPU utilisation, VRAM use, temperature and power draw/limit where the driver exposes those values. A GPU is labelled as inference-selected or monitor-only. The monitor runs in a separate container with NVIDIA's `utility` driver capability only; it has no CUDA compute capability, no network access and no access to the backend's writable application data. The backend reads an atomically published telemetry JSON file through its existing read-only host-runtime mount. The inference apply socket is a separate, narrowly scoped bind mount; it accepts only the fixed apply action and is permissioned to a dedicated host group. If telemetry is unavailable or older than 15 seconds, the dashboard marks it stale instead of presenting old values as live.


The page detects the CPU visible to the backend, container memory limits and every host GPU. It also displays live telemetry for all GPUs, whether or not they are selected for inference. It provides:

- Tuning policy: Automatic or Manual.
- Inference mode: Automatic, CPU or CUDA.
- CPU thread count.
- GPU offload layers.
- Context size.
- Parallel inference slots.

Automatic mode uses conservative recommendations. Manual mode lets you set the supported values directly. CPU mode requires zero GPU offload layers. CUDA mode is available only when the configured GPU is detected.

**Saving** stores the desired configuration. It does not restart anything. When you are ready to apply it, run:

```bash
bash docker-apply-inference.sh
```

The helper validates every selected host GPU UUID, generates a temporary Compose override containing exactly those devices, recreates **only the llama.cpp inference container**, waits for its health check and attempts to restore the previous known-good inference settings if the new configuration fails. CPU-only mode sets `NVIDIA_VISIBLE_DEVICES=void` and adds no GPU device reservation. The backend and persistent volumes are not restarted or deleted.

### Update an installation

For the stable production deployment, the repository's deployment helper updates from `main`:

```bash
bash docker-deploy.sh
```

The helper checks for local changes and validates the deployment before stopping the current application stack. It preserves the named data and model volumes. Read the script and [Back up and restore](#back-up-and-restore) before using it.

**Important:** V1.3 development work on `develop` is not deployed by this production helper. V1.2.0 is the stable release on `main`; do not treat `docker-deploy.sh` as a way to install the development branch. To work on V1.3, update `develop` manually and follow the development instructions rather than the production deployment helper.

To stop the Compose deployment without deleting persistent data:

```bash
docker compose down
```

Do not add `-v` if you want to keep application data and downloaded models.

---

## Docker identity and data compatibility

The Compose services now use the container names `localcast-ai-web` and `localcast-ai-llama`. The deployment updater accepts the previous backend container name during the transition and replaces the service through Compose.

The existing `nr5-data` and `nr5-models` named volumes are intentionally retained. They contain application settings, credentials, viewer memory, backups and potentially multi-gigabyte model files. Keeping these Compose volume keys avoids creating empty replacement volumes or copying large model files during an ordinary update. The internal Compose network key is also retained because it is an implementation detail and does not expose the retired product identity.

Do not remove or rename these volumes manually. A future storage migration must explicitly verify the source and destination volumes, preserve ownership and permissions, and provide a rollback path before any old volume is retired.

## Connect Streamer.bot

1. Open Streamer.bot and enable its **WebSocket Server**.
2. Note the WebSocket host and port. The usual local endpoint is `ws://127.0.0.1:8080/`.
3. Configure a WebSocket password in Streamer.bot if authentication is enabled.
4. In LocalCast AI, open **Streamer.bot → Events & reactions**.
5. Enter the WebSocket endpoint, password (where required) and the Twitch login for the bot account.
6. Save the connection settings, connect and refresh capabilities.
7. Review the discovered events and subscriptions. Enable only the event sources you intend to use.

For Docker, use the host/VM address reachable from the backend container, not the container's own loopback address. Set `STREAMERBOT_HOST` and `STREAMERBOT_PORT` in `.env` as described above. A saved dashboard WebSocket URL takes precedence over the environment fallback.

### Optional Streamer.bot command client

The repository includes `streamerbot-command.py` for Streamer.bot commands that call the LocalCast AI chat API directly. Configure the environment inherited by the Streamer.bot process:

- `LOCALCAST_API_URL`: API base URL (defaults to `http://127.0.0.1:8000`).
- `LOCALCAST_API_TOKEN`: dashboard/API bearer token when token authentication is enabled.

For older command setups, `SAINT_API_URL` and `SAINT_API_TOKEN` remain supported as fallback names; prefer the `LOCALCAST_*` names for new configuration. Keep the token private and ensure the URL is reachable from the machine running Streamer.bot. This command client is optional; the normal dashboard/runtime integration does not require it.

After changing `.env`, recreate the services with:

```bash
docker compose down
bash docker-up.sh
```

This does not delete volumes. Never expose the Streamer.bot WebSocket server directly to the public internet.

## Character and chat behaviour

The character identity is configurable and independent of the selected language model. You can edit the character description, backstory, voice, vocabulary, catchphrases, preferences, interests, boundaries and examples in **Personality → Character identity**. The Prompt Laboratory lets you inspect the effective prompt and preview responses locally.

The addressed-chat runtime:

- Responds when a viewer mentions the configured bot login or directly replies to the bot.
- Uses the configured character identity across model changes.
- Maintains bounded conversation context and handles stream/connection lifecycle boundaries.
- Sends chat output through Streamer.bot.
- Supports configurable event subscriptions and optional event reactions.

Incoming chat triggering is currently Twitch-based. Event reactions and guarded actions are separate features; they are not automatically enabled just because Streamer.bot capabilities are discovered.

## Viewer memory

Viewer memory is owner-controlled and **off by default**.

When enabled, the application can retain viewer profiles and bounded per-viewer conversation history. Records are isolated by stable numeric Twitch user ID. Only the matching viewer's relevant information is supplied to that viewer's addressed reply context.

The dashboard provides tools to inspect and manage viewer profiles, facts and provenance, conversation timelines and digests. The owner can correct or delete records. Retention settings govern inactivity expiry; a value of `0` disables expiry.

The extractor is deliberately conservative: it uses explicit, non-sensitive statements and does not infer personal facts from ambiguous messages. Viewer memory is not a substitute for telling your community what data your bot retains. Explain the feature in your channel rules and follow the privacy requirements that apply to your community.

## Safety and network access

- **Keep port 8000 private.** LAN mode is intended for a trusted home network. Do not forward the dashboard port to the public internet.
- **Use token mode when appropriate.** Set `WEB_AUTH_MODE=token` in the Compose environment to require the bearer token instead of allowing private-network clients.
- **Protect `.env`.** It can contain the Streamer.bot password and other private configuration.
- **Keep backups private.** Backups may contain credentials, bearer tokens, viewer notes, audit data and settings.
- **Review permissions.** Streamer.bot action execution is off by default. It requires explicit enablement, an allowlist, fixed owner-configured arguments, cooldown checks and fresh confirmation for each manual execution.
- **Use the emergency stop when needed.** Review the Control & Safety workspace before enabling outbound behaviour.
- **Understand the data you retain.** Review viewer-memory and conversation-retention settings and make your community aware of the applicable behaviour.

The backend exposes a minimal liveness endpoint at `/healthz` and a readiness endpoint at `/readyz`. The readiness check depends on the inference service; the backend can be alive while no model is loaded.

## Back up and restore

Create a backup of the application data and model volumes, plus the private environment file:

```bash
bash backup.sh
```

Choose a destination explicitly:

```bash
bash backup.sh /secure/path/localcast-ai-backup
```

Restore a backup:

```bash
bash restore.sh /secure/path/localcast-ai-backup
```

**Restore replaces the current application data and model data** and may replace `.env` when the backup contains it. Confirm the backup contents and destination before restoring. Store backups somewhere private and protected.

Never use `docker compose down -v` as a routine stop/update command. The `-v` option removes named volumes.

### External invocation-recovery checkpoints

For the durable outbox backup, restore, evidence-preservation and receiver-verification procedure, see the [checkpoint outbox operator runbook](docs/RECOVERY_CHECKPOINT_OUTBOX_RUNBOOK.md). The runbook also documents the current fail-closed limitation when the active outbox is corrupt or unavailable.


The independent invocation-recovery audit can automatically publish a signed chain-head checkpoint to an operator-controlled HTTPS receiver. This is optional and disabled unless both environment variables are configured in `.env`:

```dotenv
RECOVERY_AUDIT_CHECKPOINT_WEBHOOK_URL=https://your-controlled-receiver.example/checkpoints
RECOVERY_AUDIT_CHECKPOINT_WEBHOOK_SECRET=<private-random-secret-at-least-32-bytes>
```

Keep the secret private and use a receiver you control. The backend sends a small JSON document containing the checkpoint and schema identifier. The `X-Invocation-Checkpoint-Signature` header contains an HMAC-SHA256 signature over the exact request body (`sha256=<hex>`); the receiver must verify it with the same secret using a constant-time comparison. Requests use TLS, bounded connect/read timeouts, and redirects are not followed. The destination URL and secret are never returned by dashboard APIs or included in delivery diagnostics.

Every new invocation-recovery audit event triggers a best-effort checkpoint delivery after the local hash-chain append is durable. On process startup, the latest verified chain head is also retried in the background. A remote outage does not undo or block local audit persistence; later events trigger another attempt, and an operator can retry explicitly from **Actions → History → Invocation journal recovery audit**. Delivery status is process-local and resets on restart; startup re-attempts the latest head rather than assuming an earlier remote delivery succeeded. The receiver should store checkpoints append-only and independently; HTTP success confirms receipt by the endpoint, not durable retention unless that receiver guarantees it.

This mechanism sends chain-head checkpoints, not the full audit log. Continue retaining exported checkpoint files outside the application's control. The HMAC authenticates deliveries to the configured receiver; it does not prevent an attacker with access to both the application configuration and receiver secret from forging deliveries.

## Troubleshooting

### The dashboard does not open

- Check that the backend container is running: `docker compose ps`.
- Inspect backend logs: `docker compose logs --tail=150 backend`.
- Confirm port 8000 is not already in use and is allowed by your local firewall.
- Check the backend health status: `docker compose ps backend`.

### Hardware detection fails

- Run `bash docker-detect-gpus.sh` on the host and refresh detection in **System → Hardware and inference settings**.
- Confirm each selected UUID is present in `nvidia-smi --query-gpu=uuid,name,memory.total --format=csv`.
- Confirm NVIDIA Container Toolkit is installed and configured for Docker when CUDA inference is selected.
- Confirm NVIDIA Container Toolkit is installed and configured for Docker.
- Refresh detection in **System → Hardware & inference settings** after the backend is healthy.
- Review `docker compose logs --tail=150 backend` for the underlying error.

### No model is available

- Open **Model Management → Browse repositories** and download a GGUF, or stage an existing supported GGUF in the configured model location.
- Select the model under **Downloaded models**.
- Check available disk space and the model's suitability estimate.
- Review inference-container logs with `docker compose logs --tail=150 llama` if the model fails to load.

### LocalCast AI cannot connect to Streamer.bot

- Confirm the Streamer.bot WebSocket server is enabled.
- Check the host and port from the backend container's network perspective.
- Check the VM/host firewall and Streamer.bot authentication password.
- If a WebSocket URL is saved in dashboard settings, check it; it takes precedence over the `.env` fallback.
- Review the Streamer.bot connection status and backend logs.

### The bot does not reply

- Confirm the bot login is correct.
- Address the bot by mentioning its configured login or replying directly to one of its messages.
- Confirm the runtime is started and Streamer.bot is connected.
- Review event subscriptions, permissions, the emergency-stop state and the Activity/diagnostics views.

### A change did not take effect

Saving a setting does not necessarily apply it immediately. Check the setting's apply behaviour in the dashboard. Hardware/inference changes require the separate llama-only apply helper. Do not restart or recreate services unnecessarily.

---

## Development and tests

Development takes place on the `develop` branch. The stable production branch is `main`. Do not assume work on `develop` is released.

Run the Python unit tests from the project root:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

The tests use mocked services. They do not send live Twitch messages or execute actions on a real Streamer.bot installation. Live browser, Streamer.bot/Twitch, upgrade and backup/restore acceptance must be performed separately.

No GitHub Actions workflows are used.

## Roadmap and license

- [V1.3 event identity and complete event coverage roadmap](ROADMAP_V1.3.md)
- [Future Ideas backlog](FUTURE_IDEAS.md)
- [V1.2 roadmap and stable-baseline history](ROADMAP_V1.2.md)
- [Full project roadmap](ROADMAP.md)

This project is licensed under the [MIT License](LICENSE).
