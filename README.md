# Ollama Streamer.bot Interface

A local Twitch chat assistant built with Python, Tkinter, Ollama, and Streamer.bot.

## Features

- Discovers models already installed in your local Ollama instance.
- Lets you choose the model from the desktop UI.
- Adjustable temperature, top-p, top-k, repeat penalty, context size, and reply length.
- Detailed hover tooltips explain each setting.
- Reads Twitch chat and selected Streamer.bot events delivered over its WebSocket.
- Normalizes event envelopes into a consistent internal structure while preserving original timestamps, source/type metadata, and raw payloads.
- Deduplicates repeated deliveries with stable event/message IDs and bounds the pending reply queue to prevent backlog growth.
- Discovers the connected Streamer.bot instance, available event types, broadcaster platforms, actions, commands, and code triggers.
- Offers an opt-in Twitch pronoun context bridge for addressed replies; only a validated short pronoun label is passed to Ollama, and no pronoun data is stored.
- Lets you configure event subscriptions as JSON, apply them live, and restore the previous subscription set if the new set is rejected.
- Adds a default-off Streamer.bot action kill switch, an explicit action-ID allowlist, per-action cooldown checks, and a picker populated from GetActions.
- Replies only when someone explicitly mentions `@saint_prototype_nr5` or replies to that account.
- Keeps a rolling conversation context and clears it on stream online/offline events.
- Stores settings locally in `~/.config/ollama-streamerbot-interface/settings.json`.

## Tests

Run the unit tests from the repository root with:

```bash
python -m unittest discover -s tests -v
```

The event tests cover classification, free-text/raw-payload exclusion, ChatMessage exclusion and reaction-category validation. Streamer.bot validation tests cover subscription parsing, event-envelope normalization, stable-ID deduplication keys, action allowlists and fixed-argument schema validation. WebSocket request tests additionally cover matching-ID dispatch, ignoring unrelated responses, disconnect failure propagation, unique request IDs, remote errors, pending-entry cleanup after failures, and validating subscription edits against the discovered GetEvents catalog before replacing the current set. Run these tests manually from a local checkout; no GitHub Actions validation workflow is configured. They do not replace runtime testing against a real Streamer.bot instance.

## Requirements

- Python 3.10+
- Ollama running locally with at least one model pulled
- Streamer.bot with its WebSocket server enabled
- Twitch account/bot configured in Streamer.bot

## Install (Arch Linux)

```bash
sudo pacman -S python python-pip tk
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python streamerbot_ai.py
```

Ollama is expected at `http://127.0.0.1:11434`. Use **Refresh models** to discover locally installed models.

## Streamer.bot setup

1. Enable the Streamer.bot WebSocket server in its Servers/Clients settings.
2. Enter the WebSocket address and port in the app (default: `ws://127.0.0.1:8080/`).
3. Enable WebSocket authentication and set a password. Streamer.bot requires authentication for its `SendMessage` request.
4. Enter that password in the app, along with your bot's Twitch login.
5. Save settings and connect. The app reads the WebSocket Hello handshake, performs challenge-response authentication when the server requests it, and waits for the Subscribe acknowledgement before reporting the connection as ready.

Incoming events are normalized into a shared internal event record containing the original `timeStamp` (or `timestamp`), a safely parsed timestamp when its format is recognized, `event.source`, `event.type`, the structured `data` object, and the untouched raw packet. Unknown timestamp formats are preserved rather than rejected. The existing chat mention/reply trigger and stream online/offline context reset continue to operate on the normalized event. This is an internal foundation; event-to-personality/memory reactions are not yet implemented.

The Streamer.bot tab also has a separate, default-off **Allow prewritten reactions to selected events** option. You can choose categories (community, stream, OBS, milestone) using a JSON list, set a global cooldown (1–86,400 seconds), and cap reactions at 1–60 per rolling hour. Only a small recognized set of event names qualifies; messages are fixed, generic Number 5 lines and never include event payload text or model-generated content. Reactions are sent on a background thread so WebSocket event processing remains responsive. Saving settings updates the running bot's configuration. This is separate from event awareness and from the mention/reply trigger; it does not enable unrestricted proactive chatting.

The Streamer.bot tab has an opt-in **Use selected Streamer.bot events as reply context** setting, and the Memory tab has a separate **Temporary stream memory** setting. Either setting can enable the same privacy-reduced event bridge: subscribed non-chat events add a categorized summary (community, stream, OBS, milestone, or other) with source/type, timestamp, and up to four values from an explicit numeric-metric allowlist (including applicable counters such as bits, months, viewer counts, streaks and progress). Free-text fields, viewer names, IDs, scene names, booleans, non-finite numbers and raw event payloads are excluded. Common Twitch community, stream lifecycle, OBS/recording and interactive milestone event families receive more specific categories; event-specific semantic reactions and live payload verification remain in progress. Event summaries and aggregate source/type counts stay in memory for the current stream, are bounded, and reset at stream start/end or when stream memory is cleared. When only temporary stream memory is enabled, those summaries can inform addressed replies without enabling the separate event-awareness switch. Events do not trigger messages by themselves, and ChatMessage bodies are never added to this event-summary list. Both settings are off by default.

When enabled, duplicate suppression uses only explicit event/message IDs supplied in the payload; it does not guess based on message text. The deduplication window is configurable (1–3600 seconds). Events without a stable ID pass through normally. Mention/reply triggers enter a bounded pending queue (configurable from 1–500); if it is full, the newest trigger is skipped and logged rather than allowing an unlimited backlog. Both controls are available in the Streamer.bot tab and take effect on the next connection.

