# LocalCast AI — V1.3 Roadmap

**Status:** Planning / candidate scope  
**Baseline:** Stable V1.2.0  
**Branch:** `develop`  
**Purpose:** Define the next product-development work after V1.2. This roadmap is a prioritised plan, not a claim that the listed capabilities are implemented or that every candidate is guaranteed for release.

## V1.3 direction

V1.3 should make LocalCast AI more context-aware during live streams, easier to diagnose, more thoroughly tested, and more measurable under real inference workloads. It should strengthen the existing self-hosted, local-inference and Streamer.bot architecture before expanding into larger platform or account-management changes.

**Explicit scope decision:** The previously proposed item 1, multi-platform chat adapters (YouTube/Kick/etc.), is not included in this V1.3 roadmap. The V1.3 scope starts with the previously proposed item 2 and carries forward the remaining candidate improvements. Multi-platform support can be evaluated separately for a later release.

## Priority 1 — Stream event intelligence and response quality

### 1.1 Understand more of the live stream

- Build richer event context for viewer arrivals, returning viewers, raids, subscriptions, gifted subscriptions, milestones and moderation events, using event types actually exposed by the configured Streamer.bot integration.
- Distinguish events that should update internal context from events that warrant a public response.
- Correlate related events into bounded stream moments instead of treating every event as unrelated.
- Prevent repetitive reactions through deduplication, cooldowns and event significance policies.
- Keep event-specific identity fields explicit; never confuse the event target with its actor or moderator.
- Preserve owner-controlled subscriptions, permissions, emergency stop and outbound-action safeguards.

**Acceptance criteria**
- Representative event fixtures cover supported event types, missing/partial payloads, duplicate delivery and out-of-order delivery.
- Tests prove context-only events do not produce public messages.
- Tests prove response-worthy events obey permissions, cooldowns, emergency stop and delivery constraints.
- Live acceptance is performed against a dedicated/test Streamer.bot setup before enabling new automatic reactions in production.

### 1.2 End-to-end event workflow tests

- Add deterministic workflow tests that replay representative chat, moderation, subscription, raid and lifecycle events through event parsing, policy, context construction, inference orchestration and a fake outbound sink.
- Assert both expected responses and prohibited side effects.
- Cover offline inference, timeout, cancellation, reconnect, malformed payload and outbound-delivery failure paths.
- Keep tests isolated from real Twitch/Streamer.bot accounts and production data.

**Acceptance criteria**
- Each supported high-value workflow has at least one success, suppression and failure-path scenario.
- Tests assert the complete decision and delivery outcome, not only helper return values.
- The full local test runner includes these tests and reports their results.

## Priority 2 — Explainability and operational observability

### 2.1 Event-to-response tracing

- Provide a bounded, searchable trace for each incoming event.
- Record event receipt, normalization, policy decisions, context selection, inference start/end, response disposition and Streamer.bot delivery acknowledgement.
- Assign correlation IDs that connect related log entries across the event and inference pipeline.
- Explain why the bot responded, suppressed a response, skipped inference or failed to deliver.
- Redact credentials, dashboard tokens and sensitive viewer data; apply bounded retention and safe log export.

**Acceptance criteria**
- An operator can follow a sample event from receipt to final disposition using one correlation ID.
- Suppressed events have a human-readable reason.
- Trace output never exposes configured secrets and respects the configured data-retention boundary.
- Logging remains bounded under event bursts and does not block the event worker.

### 2.2 Diagnostics and recovery

- Improve actionable diagnostics for Streamer.bot disconnects, inference failures, queue saturation, model-load errors and delivery failures.
- Distinguish transient, recoverable and operator-action-required conditions.
- Provide safe recovery guidance without silently retrying non-idempotent actions.
- Retain enough diagnostic context to troubleshoot a failure after the immediate UI notification disappears.

## Priority 3 — Dashboard quality, browser and accessibility verification

