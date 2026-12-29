# Development, Update, Testing and Verification Guide

This guide is the operating procedure for making changes to **LocalCast AI** and proving that each change works. It covers the developer workflow, local tests, Docker deployment, model/inference checks, native Twitch OAuth/EventSub/chat, Native Actions, Commands & Redeems, data safety and recovery.

The project is developed on the `develop` branch. The supported application is the Docker/browser dashboard with llama.cpp inference and the application's native Twitch integration, Native Actions, and Commands & Redeems. External Streamer.bot runtime/client integrations, the former Tkinter desktop interface and installer have been retired. `streamerbot_ai.py` is a retired-entrypoint notice only. The supported runtime is `webapp.py` plus `headless_runtime.py`; production modules must not import the retired module.

> **Project rules**
>
> - Work only in the designated project repository.
> - Read `ROADMAP_V2.0.md` before choosing work. It is the canonical roadmap; update it when work is completed, deferred or newly discovered.
> - Never use GitHub Actions. Run checks manually in a developer checkout or on the target host.
> - Never claim a test, deployment, Twitch delivery or GPU check passed unless it was actually run and its result inspected.
> - Preserve the persistent Docker volumes. Never use `docker compose down -v` as a routine update or troubleshooting step.
> - Configure inference GPU selection explicitly in the dashboard; never assume a fixed GPU identity or change unrelated host GPU assignments.
> - Keep secrets out of source, commits, screenshots and chat. Do not paste bearer tokens, Streamer.bot passwords or private backup contents into issue reports.

---

## 1. Understand the deployment before changing it

### Main components

| Component | Responsibility | Important files |
|---|---|---|
| Browser dashboard and API | Settings, model manager, memory controls, diagnostics and owner actions | `web/index.html`, `webapp.py` |
| Headless runtime | Addressed Twitch chat, prompt assembly, conversation state and sending replies | `headless_runtime.py` |
| Personality | Character voice, prompt construction and state | `personality.py`, `character_guide.py` |
| Viewer memory | Owner-managed per-viewer notes, validation, privacy and retention | `viewer_memory.py` |
| Character continuity | Owner-curated persistent curiosity cards | `character_continuity.py` |
| Native Twitch transport/provider | OAuth token lifecycle, EventSub WebSocket, Helix chat delivery and provider lifecycle | `twitch_user_oauth.py`, `twitch_eventsub.py`, `twitch_chat_sender.py`, `twitch_provider_adapter.py`, `provider_registry.py` |
| Native Actions | Validated action definitions, bounded execution, triggers, queues and execution history | `action_definitions.py`, `action_execution.py`, `action_service.py`, `action_trigger_router.py` |
| Commands & Redeems | Native command/reward profiles, event dispatch, deduplication and recovery | `command_redeem_*.py` |
| llama.cpp integration | Local inference requests and response validation | `llama_runtime.py` |
| Model manager | GGUF discovery, download, validation and selection | `model_manager.py` |
| Settings | Defaults, validation and persisted configuration | `runtime_settings.py`, `settings_storage.py` |
| Docker deployment | Build, startup, GPU selection, model recovery and persistent volumes | `Dockerfile`, `docker-compose.yml`, `docker-up.sh`, `docker-deploy.sh` |
| Native Twitch runtime | Registers the native provider, queues normalized events and applies final outbound safety interlocks | `headless_runtime.py` |

Read the relevant code and tests before editing. `streamerbot_ai.py` is not a compatibility runtime: it is a notice-only retired entrypoint, and production code must not import it. Runtime changes belong in the supported browser/headless modules and their dedicated policy/domain helpers. A dashboard control is not complete just because its HTML exists: it must load the setting, validate it, save it, affect runtime behaviour, and survive a reload.

### Known runtime topology

The current setup described by the project is:

- Linux host: Docker Engine, dashboard container and llama.cpp container.
- Dashboard: normally `http://127.0.0.1:8000` on the Linux host.
- Twitch is accessed directly by the native provider from the backend container; no external Streamer.bot process or Windows command bridge is part of the supported runtime.
- Inference GPU: RTX 2070 SUPER, 8 GB VRAM.
- Quadro P4000: reserved for transcoding, not llama.cpp.

Do not assume these addresses, container names or hardware assignments on another machine. Confirm them on the target host.

---

## 2. The standard development cycle

Use this cycle for every feature or bug fix. Do not combine a large collection of unrelated changes into one unreviewable commit.

### Step 1 — Establish the current state

From the repository checkout:

```bash
cd ~/localcast-ai
git branch --show-current
git status --short
git log -5 --oneline
```

Expected branch: `develop`.

- If the working tree has changes, inspect them before doing anything. Do not discard work you do not understand.
- Do not deploy with uncommitted tracked changes. The deployment script deliberately refuses to overwrite tracked local work.
- Preserve unrelated untracked files. The deploy script checks whether an incoming tracked path would collide with one.
- If the checkout is not on `develop`, stop and deliberately switch to the intended branch only after protecting local work.

Update the checkout when it is safe to do so:

```bash
git fetch origin
git pull --ff-only origin develop
```

Do not use a merge commit to paper over divergence. If fast-forward fails, inspect the branch and reconcile the local work first.

### Step 2 — Read the roadmap

```bash
less ROADMAP_V2.0.md
```

Before coding:

1. Find the relevant feature or bug in the roadmap.
2. Check whether it is an implementation task, a test task or a live-host verification task.
3. Read any notes attached to the item. Some code is already implemented while its target-host verification remains open.
4. Choose one coherent task and identify the files and tests likely to be affected.

Do not mark an item complete merely because code was committed. Use the completion rules in section 9.

### Step 3 — Reproduce and define expected behaviour

