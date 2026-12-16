# LocalCast AI — UI Roadmap

**Branch:** `develop`  
**Scope:** Dashboard, login, navigation, workspace layouts, visual design, accessibility and responsive behaviour.  
**Working method:** Complete these items one at a time, in order unless a dependency or newly discovered issue justifies a change. Keep changes on `develop`. Do not use GitHub Actions. Do not mark an item complete until its implementation and relevant acceptance checks are complete.

## Principles

- Preserve existing functionality, backend contracts, routes, setting names and element IDs unless a deliberate migration is documented.
- Keep the existing LocalCast AI visual identity; use Open WebUI v0.11.0 only as broad layout and usability inspiration, not as branding or copied implementation.
- Prefer consistent, calm, information-dense layouts over decorative elements.
- Make important actions, state and safety consequences clear. Avoid floating status bars and unnecessary persistent overlays.
- Keep user changes explicit; do not introduce automatic restarts or implicit destructive actions.
- Make each step small enough to review and accept before moving to the next.

## Ordered work

### UI-01 — Establish a visual baseline and design tokens
- [x] Record a source-level baseline for the login, shared shell, navigation and all 32 workspace panels, including existing responsive breakpoints and interaction hooks.
- [ ] Capture and visually verify login, shared shell, navigation and all 32 workspaces at desktop, tablet and mobile widths; this requires operator/browser acceptance.
- [x] Identify the existing colours, typography, spacing, radii, borders, shadows, surface levels, focus styles and control sizes from the source baseline.
- [x] Define a foundational shared set of CSS custom properties for the current palette, typography, spacing scale, radii, focus treatment, shadows and content width; apply them to foundational theme rules without changing their sampled values.
- [x] Record component-level baseline rules before changing individual workspaces: shared shell/sidebar, workspace cards, form controls, primary/secondary buttons, focus states and responsive navigation.

- **Acceptance:** Source baseline and component rules are documented and foundational tokens are in place. Final visual-equivalence acceptance remains open until desktop/tablet/mobile browser review confirms no unintended changes.

### UI-02 — Consolidate the stylesheet
- [ ] Audit the approximately 46 KB inline stylesheet and map repeated/overridden selectors to their owning components.
- [ ] Consolidate repeated rules into one authoritative definition per component/state; remove superseded overrides and obsolete styles.
- [ ] Replace repeated hard-coded design values with UI-01 tokens where appropriate.
- [ ] Preserve responsive breakpoints, state selectors and intentional workspace-specific exceptions.
- **Acceptance:** No unexplained duplicate override chains remain; all 32 workspaces retain their established layout and interaction states.

### UI-03 — Split the monolithic page into maintainable assets
- [ ] Move CSS into appropriately named static stylesheet file(s).
- [ ] Move JavaScript into maintainable static module/file boundaries, starting with shared helpers and workspace-specific behaviour.
- [ ] Keep Flask/static asset paths and deployment packaging correct.
- [ ] Preserve DOM IDs, data attributes, API routes, event wiring, settings contracts and load order.
- [ ] Document the asset structure for future contributors.
- **Acceptance:** The page is materially easier to navigate and maintain; assets load in the packaged Docker deployment; no feature or API behaviour is lost.

### UI-04 — Standardise the shared workspace shell
- [ ] Define consistent workspace title, short description, optional context/status and content-start spacing.
- [ ] Standardise cards, section headings, spacing, grids, form rows and responsive stacking.
- [ ] Standardise primary/secondary action placement and button hierarchy.
- [ ] Standardise empty, loading, success, warning and error states.
- [ ] Standardise destructive-action confirmation and explain consequences before execution.
- **Acceptance:** Shared patterns look and behave consistently across all workspaces without flattening genuinely different workflows.

### UI-05 — Improve Events & reactions catalog navigation
- [ ] Add search across event names and source names.
- [ ] Add source filtering and clear source-level grouping.
- [ ] Add source-scoped bulk enable/disable actions with clear scope and confirmation where appropriate.
- [ ] Keep individual On (listen) and React (AI response) controls distinct; React remains dependent on On.
- [ ] Preserve per-event guidance and explicit opt-in; bulk actions must never silently enable AI reactions.
- [ ] Keep the interface responsive and usable with the full Streamer.bot event catalog.
- **Acceptance:** Users can quickly find and manage events; bulk operations are predictable, scoped and do not override reaction preferences unexpectedly.

### UI-06 — Accessibility and interaction audit
- [ ] Audit all form controls for persistent visible labels and meaningful accessible names.
- [ ] Check keyboard-only navigation, logical focus order, visible focus, dialogs/popovers and keyboard activation.
- [ ] Ensure dynamic status, validation, loading and result messages are announced appropriately to assistive technology.
- [ ] Check text, control and focus contrast; do not rely on colour alone to convey state.
- [ ] Ensure disabled controls explain why they are unavailable; tooltips are supplementary, not the only source of essential information.
- [ ] Check semantic heading hierarchy, landmarks, tables and button/link roles.
- **Acceptance:** All important workflows can be completed by keyboard; controls and changing states have usable accessible names/announcements; contrast issues are resolved or documented.

