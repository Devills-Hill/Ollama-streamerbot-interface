> **Superseded for forward planning:** see [ROADMAP_V2.0.md](ROADMAP_V2.0.md), the canonical unified roadmap for replacing the required Streamer.bot instance. This file is retained as historical design and implementation evidence; update the V2.0 roadmap for current scope and status.

# V1.5 Roadmap — Platform Independence

> Status: implementation in progress; provider-neutral contracts and compatibility integration exist, but no V1.5 release acceptance is implied.
> Branch: `develop`
> Scope: make the application own its event, command, redemption, response and output lifecycle, with Streamer.bot as an optional provider adapter.
> Repository constraint: this roadmap applies only to `the project repository`.

## Product objective

Remove Streamer.bot as a mandatory runtime dependency. The application must be able to connect directly to supported streaming platforms, receive their events, evaluate native Commands & Redeems profiles, generate configured values, produce responses and deliver chat output.

Streamer.bot remains supported as an optional compatibility/integration provider for users who want its broader automation ecosystem. Disconnecting or not installing Streamer.bot must not disable native platform features.

V1.5 builds on the V1.4 Commands & Redeems domain work. It must not bypass or replace the V1.4 safety, profile, preview, cooldown, permission, RNG, idempotency or migration requirements.

## Architectural direction

Introduce provider-neutral domain contracts between platform adapters and the existing application services:

```text
 Twitch / Kick / YouTube / Streamer.bot (optional)
                     |
             Provider adapters
       auth, events, discovery, output
                     |
             Normalized event bus
                     |
       Commands & Redeems / Event services
                     |
       profiles, permissions, cooldowns,
          rate limits, idempotency, RNG
                     |
          response / inference service
                     |
             Output dispatcher
                     |
       platform-specific chat transports
```

- The domain layer must not import provider SDKs or depend on provider-specific payload structures.
- Provider adapters translate documented provider payloads into versioned, validated normalized event contracts.
- Every normalized event retains provider/platform identity and a provider-scoped delivery identity when the provider supplies one. Never fabricate an exactly-once guarantee when the provider has no stable event ID.
- Profile identity is platform-aware and stable (provider + platform + resource identity). Display names are labels, not primary keys.
- A profile may target one platform or an explicitly configured set of platforms. Do not assume commands, reward systems, permissions or output capabilities are identical across platforms.
- Inbound event intake must remain responsive; inference and output run through bounded asynchronous workers.
- Global safety controls, emergency stop, outbound permissions, privacy settings and rate limits remain authoritative for every provider.
- No subprocess, shell/Python passthrough, second competing listener, arbitrary action execution or GitHub Actions.

## V1.5 scope and delivery order

### Phase 0 — V1.4 readiness and architecture gate

- Complete and validate the V1.4 native Commands & Redeems subsystem before migrating its transport assumptions.
- Audit the existing runtime, settings, token storage, output transport, generic Events & reactions, runtime-reply API and legacy Streamer.bot script call graph.
- Define provider-neutral contracts for connection state, authentication, capabilities, event envelopes, command/reward discovery, outbound chat, errors and reconnect.
- Define a capability matrix per provider and feature. Unsupported capabilities must be shown as unsupported, not simulated.
- Document token scopes, refresh/revocation behavior, secret storage, data retention and account/channel ownership requirements.
- Keep Streamer.bot as the active supported route until each direct provider feature passes acceptance. No premature removal of existing functionality.

### Phase 1 — Provider framework and application-owned event engine

- Add a provider registry and lifecycle manager (connect, authenticate, disconnect, reconnect, health, capability reporting).
- Add versioned normalized event contracts for chat messages, commands, redemptions/rewards, follows, subscriptions and stream lifecycle events where supported.
- Add a bounded event bus with provider-scoped deduplication, backpressure, queue diagnostics and graceful shutdown.
- Reuse V1.4 profile, validation, permissions, cooldowns, rate limits, RNG and dispatch services through provider-neutral interfaces.
- Keep provider-specific identity and attribution explicit; never substitute broadcaster identity for the triggering viewer/redeemer.
- Add safe offline fixtures and replay tests. Replay and preview must never send live messages or mutate platform state.
- Make the event engine operate with no Streamer.bot connection configured.

### Phase 2 — Native Twitch MVP

Twitch is the first direct provider and the reference implementation.

- Implement official Twitch OAuth authorization for the required broadcaster/bot roles and least-privilege scopes.
- Store and refresh credentials using the application's existing secure secret-storage conventions; never expose tokens in profile APIs, logs or browser state.
- Implement supported EventSub WebSocket/event delivery with reconnect, session recovery, subscription reconciliation and documented event validation.
- Implement native Twitch chat input and chat message output using the currently supported official interfaces.
- Implement command matching and response execution using the shared Commands & Redeems profile engine. Commands are application-managed; they must not require a Streamer.bot command definition.
- Implement channel point reward discovery/management and redemption intake only for capabilities and OAuth scopes officially supported by the selected Twitch APIs.
- Preserve correct redeemer, broadcaster, reward and redemption status attribution.
- Surface missing scopes, revoked authorization, unavailable reward management and platform limits as actionable UI states.
- Add controlled live acceptance for chat, commands, rewards and output, including duplicate/reconnect behavior and emergency stop.

### Phase 3 — Commands & Redeems platform-neutral UX

- Extend Commands & Redeems discovery to show provider/platform filters and per-platform availability.
- Allow users to create application-native commands without first creating them in Streamer.bot.
- Support provider-specific command registration only where a platform officially exposes it; otherwise document that the command is recognized by the application while listening to chat.
- Bind reward profiles to platform reward IDs and preserve platform-specific constraints such as title, cost, user input and redemption status.
- Allow a shared response profile to be reused across platforms only by explicit user choice; retain platform-specific overrides and capability validation.
- Display connection, discovery, authorization, event, cooldown, response and delivery diagnostics by provider.
- Keep unknown, disabled, malformed, unauthorized, duplicate and unsupported events silent.

### Phase 4 — Streamer.bot becomes optional

- Refactor the existing StreamerBotConnection into the optional Streamer.bot provider adapter without breaking its existing connection/settings workflow.
- Preserve the existing Streamer.bot discovery, event subscriptions, command/redeem compatibility and output behavior while routing normalized events into the shared engine.
- Add provider selection and clear status for native platform connections versus Streamer.bot.
- Prevent double processing when the same platform event can arrive through both a direct provider and Streamer.bot. Use verified event identities where possible; otherwise require an explicit single-source selection and fail safe.
- Support migration of existing Streamer.bot command/redeem profiles into platform-aware application profiles as disabled drafts, preserving prompts, templates, RNG and limits.
- Do not delete the Streamer.bot adapter or Python passthrough until V1.4 migration/retirement acceptance and V1.5 parity gates are met.
- Streamer.bot-only capabilities (for example custom actions) remain clearly labelled as requiring Streamer.bot; they must not be presented as native platform capabilities.

### Phase 5 — Additional platform adapters

- Add Kick and YouTube only against their current official, documented APIs and supported account capabilities.
- For each provider, document authentication, event transport, command recognition/registration, reward/redemption support, chat output, rate limits, reconnect and identity semantics before implementation.
- Implement only verified features. Where a platform lacks a capability, provide a precise unsupported/limited state and a safe alternative where one exists.
- Reuse the same normalized event and profile contracts; do not copy the command/redeem business logic into provider-specific modules.
- Require provider-specific contract fixtures, security tests and controlled live acceptance before enabling a feature by default.

### Phase 6 — Documentation, migration and release hardening

- Add setup and troubleshooting guides for native platform connections, OAuth scopes, token revocation, provider limitations and optional Streamer.bot usage.
- Provide export/backup and migration verification for profiles and platform bindings.
- Add upgrade tests for existing Streamer.bot-only installations; preserve settings and avoid surprise connection changes.
- Verify startup, shutdown, reconnect, offline mode, queue saturation, expired tokens, revoked scopes, API failures and partial provider outages.
- Remove any remaining mandatory Streamer.bot assumptions only after a clean-install test succeeds with no Streamer.bot configured.
- Retain generic Events & reactions and the general runtime-reply API unless a separate usage audit proves them obsolete.

## Security and reliability requirements

- OAuth uses least privilege and explicit consent; tokens are stored encrypted/using the established secret mechanism and redacted from all diagnostics.
- Validate provider signatures, session ownership and documented payload schemas where the provider protocol requires them.
- Treat chat, command arguments, reward titles, user input and external metadata as untrusted data.
- Enforce global outbound safety and emergency stop at the final delivery boundary, regardless of provider.
- Use bounded queues, timeouts, retry budgets and dead-letter/suppression diagnostics. Retries must not reroll RNG or create duplicate public output.
- Never claim exactly-once delivery without a provider-supported idempotency mechanism. Prefer at-most-once public delivery when identity is ambiguous.
- Keep user identity, channel identity, broadcaster identity and redeemer identity as separate typed fields.
- Avoid logging raw event packets or credential-bearing request/response data.

## Acceptance criteria

- A clean installation can connect directly to Twitch, receive supported events, execute an application-native command profile, process supported channel point redemptions and send a response without Streamer.bot installed or running.
- The same Commands & Redeems profile engine, permissions, cooldowns, RNG and safety controls are used by native Twitch and optional Streamer.bot event sources.
- Streamer.bot can be disconnected without disabling native Twitch features.
- The application can run its event engine with no Streamer.bot configuration.
- Platform capability gaps are explicit; no undocumented endpoints or invented event fields are used.
- Reconnect, duplicate delivery, expired/revoked tokens, missing scopes, malformed events, queue saturation, offline preview and emergency stop are covered by regression tests.
- Cross-provider event attribution and output routing are verified in controlled tests; ambiguous duplicate sources fail safe.
- Existing installations upgrade without losing Streamer.bot configuration or silently enabling migrated profiles.
- Kick and YouTube are marked complete only after their own documented contract and live acceptance gates pass.
- No GitHub Actions are added or used.

## Explicit non-goals

- Replacing OBS or requiring users to abandon Streamer.bot for its broader automation features.
- Promising feature parity across Twitch, Kick and YouTube where their APIs differ.
- Arbitrary platform account actions driven by model output or user-authored prompts.
- Removing generic event reactions, the runtime-reply API or Streamer.bot compatibility without a usage and migration audit.

## Relationship to earlier roadmaps

- V1.3 records the original architectural direction for native Commands & Redeems.
- V1.4 remains the delivery roadmap for completing the native Commands & Redeems subsystem using the existing Streamer.bot connection as its initial provider.
- V1.5 is the follow-on roadmap for removing Streamer.bot as a mandatory dependency and adding direct platform providers. V1.5 does not imply that V1.4 is complete.


## Readiness assessment — December 23, 2026

- [x] Rechecked the V1.4 roadmap and current implementation before advancing the platform-independence work.
- [x] Confirmed that V1.4 has a persisted Commands & Redeems profile model, authenticated profile save/delete and offline-preview APIs, a dashboard entry/editor, a typed command-event observer and subscription reconciliation through the existing Streamer.bot connection.
- [x] Confirmed that the current command observer is intentionally observation-only. The documented Streamer.bot command event does not provide a verified invocation/delivery idempotency key; its root command ID identifies the command resource, not an individual invocation. Connecting it to public response delivery would therefore risk duplicate output and incorrect RNG retry behavior.
- [x] Confirmed that reward discovery/dispatch is also not ready: no supported reward enumeration contract or validated redeem event schema is established in the current integration.
- [ ] V1.4 automated tests and local/container validation remain unexecuted; controlled live-instance evidence is also outstanding. These are release gates, not reasons to fabricate provider contracts.
- [ ] V1.5 implementation has not started. Do not remove or bypass the existing provider path yet. The next valid gate is to execute the committed V1.4 test batches and finish the provider-neutral event/capability contract inventory; then begin the direct Twitch adapter against current official API contracts, with Streamer.bot retained as an optional adapter until native parity is accepted.
- [ ] No GitHub Actions were introduced or used.


## Architecture inventory progress — December 23, 2026

- [x] Added `docs/V1.5_PROVIDER_INDEPENDENCE_CONTRACT_INVENTORY.md` with source-backed findings for runtime ownership, the existing WebSocket transport seam, reusable Commands & Redeems domain modules, and the missing provider-neutral contracts.
- [x] Recorded explicit gaps for lifecycle, authentication, capabilities, normalized events, deduplication, discovery, redemptions, output and diagnostics.
- [x] Recorded the required migration boundary: keep provider-specific payloads and subscription semantics inside adapters; preserve global safety at the final output boundary.
- [ ] Provider-neutral interfaces, registry and normalized event bus are not implemented. This inventory is documentation only.
- [ ] V1.4 tests/live evidence remain outstanding. Native Twitch OAuth, EventSub, chat input/output and live acceptance have not started.
- [ ] Next code gate: extract a minimal provider interface and normalized envelope with contract tests, while retaining the current Streamer.bot adapter unchanged. No GitHub Actions were added or used.


## First provider-neutral contract implementation — December 23, 2026

- [x] Added `provider_contracts.py` with provider/account identity, versioned normalized event envelope, explicit capability states, delivery results and a minimal adapter lifecycle Protocol.
- [x] Normalized event envelopes bound and validate identifiers, JSON-compatible payload size and contract version.
- [x] Delivery identity remains optional. The contract returns no deduplication key when an adapter cannot supply a verified delivery ID; it does not fabricate exactly-once semantics.
- [x] Added `tests/test_provider_contracts.py` for identity validation, event normalization, optional delivery identity, payload/version bounds, capability states and delivery-result validation.
- [ ] These tests have been added but not executed. No runtime is wired to the new contract yet; the existing Streamer.bot path is unchanged.
- [ ] Next: add an adapter wrapper around the existing transport and contract tests proving it emits normalized events, without moving provider-specific packet parsing into the domain layer.


## Streamer.bot compatibility adapter foundation — December 23, 2026

- [x] Added `streamerbot_provider_adapter.py`, a wrapper around an already-created connection. It delegates lifecycle calls and translates validated callback envelopes into the provider-neutral `NormalizedEvent` contract.
- [x] Adapter does not create a second WebSocket, infer the underlying platform/channel, or fabricate a delivery ID. Unknown platform and absent channel/delivery identity remain explicit.
- [x] Added bounded rejection diagnostics for malformed/oversized events and a conservative capability state based on whether a validated event catalog is available.
- [x] Kept output deliberately outside this adapter. The current guarded runtime output path remains authoritative; the connection class itself does not expose a chat-send method suitable for a generic delivery contract.
- [x] Made normalized event channel identity optional because the existing provider callback does not guarantee a channel identifier for every event.
- [x] Added `tests/test_streamerbot_provider_adapter.py` for lifecycle delegation, event translation, absent identity behavior, malformed/oversized rejection and capability reporting.
- [ ] Adapter is not wired into `HeadlessChatbotRuntime`; its current callback path remains unchanged. This avoids changing production event flow before integration tests and a migration plan are ready.
- [ ] Tests have been added but not executed. Next: wire adapter as a non-invasive callback boundary in the runtime and prove existing event behavior is unchanged with integration tests; separately define a guarded provider-neutral output service.


## Runtime adapter integration — December 23, 2026

- [x] Wired `HeadlessChatbotRuntime` to construct and own a `StreamerBotProviderAdapter` around its existing `StreamerBotConnection`.
- [x] Incoming transport callbacks now pass through the adapter's validated normalized-event contract before being translated at one compatibility boundary into the existing bounded runtime queue shape.
- [x] Runtime connection and shutdown now delegate through the adapter lifecycle methods. Existing subscription discovery/update still uses the underlying connection because that operation is currently provider-specific.
- [x] Preserved connection-generation checks, session-generation queue ownership, bounded queue behavior and the existing downstream event handler. Raw provider packet content is not forwarded into the runtime queue.
- [x] Added a runtime integration regression test asserting the callback traverses the adapter and the downstream queue receives the expected legacy-compatible event without raw packet data.
- [ ] Focused tests have not been executed. Verify the adapter, provider contracts and headless runtime test modules using the documented local/container runner before treating this integration as accepted.
- [ ] This is a compatibility seam, not provider independence: runtime startup still requires the existing connection settings, subscriptions and transport. Native Twitch authentication/EventSub, provider registry, generic output delivery and no-Streamer.bot startup remain unimplemented.
- [ ] V1.4 delivery/redeem acceptance gates remain open. No GitHub Actions were used.

### Clarification to earlier readiness notes

The earlier statement that V1.5 implementation had not started was accurate at the time of that assessment. The provider contract, compatibility adapter and runtime integration sections above record subsequent implementation progress; they do not supersede the outstanding V1.4 and live acceptance gates.


## Provider registry foundation — December 23, 2026

- [x] Added `provider_registry.py` with thread-safe registration, lookup, immutable identity snapshots, unregister and bulk connect/disconnect operations.
- [x] Registry keys adapters by provider, platform and account identity, allowing separate providers/accounts to coexist while rejecting duplicate registration for the same identity.
- [x] Bulk lifecycle operations isolate adapter failures and return bounded exception-type status rather than leaking exception messages or aborting other providers.
- [x] Added `tests/test_provider_registry.py` covering registration/lookup, duplicate rejection, provider coexistence, idempotent unregister and failure isolation.
- [ ] Registry is currently a domain foundation and is not yet owned by `HeadlessChatbotRuntime`. Runtime still directly owns the compatibility adapter; migration to registry ownership requires lifecycle and reconnect integration tests.
- [ ] Tests have not been executed. This does not add a native platform adapter or make Streamer.bot optional yet. Native Twitch auth/EventSub, provider-neutral output, and no-Streamer.bot startup remain open. No GitHub Actions were used.


## Runtime provider-registry ownership — December 23, 2026

- [x] Added targeted registry `connect(identity)` and `disconnect(identity)` operations for lifecycle ownership without iterating unrelated adapters.
- [x] `HeadlessChatbotRuntime` now owns a `ProviderRegistry`, registers its compatibility adapter at startup, starts it through the registry, and unregisters/disconnects it during shutdown.
- [x] Kept the concrete connection reference only for provider-specific capability discovery/subscription operations; generic adapter lifecycle now passes through the registry.
- [x] Extended runtime integration coverage to assert registry registration, lifecycle cleanup and rejection of a late callback from the previous connection generation.
- [ ] The focused provider contract/adapter/registry/runtime tests have not been executed. Run them and the broader runtime suite locally before acceptance.
- [ ] Registry currently hosts the one compatibility adapter. There is still no native Twitch adapter, OAuth/EventSub implementation, provider-neutral output service or startup path without the existing provider. Reconnect and failure-recovery acceptance remain open. No GitHub Actions were used.


## Provider-specific discovery/subscription boundary — December 23, 2026