Write down:

- What currently happens.
- What should happen instead.
- The exact input and expected output/state.
- What must not change.
- Whether the behaviour is offline-testable or needs Docker, a model, Streamer.bot, Twitch or the Windows VM.

For a bug, reproduce it with the smallest safe input before editing. For a new setting, define its default, valid range, persistence behaviour and backwards-compatible behaviour for installations that do not yet have the setting.

### Step 4 — Trace the complete path

Follow the data through all relevant layers. For a dashboard setting, for example:

1. HTML control.
2. Browser settings load.
3. Browser save payload.
4. API request parsing and validation.
5. Persisted settings/defaults.
6. Runtime read/use.
7. Tests for defaults, bounds, persistence and actual behaviour.
8. README/roadmap documentation.

For a chat reply, trace:

1. Streamer.bot event or command arguments.
2. Authentication and event validation.
3. Viewer identity and addressed-message detection.
4. Prompt construction and memory isolation.
5. llama.cpp request and response validation.
6. Stale-response/cancellation handling.
7. Streamer.bot send request and acknowledgement.

Avoid fixing only the visible symptom if the actual defect is earlier or later in the path.

### Step 5 — Implement the smallest complete change

- Reuse existing validation and helper functions where appropriate.
- Preserve current API contracts and existing Streamer.bot commands unless the task explicitly changes them.
- Keep secrets out of logs and audit events.
- Use bounded inputs, explicit timeouts and safe file handling.
- Fail closed for invalid persisted data rather than silently overwriting it.
- Add or update tests in the same change.
- Update user-facing documentation if setup, defaults, controls or behaviour changed.

### Step 6 — Run checks in increasing cost order

Run focused tests first, then the relevant suite, then the full suite. Follow section 3.

### Step 7 — Review the diff

```bash
git diff --check
git diff --stat
git diff
git status --short
```

Look for unrelated changes, secrets, generated files, debug output, accidental default changes and tests that assert implementation details rather than behaviour.

### Step 8 — Commit a coherent change

```bash
git add path/to/changed_file.py path/to/test_file.py
git commit -m "Describe the behaviour changed"
git status --short
```

Use a clear commit message. Do not add `.env`, model files, logs, backups, tokens or local data.

### Step 9 — Update the roadmap

Update the matching roadmap item and its notes. Keep implementation complete and runtime verification pending as separate statuses when appropriate. Recalculate the completion count using the checklist boxes, not an estimate.

### Step 10 — Deploy only after the change is ready

Use the deployment procedure in section 5. Do not use GitHub Actions.

---

## 3. Automated tests and static checks

Run tests with Python 3.12, matching the backend Docker image. The suite uses standard-library `unittest` discovery, and a small number of tests also import `pytest` helpers. Install the dedicated development requirements so both runtime imports (including `websocket-client`) and test-only imports are present.

### 3.1 Prepare the Python environment

```bash
python3.12 --version
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Use `requirements.txt` for production/runtime dependencies only; keep test tooling in `requirements-dev.txt`. Do not add test-only packages to the production Docker image. If the host only provides a different Python minor version, use a Python 3.12 environment rather than treating version-specific failures as application regressions.

### 3.2 Run a focused test

Use the test file related to the changed component. Examples:

```bash
python -m unittest discover -s tests -p 'test_viewer_conversation_memory.py' -v
python -m unittest discover -s tests -p 'test_webapp.py' -v
python -m unittest discover -s tests -p 'test_headless_runtime.py' -v
python -m unittest discover -s tests -p 'test_character_continuity.py' -v
python -m unittest discover -s tests -p 'test_streamerbot_connection.py' -v
python -m unittest discover -s tests -p 'test_model_manager.py' -v
```

Run the test that covers the changed module and the tests for the layer that calls it. For example, a viewer-memory change should normally run both viewer-memory tests and web-app/runtime tests.

### 3.3 Run the complete test suite

The web application defaults to `/data` in Docker. On a host machine, set `APP_DATA_DIR` to a disposable writable directory before starting test discovery. This matters because unittest imports test modules in filename order, and some modules import `webapp` before `test_webapp.py` has configured its own temporary directory. Never point this variable at the live Docker data volume for tests.

```bash
TEST_DATA_DIR="$(mktemp -d)"
trap 'rm -rf "$TEST_DATA_DIR"' EXIT
export APP_DATA_DIR="$TEST_DATA_DIR"
python -m unittest discover -s tests -v
```

Run the command from the repository root with the project's virtual environment activated. Do not run the suite with bare system Python unless its dependencies are installed and `APP_DATA_DIR` is set as above.

Record:

- Exact command.
- Pass/fail result.
- Number of tests run, if reported.
- First failure and traceback if it fails.
- Python version and relevant dependency versions.

Fix failures caused by the change. Do not hide failures by deleting assertions, skipping tests or weakening validation. If a failure is unrelated, document why and leave it visible.

### 3.4 Compile Python files

```bash
python -m compileall -q *.py tests
```

This checks syntax/bytecode compilation; it does not prove imports, runtime behaviour, network connectivity or model inference.

### 3.5 Run the consolidated local test runner

From the repository root, choose the narrowest mode appropriate to the change:

```bash
# Fast cross-subsystem confidence before integration
bash run-tests.sh --smoke

# One affected test module while iterating
bash run-tests.sh --focus test_action_queue.py

# Dashboard UI contract tests
bash run-tests.sh --ui

