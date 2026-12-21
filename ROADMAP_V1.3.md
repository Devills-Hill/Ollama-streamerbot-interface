# LocalCast AI — V1.3 Event Identity and Complete Event Coverage Roadmap

**Status:** Planning baseline — implementation has not started under this roadmap. Existing V1.2 identity mappings are partial and must be re-audited.  
**Target branch:** `develop`  
**Stable baseline:** V1.2.0 on `main`  
**Scope owner:** Streamer.bot WebSocket event ingestion, interpretation, context construction and event-reaction prompting.  
**Release rule:** V1.3 is not complete until every event returned by the connected Streamer.bot instance's `GetEvents` catalogue has an individually reviewed disposition and the identity/data-integrity gates below pass.

> This roadmap replaces the former broad V1.3 product-gap plan. Other candidate work remains in `FUTURE_IDEAS.md`. This V1.3 release is deliberately focused on correctness and exhaustive coverage of Streamer.bot events. No GitHub Actions.

## 1. The data-integrity problem V1.3 must solve

### 1.1 Confirmed failure

A Twitch Watch Streak event identified the viewer `eonert_12` as the person who had achieved a 20-stream streak. The event also carried channel/broadcaster identity `Devills_Hill`. The bot's generated response attributed the streak to `Devills_Hill`, not `eonert_12`.

This was not an incorrect Streamer.bot Action or a manually authored response. The application received the event through its existing Streamer.bot WebSocket event subscription and constructed event context for the model. The incorrect attribution therefore occurred inside the application's event interpretation/context-to-prompt path.

### 1.2 Why this is a serious class of defect

The same generic labels (for example `user`, `name`, `login`, `targetUser`, `broadcaster`, `recipient`, `moderator`) can mean different people depending on the exact event. A broadcaster is often present in the same payload as a viewer, recipient, moderator, raider or other actor. Treating all names as interchangeable can transfer an event's achievement, action, message, moderation status or contribution to the wrong person.

The current `event_context_from_data(data, event_type)` implementation is source-blind. It has a small set of event-specific mappings, followed by generic recursive extraction for events without a special mapping. Generic flattening can expose names without preserving their semantic roles. Event type alone is also insufficient as a global key because different sources can reuse event names such as `Message`, `Connected`, `Donation` or `UserBanned`.

### 1.3 Required invariant

**An identity may only be assigned the role explicitly defined by the schema for the exact `source + event type`.**

- The event subject, actor, target, recipient, broadcaster/channel, moderator, gifter, sender and other participants are separate roles.
- An identity in one role must never be used as a fallback for another role.
- A missing, null, malformed or unusable identity remains **unknown**. It is not replaced with the broadcaster, bot, moderator, first name found in the payload, chat author or another participant.
- The model receives explicit role labels and facts, not an unlabelled bag of names.
- A response must not state an identity-sensitive fact when the event contract cannot establish who it belongs to.
- No event is allowed to bypass subscription, permission, emergency-stop, privacy, cooldown, deduplication or outbound-delivery gates.

## 2. V1.3 outcome and non-goals

### Required outcomes

1. Build a complete, versioned inventory of every event available from the connected Streamer.bot instance.
2. Process every catalogued event **one at a time, sequentially**, with a schema-backed contract and regression coverage before moving to the next event.
3. Replace source-blind identity extraction with source-aware, event-specific semantic roles.
4. Preserve provider IDs, logins and display names as distinct fields; never conflate stable identity with display text.
5. Define explicit handling for missing, null, malformed, conflicting and provider-version-dependent fields.
6. Cover events with no human identity as deliberately as events with actors and targets.
7. Prevent generic recursive extraction from promoting untrusted fields into authoritative identity claims.
8. Ensure event interpretation, response eligibility and public output are independently gated and traceable.
9. Keep an auditable event-by-event completion record, fixture set, tests and verification evidence.

### Explicit non-goals

- Adding YouTube/Kick/other platform chat adapters or platform-specific OAuth flows. Events from sources already exposed by Streamer.bot are in scope for event inventory and safe interpretation; this does not create a new chat-adapter product.
- Enabling every event to generate a public response. Inventory/interpretation coverage does not imply response eligibility.
- Executing Streamer.bot Actions as a workaround for incorrect inbound event attribution.
- Guessing schemas from event names, trigger variable names or synthetic examples.
- Treating documentation examples as proof of the user's installed Streamer.bot version or live payload.
- Enabling new automatic moderation, public messages or other side effects by default.

