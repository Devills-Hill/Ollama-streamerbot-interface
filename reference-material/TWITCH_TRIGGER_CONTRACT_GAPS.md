## Reward-redemption broadcaster identity completion — 2026-12-26

Both channel-points custom-reward redemption add and update now require and preserve Twitch's broadcaster_user_login and broadcaster_user_name in normalized data, in addition to the already checked broadcaster ID. The router's broadcaster common-variable mapping can therefore be populated from actual provider notifications rather than only synthetic event fixtures. Invalid/missing login or display name is rejected. Regression cases were added for add/update normalization and malformed identity; they were not executed. Implemented — untested.

## Reward-redemption action variable reconciliation — 2026-12-26\n\nThe native router now maps the EventSub-backed subset of the documented reward-redemption variables for both new and updated redemption notifications: `redemptionId`, `rewardId`, `rewardName`, `rewardPrompt`, `rewardCost`, `rewardStatus`, `rawInput`, plus available `TwitchBroadcaster` and `TwitchUser` identity fields. EventSub does not provide Streamer.bot's historical `counter`/`userCounter`, all reward configuration fields, or its escaped/URL-encoded input variants; these remain unavailable rather than synthesized. Regression coverage was added but not executed. Implemented — untested.\n\n## Subscription, reward-redemption and Shared Chat timestamp contract update — 2026-12-26

A shared bounded EventSub timestamp validator now protects the native subscription, reward-redemption and Shared Chat raid paths. Subscription `metadata.message_timestamp` and reward `event.redeemed_at` remain required and must be parseable timezone-aware ISO-8601/RFC3339 values. Shared Chat `metadata.message_timestamp` remains optional for compatibility, but any supplied value is validated. All present values reject malformed dates, missing timezone offsets, control characters and unpaired surrogates. Regression cases were added but not executed. Commits: source `b737b2ecb20e746a4d8ddc9f46cffd8a3069fa50`; regression coverage `f2410940cc08bda57f1f88bdd401810160c65d9a`. Implemented — untested; exact-HEAD provider acceptance remains open.

## Ad-break start timestamp contract update — 2026-12-26

The native `channel.ad_break.begin` normalizer now requires `started_at` to be a parseable timezone-aware ISO-8601 timestamp and rejects control characters/unpaired surrogates before exposing it as the normalized event time. Regression cases cover malformed, timezone-naive, impossible-calendar and control-character values; they were added but not executed. Commits: source `cff7753a74e0f145cf63d726c6783beb214943b1`; regression coverage `a6267633aabef3ea2089d465ada7dedc1f88c3bb`. Implemented — untested; exact-HEAD acceptance remains open.

## Chat delivery timestamp contract update — 2026-12-26

The native `channel.chat.message` normalizer now validates any supplied EventSub envelope `message_timestamp` as a bounded, control-free, parseable timezone-aware ISO-8601 timestamp before exposing it as `occurred_at`. Empty, malformed, impossible-calendar, timezone-naive and control-character values are rejected. Omission remains tolerated pending exact provider-contract acceptance. Regression cases were added but not executed. Commits: source `bebfbb071325d514aae89a051191f5d49b59282b`; regression coverage `b0374eda7f3f9f404c72843eccf16a4c114a9d57`. Implemented — untested; timestamp-presence policy and exact-HEAD acceptance remain open.

## Stream lifecycle timestamp contract update — 2026-12-26

The native `stream.online` / `stream.offline` normalizer now requires `started_at` to be a parseable timezone-aware ISO-8601 timestamp before exposing it as the original stream start time. Empty, malformed, impossible-calendar and timezone-naive values are rejected, and stream metadata rejects unpaired surrogate code points. Regression cases were added but not executed. Commits: source `8ca9622fd7ed12a2ec73f05fa482b8a9e9dfaa5c`; regression coverage `01f6374ad00e0fc9861f6a6cc043c308ccdd4b9d`. Implemented — untested; exact-HEAD acceptance remains open.

## 2026-12-26 — P3 subscription trigger page-local variables (implemented, untested)