# Full integration gate with branch coverage
bash run-tests.sh --all
```

`--smoke` runs the curated provider-contract, offline-replay, Actions-execution, Commands & Redeems, safety-control and UI-contract groups. `--focus` discovers only the matching `test_*.py` module (the argument must be a filename pattern without a path). `--ui` runs the dashboard UI contract module. These three modes do not collect coverage. `--all` runs the complete Python unittest suite under branch coverage.

Every mode also runs the runner's host-side static checks: Bash syntax checks for the deployment scripts, JavaScript syntax checks when Node.js is installed, Python compilation and Docker Compose configuration validation when Docker Compose is available. Missing optional host tools are reported as SKIP; a missing coverage dependency is a failure for `--all`.

Each invocation allocates its own uniquely named report directory and ZIP archive beneath `test-results/`, including when multiple runs start during the same second. The report records the selected mode, environment, test output, failures and available static-check results.

Install development dependencies first so coverage is available:

```bash
python -m pip install -r requirements-dev.txt
```

The report contains `coverage.txt` as well as the Python, static-check and failure logs. Missing coverage is a failure for `--all`; missing Node.js or Docker Compose is reported as SKIP because those external tools are not installed. Install them to make those checks run. Compose validation uses `docker compose config --quiet`; it does not build images, start containers, access GPUs or deploy. Python bytecode and coverage data are written under the runner's disposable temporary directory, not into the checkout. Tests use disposable application data.

`--ui` remains a faster UI-contract-only mode and does not collect coverage. The runner does not use GitHub Actions.

### 3.6 Check shell scripts

```bash
bash -n docker-deploy.sh
bash -n docker-up.sh
bash -n backup.sh
bash -n restore.sh
bash -n migrate-desktop.sh  # one-time legacy data importer; not an application installer
```

A successful `bash -n` means the shell parser accepted the script. It does not execute Docker commands or prove the script is safe on the target host.

### 3.7 Validate Docker Compose syntax

On a host with Docker Compose and a configured `.env`:

```bash
docker compose config --quiet
```

This validates the rendered Compose configuration. It does not build images, start containers, verify GPU access or load the model.

### 3.8 Test-specific expectations

```bash
bash -n docker-deploy.sh
bash -n docker-up.sh
bash -n backup.sh
bash -n restore.sh
bash -n migrate-desktop.sh  # one-time legacy data importer; not an application installer
```

A successful `bash -n` means the shell parser accepted the script. It does not execute Docker commands or prove the script is safe on the target host.

### 3.6 Validate Docker Compose syntax

On a host with Docker Compose and a configured `.env`:

```bash
docker compose config --quiet
```

This validates the rendered Compose configuration. It does not build images, start containers, verify GPU access or load the model.

### 3.7 Test-specific expectations

| Area | Minimum useful automated coverage |
|---|---|
| Settings | Defaults, valid values, invalid values, missing keys, persisted reload |
| Viewer memory | Schema, numeric viewer-ID isolation, retention, invalid file, symlink rejection, deletion |
| Character continuity | Relevant match, unrelated message, inactive card, invalid store, privacy boundaries |
| Personality | Character/voice prompt contract, state changes, no accidental prompt regressions |
| Runtime | Addressed-chat gating, offline chat, state reset, stale reply handling, memory isolation |
| Streamer.bot | Authentication challenge, request correlation, timeout, disconnect/reconnect, subscription restoration |
| Model manager | GGUF-only filtering, path validation, symlink/traversal rejection, checksum, partial download/resume |
| Web API | Authentication mode, validation, status codes, safe error responses, persistence |
| Deployment scripts | Shell syntax and isolated tests for path/GPU/model selection logic where available |

A unit test that mocks a socket or HTTP response is valuable, but it is not the same as a live connection test.

---

## 4. Local API and dashboard verification

Do this after unit tests and before Twitch-facing tests.

### 4.1 Check the service

On the Docker host:

```bash
docker compose ps
docker compose logs --tail=200 backend
curl -fsS http://127.0.0.1:8000/healthz
curl -i http://127.0.0.1:8000/readyz
```

Interpretation:

- `/healthz` is a liveness check: the backend process is responding.
- `/readyz` is a model-readiness check: it depends on llama.cpp being available and ready.
- A healthy backend with an unavailable model can be correct during first-run model download.
- Do not treat HTTP success from `/healthz` as proof that inference is ready.

If the configured web port is not 8000, use the actual `WEB_PORT` from the private `.env`.

### 4.2 Check the dashboard

Open the dashboard from the Linux host at the configured address. Verify:

1. The page loads without browser-console errors.
2. The expected access mode is active.
3. Settings load and show the expected defaults.
4. Change one harmless setting, save, reload the page and verify it persisted.
5. Check that invalid values are rejected with a useful message.
6. Verify that controls are disabled or hidden when their prerequisites are unavailable.
7. Confirm that no secrets are rendered into the page or returned in normal diagnostics.

For LAN access, use a second trusted device on the same private network and connect using the host's private IP address (or localhost on the host). Public DNS hostnames are deliberately rejected by the Host check to reduce DNS-rebinding risk. Do not expose port 8000 to the public internet as a test.

### 4.3 API authentication

Test the configured mode, not an assumed mode:

- In `lan` mode, private/loopback clients are permitted according to the application's access checks; public client addresses and public Host names must be rejected.
- In `token` mode, requests must include the bearer token.
- Verify that unauthenticated requests are rejected where required.
- In LAN mode, verify same-origin dashboard mutations succeed but cross-site POST/DELETE requests are rejected, including bodyless runtime start/stop requests.
- Verify JSON-body endpoints reject `text/plain` and other non-JSON media types; the Streamer.bot command bridge must continue to work as a non-browser client without an `Origin` header.
- Never put a real token in a committed script, shell history that will be shared, issue report or screenshot.
- Do not change firewall rules or publish the dashboard publicly to make a test easier.

### 4.4 Persistent data

Inspect volume names and mounts without deleting anything:

```bash
docker volume ls | grep -E 'nr5-(data|models)'
docker inspect localcast-ai-web --format '{{json .Mounts}}'
```

The expected persistent data and model volumes are normally named with the Compose project prefix, for example:

- the existing legacy Compose data volume (name retained for installed deployments)
- the existing legacy Compose models volume (name retained for installed deployments)

Verify the actual names before running any maintenance command. The deployment helper also recognises `saint-nr5-web` as a legacy container fallback for installations created under the former project identity. Never use `docker compose down -v` to test persistence.

---

## 5. Safe Docker update and deployment procedure

### 5.1 Before deployment

On the Linux host:

```bash
cd <project-checkout-directory>
git branch --show-current
git status --short
git log -3 --oneline
```

Confirm:

- Branch is `develop`.
- All intended changes are committed.
- No tracked changes are pending.
- Any untracked local files are understood and will not collide with incoming repository files.
- `.env` exists and has the correct RTX 2070 SUPER UUID.
- There is sufficient disk space for the image build and any model operation.
- The current persistent data/model volumes are present.
- The current deployment can be backed up.

### 5.2 Back up before replacing the running application

Use the repository backup helper:

```bash
bash backup.sh
```

Or choose a private destination:

```bash
bash backup.sh /secure/path/nr5-backup
```

Protect the backup. It may contain the bearer token, settings, viewer notes, audit data, model files and private environment configuration. Do not upload it to a public issue or repository.

Check that the backup command completed successfully and that the expected backup files exist. A command returning non-zero is a stop condition; do not continue with deployment until understood.

### 5.3 Run the supported update helper

```bash
bash docker-deploy.sh
```

The helper is designed to:

1. Require the `develop` branch and a safe tracked working tree.
2. Fetch `origin/develop` and fast-forward only.
3. Detect collisions between incoming tracked paths and local untracked paths.
4. Validate Docker, Compose, credentials configuration and the configured web port before stopping the project.
5. Stop/remove this Compose project's containers without deleting volumes.
6. Remove only recognized stale fixed-name containers for this application.
7. Pull the current llama.cpp server image.
8. Rebuild the backend.
9. Invoke `docker-up.sh` to validate the GPU and select/recover the model.
10. Preserve the named data and model volumes.

Read the output. If it stops with an error, do not improvise with broad `docker rm`, `docker system prune`, volume deletion or killing unrelated processes. Diagnose the exact reported precondition first.

The deploy script fetches the latest `develop` branch. Therefore, commit/push the intended change to that branch before using it on the target host.

### 5.4 Post-deploy checks

```bash
docker compose ps
docker compose logs --tail=200 backend
docker compose logs --tail=200 llama
curl -fsS http://127.0.0.1:8000/healthz
curl -i http://127.0.0.1:8000/readyz
```

Then verify the dashboard, persisted settings, selected model and runtime status. Do not infer success solely from the deploy script's final message.

### 5.5 If deployment fails

1. Save the exact terminal output.
2. Check `docker compose ps -a`.
3. Inspect only the relevant service logs.
4. Check whether the backend or inference container is actually running.
5. Check the named volumes still exist.
6. Identify whether the failure is Git, Docker/Compose, port conflict, GPU validation, model selection, model load or application startup.
7. Fix the specific cause and rerun the documented procedure.

Do not delete volumes or manually remove containers belonging to other projects. If rollback is necessary, restore using the repository's `restore.sh` only after confirming the backup and understanding that restore replaces current persistent data.

---

## 6. Model and GPU verification

The target machine's actual GPU and VRAM behaviour cannot be proven by unit tests.

### 6.1 Confirm GPU identity

```bash
nvidia-smi --query-gpu=name,uuid,memory.total,memory.used --format=csv
```

Verify that:

- The GPU UUIDs selected in **System → Hardware & inference settings** match the devices intended for inference.
- Only those selected UUIDs are exposed to the llama.cpp container.
- The separate telemetry monitor has utility-only access and does not receive CUDA compute access.
- CPU-only mode exposes no inference GPU devices.

Do not change GPU-layer settings simply to make a model start. First collect the llama.cpp logs, VRAM use and selected model/context configuration.

### 6.2 Verify model file selection

The model must be in the persistent `nr5-models` volume and must be a real GGUF file. The startup helper validates the GGUF signature and guards against unsafe paths and symlinks.

Check the dashboard's selected model and the `MODEL_FILE` fallback. The dashboard selection takes precedence when present. Do not assume a filename in `.env` means the file exists in the volume.

A safe inventory check:

```bash
docker compose exec -T backend python - <<'PY'
from pathlib import Path
root = Path("/models").resolve()
for path in sorted(root.rglob("*.gguf")):
    if path.is_symlink():
        print("SYMLINK (ignored):", path.relative_to(root))
        continue
    try:
        resolved = path.resolve(strict=True)
        if not resolved.is_relative_to(root) or not resolved.is_file():
            continue
        with resolved.open("rb") as stream:
            signature = stream.read(4)
        print("GGUF" if signature == b"GGUF" else "INVALID", path.relative_to(root))
    except OSError as exc:
        print("UNREADABLE", path.relative_to(root), type(exc).__name__)