## 3. Source of truth and complete event inventory

### 3.1 Runtime catalogue is authoritative

At the start of V1.3, request `GetEvents` from the connected Streamer.bot WebSocket instance and persist a sanitized snapshot as the V1.3 event catalogue. The official WebSocket reference describes `GetEvents` as returning all events that can be subscribed to on the connected instance. The catalogue depends on installed Streamer.bot version and enabled integrations; therefore, a static documentation list alone cannot prove the user's instance inventory.

For every catalogue entry, preserve:
- exact source/category string returned by Streamer.bot;
- exact event type spelling and case;
- canonical event key `source.event_type`;
- Streamer.bot version and catalogue capture date;
- whether the event is documented, fixture-backed, live-observed, schema-confirmed, implemented, tested and accepted;
- the documentation/schema URL and sanitized evidence references.

The event manifest must be machine-checkable. A new or changed `GetEvents` result creates an inventory-drift item; it must not be silently ignored.

### 3.2 Documentation catalogue baseline

The current official WebSocket event reference lists the following catalogue groups and counts. These counts are a documentation snapshot, **not** a substitute for the connected instance's `GetEvents` response:

- Application (6)
- Command (2)
- Crowd Control (9)
- Custom (2)
- DonorDrive (3)
- Elgato (131)
- File Tail (1)
- File Watcher (4)
- Fourthwall (13)
- General (1)
- Group (5)
- HypeRate.io (4)
- Inputs (5)
- Joystick TV (26)
- Kick (21)
- Ko-Fi (5)
- Meld Studio (12)
- MIDI (1)
- Misc (13)
- OBS Studio (9)
- Obsbot (5)
- Pally.gg (3)
- Patreon (5)
- Pulsoid (1)
- Quote (2)
- Raw (3)
- Shopify (2)
- Speaker.bot (2)
- Speech To Text (3)
- Stream Deck (4)
- Stream Elements (5)
- Stream Loots (4)
- Streamer.bot (1)
- Streamerbot Remote (4)
- Streamlabs (6)
- Streamlabs Desktop (7)
- System (2)
- Throne (3)
- Tipeee Stream (1)
- T.I.T.S. (8)
- Treat Stream (4)
- Twitch (139)
- Voicemod (4)
- Vtube Studio (11)
- Websocket Client (3)
- Websocket Custom Server (3)
- YouTube (31)

The official reference currently enumerates 139 Twitch WebSocket event types and 31 YouTube WebSocket event types. The full Twitch and YouTube names are recorded below as the initial per-event audit queue. Other groups must be expanded into exact event names from the connected instance's `GetEvents` snapshot and reconciled with the official reference before event work begins.

### 3.3 Twitch event queue — all 139 documented event types

The following names are the initial Twitch audit queue, in the official catalogue's alphabetical order. Each item must receive its own event contract, tests and completion evidence; a family-level implementation does not complete sibling events.

