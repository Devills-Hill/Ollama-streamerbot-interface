# Native Actions reference audit

**Reviewed:** 2026-12-23  
**Reference supplied:** `streambot.web-main.zip`  
**Purpose:** Transfer useful research and architecture findings into this project without importing an unverified implementation wholesale.

## Executive findings

The supplied reference is valuable primarily as a **research and domain-design baseline**. It contains a large documentation snapshot, manually normalized catalogues, contract audits, a feature register, and an early domain/persistence/execution implementation.

It is not evidence of complete 1:1 compatibility. Its own documentation explicitly distinguishes source-page inventory from semantic extraction, documentation metadata from serialized import formats, and implementation from behavioral verification.

## Catalogue and research work worth carrying forward

The reference archive records:

- 422 sub-action documentation pages across all categories, including 82 Core pages.
- 455 trigger documentation pages across all categories, including 37 Core pages.
- A machine-readable inventory of all 82 Core sub-action pages. Each record retains source path, title, description, documentation version, source shape, parameter extraction evidence, output-variable names, C# method metadata, upstream URL, and semantic-extraction status.
- A reviewed trigger sample containing 188 records, including all 37 Core trigger pages. The reviewed sample also contains historical/deferred categories; those must not be treated as active scope.
- A feature register of 1,365 documentation pages, with explicit scope classification. Its active scope is Core, Twitch and OBS Studio; other integrations and host/device capabilities are deferred.
- Contract audits describing gaps and extraction rules.

The reference catalogue is not a runtime schema. Parameter labels and control types are editor/documentation metadata; they do not establish serialized property names, runtime IDs, defaults applied at execution, or exact behavior. The source notes that parameters can appear in both YAML frontmatter and body component DSL. Any future extractor must inspect both and preserve source spelling, ordering, defaults, required flags, descriptions, source locations and warnings.

## Domain and execution architecture observed

The reference implementation separates domain services from persistence and UI concerns:

- An action-definition application service owns get/list/save/delete and delegates execution.
- A repository abstraction isolates persistence; the supplied SQLite repository stores internal action-definition JSON and explicitly says it is not an upstream export DTO.
- An execution context separates action identity from running-instance identity and carries queue, trigger and event metadata.
- Argument values are held separately from event/variable context. The reference deliberately avoids asserting upstream case-sensitivity, precedence or collision behavior while those contracts remain unverified.
- Sub-action execution is keyed by documentation key and delegated to registered executors.
- Execution results carry explicit status, flow, per-step records and failure/unsupported metadata.
- Cancellation is propagated through asynchronous execution APIs.

### Important limitations in the supplied execution code

The supplied `ActionExecutionEngine` executes enabled sub-actions in configured order and stops/continues based on explicit flow results. Its own class documentation says it does **not** schedule queues, create nested-action contexts or interpret loop semantics.

The separate `SubActionSequenceRunner` can run an explicitly supplied sequence and recognizes break/continue signals only when the caller identifies a loop-body boundary. It does not itself implement loop constructs or own their condition evaluation.

The application execution service applies an enabled gate and records invocation timing, but its own documentation leaves queue scheduling, trigger dispatch and durable execution history to future layers.

Therefore this code is useful as a pattern for executor contracts, explicit flow outcomes, cancellation and result records. It must not be mistaken for a complete action runtime or copied as if it already supplies queue, loop, nested invocation, trigger matching, history or concurrency parity.

## Transfer decisions for this project

1. Keep the existing native action-definition store and authenticated API as the authoritative implementation here.
2. Use the reference's catalogue evidence to replace the small hard-coded editor palette with a versioned, searchable, categorized metadata catalogue.
3. Preserve provenance on each catalogue entry: documentation key, source path, upstream URL, category, parameter schema, output-variable metadata and extraction confidence/status.
4. Distinguish **documented**, **implemented**, **behaviorally verified** and **compatible** states. Catalogue presence must never imply execution support.
5. Keep arbitrary code execution out of scope unless a separately reviewed isolation and permission design is approved. A documentation page describing code execution is not permission to execute imported code.
6. Implement execution only behind the project's existing safety gates: emergency stop, global and feature permissions, stream/session generation, destination interlocks, bounded work and explicit capability checks.
7. Do not copy reference-repository implementation files wholesale. Reimplement the useful contracts in the existing Python runtime and retain source attribution for derived catalogue metadata.

## Next implementation sequence

- [ ] Extract the active Core/Twitch/OBS sub-action and trigger catalogue metadata into a versioned local reference catalogue; keep unreviewed/deferred records excluded from active choices.
- [ ] Build the categorized searchable palette and schema-driven parameter forms from that catalogue.
- [ ] Extend native definitions with stable documentation keys and validated typed parameters without treating docs as serialized import contracts.
- [ ] Design a native execution context, executor registry, explicit flow/result model and cancellation contract.
- [ ] Add queue scheduling, nested invocation, loop/branch ownership, variable/argument scope and history as separate tested layers.
- [ ] Verify semantics against source documentation and controlled fixtures before claiming compatibility or enabling public side effects.

## Verification status

This is a source review of the supplied ZIP. No code from the reference archive has been executed, no behavioral compatibility has been established, and no tests from either project were run as part of this audit.
