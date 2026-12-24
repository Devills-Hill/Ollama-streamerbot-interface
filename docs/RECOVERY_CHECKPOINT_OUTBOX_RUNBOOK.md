# Recovery checkpoint outbox operator runbook

This runbook covers the **external recovery-checkpoint delivery outbox** used by the native Actions invocation-recovery audit. It does not back up or restore the invocation journal, the independent recovery-audit hash chain, the action definitions, or the rest of the application data.

The outbox contains at most one pending checkpoint, plus bounded delivered/exhausted delivery history. A checkpoint is a reference to a sequence and hash-chain head; it is not the audit log itself.

## Safety rules

1. Preserve evidence before attempting repair. Never delete, truncate, rename over, or hand-edit an outbox or an evidence file as a first response.
2. Keep at least one exported backup outside the application data volume. A backup stored only under /data is not an independent backup.
3. Do not treat a successful HTTP response as proof that the receiver durably retained a checkpoint. Verify retention at the receiver.
4. Restoring an outbox does not restore the recovery-audit chain and does not replay user actions. It can resume delivery of the restored pending checkpoint after process restart.
5. Delivery is at-least-once across crash/timeout boundaries. The receiver should deduplicate checkpoints using the checkpoint's stable checkpoint_id (and validate the HMAC) because a process can stop after the receiver accepts a request but before the local outbox records success.
6. Never share the webhook secret, environment file, bearer token, or full application data archive in an issue or public support request.

**Single-writer ownership:** The outbox is a single-process component. A lifetime advisory lock (`recovery-checkpoint-outbox.lock`) is held while the process owns the outbox. A second process fails closed; its dashboard reports `process_lock_unavailable`, and unavailable-outbox restore is disabled. Do not delete the lock file to clear a conflict: stop the owning process cleanly and then restart. The lock file is deliberately retained so concurrent processes cannot lock different inodes.

## 1. Check current state

1. Open **Actions → History → Invocation journal recovery audit**.
2. Review the recovery-audit integrity and write state first. If the local audit chain is damaged or unavailable, stop and preserve it separately; an outbox checkpoint cannot repair the audit chain.
3. Review **checkpoint delivery**:
   - **Outbox healthy** means the local outbox document passed startup validation.
   - **Pending** shows the queued checkpoint and attempt/backoff information.
   - **Exhausted** means the bounded automatic attempt cycle ended. Use the explicit dead-letter requeue control only after checking the receiver and confirming the reason for failure.
   - **Outbox unavailable** means the application refused to use the on-disk outbox. Do not assume it is empty.
   - **Restart required** after restore means the current process deliberately holds restored pending delivery. Restart the backend before expecting delivery to resume.
4. Review the **Preserved pre-restore outbox evidence** inventory. Entries are metadata-only, unverified forensic copies. The application does not open, promote, modify or delete them.

## 2. Export a backup

When the outbox is healthy:

1. In the outbox backup & restore panel, choose **Export outbox backup**.
2. Save the downloaded recovery-checkpoint-outbox-backup.json outside the host/container data volume. Use a protected location with access controls and an independent backup policy.
3. Record the backup file's SHA-256 using your operating system's trusted checksum utility, and record when and where it was exported. Keep that checksum separately from the file.
4. Do not edit the JSON. The export contains a checksum of the canonical outbox document and a backup identifier; changing fields invalidates verification.

A backup includes the pending checkpoint (if any), the persisted revision, and retained delivery history. It does not contain the webhook URL or HMAC secret.

## 3. Preview and restore a healthy outbox

Use this when the active outbox is readable and healthy, but you need to restore a previously exported outbox state.

1. Confirm the selected backup is the intended file and compare its separately recorded SHA-256.
2. Paste the complete JSON into the dashboard's **Outbox backup JSON** field.
3. Choose **Validate & preview restore**.
4. Review the preview:
   - backup identifier and restore document checksum;
   - active and backup revisions;
   - whether each contains a pending checkpoint;
   - retained delivered/exhausted history counts;
   - replayed: false.
5. If the active state changed since the preview, the restore is rejected. Reload the current state and create a fresh preview; do not retry with a stale preview.
6. Choose **Restore validated outbox** and read the browser confirmation carefully.
7. On success, record the displayed active-evidence filename and SHA-256 when an active file existed. If the active outbox file did not yet exist, there is no pre-restore file to preserve. Otherwise, the exact pre-restore active bytes are preserved in the private /data/recovery-checkpoint-outbox-recovery/ directory before replacement.
8. The restored pending item is held until process restart. Restart only the backend service using the deployment's normal service procedure (for the standard Compose deployment: docker compose restart backend), then reopen the dashboard.
9. Verify the outbox is healthy, check the pending/history state, and confirm the receiver has the expected checkpoint. The worker retries due items in the background when webhook delivery is configured.