- [ ] `Twitch.AdRun`
- [ ] `Twitch.Announcement`
- [ ] `Twitch.AutomaticRewardRedemption`
- [ ] `Twitch.AutoModMessageHeld`
- [ ] `Twitch.AutoModMessageUpdate`
- [ ] `Twitch.BetterTTVEmoteAdded`
- [ ] `Twitch.BetterTTVEmoteRemoved`
- [ ] `Twitch.BitsBadgeTier`
- [ ] `Twitch.BlockedTermsAdded`
- [ ] `Twitch.BlockedTermsDeleted`
- [ ] `Twitch.BotEventSubConnected`
- [ ] `Twitch.BotEventSubDisconnected`
- [ ] `Twitch.BotWhisper`
- [ ] `Twitch.BroadcasterAuthenticated`
- [ ] `Twitch.BroadcasterChatConnected`
- [ ] `Twitch.BroadcasterChatDisconnected`
- [ ] `Twitch.BroadcasterEventSubConnected`
- [ ] `Twitch.BroadcasterEventSubDisconnected`
- [ ] `Twitch.CharityCompleted`
- [ ] `Twitch.CharityDonation`
- [ ] `Twitch.CharityProgress`
- [ ] `Twitch.CharityStarted`
- [ ] `Twitch.ChatCleared`
- [ ] `Twitch.ChatEmoteModeOff`
- [ ] `Twitch.ChatEmoteModeOn`
- [ ] `Twitch.ChatFollowerModeChanged`
- [ ] `Twitch.ChatFollowerModeOff`
- [ ] `Twitch.ChatFollowerModeOn`
- [ ] `Twitch.ChatMessage`
- [ ] `Twitch.ChatMessageDeleted`
- [ ] `Twitch.ChatSlowModeChanged`
- [ ] `Twitch.ChatSlowModeOff`
- [ ] `Twitch.ChatSlowModeOn`
- [ ] `Twitch.ChatSubscriberModeOff`
- [ ] `Twitch.ChatSubscriberModeOn`
- [ ] `Twitch.ChatUniqueModeOff`
- [ ] `Twitch.ChatUniqueModeOn`
- [ ] `Twitch.Cheer`
- [ ] `Twitch.CoinCheer`
- [ ] `Twitch.CommunityGoalContribution`
- [ ] `Twitch.CommunityGoalEnded`
- [ ] `Twitch.CustomPowerUpRedemption`
- [ ] `Twitch.FirstWord`
- [ ] `Twitch.Follow`
- [ ] `Twitch.GiftBomb`
- [ ] `Twitch.GiftPaidUpgrade`
- [ ] `Twitch.GiftSub`
- [ ] `Twitch.GoalBegin`
- [ ] `Twitch.GoalEnd`
- [ ] `Twitch.GoalProgress`
- [ ] `Twitch.GuestStarGuestUpdate`
- [ ] `Twitch.GuestStarSessionBegin`
- [ ] `Twitch.GuestStarSessionEnd`
- [ ] `Twitch.GuestStarSettingsUpdate`
- [ ] `Twitch.GuestStarSlotUpdate`
- [ ] `Twitch.HypeChat`
- [ ] `Twitch.HypeChatLevel`
- [ ] `Twitch.HypeTrainEnd`
- [ ] `Twitch.HypeTrainLevelUp`
- [ ] `Twitch.HypeTrainStart`
- [ ] `Twitch.HypeTrainUpdate`
- [ ] `Twitch.ModeratorAdded`
- [ ] `Twitch.ModeratorRemoved`
- [ ] `Twitch.Modiversary`
- [ ] `Twitch.PayItForward`
- [ ] `Twitch.PermittedTermsAdded`
- [ ] `Twitch.PermittedTermsDeleted`
- [ ] `Twitch.PollArchived`
- [ ] `Twitch.PollCompleted`
- [ ] `Twitch.PollCreated`
- [ ] `Twitch.PollTerminated`
- [ ] `Twitch.PollUpdated`
- [ ] `Twitch.PowerUpRedemption`
- [ ] `Twitch.PredictionCanceled`
- [ ] `Twitch.PredictionCompleted`
- [ ] `Twitch.PredictionCreated`
- [ ] `Twitch.PredictionLocked`
- [ ] `Twitch.PredictionUpdated`
- [ ] `Twitch.PresentViewers`
- [ ] `Twitch.PrimePaidUpgrade`
- [ ] `Twitch.PyramidBroken`
- [ ] `Twitch.PyramidSuccess`
- [ ] `Twitch.Raid`
- [ ] `Twitch.RaidCancelled`
- [ ] `Twitch.RaidSend`
- [ ] `Twitch.RaidStart`
- [ ] `Twitch.ReSub`
- [ ] `Twitch.RewardCreated`
- [ ] `Twitch.RewardDeleted`
- [ ] `Twitch.RewardRedemption`
- [ ] `Twitch.RewardRedemptionUpdated`
- [ ] `Twitch.RewardUpdated`
- [ ] `Twitch.SevenTVEmoteAdded`
- [ ] `Twitch.SevenTVEmoteRemoved`
- [ ] `Twitch.SharedChatAnnouncement`
- [ ] `Twitch.SharedChatCommunitySubGift`
- [ ] `Twitch.SharedChatGiftPaidUpgrade`
- [ ] `Twitch.SharedChatMessageDeleted`
- [ ] `Twitch.SharedChatPayItForward`
- [ ] `Twitch.SharedChatPrimePaidUpgrade`
- [ ] `Twitch.SharedChatRaid`
- [ ] `Twitch.SharedChatResub`
- [ ] `Twitch.SharedChatSessionBegin`
- [ ] `Twitch.SharedChatSessionEnd`
- [ ] `Twitch.SharedChatSessionUpdate`
- [ ] `Twitch.SharedChatSub`
- [ ] `Twitch.SharedChatSubGift`
- [ ] `Twitch.SharedChatUserBanned`
- [ ] `Twitch.SharedChatUserTimedout`
- [ ] `Twitch.SharedChatUserUnbanned`
- [ ] `Twitch.SharedChatUserUntimedout`
- [ ] `Twitch.SharedModiversary`
- [ ] `Twitch.ShieldModeBegin`
- [ ] `Twitch.ShieldModeEnd`
- [ ] `Twitch.ShoutoutCreated`
- [ ] `Twitch.ShoutoutReceived`
- [ ] `Twitch.StreamOffline`
- [ ] `Twitch.StreamOnline`
- [ ] `Twitch.StreamUpdate`
- [ ] `Twitch.StreamUpdateGameOnConnect`
- [ ] `Twitch.Sub`
- [ ] `Twitch.SubCounterRollover`
- [ ] `Twitch.SuspiciousUserMessage`
- [ ] `Twitch.SuspiciousUserUpdate`
- [ ] `Twitch.UnbanRequestApproved`
- [ ] `Twitch.UnbanRequestCreated`
- [ ] `Twitch.UnbanRequestDenied`
- [ ] `Twitch.UpcomingAd`
- [ ] `Twitch.UserBanned`
- [ ] `Twitch.UserTimedOut`
- [ ] `Twitch.UserUnbanned`
- [ ] `Twitch.UserUntimedOut`
- [ ] `Twitch.ViewerCountUpdate`
- [ ] `Twitch.VipAdded`
- [ ] `Twitch.VipRemoved`
- [ ] `Twitch.WarnedUser`
- [ ] `Twitch.WarningAcknowledged`
- [ ] `Twitch.WatchStreak`
- [ ] `Twitch.Whisper`

