# Twitch subscriber sub-action and trigger contract gaps

**Review date:** 2026-12-24  
**Scope:** Two subscriber lookup sub-actions and eight subscription lifecycle trigger reference pages in the supplied historical archive, compared with current `develop` EventSub, Helix, action-definition, provider-contract and execution-engine source.  
**Disposition:** Partial subscription-event infrastructure exists; subscriber lookup parity and the detailed legacy trigger semantics are not complete.

## Subscriber lookup sub-actions

| Reference operation | Required outputs | Native disposition |
|---|---|---|
| Get Latest Subscriber | `latestSubscriber.userName`, `userId`, `userLogin`, `tier`, `planName`, `isGift`. | No native latest-subscriber query action or Helix transport identified. |
| Get Subscriber Count | `subscriberCount` and weighted `subscriberPoints` (Tier 1 = 1, Tier 2 = 2, Tier 3 = 6). | No native subscriber-count/points query action or transport identified. |

The historical reference does not define whether “latest” means latest event observed locally or latest subscriber returned by a provider query, nor how the action should behave when the channel has no subscribers or the authorized account cannot read subscriber data. These semantics must be fixed before implementation.

## Subscription lifecycle triggers

Eight reference trigger pages were reviewed:

| Reference trigger | Expected behavior | Current native evidence / gap |
|---|---|---|
| Subscription | New paid/Prime subscription; tier filter; multi-month fields. | Generic `channel.subscribe` event subscription and normalization exist. Trigger config accepts generic `channel.subscription` with optional tier/gift filters, but the inspected code does not establish exact event-to-trigger routing or multi-month semantics. |
| Resubscription | Renewal, tier, streak/cumulative months, multi-month duration/tenure, shared streak. | `channel.subscription.message` is subscribed and normalized generically; no dedicated resubscription trigger contract or complete variable derivation identified. |
| Gift Subscription | Individual gifted sub, recipient, tier, months, gift-bomb relation, anonymous/random flags and gifter milestone. | Gift EventSub type is subscribed and normalized generically; recipient/gift-bomb/milestone filters and variables are not shown as dedicated native trigger definitions. |
| Gift Bomb | Grouped gifts, total gifts, recipient-indexed variables, anonymity, tier, system message and bonus/total-shared flags. | No gift-bomb aggregation/windowing, indexed recipient output or dedicated trigger config identified. A single gift notification is not sufficient proof of gift-bomb parity. |
| Gift Paid Upgrade | User upgrades gifted subscription. | No dedicated trigger definition or normalization of upgrade provenance identified. |
| Prime Paid Upgrade | Prime-to-paid upgrade, destination tier and system message. | No dedicated trigger definition or explicit Prime-upgrade event classification identified. |
| Pay It Forward | User pays forward a gifted subscription. | No dedicated trigger definition or explicit pay-it-forward classification identified. |
| Sub Counter Rollover | Local counter threshold, rollover value and rollover count. | No native counter state/configuration/rollover trigger identified; this is not a direct provider subscription event. |

Current `twitch_eventsub.py` defines and subscribes to four provider event types: `channel.subscribe`, `channel.subscription.gift`, `channel.subscription.message` and `channel.subscription.end`. A bounded generic normalizer validates broadcaster identity, delivery ID, selected identity/tier/gift/month fields and optional message text. The worker routes these normalized events to its callback. This is meaningful event-ingestion infrastructure, but it does not prove trigger-specific classification, complete variable parity, editor registration, durable deduplication or end-to-end action execution.

Current `action_definitions.py` validates a generic `channel.subscription` trigger with optional tier and `is_gift` filters. It does not by itself establish the eight distinct legacy trigger behaviors above. The inspected `twitch_helix.py` has no subscriber query implementation, and `action_execution.py` does not provide subscriber lookup action executors.

## Contract and implementation requirements

1. **Authorization and identity:** Use broadcaster-authorized subscriber-read access for subscriber queries and subscription events. Confirm the current provider scopes and token ownership against authoritative API contracts; do not assume the connected bot identity is the broadcaster.
2. **Latest subscriber semantics:** Decide whether this is provider query state or most-recent locally observed event. Define deterministic ordering, pagination, tie handling, empty-channel behavior and freshness metadata.
3. **Subscriber count and points:** Define treatment of paid, Prime, gifted, shared-gift and other provider subscription records. Compute weighted points from validated tier counts; never infer counts from EventSub events alone.
4. **Event classification:** Preserve distinctions among new subscriptions, renewals, gifts, gift-bomb grouping, paid upgrades, Prime upgrades, pay-it-forward and subscription end. Map provider payload fields explicitly and fail closed on ambiguous classifications.
5. **Gift-bomb aggregation:** Specify grouping key, time window, anonymous gifts, partial/missing recipient details, total gift count and bounded recipient-index output. Handle out-of-order and duplicate deliveries.
6. **Multi-month semantics:** Keep subscription duration, tenure, cumulative months and streak months distinct. Respect whether user streak information is shared; absent values must not be fabricated.
7. **Counter rollover:** Treat the sub-counter as separately configured application state with atomic increments, threshold changes, rollover count persistence and restart behavior; it is not an EventSub event.
8. **Outputs:** Define stable native types and names for user identity, tier, gift flags, counts, points, months, timestamps, message text and recipient collections. Document any compatibility aliases and avoid leaking absent values as misleading defaults.
9. **Delivery reliability:** Persist/deduplicate EventSub message IDs at the event-admission boundary, define replay behavior, and ensure reconnect/reconciliation does not create duplicate trigger invocations. In-memory validation alone is not durable deduplication.
10. **Execution integration:** Wire normalized events through explicit trigger registration, filter evaluation, queues and action dispatch. Add end-to-end tests from representative provider frames through emitted trigger payloads.
11. **Read-query safety:** Bound pagination and response sizes, validate provider response identities and totals, classify authorization/transient/empty outcomes, and avoid presenting stale cached subscriber data as current.

## Recommended implementation sequence

1. Verify current provider subscriber-read endpoints, scopes, response pagination and subscription event schemas.
2. Define subscriber count/points and latest-subscriber semantics; add read-only Helix query contracts and tests.
3. Expand normalized subscription events into typed event variants with explicit classifications and complete, nullable legacy output models.
4. Implement dedicated subscription, resubscription, gift, upgrade and pay-it-forward trigger mappings.
5. Add bounded gift-bomb aggregation and separately persisted sub-counter rollover state.
6. Complete durable event deduplication, reconnect/replay behavior and native router/executor integration.
7. Publish support only after end-to-end tests cover each trigger and both lookup actions.

## Sources inspected

- Historical subscriber sub-actions: `get-latest-subscriber.md`, `get-subscriber-count.md`.
- Historical Twitch subscription triggers: `subscription.md`, `resubscription.md`, `gift-subscription.md`, `gift-bomb.md`, `gift-paid-upgrade.md`, `prime-paid-upgrade.md`, `pay-it-forward.md`, `sub-counter-rollover.md`.
- Current `twitch_eventsub.py`, `twitch_helix.py`, `action_definitions.py`, `action_execution.py` and `provider_contracts.py` on `develop`.

The supplied archive is a historical reference snapshot, not current repository source. No runtime source changed and no tests were executed.
