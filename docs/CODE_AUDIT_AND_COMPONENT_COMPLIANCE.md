# Source Code Audit and Component Compliance

> **Retirement update — 2026-12-17:** This document contains historical findings from when the Tkinter desktop application was supported. The desktop GUI, Tkinter imports/widgets and guided installer have now been removed; Docker/browser is the only supported application. `streamerbot_ai.py` is now a notice-only retired entrypoint; the supported runtime is `webapp.py` plus `headless_runtime.py`. Regression tests and required pure domain policies have been migrated away from the retired module. The one-time `migrate-desktop.sh` importer is intentionally retained to preserve migration of existing settings/models. Historical findings below that name the old module or lifecycle tests describe the former implementation and are not current runtime instructions.

**Audit branch:** `develop`  
**Audit date:** 2026-12-08  
**Scope:** Production Python modules, desktop application, dashboard/API, Streamer.bot WebSocket integration, llama.cpp client and container, Hugging Face Model Manager, Docker deployment/backup scripts, and regression-test coverage.

This is a source and documentation audit. It is not a claim that the project has been built or run on the target Linux host, Windows VM, GPU, or live Streamer.bot instance. Automated tests and deployment checks still need to be executed using [the development and verification guide](DEVELOPMENT_TESTING_AND_VERIFICATION.md).

## 1. Findings fixed during this audit

### 1.1 Docker image omitted required Python modules — critical

**Files:** `Dockerfile`, `webapp.py`, `headless_runtime.py`

The dashboard imports `character_continuity.py`, and the headless runtime imports both `character_guide.py` and `character_continuity.py`. The Dockerfile copied the runtime entry points but omitted those two modules. A newly built image could therefore fail while importing the application, despite the modules being present in the repository.

**Fix:** Added both modules to the Docker image's `COPY` instruction. Added a regression test that checks the runtime modules are included in the image build context.

**Still required:** Build the image and verify the backend reaches `/healthz` and `/readyz` on the target host.

### 1.2 Audit allowlist rejected events used by new features — high

**Files:** `webapp.py`, `tests/test_webapp.py`

The PP measurement route and character-continuity save/reset routes emitted `viewer_pp_measurement_recorded`, `character_continuity_saved`, and `character_continuity_reset`. Those event names were missing from the audit-log allowlist. The data operation could complete, then the audit call could raise an exception and make the API return an error. For PP commands, that could stop reply generation after the measurement had already been recorded.

**Fix:** Added all three event types to the allowlist and added regression coverage for writing them.

**Still required:** Exercise a real PP command with a resolvable Twitch user ID and save/reset curiosity cards through the live dashboard.

### 1.3 GGUF filename could be mistaken for a llama.cpp API model ID — high

**Files:** `llama_runtime.py`, `headless_runtime.py`, `webapp.py`

The deployment compatibility logic accepts `LLAMA_MODEL` as a legacy GGUF filename, while the inference runtime also used that value directly as the OpenAI-compatible API `model` field. llama.cpp advertises its loaded model IDs through `/v1/models`; a filename is not necessarily the ID returned by that endpoint. This could produce an invalid model selection even though the GGUF had loaded correctly.

**Fix:** Added `select_loaded_model_id()`. Explicit dashboard model IDs must match a loaded ID. The legacy environment hint is used only if it exactly matches a loaded ID; otherwise the first advertised model is selected. Personality preview and runtime generation now use the same rule.

**Still required:** Verify the actual `/v1/models` ID returned by the deployed `server-cuda` image and generate a reply with the selected GGUF.

### 1.4 Streamer.bot event-category casing was inconsistent — high

**Files:** `streamerbot_protocol.py`, `headless_runtime.py`, `webapp.py`, `web/index.html`, `migrate-desktop.sh`

Streamer.bot's documented `GetEvents` example uses lowercase category keys such as `twitch`, while the `Subscribe` example uses `Twitch`. The dashboard could also retain both `Twitch` and `twitch` after changing a checkbox, leaving old subscriptions in place. Backend validation and runtime startup previously looked up the exact key `Twitch`.

**Fix:** Subscription parsing now canonicalizes known categories to the event-source names used by Streamer.bot's client/API (for example `twitch` to `Twitch` and `youTube` to `YouTube`), merges casing variants and de-duplicates event names. Runtime and settings validation find the Twitch category without assuming the incoming catalog's case. The dashboard removes casing variants before saving a category, and the desktop migration reads the category case-insensitively. Regression tests cover lowercase GetEvents keys, canonical Subscribe names, parser merging and lowercase settings.

**Still required:** Verify the actual subscription acknowledgement and delivered events against the user's installed Streamer.bot version.

### 1.5 Desktop replies were incorrectly gated on stream-live state — high

