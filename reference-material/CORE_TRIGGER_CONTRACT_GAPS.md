**2026-12-26 generated backup manifest size bound — implemented, untested:** backup creation now enforces the restore validator's manifest byte cap before writing the manifest into an archive, preventing publication of archives whose own manifest exceeds the application's inspection limit. Operational backup integrity only; no Core trigger contract changed. Source-level only; acceptance unverified.

**2026-12-26 backup source/restore path-contract alignment — implemented, untested:** backup inventory now rejects selected regular-file paths outside the canonical, bounded path contract accepted by restore, preventing creation of archives that the same application cannot later restore. This is operational backup integrity only; no Core trigger contract changed. Source-level only; acceptance unverified.

**2026-12-26 scheduled-backup exact read-length enforcement — implemented, untested:** schedule metadata reads now verify that the exact number of bytes returned matches the pinned file's original size, rejecting short reads before JSON parsing. This is operational persistence hardening only; no Core trigger contract changed. Source-level only; acceptance unverified.

**2026-12-26 scheduled-backup schedule read pinning — implemented, untested:** backup scheduler metadata reads now open the schedule relative to a pinned no-follow application-data directory descriptor, enforce bounded regular-file reads, reject hard links, and verify descriptor/name/parent identity and metadata before accepting parsed JSON. This is operational persistence hardening only; no Core trigger contract changed. It complements descriptor-relative schedule publication. Source-level only; acceptance unverified.

**2026-12-26 scheduled-backup schedule publication hardening — implemented, untested:** backup scheduler metadata writes now pin the application-data directory and perform temporary creation, replacement, cleanup and durability sync relative to that descriptor, with no-follow and directory-identity checks. This is operational persistence hardening only; no Core trigger contract changed. Schedule reads still use pathname-based open and remain follow-up work. Source-level only; acceptance unverified.

**Backup restore path bounds (2026-12-26):** archive member and manifest paths are validated against canonical relative syntax and bounded to 128 components, 4096 UTF-8 bytes total and 255 UTF-8 bytes per component. Unsafe, non-canonical or invalidly encoded paths are rejected before extraction, keeping restore traversal within cleanup limits. Operational backup integrity only; no Core trigger contract change. Source-level only; acceptance unverified.

**Backup source traversal bounds (2026-12-26):** source inventory is now limited to depth 128 and 100,000 total encountered directory entries, counting ignored symlinks and special files as well as archived regular files. This bounds backup enumeration work. Operational backup integrity only; no Core trigger contract change. Source-level only; acceptance unverified.

**Backup enumeration-to-open identity binding (2026-12-26):** source inventory now carries device/inode identity into archive creation; the opened descriptor must match the no-follow enumerated identity before content is read. This detects path substitutions between inventory and open, alongside the existing source-read stability check. It does not provide an atomic tree snapshot. Operational backup integrity only; no Core trigger contract change. Source-level only; acceptance unverified.

**Backup source enumeration hardening (2026-12-26):** source inventory now traverses with `os.fwalk(..., follow_symlinks=False)` and performs no-follow metadata reads relative to pinned directory descriptors, excluding the backup tree by relative path and failing closed on observed disappearance or enumeration errors. Later source opens remain separately guarded. Operational backup integrity only; no Core trigger contract change. Source-level only; acceptance unverified.

**Backup source-read stability verification (2026-12-26):** archive creation now verifies exact source bytes read and checks opened-file descriptor identity/type/size/mtime/ctime before and after copying. Observed in-place changes abort backup publication; this is detection, not a filesystem-wide atomic snapshot. Operational backup integrity only; no Core trigger contract change. Source-level only; acceptance unverified.

**Backup manifest path-conflict validation (2026-12-26):** validation rejects regular-file manifest paths that are also ancestors of other file entries, preventing structurally impossible archive trees from reaching extraction. Operational backup validation only; no Core trigger contract change. Source-level only; acceptance unverified.

**Backup archive root-entry rejection (2026-12-26):** archive member and manifest paths must contain at least one relative POSIX component; `.` cannot identify the staging root as a regular-file destination. Operational backup validation only; no Core trigger contract change. Source-level only; acceptance unverified.

**Backup archive path canonicalization (2026-12-26):** archive member names and manifest paths must use canonical POSIX relative spelling; non-canonical aliases are rejected before restore staging. This is operational backup validation hardening only and does not change any Core trigger contract. Source-level only; acceptance unverified.

**Restore finalization status clarification (2026-12-26):** errors raised by final staging cleanup or descriptor closure now retain explicit committed-versus-not-completed restore status. This is operational recovery messaging only; no Core trigger contract changed. Source-level only, acceptance unverified.

**Restore recovery handling update (2026-12-26):** final staging cleanup now preserves the staging directory and surfaces an explicit recovery warning when cleanup or transaction-descriptor closure cannot be confirmed; it no longer lets an identity/bounded-cleanup `RuntimeError` escape without restore-cleanup context. This is source-level hardening only and remains untested.

**Backup/restore committed-cleanup error classification (2026-12-26):** after the restore commit point, both filesystem errors and identity/bounded-cleanup runtime failures are now reported as committed with cleanup/durability unconfirmed, preserving the underlying cause. This is operational recovery reporting, not a Core trigger contract change; source-level only and acceptance remains unverified.

**Backup/restore archive-entry identity (2026-12-26):** after opening the archive relative to the pinned backup-directory descriptor, restore compares a no-follow stat of the selected entry with the opened descriptor's regular-file type and device/inode. A detected substitution during acquisition aborts before restore setup. The open descriptor remains pinned for subsequent validation/extraction. Operational hardening only; no Core trigger contract change, acceptance remains unverified.

**Backup/restore source-directory pinning (2026-12-26):** restore now opens the backup directory as a no-follow directory descriptor, verifies its identity against the configured pathname, then opens the selected archive relative to that descriptor. This avoids pathname traversal through a substituted backup-directory symlink and rejects a symlink archive entry. The archive descriptor remains pinned for validation/extraction. Operational backup hardening only; no Core trigger contract change, acceptance remains unverified.

**Backup/restore archive mutation detection (2026-12-26):** restore now records the pinned archive descriptor's device/inode/size/mtime/ctime and checks it after validation and after extraction, before moving current application data. Observed concurrent archive changes fail closed, complementing per-member staged-byte SHA-256 verification. Metadata checks are detection rather than an immutable snapshot and cannot eliminate all concurrent-writer races. This is operational restore hardening, not a Core trigger contract change; acceptance remains unverified.

**Backup/restore extraction digest revalidation (2026-12-26):** restore now hashes the exact bytes copied for each staged archive member and compares the SHA-256 digest with the already-validated manifest, alongside exact size enforcement. This detects archive member content changes between the initial validation pass and extraction, despite retaining the same pinned archive descriptor. A mismatch aborts with guarded cleanup. This is operational restore integrity hardening, not a Core trigger contract change; archive metadata mutation and the final staging-name-to-move race remain outside this check. Source-level only; acceptance remains unverified.

**Backup/restore extracted-file verification (2026-12-26):** restore now enforces each validated manifest size during extraction and checks descriptor identity/type/size plus no-follow pathname identity before accepting the staged file. Short, oversized or substituted files abort and use guarded cleanup. A later name-based move still has a narrow race; source-level only and acceptance remains unverified.

**Backup/restore staging-parent identity (2026-12-26):** archive extraction now binds each nested staging directory descriptor to a no-follow parent-entry stat using device/inode comparison after open. A changed or non-directory component aborts extraction before files are created beneath that descriptor. Source-level only; acceptance remains unverified.

**Backup/restore staged-file cleanup identity (2026-12-26):** extraction captures each staged file identity from its open descriptor and verifies the name still identifies the same regular file before failure cleanup unlinks it. A detected replacement is not removed; the failure is surfaced for recovery. The final stat-to-unlink interval remains a name-based race. Source-level only; acceptance remains unverified.

**Backup/restore cleanup entry identity (2026-12-26):** both recursive transaction cleanup and failed-install cleanup now re-stat non-directory entries through the pinned parent descriptor immediately before unlink and compare device, inode and file type. Detected substitution halts cleanup; a narrow stat-to-unlink race remains because filesystem unlink is name-based. Source-level only; acceptance remains unverified.

**Backup/restore configured-path identity (2026-12-26):** restore now checks that its pinned application-data directory still matches the configured pathname after the pre-restore checkpoint, before moving existing entries, and before declaring commit. This prevents a detected directory replacement from producing a false successful restore against a detached directory. The checkpoint writer still uses the configured pathname, so a narrow check-to-use race remains; acceptance is unverified while tests/builds are deferred.

**Backup/restore cleanup hardening (2026-12-26):** recursive restore transaction and failed-install cleanup now re-stat each child directory through its pinned parent immediately before `rmdir` and require its device/inode to match the opened descriptor. Directory substitution therefore halts cleanup rather than deleting the replacement. Source-level only; acceptance remains unverified.

**Backup/restore filesystem safety update (2026-12-26):** `restore_backup()` now pins the application-data directory before transaction setup and creates stage/rollback directories relative to that descriptor. Each is immediately opened no-follow; setup cleanup removes only identity-matching pinned directories. The former path-based `shutil.rmtree()` setup cleanup is removed. If a new directory cannot be pinned, it is left untouched for safety. This is source-level implementation only; acceptance remains unverified because tests/builds are deferred.

**2026-12-26 watcher scan resource-bound correction — implemented, untested:** recursive scans now apply `MAX_ENTRIES` to all directory entries visited, including filtered-out names and symlinks, rather than only matched regular files. This closes a resource-bound bypass where an arbitrarily large directory could consume scan time without growing the result map. Exceeding the limit fails the scan closed; no event matching or filesystem scope changed. Code commit: `3c6d8499d29924c1e4ea607531700828561ba444`. Tests/builds remain deferred.

**2026-12-26 file-watcher lifecycle validation correction — implemented, untested:** timeout finiteness checks now apply only to float values; arbitrary-precision non-negative integers are finite and are clamped to the existing maximum instead of potentially raising `OverflowError` during float conversion. Invalid booleans, non-numeric values, non-finite floats and negative values remain rejected. This is scheduler API input handling, not a Core event-contract change. Code commit: `5f7d7480ebd863fea2cb6bdd9697f151473d1b5b`. Tests/builds remain deferred.

**2026-12-26 file-watcher lifecycle hardening — implemented, untested:** the native watcher scheduler now validates its stop timeout as a finite, non-negative numeric value and rejects booleans and non-numeric values before thread join. The existing bounded timeout behavior is preserved; no Core event contract or shutdown sequencing was changed. Code commit: fea36e731df0087f7c78774db7943f498f2d10dd. Tests/builds remain deferred.

**2026-12-26 watcher scan descriptor inheritance hardening — implemented, untested:** descriptor-relative opens used while resolving sandbox paths and recursively scanning child directories now request close-on-exec. This limits unintended descriptor inheritance by subprocesses without changing Core watcher event semantics or filesystem scope. Code commit: 0151d36e79324c282d8883293d6eaa93f8db0909. Tests/builds remain deferred.

**2026-12-26 watcher registry durability reporting — implemented, untested:** atomic registry replacement followed by a failed directory open/`fsync` is now reported as an ambiguous outcome rather than normal success. The replacement may already be visible, so callers are instructed to reload before retrying; no rollback or false durability guarantee is claimed. Code commit: 2f447464305c1d185a51b848e8f59ab02f848616.

**2026-12-26 watcher registry revision-boundary completion — implemented, untested:** all three registry mutation paths (save, legacy import, delete) now share bounded expected-revision validation and overflow-safe revision increments. Follow-up commit: 4526dd36d28132a3ffd23aed1e33737a11482e2d.

