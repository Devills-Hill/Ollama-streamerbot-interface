# OBS Studio trigger contract gap audit — P3

**Source:** supplied `streambot.web-main.zip`, `docs/streamerbot/3.api/2.triggers/obs-studio/`  
**Review date:** 2026-12-26  
**Scope:** All 9 OBS Studio trigger pages. This is a source contract and current-capability comparison, not live OBS acceptance.

## Source contracts

All nine pages use the imported OBS connection selector (`obs-studio/connection`).

| Reference trigger | Parameters / filters | Documented outputs | Native disposition |
|---|---|---|---|
| OBS Connected | Connection selector | `obs.id`, `obs.name`, `obs.host`, `obs.studioVersion`, `obs.websocketVersion` | Unsupported as a trigger; no persistent OBS event subscription/connection lifecycle source. |
| OBS Disconnected | Connection selector | `obs.id`, `obs.name`, `obs.host` | Unsupported as a trigger. |
| OBS Event | Connection selector; required Event selector | Dynamic `obsEvent.*` flattened event properties | Unsupported as a trigger; arbitrary event subscription and bounded flattening are absent. |
| OBS Recording Started | Connection selector | Connection metadata plus OBS Studio/WebSocket versions | Unsupported as a trigger. |
| OBS Recording Stopped | Connection selector | Connection metadata plus OBS Studio/WebSocket versions | Unsupported as a trigger. |
| OBS Scene Changed | Connection selector; optional Scene Name filter | Connection metadata, `obs.sceneName`, and `obs.oldSceneName` (the latter documented from 0.2.5) | Unsupported as a trigger. |
| OBS Streaming Started | Connection selector | Connection metadata plus OBS Studio/WebSocket versions | Unsupported as a trigger. |
| OBS Streaming Stopped | Connection selector | Connection metadata plus OBS Studio/WebSocket versions | Unsupported as a trigger. |
| OBS Vendor Event | Connection selector; optional Vendor and Event text filters | `obsVendorEvent.vendor`, `obsVendorEvent.event` | Unsupported as a trigger; vendor event subscriptions are absent. |

## Current repository capability boundary

The repository has `obs_connection_config.py` for validated endpoint configuration and protected password storage, plus `obs_stream_status.py` for a one-shot OBS WebSocket v5 `GetStreamStatus` request. The status client identifies with `eventSubscriptions: 0` and closes after the request. This is not a persistent event listener and does not provide any of the nine trigger families.

The native `trigger_catalogue.py` contains no OBS trigger types, and `action_trigger_router.py` contains no OBS normalized event mappings. Therefore the correct current disposition for all nine is **unsupported**, not partially supported merely because a connection test or stream-status query exists.

## Implementation requirements before exposing OBS triggers

1. Add an owned persistent OBS WebSocket v5 client lifecycle with bounded connect/identify/read timeouts, authentication, reconnect/backoff, shutdown and health states.
2. Subscribe only to the required OBS event categories; validate every op/data envelope and cap message bytes, nesting, keys, arrays and strings.
3. Bind each event to a stable configured connection identity; reject stale connection generations and never infer identity from host/port alone.
4. Normalize connection, stream, recording, scene, generic OBS and vendor events as distinct versioned event types.
5. Flatten generic `obsEvent.*` values deterministically with collision handling and strict bounds; keep vendor payloads separate.
6. Implement optional scene-name, event-name, vendor and event filters in the trigger schema, editor and router.
7. Preserve absent/dynamic outputs rather than fabricating values; include the previous scene only when OBS supplies it.
8. Enforce the shared action admission, deduplication, queue and final safety boundaries.
9. Add deterministic fake-WebSocket fixtures and verify reconnect, malformed frames, duplicate messages and shutdown before advertising support.

## Evidence inspected

- All 9 OBS Studio trigger Markdown pages in the supplied archive.
- Current `obs_connection_config.py`, `obs_stream_status.py`, `trigger_catalogue.py` and `action_trigger_router.py` on `develop`.

No runtime source changed and no tests/builds/browser/live OBS checks were run.