- [x] Moved provider capability discovery behind the compatibility adapter.
- [x] Moved command-subscription planning, catalog validation and acknowledged subscription updates behind the adapter. The runtime now requests reconciliation using saved subscription configuration and local profiles; provider protocol parsing stays inside the adapter.
- [x] Runtime capability refresh now checks adapter health rather than inspecting the concrete transport connection for its connected state.
- [x] Added adapter tests for discovery delegation, changed subscription acknowledgement and no-op reconciliation when the active subscriptions already match.
- [ ] Execute the focused adapter, registry, provider-contract and runtime test modules; none are claimed as run.
- [ ] Other runtime features still use the concrete compatibility connection for provider-specific requests/output. This change does not add native Twitch, generic chat delivery, or no-compatibility-provider startup. V1.4 acceptance gates remain open. No GitHub Actions were used.


## Provider-neutral outbound chat boundary — December 23, 2026

- [x] Added the validated `OutboundMessage` contract with bounded text, supported platform validation and explicit bot/internal flags.
- [x] Added adapter-owned `send_chat`, returning a provider-neutral `DeliveryResult` with sent/retryable/unknown outcomes and redacted transport diagnostics.
- [x] Routed both guarded runtime chat-delivery paths through the adapter. Existing runtime checks for emergency stop, Offline mode, global chat permission, feature permissions, stream/session generation, destination changes, cooldowns and proactive limits remain before the adapter call.
- [x] Added adapter and contract tests for successful delivery, disconnected/retryable delivery, redacted failure details and outbound-message validation.
- [x] Updated runtime regression coverage for delivery through the adapter; legacy test-injected connections are adopted behind the adapter boundary.
- [ ] Execute provider-contract, adapter, registry and headless-runtime tests; no tests have been run in this remote session.
- [ ] This is an output seam around the existing transport, not native platform delivery. Other runtime operations still call provider-specific request APIs. Native Twitch auth/chat/EventSub, provider selection, startup without the compatibility provider, and V1.4 live acceptance remain outstanding. No GitHub Actions were used.


## Provider-neutral viewer identity and lookup — December 23, 2026

- [x] Added the `ViewerIdentity` contract with provider, platform, stable user ID and optional login/display name; identifiers are bounded and validated.
- [x] Moved active-viewer lookup and provider-specific response parsing into the compatibility adapter. Login matching is case-insensitive and preferred over display-name matching; ambiguous display names and malformed catalogs fail closed.
- [x] Runtime `resolve_twitch_user_id` now delegates through the adapter and returns only the stable user ID needed by existing viewer-memory/command flows.
- [x] Added contract and adapter tests for identity validation, login precedence, platform isolation, ambiguous display names and malformed responses. Existing runtime compatibility tests remain in place.
- [ ] Execute provider-contract, adapter and headless-runtime tests; they have not been run in this remote session.
- [ ] This is a provider-neutral domain result over the existing active-viewer API, not native identity resolution. The compatibility provider still supplies the active viewer list; direct Twitch API identity lookup, OAuth scopes, viewer-not-in-active-list handling and non-Twitch resolvers remain open. Other provider-specific action requests and startup dependencies remain. No GitHub Actions were used.


### Architecture clarification — optional automation actions

The remaining direct `DoAction` request is an optional automation-integration feature, not a platform chat/event capability. It must not be rebranded as a generic Twitch action. V1.5 should isolate it behind an optional automation integration contract and allow the core runtime to operate when that integration is absent. See the updated provider-independence contract inventory.


## Native Twitch viewer lookup contract research — December 23, 2026

- [x] Verified the official Get Users contract: Helix `GET /helix/users`, lookup by login or ID, stable ID/login/display-name fields, and a maximum of 100 combined lookup values.
- [x] Verified Get Users accepts either app or user access tokens and requires matching `Authorization: Bearer` and `Client-Id` headers. The `user:read:email` scope is only needed for verified email; this application does not need or request email for viewer identity.
- [x] Recorded Client Credentials token flow and credential-handling constraints, including treating access tokens and client secrets as passwords.
- [x] Added `docs/V1.5_TWITCH_NATIVE_VIEWER_LOOKUP_CONTRACT.md` with expected success, not-found, auth, rate-limit and transient failure mapping.
- [ ] Implement secure app-token acquisition/storage and the native Helix resolver only after the app's credential/configuration and secret-storage path is selected. No OAuth or native Twitch API implementation is claimed.
- [ ] Add mocked HTTP tests for headers, login encoding, empty results, malformed/oversized responses, 401, 429, 5xx and redaction before enabling the native resolver. No GitHub Actions were used.


## Twitch application credential storage foundation — December 23, 2026

- [x] Selected the existing application data directory's private-file convention, matching the established OBS credential storage pattern; Twitch credentials are kept outside `settings.json` and browser-readable settings.
- [x] Added `twitch_credentials.py` for bounded client ID/client secret validation, atomic mode-0600 storage, no-follow regular-file reads, environment fallback, explicit clearing and non-secret revision identifiers.
- [x] Access tokens are explicitly not persisted by this module; token acquisition/cache lifecycle remains a separate implementation task.
- [x] Added `tests/test_twitch_credentials.py` for round-trip storage, file permissions, environment fallback, precedence, clearing, validation, symlink rejection and malformed-file handling.
- [ ] Execute the focused credential tests and the existing credential/configuration regression tests locally. They have been added but are not claimed as run.
- [ ] Dashboard credential management, OAuth token acquisition/expiry handling, native Helix viewer lookup and mocked HTTP contract tests remain outstanding. No GitHub Actions were used.


## Twitch application token lifecycle — December 23, 2026

- [x] Added `twitch_app_token.py` using the official Client Credentials grant endpoint and the existing private credential store.
- [x] Access tokens are cached only in memory, keyed to the credential pair, and expire early using a monotonic clock safety margin. Credential changes and explicit invalidation force reacquisition.
- [x] Concurrent callers serialize acquisition so they share one token request rather than creating a request burst.
- [x] Token requests have bounded connect/read timeouts. Non-success responses, malformed payloads and transport failures produce sanitized errors without response bodies or credential material.
- [x] Added `tests/test_twitch_app_token.py` for caching, expiry, invalidation, credential rotation, missing credentials, sanitized failures, malformed responses and concurrent access.
- [ ] Tests have been added but not executed. The provider is not yet wired to Helix requests or a dashboard credential workflow.
- [ ] Next: implement the Helix client using this token provider, with explicit response/error mapping and mocked HTTP contract tests. Keep OAuth user-consent flows separate; this app token is only for server-to-server endpoints that accept application tokens.


## Native Twitch Helix viewer lookup — December 23, 2026

- [x] Added `twitch_helix.py` using the official Helix Get Users endpoint and the in-memory application token provider.
- [x] Supports lookup by login or stable user ID, including batches bounded to Twitch's documented maximum of 100 combined values.
- [x] Sends the required Bearer authorization and matching Client-Id headers; request parameters are passed separately for correct URL encoding.
- [x] Maps only stable ID, login and display name into `ViewerIdentity`; response email or other fields are not retained.
- [x] Maps unauthorized responses to token invalidation/authentication errors, rate limits separately, server/network failures to transient errors, and malformed/unexpected responses to sanitized request errors.
- [x] Added `tests/test_twitch_helix.py` for headers, parameters, mapping, empty results, count limits, auth invalidation, 429/5xx, malformed/oversized responses and redaction.
- [ ] Mocked tests have been added but not executed. The Helix client is not yet wired into runtime viewer resolution or dashboard configuration.
- [ ] Next: integrate native resolver behind an explicit provider selection/fallback policy, then add credential management UI and validate the focused test suite locally. No GitHub Actions were used.


## Runtime integration of native Twitch viewer lookup — December 23, 2026

- [x] Added an explicit `native_twitch_viewer_lookup_enabled` runtime setting gate. The default/absent setting preserves the existing compatibility-provider lookup path.
- [x] When explicitly enabled, runtime viewer resolution uses the native Helix client and secure application credential/token providers; it no longer requires a compatibility-provider connection for this operation.
- [x] Native resolution can find users who are not present in the current active-viewer list.
- [x] A native not-found result fails closed and does not silently fall back to the compatibility viewer catalogue, avoiding mixed identity-source semantics.
- [x] Runtime integration tests cover native resolution without a compatibility connection and no-fallback behavior for missing users.
- [ ] Native lookup is not enabled by default and no dashboard control has been added. Credential configuration still uses the private file/environment mechanism.
- [ ] Tests have been added but not executed. Validate credential/token/Helix/runtime test modules locally before enabling this setting in a release.
- [ ] Next: add authenticated dashboard credential management and an explicit source selector/status display, then execute the focused tests and fix any failures. No GitHub Actions were used.


## Native Twitch application credential dashboard — December 23, 2026

- [x] Added authenticated `GET /api/v1/twitch/credentials/status` returning only configured state, source and a non-secret revision. Credential values and secrets are never returned.
- [x] Added authenticated, origin-checked `POST /api/v1/twitch/credentials` with revision conflict protection, private-file persistence and explicit clear behavior.
- [x] Added dashboard fields and save/clear/refresh controls. The secret input is cleared after a successful save; the browser never receives a stored secret.
- [x] Environment-provided credentials remain supported. Clearing dashboard storage does not delete or override environment configuration.
- [x] Dashboard controls manage application credentials and the separate native viewer-lookup selection. They do not complete broadcaster/bot OAuth consent or establish EventSub/chat connectivity.
- [ ] Credential API and browser integration tests have not been executed. Add focused endpoint tests and verify that unauthenticated, cross-origin, stale-revision and malformed requests cannot change credential storage.
- [x] Added explicit native viewer-lookup source selection and persisted setting; see the December 23 source-selection section below.\n- [ ] Next: document native Twitch user OAuth only after its exact required roles/scopes and callback/deployment model are established. No GitHub Actions were used.


## Native Twitch viewer-lookup source selection — December 23, 2026

- [x] Added persisted boolean `native_twitch_viewer_lookup_enabled`, defaulting to false in the UI-independent runtime settings model and the dashboard's validated settings store.
- [x] Added explicit Stream & Integrations selector and save control. It uses the existing revision-checked settings bulk API, so stale edits are rejected rather than silently overwriting another session's change.
- [x] Added settings apply metadata: selection takes effect on the next viewer lookup/event; no runtime restart is requested.
- [x] Dashboard copy distinguishes native Helix lookup (can resolve non-active users; requires app credentials) from compatibility-provider lookup (active-viewer catalogue only), and explicitly states that this does not replace chat input, EventSub or output.
- [x] Added tests for default-off behavior, persistence, strict boolean validation, settings inventory metadata and dashboard control presence. Tests have been added but not executed.
- [ ] Native lookup currently has no dashboard live probe; credential status is displayed separately. Add a safe test-lookup/connection status only after rate-limit and privacy behavior is defined.
- [ ] Execute focused tests for runtime settings, web settings, credential storage, token lifecycle, Helix and runtime integration. Review any failures before recommending enablement.
- [ ] Next: verify end-to-end settings propagation from dashboard through the runtime's settings provider and prove native lookup works with a configured application credential. Then document the separate user-consent OAuth contract needed for user-scoped operations. No GitHub Actions were used.


### Follow-up verification of native viewer-lookup selection

- [x] Verified the web runtime is constructed with `settings_provider=safe_settings`; the persisted selector therefore feeds the same settings snapshot consumed by `HeadlessChatbotRuntime.resolve_twitch_user_id()`.
- [x] Added a regression test that saves the enabled setting through the validated settings path and confirms `safe_settings()` exposes it to the runtime.
- [x] Corrected apply metadata from the generic provider-event label to `next_viewer_lookup`, matching the actual per-lookup settings read. No reconnect/restart is needed.
- [x] Added a regression assertion for the precise apply mode and description.
- [ ] The focused tests remain unexecuted. This is static/injected integration coverage, not a live Twitch credential/API acceptance test.
- [ ] Next: run the focused settings, credential, token, Helix and runtime tests in the project's supported local/container environment; then verify a real non-sensitive lookup with configured application credentials. Keep V1.4's command/redeem contract and controlled acceptance gates open until separately satisfied. No GitHub Actions were used.


## Native Twitch chat OAuth and EventSub contract — December 23, 2026