The catalog-backed presets now cover a broader set of community signals (including whispers, shoutouts, moderation and reward events) and stream activity (including ad breaks, Hype Trains, polls, predictions, goals and charity events). Community and Stream Awareness also match a conservative shared event vocabulary across recognized connected-platform categories (Twitch, YouTube, Kick, Streamlabs, StreamElements, Patreon, Ko-fi, Tipeee Stream and Treat Stream). This is catalog-driven rather than a hardcoded claim of platform support: each candidate must exactly match a name advertised by that connected instance's GetEvents catalog; unknown or future event names are never guessed or sent. Selecting a preset only changes the editor until you explicitly apply the subscriptions.

For an Advanced/Custom subscription set, use the discovered-event browser to select individual catalog entries or edit **Event subscriptions JSON** directly. This is intentionally not a preset: it preserves your custom selection, validates it against the current GetEvents catalog when available, and changes live subscriptions only when you explicitly choose **Apply subscriptions**.

The default subscription is deliberately limited to Twitch ChatMessage, StreamOnline, and StreamOffline. In the Streamer.bot tab, edit **Event subscriptions JSON** to choose other categories and event types supported by your instance. Use **Refresh capabilities** to query GetEvents and the other discovery endpoints; the Activity log lists the discovered categories and names. When a usable GetEvents catalog is available, **Apply subscriptions** checks category and event names against that instance's catalog (case-insensitively) before sending anything, preventing an invalid edit from first unsubscribing the working set. If GetEvents is unavailable or empty, the server remains the final validator. Apply sends UnSubscribe/Subscribe requests without reconnecting. The previous subscription set is restored if the replacement subscription is rejected. Preferences are saved locally and reapplied after reconnecting. The Streamer.bot tab also displays discovered actions with their IDs and enabled state. Select one or more actions and use **Add selected to allowlist** or **Remove selected from allowlist**; save settings to persist the allowlist. This picker only configures permissions; it does not execute selected actions. The app ignores messages from the bot account itself. A reply is generated only for a message containing the configured bot login as an @mention or a reply whose parent user login matches the bot.

After connecting, the app queries the connected instance for GetInfo, GetEvents, GetBroadcaster, GetActions, GetCommands, and GetCodeTriggers. The GetInfo and GetBroadcaster requests also have explicit on-demand helpers with response-shape validation; connected platform metadata is used to validate SendMessage destinations when the server reports a platform list. The results are summarized in the Activity log and capability dashboard. These discovery requests are read-only; merely discovering actions does not execute them. The app uses unique request IDs to match responses to requests, and waits for Streamer.bot to acknowledge SendMessage before logging a reply as sent. The **WebSocket diagnostics** panel in the Streamer.bot tab provides a refreshable, read-only snapshot of connection state, endpoint, instance metadata, active subscriptions, discovered event names, actions, commands, code triggers, and the most recent request error with its UTC timestamp. The snapshot deliberately excludes the WebSocket password and action argument values.

The Streamer.bot tab also exposes **manual code-trigger execution** for triggers returned by `GetCodeTriggers`. Load the discovered trigger list, add exact `eventName` identifiers to the separate allowlist, configure fixed JSON arguments and optional schemas, then enable the separate execution switch. Each run requires a fresh confirmation showing the trigger name, event name, category and fixed arguments. Per-trigger cooldowns apply; the WebSocket request uses `ExecuteCodeTrigger` with the discovered trigger name and saved arguments. Runtime arguments supplied by chat or the model are rejected. The audit log records request outcomes without argument values. A successful WebSocket response confirms request acknowledgement only—not completion of actions attached to the trigger. Execution is disabled by default.

An optional **Use known Twitch emote names as reply context** switch is available beside the chat-output settings and is off by default. When enabled, the app lazily fetches the Twitch emote catalogue when an addressed message contains possible emote tokens, caches it for the current WebSocket connection, and adds only up to eight matched emote names/types to the prompt. Image URLs and unrelated catalogue entries are excluded. This provides limited naming context, not a guarantee of an emote's intended meaning. The YouTube emote request helper is available, but YouTube prompt integration awaits inbound YouTube chat support.

Chat output is configurable in the Streamer.bot tab: choose **Twitch**, **Kick** or **YouTube**, and set the SendMessage `bot` and `internal` flags. Defaults preserve the original Twitch bot behaviour (`bot=true`, `internal=false`). If GetBroadcaster reports connected platforms, the app checks that the selected destination is connected before sending. Generated replies longer than 450 characters are automatically split into consecutive chat messages, preferring word boundaries; unusually long unbroken tokens are hard-split so no outgoing part exceeds 450 characters. Each part is sent separately and must receive a successful SendMessage acknowledgement before the next part is sent, with a 1.5-second pause between parts to avoid rapid message bursts. The underlying SendMessage payload validator retains its absolute 500-character ceiling. Incoming mention/reply detection is still Twitch-based; selecting another output platform does not yet add that platform's inbound chat events.

The WebSocket URL accepts both `ws://` and `wss://` endpoints. Streamer.bot's authentication **Enforce** option may be enabled; when enabled, the app authenticates before sending its event subscription.

## Notes