### 3.4 YouTube event queue — all 31 documented event types

These events are in scope for source-aware interpretation because they are emitted through Streamer.bot's event WebSocket catalogue. This does not add a YouTube chat-adapter or OAuth feature.

- [ ] `YouTube.BetterTTVEmoteAdded`
- [ ] `YouTube.BetterTTVEmoteRemoved`
- [ ] `YouTube.BroadcastAdded`
- [ ] `YouTube.BroadcastEnded`
- [ ] `YouTube.BroadcastMonitoringEnded`
- [ ] `YouTube.BroadcastMonitoringStarted`
- [ ] `YouTube.BroadcastRemoved`
- [ ] `YouTube.BroadcastStarted`
- [ ] `YouTube.BroadcastUpdated`
- [ ] `YouTube.FirstWords`
- [ ] `YouTube.GiftMembershipReceived`
- [ ] `YouTube.JewelsGifted`
- [ ] `YouTube.MemberMileStone`
- [ ] `YouTube.MembershipGift`
- [ ] `YouTube.Message`
- [ ] `YouTube.MessageDeleted`
- [ ] `YouTube.NewSponsor`
- [ ] `YouTube.NewSponsorOnlyEnded`
- [ ] `YouTube.NewSponsorOnlyStarted`
- [ ] `YouTube.NewSubscriber`
- [ ] `YouTube.PollClosed`
- [ ] `YouTube.PollStarted`
- [ ] `YouTube.PollUpdated`
- [ ] `YouTube.PresentViewers`
- [ ] `YouTube.SevenTVEmoteAdded`
- [ ] `YouTube.SevenTVEmoteRemoved`
- [ ] `YouTube.StatisticsUpdated`
- [ ] `YouTube.SuperChat`
- [ ] `YouTube.SuperSticker`
- [ ] `YouTube.UserBanned`
- [ ] `YouTube.UserTimedout`

