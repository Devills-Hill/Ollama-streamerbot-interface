# Streamer.bot event support matrix — V1.3 evidence boundary

**Document version:** 2  
**Normalized envelope contract:** 2 (see `streamerbot_protocol.NORMALIZED_EVENT_CONTRACT_VERSION`).  
**Status:** Narrow compatibility matrix for the legacy chat/lifecycle routes and synthetic fixture corpus. It is not the complete 539-event manifest, a provider schema catalogue, or a claim of live compatibility.  
**Scope:** Current Twitch incoming-chat route and the limited event shapes listed below. Per-event schema/opaque dispositions and implementation evidence are maintained individually in `ROADMAP_V1.3.md`.

## Subscription boundary

The headless runtime's fallback subscription set is exactly:

- `Twitch.ChatMessage`
- `Twitch.StreamOnline`
- `Twitch.StreamOffline`

The runtime requires all three Twitch events to remain subscribed. Additional source/category/event names are owner-configured through `stream_events_json`; the Streamer.bot event catalog is the authority for selectable names when the connected provider exposes `GetEvents`. The catalog is dynamic and depends on the installed Streamer.bot version and enabled integrations. The synthetic fixture corpus below is evidence for payload handling, not a complete subscription catalog.

## Normalized WebSocket event envelope — contract version 2

The immutable `NormalizedEvent` contract contains these fields in order:

| Field | Type / semantics |
| --- | --- |
| `timestamp` | Original required `timeStamp` string from the standard envelope. |
| `parsed_timestamp` | Parsed `datetime` from the required ISO 8601 date-time string. |
| `source` | Trimmed, non-empty `event.source` string; maximum 160 characters. |
| `event_type` | Trimmed, non-empty `event.type` string; maximum 160 characters. |
| `data` | Object-valued event payload. The property may be omitted and then normalizes to an empty object; explicit null and non-object values are rejected. |
| `raw` | Original event packet object retained for provenance. Consumers must not expose it wholesale in prompts, logs or public output. |

The standard envelope requires a `timeStamp` containing a valid ISO 8601 date-time string and an `event` object containing non-empty string `source` and `type`. Legacy string-valued `event`, timestamp aliases/numeric timestamps, missing or malformed timestamps, explicit null `data`, and non-object metadata/data are rejected. Unknown top-level envelope extensions remain in `raw`; they do not become event facts. The inbound WebSocket decoder separately bounds each message to 1 MiB and rejects non-standard JSON numeric constants.

## Contract boundaries — do not merge these evidence domains

The following are distinct contracts with different authorities. A field in one domain is never evidence that the same field exists in another.

| Contract domain | Authority / evidence | Permitted use | Explicit non-equivalence |
| --- | --- | --- | --- |
| WebSocket transport envelope | Official WebSocket Receiving Events guide; normalized envelope contract v2 | Validate `timeStamp`, `event.source`, `event.type`, and object-valued `data`; route by exact source/type. | Does not define provider event payload fields or Action trigger variables. |
| WebSocket event payload | Exact official `/api/websocket/events/...` page and its schema, or an explicit **No Schema Available** record; sanitized live packets may add version-specific evidence only when captured and version-labelled. | Define payload paths, types, nullability, roles, facts, bounds and privacy per exact source/event. | Generated examples are schema illustrations, not live packets. Missing schemas remain opaque. |
| Action/trigger contract | Exact official `/api/triggers/...` page, including its trigger-specific variables and selectors. | Describe when an Action fires and what variables Streamer.bot makes available to that Action. | Trigger variables, `%...%` substitutions and Action arguments are not WebSocket `data` fields and must never be copied into an event parser without independent WebSocket evidence. |
| Integration/configuration/UI contract | Exact integration setup, settings or UI documentation. | Describe configured connections, credentials, selectors, enabled integrations and UI state. | Configuration values and UI labels are not emitted event facts or authentication evidence in an event payload. |
| Repository fixtures | Named fixture file, provenance and whether synthetic or sanitized-live. | Regression-test only the contract and provenance they actually represent. | A synthetic fixture or legacy compatibility parser does not prove official schema conformance or installed-version compatibility. |

Example separation: `Twitch.WatchStreak` uses the WebSocket schema's `data.user` and `data.broadcaster` paths for distinct participant/channel roles. The separate Watch Streak Action trigger variables (such as `watchStreak` and `systemMessage`) belong to the Action contract; they are not added to the WebSocket payload contract unless the WebSocket schema independently defines them.

No-schema example: when an event page says **No Schema Available**, the WebSocket payload domain records that absence and the event remains opaque. A populated Action trigger page, integration settings page or UI selector does not fill the schema gap.

## Supported and fixture-backed event shapes

The field examples below are only the fields present in the checked-in synthetic fixture or directly consumed by the current parser/policy. Provider payloads may contain additional fields; those are not implicitly part of this contract.

