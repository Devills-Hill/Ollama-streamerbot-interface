# LocalCast AI — Future Ideas

**Status:** Active development — Step 1 is in progress; only the evidence-backed subitems below are marked complete.  
**Baseline:** Stable V1.2.0  
**Target branch:** `develop`  
**Release branch:** `main` (stable releases only)  
**Purpose:** Turn the V1.2 product-gap review into an actionable, testable delivery plan for Future Ideas.

> Roadmap status is evidence-based. A task is not complete because code exists or a test was written: implementation, regression coverage, relevant verification and documentation must all be recorded. User-performed live checks may be recorded as operator-confirmed, not assistant-verified.

## 1. Release direction and scope

Future Ideas strengthens the existing self-hosted LocalCast AI architecture: Twitch chat through Streamer.bot, local llama.cpp inference with GGUF models, owner-controlled behaviour, and a browser dashboard. The priorities are more reliable event understanding, traceable decisions, measurable inference, safer data handling and repeatable verification.

### Explicit scope boundary

The prior product-gap item 1 — multi-platform chat adapters (including YouTube and Kick) — is **not part of Future Ideas**. The roadmap begins with the prior item 2 and carries forward the remaining candidate improvements. Do not add platform adapters, platform-specific OAuth flows, or multi-platform identity/routing abstractions as incidental work. Record a separate proposal for a later release if required.

### Product and engineering constraints

- Preserve the self-hosted, local-first deployment model.
- Streamer.bot remains the integration boundary for supported chat events and actions.
- llama.cpp with GGUF models remains the active inference backend. Do not reintroduce the retired inference backend.
- Twitch remains the documented incoming-chat trigger for this release.
- Keep owner control, least privilege, explicit permissions, emergency stop and outbound-action safeguards authoritative.
- Do not silently enable new automatic public reactions, moderation actions, memory collection or external data transfer.
- Never send prompts, viewer conversations, model outputs, secrets or telemetry to third-party analytics by default.
- Bound queues, trace storage, memory, payload sizes, retries and all other long-lived resources.
- Fail closed for ambiguous identity, permissions, policy, malformed events and non-idempotent actions.
- No GitHub Actions. All automated checks must run locally through documented project scripts/tools.
- Keep changes incremental. Every production change should include focused regression tests and an update to this roadmap.

## 2. Status and evidence convention

Use these statuses consistently in the work-package checklists:

- [ ] **Not started** — no implementation claimed.
- [~] **In progress** — work has begun; remaining acceptance criteria are listed.
- [x] **Complete** — implementation, tests, verification and documentation evidence are recorded below.
- [!] **Blocked** — a concrete dependency or decision prevents progress; explain it.
- [-] **Deferred** — intentionally moved out of Future Ideas with a reason.

Do not mark an entire priority complete when only one subtask is finished. Record the commit SHA, exact command, result, environment and known limitations for verification. Distinguish automated tests, browser tests, controlled live tests and operator-reported results.

## 3. Priority 1 — Stream event intelligence and response quality

**Outcome:** The bot interprets supported stream events consistently, builds useful context and only speaks when policy explicitly permits it.

### 3.1 Supported-event inventory and contracts

- [~] Inventory the application's required fallback subscriptions and existing fixture-backed event families in docs/STREAMERBOT_EVENT_SUPPORT_FUTURE_IDEAS.md; exhaustive connected-instance catalog and payload inventory remains open.
- [~] Document observed fixture fields, actor/target semantics, timestamp/ID behaviour and missing-field handling for the currently fixture-backed events; provider-version-specific required/optional/nullable schemas and moderator semantics remain open.
- [x] Define NormalizedEvent with source, event type, original timestamp, parsed timestamp, data and original packet provenance.
- [~] Add NORMALIZED_EVENT_CONTRACT_VERSION = 1 and focused regression tests; test execution and future version-bump enforcement remain open.
- [~] Review the existing synthetic fixture corpus and document its limits; sanitized provider-captured representative fixtures are still needed before claiming real payload coverage.
- [~] Document unknown and malformed event handling in the support matrix; confirm and test all runtime dispositions through the end-to-end harness in Priority 2.

**Deliverables:** Event support matrix, normalized event contract, sanitized fixtures and contract tests.

### 3.2 Event significance and response policy

- [ ] Separate events that update internal stream context from events eligible for a public response.
- [ ] Define event categories and significance levels using existing policy architecture where possible.
- [ ] Make response eligibility depend on owner configuration, subscription state, permission state, emergency stop, event validity and cooldown/deduplication policy.
- [ ] Define deterministic precedence when global policy, category policy, profile policy and event-specific rules disagree.
- [ ] Ensure a context-only event can never reach the outbound chat/action path.
- [ ] Keep event reactions opt-in and preserve existing defaults for installations upgrading from V1.2.

**Deliverables:** Documented decision table, policy implementation and tests for allowed, suppressed and invalid events.

### 3.3 Correlation, grouping and deduplication

- [ ] Define stable event identity using source IDs where available; use a bounded, deterministic fallback only where necessary.
- [ ] Handle duplicate delivery without duplicate public replies or repeated actions.
- [ ] Handle out-of-order and delayed delivery without corrupting current stream context.
- [ ] Group related events into bounded stream moments only when correlation is reliable.
- [ ] Define grouping windows, maximum group size, expiry and behaviour after reconnect/restart.
- [ ] Prevent a burst of low-significance events from flooding chat; define per-event and aggregate cooldown behaviour.
- [ ] Ensure deduplication state is bounded and does not accidentally suppress a genuinely new event.

**Deliverables:** Correlation/grouping rules, bounded state implementation and burst/duplicate/order regression tests.

### 3.4 Event context and response quality

- [ ] Build event-specific context from validated fields, preserving who performed an event and who it affected.
- [ ] Avoid inventing missing names, targets, amounts, relationships or event details in prompts.
- [ ] Keep context size bounded and prioritize the most relevant recent stream moment.
- [ ] Avoid exposing private/moderation-only event details in public response context unless explicitly allowed by policy.
- [ ] Define prompt/context templates for supported event categories and test the rendered structure.
- [ ] Ensure inference failure or empty output results in a safe no-response outcome, not a fabricated fallback fact.

**Deliverables:** Context builders/templates, privacy filtering and deterministic tests.

### 3.5 Controlled live acceptance

- [ ] Exercise each newly enabled event category on a dedicated/test Streamer.bot setup.
- [ ] Verify actor/target correctness, duplicates, cooldowns, reconnect behaviour and emergency stop.
- [ ] Confirm no test message or action is sent to a production channel.
- [ ] Record the tested application commit, Streamer.bot version/configuration, scenarios and observed results before enabling behaviour in production.

**Exit gate:** No new automatic reaction is enabled by default until the relevant controlled live acceptance is recorded.

## 4. Priority 2 — End-to-end event workflow tests

**Outcome:** A deterministic local test suite proves complete event decisions and side effects, not just isolated helper functions.

### 4.1 Test harness

