# Twitch advertising sub-action contract gaps

**Review date:** 2026-12-24  
**Scope:** All four Twitch advertising sub-action reference pages in the supplied historical archive, compared with current native action definitions, execution-engine boundary, Helix helper and EventSub implementation on `develop`.  
**Disposition:** No advertising action is marked end-to-end supported.

## Reference inventory

| Reference operation | Inputs | Outputs / behavior | Native disposition |
|---|---|---|---|
| Get Ad Schedule | None | `prerollFree` boolean, `prerollFreeSeconds` number, `snoozeCount` number. | No ad-schedule read action or native ad API client identified. |
| Get Pre-roll Free Time | None | `prerollFree` boolean, `prerollFreeSeconds` number. | No pre-roll-free-time query or output contract identified. |
| Run Commercial | Required duration: 30, 60, 90, 120, 150 or 180 seconds. | Starts an ad break. | No commercial action, ad-break transport or duration schema identified. |
| Snooze Ad | None | `snooze.success` boolean. | No snooze action or ad-snooze transport identified. |

## Current native evidence

- `action_definitions.py` contains no advertising action types or commercial duration validation.
- `action_execution.py` is a sequential allowlisted engine and explicitly is not wired to HTTP/provider events/queues/chat output.
- `twitch_helix.py` provides viewer identity resolution, not advertising schedule, commercial or snooze operations.
- `twitch_eventsub.py` contains no native ad schedule, ad break or snooze event/action implementation in the inspected source.
- No `twitch_ads.py` or `twitch_advertisements.py` module exists at the inspected repository paths.

## Contract and safety requirements

1. **Authorization:** Commercial execution and snooze are broadcaster-level side effects. Require the exact Twitch advertising scope and an authenticated broadcaster identity; do not reuse moderation scopes.
2. **Commercial duration:** Accept only the six documented duration values. Reject booleans, strings, unsupported integers and out-of-range values before token acquisition/network activity.
3. **Commercial outcome:** Validate the returned broadcaster identity, ad duration, next-ad timing and response shape. A timeout after submission is an unknown outcome, not proof the ad did not run; automatic retries can create duplicate ad breaks.
4. **Schedule outputs:** Define units, nullability and freshness for pre-roll-free seconds and snooze count. Do not silently coerce absent or malformed provider fields to zero/false.
5. **Pre-roll-free time:** Distinguish current pre-roll suppression state from a future ad schedule or time until next ad. Preserve provider semantics and timestamp/time-zone meaning.
6. **Snooze:** Validate that a snooze is available and verify the provider acknowledgement. A repeated request after an ambiguous timeout must not be blindly retried.
7. **Output variables:** Preserve the reference variable names and types only if compatibility is a product goal; otherwise define stable native outputs and document migration.
8. **All operations:** Use bounded response reads/timeouts, close responses, sanitize errors, audit operator intent and test permission failure, offline state, malformed responses, interrupted bodies and ambiguous outcomes.

## Recommended sequence

1. Confirm current Twitch Helix advertising endpoints, exact OAuth scopes and response contracts against authoritative provider documentation before implementation.
2. Add read-only schedule and pre-roll queries with strict response validation and explicit freshness semantics.
3. Add commercial and snooze mutations as separate capabilities with explicit operator confirmation, side-effect-aware unknown outcomes and no blind retry.
4. Register native executors only after target identity, provider transport, output mapping and cancellation behavior are tested end to end.
5. Keep the editor capability catalogue honest: reference-page presence or an action schema is not proof of working provider execution.

## Sources inspected

- Historical pages:
  - `docs/streamerbot/3.api/1.sub-actions/twitch/ads/get-ad-schedule.md`
  - `get-pre-roll-free-time.md`
  - `run-commercial.md`
  - `snooze-ad.md`
- Current `action_definitions.py`, `action_execution.py`, `twitch_helix.py` and `twitch_eventsub.py` on `develop`.

No runtime source changed and no tests were executed.