The native router now maps the validated subscription tier to the documented Streamer.bot tier label for subscribe, gift, resubscription-message and subscription-end events. Gift events expose anonymous state, gift count and cumulative gifted count only when those EventSub values are present. Resubscription-message events expose streak/cumulative months, multi-month duration/state and message text only when present and type-validated by normalization. No recipient-list expansion, Prime inference, system-message fabrication, hidden streak-sharing state or multi-month tenure is synthesized. Commit: f6ec22285e2d68f4c292c4d2ca2651f89a13d118. Implemented — untested; runtime variable visibility and exact Twitch payload acceptance remain open. Subscriber-state common variables are also populated only for events whose actor is the subscriber: subscribe/message events set isSubscribed=true, subscription-end sets it false, and subscriptionTier/monthsSubscribed are included when the validated tier and cumulative-month fields exist. Gift events deliberately do not assign subscriber state to the gifter. Follow-up commit: db5b644769d965a462f060c7327c5aa3bbcf7dd8.

## Incoming raid trigger reconciliation update — 2026-12-26

The existing incoming `channel.raid` normalizer already validates source/destination channel IDs, logins/display names and bounded non-negative viewer count. The router now maps those fields into the documented `TwitchBroadcaster`/`TwitchUser` common identity arguments and exposes the page-local `viewers` value. No inferred account status is supplied. Implementation commit: `637b6f59705d112d080d1452023b24fdd9cd553e`. Implemented — untested; runtime variable visibility remains unverified.

## Follow trigger reconciliation update — 2026-12-26

The native `channel.follow` path now validates the broadcaster login/display-name fields as well as broadcaster ID, follower ID/login/display name and timezone-aware `followed_at`. The router publishes the available `TwitchBroadcaster` and `TwitchUser` identity fields as execution arguments: `broadcastUser`, `broadcastUserName`, `broadcastUserId`, `user`, `userName`, `userId` and `userType=twitch`. The reference `TwitchUser` common-variable contract also declares subscription, moderation, VIP, badges and prior-activity values; these are intentionally not synthesized from a follow notification and remain unavailable unless a separate authoritative enrichment path is implemented. Broadcaster affiliate/partner flags are likewise not present in the follow payload and remain unavailable. Implementation commits: `bdf42d3b2843427f13c4a2cd2dd3b1dd6cce322d` and `a705e2ee711721281dd000169c5c9d00a1e7c223`. Implemented — untested; runtime variable visibility remains unverified.

# Twitch trigger contract gap audit — P3

**Source:** supplied `streambot.web-main.zip`, `docs/streamerbot/3.api/2.triggers/twitch/`  
**Review date:** 2026-12-26  
**Scope:** 131 Twitch trigger Markdown pages. This is a page-level metadata census and native routing gap review, not runtime acceptance or exact provider-contract verification.

## Source census

The 131 pages declare 689 page-local variable entries, 229 common-variable references and 25 parameter declarations. The metadata parser found no YAML frontmatter parse errors. Five pages are explicitly marked removed in version 1.0.0 and must not be presented as current capabilities:

- Ads / Ad Mid-Roll
- Community Goal / Ended
- Community Goal / Contribution
- Connections / Broadcaster PubSub Disconnected
- Connections / Broadcaster PubSub Connected

The remaining 126 pages are not thereby all executable EventSub capabilities; some are local service, UI, extension, or lifecycle events, and documentation metadata alone does not establish a current provider transport.

| Source category | Pages | Local variables | Common-variable references | Parameters |
|---|---:|---:|---:|---:|
| Ads | 3 | 10 | 3 | 0 |
| Channel | 4 | 9 | 5 | 0 |
| Channel Goal | 3 | 19 | 3 | 0 |
| Channel Power-Ups | 1 | 0 | 2 | 1 |
| Channel Reward | 3 | 31 | 7 | 3 |
| Charity | 4 | 43 | 4 | 1 |
| Chat | 20 | 23 | 33 | 5 |
| Community Goal | 2 | 20 | 4 | 0 |
| Connections | 9 | 0 | 9 | 0 |
| Emotes | 4 | 8 | 4 | 0 |
| General | 4 | 15 | 8 | 0 |
| Guest Star | 4 | 21 | 5 | 1 |
| Hype Train | 4 | 101 | 6 | 1 |
| Moderation | 25 | 97 | 43 | 0 |
| Polls | 5 | 93 | 5 | 0 |
| Predictions | 5 | 61 | 5 | 0 |
| Pyramid | 2 | 9 | 4 | 0 |
| Raid | 4 | 18 | 5 | 1 |
| Shared Chat | 17 | 71 | 57 | 1 |
| Subscriptions | 8 | 40 | 17 | 10 |
| **Total** | **131** | **689** | **229** | **25** |

