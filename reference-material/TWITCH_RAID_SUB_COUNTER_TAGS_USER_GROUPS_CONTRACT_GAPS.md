# Twitch raid, sub-counter, channel-tag and user-group contract gaps

**Audit date:** 2026-12-24  
**Branch:** `develop`  
**Scope:** Historical reference contracts compared with current native source on `develop`. The supplied archive is a historical reference snapshot, not current application source.

## Executive summary

The historical reference contains 2 raid actions, 2 sub-counter actions, 4 channel-tag actions and 3 user-group actions.

The current native implementation has a meaningful **incoming raid event** foundation: EventSub subscription construction, notification normalization, provider event mapping, trigger configuration and capability reporting exist. This does not implement outgoing raid initiation/cancellation. No native sub-counter or channel-tag domain service/action executor was identified. Provider-neutral viewer membership groups are implemented as application-owned data with stable provider/account/user identity, revision-checked CRUD, import/export and membership lookup; the authenticated API also supports explicitly confirmed clearing of all members from one group. This does not imply parity with every historical Streamer.bot user-group action.

A key distinction: the historical `twitch/user-groups` path describes Streamer.bot-managed user groups, not Twitch's public platform user-group API. Native action groups are collections of automation definitions and are not equivalent to viewer membership groups.

This is a documentation/source audit only. No runtime source was changed, no Twitch API calls were made, and no tests were run. No native parity or live acceptance is claimed.

## Reference operations and current disposition

### Raid — two operations

| Reference operation | Contract | Current native disposition |
|---|---|---|
| Start Raid | Required target user login; boolean `startRaidSuccess` output | No outgoing raid action, Helix transport or executor identified |
| Cancel Raid | Cancel current raid; no output variables documented | No outgoing raid cancellation action or executor identified |

**Partial foundation:** current `twitch_eventsub.py` builds and subscribes to `channel.raid` and normalizes incoming raid notifications. `twitch_provider_adapter.py` maps incoming raid notifications into the runtime event envelope and advertises the incoming `channel.raid` subscription state. The action definition catalogue also allows the incoming raid trigger and validates viewer-count filters.

Incoming raid notifications are not outgoing raid controls. The current native provider has no demonstrated start/cancel operation, no outgoing-raid authorization contract and no mutation reconciliation.

### Sub-counter — two operations

| Reference operation | Contract | Current native disposition |
|---|---|---|
| Get Twitch Sub Counter Count | Outputs `subCounter.count`, `subCounter.rollover`, `subCounter.rolloverCount` | No native sub-counter state service or query action identified |
| Set Twitch Sub Counter Count | Required integer count; boolean `setResult` output | No native sub-counter mutation action or executor identified |

The documented counter includes count, current rollover and total rollover count. It is not safe to assume that Twitch subscription notifications alone reconstruct the authoritative counter: gift aggregation, resubscriptions, upgrades, historical baseline, rollover policy and restart persistence all affect semantics. A future native counter should explicitly define whether it is an application-owned counter, a provider-derived statistic or a migrated compatibility value. It must not silently conflate those models.

### Channel tags — four operations

| Reference operation | Contract | Current native disposition |
|---|---|---|
| Add Channel Tag | Required tag text | No native tag action or channel metadata transport identified |
| Clear Channel Tags | Remove all channel tags | No native tag action or transport identified |
| Remove Channel Tag | Required tag text | No native tag action or transport identified |
| Set Channel Tags | List of tags; reference maximum 10 | No native tag action or transport identified |

Before implementation, verify current official Twitch support, endpoint availability, authorization scopes, canonical tag constraints and whether legacy tag behavior has been superseded by channel information/category APIs. The historical maximum of ten is a reference contract, not proof of a current provider limit. Add/remove/clear/set must have explicit behavior for duplicates, case normalization, unsupported tags and empty lists.

### User groups — three operations

| Reference operation | Contract | Current native disposition |
|---|---|---|
| Add User To Group | User login and group name; boolean `addResult` | No native user-membership group service/action identified |
| Remove User From Group | User login and group name; boolean `removeResult` | No native user-membership group service/action identified |
| User In Group | User login and group name; membership boolean plus found-user display name/login/ID/type | Native provider-neutral membership storage and query exist; no direct Core user-group sub-action executor is claimed |