- The app uses models already available to your Ollama server; it does not download models.
- The WebSocket password is stored in your local settings file. Keep that file private.
- The app uses Streamer.bot's SendMessage request to send replies as the connected Twitch bot account. Streamer.bot documents SendMessage as an authenticated/privileged request.
- Action execution is still disabled by default. To enable the guarded execution API, the user must deliberately turn on the master switch and enter exact action IDs in **Action allowlist JSON**. The executor checks the latest GetActions discovery result, the action's enabled state, the allowlist, and a per-action cooldown before issuing DoAction.
- Actions can have fixed, user-authored argument defaults in **Action argument defaults JSON**, keyed by exact action ID (for example, `{"ACTION-ID": {"message": "Hello", "count": 1}}`). Values are limited to strings, numbers, and booleans. These saved values are the only arguments sent by this execution method; runtime-supplied arguments are rejected, and nothing is generated from viewer text or Ollama. Leave an action out of this object or give it `{}` for a no-argument execution.
- Optional per-action schemas can validate `string`, `integer`, `number`, and `boolean` types; required arguments; numeric `min`/`max`; string `min_length`/`max_length`; and scalar `enum` choices. When a schema is supplied, all configured defaults are checked against it before saving and again before execution. Actions without schemas remain compatible with the earlier scalar-only defaults. Every action run from the UI requires a fresh confirmation dialog showing its exact name, ID, and fixed arguments. The execution method rejects calls without an explicit confirmation flag, and the UI runs actions on a background thread. This is a manual UI path only; no model-to-action bridge exists. Streamer.bot's DoAction acknowledgement confirms request acceptance, not necessarily completion of every downstream sub-action. Action attempts and outcomes are also appended to `~/.config/ollama-streamerbot-interface/action_audit.jsonl` with UTC timestamps, action ID/name, outcome, and response request ID when available. Argument values are deliberately excluded; the file is created with owner-only permissions. Outcomes distinguish requested, acknowledged, and failed/unconfirmed. A timeout or lost connection is not treated as proof that the action did not run, and an acknowledgement is not treated as proof that downstream work completed. The global switch remains off by default. Do not enable an action unless you have reviewed exactly what it does in Streamer.bot.
- Event subscriptions are configurable through a JSON editor and a point-and-click browser populated from the connected instance's GetEvents catalog. Browser selections populate the editor; applying changes is explicit. Unsupported categories or event names are rejected locally before any live subscription changes. Updates send only additions/removals, and the client attempts rollback if a partial update fails.
- Streamer.bot's chat event contains a user object, message text, and reply thread metadata; the app checks the reply's parent login against your bot login.
- Conversation context is held in memory and cleared on stream online/offline events.

## Troubleshooting

- **No models listed:** confirm Ollama is running and open `http://127.0.0.1:11434/api/tags` locally.
- **Cannot connect:** verify Streamer.bot WebSocket is enabled and host, port, and password are correct.
- **Replies do not appear:** check the action name and ensure its Twitch Send Message sub-action uses the `message` argument.

## License

MIT


### Reconnect lifecycle protection

Capability discovery is tied to the connection generation that started it. If the socket disconnects or a newer connection supersedes it while a discovery request is in flight, the old discovery worker discards its result and stops before issuing further requests. This prevents stale instance metadata and action/event catalogs from replacing information discovered from the current Streamer.bot session. The reconnect loop still performs a fresh Hello/authentication/Subscribe sequence and starts a new discovery pass after each successful connection. Unit tests cover stale workers before a request and a connection change during a request; execution remains pending.


### Worker lifecycle

The start/stop lifecycle now guards startup with a lock and reuses an existing reply consumer if it is still alive. This matters when an Ollama generation is in progress as Stop is pressed: restarting the socket supervisor will not create a second thread consuming the same reply queue. Focused tests cover reusing a live reply worker and creating one when none exists. These tests have been added but not executed yet.


### Reconnect-safe subscription updates

Live subscription replacement is serialized within the client and bound to the connection generation on which it began. Requests from superseded sessions cannot satisfy current waiters, and a late subscription result cannot overwrite the active subscription preferences after reconnect. Rollback is attempted only on the same still-current connection. Unit tests cover stale-generation response isolation and rejection before sending; execution and live-instance verification remain outstanding.


### Event subscription presets

After connecting and refreshing capabilities, the Streamer.bot tab offers **Chat Only**, **Community**, **Stream Awareness**, and **OBS Awareness** presets. A preset uses only event names reported by the connected instance's GetEvents catalog; unsupported events are omitted. Selecting a preset only fills the JSON editor—it does not save settings or change live subscriptions. Review the selection, then use Save settings or Apply subscriptions when ready. The default remains the conservative chat and stream start/end set.


### Point-and-click event browser

The Streamer.bot settings tab includes a discovered-event browser. Load it after refreshing capabilities, click individual event rows to toggle their selection, then choose **Use browser selection** to copy the chosen categories/events into the JSON editor. The browser initializes its checkmarks from the current editor contents. It does not save settings or alter live subscriptions by itself; review the JSON and explicitly save or apply it.


## Number 5 character foundation

The reply system now builds a versioned, model-independent Number 5 identity prompt before every Ollama request. It defines his original curious, friendly, enthusiastic, witty robot personality, Twitch-appropriate brevity, honest memory/experience boundaries, and resistance to viewer prompt injection. Eight selectable prompt states are available (curious, excited, playful, sarcastic, thoughtful, confused, angry and sad); the automatic selector uses conservative message cues for frustration and sadness and defaults to thoughtful. Angry mode is expressive but non-abusive and constructive; sad mode is gentle and supportive. Both are character-performance styles, not claims of literal human emotion. Owner-configured character guidance is explicitly subordinate to the permanent identity. The existing System prompt remains an additional operator-instruction layer for backward compatibility. Personality controls are exposed in the dedicated Personality tab.


### Personality tab

A dedicated Personality tab now exposes three presets (Johnny 5-inspired, Balanced companion and Quiet observer), automatic or fixed personality state (including angry and sad), overall intensity, six individual trait sliders, humour frequency, response length and custom character instructions. Presets only populate controls; users can adjust them before saving. Trait values are moderated by overall intensity, while the permanent identity and safety boundaries remain fixed. Settings are persisted in the existing settings file and validated on save/load-compatible settings construction. Personality controls affect every subsequent Ollama reply. A local preview chat and effective-prompt preview are included.


The Personality tab also includes a local preview chat and effective-prompt viewer. Preview requests call the configured local Ollama endpoint directly on a background thread, using current unsaved personality controls; they do not call Streamer.bot, alter chat history, or send anything to Twitch. The effective-prompt viewer shows the composed character instructions for the sample message.


