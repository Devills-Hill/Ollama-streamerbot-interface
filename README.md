# Saint Prototypr NR5

A local Twitch chat companion with a curious, witty, Johnny 5-inspired personality. It runs in a Python desktop app, uses your local Ollama models for replies, and connects to Twitch through the Streamer.bot WebSocket API.

> **Current status:** Active development. The roadmap tracks implementation and remaining live-instance verification.

## Quick start (Linux)

### 1. Install system prerequisites

You need **Python 3.10+** and Tkinter.

On Arch Linux:

```bash
sudo pacman -S --needed python tk
```

On Debian or Ubuntu:

```bash
sudo apt install python3 python3-venv python3-tk
```

On Fedora:

```bash
sudo dnf install python3 python3-tkinter tk
```

### 2. Install the app

From the project directory, run:

```bash
bash install.sh
```

The installer creates a local `.venv` and installs the Python packages from `requirements.txt`. It does not replace system Python or install Ollama/Streamer.bot.

### 3. Start the app

```bash
.venv/bin/python streamerbot_ai.py
```

The installer is currently for Linux. On other platforms, install Python 3.10+ with Tkinter, create a virtual environment, install `requirements.txt`, and run `python streamerbot_ai.py`.

## What you need running

| Component | Purpose |
| --- | --- |
| **Ollama** | Runs the language model locally. Install Ollama separately and pull at least one model. |
| **Streamer.bot** | Connects the app to your Twitch channel and sends approved chat messages/actions. |
| **Twitch bot account** | The account Streamer.bot uses to read and send chat messages. |

Ollama's default local address is `http://127.0.0.1:11434`. Start Ollama and make sure at least one model is installed before opening the app. Use **Refresh models** in the app to discover them.

### NVIDIA GPU selection

The **Ollama** tab can detect NVIDIA cards with `nvidia-smi` and select automatic scheduling, one GPU, all detected NVIDIA GPUs, or CPU-only mode. It stores stable GPU UUIDs rather than relying on device numbering.

The selection is applied to the **Ollama server**, not to individual chatbot requests. Choose a GPU, save/copy the setting, then apply the copied `CUDA_VISIBLE_DEVICES` systemd override and restart Ollama as described by the app. A running Ollama service cannot be reassigned by the chatbot. If you choose all GPUs, Ollama decides whether to keep a model on one card or spread it across available cards based on memory requirements.

## Connect Streamer.bot

1. Open Streamer.bot and enable its **WebSocket Server**.
2. Note the WebSocket address and port. The usual local address is `ws://127.0.0.1:8080/`.
3. Set a WebSocket password in Streamer.bot. The app uses the documented challenge-response authentication; `SendMessage` requires authentication.
4. In the app's **Streamer.bot** tab, enter the WebSocket URL, password and your bot account's Twitch login.
5. Save settings, connect, then use **Refresh capabilities** to load the events, platforms, actions, commands and code triggers available from that Streamer.bot instance.

If Streamer.bot is on another computer, use that computer's reachable LAN address instead of `127.0.0.1`. Do not expose the WebSocket server directly to the public internet.

## How Number 5 behaves

- Replies only when a viewer mentions `@saint_prototypr_nr5` or directly replies to that account.
- Uses a persistent, model-independent character identity. Changing Ollama models does not replace his personality.
- Includes eight conversational states: curious, excited, playful, sarcastic, thoughtful, confused, angry and sad.
- Keeps a bounded conversation context and clears stream-session context at stream boundaries.
- Offers optional stream topics, owner-curated community jokes and owner-managed per-viewer notes. Memory features are configurable and privacy-limited.
- Supports configurable Streamer.bot event subscriptions and privacy-reduced event awareness.
- Can send replies through Streamer.bot to supported connected platforms. Incoming chat triggering is currently Twitch-based.

## Safety and privacy

- Viewer notes are owner-managed, keyed by numeric Twitch user ID, and only supplied to the matching viewer's reply context. Notes are not automatically mined from chat.
- The channel owner uses the channel rules as the viewer notice mechanism; there is no separate chatbot opt-in command.
- Streamer.bot action execution is **off by default**. It requires an explicit allowlist, fixed owner-configured arguments, cooldown checks and a fresh confirmation for each manual run. Discovering an action does not execute it.
- WebSocket passwords and local settings are stored on your machine. Keep your configuration directory private.

Local data is stored under:

```text
~/.config/ollama-streamerbot-interface/
```

This includes settings, owner-managed viewer memory and the action audit log.

## Useful app areas

| Area | What it controls |
| --- | --- |
| **Ollama / Generation** | Model selection, NVIDIA GPU selection, generation settings and context limits. |
| **Streamer.bot** | WebSocket connection, event subscriptions, capability discovery, chat output and guarded manual execution. |
| **Personality** | Presets, personality state/intensity, traits, response length, humour and preview chat. |
| **Memory** | Temporary stream memory, owner-managed viewer notes and community running jokes. |

## Troubleshooting

**No Ollama models appear**
- Confirm Ollama is running.
- Check `http://127.0.0.1:11434/api/tags` in a browser.
- Pull a model if the local model list is empty, then press **Refresh models**.

**The app cannot connect to Streamer.bot**
- Confirm the WebSocket server is enabled.
- Check the URL, port, password and network/firewall rules.
- If authentication is enforced, make sure the password is entered in the app.

**The bot does not reply**
- Confirm the configured bot login matches the Twitch account.
- The trigger must mention `@saint_prototypr_nr5` or be a direct reply to that account.
- Check the Activity log and WebSocket diagnostics for rejected events or send errors.

**The installer reports missing Tkinter**
- Install the Tkinter package for your Linux distribution using the commands above, then run `bash install.sh` again.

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