**2026-12-26 watcher registry integrity follow-up — implemented, untested:** persistent registry parsing rejects duplicate JSON keys and non-standard numeric constants; schema version and revisions are exact bounded integers, and revision overflow is rejected before mutation. Legacy import IDs are collision-checked against existing registry entries. This hardens registry state integrity without changing the Core file-watcher trigger contract or claiming durable event delivery. Code commit: 78240987620b9f161707390e021ae7f091402fdc.

**2026-12-26 watcher special-file open hardening — implemented, untested:** checkpoint/outbox reads and process-lock opens now use nonblocking open flags before regular-file validation, so a substituted FIFO/device cannot hang startup before the inode-type check. The existing pinned directory descriptor, no-follow, bounded read, owner/mode/link and identity checks remain. Code commit: ab3b71f0ef4b41c91c33f49bcffb4d06e44ad12c. Tests/builds remain deferred.

**2026-12-26 watcher filesystem capability gate — implemented, untested:** the pinned state-directory capability check now requires descriptor-relative `os.unlink` as well as open/stat/rename support. This matches the actual temp-file cleanup operations and ensures unsupported platforms fail closed before checkpoint/outbox state mutation. No unsafe pathname cleanup fallback was added. Code commit: dfc8fb7030131f481431fecd42c238a6b68c0967. Tests/builds remain deferred.

**2026-12-26 watcher persistence integrity follow-up — implemented, untested:** state checkpoint/outbox reads and cross-process lock acquisition now use basenames relative to a pinned, validated state-directory descriptor. Reads remain bounded and reject changed file identity/metadata, replacement, non-regular files, multiple links, wrong ownership or permissive modes. Lock inode verification uses the same pinned directory. Together with descriptor-relative temp creation/replacement, all watcher checkpoint/outbox/lock filesystem operations now avoid path-based parent resolution after the directory is pinned. Tests/builds remain deferred.

**2026-12-26 watcher persistence integrity follow-up — implemented, untested:** checkpoint/outbox save paths now create private temporary files directly relative to a pinned state-directory descriptor (`O_EXCL` + `O_NOFOLLOW`), write all bytes with partial-write handling, fsync and validate the file, then replace the target and clean up using that same descriptor. This eliminates the previous path-based `mkstemp` creation and pathname cleanup race. No delivery semantics, replay policy or host filesystem scope changed. Tests/builds remain deferred.

**2026-12-26 watcher contract hardening:** following the stable bounded file read, the scheduler re-resolves the sandbox-relative path and requires it to still identify the same regular file version before projecting changed-file content variables. This prevents an open descriptor to a renamed/unlinked inode from being reported as the current path's contents. A narrow race after final revalidation remains; this is not a transactional snapshot or lossless watcher.

**2026-12-26 watcher contract hardening:** changed-file `fileSize`, `empty`, `lineCount`, `lineN` and `lineEscapedN` variables are now projected only if the opened file still matches the scan's device/inode/size/mtime identity and remains unchanged through a bounded exact-length read. Concurrent mutation or replacement suppresses content variables; files above 1 MB remain metadata-only. This avoids mixing bytes from a newer file version with an older detected event. This remains polling-based and untested; no guarantee of observing transient changes.

# Core trigger catalogue contract gaps

**Review date:** 2026-12-24  
**Scope:** All 37 Core trigger reference pages in the supplied historical archive, compared with current `develop` trigger catalogue, normalized event router, timer scheduler and runtime event handling.  
**Disposition:** This is a page-inventory and source-boundary audit, not a claim that every reference trigger was individually runtime-tested.

## Inventory reviewed

The 37 Core pages fall into these groups:

| Reference category | Pages | Current native disposition |
|---|---:|---|
| Commands | 2 | Partial adjacent capability: native chat command trigger matches message text; command cooldown and Streamer.bot Command.Triggered observation are not the same trigger contracts. |
| File/folder watcher | 4 | Supported within the native sandbox: four watcher trigger types, persistent registry and `Any` selector, dashboard CRUD/import/repair, dependent-trigger impact confirmation, bounded polling, symlink rejection, baseline suppression, queue-admission retry and bounded delivery evidence/reconciliation. Paths remain sandbox-relative beneath `data/action-files`; no arbitrary host filesystem paths are exposed. Polling can miss transient create/delete cycles, and outbox recovery never auto-replays unknown outcomes. |
| File tail | 1 | Supported: `file.tail` trigger and bounded runtime scheduler are present; existing contents are not replayed on enable. |
| Global variables | 4 | Partial: native global/user-global create/update writes emit `global.variable.changed` with old/new values and scope filters; single-value deletion is now supported for persistent and ephemeral global/user-global scopes through `global.delete`, with a `global.variable.changed` deletion event; external-store change observation remains outstanding. Ephemeral clear operations emit per-variable deletion events and report partial queue admission, but large-clear delivery is not atomic. Clear fan-out now reports partial admission/cancellation explicitly, but store deletion and multi-event queue admission are not atomic and still need a durable retry/outbox or atomic batch design. |
| Groups | 5 | Partial: provider-qualified user membership groups are implemented as a domain service; reference group lifecycle triggers/events are not established. |
| Inputs | 2 | No host keyboard/mouse event capture source or trigger types identified. |
| MIDI | 1 | No MIDI device/event input service or trigger type identified. |
| Processes | 2 | No process lifecycle monitor or process-started/stopped trigger types identified. |
| Quotes | 2 | Supported: native quote store and non-recursive `quote.added` / `quote.shown` event routing are present. |
| Scheduling | 2 | Partial adjacent capability: native `timer.interval` schedules action invocations, but is not the documented cron/timed-actions event contract. |
| Runtime/system | 4 | Native startup lifecycle and manual invocation are runtime concepts, but no verified parity for Streamer.bot Started, Test, clipboard changed or toast activation event payloads. |
| Voice control | 2 | No speech recognition, microphone capture, voice-command or dictation event source. |
| WebSocket | 6 | The app has provider WebSocket connections/adapters, but no verified generic Core client/custom-server trigger contract or matching event-variable schema in the native action router. |
| **Total** | **37** | |

## Native event-router boundary

The current `EVENT_TRIGGER_TYPES` mapping accepts normalized provider events for:
- `channel.chat.message` → `chat.message`, `chat.command`.
- `channel.follow` → `channel.follow`.
- Subscription variants → `channel.subscription`.
- `channel.raid` → `channel.raid`.
- `channel.reward_redemption` → `channel.reward_redemption`.
- `stream.online` and `stream.offline` → matching stream lifecycle triggers.

The native catalogue additionally exposes `timer.interval` and `manual`. Offline execution has a dedicated safety gate. Timer scheduling is runtime-owned, bounded and safety-checked; it is not a general cron scheduler.

The runtime separately observes and correlates Streamer.bot `Command.Triggered` events for command/redeem observation. That path does not establish a general native command-cooldown trigger or claim full Streamer.bot trigger-variable parity.

## Important non-equivalences

- A WebSocket connection used to receive a provider event does not imply support for arbitrary WebSocket client/custom-server lifecycle and message triggers.
- Native timer intervals do not establish cron syntax, wall-clock scheduling, timezone/DST semantics or timed-action queue parity.
- Command matching on chat text does not implement a cooldown trigger's timing/state contract.
- Runtime startup hooks and manual action invocation do not automatically provide the reference trigger event schema.
- The presence of OBS/WebSocket integration settings does not prove that Core WebSocket, process, input, MIDI, file, quote, global-variable or group events are routed into native actions.

## Required future work

1. Preserve each reference trigger's event identity and documented variable schema in a machine-readable inventory.
2. Decide product scope per category before implementation; do not imply desktop-host capabilities in a container-only deployment.
3. For filesystem/process/input/MIDI/audio/voice events, use optional host agents with explicit permissions, lifecycle ownership, bounded payloads and privacy controls.
4. For cron/timed actions, define timezone, DST, missed-run, overlap, persistence and restart semantics before adding a scheduler.
5. For WebSocket triggers, distinguish client vs server ownership, authentication, origin policy, message size limits, connection limits, reconnect and shutdown behavior.
6. Add synthetic event fixtures and deterministic routing tests before marking any trigger supported.
7. Keep unsupported/partial states visible in the editor and prevent unknown trigger types from silently matching.

## Evidence inspected

- All 37 Core trigger Markdown pages under `docs/streamerbot/3.api/2.triggers/core/` in the supplied historical archive.
- Current `trigger_catalogue.py`, `action_trigger_router.py`, `action_timer_scheduler.py`, `headless_runtime.py` and targeted event/settings boundaries in `webapp.py` on `develop`.

No runtime source changed and no tests were executed.


## Global-variable sub-action/editor reconciliation (2026-12-26)

- Native `global.get`, `global.set`, `global.delete`, `global.clear_non_persisted` and `global.clear_non_persisted_user` are available in the validated action schema/runtime; `global.delete` now also has a dedicated editor form and picker entry.
- `global.variable.changed` currently covers native create/update and native deletion/ephemeral clear operations, with name/scope/operation filters and typed old/new values in the normalized event. Trigger action arguments expose the event's documented fields; null new values for deletion remain explicitly present in the event payload.
- This is not parity for arbitrary external mutations of the global store. No external mutation notification boundary has been established, so do not claim cross-process/file-change observation.
- The four archived Core global-variable trigger pages still need page-by-page reconciliation of their documented event semantics and variables. The available native changed-event trigger is an application-level consolidated contract, not proof that each historical reference trigger has identical semantics.
- Clear fan-out is not transactional: values are removed before bounded queue admission, and partial admission is reported rather than silently represented as full delivery. Durable outbox/retry or atomic batch admission remains open.

No tests, builds, compilation or browser checks were run.


- **2026-12-26 user-global trigger identity parity:** create/update events emitted by `global.set` now include the same validated `user_identity` tuple used for user-global storage, and action contexts expose it as `globalVariableUserIdentity`. This aligns create/update with the identity metadata already emitted for user-global delete/clear. Application-global events do not include user identity. No tests/builds/compilation were run; reference-page variable mapping still requires page-by-page reconciliation.


**2026-12-26 P3 global-variable persistence filtering — implemented, untested:** `global.variable.changed` trigger definitions now accept an optional strict boolean `persisted` filter. The router rejects non-boolean filter values and matches only events whose persistence flag is the same boolean; this distinguishes persistent from ephemeral mutations without inferring storage from scope. The native trigger catalogue exposes the filter in the editor. Existing name/scope/operation filters and typed event arguments are unchanged. This does not add external-store observation or transactional clear-event delivery. No tests, builds, compilation or browser checks were run.


### Page-by-page global-variable trigger reconciliation (2026-12-26)

| Reference page | Native disposition | Parameters and variables |
|---|---|---|
| Global Variable Created | Implemented, untested | `global.variable.created` matches application scope + `created`; optional name and persisted filters. Projects `global.name`, `global.value`, `global.persisted`, and `global.lastWrite` when supplied. |
| Global Variable Updated | Implemented, untested | `global.variable.updated` matches application scope + `updated`; optional name and persisted filters. Projects `global.name`, `global.newValue`, `global.oldValue`, `global.persisted`, and `global.lastWrite`. |
| Global Variable Deleted | Implemented, untested | `global.variable.deleted` matches application scope + `deleted`; optional name and persisted filters. Projects `global.name` and `global.persisted`; no deleted value is invented. |
| User Global Variable Updated | Partial, untested | `user.global.variable.updated` matches user scope + `updated`; supports name, persisted, platform and immutable user-ID filters. Projects `global.name`, new/old values, persistence, last-write timestamp, user ID and user platform/type. Historical User Login filtering and `global.userLogin`/`global.userName` cannot be implemented from the current canonical identity contract, which intentionally carries no login/display name. |

All four page-specific trigger types are aliases over the validated native `global.variable.changed` mutation event; the router enforces the page-specific scope and operation so unrelated global/user changes cannot match. The general consolidated trigger remains scope-neutral. Dotted legacy variable aliases are added to action arguments only where the corresponding event data exists; JSON values remain typed. `global.lastWrite` currently uses the normalized event's UTC occurrence timestamp. These events cover mutations made through this native service only: external file/process/store mutation observation is not established. The page-specific trigger catalogue and action-definition validator are updated. No tests, builds, compilation or browser checks were run.