- Establish automated real-browser regression coverage for all major workspaces and critical workflows.
- Test responsive layouts at supported viewport sizes.
- Test keyboard-only navigation, focus order, visible focus, dialogs and screen-reader labels/announcements.
- Exercise save/load, import/export, backup/restore, permission editing, setup completion, emergency stop and unsaved-change flows.
- Exercise slow responses, dropped connections, server errors, duplicate clicks and recovery/reconciliation states.
- Keep browser tests local and deterministic; do not use GitHub Actions.

**Acceptance criteria**
- A documented browser test command runs the critical dashboard suite on the supported development environment.
- Critical workflows have assertions for both successful and failed API responses.
- Keyboard and accessibility checks cover navigation, forms, dialogs and status feedback.
- Browser-test results are retained with the tested commit and environment metadata.

## Priority 4 — Inference performance and model visibility

### 4.1 Runtime performance metrics

Expose useful local inference metrics in the dashboard, where available from llama.cpp or the application runtime:

- Time to first token.
- Prompt processing and generation duration.
- Tokens per second.
- Queue wait time and active/queued request counts.
- Context/token usage and configured context limit.
- KV-cache or memory pressure when the backend exposes reliable measurements.
- Model load duration, load failures and runtime restarts.

### 4.2 Model comparison and operational guidance

- Provide per-model performance summaries using comparable workloads.
- Make measurement limitations and unavailable metrics explicit.
- Avoid uploading prompts, viewer conversations or model outputs to external services.
- Keep raw samples bounded and provide aggregate summaries.

**Acceptance criteria**
- Metrics are labelled with source, units and availability; unsupported measurements are not fabricated.
- Metrics remain correct across model changes, restarts and failed requests.
- A repeatable local benchmark procedure documents hardware, model, quantization, context and runtime settings.

## Priority 5 — Viewer intelligence and memory controls

- Improve recurring-viewer recognition while avoiding identity collisions and treating platform identity as scoped data.
- Create bounded long-term summaries from relevant interactions rather than retaining unlimited raw conversation.
- Track recurring topics and interests only when useful to the companion experience.
- Provide operator inspection of remembered facts, their source/context and why they were retained.
- Provide clear controls to correct or forget individual facts and viewer profiles.
- Define retention and deletion behaviour for summaries, raw events and derived context.

**Acceptance criteria**
- Tests cover identity collisions, missing identity, renamed viewers, retention expiry and deletion propagation.
- Memory inspection distinguishes source facts from model-generated summaries.
- Deletion is verified across all relevant stores and derived summaries.
- Sensitive or private event categories are excluded according to policy.

## Priority 6 — Personality and stream-mode profiles

- Support named personality/mode profiles such as Gaming, Just Chatting, announcements and special events.
- Define which prompt, response style and event policies each profile may change.
- Support explicit operator switching first; consider event-driven switching only with clear allowlists and safeguards.
- Make the active profile visible and auditable.
- Prevent profile changes from overriding safety, permissions, emergency stop or trusted-action policy.

**Acceptance criteria**
- Profile switching is validated, persisted and recoverable after restart.
- Tests prove protected safety and permission settings cannot be weakened by a profile.
- Automatic switching, if implemented, is opt-in and has deterministic trigger/precedence rules.

## Priority 7 — Moderation policy controls

- Add configurable event-specific response policies and suppression rules.
- Provide a dry-run/preview mode that shows the proposed decision without sending a public message or executing an action.
- Strengthen target/actor verification and missing-target handling.
- Define escalation boundaries and ensure the bot does not invent moderation actions.
- Record why a moderation-related response was generated, suppressed or rejected.

**Acceptance criteria**
- Dry-run mode is proven to have no outbound side effects.
- Tests cover ban, timeout, unban, kick and unknown/malformed event distinctions where supported by Streamer.bot.
- Missing or ambiguous targets never result in naming or acting on an inferred person.
- Live moderation behaviour is verified in a controlled test channel before production use.

## Priority 8 — Upgrade, backup and recovery confidence

- Add pre-upgrade compatibility checks for application configuration and persisted data.
- Verify backup integrity before presenting a backup as restorable.
- Make schema/config migration status visible and actionable.
- Document and rehearse rollback using preserved data/model volumes.
- Test interrupted upgrades and failed migrations without destroying the last known-good state.