The restore preview is bound to the exact backup and active outbox fingerprint. A stale preview, malformed backup, in-flight network delivery, or failed evidence/durability operation must stop the restore.

## 4. If the outbox is unavailable or restore durability is uncertain

The dashboard remains available when outbox startup validation fails. A new fail-closed recovery path can install a validated external backup over an unavailable outbox without first parsing, truncating or deleting the damaged source.

1. Confirm the outbox status is **unavailable**, not merely **degraded** after an uncertain restore. A degraded in-process restore must be handled by preserving evidence and restarting/validating the process; do not run a second restore in that same process.
2. Preserve a complete copy of the application data volume before changing anything where practical. In particular, retain:
   - recovery-checkpoint-outbox.json (if present);
   - the entire recovery-checkpoint-outbox-recovery/ directory;
   - the external exported JSON backup;
   - the recovery-audit chain file invocation-recovery-audit.jsonl.
3. Store the copy on separate protected storage. Record file sizes, timestamps and SHA-256 fingerprints. Keep originals untouched.
4. In the dashboard, paste the previously exported outbox JSON into **Outbox backup JSON** and choose **Validate & preview restore**. The preview identifies the active state as unavailable and displays the raw active-file fingerprint/size when a regular, bounded file can be read safely.
5. Review the backup revision, pending checkpoint, retained history, and active-file fingerprint. Confirm the backup checksum independently against the separately retained checksum if available.
6. Choose **Restore validated outbox** and confirm the exact browser prompt. The API's confirmation token is RESTORE_VALIDATED_CHECKPOINT_OUTBOX; the dashboard supplies it only after the explicit confirmation dialog. Before replacement, the application re-reads the active file and rejects stale changes; if an active regular file exists, its exact bytes are copied into a private mode-0600 evidence file and the evidence directory is synchronized before atomic replacement. The active parent directory is opened without following a final-component symlink and held by descriptor through evidence creation, temporary-file creation, atomic replacement and directory synchronization. Its path is rechecked against the pinned directory identity before and after installation; a detected substitution makes the live sentinel degraded and requires fresh-process validation. The recovery directory is separately opened without following symlinks. Symlinks, non-regular files, oversized files, permissive files/directories and changing sources are rejected.
7. A successful response reports the evidence filename and SHA-256, or explicitly says no active file existed. The current process remains in a restored/restart-required state: it does not send the pending checkpoint. Restart the backend service using the normal deployment procedure (for the standard Compose deployment: docker compose restart backend).
8. After restart, verify the outbox reports healthy, inspect pending/history state and confirm the receiver has the expected checkpoint. The startup worker may retry the restored pending checkpoint when webhook delivery is configured.

If preview or restore returns an error, do not bypass the checks or manually overwrite the active file. Preserve the source, any evidence file already created, the backup and safe diagnostic details. If the dashboard reports **degraded** or uncertain replacement durability, treat the active file as indeterminate; retain both active bytes and forensic evidence and restart only after preserving the data volume. A fresh process must validate the on-disk outbox before delivery resumes.

If no external outbox backup exists, retain the original file and evidence for forensic recovery. The latest checkpoint may be regenerated from a healthy local recovery-audit chain, but that does not reconstruct the lost delivery history.

## 5. Verify the external receiver

The webhook request carries a canonical JSON body and an X-Invocation-Checkpoint-Signature: sha256=<hex> HMAC-SHA256 header. The receiver must verify the signature against the exact raw request bytes with a constant-time comparison and the configured secret.

The receiver should store each checkpoint append-only and idempotently by checkpoint_id. Repeated delivery of the same checkpoint is expected after timeout, process restart, or uncertain acknowledgement. A successful 2xx response should be returned only after the receiver has committed the checkpoint according to its own durability policy.

**Cryptographic trust boundary:** HMAC-SHA256 uses a shared secret. It authenticates a request to a receiver that knows that secret, but it is not a public-key signature, does not provide non-repudiation, and cannot independently prove to a third party which party created a checkpoint because both sender and receiver possess the verification secret. Protect and rotate the secret out of band. The receiver's append-only, monotonic checkpoint history and independently retained head fingerprints provide the current external continuity control. If independently verifiable authorship or non-repudiation becomes a requirement, add a separately managed asymmetric signing key and key-rotation/recovery procedure; do not describe the current HMAC as a digital signature.

Compare the received checkpoint's sequence and head hash with the dashboard's exported recovery-audit checkpoint. A later sequence is a newer chain head; it does not invalidate a previously retained matching prefix. Keep an external copy of the checkpoint/head fingerprint so a local chain suffix truncation can be detected.

## 6. Routine retention

