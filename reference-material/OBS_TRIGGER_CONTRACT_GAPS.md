# OBS Studio trigger contract gap audit — P3

**Source:** supplied `streambot.web-main.zip`, `docs/streamerbot/3.api/2.triggers/obs-studio/`  
**Review date:** 2026-12-26  
**Scope:** All 9 OBS Studio trigger pages. This is a source contract and current-capability comparison, not live OBS acceptance.

## Source contracts

All nine pages use the imported OBS connection selector (`obs-studio/connection`).

| Reference trigger | Parameters / filters | Documented outputs | Native disposition |
|---|---|---|---|
| OBS Connected | Connection selector | Reference connection metadata variables | Trigger implemented, untested; connection lifecycle event is routed. Host/name/version metadata not supplied by the current normalized event is not fabricated. |
| OBS Disconnected | Connection selector | Reference connection metadata variables | Trigger implemented, untested; disconnect lifecycle event is routed. Host/name metadata remains unavailable in the normalized event. |
| OBS Event | Connection selector; required Event selector | Dynamic `obsEvent.*` flattened event properties | Trigger implemented, untested; exact event selector, all 11 v5 intent categories, bounded dotted-property flattening and individual `obsEvent.<path>` arguments are present. |
| OBS Recording Started | Connection selector | Reference connection metadata variables | Trigger implemented, untested; normalized recording-start event is routed. Connection version metadata is not synthesized. |
| OBS Recording Stopped | Connection selector | Reference connection metadata variables | Trigger implemented, untested; normalized recording-stop event is routed. Connection version metadata is not synthesized. |
| OBS Scene Changed | Connection selector; optional Scene Name filter | Reference connection metadata, `obs.sceneName`, and `obs.oldSceneName` | Trigger implemented, untested; scene name/UUID and previous scene name are forwarded only when supplied by OBS. Legacy dotted aliases are not yet claimed. |
| OBS Streaming Started | Connection selector | Reference connection metadata variables | Trigger implemented, untested; normalized streaming-start event is routed. Connection version metadata is not synthesized. |
| OBS Streaming Stopped | Connection selector | Reference connection metadata variables | Trigger implemented, untested; normalized streaming-stop event is routed. Connection version metadata is not synthesized. |
| OBS Vendor Event | Connection selector; optional Vendor and Event text filters | `obsVendorEvent.vendor`, `obsVendorEvent.event` | Trigger implemented, untested; vendor name/type filters and bounded vendor data are routed. Exact legacy variable aliases remain acceptance work. |

## Current repository capability boundary

The repository has `obs_connection_config.py` for validated endpoint configuration and protected password storage, plus `obs_stream_status.py` for a one-shot OBS WebSocket v5 `GetStreamStatus` request. The status client identifies with `eventSubscriptions: 0` and closes after the request. This is not a persistent event listener and does not provide any of the nine trigger families.

Historical baseline note: the source snapshot initially lacked OBS trigger catalogue/router support. This statement is superseded by the implementation and disposition correction below; current status is implemented but untested, with documented variable gaps.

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


**2026-12-26 P3 OBS event normalization and native-action trigger integration — implemented, untested:** added `obs_event_normalizer.py` to convert validated v5 transport envelopes into versioned shared `NormalizedEvent` records. It emits distinct lifecycle types for OBS connection/disconnection, streaming started/stopped, recording started/stopped, scene changed, generic OBS event and vendor event. Generic payloads are flattened into deterministic dotted keys with collision, depth, field-count and text bounds; vendor payloads remain separate. Scene UUID and previous-scene values are included only when OBS supplies them. Each normalized type receives its own delivery ID so the specific trigger and generic OBS Event trigger do not suppress each other in deduplication. `HeadlessChatbotRuntime` now normalizes events at the transport callback and submits them to `NativeActionService.dispatch_event` with the existing runtime safety check; connection transitions use the same path. `action_trigger_router.py` now matches all nine OBS trigger families and supports connection-ID, scene-name, event-name, vendor-name and vendor-event filters; it exposes OBS connection/event/scene/vendor variables and flattened generic event data to action contexts. `trigger_catalogue.py` now advertises all nine trigger definitions for the editor. Scope note: the generic OBS Event trigger currently receives the subscribed Scenes, Outputs and Vendors categories only; arbitrary OBS categories are not yet subscribed. All event paths remain untested and no tests, compilation, build, browser or live OBS checks were run by design. Implementation commits: normalizer `6b75fa5d34fd39795d0d4c6d567aafbe4e78a677`, router `0733006ec28639b02bd0844955c690ee466b4045`, catalogue `01fbd540ace3f8e6a5d3e29ab873a9fb96963be7`, runtime dispatch `4cf3f8c3fe4306ad38bfc33e53a91d23eee5c95e`, event identity/scene optionality `0773a2dceb1b063d27cd63e6e3ef83027f9f6c4c` and `163f3c17bc6d7def715f79196c26079b3894292c`, action variables `02e42ad314a46f8c1d7fd6ab470a3d30b3db1f96` and `df56c6a663f9077a99d092b50a0c1331db32bcf5`, manager deadlock/ownership hardening `73a37bf6ecdbf74d8527ac00cab8a38748aa7d39` and `22dc3eb18ad93914246480ba214432b5e0283806`, raw staging-buffer removal `7f67dfeddb4d768c566c9c68b3e961639390668b`. Next: implement generic OBS event property filters and expand event category subscriptions only where trigger contracts require them; then reconcile the remaining Core/OBS trigger matrix and add regression fixtures when testing is authorized.

