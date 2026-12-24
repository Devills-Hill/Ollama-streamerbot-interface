# Twitch Channel Points reward sub-action contract gaps

**Branch:** `develop`  
**Audit date:** 2026-12-24  
**Evidence:** Historical Streamer.bot reference archive supplied with this project; current repository source inspected on `develop`. The archive is a reference snapshot, not current application source.

## Scope

Reviewed all 17 reward reference pages:

- Configure Rewards
- Get Reward Info
- Reset Reward Counter
- Reset Reward User Counters
- Set Background Color
- Set Cost
- Set Enabled State
- Set Global Cooldown
- Set Group Enabled State
- Set Group Paused State
- Set Max Per Stream
- Set Max Per User Per Stream
- Set Paused State
- Set Prompt
- Set Title
- Update Redemption Status
- Update (title, prompt and cost together)

## Current native evidence

- `twitch_eventsub.py` defines the Channel Points custom reward redemption EventSub type. This is evidence of an intake/normalization foundation, not complete reward management.
- `action_definitions.py` allows the `channel.reward_redemption` trigger.
- The provider adapter advertises `channel.reward_redemption` based on the latest subscription attempt and matching broadcaster grant.
- No native reward-management action types were found in the current action-definition allowlist. The allowlist includes no reward get/update/counter/redemption-status executors.
- `action_service.py` registers chat, moderation and local primitive executors; no Channel Points reward management executor is registered.
- `twitch_helix.py` provides user lookup only; it does not implement Channel Points reward CRUD, redemption status mutation or reward counter operations.

Thus redemption event intake has a partial native foundation, while the 16 remaining management/lookup operations are not established as executable native actions. "Configure Rewards" is a grouping/configuration workspace behavior rather than a single provider mutation and needs separate product-level mapping.

## Contract and implementation requirements

1. **Reward ownership:** distinguish broadcaster-owned rewards from rewards created/managed by this application. Do not copy the historical Streamer.bot-only ownership restriction into native design; enforce Twitch API authorization and reward ownership rules.
2. **Reward identity:** resolve a stable reward ID, never a display title alone. Reward discovery and selection must be broadcaster-scoped.
3. **Field validation:** validate title/prompt lengths, cost integer/range, hex background color, cooldown, enabled/paused booleans and per-stream/per-user limits against current official API constraints before transport.
4. **Update semantics:** additive cost/cooldown/limit operations must read a consistent current value, reject invalid arithmetic (including divide-by-zero), and avoid lost updates. Reset-to-original needs persisted baseline semantics and an explicit policy for rewards not created locally.
5. **Group operations:** groups are application organization unless a provider contract explicitly supports equivalent grouping. Never imply that a local group toggle updated Twitch rewards until each selected reward mutation is confirmed.
6. **Counters:** reward redemption totals and per-user counters may be application-maintained aggregates, not native Twitch fields. Define persistence, reset scope, event deduplication and restart behavior before offering reset actions.
7. **Redemption lifecycle:** fulfill/cancel requires the correct broadcaster grant, redemption ID and reward ID; cancellation has refund consequences. Treat these as destructive provider side effects with permission, confirmation/audit and final emergency-stop checks.
8. **Ambiguous outcomes:** after a timeout on a mutation, reconcile reward/redemption state before retrying. Never blindly repeat a potentially successful status transition or counter reset.
9. **Event identity:** retain EventSub delivery ID and redemption identity, validate broadcaster/reward/user fields and deduplicate before updating counters or invoking actions.
10. **Outputs:** Get Reward Info needs typed, documented output variables and a clear not-found/unauthorized distinction. Mutations need explicit confirmed/failed/unknown results, not success inferred from request submission.
11. **Scopes and provider contract:** verify current official Twitch endpoints, required broadcaster scopes, account-role constraints, rate limits and response schemas before implementation. This audit intentionally does not assert current endpoint/scope names from the historical reference pages.

## Disposition

- Keep the existing redemption EventSub capability classified as intake foundation only.
- Do not claim reward-management parity or register placeholder executors.
- Prioritize a verified Helix reward client and read-only reward discovery/info first; then safe field updates; then redemption status transitions and locally defined counter/group semantics.
- Add contract fixtures and unit tests before enabling any mutation; perform controlled broadcaster-account acceptance separately.

**Validation:** documentation and source inspection only. No runtime source changed and no automated tests were executed.
