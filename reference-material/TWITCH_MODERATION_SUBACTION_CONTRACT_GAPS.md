# Twitch moderation sub-action contract gaps

**Review date:** 2026-12-24  
**Scope:** All 16 Twitch moderation sub-action reference pages in the supplied historical archive, compared with current native action definitions, execution-engine boundary and Twitch moderation transport on `develop`.  
**Disposition:** Contract and wiring audit only. No moderation capability is marked end-to-end supported based on schema or transport presence alone.

## Reference inventory

| Reference operation | Pages | Native disposition |
|---|---:|---|
| Moderator membership | Add Moderator; Remove Moderator | No corresponding native action type or moderator-management transport identified. |
| VIP membership | Add VIP; Remove VIP | No corresponding native action type or VIP-management transport identified. |
| User enforcement | Ban User; Timeout User; Unban User; UnTimeout User; Warn User | Partial overlap: native schema has `moderation.ban`, `moderation.timeout`, `moderation.unban`; no dedicated untimeout or warn action. Native timeout excludes zero-duration permanent bans; permanent ban is a separate action. |
| Chat modes | Emote Only; Follow Mode; Slow Mode; Subscriber Only | No native action types or chat-settings transport identified. |
| Shoutout | Send Shoutout | No native shoutout action or transport identified. |
| Shield Mode | Get Shield Mode Status; Update Shield Mode Status | No native shield-mode read/update action or transport identified. |
| **Total** | **16** | |

## Native schema and transport evidence

The current `action_definitions.py` allowlist includes:
- `moderation.timeout`: integer duration from 1 second through 14 days and optional reason (maximum 500 characters).
- `moderation.ban`: optional reason (maximum 500 characters) and mandatory `operator_confirmed: true`.
- `moderation.unban`: empty configuration; target is expected from triggering context.

There are no native action-definition entries for moderator/VIP membership, chat modes, shoutout, shield mode, untimeout or warn.

The current `twitch_moderation.py` implements dedicated timeout, permanent-ban and unban HTTP methods. It requires a dedicated moderation OAuth client and `moderator:manage:banned_users` scope, uses bounded acknowledgement reads, verifies mutation acknowledgements and represents ambiguous outcomes as `unknown` rather than blindly retrying.

Current-source follow-up across the full runtime layers confirms that moderation is wired beyond the generic execution engine: `NativeActionService` registers timeout/ban/unban executors; `HeadlessChatbotRuntime` injects moderation callbacks; those callbacks enforce the shared outbound-effect lock, emergency stop and runtime safety checks, then call the active provider adapter; and `NativeTwitchProviderAdapter` exposes the dedicated moderator-authorized transport. This establishes an executable source path for these three operations, not passing tests or live acceptance. The generic `ActionExecutionEngine` remains transport-agnostic; runtime wiring belongs to the service and HeadlessRuntime layers.

## Contract differences and unresolved details

1. **Target resolution:** Reference actions support user context, next-word input and variable-based targets. Native moderation definitions do not expose a documented source selector or a verified login-to-ID resolution contract. Unban currently relies on triggering context, but its exact identity requirements must be verified in the executor path before claiming support.
2. **Result variables:** Reference ban/timeout/unban operations publish user display name, login, ID, platform and success outputs. Native definitions do not declare equivalent output-variable contracts.
3. **Permanent ban semantics:** Reference Timeout User documents duration zero as permanent ban. Native schema rejects zero and requires a separate explicitly confirmed `moderation.ban`; this is safer but not a drop-in equivalent.
4. **UnTimeout:** No separate native action exists. Do not silently map it to unban until provider semantics and event/result contracts are specified.
5. **Warn:** No native warning action exists. A warning is not equivalent to a chat message.
6. **Moderator/VIP changes:** These are privileged channel-role mutations requiring distinct scopes, target resolution, authorization, audit and acknowledgement handling.
7. **Chat modes:** Follow-only and slow modes have duration semantics; emote-only and subscriber-only have state semantics. A single generic boolean toggle would lose these contracts.
8. **Shield mode:** Read and update operations require status fields, moderator identity, toggle semantics and dedicated permission/error handling.
9. **Shoutout:** Reference exposes a success result and documents cooldown/live-state failures. It needs a dedicated transport and outcome classification, not a generic chat send.
10. **Safety:** Every privileged mutation must fail closed on missing identity/scope, validate target IDs and inputs, audit operator intent, and preserve unknown outcomes when acknowledgements are ambiguous.

## Recommended implementation sequence

1. First establish a tested target-resolution contract (provider-qualified user ID, source selector, and no username-as-ID ambiguity).
2. Wire existing timeout/ban/unban transport through explicit registered executors, including output variables and authorization checks, before adding more moderation operations.
3. Add deterministic executor and transport tests for scope failure, malformed target, response closure, acknowledgement mismatch, interrupted body, timeout/unknown outcome and duplicate invocation safety.
4. Add moderator/VIP, chat-mode, shield and shoutout transports as separate least-privilege capabilities only after required scopes and editor consent are defined.
5. Define warn and untimeout semantics explicitly rather than approximating them.
6. Publish only tested operations as supported in the editor and feature status.

## Sources inspected

- Historical reference pages under `docs/streamerbot/3.api/1.sub-actions/twitch/moderation/` (16 pages).
- Current `action_definitions.py`, `action_execution.py` and `twitch_moderation.py` on `develop`.

No runtime source changed and no tests were executed. The audit was corrected after inspecting `action_service.py`, `headless_runtime.py` and `twitch_provider_adapter.py`; exact-HEAD test execution, browser checks and live moderation acceptance remain open.
