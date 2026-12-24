# Core voice-control sub-action and trigger contract gaps

**Review date:** 2026-12-24  
**Scope:** Two Core voice-control sub-action pages and two Core voice-control trigger pages from the supplied historical reference archive, compared with current `develop` action-definition validation, trigger routing and trigger catalogue.  
**Disposition:** Documentation/source audit only. No voice-control compatibility is claimed.

## Reference contracts reviewed

### Sub-actions

#### Set Voice Control Command

The reference describes a configurable voice-command registry. A command has a friendly name, enabled state, phrase, matching location (Exact, Start or Anywhere), linked action, optional override of the global confidence threshold, and a per-command confidence threshold. A separate voice-control settings surface configures listening lifecycle, auto-start, locale, global confidence threshold, dictation logging and audio input device.

The current native action definition trigger allowlist and trigger catalogue contain no voice-command definition or speech-recognition configuration. The inspected native action execution/service layer exposes no microphone capture, speech-recognition engine, voice-command registry or command-to-action binding. This is not equivalent to a chat command trigger: spoken phrase matching, confidence scores, alternate recognition hypotheses, locale and audio-device lifecycle are absent.

#### Set Voice Control Command State

The reference selects an existing voice command and applies Enabled, Disabled or Toggle. No native voice-command registry or command-state mutation API was identified. Action enabled state and native trigger enabled state are separate concepts and must not be presented as equivalents to voice-command state.

### Triggers

#### Voice Control — Command

The reference trigger selects a configured voice command or Any. Its documented event variables include the full spoken phrase, raw and percentage confidence, alternative phrase text/confidence values, stripped input for Start matching and the recognized command phrase.

No voice event type exists in the current native `EVENT_TRIGGER_TYPES` routing map or native trigger catalogue. The current normalized provider-event router handles chat, follow, subscription, raid, reward redemption and stream lifecycle events; the action-definition trigger types additionally include manual and timer interval. None provides microphone-derived speech events or the reference variable contract.

#### Voice Control — Dictation

The reference exposes a dictation trigger with the same recognition variables and command selection behavior. No native dictation event source, transcript event schema, recognition confidence representation or alternative-hypothesis mapping was identified.

## Required design and safety boundaries

A future provider-independent voice integration would need an explicit optional host capability rather than assuming every deployment has a microphone or speech engine. It must define:

- Permission and operator consent for microphone capture, clear listening/recording indicators, and deterministic stop/shutdown behavior.
- Supported platform adapters and speech engines, locale availability, device selection/hot-switching and engine failure handling.
- Phrase matching semantics for Exact, Start and Anywhere, including punctuation/normalization and the Stop After behavior.
- Confidence scale, global/per-command override precedence, valid ranges and deterministic threshold comparisons.
- Bounded transcript and alternative-hypothesis counts/lengths; privacy-conscious logging and retention.
- Stable command identity, action binding validation, enabled-state mutation authorization, audit and concurrency semantics.
- Event identity/deduplication, event payload bounds and explicit mapping of documented variables into native execution context.
- Tests using synthetic recognition results so routine tests do not require live microphones or platform speech services.

Do not silently enable microphone capture, persist raw dictation by default, or emulate speech commands using chat-message triggers.

## Summary

- **2** Core voice-control sub-action pages reviewed.
- **2** Core voice-control trigger pages reviewed.
- **0** exact native sub-action or trigger matches identified.
- No native voice-command registry, speech engine, microphone input service, dictation event source or voice confidence/alternate-phrase context was found in the inspected source boundaries.
- This is scoped to the current native action/trigger definitions, router and catalogue; it is not a claim about every optional external host integration.

## Evidence inspected

- Historical reference pages: `core/voice-control/set-voice-control-command.md`, `core/voice-control/set-voice-control-command-state.md`, `triggers/core/voice-control/command.md`, `triggers/core/voice-control/dictation.md`, and the archived Core voice-control guide.
- Current `action_definitions.py`, `action_trigger_router.py` and `trigger_catalogue.py` on `develop`.

No runtime source changed and no tests were executed.
