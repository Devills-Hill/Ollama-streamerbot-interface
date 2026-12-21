# Streamer.bot event support matrix — V1.3 contract draft

**Contract version:** 1  
**Status:** Source-reviewed inventory; provider-version-specific payload variants still require sanitized live/catalog evidence.  
**Scope:** Current Twitch incoming-chat trigger and the Streamer.bot event shapes already represented in the repository. This is not a claim that every Streamer.bot event is supported.

## Subscription boundary

The headless runtime's fallback subscription set is exactly:

- `Twitch.ChatMessage`
- `Twitch.StreamOnline`
- `Twitch.StreamOffline`

The runtime requires all three Twitch events to remain subscribed. Additional source/category/event names are owner-configured through `stream_events_json`; the Streamer.bot event catalog is the authority for selectable names when the connected provider exposes `GetEvents`. The catalog is dynamic and depends on the installed Streamer.bot version and enabled integrations. The synthetic fixture corpus below is evidence for payload handling, not a complete subscription catalog.

## Normalized event envelope — version 1

The current immutable `NormalizedEvent` contract contains these fields in order:

| Field | Type / semantics |
| --- | --- |
| `timestamp` | Original `timeStamp` value, falling back to `timestamp`; may be absent or retain an unparseable provider value. |
| `parsed_timestamp` | UTC-aware `datetime` when an epoch number or supported ISO-8601 string parses; otherwise `None`. |
| `source` | Trimmed `event.source`; bounded non-empty string for standard object metadata. Legacy string metadata is retained with an empty source. |
| `event_type` | Trimmed `event.type`; bounded non-empty string. Legacy string metadata is accepted as the event type. |
| `data` | Event data object; missing or null data normalizes to an empty object. Other shapes are rejected. |
| `raw` | Original event packet object, retained for compatibility/provenance. Consumers must not expose it wholesale in prompts, logs or public output. |

Standard metadata requires an `event` object containing string `source` and `type`. A legacy string `event` value remains accepted for compatibility and has no source. Source/type values are trimmed, non-empty and at most 160 characters. The timestamp is read from `timeStamp` before `timestamp`; parsing failure does not reject the event, but leaves `parsed_timestamp` unset. The inbound WebSocket decoder separately bounds each message to 1 MiB and rejects non-standard JSON numeric constants.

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

- **Unknown source/type:** A syntactically valid envelope can be normalized and dispatched as a generic event. It is not re-labelled as a known event family. A usable provider catalog rejects unknown subscription names; without a catalog, Streamer.bot's Subscribe response remains the final validation.
- **Missing/null `data`:** Normalizes to an empty object. Event-specific consumers must treat absent fields as unknown, not invent values.
- **Non-object `data`:** Rejected by the protocol normalizer; transport dispatch ignores malformed envelopes without disconnecting the connection.
- **Missing source/type in object metadata, invalid metadata type, empty or overlong names:** Rejected.
- **Legacy string metadata:** Accepted for compatibility, with an empty source; it does not gain a fabricated source identity.
- **Malformed timestamp:** Preserved as the raw timestamp with `parsed_timestamp=None`; timestamp absence alone does not make an otherwise valid envelope malformed.
- **Duplicate event:** Transport preserves delivery order and does not deduplicate. Runtime deduplication uses explicit provider/message IDs where available and a bounded fingerprint fallback when timestamp and payload permit; duplicate suppression is a runtime disposition, not a transport parse error.
- **Test events:** Ignored in normal operation when marked `isTest`; offline test mode is the explicit isolated path for test lifecycle/reaction previews.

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

- This matrix does not claim support for YouTube, Kick or other incoming chat adapters. Complete event identity coverage is tracked in `ROADMAP_V1.3.md`; this document remains a V1.2-era fixture/payload inventory until every event has its own audited contract.
- It does not claim every discovered Streamer.bot catalog event has a runtime-specific parser or safe response template.
- It does not claim live provider payload compatibility; sanitized live/catalog samples and controlled test-channel acceptance remain required.
- Before adding a new event family, capture a sanitized provider fixture, define actor/target and nullable-field semantics, add contract tests, and confirm the event cannot bypass opt-in and outbound safety gates.