PY
```

This inventories files; it does not verify a full model checksum or prove the model can load.

### 6.3 Verify llama.cpp startup

```bash
docker compose --profile inference ps
docker compose logs --tail=250 llama
curl -i http://127.0.0.1:8000/readyz
```

The llama.cpp service is internal to the Compose network and normally has no published host port. Use the backend's readiness endpoint and container logs rather than exposing the inference port.

Confirm:

- The expected GGUF path is loaded.
- The llama.cpp Compose command includes `--jinja` so the GGUF's Jinja chat template is used.
- Qwen3.5 requests include `chat_template_kwargs: {enable_thinking: false}` (and `reasoning_effort: none`) as specified by the pinned model card.
- llama.cpp reaches its ready/healthy state.
- The backend reports inference readiness.
- A real local generation returns non-empty user-facing `message.content`; reasoning metadata must not be mistaken for the reply.
- No CUDA allocation, model-format, context-size or out-of-memory error is present.

### 6.4 Verify generation quality and performance

Use the same small, repeatable prompt set for each model/quantization. Include:

- A normal addressed chat question.
- A short humour request.
- A multi-instruction request.
- A request that exercises the owner-configured companion profile and voice.
- A request that should remain on-topic without introducing unrelated fictional references.
- A request that exercises a relevant owner-authored profile detail, if one is configured.
- A PP command example with a known supplied measurement, to check interpretation and directness.

Record model filename, quantization, context size, GPU use, response latency and representative output. Compare instruction following, relevance, humour, character consistency and latency. Do not choose a model based on one funny response.

Never send test messages to a public channel unless the owner explicitly intends that test.

---

## 7. Streamer.bot and Twitch end-to-end verification

Only do this after unit tests, API checks, Docker readiness and local inference are healthy.

### 7.1 Verify the connection

On the Windows VM, open Streamer.bot and confirm its WebSocket server is enabled and reachable from the Docker host/container. Check the configured host, port and authentication password.

On the Linux host, verify the VM address and network route using the host's actual VM configuration. Do not assume an old VM address remains assigned.

In the dashboard/runtime diagnostics, verify:

1. Streamer.bot connection reaches Connected.
2. Authentication succeeds when enabled.
3. Event/capability discovery completes.
4. Required subscriptions are acknowledged.
5. The connection remains stable for several minutes.
6. A controlled restart/disconnect restores the connection and subscriptions.

Do not enable owner actions or broad event reactions as part of a connection smoke test.

### 7.2 Safe chat test

Use a private test channel or a clearly announced low-risk test window. Start with a simple addressed message:

- Mention the bot account directly.
- Verify that the runtime counts the message.
- Verify that a generation request occurs.
- Verify that the generated reply is sent exactly once.
- Verify that the message is not duplicated by both Python stdout and Streamer.bot.
- Verify that an unrelated chat message does not trigger a reply.

Addressed replies are intended to work while the channel is offline as long as Streamer.bot is connected. Optional proactive messages and event reactions are separately gated by live-stream status and their own settings.

Test offline addressed chat without enabling proactive output.

### 7.3 Verify the existing Python command bridge

The supported Streamer.bot command client is `streamerbot-command.py`. Keep the established argument contract unless the task explicitly calls for changing it. The known command shape is:

```text
streamerbot-command.py %rawInput%  their pp measures out at %randomNumber% cm long make a joke about it!
```

Streamer.bot expands `%rawInput%` to the invoking viewer name before the script runs; the client joins the supplied arguments and separates that first name token from the unchanged message text. Preserve the spacing and argument-expansion behaviour in the actual action.

The Windows VM should point the script at the Linux host dashboard. In the existing network arrangement the host gateway has been `192.168.122.1`, but verify the address first. Example PowerShell environment setup for the current terminal:

```powershell
$env:LOCALCAST_API_URL = "http://192.168.122.1:8000"
py .\streamerbot-command.py testusername "their pp measures out at 12 cm long make a joke about it!"
```

Use a safe test username and a known measurement for the manual test. Do not share a real API token. If token mode is enabled, configure the token privately in the VM's environment using the approved secret-handling method; never hardcode it in the script or commit it.

Verify:

1. Streamer.bot expands `%username%` and `%randomNumber%` as expected.
2. The Python script receives the intended argument boundaries.
3. The backend recognises the PP joke as a fictional RNG measurement gag, not a profile picture.
4. The prompt receives the exact numeric measurement and viewer context where supported.
5. A direct, cheeky joke is generated.
6. The reply is sent once through Streamer.bot.
7. The correct viewer identity is used for per-viewer memory, if identity resolution is supported by that invocation.

Test the exact original action, not only a hand-typed approximation. A manual Python invocation proves the script/API path, but not Streamer.bot's placeholder expansion.

### 7.4 Owner actions and event reactions

Keep manual action execution disabled by default. Before any action test:

- Use a harmless test action with no external side effects.
- Confirm the exact discovered action ID.
- Confirm the allowlist and fresh typed confirmation work.
- Verify cooldown and audit behaviour.
- Do not test destructive, financial, moderation or public-facing actions casually.

For event reactions, enable one low-risk category at a time. Verify subscription, category filtering, cooldown, hourly cap and that the reaction is suppressed when its prerequisites are not met. Disable it again after the test.

---

## 8. Feature-specific verification recipes

Use these recipes when the matching area changes.

### 8.1 Settings or dashboard control

1. Verify the default on a clean settings store.
2. Load the dashboard and check the visible default.
3. Enter a valid value and save.
4. Reload the page and verify persistence.
5. Enter below-minimum, above-maximum and wrong-type values.
6. Confirm the API rejects invalid data and the previous valid value remains intact.
7. Verify the runtime actually uses the saved value.
8. Verify existing installations with the setting absent still behave safely.

### 8.2 Viewer memory and retention

1. Use a test viewer record with a numeric Twitch user ID.
2. Confirm notes are only included for the matching ID.
3. Confirm another viewer receives none of those notes.
4. Confirm disabled viewer memory does not inject notes.
5. With retention set to 0, create an old test file timestamp and confirm it is preserved.
6. With a short retention period, create a test file older than that period and confirm it expires on access.
7. Confirm invalid JSON/schema fails closed and is not silently overwritten.
8. Confirm symlink/non-regular file paths are rejected.
9. Confirm deletion removes only the intended viewer record.
10. Do not use real viewer personal information in test fixtures.

Retention applies to the whole viewer-memory store based on its file modification time, not an independent expiry clock for each viewer record. Make that distinction clear when interpreting the result.

### 8.3 Owner-configured companion profile

1. Confirm the active character profile is the owner-configured profile shown in Character Identity; do not assume a bundled fictional character or film persona.
2. Confirm the profile and voice guidance are included in the effective system prompt.
3. Ask ordinary questions and verify the configured tone remains recognisable while answers stay relevant and direct.
4. Ask unrelated questions and confirm the runtime does not inject arbitrary fictional/movie references.
5. If the owner has supplied profile details or curiosity notes, verify they are used only when relevant and do not override the current request or safety rules.
6. Verify the configured personality preset is one of the supported choices and that a missing/legacy preset resolves to the neutral Balanced companion default.
7. Verify stream-context reset clears only transient stream context; it must not erase the saved owner profile or persistent owner-authored details.
8. Verify the assistant does not claim it researched, performed actions or made progress between streams unless that work actually occurred.

### 8.4 Streamer.bot reconnect and subscriptions

1. Start runtime with Streamer.bot available.
2. Confirm authenticated connection and subscription acknowledgements.
3. Stop/restart Streamer.bot.
4. Confirm the runtime reconnects without manual dashboard restart.
5. Confirm subscriptions are restored.
6. Confirm pending requests time out/resolve safely and do not get misattributed to later requests.
7. Confirm no duplicate chat replies are emitted after reconnect.
8. Force a disconnect while a reply is queued or inference is in flight; verify the old session generation is invalidated and no stale reply is delivered after reconnect.
9. Verify event reactions remain live-only and a reaction queued before disconnect is discarded rather than sent in the next session.
10. Confirm shutdown exits cleanly.

### 8.5 Model Manager and downloads

1. Search for a repository and inspect its model files.
2. Confirm only valid GGUF weights are offered for inference.
3. Confirm unsafe paths and symlinks are rejected.
4. Paste a normal `resolve/main` or tag URL and verify the Hub API resolves that exact revision to a full commit SHA and confirms the file exists in the GGUF catalogue.
5. Start a small or controlled download first.
6. Interrupt it deliberately and verify resume behaviour against the same repository, file path and immutable commit revision.
7. Confirm a second repository/revision using the same destination filename does not reuse the first source's partial bytes; direct URLs are pinned to full commit SHAs before download.
8. Note that legacy `.<filename>.part` files from earlier versions are intentionally not resumed because their source identity cannot be proven; inspect and remove them manually only after confirming they are obsolete.
9. Verify final file size and checksum when a trusted checksum is available.
10. Select the downloaded GGUF and verify selection persists after dashboard/container restart.
11. Start inference and verify the selected model actually loads.
12. Confirm a missing/invalid selected model does not leave an old unintended model serving.

A mocked downloader test does not prove a real Hugging Face transfer can resume. A successful download does not prove llama.cpp can load the file.

---

## 9. What counts as complete?

Keep these evidence levels separate.

| Status | Meaning | Evidence needed |
|---|---|---|
| Implemented | Code and required UI/API/documentation are present | Reviewed source diff |
| Unit-tested | Focused automated tests pass | Test command and passing output |
| Regression-tested | Relevant wider suite passes | Suite command and passing output |
| Built | Docker image builds successfully | Build output and image identity |
| Deployed | Target host is running the intended commit/image | Git commit, image/container inspection |
| Integration-tested | Components communicate correctly | Real API/DB/socket/model result |
| Live-verified | Actual target Streamer.bot/Twitch workflow works | Observed event, generation and delivery |
| Complete | All acceptance criteria for that roadmap item are satisfied | Evidence for every required level |

A roadmap item that says “rebuild and verify on the target host” must not be checked merely because its source code and unit tests are complete. Keep it open until the target-host verification is performed.

When recording a test, include the date, commit, exact command, environment (local/host/container/Windows VM), result and any limitations. Redact secrets and personal viewer information.

---

## 10. Troubleshooting: evidence to collect first

Collect the smallest relevant evidence before changing code or restarting services.

### Backend/API problem

```bash
docker compose ps -a
docker compose logs --since=10m --tail=250 backend
curl -i http://127.0.0.1:8000/healthz
curl -i http://127.0.0.1:8000/readyz
```

### Inference/model problem

```bash
docker compose --profile inference ps -a
docker compose logs --since=10m --tail=300 llama
nvidia-smi
```

### GPU identity problem

```bash
nvidia-smi --query-gpu=name,uuid,memory.total,memory.used --format=csv
docker compose exec -T backend python -c 'from pathlib import Path; from hardware_detection import read_hardware_settings; print(read_hardware_settings(Path("/data")))'
```

Redact private configuration before sharing. Compare the inventory with the saved dashboard selection; redact host details before sharing diagnostic output.

### Streamer.bot connection problem

Collect:

- Runtime connection status and recent sanitized log lines.
- Streamer.bot WebSocket enabled/port status.
- Whether authentication is enabled (not the password).
- VM IP and host reachability result.
- Whether the event catalog and subscriptions were acknowledged.

Never paste the WebSocket password.

### Command bridge problem

Collect:

- Exact Streamer.bot action/command text with secrets removed.
- How placeholders expanded (replace real usernames with a test name).
- Python exit code and sanitized backend response.
- Whether the script reached the correct host URL.
- Whether the backend generated a reply and whether Streamer.bot acknowledged sending it.

### Deployment problem

Collect:

- `git status --short`, branch and latest commit.
- Exact failing deploy output.
- `docker compose ps -a`.
- Relevant service logs.
- Whether data/model volumes still exist.

Do not run `docker system prune -a`, remove volumes, or delete model files as a first diagnostic step.

---

## 11. Rollback and recovery

### Application rollback

Prefer a reviewed code fix and redeploy. If the current deployment is broken and a previous known-good commit is needed:

1. Record the current commit and error output.
2. Ensure the current data/model volumes are intact.
3. Select the known-good commit deliberately in a separate clean checkout or controlled branch operation.
4. Build/deploy that exact revision using the same GPU/model validation.
5. Verify health, readiness, dashboard and runtime.
6. Do not rewrite shared branch history to make rollback convenient.

The standard deploy helper follows the latest `origin/develop`; it is not a version selector. Do not assume it can deploy an arbitrary old commit without a deliberate checkout procedure.

### Data restore

Use `restore.sh` only when a data/model restore is genuinely needed and the backup is known to be valid. Restore replaces current persistent data. Confirm the target and backup before proceeding. Never delete the only known-good backup until recovery is verified.

---

## 12. Suggested order for clearing the current verification backlog

The roadmap contains several target-host checks. Group them so one deployment and one test session can verify multiple related items without repeatedly rebuilding the application.

1. **Baseline deployment:** clean checkout, backup, update, Compose build, container health, backend liveness.
2. **Model/inference:** model file discovery, selected-model persistence, llama.cpp startup/readiness, real generation, missing-model behaviour.
3. **Automated regression suite:** run all Python tests and shell syntax checks on the exact deployed commit.
4. **Dashboard/API:** settings persistence, authentication modes, second LAN device, Model Manager inspection/download/resume.
5. **Native Twitch:** bot/broadcaster OAuth identity and scopes, EventSub welcome and channel.chat.message subscription, normalized event admission, mention detection, inference, and Helix send acknowledgement.
6. **Native Actions:** definition validation, trigger matching, execution queue, permissions/emergency stop, sub-action execution, history and restart recovery.
7. **Commands & Redeems:** command/reward profile persistence, event subscription, deduplication, dispatch, retry/recovery and redemption status reconciliation.
8. **Memory and character:** viewer isolation/retention, character continuity, relevance/cooldown and reset behaviour.
9. **Optional reactions/actions:** harmless isolated action first, then one event-reaction category at a time.
10. **Close roadmap items:** attach evidence, check only items whose acceptance criteria passed, recalculate completion.

This order reduces repeated deploys and prevents testing higher-level Twitch behaviour while lower-level model or connection dependencies are still broken.

---

## 13. Verification record template

Copy this into the pull request/commit notes or project work log for each meaningful change:

```text
Change:
Roadmap item:
Commit:
Date:

Expected behaviour:
Files changed:
Focused tests:
Focused test result:
Full test suite:
Static checks:
Docker build:
Target deployment:
API/dashboard:
Model/GPU:
Streamer.bot:
Twitch/Windows command:
Persistence/restart:
Security/privacy checks:

Observed result:
Known limitations:
Follow-up work:
Roadmap status:
```

Use `Not run` rather than implying success. Use `Not applicable` only when the check genuinely does not apply to that change.

---

## 14. Non-negotiable safety reminders

- Never run `docker compose down -v` during a normal update.
- Never delete the `nr5-data` or `nr5-models` volumes to fix an application bug.
- Never assign the Quadro P4000 to llama.cpp; keep inference on the RTX 2070 SUPER.
- Never expose the dashboard or llama.cpp service directly to the public internet.
- Never enable a potentially destructive Native Action merely to see whether action execution works.
- Never test public chat reactions without knowing exactly what message will be sent.
- Never commit `.env`, bearer tokens, passwords, private viewer notes, logs or backups.
- Never use GitHub Actions for this project.
- Never mark unverified host-dependent work complete.

**The goal is not merely to make a change. The goal is to make the change, test it at the right level, deploy it safely, verify the real workflow and record evidence so the next update is repeatable.**


## Inference troubleshooting — KV-cache exhaustion and parallel slots

The Docker inference service defaults to `LLAMA_PARALLEL=1`. llama.cpp's `--parallel` option controls the number of simultaneous server slots. More slots allow concurrent requests but increase the KV-cache memory requirement. On an 8 GB RTX 2070 SUPER running a roughly 5.6 GB Q4 model, keep one slot unless measured free VRAM supports more.

After changing `.env`, recreate only the inference service:

```bash
docker compose --profile inference up -d --force-recreate llama
docker compose --profile inference ps
docker compose --profile inference logs --tail=100 llama
```

Confirm the startup log reports `n_slots = 1`. Then send one short addressed chat message or a short personality preview and inspect the llama.cpp logs for a completed task without `failed to find a memory slot` or `Context size has been exceeded`. Do not increase context size or GPU layers as the first response to KV-cache errors. Preserve `nr5-data` and `nr5-models`; never use `docker compose down -v`.


## 15. Unified local automated verification

Use the repository-level runner for a repeatable offline baseline:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
bash scripts/run_all_checks.sh
```