**2026-12-26 OBS WebSocket frame-boundary hardening — implemented, untested:** the existing one-shot OBS WebSocket client now caps inbound frames at 1 MiB, enforces UTF-8 for binary frames, requires a JSON object with a bounded integer `op` and object `d`, rejects non-finite JSON numbers, and limits decoded JSON depth, total nodes, object keys, array items and string lengths before request handling. Added focused parser regression coverage. This is foundational transport hardening only: it does not add persistent subscriptions or establish any of the nine OBS trigger families as supported. No tests, compilation, build, browser or live OBS checks were run. Source commits: `fe7526d3f34f204c5449821bb3cd0cc2e0011124`, `b91714198e2937011e8a618fc5e67abe760c7340`; regression commit: `22b69eb3e63f4f95ce6b34450d0d18ff33f279da`.


**2026-12-26 persistent OBS transport lifecycle foundation — implemented, untested:** `obs_event_client.py` now owns one configured OBS WebSocket v5 connection, authenticates through Hello/Identify challenge-response, subscribes to Scenes/Outputs/Vendors intents, validates incoming frames using the bounded OBS parser, emits versioned connection-ID/generation-tagged event envelopes, and reconnects with capped exponential backoff. Stop closes the active socket and joins the worker within a bounded deadline. This does not yet create a runtime-owned connection manager, normalized trigger events, trigger catalogue/router/editor entries, or arbitrary all-category generic event subscription. All nine source triggers remain unsupported. No tests, compilation, build, browser or live OBS checks were run. Commit: `1ed14f4c6a4872ad76cca5aa833a1cd91b29466e`.


**2026-12-26 P3 OBS runtime-owned connection reconciliation — implemented, untested:** added `OBSConnectionManager` alongside the persistent client. It reconciles the configured OBS endpoint into one runtime-owned client with a stable logical connection ID (`default` unless an explicit ID is supplied), detects endpoint/credential/identity changes without retaining a second plaintext password fingerprint, replaces the prior client safely, and exposes a bounded health snapshot. `HeadlessChatbotRuntime` now owns the manager, starts/reconciles the optional OBS event transport in both compatibility and native-Twitch runtime modes, retains incoming raw event envelopes in a bounded 256-item buffer pending normalization/router work, reports connection health transitions, and closes the OBS client during normal shutdown and both provider-startup rollback paths. OBS remains optional and its connection failure does not block the primary runtime. No tests, compilation, build, browser or live OBS checks were run. Implementation commits: manager `eb6c605a654136b1f83a50ea32210b9ec2f508ab`, identity/fingerprint hardening `5dd9a251be4d2750ca4d5ce1896323bf9712525d`, runtime lifecycle wiring `bb7761244a53f538edfbfe96c33c03dc8defb662`, startup rollback cleanup `24253027c6fee9118d9f89f216aac60d9dcd3c07`. Remaining next work: normalize OBS event families and drain the bounded raw-event buffer through the shared normalized-event/action admission pipeline; then add trigger schemas, editor filters and generic event flattening. All nine OBS source trigger types remain unsupported.

**Current runtime ownership note:** the earlier statement that no runtime-owned manager exists is superseded by the implementation note above. `HeadlessChatbotRuntime` now owns one reconciled optional OBS event client. Raw OBS envelopes are buffered but not normalized or routed; the nine source triggers remain unsupported.


**2026-12-26 OBS runtime lifecycle wiring follow-up — implemented, untested:** completed the actual `HeadlessChatbotRuntime` integration: it now instantiates and owns `OBSConnectionManager`, reconciles/starts the optional OBS event transport on both compatibility and native-Twitch starts, accepts only bounded raw event envelopes into a 256-entry in-memory buffer pending normalization, records transport health transitions, and stops/clears the OBS transport and buffer during normal shutdown. Both provider startup rollback paths also stop the OBS manager. The earlier manager implementation note described the manager itself; this follow-up records the runtime ownership wiring that makes it active. Commits: runtime ownership/startup `857a9e985b925230f740a569be9c557026b33714`, shutdown `ae981e774fcbef891b0133d336390cdaefe95c5f`, import correction `41d911f1b5146bd1bc26646ffbdf4818f8434ac9`. No tests, compilation, build, browser or live OBS checks were run. Next: normalize buffered OBS event families and dispatch through the shared normalized-event/action admission pipeline; then implement trigger schemas/editor and generic event flattening. All nine OBS trigger families remain unsupported.

**Runtime integration correction:** `HeadlessChatbotRuntime` now owns and starts/stops the persistent OBS connection manager. The bounded raw-event buffer is only a staging boundary; it is not normalized or routed and does not change any trigger disposition.
