                "Nested execution budget is invalid.",
            )
            self._append_history_safely(result)
            return result
        owns_budget = not budget_present
        if owns_budget:
            context.metadata.pop("_native_action_stop_requested", None)
            # A root invocation owns its loop-control frames. Never inherit
            # stale frames from a prior/aborted run on a reusable context.
            context.metadata["_native_action_loop_frames"] = []
            budget = ExecutionBudget(
                deadline=started + self.max_seconds,
                max_steps=self.max_steps,
                max_depth=self.max_depth,
            )
            context.metadata[budget_key] = budget
        try:
            if not action_id or action_id in budget.action_stack:
                result = ActionExecutionResult(
                    action_id, ActionExecutionStatus.FAILED, started, time.monotonic(), (),
                    "Nested action cycle detected.",
                )
            elif len(budget.action_stack) >= budget.max_depth:
                result = ActionExecutionResult(
                    action_id, ActionExecutionStatus.FAILED, started, time.monotonic(), (),
                    "Maximum nested action depth exceeded.",
                )
            elif time.monotonic() >= budget.deadline:
                result = ActionExecutionResult(
                    action_id, ActionExecutionStatus.TIMED_OUT, started, time.monotonic(), (),
                    "Execution time limit exceeded.",
                )
            else:
                # Keep the caller's stack frame intact even if an executor or
                # nested extension mutates the shared metadata while running.
                stack_ref = budget.action_stack
                parent_stack = list(stack_ref)
                stack_ref.append(action_id)
                try:
                    status, error = self._run_sequence(
                        action.get("subactions", []), context, cancellation, budget.deadline,
                        budget.counter, records, depth=len(parent_stack),
                    )
                    if not self._valid_execution_budget(budget):
                        status, error = ActionExecutionStatus.FAILED, "Nested execution budget was corrupted."
                    result = ActionExecutionResult(
                        action_id, status, started, time.monotonic(), tuple(records), error,
                    )
                finally:
                    stack_ref[:] = parent_stack
                    budget.action_stack = stack_ref
    
        except Exception:
            # Always return a bounded outcome and release root-owned metadata,
            # even if malformed extension state escapes the step boundary.
            result = ActionExecutionResult(
                action_id, ActionExecutionStatus.FAILED, started, time.monotonic(),
                tuple(records), "Action execution failed unexpectedly.",
            )
        finally:
            if owns_budget:
                context.metadata.pop("_native_action_stop_requested", None)
                context.metadata.pop("_native_action_loop_frames", None)
                context.metadata.pop(budget_key, None)
        self._append_history_safely(result)