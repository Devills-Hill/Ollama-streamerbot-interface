#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"
SETTINGS_FILE="${1:-$HOME/.config/localcast-ai/settings.json}"
LEGACY_SETTINGS_FILE="$HOME/.config/ollama-streamerbot-interface/settings.json"
if [[ ( $# -eq 0 || -z "${1:-}" ) && ! -f "$SETTINGS_FILE" && -f "$LEGACY_SETTINGS_FILE" ]]; then
  SETTINGS_FILE="$LEGACY_SETTINGS_FILE"
fi
MODEL_SOURCE="${2:-}"

if [[ ! -f "$ROOT_DIR/.env" ]]; then
  echo "Create .env from .env.example and configure the Streamer.bot connection before migrating." >&2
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
    "bot_login", "stream_url", "stream_events_json", "event_response_events_json", "send_platform",
    "personality_state", "personality_preset", "personality_intensity",
    "trait_curiosity", "trait_humour", "trait_enthusiasm", "trait_sarcasm",
    "trait_friendliness", "trait_eccentricity", "response_length", "humour_level",
    "temperature", "top_p", "top_k", "repeat_penalty", "num_ctx", "num_predict",
    "context_messages", "max_pending_replies", "action_cooldown_seconds", "deduplicate_events", "event_dedup_window_seconds",
    "stream_memory_enabled", "stream_memory_max_topics", "viewer_memory_enabled",
    "proactive_enabled", "proactive_quiet_period_seconds", "proactive_cooldown_seconds",
    "proactive_max_per_hour", "inference_timeout", "model", "custom_instructions",
}
settings = {key: value for key, value in raw.items() if key in allowed}
if not isinstance(settings.get("bot_login"), str) or not re.fullmatch(r"[A-Za-z0-9_]{1,25}", settings["bot_login"]):
    settings.pop("bot_login", None)
url = settings.get("stream_url")
try:
    parsed = urlsplit(url) if isinstance(url, str) else None
    if (parsed and parsed.scheme in {"ws", "wss"} and parsed.hostname
            and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment
            and (parsed.port is None or 1 <= parsed.port <= 65535)):
        if parsed.hostname in {"localhost", "127.0.0.1", "::1"}:
            netloc = "host.docker.internal" + (f":{parsed.port}" if parsed.port else "")
            settings["stream_url"] = urlunsplit((parsed.scheme, netloc, parsed.path, "", ""))
    else:
        settings["stream_url"] = "ws://host.docker.internal:8080/"
except ValueError:
    settings["stream_url"] = "ws://host.docker.internal:8080/"
if settings.get("personality_state") not in {"auto", "curious", "excited", "playful", "sarcastic", "thoughtful", "confused", "angry", "sad"}:
    settings.pop("personality_state", None)
# Retired presets are normalised during import so legacy character styling
# cannot be reintroduced into a new LocalCast AI installation.
if settings.get("personality_preset") == "Johnny 5-inspired":
    settings["personality_preset"] = "Balanced companion"
elif settings.get("personality_preset") not in {"Balanced companion", "Quiet observer"}:
    settings.pop("personality_preset", None)
if settings.get("response_length") not in {"concise", "balanced", "detailed"}:
    settings.pop("response_length", None)
if settings.get("send_platform") not in {"twitch", "youtube", "kick"}:
    settings.pop("send_platform", None)
for key, low, high in (
    ("personality_intensity", 0, 100), ("trait_curiosity", 0, 100),
    ("trait_humour", 0, 100), ("trait_enthusiasm", 0, 100),
    ("trait_sarcasm", 0, 100), ("trait_friendliness", 0, 100),
    ("trait_eccentricity", 0, 100), ("humour_level", 0, 100),
    ("temperature", 0, 2), ("top_p", 0.000001, 1),
    ("top_k", 0, 1000), ("repeat_penalty", 0.5, 2),
    ("num_ctx", 256, 131072), ("num_predict", 1, 8192),
    ("context_messages", 0, 200), ("max_pending_replies", 1, 1000),
    ("action_cooldown_seconds", 1, 3600),
    ("event_dedup_window_seconds", 1, 3600), ("stream_memory_max_topics", 1, 50),
    ("proactive_quiet_period_seconds", 60, 86400),
    ("proactive_cooldown_seconds", 60, 86400), ("proactive_max_per_hour", 0, 12),
    ("inference_timeout", 5, 120),
):
    value = settings.get(key)
    if value is not None and (
        isinstance(value, bool) or not isinstance(value, (int, float))
        or not math.isfinite(value) or not low <= value <= high
    ):
        settings.pop(key, None)
for key in ("deduplicate_events", "stream_memory_enabled", "viewer_memory_enabled", "proactive_enabled"):
    if key in settings and not isinstance(settings[key], bool):
        settings.pop(key, None)
for key, limit in (("model", 200), ("custom_instructions", 4000)):
    if key in settings and (not isinstance(settings[key], str) or len(settings[key]) > limit):
        settings.pop(key, None)
response_events = settings.get("event_response_events_json")
if response_events is not None:
    try:
        parsed_response_events = json.loads(response_events) if isinstance(response_events, str) and len(response_events) <= 4000 else None
        if (not isinstance(parsed_response_events, dict) or len(parsed_response_events) > 64
                or any(not isinstance(source, str) or not source or len(source) > 64
                       or not isinstance(events, list) or len(events) > 256
                       or any(not isinstance(event, str) or not event or len(event) > 128 for event in events)
                       or len(set(events)) != len(events)
                       for source, events in parsed_response_events.items())):
            raise ValueError()
        settings["event_response_events_json"] = json.dumps(parsed_response_events, ensure_ascii=False, separators=(",", ":"))
    except (ValueError, TypeError):
        settings.pop("event_response_events_json", None)
subscriptions = settings.get("stream_events_json")
try:
    parsed_subscriptions = json.loads(subscriptions) if isinstance(subscriptions, str) and len(subscriptions) <= 4000 else None
    if not isinstance(parsed_subscriptions, dict) or not parsed_subscriptions or len(parsed_subscriptions) > 64:
        raise ValueError()
    cleaned_subscriptions = {}
    for category, names in parsed_subscriptions.items():
        if not isinstance(category, str) or not category.strip() or len(category) > 64:
            raise ValueError()
        if (not isinstance(names, list) or len(names) > 256
                or any(not isinstance(name, str) or not name.strip() or len(name) > 128 for name in names)):
            raise ValueError()
        category_name = category.strip()
        canonical = next((existing for existing in cleaned_subscriptions if existing.casefold() == category_name.casefold()), category_name)
        target = cleaned_subscriptions.setdefault(canonical, [])
        seen = {name.casefold() for name in target}
        for name in names:
            normalized = name.strip()
            if normalized.casefold() not in seen:
                target.append(normalized)
                seen.add(normalized.casefold())
    cleaned_subscriptions = {category: names for category, names in cleaned_subscriptions.items() if names}
    twitch_events = {name.casefold() for category, names in cleaned_subscriptions.items() if category.casefold() == "twitch" for name in names}
    if not {"chatmessage", "streamonline", "streamoffline"}.issubset(twitch_events):
        raise ValueError()
    settings["stream_events_json"] = json.dumps(cleaned_subscriptions, ensure_ascii=False, separators=(",", ":"))
except (ValueError, TypeError):
    settings["stream_events_json"] = '{"Twitch":["ChatMessage","StreamOnline","StreamOffline"]}'
# Never import passwords, local llama URLs, action allowlists, execution switches,
# desktop-only paths or GPU selections. Those must be configured separately.
destination.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
destination.chmod(0o600)
PY

echo "Starting Docker services and importing safe legacy settings..."
bash docker-up.sh
# Write through the running app user so the settings file remains owned by
# the unprivileged container account (docker compose cp would create a root-owned
# file that appuser cannot later update when its mode is 0600).
docker compose exec -T backend python -c 'import json,os,sys,tempfile; data=sys.stdin.read(); json.loads(data); fd,path=tempfile.mkstemp(prefix=".settings-migrate-",dir="/data"); handle=os.fdopen(fd,"w",encoding="utf-8"); handle.write(data); handle.close(); os.chmod(path,0o600); os.replace(path,"/data/settings.json")' < "$TEMP_SETTINGS"

echo "Migration complete."
echo "Legacy passwords, action permissions, local paths and GPU settings were deliberately not imported."
echo "Set STREAMERBOT_PASSWORD in .env if needed; configure hardware and inference in the dashboard."
if [[ -n "$MODEL_SOURCE" ]]; then
  echo "Imported model: models/$MODEL_NAME (MODEL_FILE updated in .env)."
else
  echo "Copy an existing GGUF into ./models and set MODEL_FILE in .env if it is not already set."
fi
echo "Owner-curated viewer notes can be re-entered through the dashboard after reviewing them."
