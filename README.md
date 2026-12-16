# LocalCast AI

**Your stream. Your companion. Your rules.**

LocalCast AI is a self-hosted streaming companion that connects a locally run language model to [Streamer.bot](https://streamer.bot/). It gives you control over the character, model, stream events, viewer memory, permissions and the data your installation keeps.

- **Self-hosted:** run the application on your own hardware.
- **Local inference:** use GGUF models through [llama.cpp](https://github.com/ggml-org/llama.cpp).
- **Streamer.bot integration:** connect over its WebSocket server for chat, events and explicitly guarded actions.
- **Owner-controlled:** configure the character, event subscriptions, memory, safety controls and runtime from the dashboard.
- **Persistent:** keep application data and downloaded models in Docker volumes across container rebuilds.

> **Project status:** V1.1 implementation is on the `develop` branch. It is not the stable production release. The roadmap tracks the remaining live-instance and operator acceptance work. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md).

---

## Contents

- [Choose an installation](#choose-an-installation)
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
- [Legacy Linux desktop application](#legacy-linux-desktop-application)
- [Development and tests](#development-and-tests)
- [Roadmap and license](#roadmap-and-license)

---

## Choose an installation

| Installation | Best for | Entry point |
| --- | --- | --- |
| **Docker dashboard** | The current browser-based, self-hosted deployment | [Docker dashboard installation](#docker-dashboard-installation) |
| **Linux desktop** | Existing installations of the original Tkinter application | [Legacy Linux desktop application](#legacy-linux-desktop-application) |

The Docker dashboard is the primary deployment path. The desktop application remains in the repository for existing users; its setup is documented separately so it does not get mixed up with Docker instructions.

## Docker dashboard installation

### Requirements

Before starting, make sure you have:

- A Linux host with Docker Engine and the Docker Compose plugin **v2.20 or newer**.
- Git and a shell.
- An NVIDIA GPU, a compatible NVIDIA driver and NVIDIA Container Toolkit for GPU inference.
- Streamer.bot running on a machine the backend container can reach.
- A Twitch bot account if you want the companion to read and send Twitch chat.
- Sufficient disk space for the application, Docker images and GGUF model files.

The current inference deployment is pinned to the **RTX 2070 SUPER**. The **Quadro P4000 is reserved for transcoding and is not selectable for inference**. GPU inference requires a working host driver and NVIDIA Container Toolkit; the project does not install or replace NVIDIA drivers.

### First-time setup

1. Clone the repository and enter the project directory:

   ```bash
   git clone https://github.com/Devills-Hill/Ollama-streamerbot-interface.git
   cd Ollama-streamerbot-interface
   ```

2. Create your private environment file:

   ```bash
   cp .env.example .env
   ```

3. Find the NVIDIA GPU UUIDs:

   ```bash
   nvidia-smi --query-gpu=name,uuid --format=csv
   ```

   Edit `.env` and set `NVIDIA_GPU_UUID` to the **RTX 2070 SUPER UUID**. Do not use the Quadro P4000 UUID.

4. Configure the Streamer.bot address in `.env`:

   ```dotenv
   STREAMERBOT_HOST=host.docker.internal
   STREAMERBOT_PORT=8080
   ```

   Use the address that is reachable **from inside the backend container**. For a Windows VM on the libvirt default network, the example address is `192.168.122.17`; replace it if your VM has a different address. If Streamer.bot WebSocket authentication is enabled, set `STREAMERBOT_PASSWORD` in `.env`. Do not put this password in a public screenshot, issue or chat message.

5. Start the deployment:

   ```bash
   bash docker-up.sh
   ```

   The helper validates the Compose configuration and checks that the configured GPU UUID belongs to the RTX 2070 SUPER before starting. It starts the browser backend first. If no model is staged, you can use the dashboard's Model Manager to download one before starting inference.

6. Open the dashboard at:

   **[http://127.0.0.1:8000](http://127.0.0.1:8000)**

   The backend prints the first-run web token when token authentication is enabled. Keep it private. In the default LAN access mode, private-network clients are allowed without a bearer token; see [Safety and network access](#safety-and-network-access).

7. In the dashboard:
   - Open **Model Management → Browse repositories** to find a GGUF model.
   - Download it, then select it under **Downloaded models**.
   - Open **Streamer.bot → Bot connection & events** and configure the connection and bot login.
   - Review **Configuration**, **Control & Safety** and **Monitoring & Maintenance** before enabling any optional behaviour.

The selected model and application settings are stored in persistent Docker volumes. You do not need to put a model download URL or a changing model path into `.env` for normal model changes.

### Open the dashboard

The dashboard is grouped into these workspaces:

| Workspace | What you'll find |
| --- | --- |
| **Overview** | Setup status and recovery guidance |
| **Personality** | Character identity, personality controls and prompt laboratory |
| **Streamer.bot** | Connection, event subscriptions, guarded actions, commands and triggers |
| **Model Management** | Model downloads, repository browsing, downloaded models and inference overrides |
| **Viewer Memory** | Viewer profiles, conversation history, facts, provenance and interests |
| **Configuration** | Hardware and inference, settings, profiles, import and export |
| **Control & Safety** | Permissions, emergency stop, security, event categories and offline test mode |
| **Monitoring & Maintenance** | Updates, analytics, capabilities, diagnostics and backups |

Settings are saved explicitly. Saving a desired hardware configuration does not restart a service. Applying inference changes is a separate, deliberate operation.

### Hardware and inference settings

Open **Configuration → Hardware & inference**.

The page detects the CPU visible to the backend, container memory limits and the host-verified inference GPU. It provides:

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

The helper validates the selected model and configured RTX 2070 SUPER, recreates **only the llama.cpp inference container**, waits for its health check and attempts to restore the previous known-good inference settings if the new configuration fails. It does not rebuild or restart the backend and does not delete either persistent volume.

The Quadro P4000 is not selectable for inference.

### Update an installation

For the stable production deployment, the repository's deployment helper updates from `main`:

```bash
bash docker-deploy.sh
```

The helper checks for local changes and validates the deployment before stopping the current application stack. It preserves the named data and model volumes. Read the script and [Back up and restore](#back-up-and-restore) before using it.

**Important:** V1.1 development work on `develop` is not deployed by this production helper. V1.1 is not released to `main`; do not treat `docker-deploy.sh` as a way to install the development branch.

To stop the Compose deployment without deleting persistent data:

```bash
docker compose down
```

Do not add `-v` if you want to keep application data and downloaded models.

---

## Connect Streamer.bot

1. Open Streamer.bot and enable its **WebSocket Server**.
2. Note the WebSocket host and port. The usual local endpoint is `ws://127.0.0.1:8080/`.
3. Configure a WebSocket password in Streamer.bot if authentication is enabled.
4. In LocalCast AI, open **Streamer.bot → Bot connection & events**.
5. Enter the WebSocket endpoint, password (where required) and the Twitch login for the bot account.
6. Save the connection settings, connect and refresh capabilities.
7. Review the discovered events and subscriptions. Enable only the event sources you intend to use.

For Docker, use the host/VM address reachable from the backend container, not the container's own loopback address. Set `STREAMERBOT_HOST` and `STREAMERBOT_PORT` in `.env` as described above. A saved dashboard WebSocket URL takes precedence over the environment fallback.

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

### Migrate from the Linux desktop application

The repository includes a migration helper:

```bash
bash migrate-desktop.sh
```

You can optionally provide a settings file and an existing GGUF:

```bash
bash migrate-desktop.sh /path/to/settings.json /path/to/model.gguf
```

The helper imports supported non-secret settings and can stage a model for the Docker deployment. It deliberately does not import WebSocket passwords, action permissions, local llama.cpp paths or GPU selections. Set secrets in `.env` yourself. Existing viewer notes are not copied automatically; review and re-enter only appropriate owner-curated notes through the dashboard.

## Troubleshooting

### The dashboard does not open

- Check that the backend container is running: `docker compose ps`.
- Inspect backend logs: `docker compose logs --tail=150 backend`.
- Confirm port 8000 is not already in use and is allowed by your local firewall.
- Check the backend health status: `docker inspect saint-nr5-web --format '{{.State.Health.Status}}'`.

### Hardware detection fails

- Confirm the host can see the RTX 2070 SUPER with `nvidia-smi`.
- Confirm `NVIDIA_GPU_UUID` in `.env` matches the RTX 2070 SUPER UUID, not the Quadro P4000.
- Confirm NVIDIA Container Toolkit is installed and configured for Docker.
- Refresh detection in **Configuration → Hardware & inference** after the backend is healthy.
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

## Legacy Linux desktop application

The original Tkinter desktop application remains available for existing users. The guided installer currently targets Linux; Windows and macOS setup must be performed manually.

Run the installer from the repository root:

```bash
bash install.sh
```

The wizard installs the required Linux application prerequisites, creates the Python virtual environment, checks NVIDIA hardware without changing driver packages and can offer to build llama.cpp with CUDA support. It does not choose or download a model, configure Streamer.bot or enable live actions for you.

Start the desktop application later with:

```bash
.venv/bin/python streamerbot_ai.py
```

### Desktop inference setup

1. Install or build llama.cpp with CUDA support and make `llama-server` available.
2. Open **Model Manager** in the llama.cpp tab to find and download a GGUF, or browse to a local GGUF.
3. Keep the inference endpoint on loopback (normally `http://127.0.0.1:8081/v1`).
4. Select the model and configure the server executable.
5. Use **Check setup** before starting the managed server.
6. Start the managed server, refresh models and run **Test inference**.

The managed desktop server is isolated to the RTX 2070 SUPER. The Quadro P4000 is reserved for transcoding and is not exposed to the llama.cpp process.

### Suggested starting settings

These are conservative starting points, not benchmark results or a guarantee that a model will fit:

| Setting | Starting point |
| --- | --- |
| Model | 7B–8B GGUF, Q4_K_M quantization |
| Context | 4096 tokens |
| GPU offload | Up to 99 layers |
| Temperature | 0.75 |
| Top P / Top K | 0.9 / 40 |
| Repeat penalty | 1.1 |
| Maximum reply | 120–180 tokens |

Actual memory use depends on the model architecture, quantization, context/KV cache and other GPU workloads. If a model does not load, try a smaller quantization/model or reduce context size.

Desktop configuration and data for existing installations remain under:

```text
~/.config/ollama-streamerbot-interface/
```

The established path is retained for compatibility; do not delete it as part of the product rebrand.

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

- [V1.1 roadmap and operator acceptance checklist](ROADMAP_V1.1.md)
- [Full project roadmap](ROADMAP.md)

This project is licensed under the [MIT License](LICENSE).
