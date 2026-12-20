# LocalCast AI — V1.3 Roadmap

**Status:** Planning / candidate scope — implementation has not started unless a work package below is explicitly marked complete with evidence.  
**Baseline:** Stable V1.2.0  
**Target branch:** `develop`  
**Release branch:** `main` (stable releases only)  
**Purpose:** Turn the V1.2 product-gap review into an actionable, testable delivery plan for V1.3.

> Roadmap status is evidence-based. A task is not complete because code exists or a test was written: implementation, regression coverage, relevant verification and documentation must all be recorded. User-performed live checks may be recorded as operator-confirmed, not assistant-verified.

## 1. Release direction and scope

V1.3 strengthens the existing self-hosted LocalCast AI architecture: Twitch chat through Streamer.bot, local llama.cpp inference with GGUF models, owner-controlled behaviour, and a browser dashboard. The priorities are more reliable event understanding, traceable decisions, measurable inference, safer data handling and repeatable verification.

### Explicit scope boundary

The prior product-gap item 1 — multi-platform chat adapters (including YouTube and Kick) — is **not part of V1.3**. The roadmap begins with the prior item 2 and carries forward the remaining candidate improvements. Do not add platform adapters, platform-specific OAuth flows, or multi-platform identity/routing abstractions as incidental work. Record a separate proposal for a later release if required.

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
- [-] **Deferred** — intentionally moved out of V1.3 with a reason.

Do not mark an entire priority complete when only one subtask is finished. Record the commit SHA, exact command, result, environment and known limitations for verification. Distinguish automated tests, browser tests, controlled live tests and operator-reported results.

## 3. Priority 1 — Stream event intelligence and response quality

**Outcome:** The bot interprets supported stream events consistently, builds useful context and only speaks when policy explicitly permits it.

### 3.1 Supported-event inventory and contracts

- [ ] Inventory the event types and payload fields actually exposed by the currently supported Streamer.bot integration and the application's current subscriptions.
- [ ] For each event, document required, optional and nullable fields; actor, target and moderator identity semantics; timestamps/IDs; and expected behaviour when fields are absent.
- [ ] Define a normalized internal event representation without losing source event type or provenance.
- [ ] Version or otherwise make changes to normalized event contracts detectable by tests.
- [ ] Maintain fixtures based on sanitized representative payloads; do not commit real viewer secrets or unnecessary personal data.
- [ ] Explicitly classify unsupported, unknown and malformed event types. Unknown events must not be guessed into a supported action.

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

- [ ] Audit current viewer identity keys and ensure Twitch user IDs remain the authoritative scoped identity for current V1.3 chat.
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

**Status:** Conditional discovery only until a genuine multi-operator deployment requirement is confirmed. Do not let this work delay core V1.3 reliability.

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

**Outcome:** Documentation describes the actual V1.2.0 baseline and V1.3 development branch, supported architecture and verified operator procedures.

### 14.1 Project status and navigation

- [ ] Update README status to identify V1.2.0 as the stable baseline and V1.3 as active development on `develop`.
- [ ] Replace stale V1.1 release/deployment wording and links where they misrepresent current status.
- [ ] Link the current V1.2 and V1.3 roadmaps and explain stable versus development branches.
- [ ] Ensure referenced documents, scripts and dashboard workspace names exist.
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

## 17. Explicit non-goals for V1.3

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

V1.3 is not complete until all release-scope work is either accepted or explicitly deferred with rationale, and the following evidence is recorded:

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

## 19. Implementation and verification log

Append dated entries here as work is delivered. Each entry must identify scope, commit(s), tests/commands and results, environment, and any remaining limitations. Do not record planned work as completed.

### Planning baseline — 2026-12-21

- Created the V1.3 roadmap after the V1.2.0 stable baseline.
- Carried forward the prior product-gap candidates beginning with end-to-end workflow testing; multi-platform chat adapters remain explicitly excluded.
- This revision expands the initial workstreams into actionable work packages, deliverables, dependencies, test scenarios and release gates.
- Initial status for all implementation work packages: **not started**. This document is a plan, not implementation evidence.
- Known documentation issue identified during planning: README contains stale V1.1 status/deployment wording and V1.1 roadmap navigation; track its correction under Priority 12.
- No production code changes, tests, browser checks, live checks or deployment were performed as part of this roadmap expansion.
- No GitHub Actions used.