**Global trigger configuration hardening:** page-specific application-global trigger definitions now reject conflicting user scope or operation settings at save/validation time and normalize their fixed global scope/operation. This prevents configurations that would be accepted but could never match. Commit: `88de2bd98cd40c202e91c4a8b4399d4c8eb97170`.


### Sandboxed file/folder watcher implementation (2026-12-26)

Added `NativeActionFileWatcherScheduler` and wired it into the native action service lifecycle and Docker image. Four trigger types are available: `file.folder.changed`, `file.folder.created`, `file.folder.deleted`, and `file.folder.renamed`. Each trigger defines a sandbox-relative `path`, optional `watcher_name`, and bounded glob `filter`. The editor exposes these settings. Initial scans establish a baseline and do not replay existing files. Folder scans ignore symlinks, use descriptor-relative traversal beneath the action-files root, cap recursion at eight levels and entries at 2,000, and fail closed on entry overflow. Per-tick dispatch is capped at 100 events. A rejected queue admission or withdrawn safety gate retains the old snapshot so the delta can be retried. Changed events include bounded UTF-8 file metadata and indexed line variables when the file is at most 1 MB; renamed events include old path/name aliases.

This is deliberately partial parity: there is no shared Services-tab watcher registry, no `Any` selector across independently configured watcher objects, and no observation outside `data/action-files`. File watcher and folder watcher behavior is represented by selecting a file or directory path in the trigger configuration. Polling can miss transient create/delete cycles that occur between scans, and there is no durable event outbox across process restarts. These limits must remain visible; do not describe this as full Streamer.bot or host-desktop watcher parity. No tests/builds/compilation/browser checks were run.

### File/folder watcher selector follow-up (2026-12-26)
Named selector matching and reserved `Any` fan-out are now implemented for triggers sharing the same sandbox-relative path and glob filter. The event's `watcherName` identifies the source watcher rather than the receiving trigger's selector. This is not the reference Services-tab watcher registry: definitions remain embedded in action trigger configs, and duplicate source definitions can produce redundant scans or duplicate `Any` deliveries. Host filesystem roots, durable delivery, transient create/delete observation and exact reference full-path aliases remain unresolved. Treat watcher parity as partial; do not advance to cron/WebSocket work until shared watcher configuration and scan deduplication are completed.
Watcher scan follow-up: a single named watcher now shares one polling scan/baseline across changed/created/deleted/renamed trigger types. `Any` is treated as a subscriber to named watcher sources with the same sandbox path/filter, and is only a fallback source when no named watcher exists for that path/filter. The architecture remains trigger-derived rather than a standalone Services-tab registry; true watcher CRUD/configuration and exact reference lifecycle semantics remain incomplete.
### Shared watcher registry backend update (2026-12-26)
A persistent registry is now available in `action_file_watchers.json` with authenticated API read/save/delete operations, bounded atomic writes, unique names/IDs and strict sandbox-relative paths. The runtime scheduler consumes enabled registry watchers as source definitions; action triggers subscribe by matching watcher name or `Any`. If no enabled registry watcher exists, the scheduler retains the legacy trigger-derived source path for backward compatibility. This closes the missing backend registry/source separation, but not the complete Services-tab parity: a dashboard CRUD panel, reference reconciliation for missing/disabled selectors, migration UX, host filesystem boundary and durable delivery are still outstanding. Watcher parity remains partial.


### Shared watcher dashboard management (2026-12-26)
The Actions workspace now includes a File / Folder Watchers panel backed by the authenticated `/api/v1/actions/file-watchers` GET/save/delete endpoints. It supports listing, create/edit, enable/disable and delete, with registry revision conflict reporting. Watcher definitions remain sandbox-relative under `data/action-files`; the UI does not grant host filesystem access.

Remaining selector UX: trigger editor still needs a dropdown populated from the registry, clear handling for missing/disabled named references, and a migration path for existing trigger-derived watchers. Deleting/disabling a watcher stops its source; dependent actions must be reviewed. Polling transient-event gaps and non-durable delivery remain. No tests, builds, compilation or browser checks were run.


### Legacy watcher migration update (2026-12-26)
The shared File / Folder Watchers workspace now offers an additive import of enabled legacy action-trigger watcher definitions. The revision-checked authenticated endpoint groups unique `(watcher name, sandbox path, glob)` sources, skips `Any` and invalid/unsafe configs, skips exact registry matches and assigns deterministic IDs. Conflicting names are preserved with a numeric suffix; action trigger configs are not silently rewritten, so operators must manually repair selectors where a suffix was assigned. The import does not modify action definitions. Still open: pre-delete/disable reference impact warnings, guided selector repair/migration for collisions, exact reference variable and file/folder semantics, durable outbox and host-agent boundary. No tests/builds/compilation/browser checks were run.

### Watcher reference-impact safeguards (2026-12-26)
The shared watcher save API now detects dependent named trigger selectors before disabling, renaming or changing the watched path/filter; delete performs the same reference scan. When references exist, the server returns HTTP 409 with a bounded list/count of affected action and trigger identifiers and requires an explicit confirmation flag on retry. The dashboard renders the impact summary and asks before retrying. This is intentionally non-destructive: action definitions are not silently rewritten. It does not yet provide guided repair for missing/renamed selectors, and the reference scan covers exact named selectors only (not the reserved `Any` selector, which follows enabled registry sources). Exact reference variables and file-versus-folder behavior, durable delivery and host-agent access remain unresolved. No tests/builds/compilation/browser checks were run.

Watcher impact-scan refinement: delete includes `Any` subscribers matching the deleted source's path/filter; disabling or changing a source path/filter includes matching `Any` subscribers as well as exact named selectors. A rename alone does not strand `Any` subscribers. The UI displays selector type. This is a bounded pre-change warning/confirmation, not automatic repair.

### Guided watcher reference repair (2026-12-26)
The registry read response now includes diagnostics for named selectors whose watcher is missing, disabled, or whose path/filter no longer matches the registered source. The dashboard renders the affected action and trigger and provides a replacement selector over enabled watchers. The authenticated repair endpoint requires action ID, trigger ID, watcher ID and expected action-definition revision; it verifies the selected watcher is enabled and updates only the selected trigger's `watcher_name`, `path` and `filter` through revision-checked action-store save. `Any` subscribers are intentionally not classified as orphans. This is single-trigger guided repair; import collision bulk repair remains outstanding. Exact Streamer.bot file/folder variables and semantics, durable event delivery and host-agent boundary remain unresolved. No tests/builds/compilation/browser checks were run.

### File/folder watcher reference-variable reconciliation (2026-12-26)
The supplied reference pages confirm the common variables `watcherFolder`, `watcherFilter`, `fullPath`, `fileName` and `changeType` for all four watcher events; Changed additionally defines `fileSize`, `empty`, `lineCount`, `line#` and URL-escaped `lineEscaped#`; Renamed additionally defines `oldFullPath` and `oldFilename`. The current scheduler projects these names, including one-based `line1` / `lineEscaped1` aliases (bounded to 1,000 lines and 8,192 characters per line), changed-file metadata and rename aliases. It supports both regular-file and directory targets inside the sandbox; directory targets recursively observe matching files. The reference describes host absolute paths, while this implementation deliberately exposes sandbox-relative paths to preserve the container security boundary; do not claim exact absolute-path parity. The docs describe file and folder selection as distinct usage modes but do not specify additional per-event differences beyond the variable list. No tests/builds/compilation/browser checks were run.


### File-watcher restart checkpoint (2026-12-26; partial recovery, not an outbox)
The scheduler now loads and atomically persists a bounded JSON scan checkpoint adjacent to the action-files sandbox root. The checkpoint stores only source selector/path/filter and file identity/size/mtime metadata; it does not store file contents or action arguments. It is schema-validated, capped at 2 MB / 256 sources / 512,000 entries, written through a mode-restricted temporary file with fsync and atomic replacement, and invalid state fails watcher startup closed. A new baseline is committed only after every matching trigger submission is accepted. Consequently, a file difference that remains present across a process restart can be detected against the last committed baseline. This does not constitute durable event delivery: changes that appear and disappear between polls cannot be reconstructed, action jobs are still in-memory, and a crash after admission but before checkpoint replacement may redeliver the same difference. Exactly-once delivery is not claimed. Next work is a durable pending-event outbox and idempotent queue admission. No tests/builds/compilation/browser checks were run.


### Watcher checkpoint integrity and outbox design boundary (2026-12-26)
Checkpoint parsing now rejects duplicate JSON keys, non-standard numeric constants, boolean schema-version values, duplicate file paths, hard-linked checkpoint files and insecure POSIX ownership/permissions. The checkpoint remains a scan baseline, not an event outbox. A critical existing queue invariant affects the next design: `ActionInvocationJournal.reconcile_startup()` deliberately marks both pending and running jobs interrupted and never replays them, because a crash may occur after external side effects. Automatically replaying watcher outbox records without correlating queue admission could therefore duplicate side effects. The outbox design must distinguish a durable event not yet admitted from an admission whose execution outcome is ambiguous, and must use stable event identity/idempotent admission without weakening the journal's non-replay safety. No tests/builds/compilation/browser checks were run.


### File watcher delivery identity follow-up (2026-12-26)
Watcher events now carry deterministic `eventId` values derived from the watcher source, event/file metadata, and target action/trigger. The native action service forwards this as a queue idempotency key; repeated admissions in the same process return the existing job rather than enqueueing a duplicate while its job record is retained. This reduces duplicate dispatch after a successful queue admission followed by a failed checkpoint commit. It is explicitly process-local: the key is not persisted in the invocation journal, and no pending/running invocation is replayed after restart. A crash therefore remains an ambiguous delivery requiring a future durable ledger/recovery design; exactly-once side effects are not claimed. Because identity uses observed metadata, writes that preserve all metadata can be indistinguishable, and polling still cannot observe transient changes between scans.

### Durable watcher admission identity (2026-12-26)
Stable watcher eventId keys now persist in the invocation journal with the pending job record. Queue admission checks the journal after the in-process key map; a retained matching key blocks further admission across restarts, including records classified interrupted. Keyed terminal records are retained rather than pruned, and journal capacity exhaustion blocks new admissions. This prevents a second admission while the identity remains retained, but intentionally does not replay or prove whether the original side effect occurred. A crash between journal persistence and in-memory queue visibility remains ambiguous and is conservatively blocked. The next step is a bounded operator-facing reconciliation view and explicit policy for acknowledging ambiguous watcher deliveries; acknowledgement must not silently authorize replay. No tests/builds/compilation/browser checks were run.


### Watcher delivery identity operator visibility (2026-12-26)
The existing authenticated native invocation-recovery workspace now surfaces retained `file-watcher:` idempotency records, showing a bounded latest-100 list with digest prefix, action/job references, status and acknowledgement timestamp. The explanatory copy distinguishes an unknown interrupted outcome from a confirmed non-execution: acknowledgement records operator review only and never retries, resumes, clears or authorizes replay. This uses the existing invocation journal read and acknowledgement endpoint; no parallel API or file-content exposure was added. Journal retention/capacity remains the limiting boundary. No tests/builds/compilation/browser checks were run.


### Invocation journal capacity isolation (2026-12-26)
Durable idempotency identities are protected from pruning, but previously shared the full invocation journal capacity with ordinary native actions. The journal now caps idempotency-bearing records at 75% of configured record capacity (minimum one), preserving the remaining 25% as an admission reserve for non-idempotent native actions. When the idempotency quota is full, new keyed admissions fail closed; existing identities are not evicted. Journal snapshot diagnostics expose keyed count, quota, ordinary reserve and available ordinary slots, and the authenticated API/dashboard display those values with a quota-exhaustion warning. This prevents watcher identity growth alone from consuming every slot available to unrelated native actions. It does not solve finite idempotency retention: watcher deliveries eventually reach their own quota and block pending a separately safe archival/retention design. No replay or automatic identity deletion is permitted. No tests/builds/compilation/browser checks were run.