### UI-07 — Information architecture and navigation clarity
- [ ] Review all navigation labels against the actual destination and user task.
- [ ] Group related destinations consistently and reduce ambiguous or overlapping names.
- [ ] Review workspace introductions and contextual navigation so users can understand where they are and what belongs there.
- [ ] Reduce unnecessary scrolling and duplicated explanations in long System and Memory workspaces.
- [ ] Keep navigation usable on narrow screens without reintroducing a floating status bar.
- **Acceptance:** Users can predict where a task lives, current location is clear, and long workspaces are easier to scan.

### UI-08 — Responsive and visual acceptance pass
- [ ] Inspect login and every workspace at representative desktop, tablet and mobile viewport sizes.
- [ ] Check long labels, large event catalogs, wide tables, multi-column forms, nested cards and action rows.
- [ ] Inspect empty, loading, success, warning, validation and error states.
- [ ] Check text zoom/reflow, overflow, sticky/fixed elements and touch target sizing.
- [ ] Record and fix visual regressions found during the pass.
- **Acceptance:** No clipped/overlapping controls or unintended horizontal scrolling at supported widths; primary workflows remain usable at each viewport.

### UI-09 — Final consistency and regression review
- [ ] Revisit all 32 workspace destinations against the shared design rules.
- [ ] Check navigation-to-panel mapping, duplicate IDs, stale selectors, console/runtime errors and asset loading.
- [ ] Run the relevant existing UI contract tests and broader project regression checks when explicitly authorised.
- [ ] Record remaining intentional exceptions and deferred polish.
- **Acceptance:** UI roadmap items are either accepted or explicitly deferred with reasons; no known regressions are left undocumented.

## UI-01 baseline and token notes

- Source baseline: the login uses a centred access panel; the authenticated desktop shell uses a fixed left navigation rail with the workspace content offset to its right; tablet/mobile switch to horizontal, wrapping navigation and a full-width content area. The dashboard has 32 workspace panels and matching navigation destinations.
- Shared theme baseline: dark navy page (`#090e18`), layered blue/navy surfaces (`#172234`, `#1c2b40`, `#0d1726`), cool blue-grey borders, near-white primary text (`#edf3ff`), muted blue-grey secondary text (`#9eafc5`), teal/blue accents (`#65d8d0`, `#3977d4`), 11–18px common radii, and restrained card/focus shadows. Typography is Inter with system fallbacks.
- Core geometry baseline: main content max-width 1180px; standard page inset 22px; workspace card padding 22px; controls use 11px vertical / 13px horizontal padding; common spacing steps are 4, 8, 12, 16 and 22px. Compact cards commonly use 12px radii; primary workspace cards use 18px.
- Control baseline: dark inset input surface, 11px control radius, cool-blue border, teal focus border/ring; primary buttons use a blue gradient, secondary buttons use slate surfaces; checkboxes retain native accent-colour styling and 17px dimensions.
- Responsive source breakpoints include 860px for the sidebar-to-compact-navigation transition, 850px for the System workspace grid, 700px for event/control density and 640px/520px for narrower layouts. Workspace-specific breakpoints remain intentional until the consolidation pass.
- Foundational tokens are defined near the start of the LocalCast AI theme in `web/index.html` (`--ui-*`). Their initial values are sampled from existing declarations; no palette redesign is part of UI-01. Core typography, page background, content width, primary card geometry, control padding, compact preformatted surface radius and focus treatment now consume tokens. Workspace-specific declarations remain untouched pending later work.
- Component baseline rules: workspace cards use layered surfaces and borders; controls use dark inset fields and a visible focus ring; primary actions use blue gradients while secondary actions use subdued slate surfaces; navigation uses a distinct active state; disabled controls reduce opacity and block interaction; responsive navigation changes form rather than disappearing.
- Visual screenshots and live interaction checks have not been performed. The source-level baseline is not a substitute for browser acceptance; do not mark UI-01 complete until the remaining visual review is done.

## Review notes

- Initial source inspection found 32 navigation destinations, each mapped to one workspace panel, and no duplicate element IDs.
- The inline stylesheet was approximately 46 KB and contained extensive repeated selector overrides; some shared sidebar selectors appeared up to 15 times.
- The dashboard HTML file was approximately 288 KB at the time of review.
- These are source-inspection observations, not browser-verified visual findings. Baseline screenshots and live responsive acceptance are still required.
- The existing project roadmaps remain the high-level product plans. This file is the dedicated, ordered UI implementation plan.

## Change log

- **2026-12-17:** Created the dedicated UI roadmap from the whole-dashboard source review. No UI roadmap item is marked complete by this creation.

- **2026-12-17:** UI-01 started. Recorded the source-level shell/workspace/component baseline and introduced foundational `--ui-*` tokens using existing theme values. Desktop/tablet/mobile visual capture and no-regression acceptance remain open; no tests, builds or browser checks were run.

- **2026-12-17:** Extended UI-01 token use to shared content geometry and core control/card primitives; documented concrete baseline values. Browser review is still outstanding, so UI-01 remains in progress.
