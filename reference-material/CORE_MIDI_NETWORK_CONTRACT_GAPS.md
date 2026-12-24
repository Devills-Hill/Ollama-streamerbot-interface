# Core MIDI and network I/O contract gaps

**Reference snapshot:** user-supplied `streambot.web-main.zip`, reviewed 2026-12-23.  
**Repository baseline:** `develop`, reviewed 2026-12-24.  
**Scope:** 5 Core sub-action pages: MIDI Control Change, Generic MIDI Event, MIDI Note On, Fetch URL and UDP Broadcast.

## MIDI output

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `midi/control-change` | Send a Control Change message to a configured MIDI device, with name, optional channel broadcast, controller and value. Device-learn support is exposed in the reference UI. | No MIDI device registry, output transport or native MIDI executor was identified in the inspected action definition allowlist/service registry. Unsupported. |
| `midi/generic-event` | Send NoteOn, NoteOff, ControlChange, PatchChange, ChannelAfterTouch or PitchWheelChange, with optional channel broadcast, Data1/Data2 and Ignore NoteOff behavior. | No MIDI transport, event-type mapping, device capability model or NoteOff filtering exists in the inspected native action boundary. Unsupported. |
| `midi/note-on` | Send Note On to a configured device, optionally hold for a duration and send Note Off afterward. | No MIDI output service, device selection or paired NoteOff lifecycle exists in the inspected native action boundary. Unsupported. |

A future MIDI implementation needs an explicit device discovery/selection model, platform adapter, channel and data-byte validation per message type, hot-unplug behavior, send-result semantics and bounded device-operation timeouts. Note On with automatic Note Off must guarantee cleanup on cancellation, timeout, device failure and application shutdown. Device-learn is an interactive configuration workflow, not a runtime action parameter that can be silently emulated.

## Network I/O

| Reference entry | Documented contract | Current native disposition |
|---|---|---|
| `network/fetch-url` | Perform GET only; configurable URL, output variable, optional JSON parsing into dotted child variables and optional custom headers. | The inspected native action schema/service registry has no general-purpose HTTP-fetch action. Existing Twitch-specific HTTP clients are provider-scoped and are not a generic URL-fetch equivalent. Unsupported. |
| `network/udp-broadcast` | Send caller-provided text/structured payload to a UDP port. The reference does not expose a destination host in this page's parameter schema. | No generic UDP broadcast executor or destination/authorization contract was identified in the inspected native action boundary. Unsupported. |

### Network safety requirements

A generic fetch action must not become an SSRF primitive. Before implementation, define:
- Allowed URL schemes, hostnames, ports and destination address ranges; reject loopback, link-local, private and metadata destinations unless explicitly granted.
- DNS resolution and connection pinning/revalidation to resist DNS rebinding; validate every redirect or disable redirects.
- Header name/value grammar, credential redaction and restrictions on forwarding sensitive headers across origins.
- Connect/read/total deadlines, bounded response bytes, bounded JSON nesting/property count, and response closure on every path.
- Content-type and decoding behavior, duplicate-key policy, malformed JSON handling and deterministic variable flattening for arrays, nulls and nested objects.
- Explicit authorization/capability grants and auditable access policy; no ambient access to local services.

The reference UDP page specifies a port and payload but no destination address. That omission must be resolved rather than assuming broadcast-to-all interfaces or inventing a host default. UDP has no delivery acknowledgement; the native result contract must distinguish a local send attempt from confirmed remote receipt. Limit payload size and rate, define interface/destination selection and require explicit network capability authorization.

## Summary

- Reference pages reviewed in this slice: **5**.
- Exact behavioral matches: **0**.
- Partial native matches: **0**.
- Provider-specific Twitch HTTP functionality is not a generic URL-fetch capability.
- MIDI output and generic UDP/HTTP networking remain unsupported in the inspected native action registry.

This is a bounded documentation/source review of the historical archive and current native action boundaries, not runtime acceptance. No runtime code changed and no tests were run.