### Watcher delivery identity refinement (2026-12-26)
For Changed events, event identity now additionally incorporates a SHA-256 fingerprint of file bytes when the file is within the existing 1 MB bound and a no-follow descriptor read confirms the same device/inode/size/mtime as the scan observation before and after reading. Only the digest is included in the identity; content is not persisted or exposed as a new action variable. Oversized, unreadable or concurrently changing files fall back to metadata-only identity. This reduces collisions for distinct contents that share observed metadata, but cannot distinguish repeated writes of identical bytes, recover transient changes between polls, or replace a durable outbox. No tests/builds/compilation/browser checks were run.

Created watcher events now use the bounded content fingerprint described above when a stable no-follow read of a file up to 1 MB is possible. This applies only to identity generation; the file contents are not persisted in the journal. Deleted and Renamed events retain metadata-based identity because the prior content may be unavailable at dispatch time. No tests/builds/compilation/browser checks were run.

### Renamed watcher delivery identity refinement (2026-12-26)
Renamed events now include a bounded SHA-256 fingerprint of the destination file when the destination remains stable across the existing no-follow descriptor read (maximum 1 MB). The old path is never read. Oversized, unreadable or unstable destinations fall back to metadata-only identity; Deleted remains metadata-based. This reduces identity collisions for distinct renamed-to contents without retaining file data or permitting replay. No tests/builds/compilation/browser checks were run.

### Protected watcher identity archive export (2026-12-26)
Added a read-only authenticated export at `GET /api/v1/actions/invocations/idempotency-archive`. It contains each retained idempotency key and bounded invocation metadata, plus source journal revision, export timestamp, count and a SHA-256 checksum over canonical JSON. Export is non-destructive and does not authorize replay or delete/prune any identity. It provides an external archival artifact for operators, but does not yet reclaim bounded journal capacity; no restore/import or retention-deletion path is implemented. No tests/builds/compilation/browser checks were run.

### Idempotency archive verification (2026-12-26)
Added `POST /api/v1/actions/invocations/idempotency-archive/verify`. The verifier enforces exact schema and bounded fields, rejects duplicate keys, validates UTC timestamps, recomputes the canonical SHA-256 checksum, and checks that every current live idempotency key is present with the same immutable job/action/queue/creation identity. It intentionally ignores mutable status/updated timestamp when comparing an older archive snapshot. Missing/mismatched live identities produce `incomplete`; a valid complete archive is reported `verified`. This is a read-only coverage check, not an external durability attestation or permission to delete journal keys. No tests/builds/compilation/browser checks were run.

### Archive verifier hardening and retention blocker (2026-12-26)
The archive verifier now rejects duplicate job IDs as well as duplicate idempotency keys, enforces the journal's 4 MB canonical archive bound, and rejects out-of-range source revisions. Retention is deliberately not implemented: `ActionQueueScheduler` currently consults the active journal for durable duplicate admission checks. If archived keys were removed without making the archive a durable, fail-closed lookup source, an old event could be admitted and its side effects repeated. The next prerequisite is an independently durable archive index integrated into queue admission; only then can a crash-safe archive-first migration be designed. No tests/builds/compilation/browser checks were run.

### Archive chronology validation (2026-12-26)
The idempotency archive verifier now checks that the source journal revision is at least the number of exported keyed records and that each record's `updated_at` is no later than `exported_at`, in addition to the existing creation/update ordering. These consistency checks do not prove external storage durability and do not authorize retention or deletion. No tests/builds/compilation/browser checks were run.

**2026-12-26 P3 idempotency archive schema type hardening — implemented, untested:** archive verification now validates `record_count` as a non-boolean integer before comparing it with the source journal revision, requires `records_removed` to be exactly an integer zero (not a float or boolean), and rejects non-string status values before set membership checks. Malformed JSON values therefore fail through the verifier's controlled validation path rather than leaking Python type errors. This is validation hardening only: it does not add durable archive lookup, independent storage, retention, deletion or replay. No tests/builds/compilation/browser checks were run by owner direction. Commit: `001133804e0a332609d159647f2ef74b5a92ea69`.


**2026-12-26 P3 configured external idempotency archive lookup — implemented, untested; retention still disabled:** `ActionInvocationJournal` now accepts an optional `ACTION_IDEMPOTENCY_ARCHIVE_PATH` configured at startup. The configured archive must resolve outside the active runtime data directory. When a key is absent from the live journal, lookup opens the archive without following a final-component symlink, requires a regular single-link file with bounded size and private POSIX ownership/permissions, checks file metadata stability during read, parses strict JSON, and runs the existing checksum/schema/current-live-identity verifier before returning an archived key. A missing, corrupt, stale/incomplete, unsafe or unreadable configured archive raises an error and therefore blocks queue admission rather than treating the key as unused. The archive is read-only and lookup does not replay work. Operators must refresh the external archive from the authenticated export whenever new keyed identities are admitted; until the refreshed export covers every currently live key, configured archive lookup deliberately fails closed. This is a lookup foundation, not a write-through archive, independent-backup attestation, or authorization to prune active tombstones. The configured path must be on separately managed durable storage; merely placing a file outside the data directory does not prove independent failure-domain durability. No tests/builds/compilation/browser checks were run by owner direction. Commits: journal `b789404f8c0a0160f5832ce215cf24e434a04afa`; startup configuration `9b1c7a34751405f50caf9a4db0f2b3f9912fc0e5`.


**2026-12-26 P3 write-through external idempotency archive — implemented, untested; no retention authorization:** when `ACTION_IDEMPOTENCY_ARCHIVE_PATH` is configured, every keyed invocation journal transition now commits the active journal first and then atomically refreshes the external archive using a private temporary file, file `fsync`, atomic replace and parent-directory `fsync`. The refresh validates the existing archive checksum, schema, revision ordering, record count, unique keys/job IDs, identity bounds and timestamp ordering before merging current journal identities while preserving historical archive entries. Archive write failure is surfaced after the journal commit; the active journal therefore remains the duplicate guard, and a later lookup fails closed if the external copy is stale. A crash between journal commit and archive replacement similarly leaves a stale archive that cannot authorize a missing-key admission. The archive must be bootstrapped from the authenticated export before enabling this configuration, stored on separately managed durable storage, and kept private (POSIX owner-only file and directory). The path being outside `/data` alone is not proof of an independent failure domain. No archive pruning, journal tombstone deletion, replay, or exactly-once guarantee is introduced. No tests/builds/compilation/browser checks were run by owner direction. Commits: write-through `8c534d5dc14efdc3e82d1d4bf34321bd9ff6af14`; archive input validation `8b91932dd735728bbb1c94c357f705b2bed9d059`; type-check ordering `dd48503124596d6706ab9a8f2a969b049778d7b1`.


**2026-12-26 P3 external archive bounds follow-up — implemented, untested:** write-through refresh now also bounds the existing archive record count to `MAX_RECORDS`, requires source revision to be at least its record count, and enforces the canonical archive byte limit before merging. This closes malformed metadata and oversized-payload cases at the write-through boundary. Retention remains disabled. Commit: `d6fc7a518877f4adf0f22e4286c613347fea82a3`.


### External idempotency archive bootstrap (2026-12-26)

Authenticated `POST /api/v1/actions/invocations/idempotency-archive/bootstrap` installs a previously exported archive only after strict checksum/schema/timestamp checks and coverage verification against every current live journal identity. It is create-once: the configured target must not exist, and installation uses exclusive no-follow creation in an existing runtime-owned private directory, mode 0600, fsync and read-back. Existing archives are never overwritten. A crash-partial file blocks lookup and requires operator recovery; no automated cleanup, replay or pruning is performed. This does not yet prove separate failure-domain durability or authorize journal retention. No tests/builds/compilation/browser checks were run.

### Atomic external archive bootstrap coverage (2026-12-26)

Bootstrap now holds the invocation journal's cross-process lock across the fresh journal snapshot, archive checksum/coverage verification, exclusive file creation, fsync and read-back. This closes the race where a concurrent keyed admission could otherwise be committed after verification but before the archive became visible. Verification accepts the already-locked journal snapshot through a private internal path and does not recursively acquire the OS file lock. The create-once/no-overwrite and fail-closed behavior remains unchanged. This is concurrency integrity only; it does not prove independent external durability, authorize retention, or enable replay. No tests/builds/compilation were run.

### Pinned external archive filesystem operations (2026-12-26)

The configured archive's parent directory is now opened once per operation with no-follow directory semantics and checked for runtime ownership/private permissions. Reads open the archive basename relative to that pinned descriptor; write-through creates an exclusive private temporary file, writes/fsyncs it, replaces the archive basename relative to the same descriptor and fsyncs the directory. Bootstrap also performs its post-install read-back through the descriptor used for exclusive creation. This avoids validating one pathname target and later reading/replacing through a potentially swapped parent path. Descriptor close state is relinquished before close so ambiguous close errors are not retried against a potentially reused descriptor number. This is path/integrity hardening only: it does not establish independent storage durability, authorize pruning or enable replay. No tests/builds/compilation were run.

### Operator-visible configured idempotency archive inspection (2026-12-26)

Added authenticated read-only `GET /api/v1/actions/invocations/idempotency-archive/status`. The journal method reads the configured archive through the pinned private directory descriptor, verifies schema/checksum and coverage against a fresh active-journal snapshot under the cross-process lock, and returns bounded metadata: verification status, record counts, source/current revisions, payload size/digest and explicit `storage_independence_verified=false`, `retention_authorized=false`, `replayed=false`, `records_removed=0`. No archive content or filesystem path is exposed. Unconfigured storage is distinct from an unavailable/corrupt archive. This is useful for operational monitoring but cannot establish a separate storage failure domain, independent backup/restore success or power-loss durability. No tests/builds/compilation were run.

### External idempotency backup read-back verification workflow (2026-12-26)

The invocation-recovery workspace now supports export, external read-back verification and receipt download. Operators export the retained identity archive, store it outside the application data directory, then select the copied-back file and verify its checksum/schema and coverage of the current journal identities. The generated receipt fingerprints the exact artifact and records archive count, source/current journal revisions, verification time and coverage result. Successful and incomplete checks are appended to the recovery audit using only digest/count/revision/outcome metadata. This is stronger operational evidence than merely checking the configured archive path, but it is not a digital signature or proof that the storage provider/media is independent, restorable under disaster conditions, or durable across power loss. `storage_independence_verified`, `retention_authorized` remain false; no prune, replay or deletion path exists. No tests/builds/compilation/browser checks were run.

**Strict upload parsing follow-up (2026-12-26):** the UI sends the selected backup's raw JSON text to the verifier so server-side duplicate-key and non-standard-constant rejection remains effective. Browser parse/reserialize normalization is avoided. No tests/browser checks were run.

### External archive lookup consistency and write-through read-back (2026-12-26)

Archived idempotency lookup now holds the journal's cross-process lock across the active-journal check, external archive read and coverage verification, preventing write-through transitions from racing the snapshot used for duplicate lookup. After each write-through replacement and fsync, the archive is read back through the pinned directory descriptor and compared with the intended parsed snapshot; any mismatch fails the write-through. Archive reader cleanup also guarantees the owned directory descriptor is closed if file-descriptor close fails. These are transaction-consistency and immediate read-back checks, not proof of physical-media durability or independent storage. Retention and replay remain disabled. No tests/builds/compilation were run.

### External archive compatibility after local journal revision reset (2026-12-26)

