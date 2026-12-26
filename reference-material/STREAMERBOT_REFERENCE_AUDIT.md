# Streamer.bot reference archive audit — P3

**Audit resumed:** 2026-12-26  
**Supplied source:** `streambot.web-main.zip` (the accompanying Streamer.bot 1.0.7 application package is supplementary binary evidence, not a substitute for the documentation source).  
**Repository scope:** `Devills-Hill/Ollama-streamerbot-interface`, branch `develop`.

## Source census

| Reference area | Source census | Current review state |
|---|---:|---|
| Core sub-actions | 82 Markdown pages | 82/82 source pages inventoried; 82/82 keys represented in `CORE_SUBACTION_PARITY.md`. This is a source-to-native disposition crosswalk, not proof of serialized/runtime parity. |
| Core triggers | 37 Markdown pages | 37/37 individually reviewed in the existing trigger review sample. |
| Twitch triggers | 131 Markdown pages | Not yet individually reviewed; next trigger-audit slice. |
| OBS Studio triggers | 9 Markdown pages | Not yet individually reviewed; follows Twitch in the active scope. |
| Active trigger scope | 177 pages | 37 reviewed; 140 remain (131 Twitch + 9 OBS). |
| Entire trigger documentation tree | 455 Markdown pages | Includes other provider/integration families outside the current Core + Twitch + OBS active audit scope. |

The archive's `catalogue/v1/sub-actions.core.inventory.json` reports 82 source records. Its semantic extraction is mixed: most records have normalized parameter/variable evidence, while one is explicitly marked WIP and some source pages use body component DSL or prose rather than uniform frontmatter. Preserve unknowns; do not infer missing defaults or runtime behavior.

## Core sub-action crosswalk

The current native parity matrix contains 82 rows matching the 82 Core documentation keys. It records current native analogues and explicit unsupported dispositions. **22 of the 82** currently have no verified native executor mapping (commands, C# execution, MIDI, network, bulk points award, sounds, host system operations and voice control). Rows marked “native analogue” remain unverified against exact upstream serialization and runtime behavior unless the row explicitly says otherwise.

The source inventory's parameters, output variables, source shape, semantic extraction status and upstream documentation URLs must remain the evidence layer. The native matrix is the implementation/disposition layer. Neither alone is a complete compatibility claim.

## Trigger and argument/variable audit boundary

The archive contains a 455-page trigger documentation tree. The existing reviewed sample covers 188 historical records, but that sample is not the active trigger audit: it includes Core, Custom, Elgato and representative integrations. The active scope is Core + Twitch + OBS Studio. Core is complete; Twitch and OBS still require page-level extraction/review.

Trigger payload variables, common-variable dependencies, conditional/dynamic outputs and body-DSL parameters must remain distinct. The trigger contract audit already records that these are heterogeneous and must not be flattened into one assumed schema. The separate variable/argument contract review remains evidence for shared variable and argument behavior; do not treat trigger variables as action arguments or assume all values are always present.

## Next mandatory work

1. Consolidate the Core (37), Twitch (131) and OBS Studio (9) active trigger page inventories into one canonical machine-readable per-page matrix, retaining page/version metadata, parameters, local variables, common-variable references, source links, removed/WIP state and explicit unknowns.
2. Reconcile each trigger family against current normalized event contracts, provider subscriptions, trigger definitions, router and editor; preserve unsupported/partial dispositions.
3. Reconcile Core sub-action parameter/output-variable contracts against current definition schemas, executor registrations and editor builders; close the 22 unverified mappings only where safe, supported capability boundaries exist.
4. Map action argument/variable scoping and common-variable dependencies without conflating them with trigger-local outputs.
5. Update the V2.0 roadmap and feature status after each bounded package. Keep P3 ahead of P4–P6.

**Verification:** no tests, builds, browser checks or live-provider checks were run. Owner-directed functionality-first mode remains in effect; all implementation/contract conclusions remain unaccepted until the later verification phase.