**Disposition correction (2026-12-26):** the earlier statement that all nine OBS triggers are unsupported is superseded by this implementation. All nine are now represented in the native trigger catalogue and router and receive normalized event records. This is implementation status, not acceptance-verified support: tests and runtime checks are intentionally pending. Generic OBS Event coverage is limited to Scenes, Outputs and Vendors subscriptions; the old-scene output remains absent unless OBS actually supplies it.


## Generic OBS event property filters — 2026-12-26

The native `obs.event` trigger now supports an optional exact string-valued property filter against the deterministic flattened `obs_event` payload. Configure `event_property` as a dotted path and `event_value` as the expected string; both must be supplied together. Paths are bounded to eight safe segments, values to 512 characters, and the router fails closed if the property is absent or not equal. The catalogue exposes both fields. This deliberately does not coerce numeric/boolean/array values to strings or claim typed comparison operators. Generic event intake remains limited to the currently subscribed OBS Scenes, Outputs and Vendors intents; this change does not expand subscriptions. No tests, compilation, build, browser or live OBS checks were run.


## OBS Event trigger selection and documented variables — 2026-12-26

The reference OBS Event page requires an Event selector and exposes dynamic `obsEvent.*` variables. The native `obs.event` definition now requires a non-empty exact `event_name`; the router fails closed if it is absent or mismatched. The transport subscribes to all 11 OBS WebSocket v5 event-intent categories (bitmask 2047), allowing the selected event to originate from General, Config, Scenes, Inputs, Transitions, Filters, Outputs, SceneItems, MediaInputs, Vendors or UI. Incoming frames still pass the bounded parser and normalizer. Flattened dotted properties are now projected individually into action arguments as `obsEvent.<path>`, while retaining the structured `obsEventData` map. Optional property/value matching remains exact string equality only. This expands event intake and can increase event volume; it does not add typed comparison operators or fabricate connection metadata not supplied by OBS. No tests, builds, compilation, browser or live OBS checks were run.


## OBS trigger save-path correction — 2026-12-26

A final source inspection found that the OBS trigger types were present in the router and editor catalogue, and had dedicated configuration validation, but were missing from `action_definitions.py::_ALLOWED_TRIGGER_TYPES`. Consequently saved action definitions containing OBS triggers could be rejected before reaching the OBS validation/router paths. Added all nine supported OBS trigger types to the action-definition allowlist. This is a save-path enablement correction; it does not change event intake, matching semantics, or claim runtime acceptance. No tests, builds, compilation, browser or live OBS checks were run.


## Final source-state reconciliation — 2026-12-26

The top-level source-contract table and early historical implementation notes above were stale relative to current develop. Current source now has all nine normalized trigger families in the catalogue/router/action-definition allowlist; the persistent client subscribes to all 11 v5 intent categories; generic event triggers require exact event names; dotted properties are flattened and projected as obsEvent.<path>; and optional property filters use exact string equality. Treat historical notes saying “unsupported” or “Scenes/Outputs/Vendors only” as chronology, not current disposition. Current status remains **implemented, untested**. Remaining contract gaps are reference-specific connection metadata (host/name/Studio/WebSocket versions), exact legacy variable aliases where not mapped, and live/provider acceptance. No tests/builds/compilation/browser/live OBS checks were run.


2026-12-26 P3 OBS trigger editor configuration — implemented, untested: the native action editor now renders the configuration fields already accepted by OBS trigger validation/routing: optional connection ID for all OBS trigger families; optional exact scene name; required exact event name and optional paired flattened property-path/exact-string-value filter for `obs.event`; and optional vendor/event-type filters for vendor events. The property value may intentionally be an empty string, matching the validator's contract. This closes an editor-surface gap only; it does not broaden OBS event subscriptions, add unsupported metadata, or claim runtime acceptance. No tests, builds, compilation, browser or live OBS checks were run. Code commits: `036193e16f981766a52b61e27a6f3fc10c096480`, `c076dbce139b211a1360657f243fd96ccb4b1b3d`.