The runner creates a disposable `APP_DATA_DIR`, directs Python bytecode into a temporary directory, compiles Python sources, runs the complete `unittest` discovery suite, syntax-checks every tracked-tree shell script it finds, and syntax-checks browser JavaScript when Node.js is available. Set `REQUIRE_NODE=1` to make Node.js mandatory. It does not mount, stop, restart, or modify Docker services or persistent volumes. It does not require network access.

The existing `scripts/run_tests.sh` remains the isolated containerized Python-suite option. It runs with networking disabled and a read-only source mount. The unified runner is intended for a developer checkout; install the declared Python requirements first.

### 15.1 Native Twitch EventSub and provider simulation

The supported provider boundary is NativeTwitchProviderAdapter, composed by headless_runtime.py and registered with ProviderRegistry. Fixture-driven tests cover OAuth/token handling, EventSub protocol and subscription contracts, normalized provider events, adapter lifecycle, chat delivery outcomes and runtime queue/policy behaviour. These tests must use fake HTTP/WebSocket peers and never send public chat or execute real channel mutations.

Offline fixtures prove protocol and application behaviour, not live Twitch authorization, EventSub subscription acceptance, notification delivery or Helix message delivery. Live acceptance is a separate operator-initiated test against a controlled channel. Never replay secrets, private viewer content or unsanitized raw session logs.

