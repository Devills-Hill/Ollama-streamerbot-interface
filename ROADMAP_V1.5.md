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