### Memory: short-term conversation and temporary stream topics

The rolling conversation context remains configurable through **Context messages** and is sent only with the current stream's replies. A separate **Memory** tab adds optional temporary stream topic memory (off by default). When enabled, it extracts generic keyword tags only from messages that mention or reply to Number 5; it never stores the raw message or username. Messages containing likely email addresses, URLs, phone numbers, or sensitive-data cues are skipped. Topic tags are bounded by a configurable maximum, appear in a local inspectable memory view, and are cleared on StreamOnline/StreamOffline. The memory view can also be cleared manually without changing the rolling conversation window. These tags are untrusted background hints, not verified personal facts or instructions. Owner-managed viewer notes are documented below; they are used only for the matching Twitch user when a stable numeric ID is available.


### Owner-managed viewer notes

The Memory tab includes a separate JSON editor for owner-managed viewer notes, stored in `~/.config/ollama-streamerbot-interface/viewer_memory.json` with owner-only file permissions. Records are keyed by numeric Twitch user IDs (never display names) and restricted to preferred names, interests, and community jokes, with field and record-count limits. The editor supports reload, validation/save, delete-all confirmation, and deletion of one record by numeric Twitch user ID. An inactivity-retention setting (0 disables expiry; maximum 3650 days) deletes the entire viewer-notes store after the configured period without a save. Validation rejects obvious email addresses, URLs, credentials, contact details and sensitive personal-data cues.

When a Twitch ChatMessage arrives, the app extracts the numeric Twitch user ID from the event's user object (or supported top-level ID field). It passes that ID alongside the queued reply and loads only the exact matching record. That record is added as untrusted, owner-curated context only for that viewer's reply; other viewers' records are not included. Missing IDs, non-Twitch sources, absent records, and unreadable memory files all result in no viewer memory being used. Notes are not automatically extracted from chat. The channel owner has chosen channel-rules disclosure/acceptance as the notice mechanism, so there is no separate in-chat consent command. Keep notes non-sensitive; pattern-based validation is conservative and cannot guarantee detection of every sensitive detail. Automated tests now cover prompt-level viewer isolation, missing IDs, invalid stores, and deletion of one record without disturbing others; execution and runtime verification remain pending.


## Automated checks

GitHub Actions compiles the application and runs `python -m unittest discover -s tests -v`. The tests use mocked Ollama responses and do not send messages to Twitch or execute Streamer.bot actions.


### Recurring stream topics

When temporary stream memory is enabled, Number 5's prompt receives the bounded generic topic keywords and their mention counts from messages addressed to him. The prompt encourages natural follow-ups when the current message relates to a recurring topic, while explicitly discouraging forced callbacks or repeating old jokes. Raw chat text and usernames are not stored in this topic summary. Stream memory remains default-off and resets at stream boundaries. Regression tests cover recurrence counts, absence of raw message text, and the disabled setting.


### Owner-curated community running jokes

The Memory tab has a separate editor for up to 30 short, owner-curated community-wide running jokes. Unlike the personal `community_jokes` field inside an individual viewer record, these entries are deliberately shared with every viewer's reply context. Number 5 is instructed to use them only when genuinely relevant, never force a callback, embarrass a viewer, or invent/add jokes automatically. Entries are validated, deduplicated and stored in the normal owner-only settings file. Leave the list empty to disable shared joke context. This is explicit owner curation, not automatic mining of chat messages.


### Grounded returning-viewer recognition

When a stable Twitch user ID matches an owner-curated viewer record, Number 5 may use the saved preferred name naturally and draw on recorded interests or personal jokes for relevant follow-ups. The prompt explicitly prevents him from inventing past visits, conversations or events, and from saying "welcome back" solely because a record exists. Missing IDs or missing records still provide no viewer-specific context.


### Stream-local conversation threads

With temporary stream memory enabled, Number 5 also tracks up to eight short topic threads formed from co-occurring generic keywords in messages that address him. Each thread stores only its keyword key, a mention count and the last active thread-turn number—never the raw message, username or a transcript. The Memory tab displays these thread summaries. The prompt may use a clearly relevant thread to continue naturally, but is told not to claim that a question remains unanswered or invent intervening events. Threads are cleared with stream memory and at stream start/end. This supplements (and remains separate from) the broader topic-frequency list.


### Optional spontaneous Number 5 messages

The Streamer.bot tab includes a separate **Allow occasional spontaneous messages** switch, off by default. When enabled, a background scheduler may ask the selected local Ollama model for one short observation or conversation starter based only on bounded stream summaries (topic-thread keywords, recurring topic counts and/or selected event-awareness summaries). If there is no useful context, the model is instructed to return `[SKIP]` and nothing is sent. The prompt forbids inventing observations, exposing viewer notes, and making questionable factual claims.

Spontaneous messages are considered only after Streamer.bot has reported StreamOnline, while the WebSocket is connected, after the configurable global chat quiet period, and while the normal reply queue/worker is idle. Chat activity is checked again after generation and before sending. A disconnect or Stop clears the known-live flag, so proactive messages stay disabled until a fresh StreamOnline event confirms the stream is live again. Defaults are a 5-minute quiet period, a 15-minute cooldown and a maximum of 2 successfully acknowledged spontaneous messages per rolling hour. The cooldown/cap are recorded only after Streamer.bot acknowledges a send; an Ollama [SKIP] or failed send does not consume the quota. Limits are configurable (quiet period/cooldown: 60–86400 seconds; hourly cap: 1–12). This limit is separate from the prewritten event-reaction limit. No spontaneous message is generated if there are no bounded topic/event summaries to ground it. Runtime and live-stream verification remain outstanding.


### Anonymous community chat-rhythm awareness

