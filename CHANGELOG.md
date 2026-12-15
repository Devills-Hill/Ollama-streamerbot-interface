# Release notes

## V1.1 — In development

This release is under development on `develop`. It is not a production release until the V1.1 validation and acceptance checklist in `ROADMAP_V1.1.md` is complete.

### Included changes

- Expanded dashboard settings inventory with per-setting validation, defaults, apply timing and a unified configuration overview.
- Model-specific inference overrides, model-aware hardware recommendations and explicit desired-versus-applied hardware state.
- Safe model management, configuration profiles, import/export, prompt drafts, backup/restore and migration controls.
- Central permissions, persistent emergency stop, Offline Test Mode and a synthetic local OBS scene-change reaction preview in the setup wizard.
- Read-only Streamer.bot command/trigger discovery, capability status and evidence-gated support reporting.
- Privacy-safe aggregate response outcome, latency, system-load and container-memory analytics. GPU and llama-server per-process utilisation are shown as unavailable when the backend cannot read trustworthy telemetry.
- Staged host-side backend updates with a verified pre-update checkpoint, retained previous image, health check, automatic rollback and an explicit `./docker-deploy.sh --recover` path from the stable `main` checkout for interrupted updates.

### Compatibility and upgrade notes

- Existing application settings, viewer records, character data, conversation history and model files are preserved. No update or settings operation removes or recreates persistent volumes.
- Data migrations are additive and are applied only through the explicit migration control after a verified safety checkpoint.
- The application update script replaces only the backend service. It does not pull, stop or recreate llama.cpp, and it does not restart the running bot until the operator explicitly runs the host-side update.
- The legacy global `num_ctx` value remains a model-suitability/compatibility target. The actual llama.cpp server context is controlled separately under System → Hardware/Inference.
- CPU inference mode uses zero GPU layers, but the current Docker deployment still requires its configured NVIDIA container runtime.
- Dashboard authentication mode is deployment-managed through `WEB_AUTH_MODE`; the active LAN/token mode is shown read-only in the dashboard.
- No arbitrary llama-server flags, host shell commands, Docker topology edits, firewall changes or driver installation are exposed through ordinary dashboard settings.

### Validation status

- Development regression tests have been added but have not yet been executed for this V1.1 implementation pass.
- Do not treat this development changelog as release approval. Complete the V1.1 validation checklist before deploying to production.
