# Reference archive content map

Reviewed from the user-supplied `streambot.web-main.zip` on 2026-12-23.

## Documentation inventory

The archive contains 422 Markdown files under `docs/streamerbot/3.api/1.sub-actions/` (421 individual sub-action pages plus the index page), and 455 Markdown files under `docs/streamerbot/3.api/2.triggers/` (454 individual trigger pages plus the index page).

### Sub-action documentation pages by category

| Category | Pages |
|---|---:|
| Twitch | 95 |
| Elgato | 90 |
| Core | 82 |
| Integrations | 45 |
| OBS Studio | 29 |
| Streamlabs Desktop | 16 |
| Kick | 14 |
| Streamer.bot | 13 |
| Meld Studio | 10 |
| YouTube | 9 |
| Speaker.bot | 7 |
| Streamfog | 6 |
| Settings | 4 |
| PolyPop | 1 |

### Trigger documentation pages by category

| Category | Pages |
|---|---:|
| Twitch | 131 |
| Elgato | 128 |
| Integrations | 90 |
| Core | 37 |
| YouTube | 24 |
| Kick | 18 |
| OBS Studio | 9 |
| Meld Studio | 8 |
| Streamlabs Desktop | 7 |
| Custom | 2 |

Counts are documentation-page counts from the archive paths, not claims that each item is implemented, supported by this application, or available through a public provider API.

## Domain and execution source map

The archive's relevant C# domain sources include:

- `src/Streambot.Web.Domain/Definitions/AutomationDefinitions.cs` — internal action, sub-action, trigger and queue records; explicitly not the upstream import/export schema.
- `src/Streambot.Web.Domain/Definitions/ActionDefinitionApplicationService.cs` and `IActionDefinitionRepository.cs` — definition application and repository boundary.
- `src/Streambot.Web.Domain/Execution/ActionExecutionEngine.cs` — currently sequential ordered sub-action execution with unsupported executor fail-stop behavior.
- `src/Streambot.Web.Domain/Execution/SubActionSequenceRunner.cs` — explicit sequence execution and control-flow result handling.
- `src/Streambot.Web.Domain/Execution/CoreControlFlowExecutors.cs` — only Break, Loop Break and Loop Continue are registered in the reviewed Core control-flow factory.
- `src/Streambot.Web.Domain/Execution/ConditionEvaluator.cs`, `ResolvedConditionEvaluator.cs` and `ExecutionFlow.cs` — condition and flow contracts.
- `src/Streambot.Web.Domain/Variables/ExecutionArgumentStack.cs` — per-execution typed CLR argument values.
- `src/Streambot.Web.Domain/Variables/ExecutionVariableContext.cs` and `VariableValue.cs` — execution-scoped variable representations.
- `src/Streambot.Web.Domain/Importing/` — import inspection and envelope decoding; review separately before designing compatibility import.

## UI and operational reference areas

Also present are API request documentation, C# method documentation for action execution and queue control, FAQs covering random/concurrent/conditional/loop sub-actions, and source projects for persistence and execution.

## Interpretation rules

- Documentation catalogue presence is not equivalent to implementation.
- A documentation key is useful traceability metadata, not proof of serialized compatibility.
- Provider-specific sub-actions require capability and permission gates; they must not be presented as universally available.
- The reviewed execution engine is a partial implementation, not a complete parity blueprint. See [Execution engine review](EXECUTION_ENGINE_REVIEW.md).
- Preserve original archive paths in future extracted metadata so every catalogue item can be traced to its source.
