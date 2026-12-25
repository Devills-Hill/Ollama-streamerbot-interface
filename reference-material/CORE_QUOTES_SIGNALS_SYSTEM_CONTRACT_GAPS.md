# Core quotes, signals, audio, system, timer, trigger and user-group contract gaps

**Review date:** 2026-12-24  
**Scope:** 17 Core sub-action reference pages in the historical documentation archive, compared with the current `develop` native action definitions, execution service, timer scheduler, trigger router and trigger catalogue.  
**Disposition:** Documentation/source audit only. No behavioral parity is claimed.

## Reference contracts reviewed

### Quotes (4)
- Add Quote
- Delete Quote
- Get Quote Count
- Get Quote

Native `QuoteStore` now provides durable JSON persistence, monotonic numeric IDs that are not compacted after deletion, bounded quote text/metadata and count independent of the highest ID. Mutations use a cross-process lock file and atomically replace/fsync the store; reads reject symlinks, non-regular files, oversized/corrupt documents and unsafe permissions. `quote.add` captures caller identity/platform/category from execution arguments and writes the documented output variables; `quote.delete` preserves stable IDs and returns success/error outputs; `quote.get` supports random/specific ID; `quote.count` reports current count. The editor exposes all four actions.

Remaining contract work: map exact provider-specific caller metadata fields, reproduce operating-system short-date formatting, and complete the upstream-specific operator authorization/confirmation workflow. A no-quotes or missing-ID lookup now clears all documented quote output variables and sets `hasResult=false`, so values from an earlier lookup cannot leak into the current result. The native delete action now requires an explicit `DELETE QUOTE` definition confirmation and a final runtime safety interlock; this is a native safety gate, not a claim of exact upstream authorization semantics. The reference Quote Added trigger is implemented as a local `quote.added` event emitted after durable quote creation. It carries quote metadata into the normal Native Actions router, supports platform/account/author filters, and suppresses recursive re-emission when a Quote Added action itself adds a quote. Queue admission failure does not roll back the already-persisted quote. This is a native analogue; exact upstream trigger variable/date formatting and operator acceptance remain open.
The reference Quote Shown trigger is implemented as a local `quote.shown` event emitted after a successful native `quote.get`. It carries the retrieved quote metadata through the normal action router and exposes the documented quote, quoteId, quoteUser, quoteGame and quoteTime execution arguments (plus the native metadata fields). It supports platform/account/author filters and suppresses recursive re-emission when a Quote Shown action itself retrieves a quote. Trigger admission failure does not invalidate the successful retrieval. Exact upstream display-path coupling and event-time acceptance remain open.

### Local signals (2)
- Send Local Signal
- Wait for Local Signal

Native `signal.send` and `signal.wait` now share `LocalSignalBroker`. Names and argument objects are bounded; Send can include the full invocation argument frame plus explicit additional arguments. Queued messages are FIFO, capped globally and per signal, expire after 30 seconds, and are cleared on service shutdown. Disabling Queue Signal performs a best-effort rendezvous only when a waiter is already registered. Wait uses a millisecond timeout capped at 30 seconds, is cancellation-aware, and writes received argument keys to execution-local variables with configurable overwrite protection. Delivery writes `signalTimeout=false`, `hasResult=true` and `signalName`; timeout writes only `signalTimeout=true` and aborts the action. The editor exposes both operations. This is process-local (not durable across restart); exact upstream explicit argument-list serialization remains open.

Remaining design/acceptance: verify concurrent waiters and sender ordering, decide whether Core's argument stack must also receive payload values, and confirm timeout/cancel result semantics against the source reference. Signal delivery remains distinct from action queue submission and provider event deduplication.

### Audio (4)
- Play Sound
- Play Sound From Folder
- Stop Sound Playback
- Stop All Sound Playback

The reference describes audio-device selection, supported media formats, volume, optional wait-for-completion, random folder selection (optionally recursive), named playback instances and targeted/global stop operations. No native audio backend, device enumeration, playback lifecycle or sound action was identified in the inspected action definition/execution registry.

A future implementation needs a provider-neutral playback interface, explicit supported codecs, path confinement for folder/file selection, symlink and traversal handling, bounded directory enumeration, deterministic/random selection policy, device-loss handling, cancellation-safe completion waits, playback-name collision semantics and guaranteed resource release. Stop operations need clear ownership and matching rules.