**Files:** `streamerbot_ai.py`, `tests/test_stream_lifecycle.py`

The Docker/headless runtime already permits addressed chat replies whenever the WebSocket connection and session generation are current. The legacy desktop runtime still required `stream_is_live` for addressed replies, so a mention or direct reply while the channel was offline could be discarded. The desktop mention check also matched username prefixes, and its reply-target fallback could confuse a thread root with the directly replied-to user.

**Fix:** Desktop addressed replies now require a current connection/session, not a live broadcast. Proactive/event reactions remain live-only. Exact mention boundaries are enforced, and direct-reply matching no longer falls back to the thread root. Regression tests cover these cases.

### 1.6 Character-continuity file reads lacked filesystem bounds — medium

**Files:** `character_continuity.py`, `webapp.py`, `headless_runtime.py`, `tests/test_character_continuity.py`

The persistent curiosity store was read directly from disk without rejecting symlinks/non-regular files or bounding the file size. The dashboard and runtime could therefore follow an unexpected link or read an unnecessarily large file.

**Fix:** Added a shared reader using `O_NOFOLLOW` where available, regular-file validation, a 64 KiB size cap and UTF-8 validation. Both dashboard and runtime use it; the runtime fails closed and ignores unsafe content rather than losing the chat reply. Added tests for missing, oversized and symlinked files, plus dictionary-backed context.

### 1.7 Docker Compose minimum version was not enforced by scripts — medium

**Files:** `docker-up.sh`, `docker-deploy.sh`

The Compose file uses `depends_on.required: false`, and the project documentation already requires Docker Compose v2.20 or newer. The scripts checked only that the plugin existed, so older versions could fail later with a less useful configuration error.

**Fix:** Both startup and deployment scripts now parse the installed Compose version and stop with a clear error below v2.20.0.

## 2. Component documentation review

### 1.8 Resumable GGUF partials were not bound to their source — high

**Files:** `model_manager.py`, `docker-up.sh`, `tests/test_model_manager.py`

A partial download was named only from the destination filename. Two different repositories, paths or revisions that install to the same filename could therefore reuse the same byte prefix. The downloader also accepted mutable branch names, so the partial identity could not guarantee an immutable source.

**Fix:** Partial filenames now include a truncated SHA-256 identity of repository ID, repository path and immutable commit SHA. The downloader accepts only full 40-character hexadecimal commit IDs; abbreviated SHAs and mutable branch names are rejected. The automatic Qwen recovery uses the model repository revision `bdc3d03184b1bc6faf697517fa48980878915111`, rather than the mutable `main` branch. Tests cover same-name cross-repository isolation and rejection of mutable branch names.

**Compatibility:** Legacy unbound partial files are not resumed or automatically deleted; their provenance is unknowable. They can be inspected and removed manually after confirming they are no longer needed.

### 1.9 LAN API lacked cross-site and DNS-rebinding protections — high

**Files:** `webapp.py`, `tests/test_webapp.py`

LAN mode authorizes clients by private/loopback source address. The API previously accepted state-changing POST bodies without checking their media type or browser request origin, and bodyless runtime start/stop routes were also callable by a cross-site form submission from a page opened on the same LAN. Public Host names were also accepted, leaving a DNS-rebinding route to make an attacker-controlled origin appear same-origin.

**Fix:** Requests are accepted only when the Host header identifies a private/loopback IP or the explicit local aliases `localhost`/`host.docker.internal`; public hostnames are rejected to block DNS rebinding. All POST and DELETE mutations also reject browser `Sec-Fetch-Site: cross-site` requests and validate any supplied `Origin` against the request Host, port and actual HTTP scheme. JSON-body POST endpoints require `Content-Type: application/json`; bodyless runtime start/stop remain bodyless but still receive the origin check. Non-browser clients without an Origin header remain supported, including the Streamer.bot command bridge. Regression tests cover local/public Host values, same-origin, cross-origin, no-Origin client, cross-site bodyless mutation and `text/plain` rejection.

### 1.10 First Streamer.bot action could be blocked by system uptime — medium

**Files:** `streamerbot_ai.py`, `tests/test_streamerbot_validation.py`

The first approved action and code-trigger cooldown calculations treated a missing last-run timestamp as monotonic time zero. On a freshly booted host whose monotonic uptime was shorter than the configured cooldown, the very first execution was incorrectly rejected as if it had already run.

**Fix:** Cooldown is now enforced only when a previous run timestamp exists. A first execution is immediately eligible; successful or ambiguous executions still establish the cooldown timestamp. Regression tests exercise both action and code-trigger execution with a monotonic clock at 0.1 seconds.

### 1.11 Desktop transport disconnect could release stale replies and event reactions — high