### 15.2 Whole-application automation layers

Build and maintain automation in these layers, keeping offline and live acceptance separate:

1. **Python domain and API regression:** all existing unittest modules; validation, persistence, authorization, privacy, concurrency, error paths and API contracts.
2. **Event-driven workflow tests:** replay sanitized Streamer.bot envelopes through transport and runtime entry points; assert expected state changes, inference decisions, response routing, cooldowns, deduplication and prohibited side effects.
3. **External-service simulators:** deterministic test doubles for Streamer.bot request/event traffic, llama.cpp OpenAI-compatible responses, OBS connection/status, filesystem failures and host telemetry. No public Twitch posting or destructive action in ordinary tests.
4. **Frontend browser automation:** use Playwright against an isolated disposable application instance to cover every workspace, primary editor save/refresh/reset, dirty-state navigation, dialogs, keyboard flows, responsive breakpoints, loading/empty/error states and API failure recovery. Add axe-core scans and computed contrast/touch-target checks where the rendered page permits reliable measurement.
5. **API-to-browser integration:** exercise the actual local backend with disposable data and mocked external dependencies; verify browser request, backend validation, persistence/read-back and rendered state as one workflow.
6. **Live integration acceptance:** a separately enabled, explicitly configured Twitch test channel verifies OAuth identity/scopes, EventSub subscription acknowledgement, actual chat notification receipt, reconnect and one harmless chat send. OBS scene changes, hardware/GPU inference and deployment remain opt-in acceptance, never implicit side effects of the default suite.
7. **Reports and evidence:** retain command, commit, environment, test count, pass/fail, skipped checks and failure logs. A skipped or unavailable layer must be reported as such, never silently counted as passed.