### 3.5 Other providers and integration sources

For every other source group in Section 3.2, expand every exact `GetEvents` entry into an individual checklist row in the generated catalogue manifest. This includes, without exception, OBS/Meld/Streamlabs Desktop, Kick, Elgato, donation/tipping providers, chat/command systems, MIDI/input devices, VTube Studio, Voicemod, Stream Deck, WebSocket client/custom server, raw/custom events and all remaining integration sources.

No source may be marked "not relevant" solely because it does not represent a viewer. Each event must be explicitly classified as one of:
- human identity-bearing;
- resource/device/scene identity-bearing;
- state/metric-only, with no human subject;
- opaque/custom payload requiring an operator-defined schema;
- unsupported by available schema evidence and therefore safely opaque.

Every individual event still receives a test proving its chosen disposition and that no unrelated identity is inferred.

## 4. Canonical event identity contract

### 4.1 Event key

All event-specific handling must be keyed by the normalized pair `(source, event_type)`, preserving the original values for diagnostics. Normalization may be used for lookup only; it must not merge two different source namespaces.

The event-context builder and all call sites must receive both source and event type. Audit every caller before changing the interface. Do not retain a source-blind compatibility fallback that can accidentally match another provider's event with the same type name.

### 4.2 Identity representation

Each identity role must be represented as a structured value, not a flattened string:

| Field | Meaning |
| --- | --- |
| `role` | Explicit semantic role such as `event_subject`, `actor`, `target`, `recipient`, `broadcaster`, `moderator`, `gifter`, `raider`, `message_author` or provider-specific role. |
| `provider_id` | Stable provider identity when supplied and schema-confirmed. |
| `login` | Provider login/handle when supplied. |
| `display_name` | Display name when supplied. |
| `source_field` | Exact payload field/path that supplied the identity. |
| `status` | `known`, `unknown_missing`, `unknown_null`, `unknown_invalid`, or `not_applicable`. |
| `evidence` | Contract/schema version and fixture identifier used to validate the mapping. |

Do not synthesize a provider ID from a login or display name. Do not overwrite a login with a display name. If the provider schema defines only a display value, record only that value and its limitations.

### 4.3 Event fact representation

Amounts, counts, durations, tiers, timestamps, message text, rewards, scene names and other facts must be separately typed and labelled. Facts must retain their exact source field and units. Do not convert a fact into a person identity or attribute it to a participant unless the event schema explicitly links them.

### 4.4 Model-facing context

The prompt builder must render a bounded, deterministic summary such as:
- `EVENT: Twitch.WatchStreak`
- `EVENT SUBJECT / STREAK OWNER: eonert_12`
- `CHANNEL BROADCASTER (context only): Devills_Hill`
- `FACT: streakCount = 20 streams`
- `IDENTITY RULE: the broadcaster is not the event subject`

If the subject is unknown, the prompt must say so and instruct the model not to name a person as the subject. Raw provider payloads, unlabelled flattened identity values and untrusted nested strings must not be injected as an authoritative event summary.

## 5. Sequential event implementation protocol — mandatory for every event

**Do not implement multiple new event contracts in parallel. Do not skip ahead because events appear similar.** The next event begins only after the current event's checklist is complete, documented and committed.

For each exact `source.event_type`, follow these steps in order:

