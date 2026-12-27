# Twitch chat sub-action contract gaps

**Review date:** 2026-12-27  
**Scope:** Eight historical Twitch chat sub-action contracts compared with the native implementation on `develop`.  
**Evidence boundary:** Source inspection confirms implementation paths; it does not establish passing tests or live Twitch acceptance.

## Current native disposition

| Reference operation | Native implementation | Remaining parity gap |
|---|---|---|
| Send Message | `chat.send` routes through the active provider adapter and returns structured delivery data. | Explicit bot/broadcaster account selection and fallback are not implemented. |
| Reply to Message | `chat.reply` uses the verified triggering message ID as the reply parent. | Explicit account selection/fallback and an independently configured reply target are not implemented. |
| Send Announcement | `twitch.chat.announcement.send` uses the dedicated announcement operation with a validated message and color. | Explicit preferred sender-account selection is not implemented. |
| Clear Chat Messages | `twitch.chat.clear` uses a dedicated moderator-authorized Helix operation and explicit confirmation. | Legacy-style `clearSuccess` compatibility output is not established. |
| Pin Chat Message | `twitch.chat.pin` is wired through dedicated Helix transport, runtime authorization and Action execution. | Confirm full editor parity and result-variable naming. |
| Unpin Chat Message | `twitch.chat.unpin` is wired through dedicated Helix transport, runtime authorization and Action execution. | Confirm full editor parity and result-variable naming. |
| Get Pinned Chat Message | `twitch.chat.pin.get` reads the current pinned message and exposes structured output. | Confirm full editor parity and legacy output aliases. |
| Update Pinned Chat Message Duration | `twitch.chat.pin_duration.update` is wired through dedicated Helix transport, runtime authorization and Action execution. | Confirm full editor parity and result-variable naming. |

## Safety and implementation notes

- Chat send/reply delivery is routed through the active provider adapter; the native outbound message currently selects the bot identity. No implicit broadcaster fallback should be introduced.
- Replies derive their parent message ID from the triggering event, rather than accepting an arbitrary persisted ID. Keep the target bound to verified Twitch event context.
- Announcements are a distinct Helix operation, not a cosmetic option on ordinary chat send.
- Clear-chat and pinned-message mutations require the dedicated chat-management permission, broadcaster/moderator binding and runtime safety checks.
- Pinned-message reads accept the documented read or manage chat-message scope.
- Mutating transport outcomes must remain unknown when the request may have succeeded but acknowledgement was lost; never blindly retry these operations.
- Historical reference output names are not automatically compatibility guarantees. Add aliases only where the editor/runtime variable contract is explicitly defined.

## Next implementation priorities

1. Complete explicit sender identity selection for send, reply and announcement only after the runtime can prove which authorized Twitch account is connected; never silently switch identities.
2. Add provider/channel binding checks for reply context at the final send boundary.
3. Align clear-chat and pinned-message execution variables with the dashboard's documented output contract.
4. Batch exact-HEAD verification: compile, focused transport/action tests, broader Twitch regression tests and container startup checks.
5. Update editor capability metadata only after the corresponding runtime behavior is verified.

## Evidence inspected

- `action_definitions.py`, `action_service.py`, `headless_runtime.py`, `twitch_provider_adapter.py`
- `twitch_moderation.py`
- `tests/test_action_definitions.py`, `tests/test_action_service.py`
- `ROADMAP_V2.0.md`

Tests were not executed during this review. Source inspection is not a substitute for exact-HEAD verification or live Twitch acceptance.