**Files:** `streamerbot_ai.py`, `tests/test_stream_lifecycle.py`

The desktop WebSocket supervisor cleared its connected/live flags on transport loss but did not advance the stream-session generation or empty the reply queue. If the socket reconnected before a queued worker resumed, an old addressed message could appear current and be delivered in the new connection. Desktop event reactions also lacked the headless runtime's live-stream gate and launched a worker without capturing the originating session generation.

**Fix:** Every desktop transport teardown now resets the stream session, invalidates queued/in-flight reply generations and clears chat-rhythm timestamps. `Stop` performs the same reset synchronously as well, covering the race where it is pressed before the socket worker enters its loop. Event reactions require a live stream, capture the generation at event receipt and discard themselves if the stream/session changes before dispatch. Regression tests cover disconnect invalidation, chat-rhythm reset, offline reaction suppression and stale reaction generation.

### 1.12 Headless reconnect callback ordering skipped session invalidation — high

**Files:** `headless_runtime.py`, `tests/test_headless_runtime.py`

`StreamerBotConnection` clears its own `connected` flag before emitting the `Reconnecting in ...` status. `HeadlessChatbotRuntime._connection_status` previously inferred a disconnect only from its own prior connected flag, so the callback could miss the lifecycle boundary and leave queued events, queued replies and conversation context valid across the reconnect.

**Fix:** The runtime now treats every `Reconnecting` status as a session boundary even when the transport has already cleared its connection flag. It clears live state, advances the session generation, discards both queues and resets stream-local context. A regression test reproduces the exact callback ordering and verifies stale work is invalidated.

### 1.13 Desktop Start could silently ignore an immediate restart — medium

**Files:** `streamerbot_ai.py`, `tests/test_stream_lifecycle.py`

The desktop `start()` method returned whenever the previous socket worker was still alive. Since `stop()` signals the worker but does not join it, an immediate Stop/Start could call `start()` during the worker's shutdown window; the method would silently return and leave the runtime stopped.

**Fix:** If the prior worker is alive and the stop event is set, `start()` now waits up to five seconds for it to exit, then creates the new socket/reply/proactive workers. If it does not exit, the caller receives an explicit `RuntimeError` instead of a false-success no-op. A regression test covers the immediate restart race.

### 1.14 Qwen recovery disk preflight blocked resumable downloads — medium

**Files:** `docker-up.sh`, `model_manager.py`, `tests/test_model_manager.py`

Both the Qwen recovery block in `docker-up.sh` and the dashboard's `start_model_download` endpoint checked free space against the entire model size before calling the downloader. After an interrupted download, either path could reject a nearly complete source-bound partial even when enough space remained for the bytes still missing. `download_gguf` already performs the authoritative preflight using `expected_size - partial_offset`.

**Fix:** Removed both redundant full-size preflights and rely on the downloader's remaining-byte calculation. Regression tests cover a partial with 8 of 12 bytes and only 4 bytes free (resume proceeds), plus insufficient remaining space (rejected before network access). The dashboard reports downloader space failures in its download status.

### 1.15 Model Manager service tests were not fully offline — medium

**Files:** `tests/test_web_model_manager.py`

The service tests mocked the Hub model-info lookup and downloader but did not mock `list_gguf_files`, even though `start_model_download` now revalidates the selected file against the Hub catalogue. Those tests therefore attempted real network access despite being labelled offline. Their fixture also used a 13-character revision although the downloader now requires a full immutable 40-character commit SHA.

**Fix:** The tests now provide a deterministic catalogue fixture with a full 40-character revision and matching size/checksum, mock all Hub access, and assert low-space failures through the downloader worker. The suite remains network-independent.

### 1.16 Evaluation CLI accepted NaN sampling values — medium

**Files:** `tools/evaluate_llama_cpp_models.py`, `tests/test_llama_cpp_evaluation_harness.py`

Python floating-point comparisons with `NaN` are false, so the evaluation runner's range-only checks accepted `temperature=nan`, `top_p=nan` and `repeat_penalty=nan`. It also accepted booleans and fractional values for integer-only `top_k`/`max_tokens` through implicit numeric coercion. Those values could be serialized as non-standard JSON or rejected unpredictably by llama.cpp.

**Fix:** The evaluation option builder now enforces finite numeric floats, rejects booleans, and requires actual integers for `top_k` and `max_tokens`. Regression tests cover NaN, booleans and fractional integer options.

### 1.17 A cancelling download could overlap a new worker — high

**Files:** `webapp.py`, `tests/test_webapp.py`

`cancel_model_download` marks the active job as `cancelling` while its worker is still unwinding and may still be writing the source-bound partial file. Both model-download entry points previously blocked only the `downloading` state, so a second request could start another worker against the same partial during that cancellation window.