- [ ] Map the actual event path from Streamer.bot receive/parse through normalization, policy, context, inference orchestration and outbound delivery.
- [ ] Build reusable fixtures and a workflow harness that exercises the real production orchestration boundaries.
- [ ] Provide fake Streamer.bot input and a fake outbound sink that records attempted messages/actions without network access.
- [ ] Provide controllable fake inference responses, delays, exceptions, timeouts and cancellation.
- [ ] Isolate environment variables, temporary data directories, clocks and persistent state so tests are repeatable.
- [ ] Ensure tests cannot accidentally connect to real Twitch, Streamer.bot, OBS or an external inference endpoint.

### 4.2 Required workflow scenarios

- [ ] Addressed chat: eligible message produces the expected response and delivery record.
- [ ] Non-addressed chat: message is ignored without inference or delivery.
- [ ] Reply-to-bot and mention parsing: supported trigger paths work without false positives.
- [ ] Context-only event: context changes but no public message is emitted.
- [ ] Response-worthy event: policy allows a response and the fake sink receives exactly one expected message.
- [ ] Permission disabled / category disabled: no outbound side effect.
- [ ] Emergency stop active: no outbound message or action.
- [ ] Duplicate event: no duplicate response/action.
- [ ] Out-of-order event: context and disposition remain deterministic.
- [ ] Malformed/partial/unknown payload: safe rejection or explicit ignore with no side effect.
- [ ] Inference offline, timeout, cancellation, empty output and model unavailable: safe terminal disposition.
- [ ] Streamer.bot disconnect/reconnect during processing: no duplicate delivery and no stuck worker.
- [ ] Outbound delivery failure or acknowledgement loss: correct retry/no-retry decision, especially for non-idempotent actions.
- [ ] Queue full / event burst: bounded resource use and observable suppression/backpressure.
- [ ] Shutdown/restart during queued work: documented and tested disposition of pending events.

### 4.3 Assertions and reporting

- [ ] Assert event normalization, policy decision, reason, inference invocation count, context passed, outbound payload and final disposition.
- [ ] Assert prohibited side effects explicitly: no inference, no message, no action, no secret exposure, as appropriate.
- [ ] Include the workflow suite in the canonical local test runner.
- [ ] Ensure test discovery includes every scenario and fails clearly when required test dependencies are missing.
- [ ] Keep fixtures sanitized and avoid snapshots that expose credentials or real viewer data.

**Deliverables:** Reusable workflow harness, scenario matrix, test suite and runner integration.

**Exit gate:** Each supported high-value workflow has success, suppression and failure-path coverage; all run locally with deterministic results.

## 5. Priority 3 — Event-to-response tracing, diagnostics and recovery

**Outcome:** An operator can understand what happened to an event, why it happened and what safe next step is available.

### 5.1 Trace model and correlation

- [ ] Define a trace lifecycle: received, parsed, normalized, policy evaluated, context assembled, queued, inference started/completed, response accepted/suppressed, delivery attempted/acknowledged/failed.
- [ ] Assign a non-secret correlation ID at ingress and propagate it through all relevant components and log records.
- [ ] Link related events to a parent/group correlation where grouping is used.
- [ ] Record timestamps and durations with consistent units and monotonic timing for elapsed durations.
- [ ] Represent skipped stages explicitly (for example, policy suppression means inference was not run).
- [ ] Define stable machine-readable disposition and reason codes plus concise operator-facing explanations.

### 5.2 Privacy, safety and resource bounds

- [ ] Redact Streamer.bot passwords, dashboard bearer tokens, OBS credentials, environment secrets and authorization headers before persistence/export.
- [ ] Minimize or pseudonymize viewer identifiers in traces; do not store full message text by default when a reason code and bounded diagnostic excerpt are sufficient.
- [ ] Define configurable but safe retention limits, maximum trace count/size, rotation and cleanup behaviour.
- [ ] Ensure trace writes are bounded and do not block the event worker or inference response path.
- [ ] Validate trace export paths and prevent path traversal or accidental export outside the intended destination.
- [ ] Ensure trace search/filter inputs are bounded and safely handled.

### 5.3 Dashboard trace and diagnostics UX

- [ ] Add a trace/diagnostic view within the existing Monitoring & Maintenance or relevant event workspace; avoid creating duplicate sources of truth.
- [ ] Filter by time range, correlation ID, event category, disposition and severity.
- [ ] Show the event lifecycle in order, durations, policy result, inference result and delivery result.
- [ ] Explain suppression and failure reasons in plain language with a suggested safe operator action.
- [ ] Distinguish transient, recoverable and operator-action-required conditions.
- [ ] Provide safe refresh, empty, loading, stale and server-error states.
- [ ] Support bounded export with clear warning that traces may contain operational data.

### 5.4 Recovery behaviour

- [ ] Document retry policy per operation; never blindly retry non-idempotent Streamer.bot actions.
- [ ] Detect and explain queue saturation, worker failure, Streamer.bot disconnect, inference timeout, model-load failure and delivery failure.
- [ ] Provide recovery guidance that does not require arbitrary shell commands from the dashboard.
- [ ] Preserve enough diagnostic context after transient UI notifications disappear.
- [ ] Test log/trace storage failure and ensure observability failure does not crash core event processing.

**Deliverables:** Trace schema, correlation propagation, redaction/retention implementation, dashboard view and recovery runbook.

**Exit gate:** An operator can follow a representative event end-to-end using one correlation ID, with no configured secret exposed and bounded storage under burst load.

## 6. Priority 4 — Browser regression and accessibility verification

**Outcome:** Critical dashboard workflows are reproducibly tested in a real browser, including failure states and keyboard/accessibility behaviour.

### 6.1 Browser test foundation

- [ ] Inspect the current dashboard architecture and select a browser automation tool compatible with the supported Arch Linux development environment.
- [ ] Document exact system packages/runtime requirements and a reproducible local installation command; do not assume Node.js exists on every deployment host.
- [ ] Provide a test mode with isolated application data, deterministic fixtures and mocked external services.
- [ ] Provide a single documented command to run the critical browser suite and collect screenshots/logs on failure.
- [ ] Keep browser tests outside production runtime dependencies.
- [ ] Do not use GitHub Actions or require a hosted CI service.

### 6.2 Critical workflow coverage

- [ ] First-run setup, validation, save and resume.
- [ ] Dashboard navigation and all major workspaces.
- [ ] Streamer.bot connection status, event subscriptions and permission controls.
- [ ] Model list, download status presentation and inference settings without requiring a real model download in routine browser tests.
- [ ] Personality editing, preview and save.
- [ ] Viewer memory inspection/edit/delete with synthetic identities and records.
- [ ] Configuration export/import and validation errors.
- [ ] Backup listing, verification, restore confirmation and failure recovery using disposable test data.
- [ ] Emergency stop and protected-operation confirmation.
- [ ] Unsaved-change warnings, navigation blockers and recovery after API failure.
- [ ] Diagnostics/trace filtering and empty/loading/error states as they are implemented.

### 6.3 Responsive and accessibility checks

- [ ] Define supported desktop/tablet/mobile viewport sizes and test key workflows at each.
- [ ] Verify keyboard-only navigation, logical focus order, visible focus and no keyboard traps.
- [ ] Verify accessible names/labels for controls, inputs, icon-only buttons and status indicators.
- [ ] Verify dialog focus management, escape/close behaviour and focus restoration.
- [ ] Verify dynamic status/error announcements and form validation feedback.
- [ ] Check contrast and text scaling for critical controls and status messages.
- [ ] Add automated accessibility checks, then document manual checks that automation cannot establish.
- [ ] Record known exceptions rather than silently ignoring accessibility failures.