The archive's `source_journal_revision` is a local counter, not a globally unique lineage identifier. Requiring it to be less than or equal to the active journal revision incorrectly rejected a valid external archive after the local journal was lost and reinitialized at revision zero. Archive verification now compares current live keyed records against immutable archived identity fields and permits historical archive-only keys. Write-through preserves the maximum observed archive/current revision, avoiding backwards movement after recovery. This restores archive-backed duplicate lookup across a local journal revision reset without importing invocation outcomes or replaying actions. It does not authenticate an archive or establish storage independence; pruning remains disabled. No tests/builds/compilation were run.

### Archive-preserving export after local journal reset (2026-12-26)

A fresh archive export previously serialized only the active journal. After local journal loss/reinitialization, this could omit historical keys still present in the external archive and produce a backup that accidentally discarded those duplicate guards. Export now reads and verifies the configured archive under the journal lock, merges active records over matching identities, retains archive-only historical keys and carries forward the maximum observed source revision. It fails closed if the configured archive is unavailable, incomplete or conflicts with current immutable identities. Export remains read-only; no job replay, outcome restoration, pruning or retention authorization is added. No tests/builds/compilation were run.

### Merged external archive record-count ceiling (2026-12-26)

Write-through now enforces the strict archive schema's `MAX_RECORDS` ceiling after merging historical archive-only tombstones and current journal identities, before publishing a replacement. Without this guard, the merged archive could exceed the reader's record-count limit while remaining under the byte-size limit, producing an archive that its next strict read rejected. Over-capacity refreshes now fail closed and leave the previous valid archive intact. No tombstones are pruned and no retention authorization is added. No tests/builds/compilation were run.

### Merged archive job-identity uniqueness (2026-12-26)

Write-through now checks global job-ID uniqueness after merging active journal entries with historical archive-only tombstones. Distinct idempotency keys must not claim the same job ID; the merged writer now enforces the same uniqueness invariant as the strict archive reader before replacing the configured archive. Conflicts fail closed and preserve the existing archive. No pruning/replay was added. No tests/builds/compilation were run.

### Cross-lineage archive revision semantics (2026-12-26)

The archive's `source_journal_revision` is a local revision high-water mark, not a global count of all retained idempotency identities. After a journal reset, merging historical archive-only keys with new keys from a replacement journal can legitimately produce more unique records than either local revision counter. The writer and verifier no longer impose `source_journal_revision >= record_count`; they continue to enforce a bounded non-negative revision, strict checksum/schema, record-count and byte limits, unique keys/job IDs, timestamp ordering and coverage of every current live identity. No identities are pruned and no replay is authorized. No tests/builds/compilation were run.

2026-12-26 P3 archive-only invocation recovery semantics — implemented, untested: archive-only idempotency lookups now report ambiguous `pending`/`running` records as `interrupted` with `recovered_from_archive=true`. The archive is read-only and no execution is resumed. This preserves duplicate suppression while avoiding a false claim that a process-local job is still running after local journal loss. It cannot establish the outcome of an external side effect or restore the complete invocation history. No tests/builds/compilation were run.

2026-12-26 P3 archive recovery audit fidelity — implemented, untested: archive-only ambiguous invocation results now preserve the source `archived_status` and expose a distinct `recovery_reason` alongside effective `status=interrupted`. This avoids losing the distinction between historical archive evidence and conservative recovery interpretation. No archive mutation or replay is performed. No tests/builds/compilation were run.


### Archive-only invocation history (2026-12-26)

Added authenticated read-only `GET /api/v1/actions/invocations/idempotency-archive/history?limit=100`. The journal verifies the entire configured archive and current live-key coverage under its cross-process lock, excludes keys still present in the active journal, and returns a newest-first page (limit 1–200) with total/returned/truncated metadata. Archive-only pending/running records are projected as interrupted with original `archived_status` and `recovery_reason=archive_only_execution_outcome_unknown`; archive evidence is never modified. The recovery workspace renders this history separately from active journal records. The endpoint does not restore records, acknowledge them, retry/replay work, authorize retention or remove identities. No tests/builds/compilation/browser checks were run per owner direction.

### Archive-only operator review receipt (2026-12-26)

Added authenticated POST /api/v1/actions/invocations/idempotency-archive/review with exact confirmation. The journal holds its cross-process lock while reading and fully verifying the configured archive against the active journal, computes the archive-only identity count, and passes the archive SHA-256 plus count to the established recovery audit publisher. The publisher records a hash-chained event and follows the configured checkpoint delivery path. The recovery workspace exposes an explicit review button and displays the receipt sequence and archive digest. This records review of a specific archive snapshot only: it does not acknowledge per-invocation execution outcomes, mutate the archive or active journal, restore/retry/replay jobs, remove identities or authorize retention. No tests/builds/compilation/browser checks were run per owner direction.

### Per-invocation archive-only assessment (2026-12-26)

Added authenticated POST /api/v1/actions/invocations/idempotency-archive/assess. It accepts an exact confirmation, an idempotency key and one constrained assessment: outcome_unknown, operator_reports_completed, or operator_reports_not_executed. Under the journal lock, the backend fully verifies the configured archive and current live-key coverage, then requires the selected key to remain archive-only with a source status of pending/running. It hashes the identity and records the assessment, archive digest and identity digest in the hash-chained recovery audit. The UI provides per-record controls and reports the audit sequence/hash; it explicitly labels the assessment as an operator assertion, not independently verified fact. The audit publisher now returns its durable chain receipt to callers. Assessments do not alter archive or journal state, remove/acknowledge keys, authorize retention, or enable restore/retry/replay. No tests/builds/compilation/browser checks were run per owner direction.

### Prior per-invocation assessments in archive history (2026-12-26)

Added `RecoveryAuditStore.archive_only_assessments()` to validate/read the hash-chained audit and return the latest assessment for a bounded set of requested identities. It hashes supplied idempotency keys and matches only `candidate_sha256` values from `native_action_invocation_archive_only_assessed` records; raw keys are not persisted in audit metadata. The archive-only history API now enriches each returned record with the latest assessment, audit sequence/hash and timestamp. The dashboard renders the previous decision as an unverified operator assertion and suppresses further assessment controls for that identity to avoid accidental duplicate decisions. An unavailable or corrupt audit chain makes the history endpoint fail closed. No archive/journal mutation, replay, acknowledgement or retention authorization is added. No tests/builds/compilation/browser checks were run per owner direction.

### Archive-only history filters and pagination (2026-12-26)

Extended `list_archive_only_invocations()` with bounded offset pagination (limit 1–100, offset 0–1,000,000), execution-state filters (`all`, `ambiguous`, `terminal`) and assessment-state filters (`all`, `assessed`, `unassessed`). Filtered totals and `has_more` are returned by the authenticated history API. Assessment filters resolve the bounded archive identity set against the hash-chained recovery audit using SHA-256 digests. The recovery workspace adds filter selectors and previous/next controls and refreshes the page after recording an assessment. This is inspection only; no archive/journal mutation, replay, retry, acknowledgement or retention authorization. No tests/builds/compilation/browser checks were run per owner direction.

### Filtered archive-only review evidence export (2026-12-26)

Added `export_archive_only_history()` and authenticated GET `/api/v1/actions/invocations/idempotency-archive/history/export`. The export re-verifies the configured archive against the active journal while holding the journal lock, applies execution-state filtering, then validates the hash-chained recovery audit and applies assessment-state filtering. The JSON manifest carries source archive SHA-256, source/current journal revisions, export timestamp and selected filters. Original archive records and operator-assessment assertions are emitted as separate collections linked by SHA-256 identity digest, preserving the distinction between recorded journal metadata and unverified operator reports. The UI downloads the current filtered result as JSON. SHA-256 is not a signature; export does not authorize retention or replay and does not mutate archive, journal or audit state. No tests/builds/compilation/browser checks were run per owner direction.

Export integrity detail: the assessment lookup now validates the complete recovery audit chain even when the filtered archive export contains zero records, so an empty result cannot bypass audit-integrity validation.

### Archive-only review export verification preview (2026-12-26)

Added canonical `export_sha256` over the final filtered manifest and authenticated POST `/api/v1/actions/invocations/idempotency-archive/history/export/verify`. The preview verifier enforces strict manifest fields, checksum and 4 MiB bound, bounded record count, archive record schema/timestamp/identity constraints, selected filter consistency, and complete assessment-set matching against the current verified local hash-chained recovery audit. The dashboard accepts a selected JSON review export and displays a verification preview. This is not an import: no archive, journal or audit state is changed. The checksum is not a signature, and audit receipt matching is relative to the verifier's current local audit chain; no independent trusted signing key or external audit anchor is introduced. No tests/builds/compilation/browser checks were run per owner direction.

### Portable audit-chain evidence verification (2026-12-26)

Added `RecoveryAuditStore.archive_only_assessments_from_archive()` to validate a separately supplied recovery-audit archive with the existing strict archive validator, then derive latest operator assertions for the selected idempotency identities. The archive validator checks bounded schema/count/size, contiguous sequence, previous-hash linkage, per-record hashes, terminal head and archive fingerprint. The review-export verifier now supports either the verifier's current local audit chain or a separately supplied portable audit archive. Authenticated API body bounds account for both documents. Dashboard controls export the audit chain and select it alongside the review export for portable preview. This removes dependency on the source machine's audit store but does not establish authenticity: a party able to fabricate both documents can recompute unkeyed hashes. No separately trusted signature or pinned checkpoint is implied. No import or mutation occurs. No tests/builds/compilation/browser checks were run per owner direction.

**2026-12-26 P3 trusted checkpoint requirement for portable review evidence — implemented, untested:** the review-export verifier can bind a portable audit archive to a separately retained checkpoint by checking the checkpoint fingerprint and exact sequence/head prefix. Only audit assertions recorded no later than the trusted sequence can verify the review manifest. This is stronger than hash-chain self-consistency but remains dependent on external trusted provenance for the checkpoint itself; a self-generated checkpoint is not an independent trust root. The endpoint remains read-only and does not import, replay or authorize retention. No tests/builds/compilation/browser checks were run.

The archive-only review-export dashboard now optionally accepts the independently retained recovery checkpoint together with the portable audit archive. It displays the checkpoint match and sequence separately from the ordinary hash-chain consistency result; the checkpoint's provenance must still be trusted outside the export bundle. This is preview-only and does not import or mutate evidence.


### Trusted recovery checkpoint freshness and rotation (2026-12-26)

Anchor verification now reports a valid prefix as `stale` when the active audit chain has advanced beyond it, including `records_since_checkpoint`; only a checkpoint matching the current head is `verified`. New pin/rotation operations reject stale checkpoints and require the supplied checkpoint to match the current audit head. The API records the operator's pin request before generating and pinning the resulting current checkpoint, preventing the pin receipt from immediately advancing the chain beyond the newly pinned head. The delivery-status endpoint exposes anchor verification and the dashboard warns when rotation is needed. The anchor remains monotonic: backwards movement and same-sequence forks are rejected. No automatic rotation, checkpoint deletion or audit evidence removal occurs. No tests/builds/compilation/browser checks were run.


### Append-only trusted checkpoint rotation history (2026-12-26)

`RecoveryAuditAnchorStore` now retains a separate bounded `recovery-audit-checkpoint-anchor.json.history.jsonl` rotation history in addition to the current anchor file. Each entry records the checkpoint, monotonic checkpoint sequence, previous history-entry hash and canonical entry hash. Reads validate the full chain, strict fields, checkpoint fingerprint, monotonic sequence, bounded file size and private regular-file properties. Appends are fsynced and history is capped at 4,096 entries / 2 MiB; capacity exhaustion fails closed and never silently prunes. Authenticated GET `/api/v1/actions/invocations/recovery-audit/checkpoint/history` exports the verified history, and the dashboard provides a JSON export control for off-host retention. This is still local storage in the same failure domain until exported; SHA-256 chaining is not a signature or authenticity proof. History is appended before replacing the current anchor, so an interruption can leave a prepared checkpoint entry; reconcile the history tail against the current anchor before treating it as a completed pin. No tests/builds/compilation/browser checks were run per owner direction.


