[object Object]

### Native Actions — live execution sub-action inspection — December 23, 2026

- [x] Publish bounded step-start and step-finish progress events from the native execution engine.
- [x] Carry progress through the queue's synchronized job record and expose it in queue snapshots only for active work.
- [x] Connect service execution contexts to scheduler progress updates, including nested execution contexts that inherit the observer.
- [x] Show the current sub-action name/type and state in Actions → Pending.
- [x] Keep progress payloads restricted to step ID, type, display name and state; never expose configuration, arguments, variables, provider data or executor details.
- [x] Add engine, scheduler, service integration and dashboard contract regression tests.
- [ ] Execute focused Python tests and browser-check progress while nested and concurrent actions run. Tests remain committed but unexecuted in this remote session.
- [ ] Consider elapsed-time display and periodic refresh after validating polling load. No GitHub Actions.


### Native Actions — live nested execution timing and refresh — December 23, 2026

- [x] Include current action identity and bounded nested execution depth in live progress, without exposing arguments or configuration.
- [x] Calculate total action elapsed time and current sub-action elapsed time from monotonic timestamps in the scheduler snapshot.
- [x] Track progress update age for diagnosing stale progress reports.
- [x] Refresh Actions → Pending every two seconds only while that panel is visible; stop polling when hidden.
- [x] Display current sub-action timing, total action timing and nested depth.
- [x] Add regression coverage for nested progress identity, elapsed-time fields, invalid progress rejection and visible-panel polling lifecycle.
- [ ] Execute focused Python tests and browser-check nested/concurrent progress and polling lifecycle. Tests remain committed but unexecuted in this remote session. No GitHub Actions.