### 6.4 Reliability and artifacts

- [ ] Test slow API responses, dropped connections, HTTP 4xx/5xx, malformed responses and repeated clicks.
- [ ] Verify loading indicators, disabled states, duplicate-submit prevention and recovery/reconciliation.
- [ ] Save test results with commit SHA, browser version, OS/runtime versions and test summary.
- [ ] Keep screenshots and browser logs free of bearer tokens, passwords and private viewer data.

**Deliverables:** Local browser test setup, critical workflow suite, accessibility checklist and sanitized result artifacts.

**Exit gate:** Documented local command passes critical workflows; accessibility checks and known exceptions are recorded against the tested commit.

## 7. Priority 5 — Inference performance metrics and model visibility

**Outcome:** Operators can understand local inference speed, queue pressure and model behaviour without fabricated metrics or external telemetry.

### 7.1 Metric inventory and source validation

- [ ] Inventory metrics genuinely exposed by the current llama.cpp server build and application orchestration layer.
- [ ] Define each metric's source, unit, aggregation window, availability and reset conditions.
- [ ] Distinguish measured, derived, estimated and unavailable values in both API and UI.
- [ ] Never infer unsupported KV-cache, GPU memory or token counts from unrelated host metrics.
- [ ] Handle model changes, runtime restarts, failed requests and missing samples without mixing measurements from different model sessions.

### 7.2 Request and queue metrics

- [ ] Capture request start/end and time to first token where the streaming path exposes it.
- [ ] Capture prompt processing duration, generation duration and generated token count where reliably available.
- [ ] Calculate tokens per second with a documented numerator/denominator and exclude invalid or incomplete samples.
- [ ] Capture queue wait time, active request count, queued request count and rejected/timed-out requests.
- [ ] Capture context usage and configured context limit when the source provides reliable values.
- [ ] Capture model load duration, load failure, runtime restart and health transitions.
- [ ] Capture GPU/host memory pressure only from trustworthy existing telemetry sources and label the scope correctly.

### 7.3 Dashboard and data handling

- [ ] Add a performance view or panel in the existing monitoring workspace.
- [ ] Show current model/runtime identity and the time range represented by metrics.
- [ ] Provide useful aggregates (count, median and percentile where sample size supports it) and clearly label small samples.
- [ ] Separate per-request diagnostics from aggregate summaries; avoid exposing prompt or output content in performance records.
- [ ] Bound sample storage, retention and API response size.
- [ ] Keep all metrics local by default; no third-party analytics upload.

### 7.4 Repeatable local benchmark

- [ ] Document a benchmark procedure using a fixed prompt/workload and repeat count.
- [ ] Record hardware, CPU/GPU selection, model file/quantization, context size, parallel slots, llama.cpp build/settings and software version.
- [ ] Define warm-up and cold-start handling; do not compare unlike workloads as if equivalent.
- [ ] Include CPU and CUDA comparison only where both modes are available and configured safely.
- [ ] Publish results as local artifacts and explain measurement limitations.

**Deliverables:** Metric contract, instrumentation, dashboard panels, bounded local storage and benchmark procedure.

**Exit gate:** Displayed metrics have validated sources/units, survive model/runtime transitions correctly and can be reproduced locally.

## 8. Priority 6 — Viewer intelligence and memory controls

**Outcome:** Viewer memory is transparent, bounded, correctable and deletable, with identity and privacy safeguards.

### 8.1 Identity and data model

- [ ] Audit current viewer identity keys and ensure Twitch user IDs remain the authoritative scoped identity for current Future Ideas chat.
- [ ] Prevent collisions between missing IDs, display names, renamed viewers and synthetic/test identities.
- [ ] Do not merge records solely because display names match.
- [ ] Document provenance for each stored fact/summary: source type, creation/update time and confidence/derivation status.
- [ ] Distinguish directly stated facts from model-generated summaries and inferred topics.
- [ ] Exclude sensitive/private event categories and unsupported identity inference.

### 8.2 Memory lifecycle and quality

- [ ] Define which event/message classes may contribute to memory and preserve owner-controlled enable/disable defaults.
- [ ] Bound raw conversation history, summaries, facts and derived indexes independently.
- [ ] Define summarization cadence, size limits, expiry and behaviour when summarization fails.
- [ ] Prevent repeated or contradictory facts from growing without bound.
- [ ] Ensure only the matching viewer's permitted memory enters that viewer's response context.
- [ ] Ensure one viewer's memory cannot leak into another viewer's prompt, trace or UI result.

### 8.3 Inspection, correction and deletion

- [ ] Show stored facts, summaries, provenance, timestamps and why each item was retained.
- [ ] Allow the owner to correct or remove individual facts and summaries.
- [ ] Provide clear per-viewer deletion with confirmation and a result summary.
- [ ] Propagate deletion to raw records, summaries, search indexes, caches and any derived records that can recreate deleted information.
- [ ] Define deletion behaviour for backups and explain the boundary where old backup copies may still contain prior data.
- [ ] Make retention expiry and manual deletion observable and testable.

### 8.4 Tests and privacy documentation

- [ ] Test identity collisions, missing IDs, renamed viewers, retention expiry, correction, deletion propagation and disabled memory.
- [ ] Test that sensitive/private categories never contribute to memory.
- [ ] Test cross-viewer isolation in API responses and inference context.
- [ ] Document exactly what is retained, where it is stored, how long it remains and how the owner can remove it.

**Deliverables:** Identity/data contract, provenance model, inspection/correction/deletion UI, retention controls and privacy tests.

**Exit gate:** Deletion is verified across all applicable active stores and derived data; privacy behaviour is documented and memory remains owner-controlled.

## 9. Priority 7 — Personality and stream-mode profiles

**Outcome:** Operators can switch between intentional stream modes without profiles weakening security or causing unpredictable behaviour.

### 9.1 Profile model

- [ ] Define named profiles (for example Gaming, Just Chatting, announcements and special events) as validated configuration objects.
- [ ] Define precisely which settings a profile may override: prompt/style and explicitly approved event-policy fields only.
- [ ] Keep credentials, permissions, action allowlists, emergency stop, network security and trusted-action policy outside profile control.
- [ ] Define default profile behaviour for existing V1.2 installations and missing/invalid profile data.
- [ ] Validate profile names, size, field types, enum values and references.

### 9.2 Operator experience and persistence

- [ ] Provide create, edit, duplicate, activate and delete operations with clear confirmation for destructive changes.
- [ ] Show the active profile in the dashboard and relevant diagnostics.
- [ ] Persist selection safely and restore it after restart.
- [ ] Define behaviour if the active profile is deleted or becomes invalid.
- [ ] Provide preview of effective prompt and event policy before activation.
- [ ] Record profile changes in the audit/trace system without logging secrets or unnecessary viewer data.

### 9.3 Switching policy and tests

- [ ] Implement explicit operator switching first.
- [ ] Do not implement automatic/event-driven switching unless it has a separate opt-in, allowlisted trigger design and deterministic precedence.
- [ ] Test that profile switching cannot weaken protected safety/permission settings.
- [ ] Test malformed profiles, interrupted saves, restart recovery and concurrent edits.
- [ ] Test that switching profile does not unexpectedly replay queued events or duplicate responses.