### Checkpoint rotation reconciliation and portable verification (2026-12-26)

Added `RecoveryAuditAnchorStore.inspect_history()` to reconcile local JSONL history against the active anchor and current recovery audit chain. Read-only states include `synchronized`, `prepared_rotation_pending_anchor_replace`, `prepared_rotation_anchor_missing`, `legacy_anchor_not_in_history`, `active_anchor_not_in_history`, `history_tail_behind_active_anchor`, `audit_chain_mismatch`, `empty` and unavailable. Delivery diagnostics and dashboard surface these states; interrupted rotations are not silently completed. Added `verify_exported_history()` and authenticated POST `/api/v1/actions/invocations/recovery-audit/checkpoint/history/verify`, validating strict schema, 2 MiB / 4,096-entry bounds, export checksum, monotonic checkpoint sequence, checkpoint fingerprints and hash links. The verifier compares the portable history with local history and identifies exact matches, prefix extensions and the first conflicting entry. It does not import or mutate either copy. Anchor restore now rejects a checkpoint older than retained history and records a validated restored checkpoint in history before active-anchor replacement. JSONL record terminators now use actual newline bytes; duplicate JSON keys are rejected and history-file ownership is checked. These hashes are unkeyed and establish neither identity nor authenticity. No tests/builds/compilation/browser checks were run per owner direction.


Reconciliation efficiency: added `RecoveryAuditStore.verify_checkpoints()` to validate up to 4,096 checkpoint documents against one locked audit-chain snapshot. This avoids reopening and reparsing the full chain once per retained history entry. No tests/builds/compilation/browser checks were run per owner direction.


### Recovery checkpoint rotation recovery controls (2026-12-26)

The recovery workspace now exposes an explicit operator workflow for completing a verified interrupted checkpoint rotation. Preview is read-only and binds the active-anchor file state, history file fingerprint/tail, and current audit head. Apply requires a matching preview token plus exact confirmation, accepts only the recognized prepared-rotation states, preserves any existing anchor evidence, installs the history tail using an atomic durable write, and verifies the installed checkpoint. It refuses corrupt/conflicting history, non-current audit tails, stale previews and failed evidence preservation. The workflow does not modify the append-only history, authorize retention, or replay work. A backend restart is required. No tests/builds/compilation/browser checks were run; contract acceptance remains unverified.


**Checkpoint recovery file-identity hardening (2026-12-26):** recovery preview/apply now binds and rechecks anchor device/inode/mtime/ctime in addition to content digest and size. Anchor and preserved evidence sources are checked for runtime-user ownership, private permissions and single-link regular-file status. This improves stale-preview and hard-link resistance but does not eliminate races from a hostile process able to mutate the trusted storage directory. No tests/builds/compilation/browser checks were run.


### Checkpoint recovery evidence crash-window handling (2026-12-26)

Prepared-rotation recovery now preserves active-anchor evidence idempotently per preview token and source digest. Evidence is written to a private fsynced temporary file, atomically published without replacing an existing name, and directory-fsynced. Retries verify existing evidence byte-for-byte; the publication-before-temp-cleanup crash window is reconciled only when the remaining extra hard link is proven to be the matching temporary file. Conflicting evidence and unexplained links fail closed. This avoids duplicate backups on retry and never overwrites prior evidence. No tests/builds/compilation/browser checks were run.


### Checkpoint anchor multi-process coordination (2026-12-26)

Checkpoint anchor/history operations now share a re-entrant cross-process sidecar lock in addition to thread-level serialization. POSIX uses `flock`; Windows uses a one-byte `msvcrt` range lock. Store instances in one process share the same thread-lock state for a given lock path, allowing nested preview/apply paths without self-deadlock. Unsafe lock files are rejected. This serializes cooperating application processes but cannot defend against a hostile process able to mutate the trusted parent directory or bypass the lock. No tests/builds/compilation/browser checks were run.


### Checkpoint lock pathname integrity (2026-12-26)

After obtaining the OS sidecar lock, anchor-store operations now compare the locked descriptor's device/inode with a fresh no-follow pathname stat and revalidate file ownership, permissions and link count. A lock pathname replaced while waiting causes fail-closed behavior, avoiding continued operation under an unlinked lock inode. This is a narrow race reduction, not a defense against hostile storage-directory writers or non-cooperating processes. No tests/builds/compilation/browser checks were run.


### Watcher delivery admission-intent persistence (2026-12-26)

Watcher dispatch now persists a bounded event-intent record before attempting queue admission and records the admitted job ID after successful submission. The ledger is atomically replaced and fsynced; startup converts any unresolved `pending` record into `outcome_unknown` and does not replay it. Such an identity prevents the corresponding source baseline from advancing, so later events are held pending operator reconciliation rather than silently skipped. Same-process retries reuse the deterministic queue idempotency key, while confirmed admissions are not submitted again. The ledger is strict, private, no-follow, single-link and bounded to 4,096 records / 2 MB; full capacity blocks new delivery. Authenticated watcher registry diagnostics expose counts and the latest 100 bounded records, and the UI surfaces unresolved/full states. This improves crash evidence and duplicate-admission safety but is not a durable execution queue or lossless delivery: the ledger shares the local storage failure domain, polling still misses transient changes, and there is not yet a safe operator disposition/export/retention workflow. No tests/builds/compilation/browser checks were run.

### Watcher unknown-outcome acknowledgement (2026-12-26)

An authenticated operator acknowledgement endpoint now transitions a specific outcome_unknown watcher record to reviewed_unknown only after exact confirmation. It records a review timestamp and privacy-bounded audit hash, but does not assert whether execution occurred, authorize replay, remove the tombstone, advance the scan checkpoint or reclaim outbox capacity. Both unknown states remain permanently non-replayable. Existing schema-v1 records without the new timestamp remain readable. This acknowledges an unresolved outcome; it does not resolve execution truth. Export, retention/pruning and safe reconciliation remain open. No tests/builds/compilation/browser checks were run.

### Watcher outbox portable evidence export (2026-12-26)

The authenticated watcher outbox now has a read-only export endpoint returning all retained event identity records, source revision, export time, record count and canonical-JSON SHA-256 checksum. Snapshot generation is serialized under the scheduler lock. Export does not modify the live ledger, delete identities, change delivery status, acknowledge ambiguous outcomes or permit replay. Off-host preservation remains an operator responsibility; the digest is an integrity checksum, not a signature or independent trust proof. Verified import/restore and retention/deletion are still open. No tests/builds/compilation/browser checks were run.


### Watcher portable outbox export verification (2026-12-26)

Implemented `NativeActionFileWatcherScheduler.verify_outbox_export()` and authenticated POST `/api/v1/actions/file-watchers/outbox/export/verify`. The verifier is independent of the live scheduler state and rejects malformed/oversized exports, duplicate identities, invalid record status metadata, inconsistent counts/revisions and checksum mismatches. It returns only verification metadata and does not import or alter watcher state. A valid checksum is not a trusted signature or proof of provenance. Safe restore, cross-ledger reconciliation, retention and deletion remain unimplemented. Untested; no builds/runtime checks.


### Watcher outbox evidence UI (2026-12-26)

Added dashboard controls for selecting and verifying a portable watcher outbox export, displaying validation metadata, and downloading the current outbox snapshot. Verification is read-only and does not import data or alter the active ledger. The UI explicitly distinguishes checksum integrity from exporter authenticity and instructs operators to retain copies outside the local runtime failure domain. No restore/reconciliation/retention/deletion/replay behavior is exposed. No tests/builds/compilation/browser checks were run.


### Watcher cross-ledger reconciliation preview (2026-12-26)

Implemented read-only cross-ledger comparison for a verified portable watcher export. The authenticated preview endpoint compares all event identities with a lock-consistent local snapshot and classifies identical, recognized local-forward-progress, export-only, local-only and conflicting records. The dashboard exposes the comparison after successful format/checksum verification. Bounded detail output prevents unbounded response growth. It does not authenticate the export, establish whether an action executed, import or merge records, alter either ledger, authorize replay or reclaim capacity. No tests/builds/compilation/browser checks were run.


### Watcher outbox persisted-state validation hardening (2026-12-26)

Startup loading now enforces the same status/job-ID and review-time ordering invariants as portable export verification. Admitted records require a non-empty bounded queue job ID; non-admitted states require a null job ID; review time cannot precede creation time. Malformed persisted evidence fails closed instead of being accepted locally while rejected by the portable verifier. No automatic repair, replay or state migration is performed. No tests/builds/compilation/browser checks were run.


### Watcher outbox admission receipt failure semantics (2026-12-26)

Hardened the post-submission receipt path: if the durable `admitted` receipt cannot be saved, the in-memory ledger is restored to the last durable status/job ID and the persistence error propagates. Since the queue may already have accepted the job, this remains an ambiguous outcome and must not trigger automatic replay. Operator acknowledgement timestamps cannot precede event creation time even after a backwards wall-clock adjustment. No tests/builds/compilation/browser checks were run; runtime acceptance remains unverified.


### Watcher outbox revision and status schema parity (2026-12-26)

Persisted outbox loading now enforces `revision >= record_count`, matching the portable export verifier, and both validators require a string status before checking the finite status vocabulary. This keeps local startup acceptance aligned with portable evidence verification and rejects malformed status types consistently. No tests/builds/compilation/browser checks were run; runtime acceptance remains unverified.


**2026-12-26 P3 watcher portable status-type validation parity — implemented, untested:** removed a redundant persisted-ledger string-type guard and added the same explicit string check to portable-export verification before status-set membership. Malformed unhashable status values now fail through the verifier's normal invalid-evidence path rather than leaking a `TypeError`; both local and portable validation consistently reject non-string statuses. No schema migration, repair, replay or state mutation was added. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 watcher shared-state single-owner guard — implemented, untested:** the scheduler now acquires a private no-follow advisory lock file in the checkpoint/outbox directory before loading either ledger and holds the exclusive non-blocking lock for the scheduler lifetime. A second process sharing that directory fails startup instead of independently loading stale revisions and overwriting checkpoint/outbox updates. Startup failures release the lock; a normal stop releases it only after the worker thread has stopped. Platforms without the advisory-lock facility fail watcher startup closed rather than silently running without cross-process protection. The lock coordinates watcher scheduler instances that honor this lock protocol; it is not a distributed lock for network filesystems and does not provide multi-host fencing. No evidence is pruned or replayed. No tests/builds/compilation/browser checks were run.

**2026-12-26 watcher persistence security follow-up — implemented, untested:** watcher process-lock acquisition now revalidates the lock pathname against the descriptor after the advisory lock is obtained, including inode identity, regular-file type, single-link status and private runtime-user ownership. Lock-path replacement during acquisition fails closed. This is local single-host coordination, not distributed fencing. No replay, import, pruning or evidence deletion was added. No tests/builds/compilation/browser checks were run.

### Watcher checkpoint path/source binding (2026-12-26)

Hardened persisted checkpoint validation: source paths must satisfy sandbox-relative path rules; filters reject NUL and path separators; each stored entry must be the source file itself or a descendant of the watched directory. Unsafe, traversal or out-of-source paths fail closed before becoming event candidates. This protects event-path integrity but does not authenticate checkpoint provenance. No replay, repair, pruning or deletion was added. No tests/builds/compilation/browser checks were run.


### Watcher checkpoint concurrent-read integrity (2026-12-26)

The persisted scan checkpoint reader now checks descriptor metadata before and after its bounded read and requires exact size plus stable device/inode/mtime/ctime. A concurrent modification or torn read is rejected before parsing and startup fails closed. This narrows concurrent mutation ambiguity but is not a signature, provenance check or defense against hostile storage-directory mutation. No checkpoint repair, event replay or pruning is performed. No tests/builds/compilation/browser checks were run.


### Watcher ledger read-path identity check (2026-12-26)

