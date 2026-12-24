# Twitch chat sub-action contract gaps

**Review date:** 2026-12-24  
**Scope:** Eight Twitch chat sub-action reference pages in the supplied historical archive, compared with the current native action-definition schema and moderation transport on `develop`.  
**Evidence boundary:** This is a contract/schema audit. It does not claim that a native action is wired end-to-end unless that wiring was established by the inspected source.

## Reviewed reference contracts

| Reference page | Documented contract | Current native disposition |
|---|---|---|
| Send Message | Message text; choose bot or broadcaster account; optional fallback to broadcaster. | Partial executable analogue: `chat.send` is registered by `NativeActionService`; `HeadlessChatbotRuntime` injects the chat callback, which sends through the active provider adapter. The current schema/runtime does not establish legacy bot-versus-broadcaster selection or fallback semantics. |
| Reply to Message | Reply target message ID (defaults from `%msgId%`); message text; bot/broadcaster selection and fallback. | Partial schema-level analogue: `chat.reply` accepts message only and derives context elsewhere; explicit reply ID and account/fallback contract are absent from its definition schema. |
| Send Announcement | Preferred bot/broadcaster account, announcement color and message. | No dedicated announcement action or color/account contract identified. Generic `chat.send` must not be presented as announcement parity. |
| Clear Chat Messages | Clear all chat messages; outputs `clearSuccess`. | No dedicated clear-chat action or result variable identified. |
| Pin Chat Message | Message ID and optional duration (30–1800 seconds, or null until stream end). | No dedicated pin action, duration contract or acknowledgement output identified. |
| Unpin Chat Message | Unpin the current pinned message. | No dedicated unpin action identified. |
| Get Pinned Chat Message | Retrieve current pinned message. | No dedicated read action or pinned-message output contract identified. |
| Update Pinned Chat Message Duration | Message ID and optional duration (30–1800 seconds, or null until stream end). | No dedicated duration-update action identified. |

## Current native schema evidence

The inspected `action_definitions.py` allowlist includes:
- `chat.send` with message and platform fields; Twitch message length is constrained to 500 characters.
- `chat.reply` with message only.
- `moderation.timeout`, with bounded duration and reason.
- `moderation.ban`, requiring explicit operator confirmation.
- `moderation.unban`, whose target is taken from triggering context.

The inspected `twitch_moderation.py` exposes dedicated timeout, permanent-ban and unban transport operations. It requires dedicated moderation authorization and validates acknowledgements. Ambiguous transport outcomes are represented as unknown rather than being blindly retried.

Current-source follow-up confirms runtime wiring for both operations: `NativeActionService` registers `chat.send` and `chat.reply`; the runtime injects `_send_native_action_chat`; the callback resolves the active provider adapter; and the Twitch adapter exposes Helix chat send. `chat.reply` obtains the verified triggering message ID from the execution context and sends it as the reply parent. This establishes an executable native path in source, not passing tests or live acceptance. Legacy account selection/fallback and announcement, clear-chat and pinned-message parity remain absent.

## Compatibility and safety gaps

1. **Account identity:** The reference explicitly chooses bot vs broadcaster identity and, for message/reply, defines fallback behavior. A future native contract needs an explicit authorized sender identity policy; it must not silently switch accounts.
2. **Reply target:** A reply needs a validated source message ID and provider/channel binding. The current action definition does not expose a target ID.
3. **Announcement semantics:** Announcement color and account requirements are a distinct API operation, not a cosmetic chat-send option.
4. **Pinned-message lifecycle:** Pin/unpin/read/update require dedicated Helix contracts, scopes, message ownership validation, duration bounds and result variables.
5. **Clear-chat behavior:** Clearing chat is a high-impact moderation operation and requires explicit authorization, audit and a structured success/failure outcome.
6. **Delivery uncertainty:** Mutating requests must preserve unknown outcomes when acknowledgement is absent; automatic retries can duplicate or repeat moderation effects.
7. **Editor visibility:** Unsupported reference operations must not appear as supported merely because a related generic chat action exists.

## Recommended implementation sequence

1. Verify and document the existing native chat send/reply execution path and identity-selection policy.
2. Define provider-qualified reply context and a dedicated announcement action, with explicit account and color settings.
3. Add pinned-message read/mutation operations only after scopes, permission UX, bounded response validation and acknowledgement behavior are defined.
4. Treat clear-chat as a separately authorized moderation capability.
5. Add deterministic transport and executor tests for success, permission failure, malformed acknowledgement, timeout/unknown outcome and response closure.
6. Update the native editor capability catalogue only after executable wiring and tests pass.

## Sources inspected

- Historical reference pages:
  - `docs/streamerbot/3.api/1.sub-actions/twitch/chat/send-message-to-channel.md`
  - `reply-to-message.md`
  - `send-announcement-to-channel.md`
  - `clear-chat-messages.md`
  - `pin-chat-message.md`
  - `unpin-chat-message.md`
  - `get-pinned-chat-message.md`
  - `update-pinned-chat-message-duration.md`
- Current `action_definitions.py` and `twitch_moderation.py` on `develop`.

No runtime source changed and no tests were executed. Runtime wiring was confirmed by inspecting `action_service.py`, `headless_runtime.py` and `twitch_provider_adapter.py`; exact-HEAD test execution and live acceptance remain open.