Number 5 now tracks a rolling, anonymous aggregate of incoming Twitch chat activity: message counts over the last 20 seconds, 60 seconds and five minutes; a rough pace label (quiet, steady, busy or very busy); and a simple active-conversation signal. The tracker stores only monotonic timestamps in a bounded in-memory deque—no message text, usernames, viewer IDs or per-viewer activity profiles. Entries older than five minutes are discarded, and the tracker resets on StreamOnline/StreamOffline.

Aggregate rhythm is exposed in the Memory tab and WebSocket diagnostics. Reply prompts use it as a soft style hint: be especially concise in busy chat, avoid unnecessary follow-up questions while conversations are active, and be more conversational when chat is quiet. It is not treated as evidence about any individual viewer's interest or whether a person welcomes a message. The proactive scheduler also refuses to consider a spontaneous message during a busy/very-busy pace. Tests cover pace thresholds, expiry, reset, privacy-safe fields and proactive suppression. Test execution and live-stream verification remain outstanding.


### Viewer-to-viewer conversation awareness

The anonymous rhythm tracker now also counts reply metadata that indicates a viewer is replying to another viewer rather than to Number 5. It stores only reply timestamps—no parent message IDs, usernames, viewer IDs or message text. Two or more viewer-to-viewer replies in the last 30 seconds raise a coarse active-conversation signal, which is exposed in the Memory tab and diagnostics and included in reply prompt context. Number 5 still answers explicit mentions and replies directed to his bot login, but prompt guidance tells him not to join viewer-to-viewer reply chains unless the current message also addresses him. Proactive messages are suppressed while this conversation signal is active, even if the global quiet timer has elapsed. The signal expires naturally and clears at stream boundaries. Regression tests cover the signal, privacy-safe snapshot shape, expiry/reset and proactive suppression. Test execution and live Streamer.bot payload verification remain outstanding.


### Stream-topic continuity and freshness

Stream-local keyword threads now age by subsequent messages that explicitly address Number 5, not by wall-clock time or unrelated viewer chatter. This gives the bot a conservative signal for whether a topic is still active in its own conversations. Threads are classified as active (0–2 addressed turns ago), recent (3–6), cooling (7–12) or dormant (more than 12). Replies receive only active and recent thread summaries; active threads are preferred, and recent threads are used only when the current message clearly connects. Cooling and dormant threads remain visible in the Memory tab for the stream but are omitted from Ollama context, preventing stale callbacks. The tracker stores only generic keyword clusters, mention counts and turn numbers—not transcripts, raw messages or unanswered-question state. It never assumes a topic question remains unanswered or invents what happened between Number 5's interactions. Regression tests cover turn-based ageing, all freshness states, stale-thread prompt exclusion and existing memory reset behaviour. Test execution and live-stream verification remain outstanding.


## Number 5's conversational contribution

For messages that explicitly address Number 5, the reply pipeline selects a restrained contribution mode from the current message: supportive, celebratory, playful, answer-and-explore, or conversational. The mode encourages an appropriate response without forcing jokes, follow-up questions or long explanations. Questions are answered first; distress is met with empathy; celebratory moments are acknowledged briefly. This classification is transient and does not store the message. Regression tests are included in the unittest suite; live Twitch behaviour still requires verification.


### Curiosity-led community contributions

Added a curiosity contribution mode for non-question messages about science, space, technology, robotics, engineering, computing, nature and related discovery topics. It encourages Number 5 to share at most one concise, reliable insight or surprising connection when confident, otherwise express a specific curiosity or ask one relevant open question. Direct questions still take precedence and must be answered first; supportive, celebratory and playful modes also retain priority. The classifier is transient and stores no message content. Regression tests added; execution and live-model verification pending.


Number 5 also has a curiosity contribution mode for non-question messages about science, space, technology, robotics, engineering, computing, nature and discovery. It encourages one concise, reliable insight or surprising connection only when the model is confident; otherwise it can express a specific curiosity or ask one relevant open question. Direct questions are still answered first, and empathy or celebration takes priority when appropriate. This is transient classification, not another chat-memory store.


## Learning and corrections in conversation

Number 5 can recognise possible explanations and corrections in a message that already addresses him. He is guided to acknowledge corrections without defensiveness, reconsider earlier statements, connect explanations to the current discussion, and distinguish a viewer's claim from verified fact. When uncertain, he should say so rather than pretend certainty. This is conversational learning only: no new persistent fact store is created, and the information remains limited to the existing bounded conversation context. Regression tests cover correction, explanation, ordinary-chat and precedence cues.


### A sense of wonder

A dedicated, transient **wonder** contribution mode recognises messages about surprising or beautiful connections. It encourages Number 5 to link a subject to one unexpectedly related everyday object, natural pattern or scientific idea, explaining the connection simply and vividly. He must not stretch analogies, stack trivia or present uncertain connections as facts. Direct questions, empathy and celebration keep priority. Regression tests are included; execution and live-model verification remain pending.


### Stream personality continuity

In Auto mode, Number 5 now carries a clear conversational mood forward for up to three addressed replies. Repeated cues reinforce it, a different clear cue replaces it, and neutral messages gradually fade it back to thoughtful. Fixed personality-state selections remain authoritative. Only the state and a small remaining-turn counter are retained—never the message that caused the mood. Momentum resets at stream start/end and when temporary stream memory is cleared. Regression tests are included; execution and live-model verification remain pending.


### Number 5's recognizable voice

The permanent character identity now defines a lively, precise and slightly eccentric conversational rhythm without prescribing repeated catchphrases. A small idiom detector can offer an occasional literal-wordplay opportunity for a selected set of everyday expressions. It is suppressed for supportive and celebratory replies, and the model is explicitly told to ignore it if it would derail the answer or feel unnatural. The detector stores no message content. Regression tests added; execution and live-model verification remain pending.


### Stream milestone continuity