After stable descriptor reads, both persisted watcher ledgers now re-resolve their pathname with no-follow semantics and require device/inode identity to match the opened file, plus regular-file and single-link invariants. A path unlinked or replaced during load is rejected before evidence is accepted. This is a narrow load-time race guard, not protection against hostile directory writers after validation or a provenance mechanism. No replay, repair or pruning. No tests/builds/compilation/browser checks were run.


### Watcher persisted-ledger pathname permissions (2026-12-26)

After reading checkpoint/outbox descriptors, the loader now also validates ownership and private POSIX mode on the current no-follow pathname, alongside same-inode, regular-file and single-link checks. This rejects a pathname that has been replaced with a file owned by another user or exposed through group/other permissions during the read window. This is a bounded load-time guard, not continuous directory protection. No repair/replay/pruning. No tests/builds/compilation/browser checks were run.


### Watcher checkpoint path canonicalization (2026-12-26)

Persisted source and entry paths must now be canonical sandbox-relative strings, not merely strings that normalize into valid paths. Backslash aliases and whitespace-trimmed forms are rejected, keeping containment validation consistent with scanner path resolution. Invalid checkpoint evidence fails closed; no replay, repair or pruning. No tests/builds/compilation/browser checks were run.


### Watcher checkpoint metadata bounds (2026-12-26)

Persisted file metadata validation now rejects booleans and values outside signed 64-bit bounds, requiring non-negative device/inode/size while permitting signed nanosecond modification times. This tightens malformed checkpoint rejection without excluding legitimate pre-epoch mtimes. Invalid evidence fails closed; no replay, repair or pruning. No tests/builds/compilation/browser checks were run.


### Watcher checkpoint filter validation correction (2026-12-26)

Corrected the filter guard so it rejects actual NUL characters and backslashes, not just textual escape sequences. This narrows malformed persisted source metadata acceptance. No repair, replay or pruning. No tests/builds/compilation/browser checks were run.


### Watcher checkpoint source-key contract alignment (2026-12-26)

Persisted source selectors now validate against the legacy/default, reserved `Any`, or safe registry watcher-name forms. Filters now match the registry's 128-character limit and reject ASCII control characters and path separators. This aligns checkpoint evidence validation with the authoritative registry schema. Invalid evidence fails closed; no replay, repair or pruning. No tests/builds/compilation/browser checks were run.


### Watcher checkpoint selector canonicalization (2026-12-26)

Aligned persisted checkpoint selector validation with the authoritative registry: non-reserved watcher names must already be whitespace-canonical, and case-insensitive spellings of reserved `Any` are rejected. Only exact `Any` remains valid as the selector wildcard. This prevents checkpoint evidence from encoding selector keys that registry validation would normalize or reject. Invalid evidence fails closed; no repair, replay or pruning. No tests/builds/compilation/browser checks were run.


### Watcher checkpoint filter contract correction (2026-12-26)

Checkpoint filter validation now matches the registry and trigger-definition validators: it rejects empty/overlong values and ASCII control characters, but does not independently reject path-separator characters when those are valid configured filter characters. This corrects the earlier checkpoint-only restriction that could make a valid registry configuration fail on restart. The current scanner matches the glob against individual file names. No replay, repair or pruning. No tests/builds/compilation/browser checks were run.


**Watcher persistence security note (2026-12-26):** the outbox reader now requests `O_CLOEXEC` where available so its ledger descriptor is not inherited across exec. This is a descriptor-lifecycle hardening only; it does not improve delivery guarantees or change the documented polling/outbox limitations. Source commit `3b7e31d0050fe0593e43a12ef35575ef4704a7b0`; untested.

**Watcher outbox evidence validation (2026-12-26):** both the local ledger reader and portable export verifier reject control characters/unpaired surrogates in bounded identity/context strings and enforce valid watcher event-type/change-label combinations. This strengthens evidence schema integrity only; it does not prove execution, provenance or lossless delivery. No import/replay/repair or retention behavior was introduced. Source commit `d1fe4dda0ed82a837ff9ea9d3e9555e4e4cd7c22`; untested.

**Watcher outbox path integrity (2026-12-26):** persisted and portable evidence validators now enforce canonical sandbox-relative watcher roots and file paths, and require the file to be the watched target or beneath its watched directory. This blocks inconsistent source/path attribution in ledger records but does not authenticate evidence provenance or establish lossless delivery. No import/replay/repair was added. Source commit `0f8add75c51b3a5ac505e1911d4b988b442ed29e`; untested.

**Watcher outbox timestamp integrity (2026-12-26):** local ledger and portable export validation now bound creation, review and export timestamps to exact non-boolean signed 64-bit nanosecond integers; review time must be at or after creation. This prevents unbounded integer values in imported evidence documents and keeps both validation paths aligned. No import/replay/repair was introduced. Source commit `dc4b4183fd0e177ac3b836b7a22404b35ce9ed5a`; untested.

**2026-12-26 P3 watcher persistence revision bounds — implemented, untested:** checkpoint and outbox persisted revisions, portable outbox `source_revision`, and both save-side revision increments now enforce exact non-boolean signed 64-bit bounds. This prevents oversized JSON integers from being accepted as local or exported evidence and prevents revision overflow when writing new state. Invalid evidence fails closed; no repair, replay, import or pruning. No tests/builds/compilation/browser checks were run. Code commit: 7b7981eff2b43d6ad5e9469e96d2c68ab2247739.

**2026-12-26 P3 watcher atomic-replacement failure semantics — implemented, untested:** checkpoint/outbox save paths now advance their in-memory revision immediately after atomic pathname replacement, before directory fsync. Outbox pending creation, admission receipt and unknown-outcome review roll back only when replacement did not advance the revision; if directory fsync fails after replacement, the visible in-memory record is retained and the operation still reports failure/ambiguous durability. This prevents the running process from forgetting a ledger transition that may already be visible and then reusing the prior revision. It does not claim crash durability after a failed directory fsync, exactly-once delivery or safe replay. No tests/builds/compilation/browser checks were run. Code commits: `c860778adbd71f4567fd6cc7d9c91681ca10f7cb`, `15c3b3403a8152a6948418a414688cfdd131ee98`.

**2026-12-26 P3 watcher state-directory trust boundary — implemented, untested:** the watcher checkpoint, outbox and process lock now require a symlink-free absolute ancestor chain and a runtime-owned, non-group/world-writable final state directory, verified through descriptor-relative opens and a final pathname identity check. This supplements no-follow/private-file validation and atomic replacement. Residual privileged filesystem races remain; no tests/builds/compilation/browser checks were run. Code commit: 1f8da50272bf1b83018d5b16daf0e865aea279c0.
**2026-12-26 watcher state-path hardening:** state directory validation now rejects symlink components and unsafe writable ancestors, permitting sticky-bit protected ancestors such as standard temporary directories. The leaf directory must be runtime-owned and not group/world writable. Checkpoint, outbox and process-lock operations revalidate this boundary. This narrows path replacement exposure but is not a defense against privileged concurrent filesystem changes; implementation remains untested. Code commit: 18b31c93c9975f7f2c2731576383c76c1ee62276.

**2026-12-26 watcher contract hardening:** checkpoint and outbox save operations repeat state-directory ancestor validation after temporary-file write/fsync and directly before atomic replacement. This detects a parent-path change during the write window. The operation still uses pathname-based `os.replace`, so a narrow TOCTOU interval remains between final validation and replacement; descriptor-relative replacement is a future hardening item. Change is untested.

**2026-12-26 watcher contract hardening:** checkpoint and outbox saves now pin the validated state directory and perform temporary-file lookup, atomic replacement and directory fsync relative to that descriptor. This removes the previous final-validation-to-`os.replace` pathname race. Required descriptor-relative filesystem operations are checked; unsupported platforms fail closed. Change is untested.

### Command Cooldown — contract-gated

The archived Core reference defines a selected Commands parameter and seven values: `command`, `commandId`, `commandSource`, `commandType`, `cooldownLeft`, `globalCooldownLeft`, and `userCooldownLeft`. Current native `chat.command` matches a message token only. The separate Streamer.bot `Command.Triggered` observer resolves command resource identity, but the inspected event contract does not establish cooldown remaining values or an authoritative cooldown-state API. Event-reaction cooldowns are unrelated and must not be repurposed. Implementation is blocked until ownership is chosen (provider-owned vs native-owned) and the corresponding source of truth, selection model, per-user identity key, expiry/reset and persistence semantics are specified. This is now an explicit Core gap rather than an assumed extension of chat command matching.


**Native timer lifecycle hardening (2026-12-26):** timer scheduler shutdown now rejects boolean, non-numeric, non-finite and negative timeout arguments before thread join; valid finite values retain the established 0–5 second clamp. This is input validation only and does not change interval cadence, first-fire delay, overlap suppression, missed-tick policy or restart behavior. Code commit: 304e9044b069ae276733aa854b6a9421c0b09033. Tests/builds remain deferred.


**2026-12-26 P3 native timer shutdown integer-boundary correction — implemented, untested:** `NativeActionTimerScheduler.stop()` now checks finiteness only for float inputs and validates non-negativity without converting arbitrary-precision integers to float. This prevents a very large non-negative integer timeout from raising `OverflowError`; the existing 0–5 second join clamp remains authoritative. Boolean and non-numeric inputs remain rejected, as do non-finite floats and negative values. Code commit: `5d9fe625e8ec9b08f384283bb3cb0cb55df7c31a`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 shutdown timeout integer-boundary audit — implemented, untested:** extended the arbitrary-precision integer timeout correction to the remaining runtime shutdown path. `NativeActionFileTailScheduler.stop()` now validates timeout type, finiteness for floats and non-negativity before joining; `ActionService.shutdown()` and `ActionQueueScheduler.shutdown()` no longer convert accepted integers to float before applying their existing 2/5/30-second clamps. This prevents huge non-negative integer timeouts from raising `OverflowError` during shutdown while retaining rejection of booleans, non-numeric values, negative values and non-finite floats. Code commits: `345a631c56c40627534465de2ce23be6bcdfd407`, `d629d74fc96c33755724a70a08ae0a1e0495cf88`, `59f10942492d41a273fda10514cf7d21d108df50`, `d5aab4447dc2434ccd6483d49bb89eb7442e9a6c`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 scheduled-backup worker lifecycle — implemented, untested:** `backup_scheduler.py` now owns a persistent stop event rather than creating a fresh, unobservable event for each 60-second wait. `stop_backup_scheduler(timeout=5.0)` requests shutdown, wakes an idle worker immediately, joins with a bounded 0.1–30 second timeout, and reports `False` if an in-progress archive has not finished by the deadline. The live thread reference is retained on timeout so a second worker cannot be started concurrently; a later stop can complete cleanup. Starting a stopped scheduler clears the stop event. The webapp registers the stop function with `atexit` after starting the scheduler. Active backup creation/pruning is not forcibly interrupted, and process-exit shutdown remains bounded rather than guaranteeing an in-progress backup completes. Code commits: `febc06d333513826e349402ba7fead5bfcf844b8`, `b5f58941943fc8f13df768a01c8f8602afaf1e80`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 scheduled-backup metadata crash durability — implemented, untested:** `backup_scheduler._write()` now applies mode `0600` before syncing the temporary schedule file, atomically replaces the target, then opens and fsyncs the containing directory so the rename is included in the durability boundary. A failure after replacement is surfaced as an explicit ambiguous-durability `RuntimeError`; cleanup is attempted only before replacement, and callers are instructed to reload before retrying rather than assuming the old schedule remains installed. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 scheduled-backup metadata parser hardening — implemented, untested:** `backup_scheduler._read_schedule()` now rejects duplicate object keys and non-standard JSON numeric constants (`NaN`, `Infinity`, `-Infinity`) instead of silently accepting Python's permissive JSON extensions or last-key-wins ambiguity. The parser uses a dedicated duplicate-key object hook and explicit constant rejection before the existing exact schema/type validation. Code commit: `6cc1a9a01ee51b2e8a3daa6dd9f6d10913457750`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 backup archive manifest parser hardening — implemented, untested:** `backup_manager._validate_archive()` now parses manifests with duplicate-object-key rejection and rejects non-standard JSON numeric constants (`NaN`, `Infinity`, `-Infinity`). This prevents ambiguous last-key-wins metadata and Python-specific numeric extensions from influencing archive scope, schema and file-record validation. The scheduled-backup metadata parser received the same strict JSON treatment in code commit `6cc1a9a01ee51b2e8a3daa6dd9f6d10913457750`. Code commit: `fbaa2f743bf623735a4e781233962d40913554c6`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 compressed backup archive size bound — implemented, untested:** `backup_manager._validate_archive()` now checks the byte length of its seekable input before opening the gzip tar stream and rejects archives larger than a conservative cap derived from the maximum uncompressed payload, manifest limit, bounded tar headers and gzip overhead. This bounds compressed input consumption as well as existing member-count, manifest-size and uncompressed-content limits. The check runs on the same pinned file object used for archive validation/restore. Code commit: `a0e3d8965972cedec00ec682617a249a3ebda657`. No tests/builds/compilation/browser checks were run.