**Deliverables:** Profile schema, dashboard management, effective configuration preview and safety regression tests.

**Exit gate:** Profiles persist/recover correctly and cannot override protected controls.

## 10. Priority 8 — Moderation policy controls

**Outcome:** Moderation-related events are interpreted safely and transparently; the bot never invents or performs moderation actions outside explicit authorization.

### 10.1 Event and target semantics

- [ ] Document supported moderation event payloads exposed by the configured Streamer.bot integration.
- [ ] Distinguish actor, moderator, target, affected user and event initiator.
- [ ] Handle missing, conflicting or ambiguous target data by suppressing target-specific output/action.
- [ ] Keep unknown event types unknown; do not infer a ban/timeout/kick from vague text.
- [ ] Define which moderation events may update private context and which may produce a public response.

### 10.2 Policy configuration and dry run

- [ ] Provide event-specific response/suppression policy with safe defaults.
- [ ] Add dry-run/preview mode that displays the proposed decision, reason and target validation without sending messages or executing actions.
- [ ] Make dry-run side-effect-free at the lowest outbound boundary, not just hidden in the UI.
- [ ] Show which permission, policy or safety rule caused an event to be rejected.
- [ ] Keep action execution separate from conversational commentary and require existing explicit action authorization.

### 10.3 Safety, audit and validation

- [ ] Define hard boundaries for ban, timeout, unban, kick and unknown/malformed event distinctions only where supported.
- [ ] Ensure the model cannot create or select a moderation action by generating free-form text.
- [ ] Require validated target identity, allowlisted action and owner-configured fixed arguments for any supported guarded action.
- [ ] Record policy decision and outcome with redaction and bounded retention.
- [ ] Test dry-run zero-side-effects, actor/target mismatch, missing target, unknown event, disabled permissions and emergency stop.
- [ ] Perform controlled test-channel acceptance before any new live moderation-related behaviour is enabled.

**Deliverables:** Moderation event matrix, dry-run decision preview, policy configuration, audit records and controlled test evidence.

**Exit gate:** Dry run is proven to have zero outbound side effects; ambiguous targets never produce target-specific action or claims.

## 11. Priority 9 — Upgrade, backup and recovery confidence

**Outcome:** Operators can establish compatibility, verify backups and recover from failed upgrades without losing known-good application data or models.

### 11.1 Compatibility and migration checks

- [ ] Inventory persisted configuration/data schemas and identify migration entry points.
- [ ] Define a compatibility manifest for application version, schema version and required migration steps.
- [ ] Check configuration validity and migration feasibility before destructive upgrade steps.
- [ ] Make migration status, warnings and required operator actions visible.
- [ ] Ensure migrations are repeat-safe or have explicit interruption/recovery semantics.
- [ ] Preserve backward compatibility where feasible; reject unsupported data safely rather than silently resetting it.

### 11.2 Backup integrity and restore

- [ ] Define backup manifest contents, versions, file sizes and integrity hashes.
- [ ] Verify backup completeness and integrity before presenting it as restorable.
- [ ] Validate paths and archive members against traversal, symlink and unexpected-file hazards.
- [ ] Make restore replacement scope explicit, including application data, model data and optional environment files.
- [ ] Require clear confirmation and preserve a pre-restore recovery point where practical.
- [ ] Test corrupt, truncated, incomplete, incompatible and maliciously structured backup inputs.
- [ ] Verify restored ownership, permissions and expected application readiness.

### 11.3 Upgrade/rollback drills

- [ ] Document the supported Arch Linux/Docker deployment path and the exact helper scripts used.
- [ ] Test interrupted upgrade, failed image start, failed health check and migration failure using disposable data.
- [ ] Define rollback behaviour and prove the previous known-good configuration/data remains recoverable.
- [ ] Preserve named data/model volumes during ordinary update and rollback.
- [ ] Perform a restore drill on a non-production instance and record source/target versions, checks and result.
- [ ] Document operator recovery commands and conditions where manual intervention is required.

**Deliverables:** Compatibility checks, backup manifest/verification, migration status, rollback runbook and restore-drill record.

**Exit gate:** A non-production restore and upgrade/rollback drill are completed and recorded; no tested failure path silently destroys the last known-good state.

## 12. Priority 10 — Multi-operator access control (conditional)

**Status:** Conditional discovery only until a genuine multi-operator deployment requirement is confirmed. Do not let this work delay core Future Ideas reliability.

### 12.1 Requirements and threat model

- [ ] Confirm whether multiple people actually need dashboard access with different privileges.
- [ ] Document deployment topology, trust boundaries, account recovery expectations and threat model before implementation.
- [ ] Decide whether named local accounts are appropriate for the self-hosted product or whether an external identity provider is a separate future scope.
- [ ] Define least-privilege roles (candidate: read-only viewer, operator, administrator) and map every protected API operation.
- [ ] Define session lifetime, revocation, password/credential handling and first-admin bootstrap.

### 12.2 Authorization and audit

- [ ] Enforce authorization server-side on every protected operation; hiding UI controls is not authorization.
- [ ] Prevent privilege escalation through imports, profile changes, API parameter tampering or direct route calls.
- [ ] Audit sensitive configuration changes and runtime actions with actor, operation, outcome and redaction.
- [ ] Avoid treating a shared bearer token as a distinct user identity.
- [ ] Test role boundaries, unauthenticated access, session expiry/revocation, concurrent sessions and audit redaction.

**Deliverables if approved:** Threat model, role/permission matrix, account lifecycle design, server-side enforcement, audit coverage and security tests.

**Exit gate:** Written operator need and threat model approved before implementation. If no need is confirmed, mark this priority deferred with rationale rather than adding unnecessary account complexity.

## 13. Priority 11 — Privacy and data lifecycle centre

**Outcome:** Operators can understand what LocalCast AI stores, why it stores it, how long it remains and how to export or delete it.

### 13.1 Data inventory

- [ ] Inventory configuration, credentials, viewer profiles, conversation history, summaries, event records, traces, audit records, metrics, backups and caches.
- [ ] For each category, document storage location, purpose, sensitivity, owner controls, default retention and whether it leaves the host.
- [ ] Distinguish data sent to Streamer.bot, data sent to the local llama.cpp inference service and data stored locally.
- [ ] Identify data that may be included in backups and exports.
- [ ] Reconcile the inventory against actual file paths, database tables, API behaviour and runtime writes.

### 13.2 Retention, export and deletion

- [ ] Define safe per-category retention settings where technically feasible.
- [ ] Enforce upper bounds and minimum security/audit retention where necessary; do not allow settings to disable essential security protections.
- [ ] Provide export of applicable user data in a documented, bounded format.
- [ ] Provide deletion workflows with preview, confirmation, result summary and error reporting.
- [ ] Include derived summaries, indexes, caches and other regenerable copies in deletion semantics.
- [ ] Explain backup deletion limitations and avoid claiming data is erased from immutable historical backups unless it is.
- [ ] Make cleanup jobs safe to retry and observable.

### 13.3 Dashboard and operator disclosure

