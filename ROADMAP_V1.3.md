# V1.3 Development Roadmap

Status: active development on `develop`. V1.2.0 remains the stable release on `main`. This roadmap is an implementation/acceptance tracker; a source change or added test is not considered verified until the relevant test or operator acceptance evidence is recorded.

## Current direction

V1.3 focuses on complete Streamer.bot event coverage and identity correctness, with careful expansion of native command/redeem handling. Preserve fail-closed behaviour: no public output, inference, random result, queue admission or action should occur until event identity, profile mapping, permissions and delivery/idempotency semantics are verified.

## Progress checkpoint — 2026-12-24

### Implemented foundations (source exists; current-head test execution not independently verified here)

- Added a bounded asynchronous command-dispatch handoff and a dedicated queue/deduplication test module.
- Added a command-subscription planner and opt-in subscription-planning tests.
- Added a safe native command-event observer and tests. It validates/correlates command events to configured profiles but deliberately performs no inference, queue admission, random roll, action or public output. Delivery identity remains explicitly unverified.
- Added Twitch moderation target/actor identity hardening and regression coverage.
- Documented the native Twitch Get Users lookup contract, including OAuth token/client pairing, expiry, failure classification and privacy constraints. The contract explicitly states that the native OAuth client, credential storage, token lifecycle and API request are not implemented yet.

### Acceptance status

- [ ] Run the focused command queue, subscription planner and observer tests against the current `develop` HEAD.
- [ ] Run the complete local offline verification suite (`bash run-tests.sh --all`) and retain the report with tested commit SHA, Python version, test count, coverage report and clean/dirty worktree state.
- [ ] Verify native command event schemas and subscription behaviour against a live Streamer.bot instance without enabling public output.
- [ ] Establish a trustworthy provider delivery/idempotency identity before enabling command dispatch; prove duplicate/replayed events cannot produce duplicate output.
- [ ] Complete the native Twitch viewer lookup adapter: secure client credentials, app-token acquisition/expiry handling, bounded HTTP requests, 401/403/429/transient error handling, redaction and tests. Do not request or persist email.
- [ ] Integrate validated command events with permission checks, bounded queue admission, inference/template execution and the existing outbound sink only after the above safety gates pass.
- [ ] Run end-to-end replay tests through event parsing, identity resolution, policy, context, inference/fake sink and outbound acknowledgement; assert prohibited side effects as well as expected output.
- [ ] Perform live operator acceptance for reconnects, event bursts, duplicate delivery, cancellation, queue saturation, model failure and Streamer.bot acknowledgement failure.

## Response-quality and unexpected-output investigation

Treat unexpected or malformed chat responses as a tracked reliability workstream, not as isolated prompt tweaks.

- [ ] Collect reproducible, sanitized examples with the model identifier/revision, relevant generation settings, prompt/context boundaries and runtime state; never include secrets or unnecessary viewer data.
- [ ] Classify each failure as prompt/personality, context assembly, event-to-user attribution, model behaviour, generation parameters, queue/concurrency, response parsing or outbound delivery.
- [ ] Build deterministic offline replay fixtures for each confirmed failure and assert both the expected response contract and prohibited side effects.
- [ ] Add regression tests before changing production behaviour; distinguish a model-quality limitation from a code defect.
- [ ] Verify fixes across representative models and normal/edge-case messages, then perform live Twitch acceptance.

## Cross-cutting remaining work

- Improve application-only coverage reporting; do not treat repository-wide coverage (which includes tests/tooling) as application coverage or chase a percentage.
- Continue scenario-focused coverage of high-risk runtime and web/API branches.
- Maintain browser/accessibility and live integration acceptance as explicit evidence-based gates.
- Keep secrets, raw viewer messages and provider payloads out of logs and diagnostics.
- Update this roadmap when implementation or acceptance evidence changes.

## Scope constraints

- Active inference is llama.cpp with GGUF models.
- Stable release and development branch are separate: do not present `develop` as production-ready.
- Verification is local/manual; do not use GitHub Actions.