**2026-12-26 P3 backup archive size-cap compatibility adjustment — implemented, untested:** the compressed-size cap now budgets up to three tar header blocks per file (including extended/PAX metadata) plus fixed trailer/manifest overhead, avoiding an unnecessarily tight one-header-per-entry assumption while retaining a finite input bound. Code commit: `d0e6a3346e302fb290885c8b438790fe3358313b`.


**2026-12-26 P3 backup archive publication durability — implemented, untested:** `create_backup()` now fsyncs the completed temporary archive inode before publishing it with atomic replacement, then fsyncs the backup directory so the final filename is included in the durability boundary. If the directory cannot be opened/synced after replacement, the operation reports an explicit ambiguous-publication error and instructs the caller to reload the backup list before retrying; it does not claim the archive was absent. Pre-publication failures still remove the temporary file. No tests/builds/compilation/browser checks were run. Code commit: `8b8e9dc567facb5799816a9dfad63a9613812116`.


**2026-12-26 P3 backup publication directory identity check — implemented, untested:** the post-publication directory durability step now opens the backup directory with no-follow semantics where supported, compares the opened descriptor's device/inode with a no-follow stat of the configured pathname, and fsyncs only after confirming both identify the same directory. This detects a directory substitution before the durability confirmation; it does not make the earlier pathname-based temporary creation/replacement fully descriptor-relative. Ambiguous post-replacement failures remain explicit. Code commit: `807cdda14544f986d36ee826832fc1ef3af1c7c9`. No tests/builds/compilation/browser checks were run.

2026-12-26 adjacent runtime hardening note: application-data backup archive creation now pins the backup directory descriptor and performs temporary creation, replacement, cleanup and directory fsync relative to that descriptor. This is not a Core trigger parity item. Restore staging/rollback remains path-based and is still an independent durability/race review item. Implementation commit: `72e791704390fc25dd5bbcab7068f34744c83207`; untested by instruction.

**2026-12-26 P3 backup publication capability-probe correction — implemented, untested:** the descriptor-relative capability gate now checks `os.rename` (the capability advertised by CPython for the shared `rename`/`replace` dirfd implementation) while continuing to invoke `os.replace` with `src_dir_fd` and `dst_dir_fd`. This avoids falsely rejecting supported platforms because `os.replace` itself is not listed in `os.supports_dir_fd`. Code commit: `e5ac8b2db03f0f247f10658b81ba66ec7ed14707`.

**2026-12-26 P3 restore transaction directory pinning and durability — implemented, untested:** `restore_backup()` now opens and identity-checks the application-data, staging and rollback directories before transaction moves. Top-level moves into rollback, installation from staging and rollback restoration use descriptor-relative `os.replace` calls instead of resolving those directory paths for each rename. The transaction fsyncs rollback, staging and application-data directory descriptors before declaring commit; if rollback moves succeed after an error, it fsyncs both affected directories and reports an explicit ambiguous-durability error if that confirmation fails. Nested staging extraction, symlink inventory, installed-entry cleanup and recursive stage/rollback cleanup still contain pathname-based operations and remain follow-up hardening. Code commits: `3ac0a49bb2c8bf191fbd6e69a923ffa8abc54608`, `1a36a9f801fef08ff8dd7bff28abc2a8828a4203`. No tests/builds/compilation/browser checks were run.


**2026-12-26 backup restore transaction safety correction — implemented, untested:** restore preflights the required descriptor-relative filesystem capabilities and fails closed before checkpoint creation if unavailable. Its pre-mutation exception path no longer fsyncs invalid directory descriptors; rollback/data durability checks run only after original entries have moved. This is operational backup/restore hardening and does not change any Core trigger contract. Nested extraction, symlink inventory and installed-entry cleanup remain pathname-based follow-up work. Code commit: `0afb3f141f501e3c22490fd154db6bd2e2811c96`. Tests/builds remain deferred.


**2026-12-26 backup restore staging extraction hardening — implemented, untested:** archive extraction now resolves each nested staging directory through pinned descriptors and no-follow opens; directory creation, file creation and failure cleanup are descriptor-relative. Extracted files receive descriptor-applied private permissions, and file plus parent directory metadata are fsynced. Required mkdir/unlink dirfd capabilities are checked before restore begins. This is operational restore hardening, not a Core trigger contract change. Symlink inventory, installed-entry cleanup and recursive transaction-directory cleanup remain pathname-based. Code commits: `3445dba5f6028a9c3d5bd7f239fb8f7c70dff3c5`, `7c34fe9522ef2a7776137384adcd309d931a73ec`. Tests/builds remain deferred.


**2026-12-26 backup restore filesystem hardening — implemented, untested:** restore's pre-mutation symlink inventory now uses the pinned application-data descriptor, no-follow child opens and inode identity checks, with explicit traversal bounds. Failed-install cleanup removes transaction-installed entries through descriptor-relative no-follow operations. If cleanup is incomplete, rollback is not attempted over a partial installation and original data is retained in the recovery directory. This is operational restore safety work and does not change Core trigger contracts. Remaining pathname-based restore work includes transaction-directory cleanup and rollback diagnostics. Commits: `2c365f47057e524c19c0607b6269c554f6e7cb6`, `08063c11e6f5e9bc8b16936c0829cc8cf94d0c0d`. Tests/builds remain deferred.


**2026-12-26 backup restore transaction cleanup hardening — implemented, untested:** restore now enumerates top-level entries and reports remaining rollback names through pinned directory descriptors. Recursive stage and committed rollback cleanup uses bounded no-follow descriptor-relative traversal with child-directory identity checks; unlink/rmdir and empty transaction-directory removal are descriptor-relative. Post-commit cleanup/fsync failures are surfaced as ambiguous cleanup after commit, and surviving rollback data is retained. The early setup-failure cleanup before transaction descriptors are established remains best-effort pathname cleanup. This is operational restore safety work and does not change Core trigger contracts. Commits: `ce8bf7effef4663d41fe122d95cfdd156670d6a8`, `fed73135cc8859ab940bb1801bf2dca08cbcbc34`. Tests/builds remain deferred.

**Backup retention directory identity (2026-12-26):** scheduled backup pruning now verifies that its pinned no-follow backup-directory descriptor still matches the configured directory pathname before deleting retained archives. This is operational backup integrity only; no Core trigger contract change. Descriptor-relative deletion remains, with an unavoidable narrow stat-to-unlink race. Source-level only; acceptance unverified.

**Backup retention candidate identity (2026-12-26):** scheduled pruning now opens each candidate relative to the pinned backup-directory descriptor, requires a regular file, and checks its device/inode against a no-follow stat of the directory entry before unlink. Unsafe or substituted candidates are preserved. This is operational backup integrity only; no Core trigger contract change. The final stat-to-unlink race remains; source-level only, acceptance unverified.

**Backup retention inventory completeness (2026-12-26):** scheduled pruning now refuses to run when any archive-pattern entry in the pinned backup directory is absent from the verified archive inventory. This avoids pruning valid older archives based on a partial listing that silently omitted corrupt/unreadable candidates. Operational backup integrity only; no Core trigger contract change. Source-level only; acceptance unverified.

**Backup retention candidate identity continuity (2026-12-26):** retention now binds archive names to device/inode identities captured from the pinned backup directory before the content-validation pass. Deletion requires the candidate descriptor to retain that identity and match a fresh no-follow name stat; the configured directory path is rechecked after validation. This closes the validation-to-open substitution window for same-name archive replacements, while the final name-based unlink retains a narrow race. Operational backup integrity only; no Core trigger contract change. Source-level only; acceptance unverified.

**Backup retention archive stability check (2026-12-26):** retention candidate metadata now includes device/inode/size/mtime/ctime captured before validation and rechecked against both the opened descriptor and fresh no-follow name metadata before deletion. This detects observed in-place modification during validation as well as replacement. It does not provide an immutable snapshot or eliminate the final name-based unlink race. Operational backup integrity only; no Core trigger contract change. Source-level only; acceptance unverified.


2026-12-26 P3 backup source descendant-symlink traversal hardening — implemented, untested: backup creation now opens each inventoried source file by walking its relative components from the application-data root using pinned directory descriptors and no-follow opens. Intermediate directory symlinks are no longer followed when opening a source for archiving; the final file remains bound to the previously inventoried device/inode and its descriptor metadata/byte count are checked after reading. This narrows the prior gap where a no-follow open of the final filename could still follow a substituted intermediate parent symlink. The application-data root itself is opened as the traversal anchor; no filesystem-wide atomic snapshot is claimed. Code commit: `2a561d4e9efd11dab8566f9f68b820717e96efb7`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup source-root identity verification — implemented, untested: descriptor-relative backup source traversal now compares the opened application-data root descriptor with a no-follow stat of the configured root before walking source components. If the root pathname was substituted or detached during opening, source access fails closed rather than treating an unexpected directory as the backup root. This is a race-detection check, not an atomic filesystem snapshot. Code commit: `889884426d5cf55cfc1d8e0c0a9cd4e41ee9bccb`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup compressed-output bound — implemented, untested: archive creation now wraps the temporary archive stream with a bounded writer that checks the compressed output position before every write and rejects any write that would exceed `_MAX_ARCHIVE_BYTES`. Previously the limit was enforced only when validating the completed temporary archive, allowing an oversized compressed archive to consume disk space before rejection. The existing pre-publication archive validation and fsync remain. This is a hard output bound, not a guarantee of available disk space. Code commit: `d1865834c1b3ab039665d8abe04346ae8c3a0331`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 backup enumeration-root identity continuity — implemented, untested: `_source_files()` now captures the device/inode identity of the root directory descriptor yielded by `os.fwalk()` and verifies it against a no-follow stat of the configured application-data path. Each inventoried file carries that root identity forward; `_open_source_file()` requires its newly pinned root descriptor to match the exact root used during enumeration, in addition to the current pathname check. This prevents a root-directory replacement between inventory and per-file opening from silently mixing files from different trees. It remains race detection rather than a filesystem-wide atomic snapshot. Code commit: `e3d7ab7aefb9070f26bcfbf1266ee5e6b75d0786`. No tests/builds/compilation/browser checks were run.

2026-12-26 P3 temporary backup archive identity continuity — implemented, untested: backup creation now captures the exclusive temporary archive's device/inode identity immediately after creation and requires it to remain a singly-linked regular file. After writing and validation, the open descriptor is rechecked, and the temporary directory entry must still name that exact inode before atomic publication. Failure cleanup also unlinks the temporary name only when a fresh no-follow stat still identifies the original singly-linked temporary file, avoiding deletion of a substituted entry. A narrow check-to-rename/unlink race remains because these operations act on names. Code commit: `32b427c39e6ce3eef64686e2dcb4ed43a30c2497`. No tests/builds/compilation/browser checks were run.