**Fix:** Both the catalogue and direct-URL start paths now reject `downloading` and `cancelling` states before making Hub requests and recheck under the lock immediately before starting the worker. The dashboard disables both catalogue and direct-URL start buttons while cancellation is pending and displays an explicit cancelling state. Regression tests cover both the initial guard and a cancellation race occurring during metadata lookup.

### 1.18 Completed-partial recovery could overwrite a concurrently created model — high

**Files:** `model_manager.py`, `tests/test_model_manager.py`

When Hugging Face returned HTTP 416 for a retained partial whose byte count matched the remote file, the downloader verified the GGUF signature and checksum, then promoted the partial with `os.replace`. Unlike the normal completion path, this branch did not recheck whether another process had created the destination model after the initial existence check. That could silently replace a user's file.

**Fix:** Both normal completion and HTTP 416 recovery now promote verified partials with an atomic same-filesystem hard link, which fails if the destination already exists; the partial name is removed only after the link succeeds. This closes the check/replace race rather than relying on a separate existence check. If hard links are unsupported, promotion fails closed and retains the partial. Regression tests cover an existing destination and successful normal/416 promotion.

### 1.19 Evaluation launcher accepted noncanonical local llama.cpp URLs — medium

**Files:** `llama_runtime.py`, `tests/test_llama_runtime.py`

`build_model_evaluation_command` performed a weaker localhost-only URL check than the shared llama.cpp client and the evaluation runner. It accepted arbitrary local paths (for example `/admin` or `/v1/extra`) and malformed/out-of-range ports, then launched a runner that would later reject the URL or query an unintended local endpoint.

**Fix:** The launcher now calls `validate_local_llama_url`, enforcing the same loopback host, HTTP scheme, valid port, exact `/v1` path, and no credentials/query/fragment as the runtime client. Regression tests cover valid and invalid local URLs.

### 1.20 Shared llama.cpp URL validation accepted arbitrary trailing path slashes — low

**Files:** `runtime_settings.py`, `tests/test_runtime_settings.py`

The shared validator used `parsed.path.rstrip() == "/v1"` semantics (implemented with `rstrip("/")`), which unintentionally accepted paths such as `/v1//` and normalized them later into malformed endpoint URLs. The intended API base path is exactly `/v1`, with one optional trailing slash.

**Fix:** The validator now accepts only `/v1` or `/v1/`. Regression tests cover repeated slashes, extra path segments, malformed/out-of-range ports, and the one supported trailing slash.

### 1.21 Test lifecycle notifications could change the real stream state — medium

**Files:** `headless_runtime.py`, `tests/test_headless_runtime.py`

The documented Twitch `StreamOnline` and `StreamOffline` payloads include `isTest`. The runtime previously filtered test chat messages after handling lifecycle events, so a simulated StreamOnline could incorrectly enable live-only reactions and proactive behaviour, while a simulated StreamOffline could clear a real session.

**Fix:** Test events are now rejected before any event-specific state mutation. Regression tests verify that test StreamOnline and StreamOffline notifications leave the state unknown and do not mark the stream live.

### 1.22 Mutation Origin guard could accept a mismatched port when Host omitted it — medium

**Files:** `webapp.py`, `tests/test_webapp.py`

The origin check used the port from the `Origin` header as the fallback when the `Host` header omitted a port. That made an origin such as `http://127.0.0.1:9999` appear same-origin with `Host: 127.0.0.1`, even though HTTP's default port is 80. This weakens the cross-origin mutation guard in edge cases where a Host header omits its port.

**Fix:** Both sides now use the HTTP default port 80 when no explicit port is present. A regression test verifies that a non-default Origin port is rejected when Host omits its port.

### 1.23 Model cancellation did not publish its cancelling state — medium

**Files:** `webapp.py`, `tests/test_webapp.py`, `web/index.html`

The dashboard already contained a dedicated `cancelling` display state and the download-start guards rejected it, but `cancel_model_download()` only set the worker's cancellation event while leaving the public status as `downloading`. Consequently, the browser could not show that cancellation was pending, and the explicit state guard was not actually exercised during normal cancellation.

**Fix:** The cancellation endpoint now changes the status to `cancelling` under the same lock as the cancellation signal. The worker changes it to `cancelled` when it has safely closed and retained the partial file. A regression test verifies the visible state and rejects a second cancellation request while the worker is unwinding.

### 1.24 Desktop runtime did not filter test stream lifecycle events — medium

**Files:** `streamerbot_ai.py`, `tests/test_stream_lifecycle.py`

The headless runtime rejected `isTest` lifecycle events before changing stream state, but the desktop `Chatbot._handle_event` applied its test-event filter only to `ChatMessage`. A synthetic `Twitch.StreamOnline` or `Twitch.StreamOffline` event could therefore reset the real desktop conversation and incorrectly toggle live-only behaviour.