1. **Catalogue lock:** Confirm the event exists in the captured `GetEvents` manifest and record its exact source/type spelling.
2. **Schema research:** Read the official event schema for the installed provider/version where available. Record required, optional, nullable and nested fields. If no schema exists, mark it opaque and do not invent one.
3. **Role map:** Identify every human/resource role: subject, actor, target, sender, recipient, broadcaster, moderator, gifter, raider, owner, device, scene or other schema-defined role. Explicitly record roles that do not apply.
4. **Fact map:** Identify numeric values, units, timestamps, status fields, message/reason text, identifiers and nested collections. Define bounds and privacy classification.
5. **Ambiguity review:** Identify similarly named fields, aliases, duplicate identity objects, broadcaster overlap, shared-chat/provider variants, nullable values and potential source collisions.
6. **Contract implementation:** Add or update one source-aware event contract. Do not add a speculative fallback. Preserve unknown provider fields without promoting them to trusted identity.
7. **Fixtures:** Add sanitized fixtures for the normal case, conflicting participant identities, each important missing/null identity, malformed values, optional-field absence, and nested/multiple participants where relevant. Include a broadcaster whose name intentionally conflicts with the event subject.
8. **Regression tests:** Assert every role and fact; assert that no participant can be substituted for another; assert source collisions cannot select the wrong contract; assert unknown remains unknown.
9. **Prompt test:** Verify the exact model-facing summary labels the subject and all other participants correctly, and that absent identities are explicitly unknown.
10. **Safety test:** Verify the event cannot bypass subscriptions, opt-in response selection, permissions, emergency stop, privacy filters, cooldown/deduplication or delivery gates.
11. **Documentation:** Mark the individual event row with schema evidence, implementation/test paths, fixture ID, limitations and verification status.
12. **Commit and verify:** Commit the event slice and refetch the changed files. Only then begin the next event in the queue.

A schema gap is not a reason to guess. The event can be marked safely opaque for the current release only after its opaque disposition has its own tests and the remaining identity/fact fields are not exposed as authoritative. The event remains in the catalogue and must not disappear from the audit.

## 6. Required audit order

1. Capture the connected instance's full `GetEvents` catalogue and reconcile it with the documented source groups.
2. Complete the WatchStreak regression contract first because it reproduces the reported data-integrity failure.
3. Complete the remaining Twitch event queue in the exact order listed in Section 3.3.
4. Complete the YouTube event queue in the exact order listed in Section 3.4.
5. Complete all remaining source groups in alphabetical source order, and each source's events in alphabetical event-type order.
6. Re-run the catalogue-drift comparison and prove every returned event has exactly one reviewed disposition.
7. Complete controlled live acceptance using the user's installed Streamer.bot version and sanitized packets, then record the evidence.

This order is strict. A shared helper may be improved while working on an event, but that does not count as completing any sibling event. Each sibling must pass its own protocol.

## 7. Existing V1.2 work to re-audit

The current V1.2 branch contains initial special handling for WatchStreak, selected Twitch community events and selected Twitch moderation events. This is a starting point only, not a completed V1.3 event inventory.

Initial mapped names that must be re-verified against exact schemas and the new source-aware contract:
- `Twitch.WatchStreak`
- `Twitch.Follow`, `Twitch.Cheer`, `Twitch.Sub`, `Twitch.ReSub`, `Twitch.GiftSub`, `Twitch.GiftBomb`
- `Twitch.RewardRedemption`, `Twitch.AutomaticRewardRedemption`
- `Twitch.Raid`, `Twitch.RaidStart`, `Twitch.RaidSend`
- `Twitch.UserBanned`, `Twitch.UserTimedOut`, `Twitch.UserUnbanned`, `Twitch.UserUntimedOut`, `Twitch.WarnedUser`, `Twitch.WarningAcknowledged`
- `Twitch.UnbanRequestCreated`, `Twitch.UnbanRequestApproved`, `Twitch.UnbanRequestDenied`

The current implementation is keyed by event type only and is therefore not sufficient as the final source-aware contract. Confirm each existing field mapping from the official schema before retaining it. Tests added on V1.2 are useful regression starting points, but they do not prove complete event coverage or live provider correctness.

## 8. Architecture and implementation work packages

### 8.1 Source-aware event context
- [ ] Inspect all event-context call sites and define a source-aware function contract.
- [ ] Pass exact source and event type from normalized WebSocket event metadata through runtime, policy and prompt construction.
- [ ] Use a registry keyed by normalized `(source, event_type)`.
- [ ] Reject ambiguous duplicate registry keys at startup/test time.
- [ ] Remove identity-bearing generic recursive flattening from the authoritative prompt path.
- [ ] Keep bounded non-identity diagnostic facts only where explicitly safe and labelled.
- [ ] Ensure unknown events are represented as unknown/opaque, never mapped by a same-named event from another source.

