# Dashboard asset structure and stylesheet audit

The browser dashboard is served by the Python backend from `web/`. Static assets are exposed read-only under `/assets/`; the handler resolves every requested path beneath `web/assets`, permits CSS and JavaScript only, rejects traversal/symlink escapes, and sets `X-Content-Type-Options: nosniff`.

## Frontend files

- `index.html` — dashboard structure, navigation and workspace markup.
- `assets/css/tokens.css` — shared design tokens; load before component styles.
- `assets/css/app.css` — dashboard shell, workspace components and responsive rules.
- `assets/css/settings-search.css` — sole owner of the search-field dropdown, ranked result rows, button/hover styling, focus states, explicit hidden-state handling and final responsive top-banner geometry; the dropdown is nested in `.header-search`.
- `assets/js/ui-core.js` — shared status/assistive-technology announcements and the keyboard-operable confirmation dialog used for consequential actions.
- `assets/js/event-guidance.js` — Streamer.bot event descriptions and default reaction suggestions.
- `assets/js/settings-search.js` — global settings/workspace search, result ranking, keyboard navigation and direct workspace navigation.
- `assets/js/dashboard-live.js` — live CPU, DRAM and GPU telemetry cards, bounded 30-second history and SVG graph rendering.
- `assets/js/model-manager.js` — model discovery, GGUF downloads, active-model selection and per-model inference overrides.
- `assets/js/event-subscriptions.js` — Streamer.bot event catalogue, subscription/reaction controls, per-event guidance and source-level bulk actions.
- `assets/js/app.js` — dashboard controller, API calls, workspace rendering and feature interactions; delegates telemetry rendering to `dashboard-live.js`.

Scripts are classic scripts and intentionally load in dependency order: shared helpers, event guidance, settings search, then the dashboard controller. The dashboard injects its workspace-navigation callbacks into the independent search module. This preserves the existing global controller contract while allowing further feature modules to be extracted without changing API or DOM contracts. Docker already copies the complete `web/` directory, so no additional image build instruction is required.

## UI-02 stylesheet consolidation record

- The original inline stylesheet has been extracted to `assets/css/app.css`; the token block is isolated in `assets/css/tokens.css`.
- Exact duplicate selector/declaration rules in the same CSS context were removed (11 copies). No differing declaration blocks were merged because the order of the remaining overrides is currently part of the responsive and workspace-specific cascade.
- Current source inventory after exact duplicate removal: 451 flat style rules, 262 distinct selector strings, 91 selector strings with multiple definitions. The most repeated are `#dashboard>.tabs` (14), `.system-nav-group>button` (12), `.workspace-subnav` (11), `.system-nav-group>span` (11), and the desktop main-content shell (8).
- The remaining repeated selector families are mapped to these owners: application shell/sidebar; System workspace grid and intro; shared cards/controls; event selector; header/search/LAN warning; and responsive navigation overrides.
- Full selector-family consolidation is intentionally still open: collapsing variants without a browser baseline risks changing specificity, breakpoint behaviour, and the final winning declaration. The remaining rules are retained in their original order pending visual acceptance.

## UI interaction conventions introduced

- Shared workspace headings, introductory copy, action rows, secondary buttons and visible keyboard focus use common component rules in `app.css`.
- `ui-core.js` exposes status/announcement helpers and a shared native `<dialog>` confirmation surface. It supports Escape/cancel, restores focus through native dialog behaviour, announces its title and consequence text, and gives destructive confirmations a distinct treatment.
- Consequential actions that previously used `window.confirm()` now use the shared confirmation dialog. Typed confirmations remain for high-impact operations such as token rotation, backup restore, model removal and profile/migration changes.
- Previously unnamed visible search/select/JSON/token controls now have explicit accessible names. Manual workspace result/status regions use polite atomic announcements; frequently refreshed service/telemetry values are not all live-announced to avoid noisy screen-reader output.
- Viewer-memory deletion now requires explicit confirmation and explains that associated retained memory is permanently removed.
- Events & reactions provides event/source search, source filtering, enabled-only filtering and source-scoped Listen to all / Stop all actions. Bulk actions are confirmed and modify only On (listening); they do not enable or disable React or alter reaction guidance.

- Dashboard status rendering: ID-addressed status updates use the shared `LocalCastUI.announce` path through the controller helper; event-catalog filter/bulk-action and connection-state updates use the same path. Announcement updates set `role=status`, polite live-region behaviour and atomic output. Rapid model-download progress and GPU telemetry are intentionally not added to this announcement path.

- Follow-up token pass: replace 16 remaining occurrences of existing shared accent, status and surface colour literals with their identical `--ui-*` token references. This preserves the original colour values and all rule order/specificity; differing selector override blocks remain unchanged.

- The announcement helper skips unchanged text to avoid repeating the same state on each dashboard poll. The rapidly refreshed GPU telemetry summary is not a live region; its detailed values remain visible in the Hardware workspace without announcing every polling update.
- Hardware inference mode explains automatic-control locking and CUDA availability. CUDA starts disabled until host hardware detection confirms a supported GPU; disabled Streamer.bot actions identify their disabled state and source.

- The connection-state helper also suppresses announcements when both the status text and tone are unchanged, avoiding repeated “Connected” announcements on the five-second health refresh.


### Settings search CSS ownership follow-up

- Removed the redundant generic dropdown fallback and duplicate unscoped dropdown/button rules. The search feature stylesheet now owns the complete dropdown presentation and hidden state under `.header-search`; ranked result row and focus styling remain in the same feature boundary.
- This is a source-level ownership cleanup only. Responsive/browser appearance and keyboard acceptance remain unverified while testing is postponed.


### December 17, 2026 — Search indexing and top-banner layout correction

- Search text traversal now handles text nodes before reading element-only properties, preventing a runtime exception while indexing workspace copy.
- The authenticated desktop header now has one authoritative fixed 68px top-bar rule, with the content offset matching its exact height so no empty band or overlap is introduced.
- Compact layouts return the header to normal document flow, reveal the brand, and stack the LAN notice and search at full width rather than inheriting the desktop left offset.
- Source changes only; browser, keyboard and responsive acceptance remain postponed.