**Fix:** The desktop event handler now rejects top-level and metadata-level test flags before event deduplication or any event-specific handling, preventing synthetic event IDs from suppressing later real events. Regression coverage verifies test StreamOnline and StreamOffline events leave the current session and live state untouched and never enter the deduplication cache.

### 1.25 Event normalizer accepted missing required Streamer.bot envelope fields — medium

**Files:** `streamerbot_protocol.py`, `tests/test_streamerbot_protocol.py`

Streamer.bot documents each event envelope with `event.source` and `event.type` as required string fields. The normalizer previously defaulted a missing `event` object to `{}` and accepted an empty object, producing an event with blank source and type. Such malformed packets could silently pass transport validation and be discarded or misclassified downstream instead of being rejected at the boundary.

**Fix:** Object-form event metadata must now contain non-empty string-typed source and type fields. The legacy string-form compatibility path remains available but requires a non-empty event name. Regression tests cover missing metadata, missing fields and incorrect field types.

### 1.26 Headless WebSocket transport could silently lose a concurrent restart — medium

**Files:** `streamerbot_connection.py`, `tests/test_streamerbot_connection.py`

The transport's `start()` returned whenever its worker thread was alive, even when `stop_event` had already been set by a concurrent `stop()`. A Start arriving during shutdown could therefore clear the stop signal or return without creating a fresh worker, leaving lifecycle behaviour dependent on thread timing. `stop()` also did not serialize its state transition with `start()`.

**Fix:** Start and Stop now serialize their lifecycle transition. Start waits for a previous stopping worker to exit and fails explicitly if it does not; Stop sets the stop state and publishes Disconnected while holding the lifecycle lock, then closes and joins the worker outside the lock. A regression test covers restarting while the prior worker is winding down.

### 1.27 Viewer-memory reader had a symlink race and no file-size bound — medium

**Files:** `viewer_memory.py`, `tests/test_viewer_memory.py`

The shared viewer-memory reader checked `lstat()` and then reopened the path with `Path.read_text()`. A filesystem change between those operations could replace the validated regular file with a symlink before the read. The reader also loaded the entire file without a byte limit, even though the API accepts owner-managed records and the persistent volume may contain damaged or unexpectedly large data.

**Fix:** The reader now opens with `O_NOFOLLOW` where supported, performs a cross-platform symlink/regular-file precheck and descriptor-level `fstat`, and caps the file at 20 MiB before decoding/parsing, large enough for the documented maximum of 500 validated viewer records with their bounded notes. Regression coverage verifies symlink rejection and oversized-file rejection.

### 1.28 Desktop viewer-memory editing bypassed safe persistence and could erase history — medium

**Files:** `streamerbot_ai.py`, `viewer_memory.py`, `tests/test_viewer_memory.py`

The legacy desktop application still read and wrote the viewer-memory JSON file directly, bypassing the shared reader's symlink/size protections and using non-atomic writes. In addition, saving the desktop-editable preferred name/interests/community jokes replaced the complete viewer record, silently dropping newer `pp_measurements`, `relationship_context` and `shared_moments` fields.

**Fix:** Desktop inference and the memory editor now use the shared bounded no-follow reader and a new atomic writer. On POSIX, the temporary file is created and retained with mode 0600; on Windows, the file uses the current user's filesystem ACLs because Python's chmod API does not provide POSIX permission semantics there. The editable-field merge preserves fields the desktop UI does not expose, including PP history and relationship continuity. Deletion uses the atomic writer, and clearing is serialized with shared reads/writes. Regression tests cover atomic symlink replacement, file permissions and preservation of the non-desktop fields.

### 1.29 Webapp module contained literal escaped line breaks — critical

**Files:** `webapp.py`

A module-level declaration block contained the two-character escape sequence `\\n` between Python statements instead of actual line breaks. This makes the source syntactically invalid and prevents the Docker web application from importing, so the dashboard/runtime cannot start.

**Fix:** Replaced the literal escape sequences with real source line breaks and scanned the other runtime modules for the same malformed pattern. The remaining `\\n` occurrences are intentional newline escapes inside string literals. Python compilation and the test suite still need to be executed on the project environment.

### 1.30 Partial dashboard viewer-note updates could erase relationship continuity — medium

**Files:** `webapp.py`, `tests/test_webapp.py`

The dashboard update endpoint preserved automatically generated `pp_measurements` when a caller submitted only the editable note fields, but it did not preserve the newer `relationship_context` and `shared_moments` fields. A partial update from an older client or API caller could silently erase those owner-curated fields.

**Fix:** The update path now carries forward all three non-editable fields when omitted by the incoming record. Regression coverage verifies PP history and both relationship fields survive a partial owner-note update.