- Export an outbox backup before planned restore/migration work and after a meaningful recovery operation.
- Retain external recovery-audit checkpoints independently of outbox backups.
- Keep the private recovery directory and its evidence files until the incident is closed and the evidence has been copied to independent storage.
- The outbox retains at most 100 terminal delivery-history entries. A backup includes only the currently retained entries; older entries already evicted cannot be reconstructed from a later backup. Export regularly (and before high-volume periods or planned maintenance) if longer local retention is required. The export is a point-in-time snapshot, not an append-only lifetime archive.
- Test backup download, receiver verification and restore on a non-production copy before relying on the procedure during an incident.

## Current implementation boundaries

- Outbox backup export/restore APIs and dashboard controls are authenticated and origin-checked; request bodies are bounded.
- Restore confirmation is exact and preview-bound. It preserves the exact active file bytes before replacement and requires restart before delivery resumes. If the API reports `replacement_visible: true` and `durability_confirmed: false`, the atomic replacement occurred but parent-directory durability was not confirmed: keep the application stopped, preserve the active backup and evidence, verify the mounted filesystem, and only then start a fresh process. A 503 with `replacement_visible: false` is a pre-install failure; the active file was not intentionally replaced.
- The startup evidence inventory is read-only and metadata-only. It is not a checksum verification mechanism; the unavailable-outbox restore flow creates new evidence from the active bytes before replacement.
- Tests are present in the repository, but deployment filesystem durability, receiver idempotency and end-to-end restart acceptance must still be exercised in the target environment.


## Remote acceptance with failed local acknowledgement

Webhook delivery is at-least-once, not exactly-once. A receiver can accept a checkpoint while the local process fails to persist the delivered acknowledgement. In that case the outbox becomes storage-degraded and stops further delivery in that process, but the last durable outbox document may still show the checkpoint as pending. After storage inspection and restart, that checkpoint may be sent again. The receiver must treat the immutable `checkpoint_id` as its idempotency key and deduplicate repeated deliveries. Do not interpret a local persistence error as proof that the receiver rejected the checkpoint.


## Receiver acknowledgement contract

A successful HTTP status alone is not sufficient to mark a checkpoint delivered. The sender now includes the immutable checkpoint identifier in the `Idempotency-Key` request header, alongside the signed canonical checkpoint payload. A receiver must:

1. Verify the HMAC signature over the exact request body and validate the checkpoint schema.
2. Use `checkpoint.checkpoint_id` (and verify it matches `Idempotency-Key`) as a durable idempotency key.
3. Atomically persist or otherwise durably accept the checkpoint before acknowledging it.
4. Return a 2xx response with `X-Invocation-Checkpoint-Ack: <checkpoint_id>` only after that durable acceptance is complete.
5. For a duplicate delivery with the same identifier and identical content, return the same acknowledgement without applying the checkpoint twice. Reject reuse of an identifier with different content.

The sender treats a missing or mismatched acknowledgement as a failed delivery and retries within the outbox's bounded retry policy. This is a stronger acknowledgement contract, but it does not create exactly-once network delivery: the receiver must implement durable deduplication, and an acknowledgement lost in transit can still cause a duplicate request.


## Receiver sequence and chain-head monotonicity

The receiver must maintain a durable latest accepted pair of `(sequence, head)`, in addition to its idempotency records. Apply these rules atomically with checkpoint acceptance:

1. If the incoming sequence is lower than the durable latest sequence, reject it as stale. Never replace or roll back the latest accepted head.
2. If the sequence equals the latest sequence and the head matches, treat it as the same logical chain checkpoint. Return the acknowledgement for the incoming `checkpoint_id` only after confirming the existing durable record. The `created_at` field participates in the checkpoint ID, so a fresh export of an unchanged audit head can have a different ID.
3. If the sequence equals the latest sequence but the head differs, reject it as a fork/integrity conflict and raise an operator-visible alert. Do not acknowledge it as an ordinary duplicate.
4. If the incoming sequence is greater, validate and durably append/accept it, then atomically advance the latest pair. Sequence gaps are permitted: the local outbox intentionally coalesces pending checkpoints, so the receiver must not require every intermediate sequence.
5. For a previously seen `checkpoint_id`, identical content receives the same acknowledgement; reuse of that ID with different content is rejected.

The acknowledgement remains `X-Invocation-Checkpoint-Ack: <incoming checkpoint_id>`. A matching acknowledgement proves only that the receiver claims to have durably accepted that exact checkpoint identifier. It does not by itself prove monotonicity; monotonic sequence/head enforcement is a receiver responsibility and must be verified independently. Preserve the receiver's accepted checkpoint history and latest pair across restarts.

The sender also prevents stale enqueue/requeue locally and treats a regenerated checkpoint with the same sequence and head as already represented. These protections reduce accidental regression but cannot protect against a receiver that ignores the monotonicity contract.