- [ ] Add a privacy/data lifecycle workspace or coherent section within existing settings.
- [ ] Show category, purpose, location, retention and controls in plain language.
- [ ] Provide an operator-facing summary suitable for adapting into channel/community disclosures.
- [ ] Explain that local inference does not mean Streamer.bot or other configured integrations receive no data; document each boundary accurately.
- [ ] Test inventory accuracy, export completeness, deletion propagation and retention expiry.

**Deliverables:** Verified data map, retention controls, export/delete workflows and operator disclosure template.

**Exit gate:** The inventory matches actual runtime storage and all supported export/delete operations are verified across applicable stores.

## 14. Priority 12 — Documentation and release consistency

**Outcome:** Documentation describes the actual V1.2.0 baseline and Future Ideas development branch, supported architecture and verified operator procedures.

### 14.1 Project status and navigation

- [x] Update README status to identify V1.2.0 as the stable baseline and Future Ideas as active development on `develop`.
- [x] Replace stale V1.1 release/deployment wording and links where they misrepresent current status; production deployment guidance now identifies V1.2.0 as stable and Future Ideas as development-only.
- [x] Link the current V1.2 and Future Ideas roadmaps and explain stable versus development branches.
- [~] Verify all README local Markdown links and referenced shell-script paths exist in the develop tree; dashboard workspace-name cross-check remains open.
- [ ] Preserve historical V1.1 migration notes only where clearly labelled historical.

### 14.2 Installation, deployment and architecture

- [ ] Reconcile install/update/backup/restore commands with current scripts and Compose service names.
- [ ] Document Arch Linux host prerequisites and optional NVIDIA Container Toolkit requirements accurately.
- [ ] Document the current llama.cpp/GGUF architecture and remove obsolete retired-backend instructions from active setup paths.
- [ ] Explain Streamer.bot network addressing from the backend container's perspective.
- [ ] Document secrets, dashboard authentication, LAN exposure and volume-preservation warnings.
- [ ] Explain development branch versus production deployment branch without implying the production helper deploys development code.

### 14.3 Feature and verification documentation

- [ ] Document event support, event policies, trace reason codes and recovery guidance as implemented.
- [ ] Document metric sources, units and limitations.
- [ ] Document viewer memory provenance, retention and deletion.
- [ ] Document profiles, moderation dry-run and privacy controls as they ship.
- [ ] Document browser test prerequisites, commands, accessibility checks and artifact locations.
- [ ] Keep changelog entries factual and distinguish shipped features, fixes, known limitations and deferred work.
- [ ] Check commands against the current scripts/configuration; do not publish unverified commands as tested.

**Deliverables:** Updated README, consistent setup/development docs, feature guides and release notes.

**Exit gate:** All active documentation links and commands are checked; release notes match shipped behaviour and known limitations.

## 15. Cross-cutting test and quality requirements

For every production work package:

- [ ] Add focused unit tests for validation, policy and edge cases.
- [ ] Add integration/workflow tests where components interact.
- [ ] Test malformed, partial, missing, oversized and adversarial inputs at trust boundaries.
- [ ] Test timeout, cancellation, offline dependencies, reconnect and cleanup behaviour.
- [ ] Assert prohibited side effects, not only successful outputs.
- [ ] Verify secret redaction and viewer-data minimization in logs, traces, exports and errors.
- [ ] Verify bounded storage, queues, payloads, retries and response sizes.
- [ ] Update the local test runner and developer documentation when test commands or dependencies change.
- [ ] Separate application-only coverage from test/tooling coverage; target meaningful high-risk branches rather than an arbitrary global percentage.
- [ ] Record test command, test count, duration, exit status, Python/runtime versions, OS and exact tested commit.
- [ ] Record browser and live integration results separately from automated test results.
- [ ] Do not claim a test ran unless its output/result is available.

## 16. Dependencies and implementation order

This is the recommended dependency-aware sequence; priorities may overlap where interfaces are stable.

1. **Foundation:** documentation/version consistency, supported event inventory, event contracts and privacy/data inventory groundwork.
2. **Deterministic event pipeline:** event workflow harness, normalized events, event policy, identity semantics, deduplication and context construction.
3. **Operational visibility:** correlation IDs, trace lifecycle, reason codes, redaction, retention and diagnostics UI.
4. **Dashboard confidence:** browser test harness, critical workflows, accessibility and failure-state coverage.
5. **Inference visibility:** metric source validation, request/queue instrumentation, dashboard summaries and repeatable benchmarks.
6. **Viewer controls:** identity audit, provenance, retention, inspection, correction and deletion propagation.
7. **Behaviour profiles and moderation:** profile model/safety boundaries, moderation event semantics, dry-run and controlled acceptance.
8. **Recovery and privacy:** backup integrity, compatibility checks, restore/rollback drill, data inventory, export/delete.
9. **Conditional access control:** decide from operator demand; implement only if justified.
10. **Release hardening:** documentation, changelog, full local verification, controlled live acceptance and release candidate review.

## 17. Explicit non-goals for Future Ideas

- Multi-platform chat adapters (YouTube, Kick or other platforms).
- Replacing Streamer.bot as the current integration boundary.
- Reintroducing the retired inference backend or changing away from llama.cpp/GGUF.
- Cloud-hosted inference or third-party analytics as a default.
- Unrestricted autonomous moderation or arbitrary Streamer.bot action execution.
- Enabling viewer memory or new automatic reactions by default.
- Multi-operator accounts unless the conditional requirement is confirmed.
- Hosted CI or GitHub Actions.

A proposed change outside these boundaries requires an explicit scope decision and roadmap update before implementation.

## 18. Release completion gates

Future Ideas is not complete until all release-scope work is either accepted or explicitly deferred with rationale, and the following evidence is recorded:

- [ ] Event support matrix and event-policy behaviour match the shipped integration.
- [ ] End-to-end workflow suite covers success, suppression and failure paths.
- [ ] Traceability demonstrates an event from receipt through final disposition with secret redaction and bounded retention.
- [ ] Browser critical-workflow suite and accessibility acceptance are recorded.
- [ ] Inference metrics have validated sources/units and benchmark methodology is reproducible.
- [ ] Viewer memory inspection, correction, retention and deletion semantics are tested.
- [ ] Profiles cannot weaken protected controls; moderation dry-run has zero outbound side effects.
- [ ] Backup verification and non-production restore/rollback drills are recorded.
- [ ] Privacy inventory matches actual data storage and transfer behaviour.
- [ ] README, setup docs, development docs and changelog match the released implementation.
- [ ] Full local automated verification passes on the release candidate; exact commit and environment are recorded.
- [ ] Controlled Streamer.bot and llama.cpp live acceptance is recorded.
- [ ] Known limitations, deferred items and operator actions are documented.
- [ ] No GitHub Actions have been introduced.

## 19. Step-by-step development plan

This section is the execution order for Future Ideas. Follow it in sequence unless a dependency or newly discovered risk justifies a documented change. The file paths below are **starting points identified in the V1.2 codebase**, not a requirement to force new responsibilities into an unsuitable module. Before editing, inspect the current implementation and tests on `develop`; reuse existing contracts and helpers where safe.

### Development rules for every step