### Streamer.bot WebSocket API

Reviewed the official [WebSocket Requests reference](https://docs.streamer.bot/api/websocket/requests), [request guide](https://docs.streamer.bot/api/websocket/guide/requests), [event guide](https://docs.streamer.bot/api/websocket/guide/events), [event reference](https://docs.streamer.bot/api/websocket/events), and [authentication guide](https://docs.streamer.bot/api/websocket/guide/authentication).

The implementation's request/response correlation, `Hello` handshake, SHA-256/base64 challenge-response calculation, `Subscribe`, `GetEvents`, `GetBroadcaster`, `GetActiveViewers`, `GetActions`, `DoAction`, `GetCodeTriggers`, `ExecuteCodeTrigger`, and `SendMessage` payloads were compared with the documented schemas.

Important documented requirements reflected in the code:
- Requests and responses use matching string IDs and `status: ok|error`.
- A direct WebSocket client must subscribe before it receives events.
- Event envelopes use `timeStamp`, `event.source`, `event.type`, and `data`.
- `SendMessage` requires authentication; the other discovery and action requests do not have that requirement in the current guide.
- The authentication calculation is the two-stage SHA-256/base64 challenge described by Streamer.bot.

The chat parser accepts both the legacy nested message shape and the newer top-level text/user/reply fields. Streamer.bot's v1.0.5 changelog explicitly records the EventSub migration and removal of the legacy `message` object, so the top-level schema is the primary path and nested fields are compatibility fallback only. The current `Twitch.ChatMessage` schema was checked separately: `data.user` contains stable `id`, canonical `login` and display `name`; message text and ID are top-level `text`/`messageId`; `isTest` is present at the top level and in `meta`, while `meta.internal` marks Streamer.bot-internal messages; both `user` and `reply` may be null. The handlers check both test flags, reject internal messages, tolerate null user/reply objects, and use `reply.userLogin` as the direct reply target while treating `reply.threadUserLogin` only as the thread root. Event source and category comparisons are case-insensitive. This is a source/schema check; real event payload verification on the connected Streamer.bot version is still pending.

**Runtime caveat:** The current WebSocket documentation does not provide a dependable request in the inspected request reference for asking whether a Twitch broadcast is already live. The app derives live state from `StreamOnline` and `StreamOffline` events. If it starts after `StreamOnline` has already fired, or reconnects during an ongoing broadcast, proactive/event reactions can remain disabled until a later lifecycle event. Addressed chat replies are not gated by this state. A safe live-state synchronization design remains open below.

### llama.cpp server

Reviewed the [official server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) and current server parameter documentation. The server documents `reasoning_effort: none` as disabling reasoning, but the pinned Qwen3.5 GGUF's own model card gives the more specific instruction to use the GGUF Jinja template with `chat_template_kwargs: {"enable_thinking": false}`. Both the Docker Compose command and the desktop-managed llama-server command now explicitly enable `--jinja`, and every chat-completion request passes `chat_template_kwargs: {"enable_thinking": false}` alongside `reasoning_effort: none`; request-payload and managed-command regression tests cover both paths.

The Compose command uses the documented CUDA server image, model path, host/port, context-size and GPU-layer options. The healthcheck uses the documented `/health` endpoint; the official CUDA Dockerfile installs `curl`, so the healthcheck client is present in that image build. The application uses the OpenAI-compatible `/v1/models` and `/v1/chat/completions` endpoints. The server documentation describes `reasoning_effort: none` as disabling reasoning; the existing request setting matches that contract.

The model-ID correction in section 1.3 now selects from the IDs actually returned by `/v1/models`, rather than assuming a GGUF filename is an API ID.

**Runtime caveat:** Model-template support and the practical effect of reasoning controls still depend on the exact GGUF and llama.cpp build. The target model must be exercised after deployment.

### Docker Compose and NVIDIA Container Toolkit

Reviewed the [Compose service reference](https://docs.docker.com/reference/compose-file/services/), [Compose profiles documentation](https://docs.docker.com/compose/how-tos/profiles/), and [NVIDIA Container Toolkit Docker guide](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/docker-specialized.html).

The optional inference profile and non-required health dependency are consistent with Compose's profile/dependency model. The GPU reservation uses the documented device reservation structure with `driver: nvidia`, a specific `device_ids` value and `capabilities: [gpu]`. The matching `NVIDIA_VISIBLE_DEVICES` value uses the same configured UUID. The deployment scripts separately check that the UUID identifies the RTX 2070 SUPER, preserving the Quadro P4000 for transcoding.

The repository README already specifies Compose v2.20 or newer; the deployment scripts now enforce it.

**Runtime caveat:** Source inspection cannot prove that the host's NVIDIA Container Toolkit, driver, GPU UUID and CUDA runtime work together. That requires the target-host GPU verification steps in the guide.

### Hugging Face Model Manager

Reviewed the [Hugging Face Hub API documentation](https://huggingface.co/docs/hub/api) and [model download/network documentation](https://huggingface.co/docs/hub/models-downloading).

The Model Manager uses the Hub model-info endpoint for repository metadata, the tree endpoint for file metadata when needed, and revision-pinned `resolve` URLs for downloads. Pasted `resolve/main` or tag URLs are resolved through the Hub model-info API's documented `revision` parameter, then the exact GGUF path, size and checksum are revalidated against the catalogue before the downloader receives the full commit SHA. It validates repository IDs and GGUF paths, follows redirects only to HTTPS Hugging Face/CDN host families, disables automatic redirects so each destination can be checked, requests identity encoding for byte-accurate range resumes, and verifies size, GGUF magic and published SHA-256 when available. The permitted host suffixes cover the Hub's documented `hf.co` storage/CDN endpoints.

**Finding fixed during this continuation:** resumable partials are now named from a SHA-256 identity over repository ID, GGUF repository path and an immutable Hugging Face commit SHA. Branch names such as `main` are rejected by the downloader, and the automatic Qwen recovery path is pinned to the verified `bdc3d03184b1bc6faf697517fa48980878915111` repository revision. A regression test proves that a same-named file from a second repository starts from byte zero and leaves the first source partial untouched. The completed-partial HTTP 416 path now also reports the final byte count to the progress callback, so the dashboard does not show a false 0% completion. Existing legacy `.<filename>.part` files are deliberately not reused because their source cannot be established; they remain on disk for manual inspection/removal rather than being silently mixed or deleted.

**Runtime caveat:** No live Hub inspection or multi-gigabyte resume was performed in this audit.

### Python archive, HTTP and WebSocket client handling

The backup restore path uses Python's `tarfile` extraction `data` filter. This is supported by the Docker image's Python 3.12 base and is the documented filter for blocking dangerous archive paths, links and special files. Model downloads use streamed Requests responses rather than buffering entire GGUF files in memory; this matches Requests' documented `stream=True` / `iter_content` behavior.

The `websocket-client` transport uses its documented `create_connection`, `settimeout`, `send`, `recv` and `close` APIs. One receiver thread owns incoming frames after the Hello/authentication/Subscribe handshake; application requests are correlated through UUID IDs and synchronized waiters. The dependency is pinned by a minimum version in `requirements.txt`, not a fixed upper bound, so future library releases still need regression testing.

Python's official `http.server` documentation explicitly says it is not recommended for production and implements only basic security checks. This project currently uses `BaseHTTPRequestHandler`/`ThreadingHTTPServer` as a small, authenticated, LAN-oriented control plane, not as a public internet web server. The Origin/Fetch Metadata and JSON media-type checks added in finding 1.9 are application-level hardening, not a replacement for a mature production WSGI/ASGI server. Do not expose port 8000 directly to the public internet; a future internet-facing deployment should move to a maintained production HTTP server behind TLS and an explicit access-control layer.

### Dashboard, API and persistent state

Reviewed the dashboard's API routes, token/LAN authorization paths, settings validation, atomic JSON persistence, audit logging, model-download controls, viewer-memory handling, and character-continuity routes. LAN-mode requests also reject public Host names (mitigating DNS rebinding), enforce browser Origin/Fetch Metadata checks on mutations and require JSON content types for JSON-body endpoints.

Dynamic dashboard values are inserted through DOM text/value properties rather than interpolated into executable HTML. The settings and memory paths use bounded validation and atomic replacement. Viewer memory is keyed by stable numeric Twitch user ID; relationship notes are owner-entered and only supplied for the matching viewer. Curiosity cards are bounded and only relevant cards are inserted into the prompt.

The audit allowlist defect described in section 1.2 and the character-continuity file-read gap described in section 1.6 are fixed with regression coverage.

### Desktop application and Windows command bridge

Reviewed the desktop chat event path, lifecycle invalidation, message chunking, action/code-trigger allowlists, and shared llama.cpp client. The desktop path has been aligned with the headless runtime for offline addressed chat, exact bot mentions and direct reply targets.

The Streamer.bot Python command bridge remains a separate standard-library client of the dashboard API. Its argument forwarding and structured PP context are covered by regression tests in the repository; the exact Windows VM invocation and placeholder expansion still require a real Streamer.bot test.

## 3. Remaining development work

- [x] **Represent live-stream state conservatively on startup and reconnect.** Streamer.bot's documented WebSocket API exposes `StreamOnline`/`StreamOffline` notifications but no current-live-state query; `GetBroadcaster` reports connected accounts, not broadcast status. The runtime now reports `unknown` until a lifecycle event arrives, resets to `unknown` after reconnect, and only enables live-only features after `StreamOnline`. Dashboard labels distinguish unknown from confirmed offline. Regression tests cover startup, transitions and reconnect.
- [x] **Replace the standard-library HTTP server before broader exposure.** Completed: `webapp.py` exposes a WSGI `application`, production startup imports and runs Waitress with a bounded 16-thread pool and 120-second channel timeout, and `requirements.txt` pins the supported Waitress major range. `tests/test_webapp.py` contains an unexecuted production-server selection contract. Target-host deployment and network-boundary verification remain outstanding.
- [x] **Bind partial-download resume state to its source.** Partial filenames include repository ID, GGUF path and immutable commit SHA; mutable branch names are rejected. Regression coverage proves same-filename cross-repository downloads cannot reuse each other's partial bytes. Existing unbound partials are not reused.

## 4. Verification still required

The production HTTP listener migration is complete in source: the application is served through Waitress WSGI, with regression coverage for production server selection and the WSGI adapter. Those tests have not been executed. Target-host deployment and network-boundary verification remain outstanding. The separate live-stream-state item is complete: the runtime deliberately reports `unknown` until it receives a fresh lifecycle event, because Streamer.bot's documented request API does not expose a current-live query. Other roadmap items still include implementation follow-ups as well as operator and automated validation; consult the live roadmaps for their current status.

The following were not executed as part of this source audit:
- Python unittest suites.
- Python compilation and shell syntax checks.
- Docker Compose configuration/build.
- Docker backend startup and health/readiness probes.
- NVIDIA GPU visibility and llama.cpp model loading.
- Actual Hugging Face inspection, download, cancellation and resume.
- Browser tests for category persistence, memory controls and model selection.
- Streamer.bot authentication, subscriptions, reconnects and action acknowledgement on the target instance.
- Twitch offline addressed chat, live reactions and Windows VM command-bridge end-to-end tests.

No GitHub Actions were used. No containers, volumes, host files or user data were changed by this source audit.

## 5. Primary external references

- [Streamer.bot WebSocket Requests](https://docs.streamer.bot/api/websocket/requests)
- [Streamer.bot Twitch.StreamOnline event schema](https://docs.streamer.bot/api/websocket/events/twitch/stream-online)
- [Streamer.bot Twitch.StreamOffline event schema](https://docs.streamer.bot/api/websocket/events/twitch/stream-offline)
- [Streamer.bot Receiving Events](https://docs.streamer.bot/api/websocket/guide/events)
- [Streamer.bot Twitch.ChatMessage event schema](https://docs.streamer.bot/api/websocket/events/twitch/chat-message)
- [Streamer.bot changelog (EventSub migration and legacy message removal)](https://docs.streamer.bot/changelogs)
- [Streamer.bot Authentication](https://docs.streamer.bot/api/websocket/guide/authentication)
- [Official Streamer.bot client event-source names](https://github.com/Streamerbot/client/blob/main/packages/client/src/ws/types/events/events.const.ts)
- [llama.cpp server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)
- [llama.cpp Docker images and CUDA server documentation](https://github.com/ggml-org/llama.cpp/blob/master/docs/docker.md)
- [Docker Compose services reference](https://docs.docker.com/reference/compose-file/services/)
- [Docker Compose profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Compose GPU device reservations](https://docs.docker.com/compose/how-tos/gpu-support/)
- [Docker Compose deploy device reservations](https://docs.docker.com/reference/compose-file/deploy/)
- [NVIDIA Container Toolkit Docker guide](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/docker-specialized.html)
- [Hugging Face Hub API](https://huggingface.co/docs/hub/api)
- [Hugging Face `model_info` revision parameter](https://huggingface.co/docs/huggingface_hub/package_reference/hf_api)
- [Hugging Face model downloads and network requirements](https://huggingface.co/docs/hub/models-downloading)
- [Pinned Qwen3.5 GGUF model card and llama.cpp template guidance](https://huggingface.co/Canfield/Qwen3.5-9B-Q4_K_M-GGUF/commit/bdc3d03184b1bc6faf697517fa48980878915111)
- [Python 3.12 tarfile extraction filters](https://docs.python.org/3.12/library/tarfile.html)
- [Python os.open flags and platform-specific O_NOFOLLOW availability](https://docs.python.org/3/library/os.html)
- [Python 3.12 http.server documentation and production warning](https://docs.python.org/3.12/library/http.server.html)
- [websocket-client documentation](https://websocket-client.readthedocs.io/en/latest/)
- [Requests streaming response API](https://docs.python-requests.org/en/stable/api/)
