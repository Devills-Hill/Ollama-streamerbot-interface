# Core points and rewards contract gaps

**Reference snapshot:** user-supplied `streambot.web-main.zip`, reviewed 2026-12-23.  
**Repository baseline:** `develop`, reviewed 2026-12-24.  
**Scope:** 18 Core sub-action pages in the points category.

## Reference contracts reviewed

| Area | Reference entries | Contract families |
|---|---:|---|
| Points administration | 2 | Get and reset the points definition, including configured currency/earning behavior. |
| Bulk awards | 1 | Award points across all users. |
| Groups | 4 | Award to a group; get, set and remove group multipliers. |
| Leaderboards | 1 | Retrieve a ranked points leaderboard. |
| User points | 10 | Award, check, delete, get, get multiplier, reset, set, spend, transfer and update points. |
| **Total** | **18** | |

The page-level parameters, defaults and output-variable behavior remain tied to the archived reference pages; this review records capability boundaries rather than asserting a new compatibility schema.

## Current native capability inspection

- The current `action_definitions.py` allowlist contains workflow primitives such as chat output, moderation, variables, random number, logging, groups and conditions. It contains no points/rewards sub-action types.
- The current `action_execution.py` engine describes bounded execution and does not provide a points ledger or points executor.
- The inspected `action_service.py` registers native workflow/provider capabilities but no points service.
- Repository code search for points balance, awards, leaderboard, multipliers and transfer operations returned no matching implementation.
- No native points definition store, per-user balance store, group-multiplier store, transaction ledger or leaderboard query service was identified in this inspection.

**Disposition:** no exact or partial native behavioral match identified for the 18 reviewed entries. This is a scoped inspection, not proof that no unrelated prototype or dormant file exists anywhere in the repository.

## Required domain design before implementation

Points are durable financial-like user state, not ordinary invocation variables. A future implementation needs:

1. **Ledger and atomicity:** transactionally consistent balance updates, unique operation IDs/idempotency, concurrency-safe transfers and explicit rollback behavior.
2. **Identity model:** stable provider-qualified user IDs, canonicalization rules, cross-provider collision handling and explicit group membership semantics.
3. **Balance invariants:** integer/range policy, negative-balance rules, overflow handling, precision, currency/definition version and migration strategy.
4. **Operation semantics:** distinguish award, set, update, delete, spend, reset and transfer; define whether transfer debits/credits atomically and how self-transfer behaves.
5. **Authorization:** restrict destructive/admin/bulk operations; require explicit capability grants and audit actor, target, reason and before/after state.
6. **Multiplier policy:** define precedence among user/group/global multipliers, rounding, stacking, effective dates and whether manual awards are multiplied.
7. **Bulk-operation safety:** snapshot semantics, bounded batches, rate limits, resumability and partial-failure reporting; never hold one unbounded transaction across all users.
8. **Leaderboard consistency:** deterministic tie ordering, bounded pagination/top-N, privacy/visibility rules and a clear snapshot consistency model.
9. **Persistence and recovery:** durable schema, backups, retention, integrity checks and tested restore/migration procedures.
10. **Trigger/event integration:** publish committed balance-change events only after transaction commit; prevent duplicate reward processing and event loops.

Do not implement points by storing balances in invocation-local variables or by composing non-atomic variable increments. Those approaches cannot provide reliable transfers, durable balances or concurrency safety.

## Summary

- Reference pages reviewed in this slice: **18**.
- Exact native matches: **0**.
- Partial native matches: **0** identified.
- Points/rewards remains unsupported in the native action schema and inspected service layer.
- This is a contract/source audit only. No runtime code changed and no tests were run.


## 2026-12-25 native points ledger implementation — partial, untested

Added `action_points.py`, a durable points domain store with bounded/versioned JSON state, owner-only filesystem permissions, no-follow reads, cross-process locking, atomic replacement and directory synchronization. Definitions, platform-qualified immutable user balances, user/group multiplier records, explicit group-membership snapshots, a bounded transaction ledger and idempotency keys share one persisted document.

The first Native Actions vertical slice is wired through the validated action schema, runtime executor registry and editor:
- `points.definition.create` — create a named definition with currency label and non-negative integer starting balance.
- `points.get` — retrieve a user's balance into a configurable variable (default `userPoints`).
- `points.award` — atomically credit a user's balance.
- `points.spend` — atomically debit; insufficient funds fail without changing the balance.
- `points.set` — atomically set a non-negative balance.
- `points.transfer` — debit and credit two platform-qualified immutable user IDs in one transaction; self-transfer and insufficient funds are rejected.

