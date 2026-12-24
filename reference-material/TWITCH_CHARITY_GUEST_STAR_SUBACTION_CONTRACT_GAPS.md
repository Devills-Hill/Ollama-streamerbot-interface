# Twitch charity and Guest Star sub-action contract gaps

**Audit date:** 2026-12-24  
**Branch:** `develop`  
**Scope:** Historical reference contracts compared with the current native Twitch source in this repository. The supplied archive is a historical reference snapshot, not current application source.

## Executive summary

The historical reference contains one charity lookup operation and twelve Guest Star operations. The inspected native source has no corresponding charity or Guest Star action definitions, executor registrations, Helix/Guest Star transport, EventSub normalizers or subscription specifications. The existing provider capability catalogue does not advertise either family.

This is a documentation/source audit only. No runtime source was changed, no API behavior was exercised, and no tests were run. No native parity or live-provider acceptance is claimed.

## Reference operations

### Charity — one operation

| Reference operation | Inputs | Documented outputs | Native disposition |
|---|---|---|---|
| Get Latest Charity Campaign | No configurable input documented | Campaign ID; charity name, description, logo URL and website URL; current amount and target amount in cents | No native action, campaign lookup transport or typed output mapping identified |

The documented monetary values are in **cents**. A future implementation must preserve integer minor-unit semantics and must not silently convert them to a floating-point currency amount. The reference does not specify empty-campaign behavior, campaign lifecycle, currency metadata, cache freshness or failure/output-variable behavior.

### Guest Star — twelve operations

| Reference operation | Inputs | Native disposition |
|---|---|---|
| Assign Guest Star Slot | User login; slot (typically 1–6) | No native action or Guest Star transport identified |
| Create Guest Star Session | None documented | No native action or transport identified |
| Delete Guest Star Invite | User login | No native action or transport identified |
| Delete Guest Star Slot | User login; slot (typically 1–6) | No native action or transport identified |
| End Guest Star Session | None documented | No native action or transport identified |
| Get Channel Guest Star Settings | None documented; reference outputs are WIP | No native query or typed settings model identified |
| Get Guest Star Invites | None documented; reference outputs are WIP | No native query or typed invite model identified |
| Get Guest Star Session | None documented; reference outputs are WIP | No native query or typed session model identified |
| Send Guest Star Invite | User login | No native action or transport identified |
| Update Channel Guest Star Settings | Moderator-send-live boolean; slot count; browser-source-audio boolean; group layout; regenerate-browser-sources boolean | No native mutation or settings model identified |
| Update Guest Star Slot Settings | Required slot; optional audio/video/live booleans and volume number | No native mutation or slot model identified |
| Update Guest Star Slot | Source slot; destination slot | No native slot-move action or transport identified |

The reference documents slot numbers as typically 1–6 for several operations, but does not establish that this is a universal hard limit or that the configured channel slot count always equals six. The group-layout list includes a documented spelling irregularity (`VERICAL_LAYOUT`); compatibility mapping must be checked against the provider's canonical enum rather than copying the typo into a new native contract.

The three Guest Star read operations have incomplete/WIP output contracts in the reference itself. They cannot be treated as fully specified compatibility targets until their response fields and variable names are established.

## Current native-source comparison

Inspected current `develop` source:

- `action_definitions.py`: no charity or Guest Star action types in the native action catalogue.
- `action_service.py`: no charity or Guest Star executor registration.
- `twitch_provider_adapter.py`: capability reporting covers chat, stream lifecycle, follows, raids, subscriptions, reward redemptions and moderation; no charity or Guest Star capability is advertised.
- `twitch_eventsub.py`: no charity-campaign or Guest Star event normalizer/subscription implementation was identified.
- `twitch_helix.py`: bounded user identity lookup only; no charity or Guest Star API client.
- `twitch_user_oauth.py`: existing OAuth grant lifecycle is present, but this audit did not establish the additional authorization required by any charity or Guest Star endpoint.

The presence of generic HTTP/OAuth infrastructure is not evidence that these domain operations are implemented. Likewise, a user identity lookup does not implement a Guest Star invitation or slot mutation.

## Contract and safety requirements before implementation

1. **Verify current provider contracts first.** Confirm current endpoint paths, API versions, supported operations, required scopes, broadcaster/moderator role requirements, request/response schemas and deprecation status from official Twitch documentation. Do not infer scopes or endpoint support from historical C# method names.
2. **Separate read and mutation capabilities.** Charity campaign lookup is read-only. Guest Star session creation/termination, invites, slot assignment/deletion/movement and settings updates are side effects and need explicit authorization and audit treatment.
3. **Use explicit broadcaster identity.** Resolve the connected broadcaster/account context before any channel-scoped operation. Never infer the target channel from an arbitrary user login.
4. **Validate bounded inputs.** Enforce provider-confirmed slot bounds, unique slot/user constraints, finite volume ranges, supported layout enums and bounded login strings. Reject unknown fields and boolean/integer coercion.
5. **Represent provider outcomes honestly.** A timeout after a Guest Star mutation may mean the provider applied the change. Return an explicit unknown outcome and reconcile by reading current session/invite/slot state before retrying; do not blindly repeat side effects.
6. **Preserve typed outputs.** Charity amounts remain integer minor units. Guest Star settings, invites, sessions and slots need typed versioned models; the three WIP reference reads must not be presented as complete until output schemas are verified.
7. **Make capability state truthful.** Advertise each operation only when the account grant, role, provider support and runtime executor are all available. Missing scopes, unsupported endpoints and stale session state must be visible as unavailable/degraded, not silently simulated.
8. **Test deterministic boundaries.** Add request-shape, scope/identity, validation, bounded-response, timeout/unknown-outcome, reconciliation and executor-registration tests. Then run controlled account acceptance for reads and mutations separately.

## Recommended implementation order

1. Verify official charity and Guest Star endpoint/scope contracts and resolve the incomplete Guest Star read outputs.
2. Implement charity campaign read as the smallest read-only vertical slice, including integer-cent output semantics and unavailable/no-campaign behavior.
3. Implement Guest Star read models and state reconciliation before mutation operations.
4. Add individually permission-gated Guest Star mutations with explicit unknown outcomes and audit records.
5. Add capability reporting, editor configuration, offline fixtures and controlled live acceptance.

## Evidence limitations

The comparison used the historical supplied reference archive and source files on `develop`. It did not validate the provider's current public API documentation, make network calls to Twitch, inspect a live account, execute tests, or establish browser behavior. These operations remain unsupported for native parity claims until the above gates pass.