## Startup validation against the local audit chain

Before the checkpoint delivery worker starts, the application verifies every retained outbox checkpoint (pending, delivered and exhausted) against the current local recovery-audit hash chain. A checkpoint must match an actual prefix of that chain. If any retained checkpoint is ahead of the local chain, belongs to a different chain, or cannot be verified because the audit store is unavailable, the outbox enters a checkpoint-integrity-degraded state and delivery is blocked. Do not clear the warning by deleting the outbox or editing checkpoint fields; preserve the outbox and audit evidence and investigate the mismatch.

After successful verification, the application enqueues the newest local audit head before starting the worker. This ensures a valid older pending prefix is superseded by the latest local checkpoint before any network request can begin. Restored pending checkpoints are never delivered before this startup check. The validation is repeated on every fresh process start; a successful earlier restore preview alone is not sufficient proof that the checkpoint still matches the active audit chain.

## Independent local recovery-chain anchor

The application maintains a separate monotonic checkpoint anchor in `recovery-audit-checkpoint-anchor.json`. This is intentionally separate from both `invocation-recovery-audit.jsonl` and `recovery-checkpoint-outbox.json`. A successful receiver acknowledgement advances the anchor only after the checkpoint has been verified against the active local audit chain. The application also verifies the pinned anchor before starting external delivery. A local audit restore that moves behind or forks from the pinned sequence is therefore blocked even if the restored audit file is internally hash-chain consistent.

To establish or refresh an anchor from a checkpoint retained outside the application:
1. Obtain the checkpoint JSON from a previously trusted receiver/export or from an operator-held copy. Do not treat a checkpoint freshly generated by the suspect local audit file as an independent trust anchor.
2. Paste the checkpoint into Actions → History → Invocation recovery audit.
3. Use **Verify external checkpoint** first. It must match the local chain at its recorded sequence.
4. Use **Pin as trusted anchor** only after confirming the checkpoint came from the trusted external copy. The operation requires a separate confirmation and refuses sequence rollback or a same-sequence fork.
5. Keep a copy of the checkpoint outside the application data directory. The local anchor is a continuity control, not a cryptographic signature or protection against an attacker who can replace all application files.

If the anchor does not match at startup, delivery is blocked and the outbox is marked checkpoint-integrity-degraded. Preserve the audit file, outbox, anchor and external checkpoint before recovery. Do not delete the anchor to make a restored chain appear healthy. A deliberate migration to a new chain requires a separately retained trusted checkpoint and explicit operator review; never silently reset the anchor.


## Damaged local recovery-chain anchor

The trusted local anchor is stored separately at `recovery-audit-checkpoint-anchor.json`. If it is malformed, unsafe or unavailable, checkpoint delivery remains blocked. On startup, the application attempts a bounded, read-only preservation of the original bytes into the private `recovery-audit-anchor-recovery` directory. A successful copy is mode 0600, synchronized before it is reported, and accompanied by a SHA-256 fingerprint. The source anchor is never renamed, truncated, repaired or deleted by this operation.

The dashboard reports whether evidence was preserved, the evidence filename, size and digest. Treat this copy as unverified forensic evidence only: it is not a trusted checkpoint, not a repair candidate and not authorization to reset the anchor. If preservation fails, make a separate filesystem-level copy of the original before any manual work. Retain the evidence and obtain the independently trusted external checkpoint; do not generate a replacement trust anchor from the suspect local audit chain. The operator-controlled anchor restore workflow is documented in the restoration section below.


### Operator-controlled anchor restoration

Anchor restoration is available only when the active anchor cannot be validated. It is not a way to move a healthy anchor backwards or replace it with a merely convenient checkpoint.

1. Preserve the damaged anchor using the dashboard's evidence diagnostics. Keep the evidence copy and its SHA-256 outside the application data directory.
2. Obtain a checkpoint from a previously trusted external receiver or independently retained operator copy. Do not use a checkpoint freshly exported from the suspect local audit file as the source of trust.
3. The checkpoint must verify against the **current local audit-chain head**, not merely an older prefix. If it is behind, from another chain, or malformed, restoration is refused.
4. Paste the checkpoint into Actions → History → Invocation recovery audit and select **Preview anchor recovery**. Review the sequence, head, active-file fingerprint and evidence requirement.
5. Confirm **Restore trusted anchor** only if the preview matches the intended external checkpoint. The preview identifier binds the checkpoint and current active-anchor bytes; any intervening file change invalidates it.
6. The application preserves the exact active anchor as private evidence before writing the new anchor. The replacement uses an exclusive temporary file, file synchronization, a pinned parent-directory descriptor, atomic replacement and directory synchronization.
7. Restart the backend before resuming checkpoint delivery. The restore endpoint does not publish checkpoints, execute actions or replay invocations.

