# Saint Prototypr NR5 — Roadmap

This roadmap tracks the evolution of **saint_prototypr_nr5** into a distinctive, Johnny 5-inspired Twitch chat personality.

The aim is to capture the spirit of Johnny 5—curiosity, enthusiasm, wit and eccentricity—while creating an original character rather than copying film dialogue.

**Project repository:** [Ollama-streamerbot-interface](https://github.com/fabianvdbussche-star/Ollama-streamerbot-interface)  
**Status key:** `[ ]` planned · `[x]` completed

---

## Guiding principles

- Number 5 should feel like a recognizable member of the Twitch community, not a generic assistant.
- His core identity must remain consistent when the user changes Ollama models. The model is his “brain”; the character definition describes who he is.
- Replies should be natural, relevant and concise. Humour should never be forced into every message.
- Keep the existing mention/reply-only behaviour as the default. Any proactive chat behaviour must be optional and rate-limited.
- Make memory transparent and configurable, with controls for retention and privacy.
- Keep Ollama local and use models already installed on the user's machine.

## Phase 1 — Character foundation

- [ ] **Create the permanent Number 5 identity**
  - Define his name, background, purpose, voice and behavioural boundaries.
  - Establish curiosity, friendliness, enthusiasm, wit and a little eccentricity as core traits.
  - Prevent viewers from overriding his core identity through prompt injection.
  - Make it clear that he must not claim real experiences or memories he does not have.
- [ ] **Build a dynamic personality prompt**
  - Combine the permanent identity with configurable traits and conversation context.
  - Keep the identity independent of the selected Ollama model.
  - Keep prompts maintainable and versioned rather than embedding everything in UI code.
- [ ] **Add conversational personality states**
  - Curious — explores topics and asks thoughtful questions.
  - Excited — responds enthusiastically to interesting discoveries.
  - Playful — makes light jokes and observations.
  - Sarcastic — uses occasional cheeky humour without being cruel.
  - Thoughtful — gives considered answers.
  - Confused — admits uncertainty or amusingly asks for clarification.
  - [ ] Define sensible rules for choosing states and avoid erratic tone changes.

## Phase 2 — Personality interface and tuning

- [ ] **Add a dedicated Personality tab** to the application.
- [ ] Add selectable personality presets, starting with a Johnny 5-inspired preset.
- [ ] Add a personality-intensity control.
- [ ] Add individual toggles/sliders for curiosity, humour, enthusiasm, sarcasm, friendliness and eccentricity.
- [ ] Add editable custom character instructions.
- [ ] Add response-length and humour controls.
- [ ] Add a **personality preview chat** so the character can be tested without sending messages to Twitch.
- [ ] Show the effective prompt or a safe preview of the active personality configuration.
- [ ] Save personality settings persistently and validate them when loading.

## Phase 3 — Memory system

- [ ] **Conversation memory**
  - Retain a configurable window of recent messages so replies stay coherent.
  - Define limits and behaviour when the context window fills.
- [ ] **Stream memory**
  - Track useful topics, events and moments during the current stream.
  - Reset stream-specific memory when the stream ends.
- [ ] **Viewer memory**
  - Optionally remember useful, non-sensitive details about regular viewers, such as preferred names, interests and recurring community jokes.
  - Make viewer memory opt-in/configurable, inspectable, editable and deletable.
  - Avoid storing sensitive personal information.
- [ ] **Memory controls**
  - Configure memory features and retention limits.
  - Provide a way to inspect and clear stored memories.
  - Keep persistent viewer memory separate from temporary conversation and stream memory.
- [ ] Test memory isolation so one viewer's private context is not exposed to another viewer.

## Phase 4 — Streamer.bot awareness

- [ ] Expand Streamer.bot event handling so Number 5 can be aware of relevant stream events.
- [ ] Decide which event types should be available to the character (for example stream start/end and selected chat/community events).
- [ ] Convert events into concise, structured context rather than dumping raw event payloads into prompts.
- [ ] Add configurable event reactions and ensure events cannot bypass chat safety or rate limits.
- [ ] Preserve the existing mention/reply-only chat response behaviour unless the user explicitly enables additional behaviour.

## Phase 5 — Community personality and optional proactive behaviour

- [ ] Recognize returning viewers using the configurable viewer-memory system.
- [ ] Build recurring community jokes from appropriate, explicitly retained context.
- [ ] Track ongoing conversation topics across a stream.
- [ ] Optionally allow Number 5 to make spontaneous observations or start conversations.
- [ ] Add strict configurable cooldowns, frequency caps and quiet periods to prevent spam.
- [ ] Provide a master enable/disable switch for proactive messages; keep it off by default.
- [ ] Ensure proactive messages never interrupt or flood active conversations.

## Phase 6 — Model evaluation and quality

- [ ] Test the personality with multiple installed Ollama models.
- [ ] Compare consistency, humour, relevance, response latency and instruction-following.
- [ ] Keep a repeatable set of test prompts and expected behavioural characteristics.
- [ ] Tune prompt construction for different model capabilities without changing Number 5's identity.
- [ ] Test long conversations, ambiguous messages, prompt-injection attempts and model failures.
- [ ] Document recommended settings for models that perform particularly well.

## Phase 7 — Integration, reliability and release

- [ ] Integrate the character, personality controls and memory without regressing existing functionality.
- [ ] Verify stream-start and stream-end lifecycle handling, including memory reset behaviour.
- [ ] Verify reconnects and recovery from Ollama/Streamer.bot outages.
- [ ] Add tests for prompt assembly, personality settings, memory boundaries and event handling.
- [ ] Add clear logs and user-facing error messages without logging private viewer memories unnecessarily.
- [ ] Update the README with setup, configuration, privacy and troubleshooting guidance.

---

## Suggested implementation order

1. Character identity and dynamic prompt.
2. Personality tab, controls and preview chat.
3. Conversation and stream memory.
4. Viewer memory with privacy controls.
5. Streamer.bot event awareness.
6. Community features and optional proactive messages.
7. Model evaluation, testing and documentation.

## Scope notes

- This roadmap is a plan, not a claim that these features are already implemented.
- Keep work within this repository: `fabianvdbussche-star/Ollama-streamerbot-interface`.
- Prefer small, testable changes and update this roadmap as work is completed or priorities change.