| Source / event | Evidence and observed data fields | Actor / target semantics | Runtime route and category | Response eligibility |
| --- | --- | --- | --- | --- |
| Twitch / `ChatMessage` | Synthetic fixture: `userName`, `message`, `messageId`. Chat parser also accepts `message` as text or object, top-level `text`, `user` / `chatter`, and reply metadata. | Chatter comes from the supplied user/chatter object or username fallback. Reply target comes only from supported direct-reply metadata; a thread root is not treated as a direct reply target. | `chat`; excluded from generic event-context summaries. | Incoming chat is Twitch-based and addressed-chat policy decides whether inference/reply is eligible. A normal unaddressed message is not a response trigger. |
| Twitch / `StreamOnline` | Fixture contains no event data fields. | No actor or target is required. | `online`; resets stream context and marks stream live, subject to runtime generation checks. | Lifecycle state update is not itself proof that a public reaction is enabled. Any optional reaction remains subject to event-reaction controls. |
| Twitch / `StreamOffline` | Fixture contains an empty data object. | No actor or target is required. | `offline`; marks stream offline and applies lifecycle cleanup. | Same opt-in reaction gates as other events. |
| Twitch / `Follow` | Fixture: `userName`; duplicate fixture also includes `messageId`. | `userName` is the supplied follower identity in this fixture; target is not represented. | Generic `event` route; `community` reaction category. | Only when the event is subscribed, selected for responses, master reactions are enabled, stream/live and emergency-stop gates permit it, and cooldown/deduplication checks pass. |
| Twitch / `Sub` | Fixture: `userName`, `subTier`. | `userName` is the supplied subscriber identity; fixture does not establish gift/renewal semantics. | Generic `event` route; `community` category. | Explicit event-response selection and all runtime safety gates required. Guidance must not infer paid/gifted/renewed status from this fixture. |
| Twitch / `Cheer` | Fixture: `userName`, `bits`. | `userName` is the supplied cheerer identity; no separate target. | Generic `event` route; `community` category. | Explicit event-response selection and all runtime safety gates required. Use only supplied amount/details. |
| Twitch / `Raid` | Fixture: `userName`, `viewers`. Policy additionally recognizes direction fields such as `fromBroadcaster` and `toBroadcaster`, including username/display-name variants. | Direction is unknown unless sender and destination can be established. Never infer incoming versus outgoing from a generic raider name alone. | Generic `event` route; `community` category. | Explicit event-response selection and all runtime safety gates required. Guidance distinguishes incoming/outgoing only when supported fields establish direction. |
| OBS / `SceneChanged` | Fixture: `sceneName`; scene extraction also accepts supported nested `eventData.sceneName`. | Scene is the affected resource; no human actor is assumed. | Generic `event` route; `obs` category. | Explicit event-response selection and all runtime safety gates required. Scene context is bounded; it is not chat by itself. |

## Unknown, partial and malformed events

- **Unknown source/type pair:** The envelope may be normalized, but the event-context policy returns an opaque result. It cannot inherit a same-named contract from another source and no recursive alias extraction is performed. Subscription availability is checked against the installed `GetEvents` catalogue when available; the Subscribe acknowledgement is validated against the requested event map.
- **Missing `data`:** Normalizes to an empty object because the envelope documentation does not mark the property required. Event-specific consumers treat absent fields as unknown.
- **Explicit null or non-object `data`:** Rejected by the protocol normalizer.
- **Missing/invalid source or type, non-object `event`, empty/overlong names:** Rejected.
- **Missing, aliased, numeric or malformed timestamp:** Rejected; only the required `timeStamp` ISO 8601 date-time string is accepted by contract v2.
- **Legacy string metadata:** Rejected; source-less packets cannot enter source-specific event dispatch.
- **Duplicate event:** Transport preserves delivery order and does not deduplicate. Runtime deduplication is a separate policy disposition, not a transport parse error.
- **Test events:** Event-specific `isTest` handling is permitted only where the exact WebSocket event schema defines that field; do not infer test status from trigger variables or other event families.

## Disposition and reason vocabulary

The V1.3 trace layer should use stable machine-readable dispositions rather than deriving meaning from log prose:

| Disposition | Meaning |
| --- | --- |
| `processed` | Valid event reached its intended state/context or response workflow. |
| `ignored` | Event was intentionally outside the supported/active path (for example, test event in normal mode). |
| `suppressed` | Event was valid but a policy, permission, cooldown, deduplication or safety gate prevented a side effect. |
| `rejected` | Envelope or required event-specific structure was malformed or outside a declared bound. |
| `failed` | A processing stage failed after acceptance; no success should be implied. |

Initial stable reason codes for trace adoption:

- `event.test_mode_required`
- `event.unknown_type`
- `event.malformed_envelope`
- `event.invalid_data_shape`
- `event.stale_connection_generation`
- `event.duplicate_delivery`
- `event.subscription_disabled`
- `event.response_not_selected`
- `event.reactions_disabled`
- `event.emergency_stop`
- `event.stream_not_live`
- `event.cooldown_active`
- `event.queue_full`
- `event.inference_unavailable`
- `event.delivery_failed`

These names define the V1.3 documentation contract; existing runtime logs and counters are not yet fully migrated to emit them. Do not claim trace-schema implementation from this inventory alone.

## Sanitized fixture coverage

`tests/fixtures/streamerbot_events_v1.json` is schema version 1 and contains synthetic examples for ChatMessage, Follow, Sub, Cheer, Raid, StreamOnline, StreamOffline and OBS.SceneChanged, plus duplicate delivery, same-time burst, missing event type and non-object data cases. The fixture tests verify transport replay, malformed-envelope isolation and an offline headless-runtime route. Fixture field sets are deliberately representative, not exhaustive provider schemas.

## Explicit non-claims and next evidence

- This matrix does not claim support for YouTube, Kick or other incoming chat adapters. The complete documentation-derived event manifest and each event's individual schema/opaque disposition are tracked in `ROADMAP_V1.3.md`. This document remains a deliberately narrow legacy-route/fixture inventory, not the source of truth for the 539-event manifest.
- It does not claim every discovered Streamer.bot catalog event has a runtime-specific parser or safe response template.
- It does not claim live provider payload compatibility; sanitized live/catalog samples and controlled test-channel acceptance remain required.
- Before adding a new event family, capture a sanitized provider fixture, define actor/target and nullable-field semantics, add contract tests, and confirm the event cannot bypass opt-in and outbound safety gates.