If the current audit head does not match the independently trusted checkpoint, stop. Do not reset the audit chain or pin a new checkpoint generated from that suspect chain. Investigate the missing/divergent records and recover the audit chain first.


## Recovery audit-chain archive and restoration

The local recovery audit JSONL is the append-only record of invocation-recovery events. A checkpoint alone contains only a sequence and chain-head fingerprint; it cannot reconstruct missing records. Export the **complete recovery audit archive** regularly and retain it outside the application data directory, separately from the outbox backup and the external checkpoint. The archive is content-fingerprinted and every record's sequence, metadata, timestamp, previous hash and record hash is validated on import.

If startup detects a damaged audit chain, delivery is blocked. The application attempts to preserve the exact active file as private forensic evidence under recovery-audit-chain-recovery; it does not truncate or repair the original. The dashboard reports the evidence filename, size and SHA-256. A preserved damaged file is never treated as a recovery candidate.

To restore:

1. First ensure the separate trusted anchor file is healthy and its checkpoint is independently retained. If the anchor itself is unavailable, recover it first using the anchor restoration procedure above.
2. Obtain a complete archive exported from a previously healthy instance. Do not construct an archive from the damaged active file.
3. Supply the external checkpoint whose full content exactly matches the separately pinned anchor. The candidate archive must end exactly at that checkpoint's sequence and chain head. Records after the trusted checkpoint are not restored because they are not covered by the independent trust anchor.
4. In Actions → History → Invocation recovery audit, select the archive JSON file and provide the independently retained checkpoint in the checkpoint field. Preview the restore and review the archive digest, record count, trusted sequence and active-file fingerprint.
5. Confirm **Restore audit chain** only after reviewing the preview. The preview binds the archive digest, trusted checkpoint and exact active-file state. Any changed input or active file invalidates it.
6. The application preserves the active audit file as private evidence, writes the fully validated archive through an exclusive temporary file, fsyncs it, atomically replaces the active file using a pinned directory descriptor, and fsyncs the directory.
7. Keep the application stopped and restart the backend. No action invocation is replayed. Startup must validate the restored chain against the independent anchor before checkpoint delivery can resume.

If no archive contains the independently trusted checkpoint, do not pin a new checkpoint from the damaged chain and do not bypass the anchor. Preserve all available evidence and investigate the missing records. The external checkpoint proves a chain prefix; it does not contain the audit records needed to reconstruct that prefix.


## Coordinated audit, anchor and outbox recovery

These three files are one trust boundary, not three independent backups:

- The audit chain contains the append-only recovery records.
- The trusted anchor records the highest checkpoint durably acknowledged by the external receiver (or explicitly pinned by the operator).
- The outbox records pending, delivered and exhausted delivery attempts.

At startup, the application verifies every retained outbox checkpoint against the audit chain and cross-checks delivery history against the independent anchor before starting the publisher worker.

- A delivered outbox checkpoint newer than the anchor is an integrity conflict. Delivery remains blocked.
- A pending checkpoint older than the anchor is not silently discarded or retried. It is an inconsistent restored state and requires investigation.
- If the pending checkpoint exactly matches the anchor, the anchor proves that the receiver acknowledgement was durably recorded before a crash interrupted local outbox completion. Startup safely moves that exact pending record to delivered history and persists the reconciliation without another network send.
- A pending checkpoint newer than the anchor remains eligible for normal delivery after all three stores pass validation.

When restoring backups, preserve all three original files and their evidence first. Restore the audit chain only from a complete archive ending exactly at the independently trusted anchor. Restore the outbox from a validated backup only after comparing its pending and delivered entries with that same chain and anchor. Never restore an older anchor over a newer one, and never manually edit delivery states to clear a mismatch. If any component cannot be reconciled, keep delivery disabled and retain all evidence for investigation.


## Coordinated recovery preview (read-only)

Before attempting a multi-store recovery, prepare all three inputs:

1. A complete audit archive exported through the independently pinned checkpoint.
2. The exact checkpoint JSON currently recorded by the trusted anchor.
3. A validated outbox backup exported separately from the application data directory.

In Actions → History → Invocation recovery audit, load the audit archive, paste the external checkpoint into the checkpoint field, paste the outbox backup into the outbox backup field, and select **Preview coordinated recovery**.

The preview validates the archive's complete hash chain and exact trusted endpoint, confirms the supplied checkpoint matches the independently pinned anchor, validates every retained checkpoint in the proposed outbox backup against the archive, and inspects the active audit/outbox state. It blocks if an outbox checkpoint is newer than the proposed archive, if pending state is behind/forked from the anchor, if a pending item is in flight, or if any document is malformed or inconsistent.