1. Start from an up-to-date `develop` branch and confirm the working tree is understood. Do not develop Future Ideas on `main`.
2. Read this roadmap and the relevant V1.2 implementation/tests before changing code.
3. Identify the existing owner/module for the behaviour. Prefer a small focused module over adding unrelated logic to the large runtime or web handler.
4. Write down the intended input, output, state changes, failure behaviour and prohibited side effects before implementation.
5. Add or update tests alongside the change. Use fake Streamer.bot, fake inference and temporary application data; never point automated tests at production services.
6. Implement the smallest complete vertical slice. Keep existing V1.2 defaults and compatibility unless an explicit migration is part of the task.
7. Run the focused test module first, then the relevant broader test batch. Run the complete local verification suite at phase boundaries and before release.
8. Inspect the diff for secrets, unsafe defaults, unbounded state, accidental data migrations and unrelated changes.
9. Update the relevant checklist in this roadmap only when its evidence requirement is met. Record commit SHA, exact commands, results, environment and remaining limitations.
10. Do not merge/promote to `main` until the release gates are satisfied and the operator explicitly requests release promotion. Never add GitHub Actions.

### Step 0 — Establish the Future Ideas development baseline

- [ ] Confirm the current branch is `develop`, inspect `git status --short`, and record the starting commit SHA.
- [ ] Read `FUTURE_IDEAS.md`, `ROADMAP_V1.2.md`, `docs/DEVELOPMENT_TESTING_AND_VERIFICATION.md` and the relevant sections of `README.md`.
- [ ] Run the existing local verification suite before feature work and save the report; distinguish baseline failures from regressions introduced later.
- [ ] Confirm the current test discovery, fixture conventions and test isolation helpers in `tests/_test_environment.py`, `tests/support/` and `run-tests.sh`.
- [ ] Inventory current event and runtime responsibilities using `event_policy.py`, `event_dispatch_policy.py`, `headless_event_policy.py`, `headless_stream_context.py`, `stream_context.py`, `headless_runtime.py` and their tests.
- [ ] Inventory existing event fixtures/simulation in `tests/fixtures/streamerbot_events_v1.json`, `tests/support/streamerbot_simulator.py`, `tests/test_streamerbot_event_fixtures.py` and `tests/test_streamerbot_event_simulator.py`.
- [ ] Record known baseline issues and do not silently fold unrelated V1.2 cleanup into Future Ideas feature commits.

**Step 0 exit gate:** Baseline commit, test result, environment and current event-flow map are recorded. No feature is marked complete by this inspection.

### Step 1 — Correct project documentation and define contracts

- [x] Update README release status to stable V1.2.0 and active Future Ideas development on `develop`; replace stale V1.1 status/navigation with current roadmap links.
- [ ] Verify every README command and linked document against the actual scripts and repository paths before changing its wording. (Roadmap links were checked against the `develop` tree; the complete command/link audit remains open.)
- [x] Create `docs/STREAMERBOT_EVENT_SUPPORT_FUTURE_IDEAS.md` from the currently implemented Streamer.bot subscriptions and payload handling; distinguish fallback subscriptions, fixture-backed events and dynamic provider catalog entries.
- [x] Trace representative event payloads through the existing chat payload parsers, `headless_event_policy.py`, `streamerbot_protocol.py` and the runtime receive/dispatch path. No `stream_events.py` module exists in the current tree.
- [x] Record source event name, observed fields, actor/target semantics, timestamp/ID behaviour, category, response gates and malformed-payload disposition for each currently supported or fixture-backed event in the matrix.
- [x] Compare the matrix against the existing synthetic fixture corpus and contract tests; no unverified provider payloads were added.
- [x] Define normalized event contract version 1 and the initial trace disposition/reason vocabulary in the matrix; added the explicit protocol version constant.
- [~] Added normalized-envelope contract tests; existing fixture/protocol tests cover valid, partial/missing data, unknown event names, malformed envelopes and duplicate delivery. Focused test execution is still required.

**Likely starting files:** `README.md`, `stream_events.py` (confirm existence/ownership first), `chat_event_payload.py`, `headless_chat_payload.py`, `event_policy.py`, `headless_event_policy.py`, `tests/fixtures/`, `tests/test_streamerbot_event_fixtures.py`.

**Step 1 exit gate:** Documentation status is accurate; event support matrix and normalized contract are reviewed; contract tests pass. No new public reaction is enabled.

### Step 2 — Build the end-to-end event test harness

- [ ] Draw the real event path from receive through parse, normalization, policy, context, inference and outbound delivery, naming the actual production functions/classes.
- [ ] Extend the existing Streamer.bot simulator rather than building a parallel fake protocol if its current abstraction is suitable.
- [ ] Add a fake outbound sink that captures chat messages and action attempts, including payload, count and final acknowledgement/failure.
- [ ] Add a fake inference boundary with configurable response, delay, timeout, cancellation, offline and malformed-output behaviour.
- [ ] Ensure test environment setup forces temporary data paths and disables real network/service connections.
- [ ] Create reusable workflow fixtures for addressed chat, non-addressed chat, lifecycle events, subscriptions, raids and moderation events that are actually supported.
- [ ] Add one vertical success test that exercises the full orchestration path without real network access.
- [ ] Add suppression and failure tests proving no inference/outbound side effect occurs when policy blocks the event.
- [ ] Add duplicate, out-of-order, reconnect, queue-full and delivery-failure cases in separate focused tests.
- [ ] Confirm test discovery includes every scenario and that the main local runner executes them.

**Likely starting files:** `tests/support/streamerbot_simulator.py`, `tests/test_streamerbot_event_simulator.py`, `tests/test_headless_runtime.py`, `tests/test_headless_event_policy.py`, `tests/test_event_dispatch_policy.py`, `tests/test_event_reaction_cooldown_dispatch.py`, `run-tests.sh`.

**Step 2 exit gate:** A deterministic workflow harness exists and proves at least one full success, one policy suppression and one failure path. The full scenario matrix remains tracked until completed.

### Step 3 — Implement event intelligence in small slices

- [ ] Implement/adjust normalized event parsing using the contract from Step 1; keep raw source type/provenance available for diagnostics.
- [ ] Implement deterministic event classification and separate context-only events from response-eligible events.
- [ ] Define policy precedence across global controls, subscriptions, category settings, cooldowns and emergency stop; do not let a lower-level profile/event rule override protected controls.
- [ ] Add stable event identity/deduplication using source IDs where possible; define bounded fallback identity and expiry.
- [ ] Add out-of-order handling and bounded grouping only where correlation is reliable; document behaviour when IDs/timestamps are missing.
- [ ] Build event-specific context from validated fields; preserve actor/target distinction and omit unknown values rather than inventing them.
- [ ] Apply privacy filtering before any event context is passed to inference or public response generation.
- [ ] Add tests for each slice before connecting it to the full runtime.
- [ ] Connect the new path to the runtime behind existing opt-in settings; preserve V1.2 defaults.
- [ ] Verify that inference failures, empty output, cancellation and shutdown all end in explicit safe dispositions.

**Likely starting files:** `event_policy.py`, `event_dispatch_policy.py`, `headless_event_policy.py`, `headless_stream_context.py`, `stream_context.py`, `headless_runtime.py`, `tests/test_event_policy.py`, `tests/test_headless_event_policy.py`, `tests/test_headless_stream_context.py`.

