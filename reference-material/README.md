# Reference material

This directory is the repository home for research material supplied to guide the native Actions implementation.

## Source archive

- Original user-supplied archive: `streambot.web-main.zip` (51,457,291 bytes; reviewed on 2026-12-23).
- The original ZIP is **not** stored byte-for-byte in this repository yet. The available repository file-writing path supports UTF-8 content; do not mistake the curated files below for a complete copy of the ZIP.

## Curated material already preserved in this repository

- `../docs/NATIVE_ACTIONS_REFERENCE_AUDIT.md` — architecture findings, limitations, transfer decisions and implementation sequence.
- `../data/reference/sub_actions.core.index.json` — the 82-entry Core sub-action documentation index.

## Source areas reviewed

The supplied archive includes the reference project's roadmap and later-work notes; documentation on architecture, feature scope, API capability/contract audits, compatibility, import/export, variables, triggers, sub-actions and UI design; Core sub-action and trigger catalogues; and domain/persistence/execution source code.

## Usage rules

1. Treat this material as reference, not as proof of behavioral compatibility.
2. Preserve source paths, documentation keys and provenance when extracting metadata.
3. Distinguish documented, implemented, behaviorally verified and compatible states.
4. Do not copy incomplete runtime code wholesale. Reimplement reviewed contracts in this project and keep its safety gates authoritative.
5. Never infer serialized fields, defaults or execution semantics from UI labels alone.
6. Do not import arbitrary code as executable behavior.


## Expanded reference indexes

- `ARCHIVE_CONTENT_MAP.md` records the full documentation inventory counts and category breakdowns, plus key domain/execution source paths.
- `EXECUTION_ENGINE_REVIEW.md` records what the inspected reference execution code implements and, importantly, what it does not implement.