The 689 variable entries are declarations, not a guarantee that every value is present on every event. Preserve conditional/dynamic fields and common-variable dependencies separately. Missing page version is unknown, not version zero.

## Current native trigger and EventSub evidence

The current native trigger catalogue contains 16 trigger types. The normalized router accepts 16 event keys, but several are synthetic/local aliases rather than distinct Twitch provider subscriptions.

Current provider-backed Twitch intake is bounded to:
- Chat messages.
- Structured chat notifications only for the supported raid notice variants.
- Stream online/offline.
- Follow.
- Channel Points reward redemption and redemption update.
- Incoming raid.
- Ad break begin.
- Four subscription EventSub families: subscribe, subscription gift, subscription message and subscription end.

The router exposes corresponding native trigger families for chat message/command, follow, subscription, raid, reward redemption/update, ad-break begin and stream lifecycle. Quote added/shown and custom events are application-generated events, not Twitch EventSub coverage. Timer, file-tail and manual triggers are application-owned sources.

## Major documented families without dedicated native parity

The current trigger catalogue/router does not establish dedicated parity for the following documented Twitch trigger families:

- Channel goals, charity campaigns, hype trains, polls and predictions.
- Guest Star lifecycle.
- Most moderation lifecycle events (timeouts, bans, VIP, suspicious users, unban requests, permitted terms, shield mode, warnings).
- Detailed ads events beyond ad-break begin.
- First Words, Watch Streak, Cheer, whispers and other chat subtypes beyond normalized chat messages.
- Broadcaster/bot connection lifecycle and emote-provider events.
- Community goals and channel power-ups.
- Detailed shared-chat session, moderation and subscription events beyond the supported structured raid notice.
- Granular subscription semantics such as gift bombs, paid/Prime upgrades, pay-it-forward and sub-counter rollover.
- Raid send/start/cancel variants distinct from incoming raid.

A generic normalized event, generic chat notification, or broad subscription trigger must not be treated as proof of the specific legacy trigger's variables, aggregation windows, filters or lifecycle semantics.

## Required next work

1. Review the 9 OBS Studio trigger pages and compare them with the current OBS integration/capability boundary.
2. Build the per-page active trigger disposition matrix for Core + Twitch + OBS, retaining source path, title, version, parameter declarations, local variables, common-variable references, removed/WIP state and explicit gaps.
3. For each supported provider family, reconcile documented fields against EventSub subscription type/version, authorization owner/scope, normalized event model, router, trigger schema and editor.
4. Implement only the highest-priority supported gaps after the active trigger matrix is complete; unsupported host/third-party capabilities must remain explicitly unavailable.
5. Keep tests, builds, browser checks and live-provider acceptance deferred until the owner authorizes verification.

## Evidence inspected

- All 131 Twitch trigger Markdown files and their YAML frontmatter in the supplied archive.
- Current `trigger_catalogue.py`, `action_trigger_router.py` and `twitch_eventsub.py` on `develop`.
- Existing `TWITCH_SUBSCRIBER_SUBACTION_TRIGGER_CONTRACT_GAPS.md` and related Twitch sub-action gap audits.

No runtime source changed and no tests/builds/browser/live-provider checks were run.


## Chat message trigger reconciliation update — 2026-12-26

The supported native Twitch `channel.chat.message` EventSub v1 path now preserves validated broadcaster login/display name, chat color, optional first-message flag and optional cheer bit count in addition to the existing message ID/text, chatter identity and badge-derived roles. The action router exposes the source-backed subset of `TwitchBroadcaster`, `TwitchUser` and `TwitchChat`: broadcaster/chatter identity, `userType=twitch`, `internal=false` (provider EventSub origin), `msgId`, `message`, `rawInput`, numeric `role` (broadcaster 4, moderator 3, VIP 2, viewer 1), color, firstMessage when supplied, and bits when supplied. No first-time status, emote parsing/stripping, reply metadata, shared-chat state, previous activity, groups, subscription state or affiliate/partner status is inferred. Implementation commits: EventSub normalization `1e0d16b6f0a0bd2e61ca389f2db3dee1cb94876d`; action routing `2980e92d2e880f4fff990daab67669fd82c2ceb9`. **Implemented — untested**; no tests, compilation, build, browser or live Twitch checks were run. Exact role mapping, optional-field behavior and variable visibility remain verification items.