**Step 3 exit gate:** Supported event workflows pass success/suppression/failure tests; context-only events cannot reach outbound delivery; all new automatic behaviour remains opt-in pending controlled live acceptance.

### Step 4 — Add event tracing and actionable diagnostics

- [ ] Define a trace record schema and lifecycle/reason codes before adding UI.
- [ ] Generate a correlation ID at event ingress and pass it through event handling, inference and delivery boundaries.
- [ ] Instrument each stage with bounded structured fields and elapsed durations; do not store prompt/output text by default.
- [ ] Centralize secret redaction and viewer-data minimization before records reach persistent storage or exports.
- [ ] Add bounded persistence, retention/cleanup, safe query filters and safe export semantics.
- [ ] Ensure trace write failure cannot stop event processing; test full storage, permission errors and malformed trace records.
- [ ] Expose a read-only API for trace listing/detail with strict validation, pagination and authorization consistent with existing webapp patterns.
- [ ] Add dashboard trace/diagnostics presentation in the existing Monitoring & Maintenance workspace; implement loading, empty, stale and error states.
- [ ] Add tests that follow one correlation ID from ingress through final disposition and tests that scan output for configured secret values.
- [ ] Document reason codes and operator recovery guidance.

**Likely starting files:** `diagnostics.py`, `headless_runtime.py`, `webapp.py`, `web/index.html`, `web/assets/js/app.js`, `web/assets/js/dashboard-live.js`, `tests/test_diagnostics.py`, `tests/test_webapp.py`, `tests/test_web_ui_contracts.py`.

**Step 4 exit gate:** A test event is traceable end-to-end; redaction, retention, pagination and storage-failure behaviour are tested; dashboard does not expose secrets or block runtime processing.

### Step 5 — Establish browser regression and accessibility coverage

- [ ] Inspect existing tooling and supported Arch Linux environment; choose the smallest maintainable browser automation stack compatible with the repository.
- [ ] Document required packages and setup separately from production dependencies; do not make Node.js a deployment requirement unless the selected tool genuinely requires it for development.
- [ ] Create an isolated browser-test app configuration with synthetic data and mocked Streamer.bot/inference boundaries.
- [ ] Add smoke tests for app boot, authentication/setup state and navigation before automating every workspace.
- [ ] Add critical workflow tests in risk order: emergency stop/permissions, configuration save/import, setup, Streamer.bot settings, memory deletion, backup/restore confirmation and model-management presentation.
- [ ] Add API error, timeout, dropped-connection, slow-response and duplicate-submit tests.
- [ ] Add keyboard navigation, focus visibility/order, dialog focus, accessible labels and status announcement checks.
- [ ] Add viewport coverage for the supported desktop/tablet/mobile breakpoints.
- [ ] Capture sanitized screenshots/logs and commit-independent test reports containing tested commit and browser/runtime versions.
- [ ] Add one documented local command to run the suite; integrate it into local verification without any hosted CI.

**Likely starting files:** `web/index.html`, `web/assets/js/`, `tests/test_web_ui_contracts.py`, `tests/test_webapp.py`, `docs/DEVELOPMENT_TESTING_AND_VERIFICATION.md`, `requirements-dev.txt` and a dedicated browser-test directory/tool config chosen after inspection.

**Step 5 exit gate:** Critical browser workflows run locally from a documented command; accessibility automated/manual results and known exceptions are recorded.

### Step 6 — Instrument inference and validate performance metrics

- [ ] Inspect the actual llama.cpp server version/metrics endpoints and the application's inference request/streaming path; list only metrics that can be measured reliably.
- [ ] Define metric names, units, source, aggregation window, availability and reset behaviour.
- [ ] Instrument request queue wait, request duration, first-token latency, prompt/generation timings and token counts only where the relevant data is available.
- [ ] Distinguish measured from derived metrics and return unavailable rather than fabricated values.
- [ ] Separate metrics by model/runtime session so model changes and restarts do not mix samples.
- [ ] Add bounded local sample storage and aggregate calculations; avoid storing prompt or generated text.
- [ ] Add API validation and dashboard panels with source/unit/time-window labels.
- [ ] Build a repeatable local benchmark procedure recording hardware, model/quantization, context, parallel slots and runtime configuration.
- [ ] Test failed requests, incomplete streams, model reload, runtime restart, missing metrics and small sample sizes.

**Likely starting files:** `llama_runtime.py`, `llama_cpp_backend.py` (confirm exact path), `headless_runtime.py`, `model_manager.py`, `diagnostics.py`, `webapp.py`, corresponding inference/runtime/webapp tests and monitoring UI assets.

**Step 6 exit gate:** Every displayed metric has a validated source and unit; session boundaries and missing-data behaviour are tested; benchmark instructions are reproducible locally.

### Step 7 — Harden viewer memory lifecycle and controls

- [ ] Map current viewer records, facts, summaries, conversations, indexes and caches to their storage paths and deletion APIs.
- [ ] Verify current Twitch stable-ID scoping and ensure display-name changes never merge identities.
- [ ] Define provenance fields and distinguish directly stated facts from generated summaries/derived topics.
- [ ] Define eligible source categories and exclude sensitive/private categories from memory contribution.
- [ ] Set independent bounds/retention for raw history, facts, summaries and derived indexes.
- [ ] Implement inspection and correction before expanding automatic extraction.
- [ ] Implement deletion propagation through every active store/cache/index and test that deleted data cannot reappear from derived summaries.
- [ ] Clarify backup semantics: deletion from active data does not silently imply removal from older backup archives.
- [ ] Add cross-viewer isolation tests for API output and inference context.
- [ ] Keep memory owner-controlled and preserve the existing disabled-by-default behaviour.

**Likely starting files:** `viewer_memory.py` (confirm exact path), `viewer_conversation_memory.py`, `channel_conversation_memory.py`, `headless_chat_identity.py`, `headless_chat_history.py`, `headless_runtime.py`, `tests/test_viewer_memory.py`, `tests/test_viewer_conversation_memory.py`, `tests/test_viewer_memory_context.py`, `tests/test_headless_chat_identity.py`.

**Step 7 exit gate:** Identity isolation, provenance, correction, retention and deletion propagation pass tests; owner controls remain authoritative.

### Step 8 — Add personality profiles and moderation dry-run

- [ ] Design a validated profile schema that can only override explicitly permitted prompt/style/event-policy fields.
- [ ] Keep permissions, credentials, emergency stop, action allowlists and trusted-action rules outside profile configuration.
- [ ] Implement explicit operator profile switching and effective-configuration preview before considering automatic switching.
- [ ] Add persistence/restart recovery and tests for invalid profile, interrupted save and deleted active profile.
- [ ] Inventory moderation event semantics from supported Streamer.bot payloads; map actor, target and moderator fields.
- [ ] Add event-specific moderation response policy with conservative defaults.
- [ ] Add dry-run at the outbound boundary so no chat message or action can escape while previewing.
- [ ] Ensure model output cannot select arbitrary moderation actions; keep guarded actions allowlisted and owner-configured.
- [ ] Add tests for target mismatch/missing target, unknown event, disabled policy, emergency stop and dry-run zero-side-effects.
- [ ] Perform controlled test-channel acceptance before enabling any new live behaviour.