A successful plan identifies whether the active audit chain can be kept or must be restored from the archive, confirms the anchor will remain unchanged, identifies whether the outbox backup differs from active state, and notes whether a pending checkpoint exactly matching the anchor must be reconciled as delivered without another network send. The preview runs under a consistent shared lock order across archive recovery, anchor, outbox and audit store, so its fingerprints describe one point-in-time state. The preview identifier binds all proposed inputs and active-state fingerprints.

**This is currently a read-only planning step, not an authorization to restore individual stores.** It does not replace any file, alter delivery state, start the publisher or replay actions. Do not treat a successful preview as permission to perform separate manual restores; coordinated apply must revalidate the same plan and active fingerprints before any replacement is enabled.


## Coordinated recovery apply and interrupted transactions

Only apply after the read-only coordinated preview reports "ready". Preserve independent copies of the audit archive, the externally retained checkpoint, the outbox backup, and the existing forensic evidence outside the application data directory.

Stop the runtime first and ensure there are no pending or running native Action jobs. The API refuses coordinated apply while the runtime is running or queue jobs remain active. Then select Apply coordinated recovery, review the component plan, confirm the browser prompt, and enter the exact phrase APPLY_COORDINATED_RECOVERY. The backend recomputes the complete preview under the shared lock order and rejects a stale preview before writing any transaction marker.

The backend then durably writes coordinated-recovery-transaction.json before changing either store and freezes further audit appends for this process. The trusted anchor is never replaced. A damaged audit chain is restored only from an archive ending exactly at that anchor. A healthy active outbox is always retained; the supplied backup is installed only when the active outbox is unavailable or integrity-degraded. Each component's existing restore routine preserves its active bytes as forensic evidence before its own atomic replacement.

**The two replacements are not one globally atomic filesystem transaction.** The durable transaction marker records progress. If the process crashes or either component fails after the marker is written, its status remains applying (or becomes unavailable if the marker itself cannot be read). Checkpoint delivery is blocked both in the current process and on subsequent startup. Do not delete or edit the marker, do not retry blindly, and do not restart normal operation. Preserve the audit chain, anchor, outbox, all evidence copies and the marker; inspect which component completed and resolve the remaining state deliberately.

On success the marker becomes completed, audit appends and checkpoint delivery remain blocked in the current process, and a backend restart is mandatory. On the next process start, the boot identifier proves that the restart boundary has been crossed; normal startup validation still verifies the audit chain, trusted anchor and all retained outbox checkpoints before delivery can start. No action invocation or checkpoint is replayed by coordinated apply.


When the proposed outbox backup contains a pending checkpoint newer than the trusted anchor, the preview accepts it only if the active audit chain is healthy and independently verifies that checkpoint. If the audit chain is damaged, checkpoints newer than the trusted archive endpoint cannot be proven and are rejected. Delivered history newer than the anchor is always an integrity conflict. This preserves legitimate pending work without weakening the delivered-checkpoint trust boundary.


## Inspecting an interrupted coordinated transaction

Before attempting any manual recovery after an interrupted coordinated apply, open the dashboard's **Interrupted transaction inspection** panel (or read the coordinated recovery inspection fields from the checkpoint delivery status API). The inspection is read-only. It reports the durable transaction marker, the last component progress values that were successfully recorded, whether the current audit chain still verifies against the pinned anchor, the current anchor status, and safe outbox health/ownership metadata.

A component recorded as not_started is deliberately not treated as proof that no replacement happened: a crash can occur after a component's atomic replacement but before its progress marker is durably advanced. The inspection therefore reports both recorded progress and current verification, but does not guess whether an ambiguous operation completed.

The inspection endpoint never resumes, repairs, acknowledges, edits or deletes a transaction. It never replays an action or sends a checkpoint. If disposition is operator_review_required or marker_unavailable, keep runtime and delivery stopped, export/preserve all available evidence, and compare the audit chain, anchor, outbox, component evidence files and marker with independently retained backups. Do not retry apply, remove the marker, or declare completion based only on the component progress field. A separate preview-bound resolution workflow is required before any interrupted transaction can be safely completed.


## Preview-bound resolution of an interrupted coordinated transaction

A transaction created by the current coordinated-apply implementation records immutable target fingerprints before the first component replacement: the archive digest, trusted checkpoint ID, original outbox backup document digest, intended installed outbox document digest, and whether the audit chain was to be retained or restored (including the exact retained-file fingerprint when applicable).

After a fresh backend process starts, select **Preview interrupted transaction resolution** and provide the exact original archive, checkpoint and outbox backup. The preview verifies that these inputs match the durable transaction targets, that the trusted anchor is unchanged, that the audit component matches its exact intended state, and that the active outbox document digest matches the intended installed state.

