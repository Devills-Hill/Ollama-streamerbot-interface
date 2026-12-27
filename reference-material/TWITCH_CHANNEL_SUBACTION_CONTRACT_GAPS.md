# Twitch channel sub-action contract gaps

**Review date:** 2026-12-24  
**Scope:** All five Twitch channel sub-action pages in the supplied historical reference archive, compared with current native action definitions, Twitch Helix lookup and EventSub contracts on `develop`.  
**Disposition:** Public channel metadata lookup is now implemented as a read-only Native Actions operation; the remaining five channel-management operations are not implemented. This does not constitute channel mutation or full channel parity.

## Reference inventory

| Reference operation | Reference contract | Native disposition |
|---|---|---|
| Get Channel Information (supporting read primitive) | Public broadcaster name, language, game/category, title, delay, tags, content-classification labels and branded-content flag. | Implemented as `twitch.channel.info` via Helix `GET /helix/channels`, with explicit broadcaster identity, app-token auth, bounded response validation and execution-local output variables. Untested; not one of the historical five write/count sub-actions. |
| Add Viewer Count | Populate integer `viewerCount` with current live viewer count. | Implemented as `twitch.channel.viewer_count` using Helix `GET /helix/streams`, explicit broadcaster identity, validated current `viewer_count`, and explicit offline result (`isLive=false`, count 0). Untested; not release-accepted. |
| Create Clip | Optional title; duration 5–60 seconds (default 30); success, clip ID, creation time and URL outputs. | No clip-creation action, Helix clips transport or equivalent output contract identified. |
| Create Stream Marker | Optional description; success, marker ID, creation time, description and VOD position outputs. Requires VOD availability. | No stream-marker action or Helix marker transport identified. |
| Set Channel Branded Content | Enabled/Disabled/Toggle state; success output. | No channel branded-content action or transport identified. |
| Set Channel Game | String or selected game source; resolve game name/ID/box art; success and game outputs. | Implemented `twitch.channel.set_category` with exact-name/canonical-ID resolution, broadcaster identity/scope, Helix mutation and unknown-outcome protection. |
| Set Channel Title | New title; success output. | Implemented as `twitch.channel.set_title` using the matching broadcaster's optional `channel:manage:broadcast` grant and Helix Modify Channel Information. Confirmed and unknown outcomes are exposed separately; ambiguous writes are never retried automatically. Focused regressions added; execution pending. |

## Existing native capabilities and limits

- `twitch_helix.py` provides bounded user/profile lookup, viewer identity resolution and read-only public channel metadata via `GET /helix/channels`. It supports channel title/category updates and exact-name game catalogue lookup; clip creation and stream marker creation are now implemented.
- `twitch_eventsub.py` normalizes provider events, including raid events with a raid-specific viewer count. That event field must not be reused as a live-channel concurrent viewer count.
- `action_definitions.py` now exposes read-only `twitch.channel.viewer_count` and `twitch.channel.info` operations. Branded-content disclosure mutation is implemented with explicit enable/disable and ambiguous-outcome read-back;  channel category/title mutations, native clip creation and stream markers are now registered actions.
- The inspected action engine remains a sequential allowlisted executor and explicitly is not wired to HTTP/provider events/queues/chat output. A transport or schema addition alone would not prove executable support.

## Contract and safety requirements

1. **Viewer count:** Require an explicit live channel identity and a current Helix stream lookup. Define offline/no-stream behavior and output semantics; never substitute raid counts or cached stale values without declaring freshness.
2. **Clip creation:** Enforce Twitch's duration range and title bounds; validate response identity, clip ID, creation timestamp and URL. Clip creation is a side effect and must preserve unknown outcomes if the request times out after submission.
3. **Stream markers:** Require broadcaster authorization and the appropriate marker scope; validate VOD availability errors and bounded response fields. Do not retry an ambiguous create request automatically, as it may create duplicate markers.
4. **Branded content:** Define Enabled/Disabled/Toggle against a fresh state read. Toggle must not be implemented as a blind retry because a timeout may have applied the first mutation.
5. **Channel category:** Resolve a game name to a canonical Twitch game ID before mutation. Reject ambiguous/missing matches rather than guessing; keep display name, ID and artwork metadata distinct.
6. **Channel title:** Validate length and control characters, require the broadcaster's channel-management authorization, and verify the returned channel identity/state.
7. **All operations:** Use provider-qualified broadcaster identity, least-privilege OAuth scopes, bounded HTTP bodies/timeouts, response closure, sanitized errors, audit records and deterministic transport/executor tests. Keep schema, transport, executor registration and editor capability status separate evidence layers.

## Recommended sequence

1. Add a reusable, bounded Helix channel/stream read layer with explicit broadcaster identity and offline semantics.
2. Implement viewer-count retrieval as a read-only capability and test online/offline/mismatched/duplicate response cases.
3. Implemented channel category mutation with canonical game-ID resolution, broadcaster authorization and unknown-outcome handling. Channel-title mutation is also implemented. Native clip and stream-marker creation are implemented with broadcaster authorization and unknown-outcome protection. Native clip creation is implemented with `clips:edit` and unknown-outcome protection.
4. Add clip and marker creation as distinct side-effecting capabilities with duplicate-creation protections and output-variable contracts.
5. Add branded-content state only after the current-state read and toggle concurrency semantics are defined.
6. Register each executor and publish editor support only after end-to-end tests prove schema, identity, transport, outputs and failure handling.

## Sources inspected

- Historical pages:
  - `docs/streamerbot/3.api/1.sub-actions/twitch/channel/add-viewer-count.md`
  - `create-clip.md`
  - `create-stream-marker.md`
  - `set-channel-branded-content.md`
  - `set-channel-game.md`
  - `set-channel-title.md`
- Current `action_definitions.py`, `action_execution.py`, `twitch_helix.py`, `twitch_eventsub.py` and `provider_contracts.py` on `develop`.

The public channel metadata read path is implemented as `twitch.channel.info`; current live viewer count is implemented as `twitch.channel.viewer_count`. Both are wired through `HeadlessChatbotRuntime` and `NativeActionService`, validated in action definitions, and exposed in the Actions editor. Both remain untested. Viewer count closes the Add Viewer Count read operation only; the remaining channel mutation/clip/marker operations are still outstanding. Official endpoint contract: https://dev.twitch.tv/docs/api/reference/channels. No tests were executed.


## 2026-12-27 implementation update

- Added `twitch.channel.set_title` across Helix transport, broadcaster OAuth scope request, runtime identity/scope gate, Native Actions executor, persisted definition validation and dashboard editor/catalogue.
- The action requires the token's Twitch user ID to match the requested broadcaster and `channel:manage:broadcast` to be present. The scope is optional at authorization time, so existing broadcaster grants remain valid; users must reconnect to grant it before using the action.
- A transport failure or HTTP 5xx is surfaced as an unknown outcome and must be manually verified before retry. HTTP 204 is the only success acknowledgement.
- Focused Helix, executor, definition and UI regressions were added but not executed in this connector-only session.