All mutations recheck the runtime safety interlock before touching the ledger. Amounts and balances are integer bounded values; the store refuses negative balances, overflow, oversized/corrupt documents and exhausted ledger capacity. Transfers publish both ledger entries and both balance changes in the same atomic replacement. Explicit operation IDs support idempotency for callers that supply them; current Native Actions executor calls do not yet bind a durable invocation ID, so replay-safe executor idempotency is not claimed.

Remaining points contract work: Check/Delete/Reset/Update user points; effective user/group multiplier policy and execution; group and bulk awards with bounded resumable batches; leaderboard output contract; Get/Reset Points Definition semantics; safe membership inventory integration; actor/audit reason propagation; action editor selection/inventory; API authorization and migration/backup policy. No tests, compilation, build, browser or runtime checks were run by owner direction. This is partial native functionality, not parity acceptance.


**2026-12-25 user-operation expansion — implemented, untested:** added `points.check`, `points.update`, `points.reset` and `points.delete` to the validated schema, runtime and editor. Check compares the balance against a required amount and supports configurable break-on-failure. Update applies a signed integer delta while preserving the non-negative balance invariant. Reset/Delete atomically set the balance to zero and append a ledger entry. The Core parity matrix now records native analogues for fifteen of the eighteen points pages: all ten user operations, all three group-multiplier operations, the leaderboard and Get Points Definition. The two remaining reference operations are bulk award and group award; definition creation is an additional native extension.. Exact upstream outputs and semantics remain unverified.


**2026-12-25 multiplier/leaderboard/definition-read expansion — implemented, untested:** added `points.definition.get`, `points.user_multiplier.get`, `points.group_multiplier.get`, `points.group_multiplier.set`, `points.group_multiplier.remove` and `points.leaderboard` through schema validation, runtime executors and editor controls. The leaderboard is bounded to 100 entries per page and sorts by descending balance with stable platform/user-ID tie ordering. Group multiplier writes recheck the runtime safety interlock. Multiplier records are stored, but applying user/group multipliers to awards remains deliberately unimplemented until precedence, stacking and rounding semantics are established. The two audited reference pages without a native action analogue are Award Points to All and Award Points to Group; group membership source/inventory and bounded resumable bulk-award policy remain prerequisites.


**2026-12-25 Reset Points Definition — native analogue implemented, untested:** added `points.definition.reset` across schema, executor, editor and palette. The operation requires explicit editor confirmation and rechecks the final runtime safety interlock. It atomically resets the definition's starting balance and every materialized user balance to zero, retains historical ledger entries, records one negative-delta audit entry per affected user, and fails before publication if ledger capacity is insufficient. The executor reports `pointsResetUsers`. This is a conservative native contract; exact upstream treatment of multiplier records and users with no materialized balance remains unverified. Points matrix now has 16/18 native analogues; Award Points to All and Award Points to Group remain open.


**2026-12-25 Award Points to Group — native analogue implemented, untested:** added `points.award_group` through schema validation, runtime executor, editor group selector and palette. The executor reads the application-owned MembershipGroupStore (never caller-supplied member lists), requires every member to belong to the exact verified provider/platform/account of the current invocation, and rejects empty, mixed-account or over-1000-member groups. `PointsStore.award_many` preflights all recipient balances and ledger capacity then publishes all balance and audit changes in one atomic replacement; any overflow/capacity failure awards nobody. The operation reports the number of recipients. Applying multipliers is intentionally not exposed until Core precedence/rounding semantics are verified. Points native analogues are now 17/18; Award Points to All remains open because the runtime has no authoritative all-user/active-user inventory contract.


## 2026-12-25 ledger-chain integrity hardening — implemented, untested

`PointsStore._validate()` now checks per-user append-only balance transitions, canonical materialized balance keys, inferred opening-balance bounds, and agreement between every materialized balance and its latest ledger entry. Orphaned balances, missing ledger chains and contradictory historical deltas fail closed before the store is exposed. Definition reset entries continue existing balance chains and are retained as audit history. This does not replace backup/restore or migration acceptance. No tests, compilation, build, browser or runtime checks were run by owner direction.