**Acceptance criteria**
- Upgrade and rollback procedures are documented for the supported deployment path.
- Automated tests cover invalid backups, interrupted operations and migration failures.
- A restore drill is completed on a non-production instance and recorded before release.
- No upgrade path silently deletes user configuration, model files or persistent data.

## Priority 9 — Multi-operator access control (conditional)

This work is conditional on a confirmed need for more than one dashboard operator.

- Evaluate named local accounts and role-based permissions.
- Define least-privilege roles such as viewer/read-only, operator and administrator.
- Audit sensitive configuration changes and runtime actions.
- Avoid treating a shared dashboard token as a user identity.

**Acceptance criteria**
- Threat model and deployment requirements are documented before implementation.
- Authorization is enforced server-side for every protected operation.
- Tests cover privilege escalation, session expiry and audit-log redaction.

## Priority 10 — Privacy and data lifecycle centre

- Provide a clear inventory of retained data categories and which features use them.
- Explain retention defaults and allow safe per-category retention configuration where feasible.
- Support export and deletion workflows for relevant stored data.
- Include derived summaries and indexes in deletion semantics.
- Provide concise privacy/disclosure text that stream operators can adapt for viewers.

**Acceptance criteria**
- Data inventory matches actual storage paths and runtime behaviour.
- Export and deletion tests verify all applicable stores, including derived data.
- Retention configuration has safe bounds and cannot disable essential security/audit protections.
- Documentation explains what is local, what is sent to Streamer.bot and what is sent to the inference server.

## Priority 11 — Documentation and release consistency

- Update README project status, version and roadmap references to reflect stable V1.2.0 and active V1.3 development.
- Reconcile installation, update and deployment instructions with the current deployment scripts and Compose configuration.
- Document the supported inference architecture as llama.cpp with GGUF models; preserve historical migration notes without presenting the retired backend as a current dependency.
- Keep development/testing instructions aligned with the actual test runner and supported Arch Linux workflow.
- Document new event policies, trace interpretation, metrics and privacy behaviour as those features land.

**Acceptance criteria**
- README no longer describes V1.1 as the current implementation/release status.
- All linked roadmap and setup documents exist and point to the correct version.
- Documented commands are checked against the current scripts/configuration.
- Release notes distinguish implemented work from deferred or conditional scope.

## Cross-cutting engineering requirements

- Preserve the self-hosted/local-first design.
- Keep llama.cpp as the active inference backend; do not reintroduce the retired inference backend as a V1.3 dependency.
- Keep Streamer.bot as the integration boundary for supported stream events and actions.
- Maintain strict validation, bounded resource use, secret redaction and safe failure behaviour.
- Add focused regression tests with each production change.
- Update this roadmap when scope, implementation status or acceptance evidence changes.
- Run the local verification runner; record the exact commit, environment, test count and coverage artefacts.
- Perform live acceptance only on controlled test instances/channels.
- Never use GitHub Actions.

## Suggested delivery sequence

1. Documentation/version consistency and event-policy design.
2. End-to-end event workflow test foundation.
3. Event intelligence improvements and event-to-response tracing.
4. Browser regression and accessibility coverage.
5. Inference performance metrics and repeatable benchmarks.
6. Viewer memory inspection/retention improvements.
7. Personality profiles and moderation policy controls.
8. Upgrade/restore drills and privacy/data lifecycle centre.
9. Evaluate multi-operator access only if operator demand justifies it.

## Release completion gates

V1.3 should not be considered complete until:

- All release-scope acceptance criteria are either met or explicitly deferred with rationale.
- The full local automated verification suite passes on the release candidate.
- Browser and accessibility acceptance is recorded.
- Streamer.bot and llama.cpp live acceptance is recorded on controlled instances.
- Backup restore and upgrade/rollback drills are recorded.
- Documentation and changelog match the shipped behaviour.
- The roadmap records tested commit/environment and any known limitations.

**Current implementation status:** No V1.3 items in this document are marked complete merely by being planned. Implementation and verification status must be updated as work is delivered.