**2026-12-26 Native Twitch incoming-raid timestamp contract — implemented, untested:** the native `channel.raid` EventSub v1 normalizer now requires `metadata.message_timestamp` to be a bounded, control-free, timezone-aware ISO-8601 timestamp before publishing it as the normalized event time. Previously a missing or malformed timestamp could pass through as `None` or arbitrary text, unlike the stricter follow, subscription and stream lifecycle contracts. Added regression cases for missing, malformed, timezone-naive and control-character timestamps. No tests, compilation, build, browser or live Twitch checks were run per functionality-first direction; exact-HEAD valid/invalid raid notification acceptance remains open.

**2026-12-26 P3 Twitch chat participant identity contract — implemented, untested:** `channel.chat.message` normalization now requires all four EventSub participant profile fields (`broadcaster_user_login`, `broadcaster_user_name`, `chatter_user_login`, `chatter_user_name`) and rejects empty, overlong, control-character or surrogate-containing values. Chatter IDs receive equivalent safe-string validation. Previously the normalizer tolerated missing profile fields, allowing incomplete provider payloads to dispatch without the broadcaster/chatter common identity values expected by the native action router. Regression cases cover missing and malformed identity values; fixtures now include the required broadcaster profile. No tests, compilation, build, browser or live Twitch checks were run. Source commit: `bc061460c687f2ee5ce718363d57a06b4bcd55fc`; regression commit: `65786f5eda829d99ab0f6610a940020acbfc7dd0`.

**2026-12-26 P3 Twitch subscription text-field hardening — implemented, untested:** the shared normalizer for subscribe, gift, resubscription-message and subscription-end events now rejects control characters and invalid surrogate code points in provider-supplied identity/text fields, including optional gifter identity, and applies the same bounded safe-text rule to subscription message text. Empty message text remains allowed; required identity fields remain non-empty. This closes a direct-dictionary normalization gap even though parsed WebSocket frames already receive UTF-8 validation. Regression cases cover unsafe required identity, optional gifter identity and message text. No tests, compilation, build, browser or live Twitch checks were run. Source commit: `b10e8a65e479417c0d7e4e9f2cc313901314b464`; regression commit: `4af9ac1c83e2bbebee4204aaf70249cadf887569`.

**2026-12-26 P3 Twitch ad-break participant identity hardening — implemented, untested:** `channel.ad_break.begin` now applies the shared bounded safe-text validator to every optional broadcaster/requester login and display-name field, rejecting control characters and unpaired surrogate code points rather than merely checking type, non-emptiness and length. Optional requester identity remains optional; when present it must be safe. Regression cases cover unsafe broadcaster login/display name and requester ID/login/display name. No tests, compilation, build, browser or live Twitch checks were run. Source commit: `26062fddf85630a9ba68da6dbb6f2db12e19c302`; regression commit: `8034b76489aed241bea08c475ec6479df5efa5b9`.

**2026-12-26 P3 Twitch chat payload text hardening — implemented, untested:** `channel.chat.message` normalization now applies the shared bounded safe-text validator to message text (empty text remains allowed), the provider chat-message ID, and every badge `set_id`. This rejects control characters and unpaired surrogate code points on direct normalizer calls as well as parsed WebSocket frames, preventing malformed provider strings from entering action arguments or role derivation. Regression cases cover unsafe message text, message ID and badge identity. No tests, compilation, build, browser or live Twitch checks were run. Source commit: `380be47780eb55e7c67f0e42bc4fc3e40554b875`; regression commit: `8c32f1fe15d934949e4ff0317015a6db0348eb17`.

**2026-12-26 P3 reward redemption text validation — implemented, untested:** the shared EventSub v1 redemption normalizer (used for both add and update notifications) now applies bounded safe-text validation to redeemer ID/login/display name, redemption ID, user input, reward ID/title and reward prompt. Empty user input/prompt remain permitted; control characters and unpaired surrogate code points are rejected. Regression cases cover all affected fields. No tests, compilation, build, browser or live Twitch checks were run. Commits: `59e1e959f3451ce06f75fbfb804a0ab8e111095f`, `267b3a7bc053d35c41f5d8744a330642bf630fc4`.
