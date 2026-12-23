"""Runtime-owned bridge from saved action definitions to bounded execution queues.

No executors are installed here. Definitions can be scheduled and inspected, but
unsupported side effects remain fail-closed until separately reviewed executors
are registered by the runtime.
"""
from __future__ import annotations

import threading
from typing import Any, Callable, Mapping

from action_definitions import ActionDefinitionStore
from action_execution import ActionExecutionEngine, ExecutionContext, SubActionExecutorRegistry
from action_history import ActionExecutionHistoryStore
from action_queue import ActionQueueScheduler, QueueSchedulerError


class NativeActionService:
    def __init__(
        self,
        definitions: ActionDefinitionStore,
        history: ActionExecutionHistoryStore,
        *,
        scheduler: ActionQueueScheduler | None = None,
        executors: SubActionExecutorRegistry | None = None,
    ) -> None:
        if not callable(getattr(definitions, "snapshot", None)):
            raise ValueError("A native action definition store is required.")
        if not callable(getattr(history, "append", None)):
            raise ValueError("A native action history store is required.")
        self.definitions = definitions
        self.history = history
        self.scheduler = scheduler or ActionQueueScheduler()
        self.executors = executors or SubActionExecutorRegistry()
        self.engine = ActionExecutionEngine(self.executors, history_store=self.history)

    def submit(
        self,
        action_id: str,
        *,
        safety_check: Callable[[], bool],
        context: ExecutionContext | None = None,
    ) -> str:
        if not isinstance(action_id, str) or not action_id or len(action_id) > 128:
            raise ValueError("A valid native action id is required.")
        if not callable(safety_check):
            raise ValueError("A runtime safety check is required.")
        if safety_check() is not True:
            raise PermissionError("Runtime safety interlocks do not permit action execution.")
        document = self.definitions.snapshot()
        action = next((item for item in document["actions"] if item["id"] == action_id), None)
        if action is None:
            raise KeyError("Native action was not found.")
        if action.get("enabled") is not True or action.get("options", {}).get("enabled") is not True:
            raise PermissionError("Native action is disabled.")
        queue_id = action.get("options", {}).get("queue") or "default"
        frozen_context = context or ExecutionContext()
        if not isinstance(frozen_context, ExecutionContext):
            raise ValueError("A valid execution context is required.")

        def run(cancellation: threading.Event) -> Any:
            if safety_check() is not True:
                raise PermissionError("Runtime safety interlocks changed before execution.")
            return self.engine.execute(action, context=frozen_context, cancellation=cancellation)

        return self.scheduler.submit(action_id, run, queue_id=queue_id)

    def snapshot(self) -> dict[str, Any]:
        return self.scheduler.snapshot()

    def cancel(self, job_id: str) -> bool:
        return self.scheduler.cancel(job_id)