### 15.3 Event acceptance contract

For every supported event scenario, define both positive and negative expectations:

- Envelope is received, normalized and routed to the intended handler.
- Subscription, event-category, safety and permission policy is respected.
- Expected context/state is updated once; duplicates and stale-session events do not produce duplicate work.
- Inference is invoked only when policy requires it; test responses are deterministic and do not require a downloaded model.
- Expected outgoing action/reply is represented by a fake sink and matches the exact expected target/payload.
- Disabled, malformed, unauthorized, internal/test and irrelevant events cause no prohibited context update, inference or outbound action.
- Disconnect, timeout, reconnect and subscription recovery have bounded, observable outcomes.

Do not equate transport receipt with successful end-to-end response. Record separate assertions for receipt, dispatch, policy decision, inference request, generated response and outbound acknowledgement.

### 15.4 Safety and execution boundaries

The default automated suite must be offline and side-effect-contained. It must not contact Twitch, send public chat messages, trigger real Streamer.bot actions, change OBS scenes, download models, alter GPU assignments, access production data volumes or deploy containers. Live tests require a dedicated test profile, explicit endpoint configuration, harmless allowlisted actions and an operator-initiated command. Secrets must be injected through the local environment and redacted from all reports.

No GitHub Actions or other hosted CI workflow is used. Developers run the checks locally and record the results against the exact commit. The runner is source-added but must not be described as passing until it is executed in a suitable developer environment.


### Complete failure reports

After each run, `run-tests.sh` writes every extracted unittest `FAIL:` and `ERROR:` diagnostic, including its traceback, into one complete `failures.txt` file. The file is intentionally not split into numbered chunks. It can be large; attach the file (or the report ZIP) when sharing a failed run. The complete raw output remains available separately as `python-tests.txt`.

Successful runs with no failures produce an empty `failures.txt`.


## Complete one-file diagnostic run

For a single uploadable text report containing the complete automated Python suite, branch coverage, static checks, JavaScript runtime tests and all captured failure tracebacks, run this from the repository root on the `develop` checkout:

```bash
bash run-full-diagnostics.sh
```

The runner:
- Executes `run-tests.sh --all` (all discovered `tests/test_*.py` unittest modules, branch coverage, Python compilation, Bash syntax, JavaScript syntax, Docker Compose validation when available, and Docker startup import inventory).
- Runs discovered Node.js test files (`tests/*.test.mjs` and `tests/test_*.js`) when Node.js is installed.
- Runs the dedicated `tests/run_twitch_connection_checks.py` lifecycle/connection regression checks in addition to the complete unittest discovery.
- Keeps the existing detailed report directory and ZIP archive, and additionally combines the summary, environment, static checks, complete Python output, coverage, Node output and failure tracebacks into one file under `test-results/full-diagnostic-*.txt`.
- Redacts the one-time first-run dashboard token from captured test output. Review the report for other sensitive information before uploading it.

Upload only the generated `full-diagnostic-*.txt` file for a consolidated review. A non-zero exit means one or more required checks failed; a missing Node.js installation is reported as a skip, not a pass. This is an offline automated test run: it does not prove live Twitch OAuth/EventSub delivery, a real Streamer.bot/OBS connection, GPU inference, or Windows VM connectivity.