Only when both mutable components are proven to match those targets does the preview offer **Finalize verified transaction**. Finalization requires the exact phrase FINALIZE_COORDINATED_RECOVERY and a fresh matching resolution ID. It changes only the transaction marker to completed; it does not replace either store, edit the trusted anchor, retry a component, resume delivery, or replay an action. A further backend restart is mandatory before normal operation.

If either component is unavailable or does not match, resolution remains blocked. Do not retry the original apply or manually edit the marker. Preserve all component files and evidence; a component-specific recovery procedure must be designed and reviewed before any remaining replacement can be attempted. Legacy schema-1 markers have no immutable target fingerprints and cannot use this automated finalization path.


## Preview-bound continuation of one incomplete component

If interrupted-transaction inspection shows that exactly one mutable component does not match its immutable target, use **Preview single-component continuation** after a fresh backend process starts. Supply the same original audit archive, independently pinned checkpoint and outbox backup used for the original coordinated apply.

The preview is deliberately narrow:

- The trusted anchor must still match the original checkpoint.
- Exclusive outbox ownership must be held and no checkpoint delivery may be in flight.
- The archive, checkpoint and outbox backup must match the immutable transaction targets.
- If the original plan retained the audit chain, its exact recorded fingerprint must still match; this workflow will not replace a component originally designated keep-existing.
- If the original plan restored the audit chain, only that exact archive may be installed.
- The outbox can be restored from the supplied backup only when the original transaction explicitly targeted that backup's document digest.
- Exactly one component must be incomplete. If both differ, or the required replacement document is unavailable, continuation is blocked.

When ready, the dashboard identifies the one component eligible for repair. The operator must type CONTINUE_COORDINATED_RECOVERY. The backend rechecks the full preview under the component locks and replaces only that one component. It records the component progress but deliberately leaves the transaction applying. Runtime and queues must remain stopped.

After continuation, restart the backend. Then run **Preview interrupted transaction resolution** again. Finalization is allowed only after both components are independently proven to match their original targets; it changes only the transaction marker. If any write, evidence preservation or directory synchronization is uncertain, keep the application stopped and preserve every store and evidence file. Never retry a component merely because its progress marker was not advanced.


### Continuation crash-boundary behavior

The continuation is intentionally a two-file operation only at the logical workflow level; each component and the transaction marker are separately durable writes. There is no claim of filesystem-wide atomicity.

The regression suite injects failures at these boundaries:

- Component restore fails before replacement: the original component remains unchanged and the transaction marker remains at its prior progress state.
- Component replacement succeeds but marker publication fails before replacing the marker: after restart, the continuation preview compares actual component fingerprints with the immutable targets and reports the transaction already complete rather than restoring the component again.
- Marker publication succeeds but reports a subsequent synchronization uncertainty: the marker's visible component progress is retained; after restart, the preview independently verifies both component contents before allowing finalization.

If a continuation API reports a durability error, keep the application stopped. Do not retry the same component based only on the marker's progress field. Restart and run the read-only continuation or finalization preview against the original inputs; the actual audit and outbox contents, trusted anchor and immutable transaction targets determine the safe next step. These checks do not replace deployment-level power-loss testing on the target filesystem.


The API regression suite also exercises evidence-preservation failures through the confirmed continuation endpoint:

- Evidence-file fsync failure before component replacement returns HTTP 503 with restart-required and no-replay indicators; the active outbox and transaction progress remain unchanged.
- Evidence-directory fsync failure returns the same fail-closed response; the complete evidence copy remains available and the active outbox is not replaced.

These are injected process-level filesystem errors, not proof of power-loss durability. Temporary-file cleanup and parent-directory substitution still require dedicated boundary coverage through the API and validation on the deployment filesystem.


### Outbox restore parent-directory substitution protection

The operator-controlled outbox restore now stages the normalized backup through an exclusively created temporary file relative to a pinned parent-directory descriptor. It verifies that the parent pathname still resolves to the same directory immediately before and after descriptor-relative atomic replacement, then synchronizes the pinned directory. A path substitution detected before replacement aborts installation, cleans up only the temporary file it created, and leaves the active outbox untouched. Any uncertainty is restart-required and fail-closed.

A regression test substitutes the parent pathname with a symlink after the staged file has been synchronized but before replacement. It verifies that replacement is refused and the original outbox bytes remain intact. This is a process-level race test; it does not replace testing on the deployment filesystem or API-boundary injection.


### Coordinated-continuation parent-path substitution fault

The confirmed coordinated-continuation API uses the same pinned-directory restore boundary as direct outbox restoration. Its regression test changes the outbox parent pathname to a symlink after the staged replacement file is synchronized but before the restore helper performs its pre-replacement identity check. The API must return an unavailable/durability response, require a restart, report `replayed: false`, leave the transaction marker at `not_started`, and preserve the original outbox bytes and evidence copy. This is a deterministic process-level fault injection, not a power-loss or deployment-filesystem guarantee.