These are historical Streamer.bot user-group operations. They should be treated as application-owned membership lists if migrated, not as Twitch API operations. The existing native `group` action step is a nested/random execution construct; action-definition `group` fields organize automation definitions. Neither represents viewer membership.

A native user-group model therefore needs its own stable group IDs, names, member identity keys, persistence, duplicate handling, import/export, concurrency/revision semantics and membership query contract. Resolve login to a verified Twitch user identity before writing membership; do not key membership solely by mutable display name or login.

## Current native-source comparison

Inspected current `develop` source:

- `action_definitions.py`: allows incoming `channel.raid` trigger configuration and raid viewer-count filters; no outgoing raid, sub-counter, channel-tag or user-membership action types.
- `action_service.py`: no executor registration for these four feature families.
- `action_execution.py`: explicit executor registry returns unsupported when no executor exists; nested `group` execution is not user-group membership.
- `twitch_eventsub.py`: incoming raid subscription and notification normalization exist; no outgoing raid, sub-counter, tag or membership transport.
- `twitch_provider_adapter.py`: maps incoming raid events and reports incoming raid subscription state; no corresponding outbound operation capabilities.
- `twitch_helix.py`: bounded basic user identity lookup only; no verified raid-control, tag or membership service.

The generic HTTP/OAuth foundation and basic identity lookup do not establish any of the missing domain operations.

## Requirements before implementation

1. **Verify current provider contracts.** Check official current Twitch documentation for outgoing raid controls and channel metadata/tag support, including endpoint lifecycle, scopes, account roles, payloads, limits and deprecations. Do not copy historical assumptions or C# method names into native behavior.
2. **Keep incoming and outgoing raid separate.** Preserve the existing inbound EventSub capability. Add outgoing start/cancel only behind a distinct capability and broadcaster authorization contract. A timeout after start/cancel is an unknown side-effect outcome; reconcile current raid state before retrying.
3. **Define counter ownership.** Decide whether the sub-counter is an application-owned durable counter or a provider-derived metric. Specify baseline import, event classification, gift/upgrade handling, rollover arithmetic, reset semantics, persistence and concurrent updates.
4. **Treat tags as provider metadata.** Validate canonical values and limits against current API documentation. Use a typed update model, preserve unrelated channel metadata and reconcile ambiguous mutations.
5. **Treat user groups as application data.** Use stable group/member IDs, verified provider identities, atomic revision-checked membership changes and explicit case/rename behavior. Keep the service provider-neutral where possible.
6. **Preserve legacy outputs deliberately.** Map boolean outputs only when a mutation is confirmed. Define missing user/group behavior and avoid returning success for an unconfirmed side effect.
7. **Add deterministic and live acceptance.** Test schemas, identity resolution, authorization, duplicate operations, concurrency, restart persistence, bounded responses, timeouts and reconciliation. Run controlled provider acceptance separately from offline fixtures.

## Recommended implementation order

1. Preserve and test the existing incoming raid path; verify its capability state and runtime delivery end to end.
2. Design a provider-neutral persistent user-group service; it is application-owned and does not depend on Twitch API support.
3. Specify sub-counter ownership and migration semantics before adding event-driven updates.
4. Verify current Twitch API contracts for outgoing raids and channel tags; implement only if supported and correctly authorized.
5. Add editor configuration, capability reporting, migration and compatibility output mappings after the domain services pass acceptance.

## Evidence limitations

The comparison used the historical supplied reference archive and current source files on `develop`. It did not validate current public Twitch API documentation, make network calls to Twitch, inspect a live account, execute tests or establish browser behavior. The incoming raid path is partial infrastructure, not proof of complete trigger execution. All other listed operations remain unsupported for native parity claims until their implementation and acceptance gates pass.


**2026-12-25 membership-group clear operation — implemented, untested:** `MembershipGroupStore.clear_members()` now clears one group membership list in a single cross-process-locked, revision-checked atomic commit and returns the removed count. The authenticated API exposes `POST /api/v1/membership-groups/members/clear`, requires the explicit confirmation string "CLEAR GROUP MEMBERS", and records a privacy-minimized audit event containing only group ID and removed count. Empty clears are idempotent and do not increment the revision. This is a safe membership-management API operation, not a claim that the historical Core "Clear Users From Group" action has complete imported-definition/editor parity. Added an unexecuted regression for atomic removal, revision behavior, idempotency and stale revisions.