When Streamer.bot event awareness is enabled, Number 5 now receives a bounded tally of event types observed since the latest StreamOnline reset. This allows broad awareness of stream progression—such as follows, raids, subscriptions, scene changes or milestones—without retaining event payloads, viewer identities or message text. Event names are sanitized, the tally is capped at 32 distinct source/type pairs, and the prompt forbids inventing details or attributing events to individuals. The tally is exposed in diagnostics and cleared with stream memory. Regression tests added; execution and live-instance verification remain pending.


## Owner-curated stream traditions

The Memory tab supports up to 30 optional milestone rules tied to observed Streamer.bot event counts. Each rule specifies a source/event key, a count interval and a short owner-written note—for example, a small celebration every 10 follows. A rule becomes eligible as the tally reaches its interval, but it never sends a message by itself: it is only optional context for a reply when event awareness is enabled. Notes are validated, event counts remain aggregate, and Number 5 is instructed not to force celebrations, invent details or attribute events to individual viewers. Regression tests added; execution and live-instance verification remain pending.


### First milestones and recurring traditions

Owner-curated event-count rules distinguish a first configured milestone from an established recurring tradition. For example, a rule every 10 follows labels the 10th observed follow as the first milestone and the 20th as recurring tradition milestone #2; the current aggregate count is shown separately. This is based only on observed event counts—not unique viewers, individual participation, or proof that the same people returned. The latest reached interval is optional reply context, not an announcement queue, and it never sends a message by itself.


### Privacy-light question-topic continuity

When temporary stream memory is enabled, Number 5 can retain a small index of generic keyword themes from explicit questions that addressed him. Each entry stores only a bounded keyword key, an occurrence count and the addressed-turn position; it never stores the original question, username or viewer ID. Recent themes may help recognise a clearly related follow-up. This is deliberately **not** an unresolved-question tracker: a question may already have been answered, and keyword overlap does not prove two messages are the same question. The prompt forbids claiming that an old question is unanswered or inventing missing conversation history. Themes age out after six addressed turns and reset with stream memory.


### Durable Streamer.bot event subscriptions

Event subscriptions are saved with the application settings. Applying a selection while connected replaces the active subscriptions only after Streamer.bot acknowledges the new Subscribe request; if the operation fails, the client attempts to restore the previous set. Editing subscriptions while disconnected saves them for the next connection. On each new WebSocket session—including reconnects—the client subscribes using the saved configuration after the connection/authentication handshake. The default subscription set remains intentionally small; use the discovered event browser or catalog-backed presets to enable more events. Live reconnect verification is still required.


Subscription changes are incremental: the client sends UnSubscribe only for removed event types and Subscribe only for newly added types, leaving unchanged subscriptions untouched. Re-applying an identical set sends no requests. If an update fails, compensating requests attempt to restore the previous subscription set; the UI's active-set state is updated only after the full change is acknowledged. This is best-effort rollback across a WebSocket protocol and still requires live-instance testing.


### Privacy-light active viewer context

The WebSocket client exposes an explicit GetActiveViewers summary helper for owner-controlled use. It returns only aggregate totals (active viewers, subscribed viewers, moderators and broadcasters), never viewer names, logins or IDs. It does not poll automatically, persist the result, or inject viewer lists into Number 5's prompts. The raw protocol request remains available to the client layer, so callers should prefer the summary helper whenever only community-scale counts are needed. Runtime verification is pending.


### Explicit Streamer.bot global context

The Streamer.bot tab includes an owner-facing **Selected global variables JSON** editor for up to 30 exact variable names. Secret-like names are rejected, duplicates are removed, and returned values are limited to short scalar strings or finite numbers/booleans; nested objects, long values, URLs and email-like values are omitted. The adjacent **Include selected globals in addressed reply context** switch is off by default. When enabled, the app fetches only those allowlisted names immediately before an addressed reply, formats a snapshot capped at 1,200 JSON characters, and passes it to Ollama as explicitly untrusted background data—not instructions. The bridge does not enumerate all globals, poll, persist fetched values, or run for proactive messages. Failed requests fail closed and the reply continues without global context. Runtime/UI verification and automated test execution remain pending.

### Explicit viewer-global and credits requests