**Likely starting files:** `config_profiles.py`, `character_profile.py`, `personality.py`, `event_policy.py`, `headless_event_policy.py`, action permission/validation modules and their existing tests.

**Step 8 exit gate:** Profile safety boundaries and dry-run zero-side-effects are proven by tests; live moderation-related behaviour remains disabled until controlled acceptance.

### Step 9 — Upgrade, backup and privacy lifecycle

- [ ] Inventory persisted schemas and migration entry points; define compatibility checks before destructive operations.
- [ ] Add backup manifest/version metadata and integrity verification using safe archive/path handling.
- [ ] Test corrupt, truncated, incomplete and incompatible backups using disposable directories.
- [ ] Define restore replacement scope and pre-restore recovery behaviour; preserve model/data volumes during normal upgrades.
- [ ] Exercise interrupted upgrade, failed health check and migration rollback on a non-production instance.
- [ ] Build a data inventory from actual runtime writes, APIs and storage locations; include backups and derived data.
- [ ] Add safe per-category retention settings only where enforcement is reliable.
- [ ] Add bounded export and deletion workflows with explicit result reporting and derived-data handling.
- [ ] Verify the privacy inventory against implementation and explain local, Streamer.bot and inference-server data boundaries.
- [ ] Record a non-production restore and rollback drill with exact versions and outcomes.

**Likely starting files:** `backup_manager.py`, `migration_manager.py`, `config_transfer.py`, `restore.sh`, `backup.sh`, viewer-memory storage modules, `webapp.py` and related backup/migration/webapp tests.

**Step 9 exit gate:** Backup integrity, restore and rollback failure paths are tested; non-production drill is recorded; data inventory matches actual storage and transfer behaviour.

### Step 10 — Decide conditional multi-operator access

- [ ] Ask whether more than one person needs dashboard access and what tasks each person must perform.
- [ ] If no real need is confirmed, mark this priority deferred with the decision and date.
- [ ] If needed, write the threat model, deployment assumptions, account bootstrap/recovery plan and role/permission matrix before coding.
- [ ] Map every protected API route and enforce authorization server-side.
- [ ] Add audit attribution without logging credentials or sensitive payloads.
- [ ] Test direct API privilege escalation, session expiry/revocation and role boundaries.

**Step 10 exit gate:** Written decision recorded. No account system is built solely because it appears on the roadmap.

### Step 11 — Release hardening and Future Ideas acceptance

- [ ] Review every priority and mark complete/deferred/blocked only with evidence.
- [ ] Run focused tests for changed modules, then the complete local automated test suite.
- [ ] Run syntax/compile/Compose checks available in the supported environment and retain the full report.
- [ ] Run the full browser regression and accessibility checks; record browser/OS/runtime and tested commit.
- [ ] Complete controlled Streamer.bot and llama.cpp live acceptance on test instances.
- [ ] Complete non-production backup restore and upgrade/rollback drills.
- [ ] Review secrets, permissions, network exposure, privacy, bounded storage and migration compatibility.
- [ ] Update README, development/testing docs, operator guides, changelog and version metadata as appropriate for the release candidate.
- [ ] Record known issues, deferred scope and operator upgrade actions.
- [ ] Obtain explicit release approval before promoting the candidate to `main`; no GitHub Actions.

**Step 11 exit gate:** All release completion gates in Section 18 are met or explicitly deferred with accepted rationale; exact release-candidate commit and verification evidence are recorded.

### Development handoff rule

At the end of each implementation session, update three things before moving to the next task:

1. The relevant work-package checkboxes/status and any changed acceptance criteria.
2. The implementation and verification log with commit SHA, commands, results and limitations.
3. The next concrete development step, including prerequisites and the exact tests to run.

Never mark a phase complete based only on code review, a planned test, or a test that was not actually run.

### Future Ideas Step 1 — Event support inventory and normalized contract — 2026-12-21

- Corrected README release status/navigation: V1.2.0 is stable on `main`; Future Ideas development is active on `develop`. Commit: `3273b20334646a9af2c66445d5819485ee1575cc`.
- Added `docs/STREAMERBOT_EVENT_SUPPORT_FUTURE_IDEAS.md`, documenting the runtime's required fallback Twitch subscriptions, the fixture-backed Twitch/OBS event families, actor/target limits, payload/timestamp normalization, malformed/unknown/duplicate handling and initial trace disposition/reason vocabulary. It explicitly does not claim live provider acceptance or support for every catalog event. Commit: `5bb9acc7cf663919e55e75cfa925c0ecda8cd49d`.
- Added `NORMALIZED_EVENT_CONTRACT_VERSION = 1` to `streamerbot_protocol.py`. Commit: `11bc99e8ad28bc58bc30378d01501bc4f48129d2`.
- Added focused tests for the versioned dataclass field contract, partial/invalid timestamps, preserved unknown provider fields, legacy metadata and malformed envelopes. Commit: `10c5fd062b78cabc42443d1c24a1783d381619ec`.
- Updated `CHANGELOG.md`. Commit: `10c31b47643749b47df840cfc86793433db79e3b`.
- Verification: static source/fixture/tree review only. Tests were added but **not run**; no build, browser check, live Streamer.bot/Twitch/OBS check, deployment or GitHub Actions run. README's full command/link audit remains incomplete. The Step 1 exit gate is therefore still open.
- Next: finish the README command/link audit, run the focused protocol/fixture tests when authorized, resolve any failures, then proceed to Step 2's end-to-end fake-sink workflow harness. Do not enable new public reactions.

### README documentation audit — 2026-12-21

- Audited all README local Markdown links against the develop tree: all local targets exist (FUTURE_IDEAS.md, ROADMAP_V1.2.md, ROADMAP.md and LICENSE). The README's referenced shell-script paths exist in the tree. Reviewed the documented production updater, volume-preserving stop command, backup/restore commands and explicit warning against routine docker compose down -v.
- Found and corrected one stale deployment paragraph that still referred to V1.1; it now states V1.2.0 is stable on main and Future Ideas development on develop is not deployed by docker-deploy.sh. README commit: c689428ad38b878af3ac4eb01b41884925de3bed.
- Updated the 3.1 and 14.1 checklists to distinguish completed documentation/source work from remaining provider-specific fixture evidence, test execution, full command verification and workspace-name checks.
- Static documentation/tree inspection only. No shell commands, tests, builds, browser checks, live integrations or deployments were run. No GitHub Actions used.

## 20. Implementation and verification log

Append dated entries here as work is delivered. Each entry must identify scope, commit(s), tests/commands and results, environment, and any remaining limitations. Do not record planned work as completed.

### Planning baseline — 2026-12-21

- Created the Future Ideas roadmap after the V1.2.0 stable baseline.
- Carried forward the prior product-gap candidates beginning with end-to-end workflow testing; multi-platform chat adapters remain explicitly excluded.
- This revision expands the initial workstreams into actionable work packages, deliverables, dependencies, test scenarios and release gates.
- Initial status for all implementation work packages: **not started**. This document is a plan, not implementation evidence.
- Known documentation issue identified during planning: README contains stale V1.1 status/deployment wording and V1.1 roadmap navigation; track its correction under Priority 12.
- No production code changes, tests, browser checks, live checks or deployment were performed as part of this roadmap expansion.
- No GitHub Actions used.
