# Twitch follower sub-action contract gaps

**Review date:** 2026-12-24  
**Scope:** Three follower lookup sub-action pages in the supplied historical archive, compared with current Helix helpers, EventSub follow support, action definitions and execution-engine boundaries on `develop`.  
**Disposition:** Follow-event ingestion has partial native infrastructure; the three follower lookup sub-actions are not implemented as native executable actions.

## Reference operations

| Reference operation | Required behavior and outputs | Current disposition |
|---|---|---|
| Get Follow Age Info for Target | Resolve target from invoking user, next input token, or named variable. Return following state, follow timestamp, human-readable long/short age, total age in days/minutes/seconds, resolved display/login/ID, and calendar components (years through seconds). | No target resolver, follow relationship lookup, age calculation or action output mapping identified. |
| Get Follower Count | Return current follower count for the configured channel. | No follower-count query/action identified in `twitch_helix.py` or action definitions. |
| Get Latest Follower | Return latest follower display name, login and user ID. | No latest-follower query/action identified. Existing follow EventSub ingestion is not equivalent to querying the latest follower: it only observes notifications received while subscribed/connected. |

## Existing native follow-event capability

The inspected source does contain a partial follow-event path:
- `twitch_eventsub.py` defines `channel.follow` version 2, validates broadcaster identity and follower identity/timestamp, builds the subscription, handles notifications and includes follow subscriptions in reconciliation.
- `action_definitions.py` recognizes `channel.follow` trigger configuration.
- `action_execution.py` has no follower lookup action implementation; the execution engine is not wired end-to-end to provider HTTP delivery, queues and chat output.

This is meaningful trigger infrastructure, but it does not establish parity for the three query sub-actions or prove a complete user-visible trigger-to-action execution path.

## Contract and implementation requirements

1. **Target resolution:** Define explicit invoking-user, input-token and variable sources. Reject empty, oversized, malformed or ambiguous values. Resolve login/display-name inputs to a stable provider user ID before querying.
2. **Channel identity:** Use the configured authenticated broadcaster ID for channel follower count/latest-follower queries. Do not silently substitute the bot identity or an arbitrary logged-in account.
3. **Authorization:** Verify current Twitch endpoint requirements and the exact moderator/broadcaster identity and follower-read scope before implementation. Missing or revoked authorization must be a typed failure, not an empty follower result.
4. **Pagination and freshness:** Follower count and latest follower must use provider query results, with explicit pagination/ordering and freshness semantics. EventSub cache state cannot be treated as authoritative historical follower state.
5. **Follow-age semantics:** A non-following user must return `isFollowing=false` and a documented empty/null policy for follow date and age fields. Do not fabricate a timestamp or zero-age follow.
6. **Time calculations:** Parse provider timestamps as timezone-aware instants; calculate elapsed durations against an injected/current UTC clock. Calendar years/months differ from fixed elapsed-day divisions, so define the calendar decomposition and test leap days/month boundaries. Document that the reference declares aggregate age fields as strings even though they are numeric quantities.
7. **Output compatibility:** Preserve the reference variable names and types where compatibility requires them, including the nested `followAge.*` components. Avoid locale-dependent date/number formatting in machine-readable outputs; if formatted display strings are required, define a stable locale and format.
8. **EventSub event handling:** Preserve event identity and deduplicate/replay-protect follow notifications. The current notification's timestamp and actor fields should feed a canonical follow event. Reconnect gaps mean EventSub alone cannot guarantee a complete follower history.
9. **Failure distinctions:** Distinguish user-not-found, not-following, broadcaster mismatch, missing permission, provider rate limit, stale/incomplete data and transport failure. Do not collapse these into `isFollowing=false`.
10. **Execution integration:** Register the lookup operations as native action definitions with explicit executors, typed output publication and bounded provider calls. A schema or EventSub subscription by itself is not end-to-end support.

## Recommended implementation sequence

1. Confirm current Twitch follower-read endpoint, scope and response contracts.
2. Implement a shared broadcaster/user identity resolver and typed follower query client.
3. Add follower count and latest follower queries with pagination, freshness and output tests.
4. Add follow-age lookup with all three target sources, not-following behavior and deterministic clock/calendar tests.
5. Complete follow EventSub routing and deduplication through the native trigger/action execution path.
6. Validate permission revocation, rate limits, reconnect gaps, malformed payloads and broadcaster identity mismatch.

## Sources inspected

- Historical reference pages: `followers/get-follow-age-info-for-target.md`, `followers/get-follower-count.md`, `followers/get-latest-follower.md`.
- Current `twitch_helix.py`, `twitch_eventsub.py`, `action_definitions.py` and `action_execution.py` on `develop`.

The supplied archive is a historical reference snapshot, not current repository source. No runtime source changed and no tests were executed.
