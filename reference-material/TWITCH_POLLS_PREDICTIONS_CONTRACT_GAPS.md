# Twitch poll and prediction contract gaps

**Review date:** 2026-12-24  
**Scope:** Ten Twitch poll/prediction sub-action pages and ten corresponding trigger pages in the supplied historical archive, compared with current native action definitions, provider contracts, EventSub implementation and execution engine on `develop`.  
**Disposition:** No poll or prediction action/trigger is marked natively supported.

## Sub-action inventory

### Polls (4 pages)

| Reference operation | Contract evidence | Native disposition |
|---|---|---|
| Create Poll | Required title and choices (2–5); optional channel-points-per-vote and duration; outputs poll ID and success. | No native poll action, validation schema or Helix transport identified. |
| Get Active Poll | Active flag and poll details: timestamps, duration/remaining time, choices, regular/reward/total vote counts. | No poll read/query action or output contract identified. |
| Terminate Active Poll | Ends an active poll without immediately hiding it. | No native termination action or transport identified. |
| Archive Active Poll | Archives an active poll; reference preview also calls this “Terminate Poll”, creating a naming ambiguity. | No native archive action or transport identified. |

### Predictions (6 pages)

| Reference operation | Contract evidence | Native disposition |
|---|---|---|
| Create Prediction | Starts a prediction; page documents success and prediction ID outputs but does not expose its input parameter schema in the archived page. | No native prediction creation action or transport identified. Input contract requires authoritative clarification. |
| Get Active Prediction | Active/unlocked state, prediction metadata and per-outcome user/point totals and colors. | No native prediction read/query action or output contract identified. |
| Lock Active Prediction | Locks the active prediction and returns a locked result plus prediction/outcome data. | No native lock action or transport identified. |
| Cancel Active Prediction | Cancels an active prediction and returns a cancelled result plus prediction/outcome data. | No native cancel action or transport identified. |
| Resolve Last Prediction | Resolves by zero-based winning outcome index; returns success and winning/all outcome details. | No native resolve action or transport identified. |
| Resolve Last Prediction by Title | Resolves by outcome title; archived page says the value supports variable interpolation. | No native resolve-by-title action or transport identified. |

## Trigger inventory

The archive contains ten event triggers:
- Poll: Created, Updated, Completed, Terminated and Archived.
- Prediction: Created, Updated, Locked, Canceled and Completed.

No poll or prediction event types, normalizers, subscription specifications or trigger catalogue entries were identified in the inspected `twitch_eventsub.py`, `action_definitions.py` or `provider_contracts.py`. The current EventSub implementation handles other provider events; this does not imply poll/prediction subscriptions or event delivery.

## Contract issues to resolve

1. **Broadcaster identity and scopes:** Use the authenticated broadcaster ID and the distinct poll/prediction management scopes required by each provider operation. Do not reuse moderation or general chat scopes.
2. **Poll choices:** Enforce 2–5 non-empty, bounded choices, unique where provider rules require, and preserve exact title/choice mapping. Clarify the archived delimiter/encoding for the Choices string rather than guessing.
3. **Poll duration and channel points:** Validate provider-supported duration and channel-points-per-vote bounds against current authoritative API documentation before coding.
4. **Poll lifecycle:** Terminate and archive are different state transitions. Preserve the reference distinction despite the preview-name collision; do not map archive to terminate.
5. **Prediction create inputs:** The supplied page lacks the actual title, outcomes, prediction-window and optional channel-points input schema. Recover that contract from authoritative provider documentation/reference source before implementation.
6. **Prediction resolution:** Validate the selected outcome against the active prediction's returned outcome IDs/indexes. Resolve-by-title must reject missing or ambiguous matches. Do not infer the winning outcome from stale cached state.
7. **Active state:** “Active” and “unlocked” are distinct prediction states. A locked prediction may still be unresolved; do not equate locked with completed.
8. **Event delivery:** Poll/prediction lifecycle events need distinct EventSub subscription types, version/condition/scope definitions, bounded payload validation, deduplication and deterministic routing. Do not infer them from generic stream/chat events.
9. **Outputs:** Define stable native output types for timestamps, duration units, choice/outcome arrays, votes, points, IDs and transition success. The reference's duration-remaining example labels milliseconds despite a seconds-like sample; verify units.
10. **Side effects:** Create, terminate, archive, lock, cancel and resolve are mutations. If the HTTP request times out after submission, record an unknown outcome and reconcile current provider state before retrying to avoid duplicate polls/predictions or conflicting transitions.
11. **Reference defects:** The resolve-by-title page contains the apparent output-name typo `prediction.winningCutcome.title`; preserve compatibility only if explicitly required, otherwise define a corrected native field and document migration.
12. **Execution integration:** The current action engine explicitly is not wired to HTTP/provider events/queues/chat output. Schemas or provider transports alone must not be reported as executable support.

## Recommended implementation sequence

1. Verify current Twitch API endpoint, scope, request/response and lifecycle contracts for polls and predictions.
2. Recover the missing prediction-create input schema and clarify poll choice encoding, duration units and archive/terminate semantics.
3. Implement read-only active poll/prediction queries with bounded response validation and stable output models.
4. Add create and lifecycle mutations with explicit state preconditions, verified acknowledgements, unknown-outcome reconciliation and no blind retry.
5. Add poll/prediction EventSub subscriptions and normalizers with replay/deduplication tests.
6. Wire each action through explicit registered executors and event triggers through the native router; publish editor support only after end-to-end acceptance.

## Sources inspected

- Historical sub-action pages under `docs/streamerbot/3.api/1.sub-actions/twitch/polls/` and `predictions/` (10 pages).
- Historical trigger pages under `docs/streamerbot/3.api/2.triggers/twitch/polls/` and `predictions/` (10 pages).
- Current `action_definitions.py`, `action_execution.py`, `provider_contracts.py` and `twitch_eventsub.py` on `develop`.

The supplied archive is a historical reference snapshot, not the current repository source. No runtime source changed and no tests were executed.