### 8.2 Provider identity normalization
- [ ] Define provider ID/login/display-name precedence without losing original values.
- [ ] Preserve provider namespace; the same login string on different platforms is not automatically the same person.
- [ ] Keep broadcaster/channel, bot account and viewer identities distinct.
- [ ] Handle shared-chat guest/host identities without attributing the host's context to the guest or vice versa.
- [ ] Handle multiple recipients/participants as bounded arrays of role-labelled identities.
- [ ] Apply strict type/length limits and reject arbitrary object-to-string coercion.
- [ ] Redact secrets and sensitive payload fields from logs and model prompts.

### 8.3 Prompt and response safety
- [ ] Make model instructions explicitly subordinate to the structured event context.
- [ ] Prohibit naming a subject when the event subject is unknown.
- [ ] Prohibit transferring a fact from one participant to another.
- [ ] Distinguish source, event type, subject, actor, target and channel in every event prompt.
- [ ] Keep public response selection separate from successful event parsing.
- [ ] Keep context-only, state-only, opaque and non-human events from generating unsupported public claims.

### 8.4 Inventory drift and upgrade handling
- [ ] Capture `GetEvents` on connection/reconnect or an explicit refresh path without blocking event processing.
- [ ] Compare the live catalogue with the committed V1.3 manifest.
- [ ] Surface newly added, removed or renamed events as inventory drift.
- [ ] Never silently interpret a new event using a similarly named old event contract.
- [ ] Define versioned manifest updates and migration/review rules.

## 9. Test and evidence strategy

Every event must have event-specific tests; a single generic test over a family is not sufficient.

### Mandatory identity regression matrix

- Correct subject plus a different broadcaster (the EONERT/Devills_Hill case).
- Correct actor plus a different target.
- Correct gifter plus a different recipient.
- Correct moderator plus a different moderated user.
- Correct raider plus a different raid destination.
- Multiple recipients with distinct IDs and names.
- Same event type under two different sources with different payload schemas.
- Missing identity object, null identity object, empty identity, missing login, missing display name, malformed ID and wrong field type.
- Conflicting alias fields; only schema-authoritative fields may be used.
- Unknown event type and newly discovered catalogue entry.
- Unknown source with a familiar event type.
- Provider reconnect/catalogue drift and stale event metadata.
- Prompt rendering proves role labels and does not flatten participants into an interchangeable name list.

### Mandatory non-identity event matrix

- Events with no human identity are explicitly marked `not_applicable`, not assigned the broadcaster.
- Device/scene/resource events identify the resource, not a person.
- Numeric metrics retain units and do not become identity claims.
- State transitions are interpreted from exact event fields and not inferred from unrelated payload values.
- Opaque/custom events remain opaque until an operator-defined schema is available.

### Verification layers

1. Static schema/registry consistency checks.
2. Unit tests for each event contract and each missing/conflicting identity case.
3. Prompt-contract tests for every event's rendered context.
4. Event simulator/transport tests for the full manifest and malformed envelopes.
5. Full local automated suite when explicitly authorized.
6. Controlled live Streamer.bot capture for every event that can be safely triggered on the test instance; events that cannot be safely generated must retain an explicit live-acceptance limitation.
7. Browser review of event inventory/diagnostic visibility if dashboard surfaces are changed.

Synthetic fixtures prove deterministic handling of those fixtures only. They do not prove Streamer.bot provider acceptance. Live evidence must be sanitized and must not contain credentials or private viewer content.

## 10. Definition of done for one event

An event is complete only when all are true:
- exact source/type appears in the catalogue manifest;
- official schema or explicit opaque disposition is recorded;
- every applicable role and fact is documented;
- source-aware registry entry exists;
- no fallback crosses identity roles;
- sanitized fixture(s) cover conflicting and missing identities;
- tests cover positive, negative, malformed and prompt-rendering cases;
- safety/response gates are verified;
- docs record evidence and limitations;
- modified files are committed and refetched/verified.

## 11. V1.3 release gates

