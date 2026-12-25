# Twitch user sub-action contract gaps

**Branch:** `develop`  
**Audit date:** 2026-12-24  
**Evidence:** Five user reference pages from the supplied historical archive and current source files fetched from `develop`. The archive is a historical contract reference, not current application source.

## Scope reviewed

1. Add Broadcaster Information
2. Add Present User
3. Add Random Users
4. Get Team Info For Target
5. Get User Info For Target

## Current native evidence

- `twitch_helix.py` implements bounded Helix user lookup by login or user ID and returns `ViewerIdentity` records. It is not a full profile, channel, team, subscription, moderator or VIP lookup service.
- `twitch_eventsub.py` has normalized follow, subscription, raid, reward-redemption and chat-event foundations. These event payloads do not constitute a current list of viewers present in chat.
- The action-definition allowlist contains no user/profile/team/present-viewer/random-user sub-action types.
- `NativeActionService` has no registered Twitch user lookup executor.
- No current native source for Twitch team lookup, channel tags, viewer presence roster, moderator/VIP membership lookup, subscription status lookup or channel profile enrichment was identified.

## Per-operation disposition

| Reference operation | Current native status | Required work / caveat |
|---|---|---|
| Add Broadcaster Information | Partial data source only | Resolve the connected broadcaster identity and enrich it through documented Helix endpoints. Define behavior when no broadcaster account is connected; never infer broadcaster identity from the triggering viewer. |
| Add Present User | Unsupported | There is no authoritative complete present-viewer roster in the current EventSub intake. Do not fabricate presence from recent chatters or event history. Define a supported chat-presence source or explicitly mark this legacy behavior unsupported. |
| Add Random Users | Unsupported | Depends on a trustworthy candidate set. Use a cryptographically suitable/randomized selection only after defining the candidate source, bounds, duplicate policy and present-only semantics. |
| Get Team Info For Target | No verified mapping | Historical contract describes team fields, but a currently supported official API source and authorization contract must be verified before implementation. Do not revive deprecated/unsupported endpoints. |
| Get User Info For Target | Partial | Basic identity lookup exists. Description, profile image, account creation time, broadcaster channel metadata and stream/game state require separately verified fields/endpoints. Subscription, moderator and VIP status are authorization-sensitive and cannot be inferred from public user profile lookup. |

## Contract risks and design requirements

1. **Identity source:** support explicit login/ID, triggering actor, broadcaster and validated input/variable sources as distinct typed selectors. Reject ambiguous or missing values; never treat arbitrary display names as stable IDs.
2. **No fabricated presence:** EventSub chat messages prove recent activity, not that a user remains present. Do not label a recent-chat cache as a live viewer roster.
3. **Field provenance:** expose only fields returned by documented endpoints or verified event data. Historical fields such as last-active/previous-active, tag lists, team details and subscription status may not have a supported current API equivalent.
4. **Account roles:** broadcaster and bot identities must remain distinct. Broadcaster-only metadata must use the connected broadcaster grant; viewer-specific private status requires the relevant authorized broadcaster/moderator context.
5. **Privacy/minimization:** do not persist or expose unnecessary profile data. Keep API responses bounded and redact sensitive fields from logs/history.
6. **Random selection:** bound requested count; define replacement/no-replacement behavior, stable indexing, empty-set behavior and deterministic offline fixtures. Present-only selection remains unavailable until a valid presence source exists.
7. **Output compatibility:** document exact variable names, types, missing-user behavior and escaping. Preserve legacy variable names only where semantics are actually supported; return an explicit not-found result rather than the historical mixed string/boolean sentinel.
8. **Rate limits and caching:** batch user lookups within documented limits, use bounded cache lifetimes and handle rate limits/transient errors without returning stale data as current.
9. **Team capability:** verify current official Twitch API support before planning a team adapter. If no supported contract exists, mark team lookup unsupported rather than scraping or calling obsolete endpoints.

## Recommended implementation sequence

1. Expand the Helix user model/client with strictly validated, documented public profile fields and typed not-found behavior.
2. Add broadcaster-context enrichment using the correct broadcaster grant and separate endpoint contracts.
3. Implement safe user-info action schema/executor and output-variable tests.
4. Decide and document the product-level presence source before implementing present/random-user operations.
5. Verify team API availability; otherwise explicitly defer/unsupported.
6. Add fixtures, rate-limit/error tests and controlled account acceptance before enabling the capability.

**Validation:** source and historical documentation inspection only. No runtime source changed and no automated tests were executed.


**2026-12-25 native Twitch public profile query foundation — implemented, untested, partial P3:** added a typed `TwitchUserProfile` model and bounded Helix Get Users profile methods for one or up to 100 login/user-ID selectors. The model exposes only documented public fields (immutable ID, login/display name, broadcaster type, description, profile/offline image URLs and account creation timestamp); it intentionally excludes email and deprecated `view_count`. Requests reuse the app-token lifecycle, bounded streamed JSON reader, 401 invalidation, 403 authorization classification, 429/transient handling and response closure. Added a HeadlessRuntime entry point gated by the existing explicit native viewer-lookup setting. This is a reusable read-only data/service slice, **not** completion of P3: no Native Action schema/executor/editor integration, broadcaster-grant context enrichment, follower/subscriber query, bounded cache/freshness policy or live acceptance is claimed. Present/random users remain unsupported without an authoritative presence source; team lookup remains deferred pending a current supported API contract. Commits: Helix `943155c`; runtime `e610f94`. No tests, compilation, build, browser or live Twitch checks were run by owner direction; exact-HEAD verification and all remaining P3 acceptance work remain open.