- [x] Researched current official Twitch OAuth, chat authentication, EventSub WebSocket, subscription management and Send Chat Message documentation.
- [x] Added `docs/V1.5_TWITCH_NATIVE_CHAT_OAUTH_EVENTSUB_CONTRACT.md` defining broadcaster vs bot identity, the initial local WebSocket architecture, least-privilege scopes, token lifecycle/storage, session/reconnect handling, normalized delivery identity, outbound result semantics, dashboard status and implementation gates.
- [x] Initial local chat scope is deliberately limited to bot user consent for `user:read:chat` and `user:write:chat`. WebSocket subscriptions require a user access token; the app-token chatbot authorization model (`user:bot` plus broadcaster `channel:bot`, subject to Twitch's documented conditions) is documented separately and is not mixed into this first implementation.
- [x] The contract preserves the provider-neutral event/delivery boundaries and existing runtime safety gates; EventSub callbacks must enter the bounded queue and must never send directly to public chat.
- [ ] OAuth callback, state/PKCE handling, user-token storage/refresh, EventSub WebSocket client, subscription creation, native chat send and dashboard controls are not implemented by this research contract.
- [ ] Tests and live Twitch acceptance remain outstanding. The remote GitHub connector cannot execute the repository's local/container test runner; no test result is claimed. Do not use GitHub Actions.
- [ ] Next implementation slice: build the isolated user-token lifecycle (OAuth callback state/PKCE, validation, atomic rotating refresh-token storage and revocation) with unit tests before adding the EventSub socket.


## Twitch user OAuth lifecycle primitives — December 23, 2026

- [x] Added `twitch_user_oauth.py` with short-lived single-use OAuth state, session-binding hash, PKCE S256 verifier/challenge generation and consume-once validation.
- [x] Added private atomic user-token storage with no-follow regular-file reads, bounded JSON, mode `0600`, atomic replacement, explicit clearing and a non-secret status projection.
- [x] Added Authorization Code exchange, exact application-client validation, Twitch token validation, required-scope verification, bot identity capture, in-memory access-token use, serialized refresh and atomic rotating refresh-token persistence.
- [x] Added explicit remote revocation; local token material is retained if remote revocation fails rather than silently pretending the account was disconnected.
- [x] Added `tests/test_twitch_user_oauth.py` for state/session/expiry/single-use, PKCE, private storage, symlink rejection, least-privilege scopes, client identity, token validation, refresh rotation, bot identity continuity, redaction and revocation behavior.
- [ ] These tests have not been executed. No local/container runtime is available through the remote repository connector; no passing result is implied. Do not use GitHub Actions.
- [ ] This slice intentionally does not expose a callback route or dashboard action yet. The callback must bind state to an authenticated dashboard session using a short-lived HttpOnly/SameSite cookie or equivalent server-side session binding, enforce the exact registered redirect URI, and reject OAuth error/malformed/duplicate parameters before the token exchange.
- [ ] Next: implement the authenticated connect initiation and narrowly scoped OAuth callback/status/disconnect routes with callback-origin, session-binding and redirect-URI tests. Only then add the EventSub WebSocket transport.


## OAuth storage validation hardening — December 23, 2026

- [x] Tightened persisted Twitch user-token validation so JSON boolean values cannot pass as integer expiry timestamps when loading an existing token file. This matches the strict validation already applied when saving tokens.
- [x] Added a regression test for a tampered token record containing `expires_at: true`.
- [ ] The focused OAuth tests have not been executed.
- [ ] Before adding browser callback routes, replace the single global pending OAuth transaction slot with bounded multi-transaction storage so separate dashboard sessions do not overwrite each other's state. Ensure invalid state/session attempts cannot consume another session's transaction, while valid transactions remain single-use and expire automatically.
- [ ] The web application currently authenticates API requests with bearer auth or LAN mode; it has no demonstrated browser-session binding suitable for OAuth callback correlation. Do not expose connect/callback routes until a secure HttpOnly session-binding mechanism, exact configured redirect URI, callback origin/Host validation, and callback error handling have tests.
- [ ] Next: design and test that session-binding/callback boundary first; only then add authenticated connect initiation, callback, status and disconnect controls. No live authorization or EventSub connection has been performed. No GitHub Actions were used.


## Bounded concurrent OAuth transactions — December 23, 2026

- [x] Replaced the single global pending OAuth transaction file with independent state-hash-named transaction files. Separate dashboard sessions can now begin authorization without overwriting one another.
- [x] Added a strict cap of 16 pending transactions and automatic expiry pruning before new transactions are created. Each transaction retains the existing short TTL, PKCE verifier and hashed session binding.
- [x] Callback consumption now resolves only the file derived from the supplied state, validates the exact state and session binding before deletion, and preserves the legitimate transaction when a callback arrives from the wrong browser session.
- [x] Valid callbacks delete their own transaction under the store lock, preserving single-use semantics; expired/malformed matching records are rejected and removed.
- [x] Added regression coverage for concurrent sessions, cross-session non-consumption, single-use, capacity limits and expired-record cleanup.
- [ ] The focused OAuth tests have not been executed. The lock is process-local; this store assumes the current single-process web application deployment. If the service is later run with multiple worker processes, transaction mutation must gain an inter-process lock or shared transactional store before enabling OAuth callbacks.
- [ ] Browser-session binding and callback routes remain unimplemented. Next: define and test the HttpOnly/SameSite session-binding cookie lifecycle and exact configured redirect/callback request validation before wiring connect/callback/status/disconnect endpoints. No live authorization or EventSub connection has been performed. No GitHub Actions were used.


## Browser OAuth session and callback boundary — December 23, 2026

- [x] Added an isolated browser OAuth boundary module for high-entropy session-binding cookies, strict cookie parsing, and callback query validation.
- [x] Session cookies are HttpOnly, SameSite=Lax, narrowly path-scoped, short-lived and optionally Secure; Secure must be selected by trusted deployment configuration rather than an untrusted forwarded-protocol header.
- [x] Cookie parsing rejects duplicate session-cookie names and malformed values. OAuth callback parsing rejects duplicate, unknown, mixed success/error, missing and oversized parameters before state consumption or token exchange.
- [x] Added an exact redirect-URI validator requiring an absolute local HTTP(S) callback URI with no userinfo, query or fragment. The callback handler must use the same configured URI for authorization and exchange; it must never accept a redirect URI from callback input.
- [ ] This is a tested boundary primitive only. No cookie issuance, callback route, connect/disconnect API, dashboard action or live Twitch authorization has been wired. The existing API supports bearer/LAN authentication but does not yet provide browser login sessions; the route integration must preserve those auth semantics and set the binding cookie only after an authenticated, same-origin connect initiation.
- [ ] Tests have been added but not executed. No live authorization or EventSub connection has been performed. No GitHub Actions were used.
- [ ] Before route integration, review deployment URL/HTTPS configuration and add handler-level tests proving cookie issuance, callback Host/origin checks, exact redirect URI reuse, state consumption ordering, safe Twitch error handling and cookie clearing.


## Authenticated OAuth connect initiation — December 23, 2026

- [x] Added an authenticated, same-origin POST initiation endpoint at `/api/v1/twitch/oauth/connect`. It rejects missing/cross-origin browser Origin values even though generic local API clients may omit Origin.
- [x] The endpoint validates a fixed, configured local callback URI (`TWITCH_OAUTH_REDIRECT_URI`) and requires its origin to match the dashboard request origin. Callback URI is never accepted from request JSON.
- [x] Initiation reuses a valid HttpOnly browser-binding cookie or issues a new 256-bit opaque cookie with HttpOnly, SameSite=Lax, narrow path and explicit deployment-controlled Secure policy.
- [x] Creates a bounded single-use state/PKCE transaction bound to that browser cookie and returns only the Twitch authorization URL and expiry; no access/refresh token is returned to the browser.
- [x] Added an application-credential preflight before transaction creation so a misconfigured app does not leave an orphan pending state.
- [x] Callback, connected-status and disconnect routes were subsequently implemented; see the later callback and dashboard lifecycle sections below.
- [ ] No dashboard connect button is wired yet. The endpoint requires the dashboard's existing authenticated API request and a same-origin Origin header; deployment must configure a reachable local callback URI and matching Twitch developer-console redirect.
- [ ] Handler-level tests and all repository tests remain unexecuted. No live Twitch authorization or EventSub connection was performed. No GitHub Actions were used.


## Browser OAuth callback integration — December 23, 2026

- [x] Added the exact local Twitch OAuth callback route before the dashboard bearer-token gate; the route remains protected by local Host validation, strict callback parsing, the single-use state transaction and the HttpOnly browser-session binding.
- [x] Callback validates the request Host against the fixed configured redirect host/port and exchanges only the validated authorization code using the stored PKCE verifier and the exact configured redirect URI.
- [x] Provider denial consumes the matching state transaction without attempting token exchange. Success and failure responses are bounded, do not expose provider descriptions, codes, state or tokens, and clear the browser binding cookie.
- [x] Callback responses use the existing no-store, nosniff JSON response boundary; audit events record only coarse outcome names.
- [x] Dashboard connect/status/disconnect controls were subsequently implemented; see the lifecycle section below. Handler-level callback tests were added in `tests/test_twitch_oauth_webapp.py`.
- [ ] Multi-process transaction-store locking and deployment-specific TLS/proxy configuration remain deployment considerations; the callback currently accepts only the configured local callback host model.


## Native Twitch bot account dashboard lifecycle — December 23, 2026

- [x] Added authenticated `GET /api/v1/twitch/oauth/status`, returning only connected state, bot account ID/login, granted scopes, missing required scopes and whether application credentials are configured. Access and refresh tokens are never returned.
- [x] Added authenticated same-origin `POST /api/v1/twitch/oauth/disconnect`. It performs remote token revocation before clearing local token storage; on revocation failure the local grant is retained and the API returns a generic failure.
- [x] Added a Native Twitch bot account card in Stream & Integrations with connect, refresh-status and revoke/disconnect controls. Connect validates the returned authorization URL before navigating; disconnect requires explicit confirmation.
- [x] Dashboard initialization refreshes account status independently of other panels. The UI distinguishes application credentials from the separately authorized bot account.
- [x] Added HTTP handler regression tests for authenticated status, unauthenticated status rejection, disconnect, successful browser-bound callback and wrong-session rejection in `tests/test_twitch_oauth_webapp.py`.
- [ ] Browser automation tests and the automated Python test suite remain unexecuted.
- [ ] No live Twitch authorization, token refresh/revocation or EventSub/chat transport acceptance has been performed. The OAuth grant currently provides chat scopes only; native chat and EventSub are still separate implementation phases.
- [ ] The callback uses the local HTTP deployment model currently enforced by the initiation handler. HTTPS/reverse-proxy support needs an explicit trusted-proxy and origin policy before enabling Secure-cookie deployments. No GitHub Actions were used.


## Twitch OAuth handler regression coverage — December 23, 2026

- [x] Added an offline HTTP-server integration test module for the actual dashboard handler routes.
- [x] Covers authenticated status and token redaction, unauthenticated status rejection, authenticated disconnect delegation, successful callback with exact configured redirect URI and stored PKCE verifier, cookie clearing and single-use state, plus rejection of a callback from the wrong browser session.
- [ ] Tests have been committed but not executed in this remote GitHub-only session. No live Twitch authorization/revocation or browser automation has been performed.
- [ ] HTTPS/reverse-proxy support remains intentionally unsupported by the current local HTTP same-origin initiation policy; do not enable Secure-cookie deployment until trusted-proxy/origin handling is designed and tested.


### OAuth callback test refinement — December 23, 2026

- [x] Expanded the handler integration suite to prove Twitch provider denial consumes the browser-bound state, clears the cookie, does not exchange a code and does not expose the provider error description.
- [x] Tightened callback assertions to verify the exact stored PKCE verifier is passed to the exchange client and that consumed state cannot be reused.
- [ ] The focused tests remain unexecuted; no test result is claimed.


## Native Twitch EventSub protocol foundation — December 23, 2026

- [x] Added `twitch_eventsub.py` with bounded JSON frame parsing, strict message envelope checks, provider-native delivery identity preservation, chat notification normalization and the exact `channel.chat.message` WebSocket subscription request shape.
- [x] Added a Helix subscription client that uses the authorized bot user access token (never the application access token), sends distinct broadcaster and bot IDs, and accepts only a 202 response whose subscription is enabled and attached to the expected WebSocket session.
- [x] Added fixture-driven tests for malformed/oversized frames, identity mapping, wrong broadcaster, missing delivery ID, subscription request headers/body and rejected/non-enabled acknowledgements.
- [ ] WebSocket connection lifecycle, welcome deadline, keepalive timeout, reconnect handoff, revocation handling and bounded retry loop are not implemented yet.
- [ ] No EventSub socket or Twitch API call has been run; tests are committed but unexecuted. Runtime queue integration and live acceptance remain outstanding.
- [ ] Re-read Twitch's current EventSub WebSocket and Chat Message docs before transport implementation. No GitHub Actions.


## Native Twitch EventSub WebSocket lifecycle — December 23, 2026

- [x] Added a managed WebSocket worker using the existing `websocket-client` dependency; no new package or GitHub Actions workflow was introduced.
- [x] Implements welcome-first validation, bounded welcome deadline, session subscription on a fresh connection, keepalive deadline monitoring, and standard WebSocket ping/pong handling.
- [x] Implements Twitch's reconnect handoff: opens the exact supplied reconnect URL, continues processing buffered old-session notifications while awaiting the replacement welcome, then retires the old socket only after the new welcome.
- [x] Handles chat subscription revocation as an explicit authorization-revoked state and stops reconnect attempts for that revoked grant.
- [x] Adds lifecycle fixtures for welcome, invalid first message, ping/pong, notification callback, reconnect URL preservation and revocation.
- [ ] Runtime ownership, broadcaster identity configuration, bounded queue integration and dashboard connection status are not wired yet.
- [ ] Test modules have not been executed. No live socket, Twitch subscription or account was used. Reconnection/backoff behavior still requires deterministic end-to-end fixture validation and Twitch CLI mock-server acceptance. No GitHub Actions.


### EventSub welcome-window hardening — December 23, 2026

- [x] Twitch documents a 10-second default window to create a subscription after the welcome frame. The Helix subscription request now has explicit connect/read timeouts of 3/5 seconds, keeping its configured network wait below that window.
- [x] Added a regression assertion for the subscription timeout contract.
- [ ] Runtime startup/stop ownership and normalized queue delivery are still not integrated. The existing event consumer still assumes the compatibility transport is connected; do not mark native runtime operation complete until that lifecycle dependency is removed.
- [ ] Tests remain unexecuted; no live Twitch or mock-server session has been run.


### EventSub worker shutdown regression — December 23, 2026

- [x] Fixed a shutdown-path NameError: threading was previously imported only inside the constructor/start methods but referenced by stop(). It is now a module-level dependency.
- [x] Added a regression test for calling stop from the worker thread, where joining the current thread must be avoided.
- [ ] Native transport ownership and provider-independent runtime readiness remain open. No runtime native chat integration is claimed.
- [ ] Tests are committed but have not been executed. No live Twitch connection was attempted. No GitHub Actions.


### Provider-independent event-consumer gate — December 23, 2026

- [x] Event queue consumption now checks whether the runtime session is active and the event generation is current, rather than requiring the compatibility transport's connected flag.
- [x] Added a focused regression test proving a current event is eligible while a provider transport is disconnected, while stale generations and stopped runtimes remain rejected.
- [ ] Native EventSub must still be wired into the normalized bounded queue; provider lifecycle ownership, stream-state source reconciliation and native outbound delivery remain open.
- [ ] Tests have not been executed. No live Twitch session or GitHub Actions.


### EventSub reconnect handoff resilience — December 23, 2026

- [x] Hardened the replacement-session welcome wait: if the previous WebSocket closes while Twitch is handing over to the reconnect URL, the new session continues waiting for its own welcome instead of treating the old socket closure as a failed reconnect.
- [x] Added a fixture regression test covering an old-session close frame followed by a valid replacement welcome.
- [ ] EventSub lifecycle tests remain unexecuted; reconnect behavior still needs deterministic end-to-end fixture validation and Twitch CLI/mock acceptance.
- [ ] Runtime ownership, native event queue integration, native chat delivery and provider-independent stream-state/output gates remain open. No live Twitch connection was attempted; no GitHub Actions were used.


### EventSub closed-socket exception handling — December 23, 2026

- [x] Normalized the WebSocket client's explicit connection-closed exception into the same bounded transient-failure path used for a received close frame. This covers websocket-client versions/transports that raise on receive rather than returning an opcode.
- [x] Added a focused fixture asserting the exception is classified as transient, so the reconnect handoff can tolerate old-session termination consistently.
- [ ] Runtime ownership, native queue integration and provider-independent stream-state/output gates remain open. The generic event-reaction pipeline still intentionally retains its existing safety checks; do not remove its compatibility connection checks until a provider-neutral stream-state and delivery authority is available.
- [ ] Tests remain unexecuted; no live Twitch or mock-server connection was attempted. No GitHub Actions were used.


## Native Twitch Helix chat sender — December 23, 2026

- [x] Added `twitch_chat_sender.py` as a transport-only implementation of Helix Send Chat Message using the separately authorized bot user token and the configured broadcaster ID.
- [x] Sender derives the sender ID from the validated OAuth token-store identity, requires `user:write:chat`, and keeps broadcaster and bot identities distinct.
- [x] Maps confirmed `is_sent` acknowledgements to `sent`, policy/auth rejection to non-retryable outcomes, rate-limit/server failures to retryable outcomes, and request timeouts or ambiguous acknowledgements to `unknown` to avoid duplicate public messages.
- [x] Bounds message and response sizes, applies explicit network timeouts, and returns sanitized diagnostics without token, response-body or exception text leakage.
- [x] Added offline fixture tests for successful delivery identity/headers/body, rejected acknowledgement, missing scope, timeout ambiguity, rate limiting and platform rejection in `tests/test_twitch_chat_sender.py`.
- [ ] Tests have been committed but not executed in this remote GitHub-only session. No live Twitch chat message has been sent.
- [ ] The sender is not yet registered as a runtime provider adapter or wired to the final runtime output interlock. Runtime-owned provider lifecycle, broadcaster configuration/verification, native event queue integration, and provider-independent stream-state/output gates remain open. No GitHub Actions were used.
- [ ] Next: integrate the sender behind a native Twitch provider adapter while retaining the existing final safety interlock, and add tests proving native output is impossible when stream state, permissions, emergency stop or session generation are invalid.


## Native Twitch provider adapter composition — December 23, 2026

- [x] Added `twitch_provider_adapter.py` implementing the shared provider lifecycle identity and capability contracts for the native Twitch path.
- [x] Composes the bot OAuth client, EventSub subscription/WebSocket lifecycle and Helix chat sender behind one adapter boundary.
- [x] Validates the connected bot account and both required chat scopes before starting EventSub; broadcaster and bot identities remain distinct.
- [x] Refuses to reuse a WebSocket instance if the authorized bot identity has changed; adapter identity is scoped to the configured broadcaster.
- [x] Exposes explicit capability states: chat receive/send supported, stream lifecycle and moderation unsupported (not silently inferred).
- [x] Added offline adapter tests for identity, lifecycle start/stop, missing scopes, changed bot identity and outbound delegation. Fixtures use the private credential store's canonical filename and provide the OAuth token-provider interface expected by the EventSub subscription client.
- [ ] Tests are committed but have not been executed. No live EventSub connection or chat delivery has been performed.
- [ ] The adapter is not yet registered/selected by `HeadlessChatbotRuntime`. Its normalized event callback still needs a provider-neutral bounded-queue bridge; runtime stream-state authority and final output safety interlock must be decoupled from the compatibility connection before native activation. Broadcaster ID still needs a verified dashboard configuration flow. No GitHub Actions were used.
- [ ] Next: integrate the adapter into runtime lifecycle without changing the existing default path, then add queue mapping/dedup and explicit stream-state provider contracts with fail-closed output tests.


### Native Twitch chat-to-runtime event contract mapping — December 23, 2026

- [x] Added a strict mapping helper in `twitch_provider_adapter.py` from the normalized `channel.chat.message` contract to the runtime's existing `Twitch.ChatMessage` internal envelope.
- [x] Preserves the provider's actual EventSub message ID in both the envelope and metadata so the runtime can use real delivery identity; it does not fabricate identifiers.
- [x] Maps only reviewed chat fields (message text, stable viewer ID, login and display name). It rejects other Twitch event types and incomplete identities instead of promoting unreviewed payload fields.
- [x] Added focused fixtures for the mapping and rejection of unsupported event types.
- [ ] This is a tested-by-fixture mapping helper, not yet the live runtime bridge: the native adapter callback is not yet connected to `HeadlessChatbotRuntime._queue_event`, and the runtime still starts its compatibility transport as its only active session provider. Native lifecycle ownership, provider-neutral stream state, and final native output gating remain open.
- [ ] Tests are committed but unexecuted. No live EventSub session or Twitch chat delivery was performed. No GitHub Actions were used.
- [ ] Next: add a runtime-owned provider lifecycle selection and generation-bound callback that enqueues this mapped envelope into the existing bounded queue, without weakening current session and output safety gates.


## Native Actions workspace — full automation-editor parity — December 23, 2026

The requested Actions tab is a native replacement capability, not a remote-control skin for an external automation application. Target: a 1:1 functional workflow model and familiar three-pane editing experience, implemented here so the long-term runtime does not depend on an external automation host.

### Workspace shell
- [x] Added a dedicated top-level Actions tab and navigation for Action editor, Queues, Pending and History.
- [x] Added the three-pane editor foundation: grouped Actions list, selected-action Triggers pane, and ordered Sub-Actions pane.
- [x] Added separate queue, pending-execution and history workspace panels.
- [ ] Connect to a versioned native action-definition store and authenticated CRUD APIs. Current panels are placeholders; no action editing or execution is claimed.

### Functional parity target
- [ ] Actions: create/edit/delete/duplicate, stable IDs, names, groups, enabled state, queue assignment, Random Action with weighted choices, Concurrent execution, Always Run, and history exclusion.
- [ ] Organization: collapsible groups, search/filter, context menus, copy ID, expand/collapse all, keyboard navigation and drag/drop.
- [ ] Triggers: categorized searchable catalogue, multiple triggers per action, trigger-specific configuration, enable/disable, test invocation, and event-to-action fan-out.
- [ ] Sub-actions: categorized searchable catalogue; typed configuration forms; favorites; nested groups; enabled flags; random groups and weights; copy/paste/duplicate/delete; move top/up/down/bottom; drag/drop; validation and inline help.
- [ ] Execution: ordered sequential execution, concurrent execution, nested action invocation, delay semantics, cancellation, bounded concurrency and deterministic error propagation.
- [ ] Argument stack: typed per-execution variables, scope/inheritance rules, safe interpolation, sub-action-produced values, trigger arguments, inspectable snapshots.
- [ ] Queues: default non-blocking queue, named blocking/non-blocking queues, pause/resume, Always Run semantics, pending/completed counts and isolation.
- [ ] Pending: inspect queued/running work, cancellation where safe, queue and action metadata.
- [ ] History: bounded execution records, state/duration/timestamps/queue/variable counts, inspect queued and final snapshots, requeue and clear history.
- [ ] Portability/editing: import/export with schema validation, safe preview and conflict handling; undo/redo and recoverable drafts.
- [ ] Runtime integration: map normalized provider events into native triggers; integrations behind capability adapters; usable without the legacy automation host.
- [ ] Safety: every side effect must pass emergency stop, global and feature permissions, stream/session generation and destination interlocks. Definitions cannot self-grant permissions or bypass outbound controls.
- [ ] Compatibility: preserve a read-only import path for existing automation definitions where feasible; never silently execute imported code.

### Acceptance gates
- [ ] No placeholder may imply an action was saved, queued or executed.
- [ ] CRUD, ordering, trigger matching, random weighting, concurrent/serial queues, nested invocation, variable scopes, retries/cancellation and import/export have deterministic fixture coverage.
- [ ] Public side effects are tested with deny-by-default permission and emergency-stop fixtures.
- [ ] UI parity is reviewed against the documented Actions/Triggers/Sub-Actions three-pane model and Queues/Pending/History workflows.
- [ ] Local tests and browser interaction checks run before live action execution is enabled. No GitHub Actions.


### Native Actions definition model and persistent store — December 23, 2026

- [x] Added `action_definitions.py` with a versioned action-definition schema covering stable action IDs, names/groups/descriptions, enabled state, options (concurrency, Always Run, history exclusion, random weight and queue), multiple typed triggers, and ordered sub-actions.
- [x] Added bounded validation for supported trigger and sub-action types, JSON-only configuration, delay/random-number bounds, nested groups, nesting depth, per-action trigger/step limits, and unique step/trigger IDs. Arbitrary executable/code/shell sub-actions are rejected.
- [x] Added atomic JSON persistence with schema/revision validation, snapshots, create/update/delete, optimistic revision conflict checks, and duplicate identity protection.
- [x] Initialized the store under the runtime data directory as `action_definitions.json`; this only establishes definition persistence and does not execute any workflow.
- [x] Added fixture coverage for normalization/order, unsupported types/fields, invalid bounds, nested groups, duplicate IDs, CRUD/revision conflicts, and corrupt documents.
- [ ] Authenticated dashboard CRUD APIs and a functional editor (create/select/edit/reorder/save/delete) remain open. The current Actions panes remain explicitly non-editable placeholders until those APIs are implemented.
- [ ] No execution engine exists yet. Trigger dispatch, sub-action implementations, variable scopes, queue scheduling, history, import/export and all side-effect safety interlocks remain open. A saved definition must never be treated as permission to execute it.
- [ ] Tests are committed but not executed in this remote GitHub-only session. No live actions were run and no GitHub Actions were used.
- [ ] Next: expose revision-checked, authenticated action-definition list/save/delete APIs, then connect the three-pane editor without enabling execution.


### Native Actions authenticated definition APIs — December 23, 2026

- [x] Added authenticated `GET /api/v1/actions/definitions` to return the current action list and store revision.
- [x] Added authenticated, origin-checked `POST /api/v1/actions/definitions/save` and `POST /api/v1/actions/definitions/delete`; both require the expected store revision and return HTTP 409 on stale edits.
- [x] Definition writes use the validated atomic store; audit events record only a hash of the action ID, not action configuration contents.
- [x] Added the new definition module to the Docker image packaging list.
- [x] Added API contract and container-packaging regression coverage.
- [ ] The dashboard editor is not connected yet. No UI save/create/delete behavior is available until the client-side editor is implemented.
- [ ] Definitions remain inert: no trigger dispatch or action execution API has been added. The separate legacy action execution endpoint is not used by this native definition store.
- [ ] Tests are committed but unexecuted in this remote GitHub-only session. No GitHub Actions were used.
- [ ] Next: connect the Actions workspace to list/create/select/edit/reorder/save/delete using the revision-aware APIs; retain an explicit non-executable draft state.


### Native Actions editor connected to definition storage — December 23, 2026

- [x] Replaced the non-functional Actions editor placeholder with create, select, search, edit and delete controls backed by the native definition APIs.
- [x] Added editable action metadata and options: name, group, queue, enabled state, concurrency, Always Run, history exclusion and random weight.
- [x] Added trigger assignment for the currently supported typed trigger catalogue.
- [x] Added sub-action insertion for the currently defined native step types, plus ordered step display, move up/down and deletion.
- [x] The editor uses the server revision for saves/deletes, surfaces stale-revision conflicts, and explicitly reports that definitions are stored only and are not queued or executed.
- [x] Added static UI/API integration regression coverage.
- [ ] The editor is an initial functional slice, not yet full parity: per-trigger configuration editing, full per-step configuration editing, nested group creation/editing, drag/drop, favorites, context menus, keyboard parity, clipboard operations, undo/redo and recoverable drafts remain open.
- [ ] No execution engine, queue scheduler, pending list or execution history is connected. The editor cannot invoke workflows.
- [ ] Tests are committed but unexecuted in this remote GitHub-only session; browser interaction checks remain open. No GitHub Actions were used.
- [ ] Next: improve typed trigger/sub-action configuration editors and nested group authoring before implementing any execution engine.


- [x] Follow-up editor fix: field edits are mirrored into the draft model immediately, so filtering the action list does not discard unsaved field changes; failed initial loads can be retried by reopening the Actions tab.


### Native Actions trigger and sub-action configuration — December 23, 2026

- [x] Trigger entries now expose enabled/disabled state and editable JSON-object configuration with validation before applying changes to the draft.
- [x] Sub-action entries now expose enabled/disabled state, editable names and JSON-object configuration with validation before applying changes to the draft.
- [x] Added native nested group authoring, nested child insertion, group naming, sequential/random selection toggle and per-child integer selection weights.
- [x] Added persisted per-step weights (1–1,000,000) with model validation; group random-selection configuration is explicitly boolean-validated.
- [x] Nested groups render in parent-before-child order and support ordered child editing/movement/deletion.
- [x] Added regression coverage for UI configuration controls, nested group support, weight bounds and random-selection flag validation.
- [ ] These are configuration editors, not an execution implementation. The supported trigger catalogue is not yet a complete provider event catalogue; no trigger test/dispatch, sub-action runner, queue scheduler, pending execution or history is enabled.
- [ ] Full parity still open: categorized searchable sub-action palette, trigger-specific guided forms, favorites, drag-and-drop, context menus, clipboard, keyboard parity, undo/redo, draft recovery and import/export.
- [ ] Tests remain committed but unexecuted; browser interaction checks remain open. No GitHub Actions were used.
- [ ] Next: replace raw JSON configuration textareas with schema-driven guided forms and build the searchable categorized sub-action palette. Keep definitions inert until the runtime execution safety architecture is ready.


### Supplied Actions reference archive reviewed — December 23, 2026

- [x] Reviewed the user-supplied reference archive's feature register, architecture baseline, Core sub-action inventory, reviewed trigger sample, contract audit, action-definition persistence and execution code.
- [x] Recorded the transferable findings and limitations in `docs/NATIVE_ACTIONS_REFERENCE_AUDIT.md`.
- [x] Confirmed the archive contains inventory metadata for 82 Core sub-action pages and a reviewed sample containing all 37 Core trigger pages; the full reference corpus includes 422 sub-action and 455 trigger pages across active and deferred categories.
- [x] Identified reusable design patterns: documentation-keyed executor contracts, explicit execution-flow outcomes, per-step result records, cancellation propagation, separate action/instance identity, and distinct argument versus variable contexts.
- [x] Recorded critical gaps in the supplied implementation: its engine is sequential only; queue scheduling, trigger dispatch, durable history, nested invocation and loop ownership are not complete. Its SQLite JSON entity is an internal definition model, not an upstream export DTO.
- [x] Added a reference-only index of all 82 Core sub-action documentation entries at `data/reference/sub_actions.core.index.json`. The index stores documentation keys, display titles and categories only; it is not an executable palette or a compatibility claim.
- [ ] Enrich the index with source-linked parameter schemas, output variables and explicit active/deferred scope after auditing each entry. Do not infer serialized fields or runtime behavior from documentation labels.
- [ ] Replace the limited hard-coded editor palette with a categorized searchable catalogue and schema-driven forms.
- [ ] Continue toward a native execution engine in separate safety-reviewed layers; do not copy the reference runtime wholesale or enable public side effects before local tests and browser checks.
- [ ] The archive review did not execute either project's code or tests and does not establish 1:1 behavioral compatibility. No GitHub Actions were used.


### Reference material archive — December 23, 2026

- [x] Created `reference-material/` as the repository home for the supplied Actions reference corpus and its provenance/usage rules.
- [x] Preserved the reviewed Core sub-action index at `data/reference/sub_actions.core.index.json` and the transfer audit at `docs/NATIVE_ACTIONS_REFERENCE_AUDIT.md`.
- [ ] The original uploaded ZIP (approximately 51.5 MB) is not yet stored byte-for-byte in Git. The repository contents API is text-oriented; preserve the original ZIP as a downloadable release/asset or split binary artifact only if a suitable upload path is made available. Do not claim the full archive is committed.
- [ ] Expand the curated reference set with source-linked catalogue schemas, trigger inventories, and the audited domain/execution source excerpts needed for implementation.


## Reference archive expansion — December 23, 2026

- [x] Added `reference-material/ARCHIVE_CONTENT_MAP.md` with source-backed counts and category breakdowns for 421 individual sub-action documentation pages and 454 individual trigger documentation pages, plus the index pages.
- [x] Added `reference-material/EXECUTION_ENGINE_REVIEW.md` after inspecting the reference action engine, sequence runner, Core control-flow executors, definition records and variable/argument contexts.
- [x] Recorded the critical distinction between catalogue presence and executable support. The inspected reference engine is sequential, stops on unsupported executors, and explicitly does not provide queue scheduling, nested-action contexts or complete loop semantics.
- [x] Recorded that only Break, Loop Break and Loop Continue are registered in the inspected Core control-flow executor factory; variable casing, collision, precedence and scope semantics remain unverified in the inspected implementation.
- [ ] Extract the full trigger and sub-action catalogue into machine-readable indexes with source paths, titles, categories and configuration-schema status.
- [ ] Build the searchable categorized native Actions palette from the curated index, displaying only actions that have a reviewed native implementation as executable; other catalogue entries remain clearly marked as reference/planned/unsupported.
- [ ] The original ZIP remains an external supplied archive and is not committed byte-for-byte; the curated indexes and audit documents are the repository-preserved reference set.


## Native Actions reference browser — December 23, 2026

- [x] Added an authenticated read-only endpoint for the curated Core sub-action documentation index.
- [x] Packaged the curated index into the application container image.
- [x] Added a collapsible Actions-panel browser with title/key search and category filters for the 82 indexed Core entries.
- [x] Every catalogue entry is explicitly labelled **Reference only · not executable**. Browsing the reference does not add a step to an action or imply implementation support.
- [ ] Expand the same extraction pipeline to the remaining 339 documented non-Core sub-actions and 454 individual trigger pages, retaining original source paths and configuration-schema status.
- [ ] Build typed native parameter forms only from reviewed schemas; do not generate executable steps from documentation titles alone.
- [ ] Verify endpoint authorization, container packaging and browser behavior through local tests before marking this UI work validated.


### Reference browser regression coverage — December 23, 2026

- [x] Added static regression checks for the authenticated catalogue route, bounded catalogue envelope, container packaging and non-executable UI labels.
- [ ] Execute the focused tests and perform a browser smoke test; these checks are committed but not run in this remote-only session.


## Native action execution foundation — December 23, 2026

- [x] Added explicit execution status/result records, per-step timing records and per-invocation argument/variable context.
- [x] Added a thread-safe executor registry that requires explicit native executor registration and rejects duplicate registrations.
- [x] Added a deterministic sequential engine with disabled-step skipping, ordered execution, sequential nested groups, cancellation checks, wall-clock/step/depth bounds and fail-closed unsupported-step handling.
- [x] Executor exceptions and failures are represented with sanitized history messages; exception details are not copied into execution records.
- [x] No default executors are registered. No chat, provider, filesystem, process or other public side-effect executor is enabled by this foundation.
- [x] Added focused regression tests for ordering, unsupported steps, disabled steps/actions, sanitized failures, nested sequential groups, cancellation, limits and registry uniqueness.
- [ ] This is an inert execution foundation, not a complete parity engine. Random groups, loops, conditions, queue scheduling, pending inspection, durable history, argument interpolation, variable scopes and all side-effect executors remain unimplemented.
- [ ] Tests are committed but not executed in this remote GitHub-only session. No GitHub Actions were used.
- [ ] Next: define typed execution argument/variable scope semantics and durable per-step history before registering any side-effecting executors.


## Typed execution arguments and variables — December 23, 2026

- [x] Added bounded JSON-compatible execution values with finite-number checks, entry limits, nesting limits and serialized-size limits.
- [x] Added a read-only argument stack: newest frame wins, frames can be pushed/popped, names are case-sensitive, and explicit JSON null remains distinguishable from a missing name.
- [x] Added mutable local variable scopes with explicit parent read inheritance, local shadowing, isolated child writes, snapshots and numeric increment.
- [x] Defined resolution precedence as local/inherited variables first, then argument frames. Arguments remain read-only through this API.
- [x] Added safe scalar interpolation for `${name}` tokens. Missing names and compound values fail closed; null becomes an empty string and booleans use lowercase JSON text.
- [x] Integrated typed argument and variable scopes into each action execution context, including explicit child-context creation and argument shadowing.
- [x] Added tests for scope inheritance/isolation, case sensitivity, missing versus null, frame precedence, numeric mutation, bounds and interpolation.
- [ ] Persistent/global variables, cross-action shared state, typed runtime output variables, provider event argument mapping and reference-compatible variable semantics remain undefined.
- [ ] The execution engine remains inert by default: no side-effect executors, queue scheduler or durable execution history are enabled. Tests are committed but not executed in this remote session. No GitHub Actions were used.
- [ ] Next: define durable execution-history records and a bounded history store, then design queue scheduling separately from sequence execution.


## Durable native Actions execution history — December 23, 2026

- [x] Added a versioned atomic JSON history store with bounded file size, configurable bounded retention (maximum 500 records), newest-first snapshots and revision-checked clear.
- [x] Persisted action/step statuses, sanitized error summaries, UTC start/finish timestamps and durations. Monotonic execution timings are converted to UTC-relative timestamps at persistence time.
- [x] History deliberately excludes argument values, variable values, metadata, credentials and arbitrary executor payloads.
- [x] Added an optional history-store hook to the execution engine; callers can opt into durable recording without coupling sequence execution to the web application. Disabled invocations are recorded as well.
- [x] Added authenticated history read API with bounded limit and an origin-checked, revision-protected clear endpoint.
- [x] Added History tab controls for refresh, retention-window selection, step-level inspection and explicit confirmed clear.
- [x] Added focused history-store, engine-integration and webapp contract tests.
- [ ] The web application does not yet construct and pass a history store into a live native action execution service. The history view will remain empty until that service is introduced and safely wired to triggers/manual execution.
- [ ] History is a single-process atomic JSON store; cross-process locking, export, filtering, pagination and configurable retention are future work. Tests and browser checks are committed but not executed in this remote-only session. No GitHub Actions were used.
- [ ] Next: build a bounded queue scheduler and pending-execution lifecycle separately, then introduce a runtime-owned native execution service with safety gates before connecting any triggers or side-effect executors.


## Native action queue scheduler and Pending workspace — December 23, 2026

- [x] Added an in-process queue scheduler independent of the action sequence engine.
- [x] Supports named queues with bounded capacity (1–1000), bounded concurrency (1–8 workers per queue) and a bounded global worker pool.
- [x] Default submission is non-blocking and fails explicitly when full; callers may opt into bounded blocking submission with a timeout.
- [x] Added queue pause/resume, pending-job cancellation and cooperative cancellation signaling for running jobs.
- [x] Added bounded retained job metadata (maximum 2,000 records) and active queue/job snapshots.
- [x] Added authenticated queue inventory, pause/resume and pending cancellation APIs with same-origin mutation checks and audit events.
- [x] Connected the Queues and Pending panels to live queue state, pause/resume and cancellation controls.
- [x] Added scheduler unit tests and webapp API/UI contract tests.
- [ ] The web application does not yet submit native action executions to this scheduler. No public enqueue endpoint was added: enqueue must be owned by a trusted runtime service after safety gates and definition validation.
- [ ] Queue configuration is currently in-memory and resets on process restart; per-action queue options, blocking semantics parity, Always Run policy, priority/fairness, queue deletion and durable pending state remain outstanding.
- [ ] Running cancellation is cooperative: an executor must observe its cancellation event. Tests and browser verification are committed but not executed in this remote-only session. No GitHub Actions were used.
- [ ] Next: create the runtime-owned native execution service that validates saved definitions, checks global/emergency/stream/session permissions, then submits jobs to this scheduler and connects the durable history store.


### Native Actions runtime bridge — 2026-12-23
- [x] Add `NativeActionService` to resolve saved, enabled definitions and submit them to the bounded queue scheduler.
- [x] Re-check runtime safety immediately before worker execution; reject submissions when the runtime interlock fails.
- [x] Connect the service to the headless runtime's session generation, connected/live state, global action switch, Offline mode and emergency stop.
- [x] Route execution results into the existing privacy-conscious durable history store.
- [x] Keep the executor registry empty by default: unsupported sub-actions fail closed and no public side effects are enabled by this bridge.
- [x] Add focused service tests and include the module in the container image.
- [ ] Add reviewed native executors one capability at a time, beginning with non-public internal operations; only then design guarded chat output.
- [ ] Add a manual invocation API/UI that invokes the runtime-owned service and exposes queue job IDs, cancellation and result state without bypassing runtime interlocks.
- [ ] Execute the test suite locally and perform browser/container verification; remote commits do not establish test success.


### Native Actions safe primitive executors — December 23, 2026
- [x] Register native `variable.set` and `variable.increment` executors against the per-invocation variable scope.
- [x] Register native `random.number` using a system-backed random source, inclusive validated bounds and a configurable result variable (default `random_number`).
- [x] Register cooperative, cancellation-aware `delay` execution with bounded polling; the engine's overall execution deadline remains authoritative between steps.
- [x] Keep provider output, filesystem/process access, nested action invocation and logging unregistered; no public side effects are enabled by these primitives.
- [x] Add focused tests for variable mutation, deterministic random bounds and cancellation-aware delay behavior.
- [ ] Review executor-registry injection semantics and add explicit composition so custom executors cannot accidentally suppress required safe primitives.
- [ ] Add lifecycle-managed scheduler shutdown/restart and guarded manual invocation APIs before enabling UI-triggered execution.
- [ ] Run focused and full tests locally; remote GitHub operations do not execute tests. No GitHub Actions.


### Native Actions weighted random groups — December 23, 2026
- [x] Implement random group selection using each enabled child's validated positive integer weight and a system-backed random source.
- [x] Execute exactly one eligible child in a random group; disabled and unselected children are represented as skipped in step history.
- [x] Empty/all-disabled random groups complete without side effects; malformed modes and invalid weights fail closed.
- [x] Preserve sequential group behavior and the engine's shared step/depth/deadline/cancellation bounds.
- [x] Add regression coverage for one-child selection and all-disabled groups.
- [ ] Nested action invocation remains blocked until cross-action recursion/cycle detection and shared execution-budget semantics are implemented.
- [ ] Trigger routing, lifecycle-managed scheduler shutdown, manual invocation UI/API and reviewed output executors remain open. Tests are committed but not executed; no GitHub Actions.


### Native Actions executor composition and variable validation — December 23, 2026
- [x] Fix injected executor registries so safe built-in primitives are added individually when absent instead of being entirely skipped when any custom executor exists.
- [x] Preserve explicitly injected handlers for matching sub-action types; defaults never overwrite caller registrations.
- [x] Validate `variable.increment` names and finite numeric amounts at definition-save time.
- [x] Validate optional `random.number` result-variable names at definition-save time.
- [x] Add focused regression tests for registry composition and malformed variable configuration.
- [ ] Nested `action.run` remains disabled until recursion/cycle detection and a shared cross-action execution budget are implemented.
- [ ] Scheduler lifecycle management, guarded manual invocation, trigger routing, public output executors and full Actions parity remain open. Tests are committed but not executed in this remote session. No GitHub Actions.


### Native Actions nested action execution — December 23, 2026
- [x] Add a shared execution-budget object covering the root invocation and nested actions: total step count, wall-clock deadline and nested action depth.
- [x] Track the active action-ID stack and reject direct or indirect recursive action references at execution time.
- [x] Register the native `action.run` executor; it resolves the latest saved definition, rejects missing/disabled targets and executes inline rather than submitting another queue job.
- [x] Child actions receive a child argument/variable context: parent values are readable through inherited scope, while child variable writes remain isolated from the parent.
- [x] Propagate the same cancellation event and shared step/deadline/depth budget through nested calls; nested executions are recorded in durable history.
- [x] Bound optional nested argument payloads during definition validation.
- [x] Add regression coverage for nested execution, self-cycle rejection and shared step-budget exhaustion.
- [x] Add direct and indirect cycle rejection plus parent-cancellation propagation regression cases.
- [ ] Add an explicit nested-depth boundary regression and decide argument/variable write-back semantics before offering shared mutable scopes.
- [ ] Queue lifecycle management, guarded manual invocation APIs, trigger routing and reviewed provider-output executors remain open. Tests are committed but not executed in this remote session. No GitHub Actions.


### Native Actions scheduler lifecycle and concurrency — December 23, 2026
- [x] Add per-action non-concurrent serialization across queues; an action configured for concurrent execution can overlap its own invocations, subject to queue worker/capacity limits.
- [x] Add graceful queue shutdown that unpauses and drains pending work, alongside immediate shutdown that cancels pending and signals running jobs.
- [x] Expose scheduler stopped state and prevent service restart until all prior worker threads have actually exited.
- [x] Add NativeActionService shutdown/start lifecycle; owned schedulers are recreated on restart, while injected schedulers remain caller-owned.
- [x] Bind the native action service lifecycle to runtime Start/Stop so pending jobs are cancelled and running jobs receive cooperative cancellation at Stop.
- [x] Pass the saved action concurrency option into scheduler submission.
- [x] Add regression coverage for same-action serialization, concurrent overlap, graceful drain, service shutdown and restart.
- [ ] Define and implement Streamer.bot-compatible Always Run semantics only after validating the exact reference behaviour; do not infer it from the option name.
- [ ] Add explicit non-cooperative worker shutdown timeout tests and verify runtime restart handling when a worker has not exited.
- [ ] Guarded manual invocation API/UI, trigger routing and reviewed provider-output executors remain open. Tests are committed but not executed in this remote session. No GitHub Actions.


### Native Actions shutdown and nested-depth regression coverage — December 23, 2026
- [x] Add a bounded-shutdown test proving a non-cooperative executor does not make shutdown wait indefinitely and that the scheduler remains marked active until its worker exits.
- [x] Add a nested-action depth-boundary test for the maximum permitted chain and the first rejected nested invocation.
- [x] Keep nested-depth failure surfaced as a failed parent step with sanitized diagnostics; do not expose internal stack details.
- [ ] Execute focused queue, action execution, action service and runtime lifecycle tests locally; remote GitHub editing cannot execute them.
- [ ] Always Run semantics remain intentionally unimplemented pending reliable reference evidence. Manual invocation, trigger routing and reviewed provider-output executors remain open. No GitHub Actions.


### Native Actions guarded manual execution — December 23, 2026
- [x] Add an authenticated POST endpoint accepting only a saved action ID; callers cannot supply action definitions, arbitrary execution context or arguments.
- [x] Route manual requests through the runtime-owned NativeActionService and its generation, connected/live-stream, global action switch, Offline mode and emergency-stop checks.
- [x] Return a queued job ID rather than claiming synchronous completion; audit only a hash of the action ID.
- [x] Add a confirmation-gated Run now control in the Actions editor; unsaved drafts and dirty edits cannot be run.
- [x] Make queue snapshots, pause/resume and pending cancellation operate on the runtime-owned scheduler rather than the separate webapp scheduler.
- [x] Add API/UI contract regression coverage for guarded manual invocation and runtime-owned queue routing.
- [ ] Verify endpoint behavior with authenticated HTTP integration tests, including absent runtime, disabled action, offline mode, unknown stream state, emergency stop, generation change and successful enqueue.
- [ ] Queue configuration APIs still need a clear ownership/persistence design; Always Run semantics, trigger routing and reviewed provider-output executors remain open. Tests are committed but not executed. No GitHub Actions.


### Native Actions manual-run boundary hardening — December 23, 2026
- [x] Keep Run now disabled for disabled definitions as well as unsaved/dirty drafts; server-side validation remains authoritative.
- [x] Return a not-found response for unknown action IDs instead of an unhandled server error.
- [x] Preserve fail-closed behavior when the runtime is absent, the action is disabled, or any runtime interlock rejects execution.
- [ ] Add executable authenticated HTTP integration tests and a browser interaction pass before enabling this control in a live deployment. No tests were executed in this remote session; no GitHub Actions.


### Runtime Stop interlock ordering — December 23, 2026
- [x] Invalidate the runtime session generation and clear connected/live state before shutting down native action workers.
- [x] Ensure a worker racing with Stop fails its final runtime safety check before it can begin a new action execution.
- [x] Add a regression assertion for interlock invalidation ordering.
- [ ] Execute runtime/action queue regression tests locally and perform a controlled Stop/Start exercise before live use. No tests were executed in this remote session; no GitHub Actions.


### Native normalized-event trigger routing — December 23, 2026
- [x] Add a provider-neutral trigger router accepting only validated NormalizedEvent envelopes.
- [x] Match supported event types to enabled action triggers and enabled actions; one action is queued once even if multiple of its triggers match.
- [x] Support exact platform/channel/actor filters and bounded case-insensitive message-contains filtering; unknown filter keys and event types fail closed.
- [x] Pass bounded event context (event payload, type, provider, platform, channel, actor, timestamp and real delivery ID) into the execution argument stack.
- [x] Deduplicate only when the provider supplied a real delivery ID, scoped by provider and platform, with bounded in-memory retention.
- [x] Dispatch matching normalized native Twitch chat events from the runtime into the native action service; preserve channel identity at the adapter mapping boundary.
- [x] Reuse the same runtime session, connection, live-stream, global action switch, Offline mode and emergency-stop interlocks as manual execution.
- [x] Add focused router, service-dispatch, adapter-mapping and runtime-interlock regression coverage; package the router and provider contract modules in the container image.
- [ ] Native trigger integration currently activates only native Twitch chat-message events. Chat command parsing, follow/subscription/raid/reward and stream lifecycle subscriptions, timer/manual triggers, and compatibility-provider event normalization remain open.
- [ ] Trigger configuration UI needs typed filter editors and validation. Tests are committed but not executed; no GitHub Actions.

- [x] Add an explicit runtime entry point for supported normalized Twitch chat events; it maps into the established event envelope and enters the existing bounded queue with the active runtime generation.
- [ ] Native Twitch adapter lifecycle is not yet attached to this entry point. Runtime-owned provider selection, stream lifecycle authority and native EventSub online/offline subscriptions must be completed before claiming end-to-end native trigger operation.


### Native Twitch stream lifecycle EventSub — December 23, 2026
- [x] Add version-1 WebSocket subscriptions for `stream.online` and `stream.offline` alongside native chat messages, using the broadcaster ID and the existing user-token WebSocket session.
- [x] Validate each subscription acknowledgement (enabled status, exact event type and exact session ID); transient/auth/rejection outcomes remain bounded and sanitized.
- [x] Normalize lifecycle notifications only after validating provider event type, real EventSub message ID and exact broadcaster identity.
- [x] Map lifecycle events into the runtime event envelope with provider, channel and delivery identity preserved.
- [x] Update runtime stream state from native EventSub lifecycle notifications; stream state remains unknown until an authoritative lifecycle event is received.
- [x] Add fixtures for request bodies, both event normalizers, WebSocket callback delivery, adapter mapping and runtime live/offline transitions.
- [ ] Native adapter lifecycle still needs to be selected and started by the runtime. The current runtime startup still starts the compatibility transport; broadcaster-account configuration and provider selection must be implemented before native operation can replace it.
- [ ] Offline-trigger execution remains blocked by the current live-stream action interlock and needs an explicit, narrowly scoped lifecycle safety policy. Tests are committed but not executed. No GitHub Actions.

- [x] Harden lifecycle type parsing against non-string/unhashable JSON values and make trigger routing skip malformed action snapshots rather than raising.
- [x] Add regression fixtures for malformed lifecycle types and malformed action snapshot structures.


### Runtime-owned native Twitch provider selection — December 23, 2026
- [x] Add persisted provider selection with a compatibility default and an explicit native Twitch mode; settings validation requires a numeric broadcaster user ID for native mode.
- [x] Add dashboard controls for provider selection and broadcaster identity. Both settings use optimistic expected-value checks and are marked runtime-restart-bound.
- [x] Start the native Twitch adapter through ProviderRegistry when native mode is selected; do not construct or connect the compatibility transport in that mode.
- [x] Wire native normalized EventSub callbacks into the existing bounded runtime queue and bind callbacks/status changes to a connection generation.
- [x] Expose native provider connection status and declared capabilities to the runtime; reset connection/live authority and discard queued work on reconnect/failure/stop boundaries.
- [x] Stop/unregister the native adapter through the registry lifecycle and preserve the existing emergency stop, runtime generation, stream-live, Offline mode and global action execution gates.
- [x] Route runtime-generated chat output through the active provider adapter so native Twitch mode can use Helix Send Chat Message instead of requiring a compatibility connection.
- [x] Package provider registry, adapter, EventSub, OAuth, credential, token, Helix and chat sender modules in the application container image.
- [x] Add regression coverage for native-vs-compatibility startup selection, missing broadcaster configuration, settings persistence/validation, dashboard controls and restart metadata.
- [ ] Native mode requires saved Twitch application credentials and a connected bot OAuth identity with the required chat scopes. No live OAuth/EventSub/Helix test has been performed.
- [x] On native EventSub connection, query Twitch Helix Get Streams for the configured broadcaster on a background thread; set stream state to live/offline only from a validated response. API failures leave state unknown, and a stream-state revision guard prevents a late query result from overwriting a newer EventSub lifecycle notification.
- [ ] Runtime status and capability dashboard presentation still needs native-provider-specific labels; some older dashboard copy is compatibility-oriented.
- [ ] Native command/redeem event schemas, chat command parsing, follow/subscription/raid/reward triggers, timer triggers, offline-trigger safety semantics and complete Actions sub-action output execution remain open.
- [ ] Tests are committed but not executed in this remote session. Perform local unit tests, container build, browser interaction and controlled native Twitch acceptance before enabling this mode on a live channel. No GitHub Actions.
- [x] Reject clearing or replacing the broadcaster identity with non-numeric text while native Twitch mode is selected.


### Native Twitch startup stream-state reconciliation — December 23, 2026
- [x] Extend the existing Helix client with bounded Get Streams lookup using the application token, validated broadcaster identity and sanitized failure categories.
- [x] Validate stream response identity and required fields; retain only broadcaster ID, stream ID and start timestamp. An empty data array is an authoritative offline result.
- [x] Schedule reconciliation on a background thread after EventSub reports connected; never block the WebSocket receive loop or runtime startup.
- [x] Keep stream state unknown when credentials or API access are unavailable; do not infer offline from a failed request.
- [x] Guard the result with connection generation and stream-state revision so stale requests cannot overwrite newer EventSub lifecycle notifications or a stopped/replaced runtime.
- [x] Add fixtures for live, offline, malformed/mismatched response, authentication failure and EventSub-vs-query race behavior.
- [ ] Tests are committed but have not been executed in this remote session. No live Twitch API request or controlled live-channel acceptance has been performed. No GitHub Actions.
- [x] Make native provider status visible in the runtime dashboard: identify native Twitch mode, show live/offline/unknown state, authoritative state source, last-check time and diagnostic detail.
- [ ] Continue native event coverage (follow, subscription, raid and reward redemption) and complete native Actions output executors.


### Native Twitch runtime diagnostics UI — December 23, 2026
- [x] Detect native Twitch mode from the active runtime-start snapshot rather than from saved settings, so pending restart changes cannot mislabel the active provider.
- [x] Show a native-specific connected/live/offline/unknown status label.
- [x] Surface the authoritative stream-state source, last successful check timestamp and safe diagnostic detail in runtime status.
- [x] Keep compatibility-mode status behavior unchanged.
- [x] Add static regression coverage for native mode detection and stream-state diagnostics.
- [ ] Execute dashboard/webapp regression tests and browser interaction checks locally; not run in this remote session. No GitHub Actions.
- [ ] Next: implement native Twitch follow EventSub subscription, normalization, mapping and runtime routing, then proceed to subscription/raid/reward events. Complete native Actions output executors remains a parallel milestone.


### Native Twitch follow EventSub v2 — December 23, 2026
- [x] Add a version-2 `channel.follow` WebSocket subscription scoped to the configured broadcaster and authorized moderator account.
- [x] Validate follow notifications against the exact broadcaster identity, real EventSub delivery ID, follower ID/login/display name and followed timestamp before normalization.
- [x] Dispatch follow notifications through the WebSocket callback and preserve provider, channel, actor and delivery identity in the runtime event mapping.
- [x] Route native follow events into the native action trigger router using the existing live-stream, session, action-enabled, Offline mode and emergency-stop safety interlocks.
- [x] Request Twitch `moderator:read:followers` during user OAuth and require it before starting native EventSub; existing authorizations must reconnect and grant the added permission.
- [x] Advertise the native `channel.follow` capability and add fixture coverage for subscription body, normalization, broadcaster mismatch, websocket delivery, mapping and action dispatch.
- [ ] Tests are committed but have not been executed in this remote session. No live Twitch OAuth/EventSub acceptance or browser test has been performed. No GitHub Actions.
- [ ] Next: implement native subscription notifications, then raids and reward redemptions; review OAuth migration messaging and capability behavior when individual event scopes are unavailable.


### Native Twitch incoming raid EventSub — December 23, 2026
- [x] Add the `channel.raid` v1 WebSocket subscription scoped to the configured target broadcaster. Twitch documents this event as requiring no event-specific authorization scope.
- [x] Validate notification type, actual EventSub message ID, exact target broadcaster, source/target identities and bounded non-negative viewer count.
- [x] Normalize and map incoming raids to the native runtime `Raid` event while preserving source broadcaster, target channel, viewer count and provider delivery identity.
- [x] Route native raid events into the Actions trigger dispatcher with the existing live-stream, session-generation, action-enabled, Offline mode and emergency-stop interlocks.
- [x] Add fixture coverage for subscription setup, valid normalization, target mismatch, invalid viewer count, WebSocket delivery, runtime mapping and guarded Actions dispatch.
- [ ] Tests are committed but have not been executed in this remote session. No live Twitch EventSub or browser acceptance test has been performed. No GitHub Actions.
- [ ] Next: subscription notifications require a separately designed broadcaster authorization grant for `channel:read:subscriptions`; do not assume the bot moderator's chat token is authorized as the broadcaster. Then implement reward redemptions with their precise authorization and reward identity contract.


### Native Twitch subscription notifications and broadcaster authorization — December 23, 2026
- [x] Add an independent broadcaster OAuth transaction namespace and private token file; bot chat/follow credentials and broadcaster subscription credentials cannot overwrite or revoke one another.
- [x] Request only `channel:read:subscriptions` for the broadcaster grant and validate that exact required scope in both the token response and Twitch token-validation response.
- [x] Add authenticated dashboard connect/status/disconnect APIs and separate UI controls for broadcaster authorization. OAuth callback state is resolved against the two isolated transaction namespaces and remains browser-session-bound, single-use and PKCE-protected.
- [x] Compose subscription EventSub requests with the broadcaster user token only when its validated Twitch user ID exactly matches the configured broadcaster ID and the required scope is present. The bot token remains responsible for chat/follow/raid subscriptions.
- [x] Subscribe to `channel.subscribe`, `channel.subscription.gift`, `channel.subscription.message` and `channel.subscription.end` v1 over the existing WebSocket, using the broadcaster-authorized token.
- [x] Validate broadcaster identity, actual EventSub delivery ID, typed scalar payload fields and bounded resubscription message text; normalize all four variants into the shared native `channel.subscription` Actions trigger while retaining the exact subtype in event arguments.
- [x] Add tests for separate token storage/scope requests, isolated transaction namespaces, broadcaster-only status, broadcaster identity matching, subscription setup/normalization, malformed field rejection, runtime mapping and guarded Actions dispatch.
- [ ] Tests are committed but have not been executed in this remote session. No live Twitch OAuth/EventSub acceptance or browser interaction test has been performed. Existing bot and broadcaster grants must be authorized separately; after connecting/revoking the broadcaster grant, restart the native runtime so EventSub subscriptions are reconciled. No GitHub Actions.
- [ ] Next: native Channel Points reward redemption EventSub with broadcaster authorization (`channel:read:redemptions`), then complete event-specific trigger filter controls and native Actions output executors.


### Native Twitch Channel Points reward redemptions — December 23, 2026
- [x] Extend the isolated broadcaster OAuth grant to request and validate both `channel:read:subscriptions` and `channel:read:redemptions`; allow existing grants with missing newly-required scopes to be reauthorized from the dashboard.
- [x] Add `channel.channel_points_custom_reward_redemption.add` v1 subscription using the broadcaster's own user token and exact broadcaster identity on the existing EventSub WebSocket.
- [x] Validate broadcaster and redeemer identity, actual EventSub delivery ID, redemption ID/status/timestamp, bounded user input and reward ID/title/prompt/cost before normalization.
- [x] Map redemptions into native `channel.reward_redemption` events and dispatch matching Actions triggers with the existing live-stream/session/action-enabled/Offline-mode/emergency-stop interlocks.
- [x] Expose the redemption capability and update dashboard authorization guidance to list both broadcaster scopes.
- [x] Add tests for reward normalization, malformed reward cost, wrong broadcaster, WebSocket delivery, adapter mapping and guarded runtime action dispatch.
- [ ] Tests are committed but have not been executed in this remote session. No live Twitch OAuth/EventSub acceptance or browser interaction test has been performed. Existing broadcaster grants must be reauthorized to add the redemption scope, then the native runtime restarted. No GitHub Actions.
- [ ] Next: add reward-specific trigger filters and fulfil/cancel handling only after the required moderation/update permissions and safe side-effect contract are designed; continue native Actions output executors and full trigger configuration UI.

- [x] Final regression fixtures also verify that the broadcaster EventSub client sends the separate broadcaster user token on subscription-creation requests and that both broadcaster scopes are mandatory in the independent grant.
- [x] Isolate broadcaster-only EventSub authorization/subscription failures: native chat, follow and raid transport remains active, while subscription/redemption capabilities stay unknown until their subscriptions are successfully enabled.


### Native Actions — Channel Points reward-specific trigger filters — December 23, 2026
- [x] Add strict persisted trigger-filter validation for exact reward ID/title, redemption status, minimum/maximum point cost and case-insensitive user-input substring; enforce bounded strings, allowed status values, integer cost bounds and ordered cost ranges.
- [x] Extend the native trigger router to match reward filters against normalized redemption identity/status/reward/user-input data; malformed or unsupported filters fail closed.
- [x] Replace raw JSON editing for reward-redemption triggers with structured dashboard controls while preserving JSON configuration editing for other trigger types.
- [x] Add regression coverage for valid/invalid filter definitions, matching and non-matching reward events, unknown filter rejection and dashboard control presence.
- [ ] Tests have been committed but not executed in this remote session. Perform focused action-definition/router/webapp tests and browser interaction checks locally before relying on filters in a live channel. No GitHub Actions.
- [ ] Next: finish typed configuration for the remaining trigger types, implement native chat output sub-actions with the provider adapter and existing safety/delivery semantics, then design broadcaster-authorized redemption fulfil/cancel operations separately.
- [x] Harden status-filter validation against non-string JSON values (including arrays) and add a regression case; malformed values are rejected as validation errors rather than escaping as type errors.


### Native Actions — provider-backed chat.send sub-action — December 23, 2026
- [x] Add strict `chat.send` definition validation for a bounded non-empty message template and an optional supported chat platform; reject unknown configuration fields and malformed platform values.
- [x] Register a native `chat.send` executor that resolves bounded scalar argument/variable interpolation, constructs a provider-neutral outbound message and fails closed if no provider sender is configured.
- [x] Route native action output through the runtime's active provider adapter (native Twitch or the compatibility adapter) rather than bypassing the provider contract.
- [x] Recheck session/stream/action permission/Offline-mode/emergency-stop interlocks at execution and again at the outbound transport boundary under the outbound-effect lock.
- [x] Treat any delivery result other than confirmed `sent` as execution failure; never automatically retry unknown/ambiguous delivery acknowledgements, preventing duplicate public messages.
- [x] Add structured dashboard editing for chat message templates and platform selection; other sub-action configuration remains on its existing editor pending typed forms.
- [x] Add regression coverage for message/platform validation, interpolation, provider dispatch, safety changes between queue and send, ambiguous delivery non-retry and dashboard controls.
- [ ] Tests have been committed but not executed in this remote session. Run focused action service/definition/runtime/webapp tests and browser acceptance locally before enabling public output in a live channel. No GitHub Actions.
- [ ] Next: implement chat.reply semantics and typed editors for remaining sub-actions; then continue provider-neutral output coverage and full Actions parity.
- [x] Apply Twitch's 500-character outbound message bound both to saved definitions and again after variable interpolation at execution time; oversized dynamic messages are rejected before reaching the provider. Regression coverage added.
- [x] New chat-send steps start with an empty message template instead of a whitespace placeholder, so the action cannot be saved with an invisible unintended public message.
- [x] Refine the transport-boundary regression so the safety callback changes after the executor's pre-send check and is denied by the runtime sender itself; update the service contract documentation to reflect the now-enabled guarded chat output path.


### Native Actions — verified Twitch chat.reply sub-action — December 23, 2026
- [x] Extend the provider-neutral outbound chat contract with an optional bounded reply-parent message ID.
- [x] Preserve the actual Twitch chat event `message_id` independently from the EventSub notification delivery ID; reject chat notifications without a valid message ID so reply targets are never fabricated.
- [x] Add `chat.reply` definition validation with a bounded non-empty message and no caller-supplied reply target.
- [x] Implement `chat.reply` using the triggering event's verified message ID, Twitch-only platform scope and the same variable interpolation, delivery acknowledgement and runtime safety checks as `chat.send`.
- [x] Send the parent identity through Twitch Helix `reply_parent_message_id`; expose native Twitch reply capability and explicitly reject replies through the compatibility transport rather than silently degrading to a normal chat message.
- [x] Add a structured dashboard editor explaining that replies target the triggering Twitch chat message.
- [x] Add regression coverage for EventSub message identity, outbound contract validation, Helix reply payload, missing-target fail-closed behavior, definition validation, compatibility rejection and editor controls.
- [ ] Tests have been committed but not executed in this remote session. Run focused EventSub, provider-contract, adapter, action-definition, action-service and webapp tests; complete browser verification before live use. No GitHub Actions.
- [ ] Next: continue typed configuration and native implementations for the remaining sub-actions; then add richer action argument/trigger context and queue/history parity.
- [x] Add an explicit native Twitch capability regression asserting `chat.reply` is supported; compatibility capability remains explicitly unsupported whether or not its event catalogue has been discovered.


### Native Actions — typed configuration for local sub-actions — December 23, 2026
- [x] Replace raw JSON configuration editing with dedicated controls for delay duration, variable assignment (JSON-typed value), variable increment (numeric amount), random number bounds/result variable, and nested action target/arguments.
- [x] Keep chat.send and chat.reply on their existing dedicated message editors; group selection remains represented by the native nested group controls.
- [x] Tighten definition validation for delay, variable.set, variable.increment, random.number and action.run: reject unknown fields, invalid numeric values, and malformed nested action config.
- [x] Add regression coverage for typed editor presence, unknown configuration fields, invalid delay bounds, non-finite increments, invalid random ranges and empty result-variable names.
- [ ] Tests have been committed but not executed in this remote session. Run focused action definition and webapp tests, then browser-check each editor's save/reload behavior. No GitHub Actions.
- [x] Implemented the bounded native log.write executor and typed log editor below. Remaining gaps: additional provider-specific output and moderation sub-actions, followed by browser acceptance and full Actions parity.
- [x] Add a native `log.write` executor that interpolates bounded templates into the application's named logger only; no arbitrary file paths, shell commands or external destinations are accepted. Add severity controls (debug/info/warning/error), strict schema validation and execution/definition/UI regression coverage.
- [x] Harden numeric editor application so empty delay, increment and random-bound fields are rejected instead of silently becoming zero; reject non-string log severity values safely.


### Native Actions — typed chat message and command triggers — December 23, 2026
- [x] Add strict typed configuration for `chat.message` substring filters and `chat.command` exact command-token filters, including optional provider/platform, channel and actor constraints.
- [x] Route native chat command triggers from normalized chat message events; match the first whitespace-delimited command token, case-insensitive by default with an explicit case-sensitive option.
- [x] Keep unsupported filter fields and malformed command tokens fail-closed; enforce bounded strings and boolean case sensitivity at definition save. Normalize the earlier `contains` draft key to `message_contains` for compatibility.
- [x] Add dedicated dashboard controls for chat message and command trigger filters rather than raw JSON.
- [x] Add definition validation, router behavior and dashboard regression coverage.
- [ ] Tests have been committed but not executed in this remote session. Browser verification and live provider acceptance remain outstanding. No GitHub Actions.
- [ ] Next: expand typed configuration to lifecycle and subscription triggers, then implement additional provider-specific sub-actions under explicit capability and authorization gates.


### Native Actions — typed subscription trigger filters — December 23, 2026

- [x] Add strict subscription trigger filters for Twitch subscription tier (1000/2000/3000) and gifted versus non-gifted subscriptions.
- [x] Route normalized subscription, gift, message and end event variants into the shared subscription trigger type; gifted events default to gifted only when the normalized event does not explicitly provide the flag.
- [x] Add typed dashboard controls for tier and gift status, alongside optional platform/channel/actor filters.
- [x] Add definition validation, router matching and dashboard regression coverage.
- [ ] Tests are committed but have not been executed in this remote session. Browser verification and live EventSub acceptance remain outstanding. No GitHub Actions.
- [ ] Next: add typed filters for raid and follow triggers, then implement additional provider-specific sub-actions under explicit capability and authorization gates.


### Native Actions — typed Follow and Raid trigger filters — December 23, 2026

- [x] Add strict Follow trigger configuration for optional platform, target channel and follower identity.
- [x] Add strict Raid trigger configuration for optional target channel, source channel and bounded minimum/maximum viewer counts.
- [x] Route Follow and Raid filters against normalized provider identity and raid source/viewer metadata; malformed or unsupported fields fail closed.
- [x] Add dedicated typed dashboard editors for Follow identity filters and Raid source/viewer filters.
- [x] Add definition validation, router matching and dashboard contract regression coverage.
- [ ] Tests have been committed but have not been executed in this remote session. Browser verification and live provider acceptance remain outstanding. No GitHub Actions.
- [ ] Next: review and complete lifecycle trigger semantics, then continue native moderation and provider-specific sub-actions under explicit capability and authorization gates.


### Native Actions — typed stream lifecycle trigger configuration — December 23, 2026

- [x] Add strict typed configuration for stream.online and stream.offline triggers using optional platform, channel and actor identity filters.
- [x] Add dedicated dashboard controls for both lifecycle trigger types; unsupported fields are rejected at definition save.
- [x] Keep router matching bound to normalized event platform/channel/actor identity and preserve existing stream lifecycle safety policy at dispatch.
- [x] Add definition validation, router identity matching and dashboard contract regression tests.
- [ ] Tests are committed but have not been executed in this remote session. Browser verification and native EventSub lifecycle acceptance remain outstanding.
- [ ] Important safety boundary: stream.offline trigger matching does not relax the runtime's live-stream execution gate; offline actions require a separately reviewed lifecycle execution policy before they can run while offline.
- [ ] Next: design the narrow lifecycle execution policy for offline-only actions, then continue native moderation sub-actions behind explicit provider capability and authorization checks. No GitHub Actions.


### Native Actions — restricted offline lifecycle execution policy — December 23, 2026

- [x] Add an explicit opt-in `offline_safe` action option, default false and strictly boolean.
- [x] Permit Stream Offline triggers only for actions opted into offline-safe execution.
- [x] Restrict offline-safe definitions to local-only delay, variable, random-number, log and nested group primitives; reject chat output and nested action invocation to prevent indirect external effects.
- [x] Add a separate runtime safety gate requiring confirmed offline state, active provider connection, current session generation, global action execution permission, Offline test mode disabled and emergency stop inactive.
- [x] Dispatch native Twitch Stream Offline events only after the runtime has committed the offline state and advanced the session generation.
- [x] Add regression coverage for option validation, safe/unsafe action filtering, nested action rejection and runtime interlocks.
- [ ] Tests have been committed but not executed in this remote session. Browser verification and native EventSub lifecycle acceptance remain outstanding.
- [ ] Offline-safe actions intentionally cannot send chat, invoke other actions or perform provider operations. Expand only after each new operation has an explicit offline safety classification and dedicated tests. No GitHub Actions.
- [ ] Next: native moderation sub-actions, beginning with a capability/authorization design and no implicit permission escalation.


### Native Actions — Twitch timeout moderation — December 23, 2026

- [x] Add a dedicated timeout transport using Twitch Helix Ban User with a bounded 1-second to 14-day duration and response identity verification.
- [x] Add a `moderation.timeout` definition schema with bounded duration and reason; target is sourced only from the normalized triggering event's actor ID, never a caller-provided user ID.
- [x] Inject moderation through the native Twitch adapter and recheck runtime safety under the outbound side-effect lock.
- [x] Add a separate least-privilege moderator OAuth token store and OAuth connect/status/disconnect endpoints requesting only `moderator:manage:banned_users`; existing chat and broadcaster grants remain independent.
- [x] Add a dedicated dashboard authorization card and structured timeout editor.
- [ ] Add focused transport, OAuth callback, adapter, action-service and webapp regression tests; tests are not yet executed.
- [ ] Verify OAuth callback/browser behavior and moderator membership with a controlled account. No live moderation call has been made.
- [ ] Add further moderation operations only with separate schemas, permissions, audit treatment and response verification. No GitHub Actions.


#### Twitch timeout moderation — integration and verification update

- [x] Wire the dedicated moderator OAuth grant into the native Twitch adapter without changing chat or broadcaster OAuth scopes.
- [x] Register the timeout executor in the native action service and route it through the runtime's outbound side-effect lock and current safety callback.
- [x] Add regression coverage for Helix timeout response identity, missing scope, invalid duration, ambiguous network outcomes, trusted event actor targeting, and isolated OAuth route/store configuration.
- [x] Expose the timeout action in the Actions sub-action selector and add duration/reason controls; dashboard JavaScript was syntax-parsed successfully.
- [ ] Python test suite remains unexecuted; no live Twitch authorization or moderation request has been performed.
- [ ] Browser-level OAuth callback and controlled moderator membership acceptance remain release gates. No GitHub Actions.


### Native Actions — Twitch permanent ban and unban — December 23, 2026

- [x] Add permanent ban through Twitch Helix moderation bans with no duration field; require a verified 200 response matching broadcaster, moderator and target identities.
- [x] Add unban through the Helix DELETE operation; accept only the documented 204 No Content acknowledgement.
- [x] Reuse the dedicated moderator OAuth grant and existing least-privilege scope; no new scopes or credentials are requested.
- [x] Add strict `moderation.ban` and `moderation.unban` action schemas. Ban reason is bounded; unban accepts no configuration fields.
- [x] Derive both targets only from the normalized triggering event's trusted `actor_id`; caller-supplied user IDs are rejected.
- [x] Route both operations through the native provider adapter and runtime outbound-effect lock with the current safety callback.
- [x] Add structured Actions editors and regression coverage for transport acknowledgements, ambiguous timeouts, schema validation, actor targeting and dashboard controls.
- [ ] Execute focused Python tests and full regression suite locally; tests are committed but not executed in this remote session.
- [ ] Verify OAuth callback/browser behavior and controlled moderator membership. No live ban or unban request has been made.
- [ ] Review audit visibility and add explicit operator confirmation for permanent ban before production enablement. No GitHub Actions.


#### Permanent-ban operator opt-in safeguard

- [x] Require `operator_confirmed: true` in the saved `moderation.ban` definition; missing or false confirmation is rejected by schema validation.
- [x] Add an unchecked-by-default explicit confirmation checkbox to the Actions editor. The saved definition must carry the operator's opt-in before a permanent ban action can be saved.
- [x] Extend schema and dashboard regression coverage for the opt-in boundary.
- [ ] This is configuration-time authorization, not per-event approval. Operators should only enable a ban action when they intentionally want its configured trigger to permanently ban matching users. Live acceptance and audit review remain required.


#### Permanent moderation operations — implementation verification snapshot

- [x] Ban/unban methods are exposed by the native Twitch adapter and share the existing moderator grant; capability text now describes all three operations.
- [x] Dashboard authorization copy identifies timeout, permanent ban and unban.
- [x] Dashboard JavaScript parsed successfully after the editor changes.
- [x] Repository source checks confirmed the service registrations, runtime safety callback, schema types, transport methods, UI options and regression test additions are present.
- [ ] These source checks are not a substitute for executing Python tests; all Python regression tests remain unexecuted in this remote session.
- [ ] Permanent-ban opt-in is saved with the action definition and applies to all events that trigger that action. Review trigger scope carefully before enabling. No live moderation calls were made.


### Native Actions — moderation audit and permanent-ban trigger safeguards — December 23, 2026

- [x] Add a dedicated bounded moderation audit store with atomic writes, restrictive file permissions and a 500-record retention ceiling.
- [x] Record timeout, permanent-ban and unban transport outcomes with timestamp, operation, status and a short target fingerprint. Never persist plaintext target IDs, moderation reasons, access tokens or secrets.
- [x] Expose the audit snapshot through the authenticated `GET /api/v1/actions/moderation-audit` endpoint with a bounded limit.
- [x] Add a Moderation Audit panel to Actions → History with manual refresh and privacy explanation.
- [x] Package the audit store in the application image and wire the runtime to record confirmed, rejected, retryable, permanent-failure and unknown transport results.
- [x] Restrict permanent-ban definitions to enabled `chat.command` triggers only; reject broad event triggers and actions with no enabled command trigger. Existing explicit operator opt-in remains required.
- [x] Add regression coverage for audit retention, privacy, permissions, invalid records, route/dashboard presence, runtime wiring and broad-trigger rejection.
- [ ] Execute the Python audit, action-definition, action-service, runtime and webapp regression tests locally; they are committed but not executed in this remote session.
- [ ] Browser-check the audit panel, validate file persistence across container restart and review audit file backup/retention behavior.
- [ ] Controlled moderator-account acceptance remains outstanding. No live timeout, ban or unban operation has been made. No GitHub Actions.


#### Permanent-ban runtime context enforcement

- [x] Router now attaches the exact trigger types that matched a normalized event to the execution argument context.
- [x] The permanent-ban executor independently requires a Twitch chat-message event whose matched trigger type is exactly `chat.command`; nested/manual/broad-event contexts without that provenance fail closed.
- [x] Added router and executor regression fixtures for the provenance context.
- [ ] Execute the focused router, action-service and definition test modules locally. No Python tests have been run in this remote session.


### Native moderation audit — privacy and file-integrity hardening — December 23, 2026

- [x] Replace predictable SHA-256 target fingerprints for new records with installation-keyed HMAC-SHA-256 fingerprints, preventing offline guessing of low-entropy identifiers from an audit-file disclosure.
- [x] Create and persist a random 256-bit fingerprint key with restrictive permissions; reject symlinked, non-regular, incorrectly sized or overly permissive key files.
- [x] Label new records with `fingerprint_scheme: hmac-sha256-v1`; continue reading legacy schema-v1 records so existing audit history is not discarded. Legacy unkeyed fingerprints remain until normal retention removes them.
- [x] Harden audit reads against symlinks, non-regular files, oversized files and permissive file modes; validate every record's exact field set, types, operation, status and fingerprint format.
- [x] Serialize in-process fingerprint-key creation with audit append and reject malformed non-string operation/status inputs without leaking TypeError.
- [x] Add regression coverage for keyed fingerprint stability, key permissions, legacy-compatible schema reading, malformed records, unsafe file types, symlinks and invalid input types.
- [ ] Execute `tests/test_moderation_audit.py` and the broader moderation/action regression batch locally. Tests are committed but not executed in this remote session.
- [ ] Validate key and audit persistence across container recreation using the configured persistent data volume. Back up the audit file and its adjacent `.key` file together; losing the key prevents correlating fingerprints across old/new records.
- [ ] Browser and controlled moderator-account acceptance remain outstanding. No live moderation request has been made. No GitHub Actions.


#### Legacy audit compatibility regression

- [x] Add an explicit fixture proving pre-HMAC schema-v1 records remain readable without requiring or creating a new fingerprint key during read-only access.
- [ ] Execute the expanded audit test module locally; test execution remains outstanding.


### Native Actions — execution outcome and history-failure consistency — December 23, 2026

- [x] Make action-history persistence best-effort at the execution-engine boundary: a disk/serialization failure is logged but cannot turn an already-completed side effect into an apparent execution failure or mask the actual disabled-action result.
- [x] Preserve the native execution result status in queue job state instead of reporting every non-throwing runner return as `completed`. Queue snapshots now distinguish `failed`, `cancelled`, `timed_out`, `unsupported` and `not_enabled` outcomes from successful completion.
- [x] Keep unexpected runner exceptions as generic failed jobs and avoid exposing exception details in queue snapshots.
- [x] Add regression coverage for history write failures and propagation of native execution outcomes into queue snapshots.
- [ ] Execute `tests/test_action_execution.py`, `tests/test_action_queue.py`, `tests/test_action_service.py` and the broader Actions regression batch locally. These tests are committed but not executed in this remote session.
- [ ] Verify dashboard rendering for every expanded queue status and inspect whether the UI offers a safe refresh path after a failure. Browser-level verification remains outstanding.
- [ ] History persistence still needs an operator-visible health signal; best-effort behavior prevents duplicate-side-effect ambiguity but must not hide a degraded history store from diagnostics. No GitHub Actions.


### Native Actions — operator-visible runtime health diagnostics — December 23, 2026

- [x] Track execution-history write attempts, failures, last successful write, last failed write and a bounded exception category without exposing filesystem paths, exception messages or action arguments.
- [x] Distinguish history persistence states: `not_configured`, `not_checked`, `healthy` and `degraded`; a successful later write clears the active degraded state while retaining cumulative failure counters and timestamps.
- [x] Add a service health snapshot combining scheduler lifecycle, queue count, pending/running/paused workload, retained job outcome counts and history persistence health.
- [x] Expose the snapshot through authenticated `GET /api/v1/actions/health`; an absent runtime reports unavailable rather than fabricating a healthy state.
- [x] Add a Runtime Health panel to Actions → Queues, including scheduler, workload, history status, write counters and last success/failure details.
- [x] Add regression coverage for history degradation/recovery, unchecked/unconfigured states, service health aggregation and dashboard/API contracts.
- [ ] Execute `tests/test_action_execution.py`, `tests/test_action_service.py`, `tests/test_webapp.py` and the queue/runtime regression batch locally. Tests are committed but not executed in this remote session.
- [ ] Browser-check the health panel with an intentionally unavailable history path and after recovery; confirm status refresh and mobile layout.
- [ ] Add persistent-store read/permission/space preflight diagnostics without making health probes mutate history or perform provider side effects. No GitHub Actions.


### Native Actions — persistent history-store preflight diagnostics — December 23, 2026

- [x] Add a read-only history storage preflight that checks parent/file safety, regular-file status, file size, restrictive permissions, JSON/schema readability, write access and available disk space.
- [x] Report bounded categories only; never expose storage paths, raw OS errors, history content or credentials.
- [x] Keep the probe non-mutating: it does not create directories/files, write test data, clear history or contact providers.
- [x] Include persistent-store health in the authenticated Actions health snapshot while retaining the execution-time write/recovery counters.
- [x] Add regression coverage for uninitialized, healthy, corrupt and symlinked stores, including the no-path-leak boundary.
- [ ] Execute focused Python tests and browser-check health rendering; tests remain committed but unexecuted in this remote session.
- [ ] Confirm disk-space and permission diagnostics on the deployment's actual persistent volume. A read-only preflight is advisory; only a real atomic write can prove end-to-end write success. No GitHub Actions.


### Native Actions — queue degradation and stalled-work diagnostics — December 23, 2026

- [x] Extend runtime health with oldest pending/running ages, threshold counts, worker availability, retained job records and retention capacity.
- [x] Flag bounded degradation reasons for pending jobs older than 120 seconds, running jobs older than 300 seconds, missing workers and metadata nearing retention capacity.
- [x] Surface queue diagnostics in Actions → Queues Runtime Health without exposing runner callables, exception details or execution arguments.
- [x] Correct retention pruning so timed-out, unsupported and disabled terminal outcomes can also be evicted.
- [x] Add scheduler, service-health and dashboard contract regression coverage.
- [ ] Execute focused Python tests and browser-check stalled/healthy states; tests remain committed but unexecuted in this remote session.
- [ ] Validate alert thresholds against real workloads; diagnostics do not automatically cancel or retry jobs. No GitHub Actions.


### Native Actions — live execution sub-action inspection — December 23, 2026

- [x] Publish bounded step-start and step-finish progress events from the native execution engine.
- [x] Carry progress through the queue's synchronized job record and expose it in queue snapshots only for active work.
- [x] Connect service execution contexts to scheduler progress updates, including nested execution contexts that inherit the observer.
- [x] Show the current sub-action name/type and state in Actions → Pending.
- [x] Keep progress payloads restricted to step ID, type, display name and state; never expose configuration, arguments, variables, provider data or executor details.
- [x] Add engine, scheduler, service integration and dashboard contract regression tests.
- [ ] Execute focused Python tests and browser-check progress while nested and concurrent actions run. Tests remain committed but unexecuted in this remote session.
- [x] Follow-up: add elapsed-time display, nested depth and visible-panel polling below.

### Native Actions — live nested execution timing and refresh — December 23, 2026

- [x] Include current action identity and bounded nested execution depth in live progress, without exposing arguments or configuration.
- [x] Calculate total action elapsed time and current sub-action elapsed time from monotonic timestamps in the scheduler snapshot.
- [x] Track progress update age for diagnosing stale progress reports.
- [x] Refresh Actions → Pending every two seconds only while that panel is visible; stop polling when hidden.
- [x] Display current sub-action timing, total action timing and nested depth.
- [x] Add regression coverage for nested progress identity, elapsed-time fields, invalid progress rejection and visible-panel polling lifecycle.
- [ ] Execute focused Python tests and browser-check nested/concurrent progress and polling lifecycle. Tests remain committed but unexecuted in this remote session. No GitHub Actions.

### Native Actions — trigger organization controls — December 23, 2026

- [x] Add per-trigger move-up/move-down controls to reorder multiple triggers within an action.
- [x] Add trigger duplication with a fresh stable ID and a deep copy of its configuration; require review before saving.
- [x] Preserve existing explicit Apply filters and Remove trigger controls.
- [x] Add dashboard regression coverage for trigger reorder, duplicate ID generation and removal.
- [ ] Browser-check trigger reorder/duplicate/edit/save/reload behavior and run focused webapp tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — recursive sub-action duplication — December 23, 2026

- [x] Add a Duplicate control to each native sub-action editor card.
- [x] Deep-copy the selected sub-action configuration without sharing mutable nested objects.
- [x] Regenerate the IDs of the duplicated step and every nested child, preserving group structure and execution order.
- [x] Insert the duplicate immediately after its source within the same parent sequence.
- [x] Add dashboard regression coverage for recursive ID regeneration and insertion.
- [ ] Browser-check duplicate/edit/save/reload behavior for nested groups and run focused webapp tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — sub-action drag-and-drop ordering — December 23, 2026

- [x] Add a dedicated draggable handle to each sub-action card without making form controls draggable.
- [x] Reorder steps through native drag-and-drop within the same parent sequence, including nested groups.
- [x] Stop nested drop events from bubbling into parent groups; never move a step across parent sequences.
- [x] Preserve move-up/move-down controls as the keyboard-accessible alternative.
- [x] Mark the action draft dirty and rerender after a successful reorder; persistence remains through the existing revision-checked save flow.
- [x] Add dashboard regression checks for drag handles, bounded same-sequence reorder and nested event isolation.
- [ ] Browser-check pointer and keyboard ordering across root and nested groups and run focused webapp tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sub-action set storage and API — December 23, 2026

- [x] Add a separate versioned store for reusable sub-action templates, independent of action definitions.
- [x] Validate every stored step using the native sub-action schema, including nested groups, bounds and unique IDs.
- [x] Add atomic restrictive-permission persistence and optimistic revision checks for create/update/delete.
- [x] Expose authenticated read/save/delete endpoints with conflict handling and hashed-ID audit events.
- [x] Package the store in the application image and add validation, persistence and API contract tests.
- [ ] Add editor controls to save selected workflows as reusable sets, browse/import sets into an action with fresh recursive IDs, and browser-check round-trip behavior. Focused Python tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sub-action set editor workflow — December 23, 2026

- [x] Add an Actions editor picker that loads persisted reusable sub-action sets.
- [x] Save the selected action's complete ordered sub-action workflow as a named reusable template.
- [x] Insert a selected template into the current action as a deep copy, recursively regenerating every nested sub-action ID.
- [x] Keep inserted steps as an unsaved action draft until the operator explicitly saves the action.
- [x] Delete reusable templates with confirmation; existing action definitions containing previously copied steps remain unchanged.
- [x] Add dashboard regression checks for save/list/insert/delete controls and recursive ID regeneration.
- [ ] Browser-check save, refresh, insert, nested-group ID uniqueness and delete; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sets from selected sub-actions — December 23, 2026

- [x] Add per-step selection controls in the Sub-Actions editor.
- [x] Save only selected sub-actions as a reusable set, rather than requiring the full workflow.
- [x] Preserve nested group structure when selected descendants are saved, retaining group containers needed to represent their hierarchy.
- [x] When a group itself is selected, include its full nested contents.
- [x] Clear selected-step state when switching or creating actions to prevent cross-action selection leakage.
- [x] Add regression coverage for selected-step extraction, nested group preservation and selection isolation.
- [ ] Browser-check partial nested selections, selected parent groups and set insertion; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sub-action set editing — December 23, 2026

- [x] Add an editor for the selected reusable template's name and description.
- [x] Update an existing template in place, preserving its stable ID and using the existing optimistic revision check.
- [x] Replace template contents from an action workflow or only the selected steps, preserving nested groups and their current configuration.
- [x] Keep template editing separate from saved action definitions; editing a reusable set never silently mutates actions that previously copied it.
- [x] Disable template editing controls until a valid template is selected and add dashboard regression coverage.
- [ ] Browser-check rename, selected-step replacement, full-workflow replacement and stale-revision conflict behavior; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sub-action set portability — December 23, 2026

- [x] Add a versioned JSON export package containing validated reusable templates only.
- [x] Add all-or-nothing package validation and import with explicit keep-existing or replace-on-ID-conflict policy.
- [x] Preserve stable template and nested step IDs across export/import; insertion into actions continues to regenerate step IDs.
- [x] Use revision checks and bounded import size/count; audit aggregate import counts without recording template contents.
- [x] Add dashboard export/download and JSON import controls with explicit confirmation; importing never mutates existing action definitions.
- [x] Add store and API/dashboard regression coverage for round-trip, conflict policies, invalid packages and stale revisions.
- [ ] Browser-check download/upload and run focused Python tests, including maximum package and stale revision cases. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — reusable sub-action set library organization — December 23, 2026

- [x] Add optional backward-compatible category and tag metadata to reusable templates and portable packages.
- [x] Validate and normalize category and tag labels with bounded lengths and counts.
- [x] Add library search across template name, description, category and tags.
- [x] Add a category filter and display tags in template picker entries.
- [x] Allow category and tag editing alongside existing template metadata without changing template identity.
- [x] Add validation and dashboard regression coverage; existing packages without metadata normalize to General with no tags.
- [ ] Browser-check search/filter combinations and edit/import/export round trips; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — favorite and recently used sub-actions — December 23, 2026

- [x] Add per-step controls to favorite/unfavorite a sub-action type.
- [x] Persist favorites and recent type history in browser-local storage, independent of action definitions and server state.
- [x] Add quick-add buttons for favorite and recently used types, including insertion into the currently targeted nested group.
- [x] Bound favorites to 20 types and recent history to the latest 5 types; ignore stale type IDs no longer present in the editor catalogue.
- [x] Add static dashboard regression coverage; no action definition is changed until the operator explicitly saves.
- [ ] Browser-check favorite toggling, storage persistence, quick-add and nested-group insertion; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — contextual sub-action help — December 23, 2026

- [x] Add selector-level help for each implemented native sub-action type.
- [x] Document purpose, configuration and runtime requirements for chat, moderation, flow, variable, logging, nested action and group steps.
- [x] Add expandable per-step help inside the workflow editor so existing steps remain self-documenting.
- [x] Explain verified event identity, provider capabilities, authorization and safety gates where relevant.
- [x] Keep documentation-only catalogue entries explicitly separate from executable native sub-actions.
- [x] Add static regression coverage for all documented native types and help surfaces.
- [ ] Browser-check help rendering, selector changes and nested step cards; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — editor undo and redo — December 23, 2026

- [x] Add per-selected-action draft undo and redo controls.
- [x] Capture complete action snapshots so metadata, triggers, sub-actions, nested groups and configuration changes can be restored together.
- [x] Bound undo and redo history to 100 snapshots per selected draft.
- [x] Clear redo history when a new edit is made.
- [x] Reset history when switching actions, loading definitions, creating a new draft, saving or deleting.
- [x] Keep undo/redo draft-only: restored definitions remain unsaved and manual execution stays disabled until saved.
- [x] Add regression coverage for UI controls, bounded snapshots, restore flow and lifecycle resets.
- [ ] Browser-check mixed edits, nested group changes, undo/redo branching and save/reset behavior; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — trigger and sub-action clipboard — December 23, 2026

- [x] Add copy and cut controls to individual trigger rows and sub-action cards.
- [x] Add paste-after controls to rows and paste-to-end controls for each top-level workflow list.
- [x] Keep clipboard contents in editor memory and distinguish reusable copy from one-time cut.
- [x] Deep-copy trigger filters and sub-action configuration; preserve nested group structure.
- [x] Regenerate trigger IDs on paste and recursively regenerate every sub-action ID, including nested descendants.
- [x] Keep clipboard operations draft-only and require explicit Save action to persist.
- [x] Add regression coverage for trigger/sub-action copy, cut, paste and nested ID regeneration.
- [ ] Browser-check cross-action clipboard use, cut consumption, paste-after ordering, nested group IDs and undo/redo integration; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — multi-selection and bulk organization — December 23, 2026

- [x] Add independent multi-selection for triggers and sub-actions.
- [x] Add select-all and clear-selection controls for each collection.
- [x] Add bulk delete with confirmation and draft-only persistence.
- [x] Add stable bulk move-up and move-down operations that preserve relative order and move selected items within their own sibling sequence.
- [x] Apply sub-action bulk operations recursively within each nested group; selections are scoped to the current action and cleared when switching actions.
- [x] Keep bulk changes compatible with draft undo/redo and explicit save.
- [x] Add regression coverage for controls, recursive selection, ordering and delete operations.
- [ ] Browser-check mixed selections, nested-group movement, confirmation, undo/redo and save behavior; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — bulk enable, disable and duplicate — December 23, 2026

- [x] Add bulk enable and disable controls for selected triggers and sub-actions.
- [x] Apply enabled-state changes recursively to selected nested sub-actions.
- [x] Add confirmed bulk duplication for selected triggers and sub-actions.
- [x] Insert duplicates adjacent to their originals while preserving relative order.
- [x] Regenerate unique IDs for duplicated triggers and recursively for every nested sub-action.
- [x] Keep operations draft-only and compatible with existing undo/redo and explicit save.
- [x] Add regression coverage for controls, recursive enablement, duplicate placement and ID regeneration.
- [ ] Browser-check nested selection combinations, duplicate ordering, enabled-state persistence, undo/redo and save; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.

### Native Actions — action-group organization and bulk management — December 23, 2026

- [x] Add a live group filter alongside the existing action search.
- [x] Add collapsible action-group headings with visible action counts; collapse state remains browser-local.
- [x] Add action multi-selection and select-visible / clear-selection controls.
- [x] Add bulk enable and disable for selected actions.
- [x] Add bulk move-to-group with bounded group-name validation.
- [x] Add group rename that updates every action in the selected group without changing action IDs or workflows.
- [x] Keep group edits in the existing unsaved draft and explicit-save workflow.
- [x] Add regression coverage for group filtering, collapse, selection and bulk group operations.
- [ ] Browser-check group filtering/collapse, mixed selections, rename/move, undo/redo and save; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
 
### Native Actions — drag-and-drop between action groups — December 23, 2026

- [x] Add dedicated drag handles to action rows without making selection checkboxes or action buttons draggable.
- [x] Make group headings explicit drop targets with drag-over feedback.
- [x] Drag one action, or drag the current multi-selection together when the grabbed action is selected.
- [x] Validate and bound the internal drag payload; preserve action IDs, definitions and relative order.
- [x] Keep group moves in the unsaved draft and retain the moved selection.
- [x] Add regression coverage for drag payload, row handles, group drop targets and multi-selection behavior.
- [ ] Browser-check single and multi-action drops, collapsed destination groups, filtering, undo/redo and save; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
 
### Native Actions — custom group ordering, duplication and safe deletion — December 23, 2026

- [x] Add per-group move-up/move-down controls and preserve custom group order in browser-local storage.
- [x] Duplicate the currently filtered group into a uniquely named group with fresh action, trigger and recursive sub-action IDs.
- [x] Preserve source definitions and configurations when duplicating; cloned actions remain drafts until explicitly saved.
- [x] Delete a group only by explicitly reassigning every action to another existing group first.
- [x] Reject invalid reassignment targets and prevent deletion of the last remaining group.
- [x] Keep group deletion non-destructive: no action definition is deleted by the group operation.
- [x] Add regression coverage for ordering, fresh IDs, and safe reassignment.
- [ ] Browser-check group ordering persistence, duplicate nested workflows, reassignment, filtering, and save; run focused Python tests. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
- [x] Add an explicit save-all operation so group-wide rename, reassignment and duplicated definitions can be persisted across the full action collection with sequential revision checks.
- [x] Preserve remaining drafts and report partial progress if a later definition save fails.
 
### Native Actions — action-group import and export — December 23, 2026

- [x] Add a versioned JSON package format for one action group.
- [x] Export a selected group through an authenticated read endpoint.
- [x] Validate package shape, schema version, action definitions, group membership and duplicate IDs before import.
- [x] Support explicit skip-existing-ID and replace-existing-ID conflict policies.
- [x] Support importing into a bounded target group name without modifying the source package.
- [x] Apply imports atomically with optimistic revision checks and the global action-count limit.
- [x] Add authenticated import/export APIs and aggregate-only audit records.
- [x] Add dashboard file import/export, a 2 MiB upload limit, explicit target-group selection and conflict confirmation.
- [x] Preserve unsaved drafts by refusing imports while the editor has dirty changes.
- [x] Add regression coverage for round trips, conflicts, schema rejection, revision conflicts and UI/API wiring.
- [ ] Run focused Python tests and browser-check export, import, conflict policies, target-group retargeting and stale-revision handling. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
 
### Native Actions — action-group import preview and validation report — December 23, 2026

- [x] Add a read-only preview operation that runs the same action-definition validators as import.
- [x] Report source and destination groups, revision, conflict policy, and add/replace/skip counts.
- [x] Show per-action name, stable ID, enabled state, trigger count, top-level sub-action count and planned outcome.
- [x] Reject invalid schema, duplicate IDs, mixed group membership, unsupported definitions and capacity overflow before any write.
- [x] Keep preview read-only and bind final import to the exact revision observed during preview.
- [x] Require a deliberate Apply import click after the operator has reviewed the rendered report; Cancel leaves storage unchanged.
- [x] Add focused storage and dashboard/API regression tests.
- [x] Reject boolean schema versions and non-string conflict policies; return bounded generic validation errors rather than echoing submitted data.
- [ ] Run focused Python tests and browser-check preview rendering, cancel, apply and stale-revision behavior. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
 
### Native Actions — package integrity and import recovery — December 23, 2026

- [x] Add canonical SHA-256 integrity checks to newly exported action-group packages.
- [x] Verify package checksums during both preview and import; reject modified or malformed integrity metadata.
- [x] Continue accepting legacy schema-v1 packages without checksums and label them as unverified rather than treating them as authenticated.
- [x] Explain that checksums detect accidental modification, not publisher identity or malicious replacement.
- [x] Add authenticated full-store backup export with a revision and integrity checksum.
- [x] Automatically download a matching pre-import backup before applying a group import; abort if backup revision does not match the reviewed preview.
- [x] Add integrity-checked, revision-guarded full-store restore with strict action validation, duplicate-ID rejection and atomic replacement.
- [x] Add dashboard recovery controls with explicit confirmation and a 5 MiB file limit.
- [x] Raise request-body limits only for package preview/import and restore routes, retaining bounded limits and the existing 64 KiB default elsewhere.
- [x] Cap full-store backup export and restore payloads at 40 MiB; reject oversized snapshots before generating or applying recovery files.
- [x] Add regression coverage for checksum tampering, legacy compatibility, backup generation, restore integrity, stale revisions and UI/API wiring.
- [ ] Run focused Python tests and browser-check package checksum failures, backup download, restore confirmation and stale-revision handling. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
 
### Native Actions — full backup restore preview — December 23, 2026

- [x] Reuse one strict backup validator for preview and restore, including canonical checksum, size, action schema and duplicate-ID checks.
- [x] Add an authenticated read-only preview endpoint bound to the current action-store revision.
- [x] Report backup revision, action count, enabled/disabled totals and per-group counts without returning action configuration.
- [x] Require review of the validated report and a separate explicit restore confirmation.
- [x] Bind restore to the exact current revision observed during preview; stale state requires a fresh preview.
- [x] Add Cancel behavior that discards the pending backup without mutating definitions.
- [x] Add storage tests for checksum failures, stale revisions and no-mutation preview behavior, plus dashboard/API workflow checks.
- [ ] Run focused Python tests and browser-check valid/invalid backups, preview/cancel, restore confirmation and stale-revision handling. Tests remain committed but unexecuted in this remote session. No GitHub Actions.

### Native Actions — synthetic trigger match tester — December 23, 2026

- [x] Add an authenticated trigger-test endpoint that validates a bounded normalized synthetic event and resolves the selected saved action/trigger.
- [x] Reuse the production trigger matcher for exact filter behavior, including chat, follow, subscription, raid, reward and lifecycle trigger types.
- [x] Keep the operation preview-only: no delivery ID, deduplication mutation, queue submission, execution, or provider side effect.
- [x] Add a per-trigger editor control that lets the operator supply synthetic event data and displays match/no-match feedback.
- [x] Explicitly explain that the test never queues or executes the action.
- [x] Add regression coverage for matcher behavior and ensure the API route cannot invoke execution.
- [ ] Run focused router/webapp tests and browser-check event fixtures, invalid JSON, matching/non-matching results and disabled-trigger behavior. Tests remain committed but unexecuted in this remote session. No GitHub Actions.

### Native Actions — searchable categorized trigger catalogue — December 23, 2026

- [x] Add a machine-readable trigger catalogue with stable type IDs, display names, categories, descriptions and typed field metadata.
- [x] Mark runtime support explicitly, including the offline lifecycle safety gate and configuration-only timer/manual entries.
- [x] Expose the catalogue through the authenticated dashboard API and package it in the application image.
- [x] Add trigger search and category filtering to the Actions editor.
- [x] Preserve the selected trigger type while filtering; show status/description and prevent adding configuration-only trigger types as if they were executable.
- [x] Add focused catalogue metadata, detached-schema and API/UI regression tests.
- [ ] Run focused Python tests and browser-check filtering, category changes, status labels and existing saved trigger editing. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
- [ ] Full parity remains open: timer scheduling, manual trigger dispatch, full provider event catalogue and comprehensive Streamer.bot trigger behavior.

### Native Actions — guarded manual trigger invocation — December 23, 2026

- [x] Add an authenticated manual-trigger invocation endpoint accepting only a saved action ID and trigger ID.
- [x] Resolve both IDs from the persisted action snapshot; require the trigger to be enabled and exactly type `manual`, and require the action to be enabled.
- [x] Invoke through the runtime-owned native action service and its existing live-session, global execution, Offline-mode and emergency-stop interlocks.
- [x] Pass explicit `event_type=manual` and `matched_trigger_types=[manual]` provenance; do not synthesize provider identity, actor IDs, delivery IDs or chat-command provenance.
- [x] Add an editor control only for manual triggers; block invocation while the editor has unsaved drafts and require operator confirmation.
- [x] Promote the manual trigger catalogue entry from configuration-only to supported now that the guarded invocation path exists; timer.interval remains configuration-only.
- [x] Return the queued job ID and audit only a hashed action identifier.
- [x] Add regression coverage for endpoint validation, saved-trigger checks, provenance and UI gating.
- [ ] Run focused Python tests and browser-check enabled/disabled manual triggers, unsaved drafts, queue status and runtime safety denial. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
- [ ] Native timer scheduling remains unimplemented; manual trigger invocation does not make timer.interval executable.

### Native Actions — bounded timer trigger scheduler — December 23, 2026

- [x] Add strict server-side interval validation: integer seconds from 5 through 86,400; booleans and coercible strings are rejected.
- [x] Add one bounded daemon scheduler thread owned by the native action service; no per-trigger threads or external scheduler dependency.
- [x] Start the timer loop with the runtime and stop/join it during runtime shutdown and restart.
- [x] Scan only saved, enabled actions and enabled timer triggers; remove stale trigger deadlines when definitions are deleted or disabled.
- [x] Delay the first invocation by one complete interval, submit at most one job per due interval, and skip missed ticks rather than replaying a burst.
- [x] Recheck runtime safety before queue submission and preserve the existing worker-time safety recheck and action queue limits.
- [x] Supply explicit timer provenance without fabricated provider, actor or delivery identifiers.
- [x] Promote the timer catalogue entry to supported and package the scheduler in the application image.
- [x] Add focused tests for interval bounds, first-tick delay, no catch-up bursts, disabled definitions, safety denial and scheduler shutdown.
- [ ] Execute focused Python tests and browser-check timer configuration, saved edits, runtime start/stop and queue/history visibility. Tests are committed but have not been executed in this remote session. No GitHub Actions.
- [ ] Add operator-visible timer health/next-fire diagnostics and evaluate per-trigger jitter and overlap policy before release.

### Native Actions — timer health and next-fire visibility — December 23, 2026

- [x] Expose scheduler lifecycle, tracked timer count, polling cadence and bounded error category in the existing authenticated runtime health response.
- [x] Report up to 200 timer next-fire estimates using monotonic time; explicitly indicate when the list is truncated.
- [x] Display timer scheduler state, tracked triggers and next-fire estimates in Actions → Queues → Runtime health.
- [x] Synchronize timer deadline mutation and health snapshots so diagnostics cannot iterate a concurrently-mutated deadline map.
- [x] Add focused scheduler and dashboard contract regression tests.
- [ ] Execute focused Python tests and browser-check live countdown refresh, stopped runtime, large timer inventories and queue submission. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
- [ ] Evaluate per-trigger jitter and overlap policy before release; current policy skips missed ticks and delegates overlap/concurrency to the configured native action queue.

### Native Actions — timer overlap prevention — December 23, 2026

- [x] Add a synchronized queue query for whether an action already has a pending or running job, across all queues.
- [x] Before a timer tick is submitted, skip it when that action is already pending/running, including actions configured for concurrent execution; timer triggers do not accumulate backlog.
- [x] Advance the next deadline after an overlap skip, so missed ticks are not replayed later.
- [x] Keep queue submission and worker-time safety checks intact; a failed active-job lookup fails closed and retries after a short bounded delay.
- [x] Count skipped overlaps and expose the count in runtime health and the Actions dashboard.
- [x] Add regression coverage for active/inactive action checks, overlap skip, deadline advancement and dashboard diagnostics.
- [ ] Execute focused queue, timer scheduler and webapp tests; browser-check long-running actions, multiple timers on one action and queue transitions. Tests are committed but not executed in this remote session. No GitHub Actions.
- [ ] Review jitter and cross-process scheduling semantics before release; current scheduler is intentionally single-process and uses monotonic deadlines.

### Native Actions — bounded timer jitter — December 23, 2026

- [x] Add positive-only randomized jitter to initial and subsequent timer deadlines to spread synchronized workloads without firing earlier than the configured interval.
- [x] Bound jitter to the smaller of 10% of the configured interval or 30 seconds.
- [x] Apply jitter after normal ticks and overlap skips; retain no-catch-up semantics and bounded retry behavior on safety or queue errors.
- [x] Expose the selected per-trigger jitter in bounded next-fire diagnostics and the Actions runtime health panel.
- [x] Add deterministic regression coverage for jitter bounds and deadline calculation.
- [ ] Execute focused timer/queue/webapp Python tests and browser-check multiple timers with synchronized intervals. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
- [ ] Review cross-process coordination and persistence semantics before multi-instance deployment; jitter reduces synchronized bursts but is not a distributed lock.

### Native Actions — timer restart and missed-tick policy — December 23, 2026

- [x] Define restart semantics explicitly: timer deadlines are process-local monotonic values and are never persisted to disk.
- [x] On every scheduler start/restart, clear all previous deadlines; each enabled timer waits a fresh full configured interval plus bounded positive jitter before its first invocation.
- [x] Do not replay ticks missed during downtime, shutdown, safety denial, queue pressure or process suspension; normal scheduling resumes from a new future deadline.
- [x] Preserve overlap protection and the worker-time safety recheck; a timer action is never run merely because the application restarted.
- [x] Expose restart policy, missed-tick policy and deadline-persistence status in authenticated runtime health and the dashboard.
- [x] Add regression coverage proving stale deadlines are discarded and the first post-restart tick is not immediate.
- [ ] Execute focused timer, queue and webapp tests; browser-check stop/start, process restart, long downtime and queue recovery. Tests are committed but unexecuted in this remote session. No GitHub Actions.
- [ ] Revisit durable scheduling only if a future requirement explicitly needs wall-clock schedules; any such design must use persisted UTC timestamps, schema/versioning and an explicit missed-run policy rather than persisting monotonic deadlines.

### Native Actions — timer and queue lifecycle race hardening — December 23, 2026

- [x] Separate timer iteration serialization from the scheduler state lock; definition snapshots, safety callbacks, active-job checks and queue submission no longer run while holding the state lock.
- [x] Make timer shutdown signal immediately without waiting to acquire a lock held by user/runtime callbacks; the worker exits at the next safe boundary.
- [x] Pass a stop-aware, generation-bound safety callback to queued timer work so a job from an earlier scheduler generation cannot become authorized after a later restart.
- [x] Reject a timer restart while its previous worker is still stopping; clear both deadline and jitter state on a valid new start.
- [x] Serialize NativeActionService start/shutdown transitions with a dedicated lifecycle lock while keeping timer join outside the queue lock, preventing start-after-shutdown races and lock inversion.
- [x] Add regression coverage for callback lock isolation, stale queued timer authorization after restart, and concurrent service start/shutdown ordering.
- [ ] Execute focused timer scheduler, queue and action service tests; run threaded stress tests and browser/runtime stop-start checks. Tests are committed but not executed in this remote session. No GitHub Actions.
- [ ] Validate non-cooperative callbacks and worker shutdown timeouts in a local runtime; a timed-out timer worker remains fenced from side effects by its generation-bound safety callback.

### Native Actions — queue shutdown and non-cooperative worker diagnostics — December 23, 2026

- [x] Add a synchronized queue lifecycle snapshot for stop/drain state, live worker count, pending/running counts and incomplete shutdown.
- [x] Record whether a bounded shutdown wait timed out, without falsely marking a still-running non-cooperative worker as stopped.
- [x] Preserve running job status as running until its worker actually exits; pending jobs are cancelled immediately when cancel-pending shutdown is requested.
- [x] Make repeated service shutdown calls retry worker joins after an earlier timeout instead of returning early.
- [x] Report service lifecycle as stopping until all worker threads exit; expose incomplete/timeout/drain diagnostics to runtime health.
- [x] Display shutdown state and previous timeout in the Actions runtime health panel.
- [x] Add regression coverage for non-cooperative workers, pending cancellation, bounded timeout, eventual worker exit and repeated shutdown joins.
- [ ] Execute focused queue/service/webapp tests and local threaded stress tests; verify process shutdown behavior under a genuinely non-cooperative executor. Tests are committed but unexecuted in this remote session. No GitHub Actions.

### Native Actions — fair queue and per-action scheduling — December 23, 2026

- [x] Add round-robin queue selection so dictionary insertion order cannot let a continuously busy queue monopolize global workers.
- [x] Add per-queue action rotation: when multiple actions have eligible pending jobs, prefer an action other than the one most recently dispatched from that queue.
- [x] Preserve FIFO order within each action while allowing other eligible actions to make progress.
- [x] Keep serial-action exclusion intact; pending work for an already-running serial action does not block eligible work from other actions.
- [x] Add regression coverage for repeated submissions from one concurrent action and a busy default queue competing with a later-created queue.
- [ ] Execute focused queue/service tests and sustained-load stress tests locally. Fairness applies to dispatch of eligible pending work; already-running, non-cooperative actions cannot be preempted and may still occupy all worker capacity. No GitHub Actions.

### Native Actions — failure, cancellation and noisy-action isolation — December 23, 2026

- [x] Bound each action to at most one quarter of its queue capacity (minimum one slot), counting pending and running jobs together; reject or bounded-wait when that action's share is full.
- [x] Bound concurrently running jobs for a single action to at most half of its queue worker allocation (rounded up, minimum two when the queue has at least two workers, capped at the queue worker count); a single-worker queue remains serial by capacity.
- [x] Preserve existing serial-action exclusion and per-action FIFO/fair rotation while enforcing the concurrent-action worker share.
- [x] Confirm worker cleanup always releases queue running slots and serial-action locks after success, execution failure, timeout status, exception or cooperative cancellation.
- [x] Confirm pending cancellation removes the job and wakes capacity waiters; running cancellation remains cooperative and releases capacity only when the runner exits.
- [x] Add regression coverage for failed/timed-out/cancelled jobs followed by healthy work, running cancellation handoff, queue-share rejection and worker-share fairness.
- [ ] Execute focused queue/service tests and stress tests locally, including blocking submitters and repeated failure bursts. A non-cooperative runner cannot be forcibly preempted; it continues to occupy its worker until it returns, but its action's admission share remains bounded. No GitHub Actions.

### Native Actions — configurable per-action queue shares — December 23, 2026

- [x] Make per-action pending-plus-running queue admission share configurable per named queue (integer percentage, 1–100; default 25%).
- [x] Make per-action concurrent worker share configurable per named queue (integer percentage, 1–100; default 50%; at least two workers when a queue has two or more workers, capped by queue worker count).
- [x] Validate configuration strictly, reject booleans and out-of-range values, and prevent reconfiguration while that queue has pending or running work.
- [x] Expose active share policy in queue snapshots for operator diagnostics.
- [x] Add regression coverage for configured admission limits, invalid percentages and active-queue reconfiguration.
- [ ] Add authenticated dashboard controls and persisted per-queue policy settings; current configuration is supplied through the trusted scheduler configure interface and resets to defaults when recreated.
- [ ] Execute focused queue/service tests and stress tests locally. No GitHub Actions.


### Native Actions — dashboard queue policy controls — December 23, 2026

- [x] Add an authenticated, origin-checked API to configure per-action slot and worker shares for an existing named queue.
- [x] Preserve each queue's capacity and worker count while changing only its share percentages.
- [x] Reject malformed payloads, booleans, invalid percentages, unknown queues and changes while jobs are active.
- [x] Add per-queue dashboard controls with current policy visibility and immediate refresh after a successful update.
- [ ] Persist queue policies across runtime recreation and application restarts; current controls update the live scheduler only.
- [ ] Execute focused API, queue and browser tests, then verify policy behavior under concurrent load. Tests are committed but unexecuted in this remote session. No GitHub Actions.


### Native Actions — persistent queue scheduling policies — December 23, 2026

- [x] Add a versioned, bounded queue-policy document with strict queue IDs, capacity/worker bounds and percentage validation.
- [x] Persist policy updates atomically with restrictive file permissions.
- [x] Reject symbolic links, permissive file modes, malformed schemas and invalid numeric values on load.
- [x] Restore saved queue capacity, worker count and per-action shares before the runtime is returned.
- [x] Package the policy store in the application image.
- [x] Add storage round-trip, validation and unsafe-file regression tests.
- [ ] Execute focused storage, queue and web API tests and verify restart recovery in a running deployment.
- [ ] Add operator-visible recovery diagnostics for rejected policy files. No GitHub Actions.


### Native Actions — queue policy recovery diagnostics — December 23, 2026

- [x] Distinguish missing policy file, successfully restored policies and recovery errors.
- [x] Classify permission, invalid JSON, unsafe/invalid document and storage failures without exposing paths or raw OS details.
- [x] Expose authenticated read-only recovery status endpoint.
- [x] Display recovery status and safe category in Actions → Queues.
- [x] Add regression coverage for endpoint and dashboard diagnostics.
- [ ] Execute focused web/API and policy-store tests; validate corrupt-file and permission failures in a running deployment. No GitHub Actions.


### Native Actions — confirmed queue policy recovery reset — December 23, 2026

- [x] Add an atomic store operation that replaces an invalid saved policy document with an empty schema-validated default document and restrictive file permissions.
- [x] Expose a dedicated authenticated, origin-checked reset mutation; require an exact confirmation payload and permit it only while recovery status is an error.
- [x] Keep the reset narrowly scoped to the queue-policy document; do not alter action definitions, queue history or other runtime data.
- [x] Show an explicit destructive-change confirmation in Actions → Queues and explain that runtime restart is required before defaults are guaranteed active.
- [x] Record a coarse audit event and expose a persistent reset-pending-restart state.
- [x] Add regression coverage for atomic store reset, required confirmation, recovery-state gate and dashboard control.
- [ ] Execute focused store/webapp tests and validate reset against malformed, symlink and permission-restricted files in a running deployment. No GitHub Actions.


### Native Actions — queue policy persistence/live scheduler consistency — December 23, 2026

- [x] If durable policy persistence fails after a live scheduler update, attempt to restore the previous capacity, worker count and per-action shares before returning failure.
- [x] If live rollback also fails (for example, because concurrent work made reconfiguration unsafe), expose a recovery error category and explicit operator-attention response instead of silently reporting a normal save failure.
- [x] Ensure atomic policy writes have no fallible permission adjustment after the atomic replace; restrictive permissions are applied to the temporary file before publication.
- [x] Add regression coverage for failed atomic replace preserving the previous document and for API rollback/recovery handling.
- [ ] Execute focused queue-policy store and webapp tests; exercise concurrent queue activity during persistence failure and verify recovery status in a running deployment. No GitHub Actions.