### System operations (3)
- Keyboard Press
- Run a Program
- Toast Notification

No native keyboard injection, process-launch action or desktop notification action was identified. These are host-level capabilities, not ordinary provider actions.

Do not implement them as unrestricted subprocess, shell, keyboard-injection or arbitrary-path shortcuts. Any future process execution requires explicit operator opt-in, executable allowlists, argument-vector execution without shell interpolation, working-directory and environment restrictions, bounded runtime/output, process-tree termination, audit and platform capability checks. Keyboard input requires a separately permissioned desktop-agent boundary and clear foreground/global scope. Toast notifications require a supported host notification adapter and bounded content/icon handling.

### Timer state (1)
- Set Timer State

The native runtime does implement `timer.interval` trigger scheduling, but that is not equivalent to mutating an independently managed timer's Enabled/Disabled/Toggle state. `NativeActionTimerScheduler` reads enabled action/trigger definitions, schedules interval triggers with jitter, skips missed ticks and stops with the runtime. No timer registry or timer-state mutation sub-action was identified. This is a related scheduling capability only, not a parity match.

A future timer-control design must identify timers independently of action triggers, define atomic state changes and toggle concurrency, specify persistence/restart behavior, and ensure state mutation cannot bypass runtime safety interlocks.

### Trigger operations (2)
- Trigger Custom Event
- Set Trigger State

The native trigger catalogue/router supports a finite set of normalized provider event types, manual invocation and interval scheduling. It does not expose a generic custom-code event bus or an action sub-action that mutates an individual trigger's enabled state. Trigger definitions are validated as part of action definitions; editing those definitions through the control plane is not equivalent to an execution-time trigger-state operation.

A future custom-event contract must define event-name namespace, payload schema, dispatch ordering, deduplication, authorization and recursion limits. Trigger-state mutation requires authenticated control-plane authorization, audit, concurrency-safe definition updates and clear semantics for already queued/running invocations.

### User groups (1)
- Clear Users From Group

The reference page is marked work-in-progress and provides no parameter/output contract beyond its title. The inspected native action schema and service registry expose no user-group store or group-membership operations. Because the source page is incomplete, no more detailed behavioral inference is justified.

Any future user-group feature requires provider-qualified user identity, group lifecycle and membership semantics, durable storage, bounded bulk deletion, authorization, audit and atomicity rules.

## Summary and compatibility disposition

- **17** reference pages reviewed in this slice.
- Native analogues now exist for all four quote sub-actions and both local-signal sub-actions; exact upstream acceptance remains open.
- Native interval triggers are a related capability, but do not implement Set Timer State.
- Native event triggers/manual invocation do not implement custom-event dispatch or trigger-state mutation.
- No native audio backend, host keyboard/process/notification adapter or user-group service was identified.
- The Clear Users From Group reference is explicitly incomplete; its contract remains unknown.
- These findings are scoped to the inspected current source boundaries and historical reference archive. They do not prove the absence of every possible indirect or external integration.

## Safety and implementation order

Do not add host-level process/keyboard/audio capabilities merely to improve a parity count. Establish product scope, operator consent, capability boundaries and platform-specific acceptance first. If quote or user-group persistence is later selected, design durable transactional storage before exposing actions. Signals and timer controls need explicit concurrency and cancellation semantics. Every future implementation requires schema validation, deterministic tests, permission tests and controlled runtime acceptance before being marked supported.

## Evidence inspected

- Historical reference pages under `docs/streamerbot/3.api/1.sub-actions/core/{quotes,signals,sounds,system,timers,triggers,users}/` in the supplied archive.
- Current `action_definitions.py`, `action_execution.py`, `action_service.py`, `action_queue.py`, `action_timer_scheduler.py`, `action_trigger_router.py` and `trigger_catalogue.py` on `develop`.
- Current native trigger catalogue includes chat, follow, subscription, raid, reward redemption, stream lifecycle, timer interval and manual trigger types; this does not imply parity with the two reference trigger-management sub-actions.

No runtime source changed and no tests were executed.


### Comment annotation color — native editor extension

The native `comment` action accepts an optional six-digit `#RRGGBB` color. The editor uses it as a left-edge annotation accent and stores it with the editor-only comment; it never affects execution, logs, chat output or execution history. Invalid color values fail schema validation. This is a native presentation extension, not evidence of Streamer.bot Color serialization or visual parity; imported Color mapping remains unverified.