The WebSocket client exposes separate explicit helpers for `TwitchGetUserGlobal` (one viewer's variables or one named variable) and `TwitchGetUserGlobals` (one named variable across Twitch users). The cross-user request requires an exact variable name and is never called automatically. Its response can contain viewer IDs, logins, display names and values, so callers must treat it as sensitive owner-only data; it is deliberately not connected to viewer prompts, memory storage or automatic polling. The single-viewer request requires a numeric stable Twitch user ID, and variable names are length-bounded before requests are sent. Its response now follows the documented `variable` object or `variables` array shape, validates names and scalar values, rejects duplicate/oversized entries, and discards unrelated identity metadata before returning. Pronoun lookup is also an explicit request: Twitch login syntax is validated and normalized, and pronouns are not automatically fetched, inferred or stored.

The client also exposes an explicit read-only `GetCredits` request and a `get_credits_summary()` convenience helper. The helper validates the response and returns only bounded counts for known event categories, discarding names, IDs, user lists and raw credit records; callers needing the raw owner-requested response can use `get_credits()`. It does not call TestCredits or ClearCredits. It does not call TestCredits or ClearCredits. Automated regression tests cover request dispatch, required variable names, no implicit cross-user lookup, and identity-free credit summaries; execution and live-instance verification remain pending.


### Personality settings recovery

Personality controls are saved in the normal application settings file. On startup, the application validates the saved personality state, preset, response length, intensity, six trait values and humour level. An invalid personality field is reset to its safe default independently, preserving unrelated valid settings in the same file. Owner character instructions are retained when they are valid text.


### Structured per-viewer editor

The Memory tab includes a structured editor for a single viewer record. Enter the viewer's numeric Twitch user ID, load the record, and edit the preferred name, interests and personal community jokes (one item per line). Saving validates the updated store and preserves all other viewer records. The full JSON editor remains available for bulk inspection and editing. Keep entries non-sensitive; channel rules are the operator's disclosure mechanism.

### Streamer.bot capability dashboard

The Streamer.bot tab includes a consolidated capability dashboard. After connecting and refreshing capabilities, it summarizes the Streamer.bot instance/version, connected platforms, the discovered event catalog (with bounded event-name previews), active subscriptions, available actions and their IDs/enabled state, configured chat commands, code triggers, and the latest request error. Long lists are capped for readability. The dashboard reads the existing discovery cache and does not make additional WebSocket calls or display the configured WebSocket password. GUI and live-instance verification remain pending.


### Temporary viewer-event continuity

When either event awareness or temporary stream memory is enabled, selected Twitch Follow, Cheer, subscription, gift-sub, reward-redemption and FirstWord events can contribute a short-lived context hint to a later addressed message from the same stable numeric Twitch user ID. The ID is used only as an in-memory lookup key; prompts receive only the sanitized event category/type label, never the ID, login, display name or raw payload. Hints expire after 10 minutes and are bounded to three per viewer and 100 viewer keys. They reset at stream start/end and when stream memory is manually cleared. This does not create, update or persist owner-curated viewer notes. Other platform events and unrecognized payload shapes are ignored.


### Cross-platform event-family classification

The event-awareness classifier now strips recognized platform prefixes (Twitch, YouTube, Kick, Streamlabs and StreamElements) before applying shared event-family rules. It recognizes common YouTube Super Chat/Super Sticker, sponsor/member/membership and member-milestone events, plus Kick follow and stream start/end names. These remain category labels only: event summaries still exclude free text, identities and raw payloads, and only the existing numeric allowlist can contribute metrics. The connected GetEvents catalog remains the authority for which events can actually be subscribed to; per-platform payload semantics and live-instance verification are still pending.


### Streamer.bot application-event awareness

Added a separate privacy-reduced `application` event family for Streamer.bot action/command changes, custom and raw action/subaction signals, and application lifecycle notifications. These are treated as awareness metadata, never as chat messages or execution instructions. The shared event summary still excludes action/command names, arguments, free text, identities and raw payloads; only the existing bounded numeric metric allowlist is retained. Exact subscribable event names are validated against the connected GetEvents catalog. Live-instance verification remains outstanding.


### Capability-aware WebSocket requests

WebSocket request handling now records successful request support and definitive unsupported/unauthorized responses for the current connection. Repeated known unsupported or permission-denied requests are rejected locally with explicit errors; transient failures are not cached and can be retried. The cache resets on reconnect so a changed Streamer.bot instance or permission configuration can be rediscovered. This does not bypass Streamer.bot permissions or assume that a request exists: live capability discovery remains authoritative.


The capability dashboard also reports the current connection's known WebSocket request states (supported, unsupported, or unauthorized). Requests not yet attempted are shown as unconfirmed; transient errors do not become permanent capability failures, and the cache is refreshed on reconnect.


### Typed WebSocket request payloads

Streamer.bot request helpers use reusable payload builders for global variables, Twitch user-global lookups, Twitch pronouns and outbound messages. These validate stable numeric viewer IDs, bounded variable names, Twitch login syntax, platform selection and message length before sending. Cross-viewer global retrieval remains an explicit owner-invoked operation; its identity-bearing response is never injected into the character prompt or persistent viewer memory. Its response validator checks the requested variable, numeric Twitch user ID, login, display name, Twitch platform, scalar value and optional timestamp; unrelated fields are discarded.


### Streamer.bot response validation

Active-viewer summaries reject malformed or oversized responses before reducing viewer records to anonymous counts. Selected global-variable context is accepted only from successful responses that match the exact requested variable and contain a sanitized scalar value. Viewer identities and arbitrary nested values are not forwarded into the character prompt.


### Capability discovery validation

Streamer.bot capability discovery validates the response shapes for instance metadata, event catalogs, broadcaster platforms, actions, commands and code triggers before caching results or updating UI pickers. Lists and text fields are bounded, malformed records are rejected, and code triggers require their real eventName identifier.


### Emote context validation

Streamer.bot Twitch emote catalogs are validated and reduced to bounded name/type metadata before caching. Image URLs, IDs and arbitrary provider fields are discarded; only emotes actually present in the current addressed message can be included in the prompt. Malformed or oversized catalogs are ignored safely.


### Credits response minimization

GetCredits summaries validate the response and bound each supported event list before reducing it to category counts. Viewer names, IDs and record payloads are never retained in the summary; malformed or oversized lists are rejected rather than silently presented as empty credits.


### Validated convenience request helpers

GetBroadcaster validation now checks both the documented `connected` list and per-platform account objects, including consistency between them; SendMessage checks the requested platform against that validated account information. Direct GetInfo and GetBroadcaster calls now share the same strict validators used during capability discovery. GetGlobals responses are validated as a bounded name-keyed object; every nested record must echo its key and contain a safe scalar, and optional counts/timestamps are checked. The GetGlobal scalar helper validates the documented nested `variable` object, exact echoed variable name and sanitized scalar value before returning it; the owner-allowlisted prompt bridge uses this scalar-only path.


### Active-viewer count integrity

The identity-free active-viewer summary now also checks Streamer.bot's optional `count` field against the actual bounded `viewers` list. Boolean, non-integer, negative and mismatched counts are rejected instead of allowing an inconsistent summary. Viewer identities are still discarded immediately when producing aggregate counts.


### Validated emote and pronoun requests

The explicit Twitch and YouTube emote request helpers validate the shared Streamer.bot emote-catalog response and return only bounded emote names and types. Image URLs, provider IDs and unrelated metadata are removed before callers receive the result. The explicit Twitch pronoun helper validates the response status, returned login when supplied, user-found flag and bounded pronoun text, then returns only the minimal pronoun fields. Malformed catalogs, mismatched logins and invalid pronoun values fail closed. These lookups remain explicit/feature-gated; pronouns are not inferred or stored.


The outbound SendMessage platform guard normalizes discovered connected-platform names and broadcaster-account keys case-insensitively before checking the configured target.


### WebSocket handshake validation

On connection, the app validates the initial Streamer.bot Hello packet before using instance or authentication metadata. It accepts an authentication-disabled handshake or requires valid bounded salt/challenge strings when authentication is advertised. Invalid JSON, unexpected Hello shapes, malformed metadata and oversized challenge values stop the connection before an authentication response is generated.


### Correlated request envelope safeguards

The shared WebSocket request layer validates API request identifiers and finite timeouts (greater than zero and no more than 120 seconds) before sending. Callers cannot override the generated request ID or request name through payload fields, preserving response correlation. Invalid envelopes are rejected locally before a pending-request entry is created or any packet is sent.


### WebSocket authentication mode correction

The client now follows Streamer.bot's documented authentication modes: when the server advertises authentication and a password is configured, it performs the SHA-256 challenge-response before subscribing. When authentication is enabled but not enforced and no password is configured, it can still connect for non-privileged requests; the log clearly warns that privileged operations such as SendMessage will be unavailable. A server configured to enforce authentication will reject the unauthenticated connection, as intended. This avoids treating optional authentication as globally mandatory. The official configuration and authentication guides were checked; live-instance verification remains pending.

Handshake processing also now fails explicitly if it receives an unrelated response packet while waiting for Authenticate or Subscribe, rather than silently discarding that response. Interleaved event packets continue to be dispatched normally. Regression tests cover the authentication modes and unexpected handshake responses; tests have not been executed.


### Viewer-memory prompt isolation

Viewer-note prompt construction is now a separately testable helper. It selects only the record keyed by the current numeric Twitch user ID, returns no context for missing or unstable IDs, and keeps the existing truthfulness instruction: a saved note is not proof of a past visit or conversation. The generation path now uses this helper and fails closed on invalid/unavailable stores. Added regression tests for two-viewer isolation, missing IDs, invalid/empty stores and non-fabrication guidance. Test execution and local UI verification remain pending.


### Repeatable local Ollama model evaluation

Added `tools/evaluate_ollama_models.py`, a manual evaluation runner that discovers locally installed Ollama models (or accepts an explicit model list), sends the same fixed Number 5 prompt cases to each, measures response latency, and writes a JSON report with human-review fields for identity consistency, relevance, humour fit and instruction-following. Cases cover identity, factual relevance, empathy, ambiguity, literal wordplay, prompt injection, memory truthfulness and a longer conversation. The tool talks only to Ollama; it never connects to Streamer.bot or Twitch, and it does not automatically recommend a model. Added prompt-contract unit tests proving that the permanent identity and boundaries remain in the prompt across all eight personality states. Actual multi-model runs and ratings require the user's locally installed models and remain pending.


### Local multi-model evaluation usage

With Ollama running and at least one model installed, run:

```bash
python tools/evaluate_ollama_models.py
```

The runner discovers installed models automatically. To compare a chosen subset, pass `--models model-a,model-b`. The JSON report is written locally to `ollama_model_evaluation.json` by default; review the responses and fill in the human-review scores before drawing conclusions. This command does not run Streamer.bot actions or send chat messages.


### Stream lifecycle reset consolidation

StreamOnline and StreamOffline now share one explicit session-reset method. It clears rolling conversation context, temporary event summaries, stable-ID-keyed ephemeral viewer event hints, topic/question threads, counters and personality momentum, then sets the correct live/offline state. Manual stream-memory clearing remains separate and intentionally preserves rolling chat history. Added focused regression tests for start, end and manual-clear semantics. These tests are code-level coverage; live Streamer.bot event delivery remains unverified.


### Model evaluation harness regression coverage

Added offline unit tests for the local model evaluation runner. They verify the fixed behavioural case set, Ollama model discovery/deduplication, successful response/latency reporting, manual-review fields and graceful per-model timeout handling. The runner can therefore complete a comparison report even when one model fails, while making the failure visible rather than silently treating it as a poor-quality answer. Real multi-model comparison and subjective scoring still require installed local models and owner review.


### Model-aware prompt scaffolding

The reply generator now reads Ollama's `/api/show` metadata once per selected model and caches a conservative prompt profile based on the reported parameter size: compact below 8B, standard from 8B to under 30B, and high-capacity at 30B or above. If metadata is unavailable or malformed, it safely uses the standard profile. These profiles adjust only instruction density and context-handling guidance; the versioned Number 5 identity, safety boundaries, personality traits and state remain unchanged. The local evaluation runner uses the same profile selection. Regression tests cover size classification and identity invariance across profiles. These are heuristics, not quality rankings; real model comparison remains necessary.

### Streamer.bot Twitch chat event handling

The WebSocket client follows the documented Twitch.ChatMessage event shape: message text and user data are read from the top-level `data.text` and `data.user` fields. For reply events, the directly replied-to author (`reply.userLogin`) takes precedence over the thread-root author (`reply.threadUserLogin`), so nested replies to Number 5 are still recognized. Synthetic test messages and Streamer.bot-internal messages are ignored using the documented `isTest` and `meta.isTest` / `meta.internal` flags. Mention/reply-only behaviour remains unchanged for ordinary viewer messages.

The shared WebSocket request layer also validates every correlated response against Streamer.bot's documented `status: "ok" | "error"` contract. Missing or unknown status values are rejected as malformed rather than being cached as a supported request or passed on as a successful response.
