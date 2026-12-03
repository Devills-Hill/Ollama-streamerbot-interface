#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
SETTINGS_FILE="${1:-$HOME/.config/ollama-streamerbot-interface/settings.json}"
MODEL_SOURCE="${2:-}"

if [[ ! -f "$ROOT_DIR/.env" ]]; then
  echo "Create .env from .env.example and set the RTX 2070 SUPER UUID before migrating." >&2
  exit 1
fi

mkdir -p "$ROOT_DIR/models"
if [[ -n "$MODEL_SOURCE" ]]; then
  [[ -f "$MODEL_SOURCE" && "$MODEL_SOURCE" == *.gguf ]] || {
    echo "Optional model path must point to an existing .gguf file." >&2
    exit 1
  }
  MODEL_NAME="$(basename "$MODEL_SOURCE")"
  install -m 644 "$MODEL_SOURCE" "$ROOT_DIR/models/$MODEL_NAME"
  python3 - "$ROOT_DIR/.env" "$MODEL_NAME" <<'PY'
import sys
from pathlib import Path
env_path = Path(sys.argv[1])
model_name = sys.argv[2]
lines = [line for line in env_path.read_text(encoding="utf-8").splitlines()
         if not line.startswith("MODEL_FILE=")]
lines.append(f"MODEL_FILE={model_name}")
env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
fi

TEMP_SETTINGS="$(mktemp)"
trap 'rm -f "$TEMP_SETTINGS"' EXIT
python3 - "$SETTINGS_FILE" "$TEMP_SETTINGS" <<'PY'
import json
import math
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

source = Path(sys.argv[1])
destination = Path(sys.argv[2])
raw = {}
if source.is_file():
    try:
        loaded = json.loads(source.read_text(encoding="utf-8"))
        raw = loaded if isinstance(loaded, dict) else {}
    except (OSError, ValueError):
        raise SystemExit("Legacy settings file is unreadable or invalid JSON.")

allowed = {
    "bot_login", "stream_url", "stream_events_json", "send_platform",
    "personality_state", "personality_preset", "personality_intensity",
    "trait_curiosity", "trait_humour", "trait_enthusiasm", "trait_sarcasm",
    "trait_friendliness", "trait_eccentricity", "response_length", "humour_level",
    "temperature", "top_p", "top_k", "repeat_penalty", "num_ctx", "num_predict",
    "context_messages", "stream_memory_enabled", "viewer_memory_enabled",
    "proactive_enabled", "inference_timeout", "custom_instructions",
}
settings = {key: value for key, value in raw.items() if key in allowed}
if "bot_login" in settings and (
    not isinstance(settings["bot_login"], str)
    or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", settings["bot_login"])
):
    settings.pop("bot_login")
url = settings.get("stream_url")
if isinstance(url, str):
    parsed = urlsplit(url)
    if parsed.scheme in {"ws", "wss"} and parsed.hostname in {"localhost", "127.0.0.1", "::1"}:
        netloc = "host.docker.internal" + (f":{parsed.port}" if parsed.port else "")
        settings["stream_url"] = urlunsplit((parsed.scheme, netloc, parsed.path, "", ""))
else:
    settings["stream_url"] = "ws://host.docker.internal:8080/"
# Never import passwords, local llama URLs, action allowlists, execution switches,
# desktop-only paths or GPU selections. Those must be configured separately.
destination.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
destination.chmod(0o600)
PY

echo "Starting Docker services and importing safe legacy settings..."
docker compose up -d
docker compose cp "$TEMP_SETTINGS" backend:/data/settings.json

echo "Migration complete."
echo "Legacy passwords, action permissions, local paths and GPU settings were deliberately not imported."
echo "Set STREAMERBOT_PASSWORD in .env if needed; confirm NVIDIA_GPU_UUID is the RTX 2070 SUPER UUID."
if [[ -n "$MODEL_SOURCE" ]]; then
  echo "Imported model: models/$MODEL_NAME (MODEL_FILE updated in .env)."
else
  echo "Copy an existing GGUF into ./models and set MODEL_FILE in .env if it is not already set."
fi
echo "Owner-curated viewer notes can be re-entered through the dashboard after reviewing them."
