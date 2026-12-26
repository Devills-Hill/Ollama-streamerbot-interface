# Active trigger parity matrix (compressed)

Generated 2026-12-26 from the supplied `streambot.web-main.zip` documentation archive. Scope: 177 active Core, Twitch and OBS Studio trigger reference pages (Core 37, Twitch 131, OBS Studio 9). YAML frontmatter parsed without errors.

`ACTIVE_TRIGGER_PARITY_MATRIX.json.gz` is a gzip-compressed JSON document. Decode/decompress with:

```sh
base64 -d ACTIVE_TRIGGER_PARITY_MATRIX.json.gz.b64 | gzip -d > ACTIVE_TRIGGER_PARITY_MATRIX.json
```

The committed artifact is the gzip binary; rename it to `ACTIVE_TRIGGER_PARITY_MATRIX.json.gz` after checkout. JSON schema version 1 records each page's source ID/path, title, version/removal metadata, parameter names/types/required flags, local variable names/types, common-variable references, and a pending page-level native disposition. `pending_page_level_native_reconciliation` is intentional: source inventory is not a claim of native support. Full descriptions/default examples remain available in the original source archive.

No tests/builds/browser/live checks were run; functionality-first mode remains in effect.