### Temporary-file cleanup failure during continuation

If cleanup of the exact temporary file created by the restore fails, the operation remains failed and restart-required. The temporary file is not promoted, and cleanup never broadens to unrelated files. Preserve the data directory and inspect the specifically named `.recovery-checkpoint-outbox-restore-*.tmp` artifact before any operator-directed recovery. Do not delete it automatically; verify whether the active outbox remains unchanged and retain the transaction marker and evidence copy.

After a cleanup failure, the restart-boundary regression test reopens the preserved original data directory with a fresh outbox owner. The active outbox must still validate as healthy and byte-identical to its pre-restore state; the incomplete transaction marker remains `not_started`, the unrelated operator file and evidence copy remain intact, and the abandoned owned temporary file remains available for inspection. Startup does not promote or delete that temporary file. This is process-level fault injection, not proof of power-loss durability.

### Pinned directory descriptor cleanup

The restore helper closes its pinned parent-directory descriptor even when removal of its exact owned temporary file fails. A focused regression test injects both replacement and temporary cleanup failures, then verifies the descriptor is closed while the abandoned temporary artifact remains available for inspection. This prevents a repeated recovery failure from leaking directory descriptors in a long-lived process.

### Startup inventory of abandoned restore temporary files

The checkpoint-delivery diagnostics API performs a fresh, bounded, read-only scan of the application data directory for exact generated names matching `.recovery-checkpoint-outbox-restore-<32 lowercase hex>.tmp`. The dashboard shows up to 16 matching regular files with filename, size, modification time and an unverified-artifact category. The scan examines at most 4,096 directory entries by default, pins the directory without following symlinks, and does not open file contents, promote, rename, delete or modify any artifact. The inventory refreshes on each diagnostics request; a restart is not required to discover a newly abandoned file. A detected file is not proof that it is valid or safe to resume; preserve the data directory and inspect it alongside the active outbox, transaction marker and evidence copies. A truncated scan is partial and must not be interpreted as a complete clean inventory.

### Restore temporary filename matching

The startup inventory recognizes only the exact generated temporary-file format. Restore names contain 32 lowercase hexadecimal characters because they use a 16-byte random token. If an abandoned temporary file is suspected but not listed, preserve the data directory and inspect it manually; the inventory is intentionally read-only and bounded.

Both healthy and unavailable outbox restore paths use the same temporary filename format: `.recovery-checkpoint-outbox-restore-` followed by 32 lowercase hexadecimal characters and `.tmp`. The startup inventory matches this exact format. A listed file is unverified staging data, not a recoverable outbox; do not promote or delete it automatically.

The dashboard diagnostics endpoint performs a fresh bounded, read-only scan of the application data directory when requested. This means a temporary file left by a failed restore or continuation can appear without waiting for an application restart. The scan does not open or modify matching files.

The live restore-temp inventory is bounded in both output size and scan work: at most 16 entries are returned by default, and at most 4,096 directory entries are examined per request. A `truncated` result means the inventory may be partial; preserve the data directory and investigate before assuming no additional abandoned files exist. The scanner verifies the data-directory identity both before and after traversal and discards results if the path changes.

A clear inventory with `truncated: true` is not proof that no abandoned temporary files exist: the scan-work limit may have been reached before the full directory was examined. The dashboard identifies this partial-result state separately and reports how many entries were examined. If the data-directory path changes during traversal, the inventory is discarded and reported unavailable.

Operational check: after an interrupted restore or continuation, refresh the checkpoint-delivery diagnostics panel. The endpoint rescans the current data directory, so a newly abandoned `.recovery-checkpoint-outbox-restore-<32 hex>.tmp` file should be listed without restarting. This inventory is metadata-only and leaves file contents unchanged.

Inventory responses include their effective `display_limit` and `scan_limit`; dashboard wording uses those returned values rather than assuming defaults. Defaults are 16 displayed files and 4,096 examined directory entries per request.

If the restore-temp inventory cannot initialize its directory iterator, the diagnostics endpoint reports the inventory as unavailable. The scanner closes its duplicated directory descriptor on this failure path and does not alter any candidate or temporary file. It also explicitly closes both scan and pinned-directory descriptors after traversal. If either close reports an error, the inventory is reported unavailable with the safe category `descriptor_cleanup_failed`; cleanup errors must never be presented as a clear inventory.

The inventory tolerates a candidate disappearing between enumeration and metadata inspection, but any other failure to inspect a matching candidate (for example, a permission or filesystem error) makes the inventory unavailable. It does not silently classify an incomplete inspection as clean.