V1.3 cannot be called complete until:
- [ ] Connected-instance `GetEvents` manifest captured, versioned and reconciled.
- [ ] Every event in that manifest has exactly one individual audit row and a reviewed disposition.
- [ ] All 139 documented Twitch event types have individual completed audit rows or explicit evidence-backed opaque dispositions.
- [ ] All 31 documented YouTube event types have individual completed audit rows or explicit evidence-backed opaque dispositions.
- [ ] Every event in every other documented source group has an individual completed audit row or explicit evidence-backed opaque disposition.
- [ ] No catalogue event is silently omitted or covered only by a family-level checkbox.
- [ ] The WatchStreak EONERT/Devills_Hill regression passes at context, prompt and end-to-end levels.
- [ ] Source-aware registry prevents cross-source event-name collisions.
- [ ] No authoritative identity is created from generic recursive extraction.
- [ ] Missing/null/malformed identities remain unknown.
- [ ] Event facts cannot be attributed to the wrong participant.
- [ ] All existing response/permission/privacy/emergency-stop/cooldown/deduplication gates remain intact.
- [ ] Full local automated tests pass when authorized.
- [ ] Controlled live event acceptance is recorded for all safely reproducible events; limitations are explicitly accepted.
- [ ] README, event catalogue, changelog, operator notes and release notes agree.
- [ ] Explicit release approval is recorded before any promotion to `main`.

## 12. Development sequence and handoff

### Step 0 — Establish the event catalogue
Capture `GetEvents`, Streamer.bot version, source groups and exact event names. Commit the sanitized catalogue manifest. Do not begin event implementation until the inventory can be reconciled.

### Step 1 — Reproduce and lock the WatchStreak regression
Build the exact conflicting-identity fixture: `data.user = eonert_12`, `data.broadcaster = Devills_Hill`, `streakCount = 20`. Assert the event subject is EONERT and broadcaster is context only. Add prompt-level assertions that the model is told not to transfer the streak to the broadcaster.

### Step 2 — Build source-aware identity contracts
Change the event-context interface and call sites to include source. Introduce structured role identities and facts. Remove unlabelled generic identity extraction from the authoritative path. Add source-collision and unknown-identity regressions.

### Step 3 — Process the Twitch queue sequentially
Complete Section 3.3 from top to bottom. One event per coherent implementation/commit slice. Do not start the next event until its definition of done is satisfied.

### Step 4 — Process the YouTube queue sequentially
Complete Section 3.4 from top to bottom. Use YouTube-specific schemas and role names; never reuse Twitch role assumptions just because event names are similar.

### Step 5 — Process all remaining providers sequentially
Expand the `GetEvents` snapshot into individual rows and process every event in alphabetical source/event order. Include events without user identities and all opaque/custom events.

### Step 6 — Prove inventory completeness and drift safety
Compare the committed manifest with a fresh `GetEvents` response. Every difference must be reviewed. Test that unknown/new events cannot inherit an unrelated contract.

### Step 7 — Controlled acceptance and release
Run the authorized automated suite, capture sanitized live event evidence on a test instance, review public-response safety and document remaining provider/version limitations. Release only after Section 11 passes.

## 13. Implementation and verification log

Append a dated entry for every sequential event slice. Each entry must include:
- exact `source.event_type`;
- schema URL/version and required/optional/null fields;
- role map and fact map;
- fixture and test names;
- implementation commit SHA;
- tests actually run and exact results, or clearly state not run;
- static/live evidence and limitations;
- the next single event in the queue.

### Planning baseline — 2026-12-21

- Created this focused V1.3 roadmap after the EONERT/Devills_Hill WatchStreak attribution failure was identified.
- Confirmed by source inspection that the current event-context extractor receives event type without source and that generic recursive extraction remains for unmapped event types.
- Confirmed official Streamer.bot documentation describes the event envelope as source + type + data, and `GetEvents` as the connected-instance event catalogue.
- Existing V1.2 special mappings are recorded as a starting point only and require schema/source-aware re-audit.
- Official documentation snapshot lists 139 Twitch and 31 YouTube event types, plus the other source groups in Section 3.2. Exact installed-instance inventory remains pending `GetEvents` capture.
- No production code was changed as part of this planning commit. No tests, builds, browser checks, live integrations or deployments were run. No GitHub Actions used.
- **Next action:** capture the connected Streamer.bot `GetEvents` catalogue, then implement Step 1's WatchStreak regression before moving to the source-aware contract.
