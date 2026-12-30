from __future__ import annotations

import threading
import time
import unittest

from action_execution import (
    ActionExecutionEngine, ActionExecutionStatus, ExecutionContext,
    StepExecutionOutcome, StepExecutionStatus, SubActionExecutorRegistry,
    register_core_scope_executors,
)
from execution_variables import ExecutionVariableScope
from action_definitions import _ALLOWED_SUBACTION_TYPES


def action(steps, *, enabled=True):
    return {
        "id": "test-action", "enabled": enabled,
        "options": {"enabled": enabled}, "subactions": steps,
    }


def step(step_id, step_type, config=None, *, enabled=True, children=None):
    item = {"id": step_id, "type": step_type, "enabled": enabled, "config": config or {}}
    if children is not None:
        item["children"] = children
    return item


class NativeActionExecutionContractTests(unittest.TestCase):
    def test_core_executor_registry_builds_without_stale_or_duplicate_entries(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        supported = registry.supported_types()
        self.assertIn("core.arguments.to-variable", supported)
        self.assertIn("core.variables.delete", supported)
        self.assertEqual(len(supported), len(set(supported)))
        self.assertTrue(
            set(supported).issubset(_ALLOWED_SUBACTION_TYPES),
            f"Core executors missing from the action definition allowlist: {sorted(set(supported) - _ALLOWED_SUBACTION_TYPES)}",
        )
    def test_execution_budget_rejects_non_finite_and_unrepresentable_values(self):
        invalid_values = (
            ("nan", float("nan")),
            ("positive_infinity", float("inf")),
            ("negative_infinity", float("-inf")),
            ("zero", 0),
            ("negative", -1),
            ("fractional_over_limit", 60.1),
            ("boolean", True),
            ("text", "1"),
            ("oversized_integer", 10 ** 10000),
        )
        for label, value in invalid_values:
            with self.subTest(max_seconds=label):
                with self.assertRaises(ValueError):
                    ActionExecutionEngine(SubActionExecutorRegistry(), max_seconds=value)


    def test_child_context_isolates_nested_control_flow_state_and_shares_budget(self):
        from action_execution import ExecutionBudget

        budget = ExecutionBudget(deadline=time.monotonic() + 10, max_steps=20, max_depth=5)
        parent_frames = [{"signal": None}]
        parent = ExecutionContext(metadata={
            "_native_action_execution_budget": budget,
            "_native_action_loop_frames": parent_frames,
            "_native_action_stop_requested": False,
            "_native_action_progress": lambda _event: None,
        })
        child = parent.child()

        self.assertIs(child.metadata["_native_action_execution_budget"], budget)
        self.assertIs(child.metadata["_native_action_progress"], parent.metadata["_native_action_progress"])
        self.assertEqual(child.metadata["_native_action_loop_frames"], [])
        self.assertIsNot(child.metadata["_native_action_loop_frames"], parent_frames)
        child.metadata["_native_action_loop_frames"].append({"signal": "break"})
        child.metadata["_native_action_stop_requested"] = True

        self.assertEqual(parent_frames, [{"signal": None}])
        self.assertIs(parent.metadata["_native_action_stop_requested"], False)

    def test_unexpected_executor_error_does_not_expose_exception_class(self):
        registry = SubActionExecutorRegistry()
        def fail_with_sensitive_type(_config, _context, _cancellation):
            raise RuntimeError("private provider response")
        registry.register("sensitive_failure", fail_with_sensitive_type)
        result = ActionExecutionEngine(registry).execute(
            action([step("run", "sensitive_failure")]),
        )
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "Action execution failed unexpectedly.")
        self.assertNotIn("RuntimeError", result.error)
        self.assertNotIn("private provider response", result.error)

    def test_root_execution_cleans_owned_metadata_after_unexpected_failure(self):
        class ExplodingSteps(list):
            def __iter__(self):
                raise RuntimeError("unexpected iteration failure")

        context = ExecutionContext()
        definition = action([])
        definition["subactions"] = ExplodingSteps()

        result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
            definition, context=context,
        )

        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "Action execution failed unexpectedly.")
        self.assertNotIn("_native_action_execution_budget", context.metadata)
        self.assertNotIn("_native_action_stop_requested", context.metadata)

    def test_engine_restores_nested_action_stack_after_executor_mutation(self):
        from action_execution import ExecutionBudget

        registry = SubActionExecutorRegistry()
        observed = []
        def corrupt_stack(_config, context, _cancel):
            budget = context.metadata["_native_action_execution_budget"]
            budget.action_stack.clear()
            budget.action_stack.append("injected")
            observed.append(True)
        registry.register("mutate_stack", corrupt_stack)
        engine = ActionExecutionEngine(registry)
        budget = ExecutionBudget(time.monotonic() + 10, 10, 4)
        budget.action_stack.append("parent")
        context = ExecutionContext(metadata={"_native_action_execution_budget": budget})

        result = engine.execute(action([step("run", "mutate_stack")]), context=context)

        self.assertEqual(result.status, ActionExecutionStatus.FAILED, msg=f"result={result!r}; observed={observed!r}; stack={budget.action_stack!r}")
        self.assertEqual(result.error, "Nested execution budget was corrupted.")
        self.assertEqual(budget.action_stack, ["parent"])
        self.assertIs(budget.action_stack, context.metadata["_native_action_execution_budget"].action_stack)
        self.assertEqual(observed, [True])

    def test_engine_rejects_corrupted_inherited_execution_budgets(self):
        from action_execution import ExecutionBudget

        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(True))
        engine = ActionExecutionEngine(registry)
        corruptions = (
            lambda budget: setattr(budget, "deadline", float("nan")),
            lambda budget: setattr(budget, "deadline", 10 ** 10000),
            lambda budget: setattr(budget, "max_steps", True),
            lambda budget: setattr(budget, "max_depth", 0),
            lambda budget: budget.counter.__setitem__(0, -1),
            lambda budget: budget.action_stack.append(object()),
        )
        for corrupt in corruptions:
            with self.subTest(corrupt=corrupt):
                budget = ExecutionBudget(time.monotonic() + 10, 10, 4)
                corrupt(budget)
                result = engine.execute(action([step("run", "test")]), context=ExecutionContext(
                    metadata={"_native_action_execution_budget": budget},
                ))
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(result.error, "Nested execution budget is invalid.")
        self.assertEqual(calls, [])

    def test_engine_rejects_wrong_type_inherited_execution_budget(self):
        engine = ActionExecutionEngine(SubActionExecutorRegistry())
        result = engine.execute(action([]), context=ExecutionContext(
            metadata={"_native_action_execution_budget": {"deadline": 1}},
        ))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "Nested execution budget is invalid.")

    def test_engine_rejects_malformed_action_and_options_without_raising(self):
        engine = ActionExecutionEngine(SubActionExecutorRegistry())
        for definition, expected in (
            (None, "Action definition must be an object."),
            ([], "Action definition must be an object."),
            (action([], enabled=True) | {"options": None}, "Action options must be an object."),
            (action([], enabled=True) | {"options": []}, "Action options must be an object."),
        ):
            with self.subTest(definition=definition):
                result = engine.execute(definition)
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(result.error, expected)

    def test_engine_rejects_unhashable_step_and_switch_branch_types(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        engine = ActionExecutionEngine(registry)
        malformed_step = step("bad", "placeholder")
        malformed_step["type"] = ["not", "hashable"]
        result = engine.execute(action([malformed_step]))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(
            result.error,
            "Sub-action type must be a non-empty bounded string.",
        )

        switch = step(
            "switch", "logic.switch", {"source": "variable", "name": "choice"},
            children=[{
                "id": "bad-branch", "type": ["logic.case"],
                "config": {"value": "yes"}, "children": [],
            }],
        )
        result = engine.execute(
            action([switch]), context=ExecutionContext(variables={"choice": "yes"}),
        )
        self.assertEqual(result.status, ActionExecutionStatus.FAILED,
                         msg=f"{result.error!r}; steps={result.steps!r}")
        self.assertEqual(result.error, "Switch branch definition is invalid.")

    def test_engine_has_no_default_executors_and_fails_closed(self):
        registry = SubActionExecutorRegistry()
        self.assertEqual(registry.supported_types(), ())
        result = ActionExecutionEngine(registry).execute(action([step("s1", "chat.send", {"message": "hello"})]))
        self.assertEqual(result.status, ActionExecutionStatus.UNSUPPORTED)
        self.assertEqual(result.steps[0].status, StepExecutionStatus.UNSUPPORTED)

    def test_registered_executors_run_in_order_and_record_steps(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test.one", lambda config, context, cancel: calls.append(config["value"]))
        registry.register("test.two", lambda config, context, cancel: calls.append(config["value"]))
        result = ActionExecutionEngine(registry).execute(action([
            step("a", "test.one", {"value": 1}),
            step("b", "test.two", {"value": 2}),
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, [1, 2])
        self.assertEqual([record.step_id for record in result.steps], ["a", "b"])

    def test_executor_result_is_available_to_later_steps_by_name_and_step_id(self):
        registry = SubActionExecutorRegistry()
        observed = []

        def produce(config, context, cancellation):
            return StepExecutionOutcome(result={"count": 3, "label": "ready"}, has_result=True)

        def consume(config, context, cancellation):
            observed.append(context.lookup("last_result").value)
            observed.append(context.lookup("step.lookup.result").value)

        registry.register("test.produce", produce)
        registry.register("test.consume", consume)
        result = ActionExecutionEngine(registry).execute(action([
            step("lookup", "test.produce"),
            step("consume", "test.consume"),
        ]))

        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(observed, [
            {"count": 3, "label": "ready"},
            {"count": 3, "label": "ready"},
        ])

    def test_invalid_executor_result_fails_without_publishing_partial_output(self):
        registry = SubActionExecutorRegistry()
        observed = []
        registry.register(
            "test.invalid",
            lambda config, context, cancellation: StepExecutionOutcome(result=object(), has_result=True),
        )
        registry.register(
            "test.consume",
            lambda config, context, cancellation: observed.append(context.lookup("last_result").found),
        )
        context = ExecutionContext(variables={"last_result": "previous"})
        result = ActionExecutionEngine(registry).execute(action([
            step("invalid", "test.invalid"),
            step("consume", "test.consume"),
        ]), context=context)

        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(observed, [])
        self.assertEqual(context.lookup("last_result").value, "previous")

    def test_disabled_steps_are_skipped_and_disabled_actions_do_not_run(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(True))
        engine = ActionExecutionEngine(registry)
        result = engine.execute(action([step("off", "test", enabled=False)]))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(result.steps, ())
        result = engine.execute(action([step("on", "test")], enabled=False))
        self.assertEqual(result.status, ActionExecutionStatus.NOT_ENABLED)
        self.assertEqual(calls, [])

    def test_runtime_authorization_revocation_stops_before_next_step(self):
        registry = SubActionExecutorRegistry()
        calls = []
        authorization = {"allowed": True}

        def revoke(config, context, cancellation):
            calls.append("first")
            authorization["allowed"] = False

        registry.register("test.revoke", revoke)
        registry.register("test.after", lambda config, context, cancel: calls.append("after"))
        result = ActionExecutionEngine(registry).execute(
            action([step("revoke", "test.revoke"), step("after", "test.after")]),
            context=ExecutionContext(metadata={
                "_native_action_safety_check": lambda: authorization["allowed"],
            }),
        )

        self.assertEqual(result.status, ActionExecutionStatus.CANCELLED)
        self.assertEqual(calls, ["first"])
        self.assertEqual(result.error, "Runtime authorization was revoked.")

    def test_cyclic_executor_result_fails_as_invalid_without_publishing(self):
        registry = SubActionExecutorRegistry()
        cyclic = []
        cyclic.append(cyclic)
        registry.register("test", lambda config, context, cancel: StepExecutionOutcome(
            result=cyclic, has_result=True,
        ))
        context = ExecutionContext()
        context.variables.set("last_result", "previous")
        result = ActionExecutionEngine(registry).execute(
            action([step("publish", "test")]), context=context,
        )
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.steps[0].error, "Sub-action returned an invalid result value.")
        self.assertEqual(context.variables.lookup("last_result").value, "previous")

    def test_executor_outcome_rejects_malformed_metadata_fields(self):
        for outcome in (
            StepExecutionOutcome(has_result="yes"),
            StepExecutionOutcome(error=object()),
        ):
            with self.subTest(outcome=outcome):
                registry = SubActionExecutorRegistry()
                registry.register("test", lambda config, context, cancel, value=outcome: value)
                result = ActionExecutionEngine(registry).execute(action([step("bad", "test")]))
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(result.steps[0].status, StepExecutionStatus.FAILED)
                self.assertEqual(result.steps[0].error, "Executor returned an invalid result.")

    def test_progress_metadata_ignores_non_string_step_labels(self):
        registry = SubActionExecutorRegistry()
        registry.register("test", lambda config, context, cancel: None)
        progress = []
        class InvalidLabel:
            def __str__(self):
                raise RuntimeError("must not stringify arbitrary metadata")
        result = ActionExecutionEngine(registry).execute(
            action([{"id": InvalidLabel(), "type": "test", "name": InvalidLabel(), "enabled": True, "config": {}}]),
            context=ExecutionContext(metadata={"_native_action_progress": progress.append}),
        )
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(progress[0]["step_id"], "")
        self.assertEqual(progress[0]["step_name"], "")
        self.assertEqual(progress[0]["step_type"], "test")

    def test_executor_failure_stops_following_steps_and_is_sanitized(self):
        registry = SubActionExecutorRegistry()
        calls = []
        def fail(config, context, cancel):
            raise RuntimeError("secret details must not enter history")
        registry.register("fail", fail)
        registry.register("after", lambda config, context, cancel: calls.append("after"))
        result = ActionExecutionEngine(registry).execute(action([
            step("bad", "fail"), step("later", "after"),
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertNotIn("secret", result.steps[0].error or "")
        self.assertEqual(calls, [])

    def test_sequential_group_executes_children_and_records_them(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config["value"]))
        result = ActionExecutionEngine(registry).execute(action([
            step("group", "group", {"random": False}, children=[
                step("child-a", "test", {"value": "a"}),
                step("child-b", "test", {"value": "b"}),
            ])
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["a", "b"])
        self.assertEqual({record.step_id for record in result.steps}, {"group", "child-a", "child-b"})

    def test_random_group_runs_one_weighted_enabled_child(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config["value"]))
        result = ActionExecutionEngine(registry).execute(action([
            step("group", "group", {"random": True}, children=[
                step("eligible", "test", {"value": "chosen"}),
                step("disabled", "test", {"value": "must-not-run"}, enabled=False),
            ])
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["chosen"])
        child_records = [record for record in result.steps if record.step_id in {"eligible", "disabled"}]
        self.assertEqual(len(child_records), 2)
        self.assertEqual(
            {record.step_id: record.status for record in child_records}["disabled"],
            StepExecutionStatus.SKIPPED,
        )

    def test_random_group_with_no_enabled_children_completes_without_side_effects(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(True))
        result = ActionExecutionEngine(registry).execute(action([
            step("group", "group", {"random": True}, children=[
                step("disabled", "test", enabled=False),
            ])
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, [])

    def test_cancellation_is_observed_between_steps(self):
        registry = SubActionExecutorRegistry()
        calls = []
        cancellation = threading.Event()
        def cancel(config, context, event):
            calls.append("first")
            event.set()
        registry.register("cancel", cancel)
        registry.register("later", lambda config, context, event: calls.append("later"))
        result = ActionExecutionEngine(registry).execute(
            action([step("first", "cancel"), step("second", "later")]),
            cancellation=cancellation,
        )
        self.assertEqual(result.status, ActionExecutionStatus.CANCELLED)
        self.assertEqual(calls, ["first"])

    def test_execution_step_and_depth_limits_are_enforced(self):
        registry = SubActionExecutorRegistry()
        registry.register("noop", lambda config, context, cancel: None)
        engine = ActionExecutionEngine(registry, max_steps=1, max_depth=1)
        result = engine.execute(action([step("one", "noop"), step("two", "noop")]))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        nested = step("g1", "group", {"random": False}, children=[
            step("g2", "group", {"random": False}, children=[])
        ])
        result = engine.execute(action([nested]))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)

    def test_core_set_argument_executor_updates_invocation_scope_only(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"viewer": "alice"})
        result = ActionExecutionEngine(registry).execute(action([
            step("set-viewer", "core.arguments.set-argument",
                 {"name": "viewer", "value": "bob"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.arguments.lookup("viewer").value, "bob")

    def test_core_copy_argument_clears_target_when_source_is_missing(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"target": "stale"})
        result = ActionExecutionEngine(registry).execute(action([
            step("copy-missing", "core.arguments.copy-argument", {
                "source_name": "absent", "target_name": "target",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.arguments.lookup("target").value, "")
        self.assertEqual(context.lookup("last_result").value["copied"], False)

    def test_core_copy_variable_clears_target_when_source_is_missing(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"target": "stale"})
        result = ActionExecutionEngine(registry).execute(action([
            step("copy-missing", "core.variables.copy", {
                "source_name": "absent", "target_name": "target",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("target").value, "")
        self.assertEqual(context.lookup("last_result").value["copied"], False)

    def test_core_get_argument_clears_destination_when_source_is_missing(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"result": "stale"})
        result = ActionExecutionEngine(registry).execute(action([
            step("get-missing", "core.arguments.get-argument",
                 {"name": "absent", "variable_name": "result"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("result").value, "")
        self.assertEqual(context.lookup("last_result").value, {
            "name": "absent", "found": False, "value": None,
        })

    def test_core_variable_exists_publishes_boolean_and_clears_stale_result(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"present": 0, "result": "stale"})
        result = ActionExecutionEngine(registry).execute(action([
            step("exists", "core.variables.exists", {"name": "present", "variable_name": "result"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertIs(context.variables.lookup("result").value, True)
        self.assertEqual(context.lookup("last_result").value, {"name": "present", "exists": True})

    def test_core_variable_exists_returns_false_for_missing_variable(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"result": True})
        result = ActionExecutionEngine(registry).execute(action([
            step("missing", "core.variables.exists", {"name": "absent", "variable_name": "result"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertIs(context.variables.lookup("result").value, False)
        self.assertEqual(context.lookup("last_result").value, {"name": "absent", "exists": False})

    def test_core_get_variable_type_distinguishes_boolean_from_number(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"flag": False, "result": "stale"})
        result = ActionExecutionEngine(registry).execute(action([
            step("type", "core.variables.get-type", {"name": "flag", "variable_name": "result"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("result").value, "boolean")
        self.assertEqual(context.lookup("last_result").value, {"name": "flag", "found": True, "type": "boolean"})

    def test_core_get_variable_type_reports_missing(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"result": "stale"})
        result = ActionExecutionEngine(registry).execute(action([
            step("type", "core.variables.get-type", {"name": "absent", "variable_name": "result"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("result").value, "missing")
        self.assertEqual(context.lookup("last_result").value, {"name": "absent", "found": False, "type": "missing"})

    def test_core_get_variable_clears_destination_when_source_is_missing(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"result": "stale"})
        result = ActionExecutionEngine(registry).execute(action([
            step("get-missing", "core.variables.get",
                 {"name": "absent", "variable_name": "result"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("result").value, "")
        self.assertEqual(context.lookup("last_result").value, {
            "name": "absent", "found": False, "value": None,
        })

    def test_core_json_pointer_empty_path_addresses_document_root(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"profile": {"name": "alice"}}})
        result = ActionExecutionEngine(registry).execute(action([
            step("get-root", "core.json.get-path", {
                "source_name": "payload", "path": "", "variable_name": "root",
            }),
            step("replace-root", "core.json.set-path", {
                "source_name": "payload", "path": "", "value": {"status": "ready"},
                "target_name": "replaced",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("root").value, {"profile": {"name": "alice"}})
        self.assertEqual(context.variables.lookup("replaced").value, {"status": "ready"})
        self.assertEqual(context.variables.lookup("payload").value, {"profile": {"name": "alice"}})

    def test_core_json_pointer_empty_path_replaces_scalar_document(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": "original"})
        result = ActionExecutionEngine(registry).execute(action([
            step("replace-scalar-root", "core.json.set-path", {
                "source_name": "payload", "path": "", "value": 42,
                "target_name": "replaced",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("replaced").value, 42)
        self.assertEqual(context.variables.lookup("payload").value, "original")

    def test_core_json_pointer_root_cannot_be_deleted(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"keep": True}})
        result = ActionExecutionEngine(registry).execute(action([
            step("delete-root", "core.json.delete-path", {
                "source_name": "payload", "path": "", "target_name": "deleted",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "Sub-action execution failed.")
        self.assertEqual(context.variables.lookup("payload").value, {"keep": True})

    def test_core_get_object_path_preserves_destination_when_path_is_missing(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"profile": {"name": "alice"}}, "result": "stale"})
        result = ActionExecutionEngine(registry).execute(action([
            step("get-missing-path", "core.json.get-path", {
                "source_name": "payload", "path": "profile.missing", "variable_name": "result",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("result").value, "stale")
        self.assertEqual(context.lookup("last_result").value["found"], False)
        self.assertIsNone(context.lookup("last_result").value["value"])

    def test_core_get_object_path_preserves_destination_when_source_is_missing(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"result": "stale"})
        result = ActionExecutionEngine(registry).execute(action([
            step("get-missing-source", "core.json.get-path", {
                "source_name": "absent", "path": "profile.name", "variable_name": "result",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("result").value, "stale")
        self.assertEqual(context.lookup("last_result").value["found"], False)

    def test_core_set_argument_rejects_malformed_config_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"viewer": "alice"})
        result = ActionExecutionEngine(registry).execute(action([
            step("set-viewer", "core.arguments.set-argument",
                 {"name": "viewer", "value": "bob", "unexpected": True}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.arguments.lookup("viewer").value, "alice")

    def test_core_set_argument_rejects_non_json_values(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext()
        result = ActionExecutionEngine(registry).execute(action([
            step("set-invalid", "core.arguments.set-argument",
                 {"name": "bad", "value": object()}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.arguments.lookup("bad").found)

    def test_core_variable_set_and_increment_execute_in_scope(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"counter": 4})
        result = ActionExecutionEngine(registry).execute(action([
            step("set", "core.variables.set", {"name": "label", "value": "ready"}),
            step("increment", "core.variables.increment", {"name": "counter", "amount": 3}),
            step("increment-default", "core.variables.increment", {"name": "new_counter"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("label").value, "ready")
        self.assertEqual(context.lookup("counter").value, 7)
        self.assertEqual(context.lookup("new_counter").value, 1)

    def test_core_variable_executors_reject_invalid_values_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"counter": 2})
        result = ActionExecutionEngine(registry).execute(action([
            step("bad-set", "core.variables.set", {"name": "invalid", "value": object()}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("invalid").found)
        result = ActionExecutionEngine(registry).execute(action([
            step("bad-increment", "core.variables.increment", {"name": "counter", "amount": "many"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("counter").value, 2)

    def test_core_argument_delete_removes_local_override_only(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"viewer": "alice"})
        context.arguments.push({"viewer": "bob", "temporary": True})
        result = ActionExecutionEngine(registry).execute(action([
            step("delete", "core.arguments.delete-argument", {"name": "viewer"}),
            step("delete-local", "core.arguments.delete-argument", {"name": "temporary"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("viewer").value, "alice")
        self.assertFalse(context.lookup("temporary").found)

    def test_core_variable_and_argument_lookup_publish_results_and_store_found_values(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"viewer": "alice"}, variables={"count": 7})
        observed = []
        registry.register("test.capture", lambda config, ctx, cancel: observed.append(ctx.lookup("last_result").value))
        result = ActionExecutionEngine(registry).execute(action([
            step("read-variable", "core.variables.get", {"name": "count", "variable_name": "savedCount"}),
            step("capture-variable", "test.capture"),
            step("read-argument", "core.arguments.get-argument", {"name": "viewer", "variable_name": "savedViewer"}),
            step("capture-argument", "test.capture"),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("savedCount").value, 7)
        self.assertEqual(context.lookup("savedViewer").value, "alice")
        self.assertEqual(observed, [
            {"name": "count", "found": True, "value": 7},
            {"name": "viewer", "found": True, "value": "alice"},
        ])

    def test_core_lookup_reports_missing_and_clears_result_variable(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"saved": "keep"})
        observed = []
        registry.register("test.capture", lambda config, ctx, cancel: observed.append(ctx.lookup("last_result").value))
        result = ActionExecutionEngine(registry).execute(action([
            step("missing", "core.variables.get", {"name": "absent", "variable_name": "saved"}),
            step("capture", "test.capture"),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("saved").value, "")
        self.assertEqual(observed, [{"name": "absent", "found": False, "value": None}])

    def test_core_argument_copy_copies_inherited_values_into_current_frame(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"source": {"nested": [1, 2]}, "shared": "parent"})
        context.arguments.push({"shared": "child"})
        observed = []
        registry.register("test.capture", lambda config, ctx, cancel: observed.append(ctx.lookup("last_result").value))
        result = ActionExecutionEngine(registry).execute(action([
            step("copy", "core.arguments.copy-argument", {"source_name": "source", "target_name": "destination"}),
            step("capture", "test.capture"),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("destination").value, {"nested": [1, 2]})
        self.assertEqual(context.lookup("shared").value, "child")
        self.assertEqual(observed, [{"source_name": "source", "target_name": "destination", "copied": True}])

    def test_core_argument_copy_rejects_bad_config_and_honors_cancellation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"source": 1})
        invalid = ActionExecutionEngine(registry).execute(action([
            step("copy", "core.arguments.copy-argument", {"source_name": "source", "target_name": "copy", "extra": True}),
        ]), context=context)
        self.assertEqual(invalid.status, ActionExecutionStatus.FAILED)
        cancellation = threading.Event()
        cancellation.set()
        cancelled = ActionExecutionEngine(registry).execute(action([
            step("copy", "core.arguments.copy-argument", {"source_name": "source", "target_name": "copy"}),
        ]), context=context, cancellation=cancellation)
        self.assertEqual(cancelled.status, ActionExecutionStatus.CANCELLED)
        self.assertFalse(context.lookup("copy").found)

    def test_core_arguments_clear_removes_only_current_frame_and_publishes_count(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"inherited": "parent", "shared": "parent"})
        context.arguments.push({"shared": "child", "temporary": True})
        observed = []
        registry.register("test.capture", lambda config, ctx, cancel: observed.append(ctx.lookup("last_result").value))
        result = ActionExecutionEngine(registry).execute(action([
            step("clear", "core.arguments.clear-arguments", {}),
            step("capture", "test.capture"),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("shared").value, "parent")
        self.assertEqual(context.lookup("inherited").value, "parent")
        self.assertFalse(context.lookup("temporary").found)
        self.assertEqual(observed, [{"operation": "clear_current_frame", "removed": 2}])

    def test_core_arguments_clear_rejects_configuration_and_honors_cancellation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"keep": True})
        invalid = ActionExecutionEngine(registry).execute(action([
            step("clear", "core.arguments.clear-arguments", {"unexpected": True}),
        ]), context=context)
        self.assertEqual(invalid.status, ActionExecutionStatus.FAILED)
        self.assertTrue(context.lookup("keep").found)
        cancellation = threading.Event()
        cancellation.set()
        cancelled = ActionExecutionEngine(registry).execute(action([
            step("clear", "core.arguments.clear-arguments", {}),
        ]), context=context, cancellation=cancellation)
        self.assertEqual(cancelled.status, ActionExecutionStatus.CANCELLED)
        self.assertTrue(context.lookup("keep").found)

    def test_core_variable_decrement_supports_default_and_explicit_amount(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"coins": 10, "fraction": 2.5})
        result = ActionExecutionEngine(registry).execute(action([
            step("decrement", "core.variables.decrement", {"name": "coins"}),
            step("decrement-fraction", "core.variables.decrement", {
                "name": "fraction", "amount": 0.75,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("coins").value, 9)
        self.assertEqual(context.variables.lookup("fraction").value, 1.75)

    def test_core_variable_decrement_rejects_boolean_amount_without_mutating(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"coins": 10})
        result = ActionExecutionEngine(registry).execute(action([
            step("decrement", "core.variables.decrement", {
                "name": "coins", "amount": True,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.variables.lookup("coins").value, 10)

    def test_core_variable_multiply_supports_default_and_fractional_amounts(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"coins": 10, "scale": 2.5})
        result = ActionExecutionEngine(registry).execute(action([
            step("multiply", "core.variables.multiply", {"name": "coins", "amount": 3}),
            step("multiply-fraction", "core.variables.multiply", {
                "name": "scale", "amount": 0.4,
            }),
            step("multiply-default", "core.variables.multiply", {"name": "new-value"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("coins").value, 30)
        self.assertEqual(context.variables.lookup("scale").value, 1.0)
        self.assertEqual(context.variables.lookup("new-value").value, 0)

    def test_core_variable_multiply_rejects_boolean_and_non_numeric_values(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"coins": 10, "enabled": True})
        result = ActionExecutionEngine(registry).execute(action([
            step("multiply", "core.variables.multiply", {
                "name": "coins", "amount": True,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.variables.lookup("coins").value, 10)
        result = ActionExecutionEngine(registry).execute(action([
            step("multiply", "core.variables.multiply", {
                "name": "enabled", "amount": 2,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertIs(context.variables.lookup("enabled").value, True)

    def test_core_variable_divide_supports_default_and_fractional_divisors(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"coins": 12, "scale": 2.5})
        result = ActionExecutionEngine(registry).execute(action([
            step("divide", "core.variables.divide", {"name": "coins", "amount": 3}),
            step("divide-fraction", "core.variables.divide", {
                "name": "scale", "amount": 0.5,
            }),
            step("divide-default", "core.variables.divide", {"name": "new-value"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("coins").value, 4)
        self.assertEqual(context.variables.lookup("scale").value, 5.0)
        self.assertEqual(context.variables.lookup("new-value").value, 0)

    def test_core_variable_divide_rejects_zero_and_invalid_values_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"coins": 12, "enabled": True})
        for divisor in (0, 0.0, -0.0):
            result = ActionExecutionEngine(registry).execute(action([
                step("divide-zero", "core.variables.divide", {
                    "name": "coins", "amount": divisor,
                }),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
            self.assertEqual(context.variables.lookup("coins").value, 12)
        result = ActionExecutionEngine(registry).execute(action([
            step("divide-bool", "core.variables.divide", {
                "name": "coins", "amount": True,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.variables.lookup("coins").value, 12)
        result = ActionExecutionEngine(registry).execute(action([
            step("divide-bool-value", "core.variables.divide", {
                "name": "enabled", "amount": 2,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertIs(context.variables.lookup("enabled").value, True)

    def test_core_variable_modulo_supports_integer_and_fractional_operands(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"coins": 17, "fraction": 5.5, "huge": 10 ** 400})
        result = ActionExecutionEngine(registry).execute(action([
            step("modulo", "core.variables.modulo", {"name": "coins", "amount": 5}),
            step("modulo-fraction", "core.variables.modulo", {
                "name": "fraction", "amount": 2.0,
            }),
            step("modulo-huge", "core.variables.modulo", {"name": "huge", "amount": 7}),
            step("modulo-default", "core.variables.modulo", {"name": "new-value"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("coins").value, 2)
        self.assertEqual(context.variables.lookup("fraction").value, 1.5)
        self.assertEqual(context.variables.lookup("huge").value, (10 ** 400) % 7)
        self.assertEqual(context.variables.lookup("new-value").value, 0)

    def test_core_variable_modulo_rejects_zero_non_finite_and_boolean_operands(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"coins": 17, "enabled": True})
        for divisor in (0, 0.0, -0.0, float("nan"), float("inf")):
            result = ActionExecutionEngine(registry).execute(action([
                step("modulo-invalid", "core.variables.modulo", {
                    "name": "coins", "amount": divisor,
                }),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
            self.assertEqual(context.variables.lookup("coins").value, 17)
        result = ActionExecutionEngine(registry).execute(action([
            step("modulo-bool", "core.variables.modulo", {
                "name": "coins", "amount": True,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.variables.lookup("coins").value, 17)
        result = ActionExecutionEngine(registry).execute(action([
            step("modulo-bool-value", "core.variables.modulo", {
                "name": "enabled", "amount": 2,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertIs(context.variables.lookup("enabled").value, True)

    def test_core_variable_absolute_supports_negative_integer_float_and_large_integer(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"coins": -17, "fraction": -2.5, "huge": -(10 ** 400)})
        result = ActionExecutionEngine(registry).execute(action([
            step("absolute", "core.variables.absolute", {"name": "coins"}),
            step("absolute-fraction", "core.variables.absolute", {"name": "fraction"}),
            step("absolute-huge", "core.variables.absolute", {"name": "huge"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("coins").value, 17)
        self.assertEqual(context.variables.lookup("fraction").value, 2.5)
        self.assertEqual(context.variables.lookup("huge").value, 10 ** 400)

    def test_core_variable_absolute_rejects_missing_boolean_and_non_finite_values(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"enabled": True})
        context.variables._values["bad"] = float("inf")
        for name in ("missing", "enabled", "bad"):
            result = ActionExecutionEngine(registry).execute(action([
                step("absolute-invalid", "core.variables.absolute", {"name": name}),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertIs(context.variables.lookup("enabled").value, True)
        self.assertEqual(context.variables._values["bad"], float("inf"))

    def test_core_variable_power_executor_accepts_integer_exponent_directly(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"coins": 3})
        outcome = registry.get("core.variables.power")(
            {"name": "coins", "exponent": 3}, context, threading.Event(),
        )
        self.assertIsNone(outcome, msg=f"executor returned {outcome!r}")
        self.assertEqual(context.variables.lookup("coins").value, 27)

    def test_core_variable_power_supports_integer_fractional_and_negative_exponents(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        cases = (
            ("coins", 3, 3, 27),
            ("fraction", 9.0, 0.5, 3.0),
            ("negative", 2, -2, 0.25),
        )
        for name, initial, exponent, expected in cases:
            with self.subTest(variable=name, exponent=exponent):
                context = ExecutionContext(variables={name: initial})
                result = ActionExecutionEngine(registry).execute(action([
                    step("power", "core.variables.power", {"name": name, "exponent": exponent}),
                ]), context=context)
                self.assertEqual(result.status, ActionExecutionStatus.COMPLETED,
                                 msg=f"{result.error!r}; steps={result.steps!r}")
                self.assertEqual(context.variables.lookup(name).value, expected)

    def test_core_variable_power_rejects_missing_boolean_complex_and_unbounded_results(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"enabled": True, "negative": -2, "large": 2})
        for name, exponent in (("missing", 2), ("enabled", 2), ("negative", 0.5), ("large", 1025)):
            result = ActionExecutionEngine(registry).execute(action([
                step("power-invalid", "core.variables.power", {"name": name, "exponent": exponent}),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertIs(context.variables.lookup("enabled").value, True)
        self.assertEqual(context.variables.lookup("negative").value, -2)
        self.assertEqual(context.variables.lookup("large").value, 2)

    def test_core_variable_round_supports_precision_and_negative_digits(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"price": 12.3456, "whole": 1267, "bankers": 2.5})
        result = ActionExecutionEngine(registry).execute(action([
            step("round-price", "core.variables.round", {"name": "price", "digits": 2}),
            step("round-whole", "core.variables.round", {"name": "whole", "digits": -2}),
            step("round-bankers", "core.variables.round", {"name": "bankers"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("price").value, 12.35)
        self.assertEqual(context.variables.lookup("whole").value, 1300)
        self.assertEqual(context.variables.lookup("bankers").value, 2)

    def test_core_variable_round_rejects_invalid_digits_and_non_numeric_values(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"price": 12.3456, "enabled": True})
        for digits in (True, 1.5, 16, -16):
            result = ActionExecutionEngine(registry).execute(action([
                step("round-invalid", "core.variables.round", {"name": "price", "digits": digits}),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
            self.assertEqual(context.variables.lookup("price").value, 12.3456)
        for name in ("missing", "enabled"):
            result = ActionExecutionEngine(registry).execute(action([
                step("round-invalid-value", "core.variables.round", {"name": name}),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertIs(context.variables.lookup("enabled").value, True)

    def test_core_variable_clamp_constrains_values_to_inclusive_bounds(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"low": -12, "high": 150, "inside": 25, "fraction": 2.75})
        result = ActionExecutionEngine(registry).execute(action([
            step("clamp-low", "core.variables.clamp", {"name": "low", "minimum": 0, "maximum": 100}),
            step("clamp-high", "core.variables.clamp", {"name": "high", "minimum": 0, "maximum": 100}),
            step("clamp-inside", "core.variables.clamp", {"name": "inside", "minimum": 0, "maximum": 100}),
            step("clamp-fraction", "core.variables.clamp", {"name": "fraction", "minimum": 0.5, "maximum": 2.5}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("low").value, 0)
        self.assertEqual(context.variables.lookup("high").value, 100)
        self.assertEqual(context.variables.lookup("inside").value, 25)
        self.assertEqual(context.variables.lookup("fraction").value, 2.5)

    def test_core_variable_clamp_rejects_invalid_bounds_and_values_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"score": 17, "enabled": True})
        invalid_configs = (
            {"name": "score", "minimum": 10, "maximum": 1},
            {"name": "score", "minimum": True, "maximum": 20},
            {"name": "score", "minimum": 0, "maximum": float("inf")},
            {"name": "missing", "minimum": 0, "maximum": 20},
            {"name": "enabled", "minimum": 0, "maximum": 20},
        )
        for config in invalid_configs:
            result = ActionExecutionEngine(registry).execute(action([
                step("clamp-invalid", "core.variables.clamp", config),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.variables.lookup("score").value, 17)
        self.assertIs(context.variables.lookup("enabled").value, True)

    def test_core_variable_minimum_and_maximum_select_numeric_bounds(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={
            "score": 17, "low": -5, "fraction_min": 2.75, "fraction_max": 2.75,
        })
        result = ActionExecutionEngine(registry).execute(action([
            step("minimum", "core.variables.minimum", {"name": "score", "amount": 12}),
            step("maximum", "core.variables.maximum", {"name": "low", "amount": 0}),
            step("minimum-fraction", "core.variables.minimum", {"name": "fraction_min", "amount": 2.5}),
            step("maximum-fraction", "core.variables.maximum", {"name": "fraction_max", "amount": 3.5}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("score").value, 12)
        self.assertEqual(context.variables.lookup("low").value, 0)
        self.assertEqual(context.variables.lookup("fraction_min").value, 2.5)
        self.assertEqual(context.variables.lookup("fraction_max").value, 3.5)

    def test_core_variable_minimum_and_maximum_reject_invalid_operands(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"score": 17, "enabled": True})
        invalid = (
            ("core.variables.minimum", {"name": "score", "amount": True}),
            ("core.variables.maximum", {"name": "score", "amount": float("inf")}),
            ("core.variables.minimum", {"name": "missing", "amount": 1}),
            ("core.variables.maximum", {"name": "enabled", "amount": 1}),
        )
        for action_type, config in invalid:
            result = ActionExecutionEngine(registry).execute(action([
                step("minmax-invalid", action_type, config),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.variables.lookup("score").value, 17)
        self.assertIs(context.variables.lookup("enabled").value, True)

    def test_core_variable_random_generates_integer_and_fractional_values_in_range(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext()
        result = ActionExecutionEngine(registry).execute(action([
            step("random-int", "core.variables.random", {"name": "roll", "minimum": 2, "maximum": 5, "integer": True}),
            step("random-float", "core.variables.random", {"name": "ratio", "minimum": 0.25, "maximum": 0.75}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertIn(context.variables.lookup("roll").value, (2, 3, 4, 5))
        self.assertGreaterEqual(context.variables.lookup("ratio").value, 0.25)
        self.assertLessEqual(context.variables.lookup("ratio").value, 0.75)

    def test_core_variable_random_rejects_invalid_ranges_and_modes_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"roll": 42})
        invalid_configs = (
            {"name": "roll", "minimum": 5, "maximum": 2},
            {"name": "roll", "minimum": True, "maximum": 5},
            {"name": "roll", "minimum": 0, "maximum": 5, "integer": 1},
            {"name": "roll", "minimum": 0.5, "maximum": 5, "integer": True},
            {"name": "roll", "minimum": 0, "maximum": float("inf")},
            {"name": "roll", "minimum": 0, "maximum": 5, "unexpected": True},
        )
        for config in invalid_configs:
            result = ActionExecutionEngine(registry).execute(action([
                step("random-invalid", "core.variables.random", config),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
            self.assertEqual(context.variables.lookup("roll").value, 42)

    def test_core_variable_percentage_increase_and_decrease(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"score": 200, "fraction": 12.5, "negative": -80})
        result = ActionExecutionEngine(registry).execute(action([
            step("increase", "core.variables.increase-percentage", {"name": "score", "amount": 15}),
            step("decrease", "core.variables.decrease-percentage", {"name": "score", "amount": 20}),
            step("fraction", "core.variables.increase-percentage", {"name": "fraction", "amount": 10}),
            step("negative", "core.variables.decrease-percentage", {"name": "negative", "amount": 25}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("score").value, 184)
        self.assertAlmostEqual(context.variables.lookup("fraction").value, 13.75)
        self.assertEqual(context.variables.lookup("negative").value, -60)

    def test_core_variable_percentage_rejects_invalid_values_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"score": 200, "enabled": True})
        invalid = (
            ("core.variables.increase-percentage", {"name": "score", "amount": -1}),
            ("core.variables.decrease-percentage", {"name": "score", "amount": float("inf")}),
            ("core.variables.increase-percentage", {"name": "score", "amount": True}),
            ("core.variables.decrease-percentage", {"name": "missing", "amount": 5}),
            ("core.variables.increase-percentage", {"name": "enabled", "amount": 5}),
            ("core.variables.increase-percentage", {"name": "score", "amount": 1000001}),
        )
        for action_type, config in invalid:
            result = ActionExecutionEngine(registry).execute(action([
                step("percentage-invalid", action_type, config),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
            self.assertEqual(context.variables.lookup("score").value, 200)
        self.assertIs(context.variables.lookup("enabled").value, True)

    def test_core_variable_percentage_of_numeric_and_variable_references(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"rate": 12.5, "base": 240, "discount": 20})
        result = ActionExecutionEngine(registry).execute(action([
            step("numeric-reference", "core.variables.percentage-of", {"name": "result", "percent": 12.5, "reference": 240}),
            step("variable-reference", "core.variables.percentage-of", {"name": "discounted", "percent": 20, "reference_variable": "base"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("result").value, 30)
        self.assertEqual(context.variables.lookup("discounted").value, 48)

    def test_core_variable_percentage_of_rejects_invalid_inputs_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"base": 100, "result": 55, "bad": True})
        invalid = (
            {"name": "result", "percent": -1, "reference": 100},
            {"name": "result", "percent": float("inf"), "reference": 100},
            {"name": "result", "percent": True, "reference": 100},
            {"name": "result", "percent": 10, "reference": True},
            {"name": "result", "percent": 10, "reference_variable": "missing"},
            {"name": "result", "percent": 10, "reference": 100, "reference_variable": "base"},
            {"name": "result", "percent": 10},
            {"name": "result", "percent": 10, "reference_variable": "bad"},
        )
        for config in invalid:
            result = ActionExecutionEngine(registry).execute(action([
                step("percentage-of-invalid", "core.variables.percentage-of", config),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
            self.assertEqual(context.variables.lookup("result").value, 55)

    def test_core_variable_absolute_and_negate_support_integers_and_floats(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"negative": -12, "positive": 7, "fraction": -2.75, "zero": 0})
        result = ActionExecutionEngine(registry).execute(action([
            step("absolute", "core.variables.absolute", {"name": "negative"}),
            step("negate", "core.variables.negate", {"name": "positive"}),
            step("absolute-fraction", "core.variables.absolute", {"name": "fraction"}),
            step("negate-zero", "core.variables.negate", {"name": "zero"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("negative").value, 12)
        self.assertEqual(context.variables.lookup("positive").value, -7)
        self.assertEqual(context.variables.lookup("fraction").value, 2.75)
        self.assertEqual(context.variables.lookup("zero").value, 0)

    def test_core_variable_absolute_and_negate_reject_invalid_values_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"enabled": True, "text": "12"})
        # Simulate corrupted persisted state after normal scope validation.
        context.variables._values["infinite"] = float("inf")
        for action_type, name in (
            ("core.variables.absolute", "enabled"),
            ("core.variables.negate", "text"),
            ("core.variables.absolute", "infinite"),
            ("core.variables.negate", "missing"),
        ):
            result = ActionExecutionEngine(registry).execute(action([
                step("unary-invalid", action_type, {"name": name}),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertIs(context.variables.lookup("enabled").value, True)
        self.assertEqual(context.variables.lookup("text").value, "12")
        self.assertEqual(context.variables._values["infinite"], float("inf"))

    def test_core_variable_power_and_square_root(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"base": 3, "fraction": 9.0, "root": 81, "zero": 0})
        result = ActionExecutionEngine(registry).execute(action([
            step("power", "core.variables.power", {"name": "base", "exponent": 4}),
            step("fractional-power", "core.variables.power", {"name": "fraction", "exponent": 0.5}),
            step("sqrt", "core.variables.square-root", {"name": "root"}),
            step("sqrt-zero", "core.variables.square-root", {"name": "zero"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("base").value, 81)
        self.assertEqual(context.variables.lookup("fraction").value, 3.0)
        self.assertEqual(context.variables.lookup("root").value, 9.0)
        self.assertEqual(context.variables.lookup("zero").value, 0.0)

    def test_core_variable_power_and_square_root_reject_invalid_values_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"negative": -9, "truth": True, "base": 2, "root": 16})
        invalid = (
            ("core.variables.power", {"name": "negative", "exponent": 0.5}),
            ("core.variables.power", {"name": "base", "exponent": float("inf")}),
            ("core.variables.power", {"name": "base", "exponent": 10001}),
            ("core.variables.power", {"name": "truth", "exponent": 2}),
            ("core.variables.square-root", {"name": "negative"}),
            ("core.variables.square-root", {"name": "truth"}),
            ("core.variables.square-root", {"name": "missing"}),
        )
        for action_type, config in invalid:
            result = ActionExecutionEngine(registry).execute(action([
                step("math-invalid", action_type, config),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.variables.lookup("negative").value, -9)
        self.assertIs(context.variables.lookup("truth").value, True)
        self.assertEqual(context.variables.lookup("base").value, 2)
        self.assertEqual(context.variables.lookup("root").value, 16)

    def test_core_variable_floor_and_ceiling_handle_positive_and_negative_fractions(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={
            "positive": 2.8, "negative_floor": -2.8,
            "negative_ceiling": -2.8, "whole": 4,
        })
        result = ActionExecutionEngine(registry).execute(action([
            step("floor-positive", "core.variables.floor", {"name": "positive"}),
            step("floor-negative", "core.variables.floor", {"name": "negative_floor"}),
            step("ceil-positive", "core.variables.ceiling", {"name": "whole"}),
            step("ceil-negative", "core.variables.ceiling", {"name": "negative_ceiling"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("positive").value, 2)
        self.assertEqual(context.variables.lookup("negative_floor").value, -3)
        self.assertEqual(context.variables.lookup("negative_ceiling").value, -2)
        self.assertEqual(context.variables.lookup("whole").value, 4)

    def test_core_variable_floor_and_ceiling_reject_invalid_values_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"truth": True, "text": "2.5"})
        context.variables._values["infinite"] = float("inf")
        for action_type, name in (
            ("core.variables.floor", "truth"),
            ("core.variables.ceiling", "text"),
            ("core.variables.floor", "infinite"),
            ("core.variables.ceiling", "missing"),
        ):
            result = ActionExecutionEngine(registry).execute(action([
                step("rounding-invalid", action_type, {"name": name}),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertIs(context.variables.lookup("truth").value, True)
        self.assertEqual(context.variables.lookup("text").value, "2.5")
        self.assertEqual(context.variables._values["infinite"], float("inf"))

    def test_core_variable_truncate_moves_fractional_values_toward_zero(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"positive": 3.9, "negative": -3.9, "whole": 4})
        result = ActionExecutionEngine(registry).execute(action([
            step("truncate-positive", "core.variables.truncate", {"name": "positive"}),
            step("truncate-negative", "core.variables.truncate", {"name": "negative"}),
            step("truncate-whole", "core.variables.truncate", {"name": "whole"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("positive").value, 3)
        self.assertEqual(context.variables.lookup("negative").value, -3)
        self.assertEqual(context.variables.lookup("whole").value, 4)

    def test_core_variable_truncate_rejects_invalid_values_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"truth": True, "text": "3.9"})
        context.variables._values["infinite"] = float("inf")
        for name in ("truth", "text", "infinite", "missing"):
            result = ActionExecutionEngine(registry).execute(action([
                step("truncate-invalid", "core.variables.truncate", {"name": name}),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertIs(context.variables.lookup("truth").value, True)
        self.assertEqual(context.variables.lookup("text").value, "3.9")
        self.assertEqual(context.variables._values["infinite"], float("inf"))

    def test_core_scope_executor_registration_has_no_duplicate_action_types(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        supported = registry.supported_types()
        self.assertEqual(len(supported), len(set(supported)))
        self.assertIn("core.variables.absolute", supported)
        self.assertIn("core.variables.negate", supported)
        self.assertIn("core.variables.power", supported)
        self.assertIn("core.variables.square-root", supported)

    def test_core_variable_toggle_initializes_and_flips_boolean_values(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"active": False})
        observed = []
        registry.register("test.capture", lambda config, ctx, cancel: observed.append(ctx.lookup("last_result").value))
        result = ActionExecutionEngine(registry).execute(action([
            step("toggle", "core.variables.toggle", {"name": "active"}),
            step("capture", "test.capture"),
            step("initialize", "core.variables.toggle", {"name": "newFlag"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertTrue(context.lookup("active").value)
        self.assertTrue(context.lookup("newFlag").value)
        self.assertEqual(observed, [{"name": "active", "value": True}])

    def test_core_variable_toggle_rejects_non_boolean_and_honors_cancellation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"count": 1})
        invalid = ActionExecutionEngine(registry).execute(action([
            step("toggle", "core.variables.toggle", {"name": "count"}),
        ]), context=context)
        self.assertEqual(invalid.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("count").value, 1)
        cancellation = threading.Event()
        cancellation.set()
        cancelled = ActionExecutionEngine(registry).execute(action([
            step("toggle", "core.variables.toggle", {"name": "missing"}),
        ]), context=context, cancellation=cancellation)
        self.assertEqual(cancelled.status, ActionExecutionStatus.CANCELLED)
        self.assertFalse(context.lookup("missing").found)

    def test_core_json_array_index_of_returns_first_structural_match_or_minus_one(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [{"a": 1, "b": 2}, 7, {"b": 2, "a": 1}]})
        result = ActionExecutionEngine(registry).execute(action([
            step("index", "core.json.array-index-of", {
                "source_name": "items", "target_name": "itemIndex", "value": {"b": 2, "a": 1},
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("itemIndex").value, 0)
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "itemIndex",
            "index": 0, "found": True, "searched": True,
        })
        missing = ActionExecutionEngine(registry).execute(action([
            step("missing", "core.json.array-index-of", {
                "source_name": "items", "target_name": "missingIndex", "value": "absent",
            }),
        ]), context=context)
        self.assertEqual(missing.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("missingIndex").value, -1)

    def test_core_json_array_count_counts_structural_matches(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [{"x": 1}, 2, {"x": 1}]})
        result = ActionExecutionEngine(registry).execute(action([
            step("count", "core.json.array-count", {
                "source_name": "items", "target_name": "matches", "value": {"x": 1},
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("matches").value, 2)
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "matches", "count": 2, "counted": True,
        })

    def test_core_json_array_operations_use_json_numeric_equality(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={
            "values": [1.0, {"score": 2.0, "active": True}, 1, {"score": 2, "active": 1}],
        })
        result = ActionExecutionEngine(registry).execute(action([
            step("contains", "core.json.array-contains", {
                "source_name": "values", "value": 1, "target_name": "contains",
            }),
            step("index", "core.json.array-index-of", {
                "source_name": "values", "value": {"score": 2, "active": True}, "target_name": "index",
            }),
            step("count", "core.json.array-count", {
                "source_name": "values", "value": 1.0, "target_name": "count",
            }),
            step("filter", "core.json.array-filter", {
                "source_name": "values", "match_value": {"score": 2, "active": True},
                "target_name": "filtered", "keep_matches": True,
            }),
            step("unique", "core.json.array-unique", {
                "source_name": "values", "target_name": "unique",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertTrue(context.variables.lookup("contains").value)
        self.assertEqual(context.variables.lookup("index").value, 1)
        self.assertEqual(context.variables.lookup("count").value, 2)
        self.assertEqual(context.variables.lookup("filtered").value, [{"score": 2.0, "active": True}])
        self.assertEqual(context.variables.lookup("unique").value, [
            1.0, {"score": 2.0, "active": True}, {"score": 2, "active": 1},
        ])

    def test_core_json_array_equality_rejects_excessive_nesting_without_crashing(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        deeply_nested = []
        current = deeply_nested
        for _ in range(1100):
            child = []
            current.append(child)
            current = child
        context = ExecutionContext()
        # Inject corrupted persisted state after normal scope validation to exercise executor guards.
        context.variables._values["items"] = [deeply_nested]
        result = ActionExecutionEngine(registry).execute(action([
            step("contains", "core.json.array-contains", {
                "source_name": "items", "target_name": "found", "value": "safe",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("found").found)

    def test_core_json_array_filter_and_contains_bound_excessive_nesting(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        deeply_nested = []
        current = deeply_nested
        for _ in range(1100):
            child = []
            current.append(child)
            current = child
        context = ExecutionContext()
        # Inject corrupted persisted state after normal scope validation to exercise executor guards.
        context.variables._values["items"] = [deeply_nested]
        for action_id, config in (
            ("core.json.array-contains", {
                "source_name": "items", "target_name": "found", "value": "safe",
            }),
            ("core.json.array-filter", {
                "source_name": "items", "target_name": "filtered",
                "match_value": "safe", "keep_matches": True,
            }),
        ):
            result = ActionExecutionEngine(registry).execute(action([
                step("bounded", action_id, config),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("found").found)
        self.assertFalse(context.lookup("filtered").found)

    def test_core_json_array_contains_uses_structural_json_equality(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [{"a": 1, "b": [2]}]})
        result = ActionExecutionEngine(registry).execute(action([
            step("contains", "core.json.array-contains", {
                "source_name": "items", "target_name": "found",
                "value": {"b": [2], "a": 1},
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertIs(context.lookup("found").value, True)
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "found", "found": True, "contains": True,
        })

    def test_core_json_array_contains_stores_false_when_missing(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [1, 2, 3]})
        result = ActionExecutionEngine(registry).execute(action([
            step("contains", "core.json.array-contains", {
                "source_name": "items", "target_name": "found", "value": 4,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertIs(context.lookup("found").value, False)

    def test_core_json_array_unique_removes_duplicates_preserving_order(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [{"a": 1, "b": 2}, {"b": 2, "a": 1}, 3, 3]})
        result = ActionExecutionEngine(registry).execute(action([
            step("unique", "core.json.array-unique", {
                "source_name": "items", "target_name": "uniqueItems",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("items").value, [{"a": 1, "b": 2}, {"b": 2, "a": 1}, 3, 3])
        self.assertEqual(context.lookup("uniqueItems").value, [{"a": 1, "b": 2}, 3])
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "uniqueItems",
            "length": 2, "removed_duplicates": 2, "unique": True,
        })

    def test_core_json_array_filter_keeps_exact_json_matches(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [{"kind": "a"}, {"kind": "b"}, {"kind": "a"}]})
        result = ActionExecutionEngine(registry).execute(action([
            step("filter", "core.json.array-filter", {
                "source_name": "items", "target_name": "filtered",
                "match_value": {"kind": "a"}, "keep_matches": True,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("items").value, [{"kind": "a"}, {"kind": "b"}, {"kind": "a"}])
        self.assertEqual(context.lookup("filtered").value, [{"kind": "a"}, {"kind": "a"}])
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "filtered",
            "keep_matches": True, "length": 2, "filtered": True,
        })

    def test_core_json_array_filter_excludes_exact_matches(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [1, 2, 1]})
        result = ActionExecutionEngine(registry).execute(action([
            step("filter", "core.json.array-filter", {
                "source_name": "items", "target_name": "filtered",
                "match_value": 1, "keep_matches": False,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("filtered").value, [2])

    def test_core_json_array_sort_orders_numbers_and_preserves_source(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [8, 2, 5]})
        result = ActionExecutionEngine(registry).execute(action([
            step("sort", "core.json.array-sort", {
                "source_name": "items", "target_name": "sorted", "order": "ascending",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("items").value, [8, 2, 5])
        self.assertEqual(context.lookup("sorted").value, [2, 5, 8])
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "sorted",
            "order": "ascending", "length": 3, "sorted": True,
        })

    def test_core_json_array_sort_supports_large_finite_integers(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        large = 10 ** 400
        context = ExecutionContext(variables={"items": [large, 2, -large]})
        result = ActionExecutionEngine(registry).execute(action([
            step("sort", "core.json.array-sort", {
                "source_name": "items", "target_name": "sorted", "order": "ascending",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("sorted").value, [-large, 2, large])

    def test_core_json_array_sort_rejects_mixed_values(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [1, "two"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("sort", "core.json.array-sort", {
                "source_name": "items", "target_name": "sorted", "order": "ascending",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("sorted").found)

    def test_core_json_array_reverse_copies_without_mutating_source(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [1, {"two": 2}, 3]})
        result = ActionExecutionEngine(registry).execute(action([
            step("reverse", "core.json.array-reverse", {
                "source_name": "items", "target_name": "reversed",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("items").value, [1, {"two": 2}, 3])
        self.assertEqual(context.lookup("reversed").value, [3, {"two": 2}, 1])
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "reversed", "length": 3, "reversed": True,
        })

    def test_core_json_array_flatten_respects_depth_and_preserves_order(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        source = [1, [2, [3, 4]], [], [[5]]]
        context = ExecutionContext(variables={"items": source})
        result = ActionExecutionEngine(registry).execute(action([
            step("flatten", "core.json.array-flatten", {
                "source_name": "items", "target_name": "flat", "depth": 2,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("items").value, source)
        self.assertEqual(context.lookup("flat").value, [1, 2, 3, 4, 5])
        self.assertEqual(context.lookup("last_result").value["depth"], 2)

    def test_core_json_array_flatten_rejects_invalid_depth(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [[1]]})
        result = ActionExecutionEngine(registry).execute(action([
            step("flatten", "core.json.array-flatten", {
                "source_name": "items", "target_name": "flat", "depth": True,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "Sub-action execution failed.")
        self.assertFalse(context.lookup("flat").found)
    def test_core_json_array_slice_copies_end_exclusive_range(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": ["a", "b", "c", "d"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("slice", "core.json.array-slice", {
                "source_name": "items", "target_name": "selected", "start": 1, "end": 3,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("items").value, ["a", "b", "c", "d"])
        self.assertEqual(context.lookup("selected").value, ["b", "c"])
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "selected",
            "start": 1, "end": 3, "length": 2, "sliced": True,
        })

    def test_core_json_array_slice_rejects_out_of_range_end(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": ["a"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("slice", "core.json.array-slice", {
                "source_name": "items", "target_name": "selected", "start": 0, "end": 2,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("selected").found)

    def test_core_json_array_concat_combines_sources_without_mutating_them(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"left": [1, 2], "right": [3, {"ok": True}]})
        result = ActionExecutionEngine(registry).execute(action([
            step("concat", "core.json.array-concat", {
                "source_name": "left", "other_source_name": "right", "target_name": "combined",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("left").value, [1, 2])
        self.assertEqual(context.lookup("right").value, [3, {"ok": True}])
        self.assertEqual(context.lookup("combined").value, [1, 2, 3, {"ok": True}])
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "left", "other_source_name": "right", "target_name": "combined",
            "length": 4, "concatenated": True,
        })

    def test_core_json_array_concat_rejects_non_array_source(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"left": [1], "right": "not-an-array"})
        result = ActionExecutionEngine(registry).execute(action([
            step("concat", "core.json.array-concat", {
                "source_name": "left", "other_source_name": "right", "target_name": "combined",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("combined").found)

    def test_core_json_array_remove_writes_copy_at_requested_index(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": ["a", "b", "c"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("remove", "core.json.array-remove", {
                "source_name": "items", "target_name": "updated", "index": 1,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("items").value, ["a", "b", "c"])
        self.assertEqual(context.lookup("updated").value, ["a", "c"])
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "updated",
            "index": 1, "length": 2, "removed": True,
        })

    def test_core_json_array_remove_rejects_missing_index(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": ["a"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("remove", "core.json.array-remove", {
                "source_name": "items", "target_name": "updated", "index": 1,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("updated").found)

    def test_core_json_array_replace_writes_copy_at_requested_index(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": ["a", "b", "c"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("replace", "core.json.array-replace", {
                "source_name": "items", "target_name": "updated", "index": 1, "value": {"id": 2},
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("items").value, ["a", "b", "c"])
        self.assertEqual(context.lookup("updated").value, ["a", {"id": 2}, "c"])
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "updated",
            "index": 1, "length": 3, "replaced": True,
        })

    def test_core_json_array_replace_rejects_missing_index(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": ["a"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("replace", "core.json.array-replace", {
                "source_name": "items", "target_name": "updated", "index": 1, "value": "b",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("updated").found)

    def test_core_json_array_insert_writes_copy_at_requested_index(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": ["a", "c"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("insert", "core.json.array-insert", {
                "source_name": "items", "target_name": "updated", "index": 1, "value": "b",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("items").value, ["a", "c"])
        self.assertEqual(context.lookup("updated").value, ["a", "b", "c"])
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "updated",
            "index": 1, "length": 3, "inserted": True,
        })

    def test_core_json_array_insert_rejects_invalid_index(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": ["a"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("insert", "core.json.array-insert", {
                "source_name": "items", "target_name": "updated", "index": 2, "value": "b",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("updated").found)

    def test_core_json_paths_reject_non_ascii_array_indexes(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": ["zero", "one"]})

        read = ActionExecutionEngine(registry).execute(action([
            step("read-unicode-index", "core.json.get-path", {
                "source_name": "payload", "path": "١", "variable_name": "result",
            }),
        ]), context=context)
        self.assertEqual(read.status, ActionExecutionStatus.COMPLETED)
        self.assertFalse(context.lookup("last_result").value["found"])
        self.assertFalse(context.lookup("result").found)

        update = ActionExecutionEngine(registry).execute(action([
            step("update-unicode-index", "core.json.set-path", {
                "source_name": "payload", "target_name": "updated", "path": "١", "value": "changed",
            }),
        ]), context=context)
        self.assertEqual(update.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("payload").value, ["zero", "one"])
        self.assertFalse(context.variables.lookup("updated").found)

        delete = ActionExecutionEngine(registry).execute(action([
            step("delete-unicode-index", "core.json.delete-path", {
                "source_name": "payload", "target_name": "deleted", "path": "١",
            }),
        ]), context=context)
        self.assertEqual(delete.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("payload").value, ["zero", "one"])
        self.assertFalse(context.variables.lookup("deleted").found)

    def test_core_json_delete_path_removes_nested_property_from_copy(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"user": {"name": "Ada", "active": True}}})
        result = ActionExecutionEngine(registry).execute(action([
            step("delete-path", "core.json.delete-path", {
                "source_name": "payload", "target_name": "updated", "path": "user.name",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("payload").value, {"user": {"name": "Ada", "active": True}})
        self.assertEqual(context.lookup("updated").value, {"user": {"active": True}})
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "payload", "target_name": "updated", "path": "user.name", "deleted": True,
        })

    def test_core_json_delete_path_supports_array_indexes_and_rejects_missing_paths(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"items": ["a", "b", "c"]}})
        removed = ActionExecutionEngine(registry).execute(action([
            step("delete-index", "core.json.delete-path", {
                "source_name": "payload", "target_name": "updated", "path": "items.1",
            }),
        ]), context=context)
        self.assertEqual(removed.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("updated").value, {"items": ["a", "c"]})
        missing = ActionExecutionEngine(registry).execute(action([
            step("delete-missing", "core.json.delete-path", {
                "source_name": "payload", "target_name": "notWritten", "path": "items.9",
            }),
        ]), context=context)
        self.assertEqual(missing.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("notWritten").found)

    def test_core_json_set_path_updates_copy_and_creates_nested_objects(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"user": {"name": "Ada"}}})
        result = ActionExecutionEngine(registry).execute(action([
            step("set-path", "core.json.set-path", {
                "source_name": "payload", "target_name": "updated",
                "path": "user.profile.city", "value": "The Hague",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("payload").value, {"user": {"name": "Ada"}})
        self.assertEqual(context.lookup("updated").value, {
            "user": {"name": "Ada", "profile": {"city": "The Hague"}},
        })
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "payload", "target_name": "updated",
            "path": "user.profile.city", "updated": True,
        })

    def test_core_json_path_updates_fail_closed_on_excessively_deep_values(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        deeply_nested = {}
        cursor = deeply_nested
        for _ in range(1100):
            child = {}
            cursor["child"] = child
            cursor = child
        context = ExecutionContext(variables={"payload": {}})
        # Inject invalid persisted data after scope validation to exercise mutation guards.
        context.variables._values["payload"] = deeply_nested
        for operation, config in (
            ("core.json.set-path", {"value": "new"}),
            ("core.json.delete-path", {}),
        ):
            with self.subTest(operation=operation):
                step_config = {
                    "source_name": "payload", "target_name": "result", "path": "child",
                    **config,
                }
                result = ActionExecutionEngine(registry).execute(action([
                    step("path", operation, step_config),
                ]), context=context)
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertFalse(context.lookup("result").found)

    def test_core_json_delete_path_honors_cancellation_before_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"user": {"name": "Ada"}}})
        cancellation = threading.Event()
        cancellation.set()
        result = ActionExecutionEngine(registry).execute(action([
            step("delete", "core.json.delete-path", {
                "source_name": "payload", "target_name": "updated", "path": "user.name",
            }),
        ]), context=context, cancellation=cancellation)
        self.assertEqual(result.status, ActionExecutionStatus.CANCELLED)
        self.assertFalse(context.lookup("updated").found)

    def test_core_json_set_path_does_not_replace_existing_null_parent(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"profile": None}})
        result = ActionExecutionEngine(registry).execute(action([
            step("set-path", "core.json.set-path", {
                "source_name": "payload", "target_name": "updated",
                "path": "profile.city", "value": "The Hague",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("payload").value, {"profile": None})
        self.assertFalse(context.lookup("updated").found)

    def test_core_json_set_path_updates_existing_nested_array_indexes(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"users": [{"name": "Ada"}, {"name": "Lin"}]}})
        result = ActionExecutionEngine(registry).execute(action([
            step("set-path", "core.json.set-path", {
                "source_name": "payload", "target_name": "updated",
                "path": "users.1.name", "value": "Grace",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("payload").value["users"][1]["name"], "Lin")
        self.assertEqual(context.lookup("updated").value["users"][1]["name"], "Grace")

    def test_core_json_set_path_supports_array_root_and_rejects_out_of_range_indexes(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": [{"name": "Ada"}]})
        updated = ActionExecutionEngine(registry).execute(action([
            step("set-path", "core.json.set-path", {
                "source_name": "payload", "target_name": "updated",
                "path": "0.name", "value": "Grace",
            }),
        ]), context=context)
        self.assertEqual(updated.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("updated").value, [{"name": "Grace"}])
        invalid = ActionExecutionEngine(registry).execute(action([
            step("set-path", "core.json.set-path", {
                "source_name": "payload", "target_name": "invalid",
                "path": "2.name", "value": "Lin",
            }),
        ]), context=context)
        self.assertEqual(invalid.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("invalid").found)

    def test_core_json_set_path_rejects_non_object_parent_and_honors_cancellation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"user": ["Ada"]}})
        failed = ActionExecutionEngine(registry).execute(action([
            step("set-path", "core.json.set-path", {
                "source_name": "payload", "target_name": "updated",
                "path": "user.name", "value": "Lin",
            }),
        ]), context=context)
        self.assertEqual(failed.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("updated").found)
        cancellation = threading.Event()
        cancellation.set()
        cancelled = ActionExecutionEngine(registry).execute(action([
            step("set-path", "core.json.set-path", {
                "source_name": "payload", "target_name": "updated",
                "path": "user.name", "value": "Lin",
            }),
        ]), context=context, cancellation=cancellation)
        self.assertEqual(cancelled.status, ActionExecutionStatus.CANCELLED)

    def test_core_json_array_append_writes_new_array_without_mutating_source(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [1, {"name": "Ada"}]})
        result = ActionExecutionEngine(registry).execute(action([
            step("append", "core.json.array-append", {
                "source_name": "items", "target_name": "updatedItems", "value": {"name": "Lin"},
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("items").value, [1, {"name": "Ada"}])
        self.assertEqual(context.lookup("updatedItems").value, [1, {"name": "Ada"}, {"name": "Lin"}])
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "items", "target_name": "updatedItems", "length": 3,
        })

    def test_core_json_array_append_rejects_oversized_result_without_mutating_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": [], "updated": ["preserve"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("append", "core.json.array-append", {
                "source_name": "items", "target_name": "updated", "value": "x" * 16_384,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("updated").value, ["preserve"])

    def test_core_json_array_append_rejects_non_array_and_invalid_config(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"items": "not-an-array"})
        invalid = ActionExecutionEngine(registry).execute(action([
            step("append", "core.json.array-append", {
                "source_name": "items", "target_name": "updated", "value": 1,
            }),
        ]), context=context)
        self.assertEqual(invalid.status, ActionExecutionStatus.FAILED)
        self.assertFalse(context.lookup("updated").found)
        cancellation = threading.Event()
        cancellation.set()
        cancelled = ActionExecutionEngine(registry).execute(action([
            step("append", "core.json.array-append", {
                "source_name": "items", "target_name": "updated", "value": 1, "extra": True,
            }),
        ]), context=context, cancellation=cancellation)
        self.assertEqual(cancelled.status, ActionExecutionStatus.CANCELLED)

    def test_core_json_object_keys_lists_keys_in_source_order(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"z": 1, "alpha": 2}})
        result = ActionExecutionEngine(registry).execute(action([
            step("keys", "core.json.object-keys", {
                "source_name": "payload", "target_name": "objectKeys",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("objectKeys").value, ["z", "alpha"])
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "payload", "target_name": "objectKeys",
            "keys": ["z", "alpha"], "count": 2, "listed": True,
        })

    def test_core_json_object_keys_rejects_non_object_and_preserves_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": [1, 2], "objectKeys": ["keep"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("keys", "core.json.object-keys", {
                "source_name": "payload", "target_name": "objectKeys",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("objectKeys").value, ["keep"])

    def test_core_json_object_keys_rejects_unpaired_surrogate_and_preserves_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {}, "objectKeys": ["keep"]})
        # Inject invalid persisted data after normal context validation to exercise executor guards.
        context.variables._values["payload"] = {"\ud800": 1}
        self.assertEqual(ord(next(iter(context.variables.lookup("payload").value))), 0xD800)
        result = ActionExecutionEngine(registry).execute(action([
            step("keys", "core.json.object-keys", {
                "source_name": "payload", "target_name": "objectKeys",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("objectKeys").value, ["keep"])

    def test_core_json_object_values_rejects_unpaired_surrogate_and_preserves_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {}, "objectValues": ["keep"]})
        # Inject invalid persisted data after normal context validation to exercise executor guards.
        context.variables._values["payload"] = {"broken": "\ud800"}
        result = ActionExecutionEngine(registry).execute(action([
            step("values", "core.json.object-values", {
                "source_name": "payload", "target_name": "objectValues",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("objectValues").value, ["keep"])

    def test_core_json_object_values_lists_values_in_source_order(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        source = {"z": {"enabled": True}, "alpha": [1, "two"], "nil": None}
        context = ExecutionContext(variables={"payload": source})
        result = ActionExecutionEngine(registry).execute(action([
            step("values", "core.json.object-values", {
                "source_name": "payload", "target_name": "objectValues",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("objectValues").value, list(source.values()))
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "payload", "target_name": "objectValues",
            "values": list(source.values()), "count": 3, "listed": True,
        })
        self.assertEqual(context.lookup("payload").value, source)

    def test_core_json_object_values_rejects_non_object_and_preserves_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": [1, 2], "objectValues": ["keep"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("values", "core.json.object-values", {
                "source_name": "payload", "target_name": "objectValues",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("objectValues").value, ["keep"])

    def test_core_json_object_size_counts_properties_and_preserves_source(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        source = {"first": 1, "second": {"nested": True}}
        context = ExecutionContext(variables={"payload": source})
        result = ActionExecutionEngine(registry).execute(action([
            step("size", "core.json.object-size", {
                "source_name": "payload", "target_name": "objectSize",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("objectSize").value, 2)
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "payload", "target_name": "objectSize",
            "count": 2, "size": 2,
        })
        self.assertEqual(context.lookup("payload").value, source)

    def test_core_json_object_size_rejects_non_object_and_preserves_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": [], "objectSize": 9})
        result = ActionExecutionEngine(registry).execute(action([
            step("size", "core.json.object-size", {
                "source_name": "payload", "target_name": "objectSize",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("objectSize").value, 9)

    def test_core_json_object_has_key_stores_true_and_false(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"": None, "present": False}})
        result = ActionExecutionEngine(registry).execute(action([
            step("has", "core.json.object-has-key", {
                "source_name": "payload", "key": "", "target_name": "hasKey",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertIs(context.lookup("hasKey").value, True)
        result = ActionExecutionEngine(registry).execute(action([
            step("missing", "core.json.object-has-key", {
                "source_name": "payload", "key": "missing", "target_name": "hasKey",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertIs(context.lookup("hasKey").value, False)
        self.assertFalse(context.lookup("last_result").value["found"])

    def test_core_json_object_has_key_rejects_non_object_and_preserves_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": [], "hasKey": "keep"})
        result = ActionExecutionEngine(registry).execute(action([
            step("has", "core.json.object-has-key", {
                "source_name": "payload", "key": "x", "target_name": "hasKey",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("hasKey").value, "keep")

    def test_core_json_object_defaults_only_fill_missing_properties(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        source = {"name": "Ada", "active": False, "score": 0, "nickname": None}
        defaults = {"name": "Guest", "active": True, "score": 10, "theme": "dark", "nickname": "anon"}
        context = ExecutionContext(variables={"profile": source, "fallbacks": defaults})
        result = ActionExecutionEngine(registry).execute(action([
            step("defaults", "core.json.object-defaults", {
                "source_name": "profile", "defaults_name": "fallbacks", "target_name": "resolved",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("resolved").value, {
            "name": "Ada", "active": False, "score": 0, "nickname": None, "theme": "dark",
        })
        self.assertEqual(context.lookup("last_result").value["applied_defaults"], 1)
        self.assertEqual(context.lookup("profile").value, source)
        self.assertEqual(context.lookup("fallbacks").value, defaults)

    def test_core_json_object_defaults_rejects_non_object_and_preserves_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"profile": [], "fallbacks": {"theme": "dark"}, "resolved": {"old": True}})
        result = ActionExecutionEngine(registry).execute(action([
            step("defaults", "core.json.object-defaults", {
                "source_name": "profile", "defaults_name": "fallbacks", "target_name": "resolved",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("resolved").value, {"old": True})
    def test_core_json_object_merge_applies_overlay_without_mutating_sources(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        base = {"first": 1, "shared": "base"}
        overlay = {"shared": "overlay", "last": 3}
        context = ExecutionContext(variables={"base": base, "overlay": overlay})
        result = ActionExecutionEngine(registry).execute(action([
            step("merge", "core.json.object-merge", {
                "source_name": "base", "overlay_name": "overlay", "target_name": "merged",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("merged").value, {
            "first": 1, "shared": "overlay", "last": 3,
        })
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "base", "overlay_name": "overlay",
            "target_name": "merged", "merged": True, "count": 3,
        })
        self.assertEqual(context.lookup("base").value, base)
        self.assertEqual(context.lookup("overlay").value, overlay)

    def test_core_json_object_merge_rejects_non_object_and_preserves_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"base": {}, "overlay": [], "merged": {"keep": True}})
        result = ActionExecutionEngine(registry).execute(action([
            step("merge", "core.json.object-merge", {
                "source_name": "base", "overlay_name": "overlay", "target_name": "merged",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("merged").value, {"keep": True})

    def test_core_json_object_pick_selects_requested_properties_in_source_order(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        source = {"first": 1, "second": 2, "third": 3}
        context = ExecutionContext(variables={
            "payload": source, "selectedKeys": ["third", "first", "missing", "third"],
        })
        result = ActionExecutionEngine(registry).execute(action([
            step("pick", "core.json.object-pick", {
                "source_name": "payload", "keys_name": "selectedKeys", "target_name": "picked",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("picked").value, {"first": 1, "third": 3})
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "payload", "keys_name": "selectedKeys",
            "target_name": "picked", "object": {"first": 1, "third": 3}, "count": 2,
        })
        self.assertEqual(context.lookup("payload").value, source)

    def test_core_json_object_pick_rejects_invalid_key_array_and_preserves_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={
            "payload": {"a": 1}, "selectedKeys": ["a", 2], "picked": {"keep": True},
        })
        result = ActionExecutionEngine(registry).execute(action([
            step("pick", "core.json.object-pick", {
                "source_name": "payload", "keys_name": "selectedKeys", "target_name": "picked",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("picked").value, {"keep": True})

    def test_core_json_object_pick_observes_cancellation_during_key_validation(self):
        class CancellingKeys(list):
            def __iter__(self):
                yield "a"
                cancellation.set()
                yield "b"

        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        cancellation = threading.Event()
        context = ExecutionContext(variables={
            "payload": {"a": 1, "b": 2},
            "selectedKeys": CancellingKeys(["a", "b"]),
            "picked": {"keep": True},
        })
        result = ActionExecutionEngine(registry).execute(action([
            step("pick", "core.json.object-pick", {
                "source_name": "payload", "keys_name": "selectedKeys", "target_name": "picked",
            }),
        ]), context=context, cancellation=cancellation)
        self.assertEqual(result.status, ActionExecutionStatus.CANCELLED)
        self.assertEqual(context.lookup("picked").value, {"keep": True})

    def test_core_json_object_omit_excludes_requested_properties_in_source_order(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        source = {"first": 1, "second": 2, "third": 3}
        context = ExecutionContext(variables={
            "payload": source, "excludedKeys": ["second", "missing", "second"],
        })
        result = ActionExecutionEngine(registry).execute(action([
            step("omit", "core.json.object-omit", {
                "source_name": "payload", "keys_name": "excludedKeys", "target_name": "filtered",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("filtered").value, {"first": 1, "third": 3})
        self.assertEqual(context.lookup("payload").value, source)
        self.assertEqual(context.lookup("last_result").value["count"], 2)

    def test_core_json_object_omit_rejects_non_string_selector_and_preserves_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={
            "payload": {"keep": True}, "excludedKeys": [False], "filtered": {"old": True},
        })
        result = ActionExecutionEngine(registry).execute(action([
            step("omit", "core.json.object-omit", {
                "source_name": "payload", "keys_name": "excludedKeys", "target_name": "filtered",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("filtered").value, {"old": True})
    def test_core_json_object_from_entries_reconstructs_object_and_rejects_duplicate_keys(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        entries = [["alpha", 1], ["beta", {"enabled": True}], ["gamma", None]]
        context = ExecutionContext(variables={"objectEntries": entries})
        result = ActionExecutionEngine(registry).execute(action([
            step("from-entries", "core.json.object-from-entries", {
                "source_name": "objectEntries", "target_name": "payload",
            }),
        ]), context=context)
        expected = {"alpha": 1, "beta": {"enabled": True}, "gamma": None}
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("payload").value, expected)
        self.assertEqual(context.lookup("last_result").value["object"], expected)
        self.assertEqual(context.lookup("objectEntries").value, entries)

    def test_core_json_object_from_entries_rejects_duplicate_keys_without_writing(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"pairs": [["x", 1], ["x", 2]], "target": "unchanged"})
        result = ActionExecutionEngine(registry).execute(action([
            step("from-entries", "core.json.object-from-entries", {
                "source_name": "pairs", "target_name": "target",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("target").value, "unchanged")

    def test_core_json_object_values_preserves_source_order_and_null_values(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        source = {"alpha": 1, "beta": {"enabled": True}, "gamma": None}
        context = ExecutionContext(variables={"payload": source})
        result = ActionExecutionEngine(registry).execute(action([
            step("values", "core.json.object-values", {
                "source_name": "payload", "target_name": "objectValues",
            }),
        ]), context=context)
        expected = [1, {"enabled": True}, None]
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("objectValues").value, expected)
        self.assertEqual(context.lookup("last_result").value["values"], expected)
        self.assertEqual(context.lookup("payload").value, source)

    def test_core_json_object_entries_lists_key_value_pairs_in_source_order(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        source = {"alpha": 1, "beta": {"enabled": True}, "gamma": None}
        context = ExecutionContext(variables={"payload": source})
        result = ActionExecutionEngine(registry).execute(action([
            step("entries", "core.json.object-entries", {
                "source_name": "payload", "target_name": "objectEntries",
            }),
        ]), context=context)
        expected = [["alpha", 1], ["beta", {"enabled": True}], ["gamma", None]]
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("objectEntries").value, expected)
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "payload", "target_name": "objectEntries",
            "entries": expected, "count": 3, "listed": True,
        })
        self.assertEqual(context.lookup("payload").value, source)

    def test_core_json_object_entries_rejects_non_object_and_preserves_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": [1], "objectEntries": ["keep"]})
        result = ActionExecutionEngine(registry).execute(action([
            step("entries", "core.json.object-entries", {
                "source_name": "payload", "target_name": "objectEntries",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("objectEntries").value, ["keep"])

    def test_core_json_get_path_reads_nested_object_and_array_values(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"users": [{"name": "Ada"}, {"name": "Lin"}]}})
        observed = []
        registry.register("test.capture", lambda config, ctx, cancel: observed.append(ctx.lookup("last_result").value))
        result = ActionExecutionEngine(registry).execute(action([
            step("lookup", "core.json.get-path", {
                "source_name": "payload", "path": "users.1.name", "variable_name": "selectedName",
            }),
            step("capture", "test.capture"),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("selectedName").value, "Lin")
        self.assertEqual(observed, [{
            "source_name": "payload", "path": "users.1.name",
            "variable_name": "selectedName", "found": True, "value": "Lin",
        }])

    def test_core_json_paths_support_rfc6901_escaped_property_names(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={
            "payload": {"profile.name": {"a/b": {"tilde~key": [11, 22]}}},
        })
        result = ActionExecutionEngine(registry).execute(action([
            step("read", "core.json.get-path", {
                "source_name": "payload", "path": "/profile.name/a~1b/tilde~0key/1",
                "variable_name": "selected",
            }),
            step("write", "core.json.set-path", {
                "source_name": "payload", "path": "/profile.name/a~1b/tilde~0key/0",
                "value": 99, "target_name": "updated",
            }),
            step("delete", "core.json.delete-path", {
                "source_name": "updated", "path": "/profile.name/a~1b/tilde~0key/1",
                "target_name": "deleted",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("selected").value, 22)
        self.assertEqual(context.lookup("updated").value["profile.name"]["a/b"]["tilde~key"], [99, 22])
        self.assertEqual(context.lookup("deleted").value["profile.name"]["a/b"]["tilde~key"], [99])

    def test_core_json_paths_reject_malformed_rfc6901_escape_sequences(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={
            "payload": {"a~2b": "must-not-match"}, "selected": "keep",
        })
        result = ActionExecutionEngine(registry).execute(action([
            step("read", "core.json.get-path", {
                "source_name": "payload", "path": "/a~2b", "variable_name": "selected",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "Sub-action execution failed.")
        self.assertEqual(context.lookup("selected").value, "keep")
    def test_core_json_get_path_validates_config_and_honors_cancellation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"payload": {"value": 1}})
        invalid = ActionExecutionEngine(registry).execute(action([
            step("lookup", "core.json.get-path", {
                "source_name": "payload", "path": "..value", "variable_name": "result",
            }),
        ]), context=context)
        self.assertEqual(invalid.status, ActionExecutionStatus.FAILED)
        cancellation = threading.Event()
        cancellation.set()
        cancelled = ActionExecutionEngine(registry).execute(action([
            step("lookup", "core.json.get-path", {
                "source_name": "payload", "path": "value", "variable_name": "result",
            }),
        ]), context=context, cancellation=cancellation)
        self.assertEqual(cancelled.status, ActionExecutionStatus.CANCELLED)
        self.assertFalse(context.lookup("result").found)

    def test_core_text_split_respects_part_limit_and_preserves_remainder(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "one,two,three,four"})
        result = ActionExecutionEngine(registry).execute(action([
            step("split", "core.text.split", {
                "source_name": "source", "target_name": "parts",
                "delimiter": ",", "max_parts": 3,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("parts").value, ["one", "two", "three,four"])

    def test_core_text_split_rejects_empty_delimiter_and_invalid_part_limit(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "one,two", "parts": ["keep"]})
        for delimiter, max_parts in (("", 2), (",", 0), (",", True)):
            result = ActionExecutionEngine(registry).execute(action([
                step("split", "core.text.split", {
                    "source_name": "source", "target_name": "parts",
                    "delimiter": delimiter, "max_parts": max_parts,
                }),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
            self.assertEqual(context.lookup("parts").value, ["keep"])

    def test_core_text_replace_supports_case_modes_and_single_or_all_replacement(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "Twitch twitch TWITCH"})
        base = {"source_name": "source", "target_name": "result", "search": "twitch",
                "replacement": "stream", "case_sensitive": False}
        for replace_all, expected in ((False, "stream twitch TWITCH"),
                                      (True, "stream stream stream")):
            config = {**base, "replace_all": replace_all}
            result = ActionExecutionEngine(registry).execute(action([
                step("replace", "core.text.replace", config),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
            self.assertEqual(context.lookup("result").value, expected)

    def test_core_text_replace_case_insensitive_uses_unicode_casefold_boundaries(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "Straße STRASSE ß"})
        base = {"source_name": "source", "target_name": "result", "search": "STRASSE",
                "replacement": "stream", "case_sensitive": False}
        result = ActionExecutionEngine(registry).execute(action([
            step("replace", "core.text.replace", {**base, "replace_all": True}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("result").value, "stream stream ß")
        # A match must not replace only half of a case-fold expansion.
        context.variables.set("source", "ß")
        result = ActionExecutionEngine(registry).execute(action([
            step("replace", "core.text.replace", {
                **base, "search": "s", "replace_all": True,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("result").value, "ß")

    def test_core_text_replace_rejects_empty_search_and_oversized_output_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "x" * 100, "result": "keep"})
        base = {"source_name": "source", "target_name": "result", "search": "x",
                "replacement": "y" * 4096, "replace_all": True, "case_sensitive": True}
        for config in ({**base, "search": ""}, base):
            result = ActionExecutionEngine(registry).execute(action([
                step("replace", "core.text.replace", config),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
            self.assertEqual(context.lookup("result").value, "keep")

    def test_core_text_ends_with_supports_case_sensitive_and_insensitive_matching(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "Hello Streamer.BOT"})
        config = {"source_name": "source", "target_name": "matched", "suffix": ".bot"}
        for case_sensitive, expected in ((False, True), (True, False)):
            result = ActionExecutionEngine(registry).execute(action([
                step("ends", "core.text.ends-with",
                     {**config, "case_sensitive": case_sensitive}),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
            self.assertIs(context.lookup("matched").value, expected)

    def test_core_text_ends_with_rejects_empty_suffix_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "hello", "matched": "keep"})
        result = ActionExecutionEngine(registry).execute(action([
            step("ends", "core.text.ends-with", {
                "source_name": "source", "target_name": "matched",
                "suffix": "", "case_sensitive": True,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("matched").value, "keep")

    def test_core_text_starts_with_supports_case_sensitive_and_insensitive_matching(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "Hello Streamer.bot"})
        config = {"source_name": "source", "target_name": "matched", "prefix": "hello"}
        for case_sensitive, expected in ((False, True), (True, False)):
            result = ActionExecutionEngine(registry).execute(action([
                step("starts", "core.text.starts-with",
                     {**config, "case_sensitive": case_sensitive}),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
            self.assertIs(context.lookup("matched").value, expected)

    def test_core_text_starts_with_rejects_empty_prefix_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "hello", "matched": "keep"})
        result = ActionExecutionEngine(registry).execute(action([
            step("starts", "core.text.starts-with", {
                "source_name": "source", "target_name": "matched",
                "prefix": "", "case_sensitive": True,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("matched").value, "keep")

    def test_core_text_pad_pads_left_and_right_to_character_width(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "é🙂"})
        for side, expected in (("left", "..é🙂"), ("right", "é🙂..")):
            result = ActionExecutionEngine(registry).execute(action([
                step("pad", "core.text.pad", {
                    "source_name": "source", "target_name": "padded",
                    "width": 4, "side": side, "pad_character": ".",
                }),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
            self.assertEqual(context.lookup("padded").value, expected)

    def test_core_text_pad_does_not_truncate_and_rejects_invalid_character(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "already long", "padded": "keep"})
        result = ActionExecutionEngine(registry).execute(action([
            step("pad", "core.text.pad", {
                "source_name": "source", "target_name": "padded",
                "width": 3, "side": "left", "pad_character": ".",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("padded").value, "already long")
        invalid = ActionExecutionEngine(registry).execute(action([
            step("bad-pad", "core.text.pad", {
                "source_name": "source", "target_name": "padded",
                "width": 20, "side": "left", "pad_character": "..",
            }),
        ]), context=context)
        self.assertEqual(invalid.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("padded").value, "already long")

    def test_core_text_slice_extracts_character_range(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "Aé🙂Z"})
        result = ActionExecutionEngine(registry).execute(action([
            step("slice", "core.text.slice", {
                "source_name": "source", "target_name": "part", "start": 1, "end": 3,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("part").value, "é🙂")

    def test_core_text_slice_rejects_reversed_range_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "hello", "part": "keep"})
        result = ActionExecutionEngine(registry).execute(action([
            step("slice", "core.text.slice", {
                "source_name": "source", "target_name": "part", "start": 4, "end": 2,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("part").value, "keep")

    def test_core_text_length_counts_characters_and_utf8_bytes(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "Aé🙂"})
        config = {"source_name": "source", "target_name": "length", "unit": "characters"}
        for unit, expected in (("characters", 3), ("bytes", 7)):
            result = ActionExecutionEngine(registry).execute(action([
                step("length", "core.text.length", {**config, "unit": unit}),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
            self.assertEqual(context.lookup("length").value, expected)

    def test_core_text_length_rejects_invalid_unit_and_preserves_destination(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "hello", "length": 99})
        result = ActionExecutionEngine(registry).execute(action([
            step("length", "core.text.length", {
                "source_name": "source", "target_name": "length", "unit": "words",
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("length").value, 99)

    def test_core_text_contains_supports_case_sensitive_and_insensitive_search(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "Hello STREAMER Bot"})
        base = {"source_name": "source", "target_name": "found", "search": "streamer"}
        for case_sensitive, expected in ((False, True), (True, False)):
            result = ActionExecutionEngine(registry).execute(action([
                step("contains", "core.text.contains",
                     {**base, "case_sensitive": case_sensitive}),
            ]), context=context)
            self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
            self.assertIs(context.lookup("found").value, expected)

    def test_core_text_case_insensitive_matches_respect_unicode_casefold_boundaries(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "ßx xß"})
        cases = (
            ("core.text.contains", "search", "s", False),
            ("core.text.starts-with", "prefix", "s", False),
            ("core.text.ends-with", "suffix", "s", False),
            ("core.text.contains", "search", "ss", True),
            ("core.text.starts-with", "prefix", "ss", True),
            ("core.text.ends-with", "suffix", "ss", True),
        )
        for executor, key, value, expected in cases:
            with self.subTest(executor=executor, value=value):
                config = {"source_name": "source", "target_name": "matched",
                          key: value, "case_sensitive": False}
                result = ActionExecutionEngine(registry).execute(action([
                    step("match", executor, config),
                ]), context=context)
                self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
                self.assertIs(context.lookup("matched").value, expected)
    def test_core_text_contains_rejects_empty_search_and_preserves_destination(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "hello", "found": "keep"})
        result = ActionExecutionEngine(registry).execute(action([
            step("contains", "core.text.contains", {
                "source_name": "source", "target_name": "found",
                "search": "", "case_sensitive": True,
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("found").value, "keep")

    def test_core_text_join_joins_text_items_and_can_skip_empty_items(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"parts": ["alpha", "", "beta"]})
        config = {"source_name": "parts", "target_name": "joined",
                  "delimiter": " | ", "skip_empty": True}
        result = ActionExecutionEngine(registry).execute(action([
            step("join", "core.text.join", config),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("joined").value, "alpha | beta")

    def test_core_text_join_rejects_non_text_and_oversized_results_without_mutation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"parts": ["ok", 7], "joined": "keep"})
        config = {"source_name": "parts", "target_name": "joined",
                  "delimiter": ",", "skip_empty": False}
        result = ActionExecutionEngine(registry).execute(action([
            step("join", "core.text.join", config),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("joined").value, "keep")
        context.variables.set("parts", ["x" * 9000, "y" * 9000])
        result = ActionExecutionEngine(registry).execute(action([
            step("join", "core.text.join", config),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("joined").value, "keep")

    def test_core_text_transform_supports_common_operations_and_bounded_output(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": "  Hello STREAMER Bot  "})
        for operation, expected in (
            ("trim", "Hello STREAMER Bot"),
            ("lower", "  hello streamer bot  "),
            ("upper", "  HELLO STREAMER BOT  "),
            ("title", "  Hello Streamer Bot  "),
            ("capitalize", "  hello streamer bot  "),
            ("reverse", "  toB REMAERTS olleH  "),
        ):
            with self.subTest(operation=operation):
                result = ActionExecutionEngine(registry).execute(action([
                    step("transform", "core.text.transform", {
                        "source_name": "source", "target_name": "result", "operation": operation,
                    }),
                ]), context=context)
                self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
                self.assertEqual(context.lookup("result").value, expected)

    def test_core_text_transform_rejects_invalid_sources_config_and_cancellation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": 123, "destination": "keep"})
        invalid_source = ActionExecutionEngine(registry).execute(action([
            step("transform", "core.text.transform", {
                "source_name": "source", "target_name": "destination", "operation": "upper",
            }),
        ]), context=context)
        self.assertEqual(invalid_source.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("destination").value, "keep")
        invalid_operation = ActionExecutionEngine(registry).execute(action([
            step("transform", "core.text.transform", {
                "source_name": "source", "target_name": "destination", "operation": "explode",
            }),
        ]), context=context)
        self.assertEqual(invalid_operation.status, ActionExecutionStatus.FAILED)
        self.assertEqual(context.lookup("destination").value, "keep")
        cancellation = threading.Event()
        cancellation.set()
        cancelled = ActionExecutionEngine(registry).execute(action([
            step("transform", "core.text.transform", {
                "source_name": "source", "target_name": "destination", "operation": "upper",
            }),
        ]), context=ExecutionContext(variables={"source": "hello"}), cancellation=cancellation)
        self.assertEqual(cancelled.status, ActionExecutionStatus.CANCELLED)

    def test_core_variable_delete_removes_local_value_and_preserves_parent(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        parent = ExecutionVariableScope({"inherited": "parent", "local": "parent"})
        child = ExecutionVariableScope({"local": "child"}, parent=parent)
        context = ExecutionContext(variables=child)
        result = ActionExecutionEngine(registry).execute(action([
            step("delete-local", "core.variables.delete", {"name": "local"}),
            step("delete-inherited", "core.variables.delete", {"name": "inherited"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("local").value, "parent")
        self.assertEqual(context.variables.lookup("inherited").value, "parent")
        self.assertEqual(context.lookup("last_result").value, {"name": "inherited", "deleted": False})

    def test_core_variable_delete_rejects_extra_configuration(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        result = ActionExecutionEngine(registry).execute(action([
            step("delete", "core.variables.delete", {"name": "x", "force": True}),
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)


    def test_core_variable_copy_copies_inherited_values_without_mutating_source(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": {"nested": [1, True]}, "parent": "kept"})
        observed = []
        registry.register("test.capture", lambda config, ctx, cancel: observed.append(ctx.lookup("last_result").value))
        result = ActionExecutionEngine(registry).execute(action([
            step("copy", "core.variables.copy", {"source_name": "source", "target_name": "destination"}),
            step("capture", "test.capture"),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("destination").value, {"nested": [1, True]})
        self.assertEqual(context.variables.snapshot(include_parent=False)["destination"], {"nested": [1, True]})
        self.assertEqual(context.lookup("source").value, {"nested": [1, True]})
        self.assertEqual(observed, [{"source_name": "source", "target_name": "destination", "copied": True}])

    def test_core_variable_copy_missing_source_clears_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"destination": "preserve"})
        result = ActionExecutionEngine(registry).execute(action([
            step("copy", "core.variables.copy", {"source_name": "missing", "target_name": "destination"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("destination").value, "")
        self.assertEqual(context.lookup("last_result").value, {
            "source_name": "missing", "target_name": "destination", "copied": False,
        })

    def test_core_variable_copy_rejects_bad_config_and_honors_cancellation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": 1})
        invalid = ActionExecutionEngine(registry).execute(action([
            step("copy", "core.variables.copy", {"source_name": "source", "target_name": "copy", "extra": True}),
        ]), context=context)
        self.assertEqual(invalid.status, ActionExecutionStatus.FAILED)
        cancellation = threading.Event()
        cancellation.set()
        cancelled = ActionExecutionEngine(registry).execute(action([
            step("copy", "core.variables.copy", {"source_name": "source", "target_name": "copy"}),
        ]), context=context, cancellation=cancellation)
        self.assertEqual(cancelled.status, ActionExecutionStatus.CANCELLED)
        self.assertFalse(context.lookup("copy").found)

    def test_core_variables_clear_removes_only_current_scope_and_publishes_count(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        parent = ExecutionContext(variables={"inherited": "parent", "shared": "parent"})
        context = parent.child()
        context.variables.set("shared", "child")
        context.variables.set("temporary", True)
        observed = []
        registry.register("test.capture", lambda config, ctx, cancel: observed.append(ctx.lookup("last_result").value))
        result = ActionExecutionEngine(registry).execute(action([
            step("clear", "core.variables.clear", {}),
            step("capture", "test.capture"),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.snapshot(include_parent=False), {
            "last_result": {"operation": "clear", "removed": 2},
            "step.clear.result": {"operation": "clear", "removed": 2},
        })
        self.assertEqual(context.lookup("temporary").found, False)
        self.assertEqual(context.lookup("shared").value, "parent")
        self.assertEqual(parent.lookup("shared").value, "parent")
        self.assertEqual(observed, [{"operation": "clear", "removed": 2}])

    def test_core_variables_clear_rejects_configuration_and_honors_cancellation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"keep": True})
        invalid = ActionExecutionEngine(registry).execute(action([
            step("clear", "core.variables.clear", {"name": "unexpected"}),
        ]), context=context)
        self.assertEqual(invalid.status, ActionExecutionStatus.FAILED)
        self.assertTrue(context.lookup("keep").found)
        cancellation = threading.Event()
        cancellation.set()
        cancelled = ActionExecutionEngine(registry).execute(action([
            step("clear", "core.variables.clear", {}),
        ]), context=context, cancellation=cancellation)
        self.assertEqual(cancelled.status, ActionExecutionStatus.CANCELLED)
        self.assertTrue(context.lookup("keep").found)

    def test_core_variable_get_or_default_preserves_present_and_json_defaults(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext()
        context.variables.set("present", None)
        result = ActionExecutionEngine(registry).execute(action([
            step("present", "core.variables.get-or-default", {
                "name": "present", "destination": "value", "default_value": {"fallback": True},
            }),
            step("missing", "core.variables.get-or-default", {
                "name": "absent", "destination": "fallback", "default_value": [1, False],
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertIsNone(context.variables.lookup("value").value)
        self.assertEqual(context.variables.lookup("fallback").value, [1, False])
        self.assertEqual(context.lookup("last_result").value, {
            "name": "absent", "destination": "fallback", "found": False,
            "used_default": True, "value": [1, False],
        })

    def test_core_argument_copy_or_default_preserves_present_and_json_defaults(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext()
        context.arguments.set("present", None)
        result = ActionExecutionEngine(registry).execute(action([
            step("present", "core.arguments.copy-or-default", {
                "name": "present", "variable_name": "value", "default_value": {"fallback": True},
            }),
            step("missing", "core.arguments.copy-or-default", {
                "name": "absent", "variable_name": "fallback", "default_value": [1, False],
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertIsNone(context.variables.lookup("value").value)
        self.assertEqual(context.variables.lookup("fallback").value, [1, False])
        self.assertEqual(context.lookup("last_result").value, {
            "name": "absent", "variable_name": "fallback", "found": False,
            "used_default": True, "value": [1, False],
        })

    def test_core_argument_get_or_empty_preserves_present_values(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext()
        context.arguments.set("present", None)
        result = ActionExecutionEngine(registry).execute(action([
            step("present", "core.arguments.get-or-empty", {"name": "present", "variable_name": "value"}),
            step("missing", "core.arguments.get-or-empty", {"name": "absent", "variable_name": "fallback"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertIsNone(context.variables.lookup("value").value)
        self.assertEqual(context.variables.lookup("fallback").value, "")
        self.assertEqual(context.lookup("last_result").value, {
            "name": "absent", "variable_name": "fallback", "found": False, "used_default": True,
        })

    def test_core_argument_to_variable_copies_value_and_clears_missing_variable(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext()
        context.arguments.set("payload", {"nested": [1, False]})
        result = ActionExecutionEngine(registry).execute(action([
            step("copy", "core.arguments.to-variable", {"name": "payload", "variable_name": "copied"}),
            step("missing", "core.arguments.to-variable", {"name": "absent", "variable_name": "fallback"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("copied").value, {"nested": [1, False]})
        self.assertEqual(context.variables.lookup("fallback").value, "")
        self.assertEqual(context.lookup("last_result").value, {
            "name": "absent", "variable_name": "fallback", "found": False, "value": None,
        })

    def test_core_variable_to_argument_copies_value_and_clears_missing_argument(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext()
        context.variables.set("payload", {"nested": [1, False]})
        result = ActionExecutionEngine(registry).execute(action([
            step("copy", "core.variables.to-argument", {"variable_name": "payload", "name": "copied"}),
            step("missing", "core.variables.to-argument", {"variable_name": "absent", "name": "fallback"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.arguments.lookup("copied").value, {"nested": [1, False]})
        self.assertEqual(context.arguments.lookup("fallback").value, "")
        self.assertEqual(context.lookup("last_result").value, {
            "variable_name": "absent", "name": "fallback", "found": False, "value": None,
        })

    def test_core_argument_get_or_default_preserves_present_value_and_default_type(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"configured": 0})
        result = ActionExecutionEngine(registry).execute(action([
            step("present", "core.arguments.get-or-default", {
                "name": "configured", "variable_name": "presentValue", "default_value": 42,
            }),
            step("missing", "core.arguments.get-or-default", {
                "name": "absent", "variable_name": "fallbackValue", "default_value": {"enabled": True},
            }),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("presentValue").value, 0)
        self.assertEqual(context.variables.lookup("fallbackValue").value, {"enabled": True})
        self.assertEqual(context.lookup("last_result").value, {
            "name": "absent", "found": False, "used_default": True, "value": {"enabled": True},
        })

    def test_core_argument_to_variable_copies_values_and_clears_missing_target(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"payload": {"nested": [1, 2]}})
        context.variables.set("destination", "stale")
        result = ActionExecutionEngine(registry).execute(action([
            step("copy", "core.arguments.to-variable", {"name": "payload", "variable_name": "destination"}),
            step("missing", "core.arguments.to-variable", {"name": "absent", "variable_name": "destination"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("destination").value, "")
        self.assertEqual(context.lookup("last_result").value, {
            "name": "absent", "variable_name": "destination", "found": False, "value": None,
        })

    def test_core_argument_get_type_distinguishes_json_values_and_missing(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"flag": False, "items": [], "nothing": None, "count": 3})
        result = ActionExecutionEngine(registry).execute(action([
            step("bool", "core.arguments.get-type", {"name": "flag", "variable_name": "boolType"}),
            step("array", "core.arguments.get-type", {"name": "items", "variable_name": "arrayType"}),
            step("null", "core.arguments.get-type", {"name": "nothing", "variable_name": "nullType"}),
            step("missing", "core.arguments.get-type", {"name": "absent", "variable_name": "missingType"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual([context.variables.lookup(name).value for name in
                          ("boolType", "arrayType", "nullType", "missingType")],
                         ["boolean", "array", "null", "missing"])
        self.assertEqual(context.lookup("last_result").value,
                         {"name": "absent", "found": False, "type": "missing"})

    def test_core_argument_exists_stores_boolean_for_present_and_missing_names(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(arguments={"present": 0})
        result = ActionExecutionEngine(registry).execute(action([
            step("present", "core.arguments.exists", {"name": "present", "variable_name": "presentResult"}),
            step("missing", "core.arguments.exists", {"name": "missing", "variable_name": "missingResult"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertIs(context.variables.lookup("presentResult").value, True)
        self.assertIs(context.variables.lookup("missingResult").value, False)
        self.assertEqual(context.lookup("last_result").value, {"name": "missing", "exists": False})

    def test_core_variable_delete_removes_local_shadow_only(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        parent = ExecutionContext(variables={"shared": "parent"})
        context = parent.child()
        context.variables.set("shared", "child")
        result = ActionExecutionEngine(registry).execute(action([
            step("delete", "core.variables.delete", {"name": "shared"}),
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.lookup("shared").value, "parent")
        self.assertEqual(parent.lookup("shared").value, "parent")

    def test_core_variable_executors_honor_cancellation(self):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        cancellation = threading.Event()
        cancellation.set()
        context = ExecutionContext()
        result = ActionExecutionEngine(registry).execute(action([
            step("cancelled", "core.variables.set", {"name": "x", "value": 1}),
        ]), context=context, cancellation=cancellation)
        self.assertEqual(result.status, ActionExecutionStatus.CANCELLED)
        self.assertFalse(context.lookup("x").found)

    def test_executor_registry_rejects_duplicate_registration(self):
        registry = SubActionExecutorRegistry()
        executor = lambda config, context, cancel: None
        registry.register("noop", executor)
        with self.assertRaises(ValueError):
            registry.register("noop", executor)


class ExecutionContextScopeIntegrationTests(unittest.TestCase):
    def test_child_context_inherits_arguments_and_shadows_with_new_frame(self):
        parent = ExecutionContext(arguments={"viewer": "alice"}, variables={"count": 2})
        child = parent.child(arguments={"viewer": "bob"})
        self.assertEqual(child.lookup("viewer").value, "bob")
        self.assertEqual(parent.lookup("viewer").value, "alice")

    def test_child_context_variable_changes_do_not_mutate_parent(self):
        parent = ExecutionContext(variables={"count": 2})
        child = parent.child()
        child.variables.increment("count")
        child.variables.set("child_only", True)
        self.assertEqual(child.lookup("count").value, 3)
        self.assertEqual(parent.lookup("count").value, 2)
        self.assertFalse(parent.lookup("child_only").found)


class ExecutionHistoryIntegrationTests(unittest.TestCase):
    def test_engine_appends_completed_and_disabled_results_when_store_is_supplied(self):
        import tempfile
        from pathlib import Path
        from action_history import ActionExecutionHistoryStore
        with tempfile.TemporaryDirectory() as directory:
            history = ActionExecutionHistoryStore(Path(directory) / "history.json")
            registry = SubActionExecutorRegistry()
            registry.register("noop", lambda config, context, cancel: None)
            engine = ActionExecutionEngine(registry, history_store=history)
            engine.execute(action([step("one", "noop")]))
            engine.execute(action([], enabled=False))
            snapshot = history.snapshot()
            self.assertEqual(snapshot["retained"], 2)
            self.assertEqual(snapshot["records"][0]["status"], "not_enabled")
            self.assertEqual(snapshot["records"][1]["status"], "completed")

    def test_engine_rejects_invalid_history_store(self):
        with self.assertRaises(ValueError):
            ActionExecutionEngine(SubActionExecutorRegistry(), history_store=object())


    def test_storage_health_diagnostic_failure_is_isolated(self):
        class BrokenDiagnostics:
            def append(self, result):
                pass
            def storage_health(self):
                raise RuntimeError("private storage details")

        engine = ActionExecutionEngine(SubActionExecutorRegistry(), history_store=BrokenDiagnostics())
        health = engine.history_health()
        self.assertEqual(health["status"], "not_checked")
        self.assertEqual(health["storage"], {"status": "degraded", "category": "RuntimeError"})


    def test_storage_health_property_failure_is_isolated(self):
        class BrokenProperty:
            def append(self, result):
                pass
            @property
            def storage_health(self):
                raise OSError("private details")

        health = ActionExecutionEngine(
            SubActionExecutorRegistry(), history_store=BrokenProperty()
        ).history_health()
        self.assertEqual(health["storage"], {"status": "degraded", "category": "OSError"})

    def test_storage_health_snapshot_is_sanitized(self):
        class MalformedDiagnostics:
            def append(self, result):
                pass
            def storage_health(self):
                return {"status": object(), "category": "private diagnostic text"}

        health = ActionExecutionEngine(
            SubActionExecutorRegistry(), history_store=MalformedDiagnostics()
        ).history_health()
        self.assertEqual(health["storage"], {"status": "unknown", "category": "private diagnostic text"})


if __name__ == "__main__":
    unittest.main()


class ActionHistoryFailureIsolationTests(unittest.TestCase):
    def test_history_write_failure_does_not_change_successful_execution_result(self):
        class BrokenHistory:
            def append(self, result):
                raise OSError("disk unavailable")
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("local", lambda config, context, cancel: calls.append("ran"))
        result = ActionExecutionEngine(registry, history_store=BrokenHistory()).execute(
            action([step("one", "local")])
        )
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["ran"])

    def test_history_write_failure_does_not_mask_disabled_action_status(self):
        class BrokenHistory:
            def append(self, result):
                raise OSError("disk unavailable")
        result = ActionExecutionEngine(SubActionExecutorRegistry(), history_store=BrokenHistory()).execute(
            action([], enabled=False)
        )
        self.assertEqual(result.status, ActionExecutionStatus.NOT_ENABLED)


class ActionHistoryHealthDiagnosticsTests(unittest.TestCase):
    def test_history_health_reports_failure_and_recovers_after_success(self):
        class SwitchableHistory:
            fail = True
            def append(self, result):
                if self.fail:
                    raise OSError("private filesystem detail")
        history = SwitchableHistory()
        engine = ActionExecutionEngine(SubActionExecutorRegistry(), history_store=history)
        definition = action([])
        first = engine.execute(definition)
        self.assertEqual(first.status, ActionExecutionStatus.COMPLETED)
        degraded = engine.history_health()
        self.assertEqual(degraded["status"], "degraded")
        self.assertEqual(degraded["write_attempts"], 1)
        self.assertEqual(degraded["write_failures"], 1)
        self.assertEqual(degraded["last_failure_category"], "OSError")
        self.assertNotIn("private filesystem detail", str(degraded))
        history.fail = False
        second = engine.execute(definition)
        self.assertEqual(second.status, ActionExecutionStatus.COMPLETED)
        healthy = engine.history_health()
        self.assertEqual(healthy["status"], "healthy")
        self.assertEqual(healthy["write_attempts"], 2)
        self.assertEqual(healthy["write_failures"], 1)
        self.assertIsNotNone(healthy["last_success_at"])

    def test_history_health_reports_not_configured(self):
        engine = ActionExecutionEngine(SubActionExecutorRegistry())
        self.assertEqual(engine.history_health()["status"], "not_configured")
        class UnusedHistory:
            def append(self, result):
                raise AssertionError("not called")
        configured = ActionExecutionEngine(SubActionExecutorRegistry(), history_store=UnusedHistory())
        self.assertEqual(configured.history_health()["status"], "not_checked")

class LiveProgressObserverTests(unittest.TestCase):
    def test_engine_reports_started_and_completed_steps_without_config(self):
        registry = SubActionExecutorRegistry()
        gate = threading.Event()
        started = threading.Event()
        def slow_executor(config, context, cancel):
            started.set()
            gate.wait(2)

        registry.register("slow", slow_executor)
        updates = []
        context = ExecutionContext(metadata={"_native_action_progress": updates.append})
        worker = threading.Thread(target=lambda: ActionExecutionEngine(registry).execute(
            action([step("safe-step-id", "slow", {"private": "must-not-be-published"})]), context=context))
        worker.start()
        self.assertTrue(started.wait(1))
        self.assertEqual(updates[0]["step_id"], "safe-step-id")
        self.assertEqual(updates[0]["state"], "running")
        self.assertIn("step_started_at_monotonic", updates[0])
        gate.set()
        worker.join(2)
        self.assertEqual(updates[-1]["state"], "completed")
        self.assertNotIn("private", repr(updates))

    def test_failed_sub_action_progress_includes_safe_failure_detail(self):
        registry = SubActionExecutorRegistry()
        registry.register("fail", lambda config, context, cancel: StepExecutionOutcome(
            "Sub-action configuration is invalid.",
        ))
        updates = []
        context = ExecutionContext(metadata={"_native_action_progress": updates.append})
        result = ActionExecutionEngine(registry).execute(
            action([step("failed-step", "fail", {"secret": "never publish"})]),
            context=context,
        )
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(updates[-1]["state"], "failed")
        self.assertEqual(updates[-1]["error"], "Sub-action execution failed.")
        self.assertNotIn("secret", repr(updates))

    def test_nested_execution_progress_identifies_depth_without_arguments(self):
        from action_execution import ExecutionBudget
        registry = SubActionExecutorRegistry()
        registry.register("noop", lambda config, context, cancel: None)
        updates = []
        context = ExecutionContext(metadata={
            "_native_action_progress": updates.append,
            "_native_action_execution_budget": ExecutionBudget(time.monotonic() + 2, 10, 4, action_stack=["parent"]),
        })
        result = ActionExecutionEngine(registry).execute(action([step("child-step", "noop")]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(updates[0]["action_id"], "test-action")
        self.assertEqual(updates[0]["depth"], 1)
        self.assertNotIn("arguments", updates[0])


class ConditionalActionExecutionTests(unittest.TestCase):
    def test_membership_group_condition_uses_provider_account_and_immutable_user_identity(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config["value"]))
        seen = []
        def resolver(group_id, arguments):
            seen.append((group_id, arguments))
            return arguments.get("actor_id") == "viewer-7"
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "membership_group", "group_id": "regulars", "operator": "is_member"},
            "children": [step("inside", "test", {"value": "member"})],
        }])
        context = ExecutionContext(arguments={
            "provider": "twitch", "platform": "twitch", "account_id": "broadcaster-1",
            "actor_id": "viewer-7", "login": "mutable-login",
        }, metadata={"_native_action_membership_group_resolver": resolver})
        result = ActionExecutionEngine(registry).execute(definition, context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["member"])
        self.assertEqual(seen[0][0], "regulars")
        self.assertEqual(seen[0][1]["account_id"], "broadcaster-1")
        self.assertEqual(seen[0][1]["actor_id"], "viewer-7")

    def test_membership_group_condition_fails_closed_without_resolver_or_identity(self):
        registry = SubActionExecutorRegistry()
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "membership_group", "group_id": "regulars", "operator": "is_member"},
            "children": [],
        }])
        self.assertEqual(ActionExecutionEngine(registry).execute(definition).status, ActionExecutionStatus.FAILED)
        context = ExecutionContext(
            arguments={"provider": "twitch", "platform": "twitch", "actor_id": "viewer-7"},
            metadata={"_native_action_membership_group_resolver": lambda *_: True},
        )
        self.assertEqual(ActionExecutionEngine(registry).execute(definition, context=context).status, ActionExecutionStatus.FAILED)

    def test_membership_condition_exists_operators_cannot_mask_lookup_failure(self):
        for operator in ("exists", "not_exists", "equals"):
            with self.subTest(operator=operator):
                calls = []
                registry = SubActionExecutorRegistry()
                registry.register("test", lambda config, context, cancel: calls.append("ran"))
                definition = action([{
                    "id": "condition", "type": "condition", "enabled": True,
                    "config": {
                        "source": "membership_group", "group_id": "regulars",
                        "operator": operator, "value": True,
                    },
                    "children": [step("inside", "test")],
                }])
                context = ExecutionContext(
                    arguments={"provider": "twitch", "actor_id": "viewer-7"},
                    metadata={"_native_action_membership_group_resolver":
                        lambda *_: (_ for _ in ()).throw(OSError("membership store unavailable"))},
                )
                result = ActionExecutionEngine(registry).execute(definition, context=context)
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(calls, [])

    def test_membership_lookup_does_not_swallow_keyboard_interrupt(self):
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {
                "source": "membership_group", "group_id": "regulars",
                "operator": "is_member",
            },
            "children": [],
        }])
        calls = []
        def interrupt_resolver(*_):
            calls.append("called")
            raise KeyboardInterrupt()
        context = ExecutionContext(
            arguments={"provider": "twitch", "account_id": "broadcaster-1", "actor_id": "viewer-7"},
            metadata={"_native_action_membership_group_resolver": interrupt_resolver},
        )
        with self.assertRaises(KeyboardInterrupt):
            ActionExecutionEngine(SubActionExecutorRegistry()).execute(definition, context=context)
        self.assertEqual(calls, ["called"])

    def test_membership_condition_rejects_exists_operator_even_with_resolver(self):
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {
                "source": "membership_group", "group_id": "regulars",
                "operator": "exists",
            },
            "children": [],
        }])
        context = ExecutionContext(
            arguments={"actor_id": "viewer-7"},
            metadata={"_native_action_membership_group_resolver": lambda *_: True},
        )
        result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(definition, context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)

    def test_condition_rejects_unhashable_operator_and_invalid_auto_type(self):
        for operator, auto_type in (([], True), ({}, True), ("equals", "false"), ("equals", 1)):
            with self.subTest(operator=operator, auto_type=auto_type):
                definition = action([{
                    "id": "condition", "type": "condition", "enabled": True,
                    "config": {"source": "variable", "name": "value",
                               "operator": operator, "value": "yes",
                               "auto_type": auto_type},
                    "children": [step("child", "noop")],
                }])
                registry = SubActionExecutorRegistry()
                registry.register("noop", lambda config, context, cancel: None)
                result = ActionExecutionEngine(registry).execute(
                    definition, context=ExecutionContext(variables={"value": "yes"})
                )
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(result.error, "Condition configuration is invalid.")

    def test_group_rejects_malformed_branch_enabled_flags(self):
        for random_mode in (False, True):
            with self.subTest(random_mode=random_mode):
                definition = action([{
                    "id": "group", "type": "group", "enabled": True,
                    "config": {"random": random_mode},
                    "children": [{
                        "id": "branch", "type": "noop", "enabled": "false",
                        "config": {},
                    }],
                }])
                registry = SubActionExecutorRegistry()
                registry.register("noop", lambda config, context, cancel: None)
                result = ActionExecutionEngine(registry).execute(definition)
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(result.error, "Random group contains an invalid branch definition."
                                 if random_mode else "Group contains an invalid branch definition.")

    def test_condition_executes_children_when_variable_matches(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config["value"]))
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "score",
                       "operator": "greater_or_equal", "value": 10},
            "children": [step("inside", "test", {"value": "yes"})],
        }])
        context = ExecutionContext(variables={"score": 12})
        result = ActionExecutionEngine(registry).execute(definition, context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["yes"])
        self.assertEqual(next(record for record in result.steps if record.step_id == "condition").status,
                         StepExecutionStatus.COMPLETED)

    def test_condition_skips_children_when_comparison_is_false(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(True))
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "argument", "name": "viewer", "operator": "equals", "value": "owner"},
            "children": [step("inside", "test")],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(arguments={"viewer": "guest"}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, [])
        self.assertEqual(next(record for record in result.steps if record.step_id == "inside").status,
                         StepExecutionStatus.SKIPPED)

    def test_condition_fails_closed_for_missing_or_incomparable_values(self):
        registry = SubActionExecutorRegistry()
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "missing", "operator": "greater_than", "value": 1},
            "children": [],
        }])
        result = ActionExecutionEngine(registry).execute(definition)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        definition["subactions"][0]["config"]["operator"] = "greater_than"
        definition["subactions"][0]["config"]["name"] = "text"
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"text": "abc"}))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)


class ConditionalExistenceOperatorTests(unittest.TestCase):
    def _run(self, operator, variables):
        calls = []
        registry = SubActionExecutorRegistry()
        registry.register("record", lambda config, context, cancel: calls.append(config["value"]))
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "target",
                       "operator": operator, "auto_type": False},
            "children": [step("yes", "record", {"value": "yes"})],
            "else_children": [step("no", "record", {"value": "no"})],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables=variables))
        return result, calls

    def test_exists_and_not_exists_preserve_lookup_boolean_without_auto_type(self):
        for operator, variables, expected in (
            ("exists", {"target": "present"}, ["yes"]),
            ("exists", {}, ["no"]),
            ("not_exists", {}, ["yes"]),
            ("not_exists", {"target": "present"}, ["no"]),
        ):
            with self.subTest(operator=operator, variables=variables):
                result, calls = self._run(operator, variables)
                self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
                self.assertEqual(calls, expected)


class RuntimeSafetyCheckExceptionTests(unittest.TestCase):
    def test_safety_check_does_not_swallow_keyboard_interrupt(self):
        registry = SubActionExecutorRegistry()
        registry.register("record", lambda config, context, cancel: None)
        context = ExecutionContext(metadata={
            "_native_action_safety_check": lambda: (_ for _ in ()).throw(KeyboardInterrupt())
        })
        with self.assertRaises(KeyboardInterrupt):
            ActionExecutionEngine(registry).execute(
                action([step("run", "record", {})]), context=context)

class LoopFrameMetadataValidationTests(unittest.TestCase):
    def test_loop_control_rejects_malformed_frame_entry_without_crashing(self):
        registry = SubActionExecutorRegistry()
        definition = action([step("break", "logic.loop-break", {})])
        context = ExecutionContext(metadata={"_native_action_loop_frames": ["invalid-frame"]})
        result = ActionExecutionEngine(registry).execute(definition, context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED,
                         msg=f"{result.error!r}; steps={result.steps!r}")
        self.assertIn("Loop control is only valid", result.error or "")


class ConditionalSkippedBranchTelemetryTests(unittest.TestCase):
    def test_condition_comment_only_branch_has_a_visit_budget(self):
        registry = SubActionExecutorRegistry()
        nested = {"id": "comment-leaf", "type": "comment", "enabled": True,
                  "config": {}, "children": []}
        for index in range(1000):
            nested = {"id": f"comment-{index}", "type": "comment", "enabled": True,
                      "config": {}, "children": [nested]}
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "flag",
                       "operator": "equals", "value": True},
            "children": [nested], "else_children": [],
        }])
        context = ExecutionContext(variables={"flag": False})
        result = ActionExecutionEngine(registry, max_steps=32).execute(definition, context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertLessEqual(len(result.steps), 32)

    def test_loop_control_records_only_remaining_top_level_steps_as_skipped(self):
        registry = SubActionExecutorRegistry()
        observed = []

        def trigger_loop_control(config, context, cancellation):
            observed.append("before")
            context.metadata["_native_action_loop_frames"].append({"signal": "break"})

        registry.register("trigger", trigger_loop_control)
        registry.register("record", lambda config, context, cancel: observed.append(config["value"]))
        definition = action([
            step("before", "trigger", {}),
            step("after-one", "record", {"value": "after-one"}),
            step("after-two", "record", {"value": "after-two"}),
        ])
        result = ActionExecutionEngine(registry).execute(definition, context=ExecutionContext())
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(observed, ["before"])
        skipped_ids = [record.step_id for record in result.steps
                       if record.status is StepExecutionStatus.SKIPPED]
        self.assertEqual(skipped_ids, ["after-one", "after-two"])

class ConditionalTokenExpansionTypeGuardTests(unittest.TestCase):
    def test_non_list_non_text_comparison_value_does_not_break_expansion(self):
        registry = SubActionExecutorRegistry()
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "target",
                       "operator": "equals", "auto_type": True, "value": 7},
            "children": [], "else_children": [],
        }])
        context = ExecutionContext(variables={"target": 7})
        result = ActionExecutionEngine(registry).execute(definition, context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)

class ConditionalRegexCaptureFreshnessTests(unittest.TestCase):
    def test_later_regex_clears_captures_not_defined_by_its_pattern(self):
        registry = SubActionExecutorRegistry()
        definition = action([
            step("first", "condition", {
                "source": "variable", "name": "first_text",
                "operator": "regex_match", "value": r"(?<word>[A-Za-z]+)(?<digits>[0-9]+)",
            }, children=[]),
            step("second", "condition", {
                "source": "variable", "name": "second_text",
                "operator": "regex_match", "value": r"(?<word>[A-Za-z]+)",
            }, children=[]),
        ])
        context = ExecutionContext(variables={
            "first_text": "hello42", "second_text": "world",
        })
        result = ActionExecutionEngine(registry).execute(definition, context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("word").value, "world")
        self.assertEqual(context.variables.lookup("digits").value, "")
        self.assertEqual(context.variables.lookup("match[2]").value, "")
        self.assertEqual(context.variables.lookup("match.count").value, 2)

    def test_regex_capture_tracking_is_local_to_nested_invocations(self):
        from action_execution import ExecutionBudget

        parent = ExecutionContext(metadata={
            "_native_action_regex_capture_names": ["match.count", "match[0]", "secret"],
            "_native_action_execution_budget": ExecutionBudget(time.monotonic() + 10, 10, 4),
        })
        child = parent.child()
        self.assertNotIn("_native_action_regex_capture_names", child.metadata)


class ConditionalContainsAutoTypeDisabledTests(unittest.TestCase):
    def test_list_contains_preserves_collection_when_auto_type_is_disabled(self):
        registry = SubActionExecutorRegistry()
        observed = []
        registry.register("record", lambda config, context, cancel: observed.append(config["value"]))
        for actual, expected, outcome in (
            ([7, "other"], 7, "matched"),
            ([7, "other"], "7", "matched"),
            ([8, "other"], 7, "not-matched"),
            ([True, None, 7], "True", "matched"),
            ([True, None, 7], "None", "matched"),
            ([True, None, 7], "7", "matched"),
        ):
            observed.clear()
            definition = action([{
                "id": "condition", "type": "condition", "enabled": True,
                "config": {"source": "variable", "name": "target",
                           "operator": "contains", "auto_type": False, "value": expected},
                "children": [step("yes", "record", {"value": "matched"})],
                "else_children": [step("no", "record", {"value": "not-matched"})],
            }])
            result = ActionExecutionEngine(registry).execute(
                definition, context=ExecutionContext(variables={"target": actual}))
            self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
            self.assertEqual(observed, [outcome])


class ConditionalAutoTypeListParityTests(unittest.TestCase):
    def _run_condition(self, actual, operator, expected, *, auto_type=True):
        registry = SubActionExecutorRegistry()
        observed = []
        registry.register("record", lambda config, context, cancel: observed.append(config["value"]))
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "target",
                       "operator": operator, "auto_type": auto_type, "value": expected},
            "children": [step("yes", "record", {"value": "matched"})],
            "else_children": [step("no", "record", {"value": "not-matched"})],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"target": actual}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        return observed

    def test_auto_type_is_applied_to_list_contains_items(self):
        self.assertEqual(self._run_condition(["7"], "contains", 7), ["matched"])
        self.assertEqual(self._run_condition(["true"], "contains", True), ["matched"])
        self.assertEqual(self._run_condition(["8"], "contains", 7), ["not-matched"])

    def test_membership_candidates_expand_variable_tokens(self):
        registry = SubActionExecutorRegistry()
        observed = []
        registry.register("record", lambda config, context, cancel: observed.append(config["value"]))
        for operator, candidates, expected in (
            ("one_of", ["%needle%", "other"], "matched"),
            ("not_one_of", ["other", "%needle%"], "not-matched"),
        ):
            observed.clear()
            definition = action([{
                "id": "condition", "type": "condition", "enabled": True,
                "config": {"source": "variable", "name": "target",
                           "operator": operator, "auto_type": False, "value": candidates},
                "children": [step("yes", "record", {"value": "matched"})],
                "else_children": [step("no", "record", {"value": "not-matched"})],
            }])
            result = ActionExecutionEngine(registry).execute(
                definition, context=ExecutionContext(variables={"target": "hello", "needle": "hello"}))
            self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
            self.assertEqual(observed, [expected])

    def test_auto_type_is_applied_to_each_membership_candidate(self):
        self.assertEqual(self._run_condition("7", "one_of", ["7"]), ["matched"])
        self.assertEqual(self._run_condition("true", "one_of", ["true"]), ["matched"])
        self.assertEqual(self._run_condition("1.5", "one_of", ["1.5"]), ["matched"])
        self.assertEqual(self._run_condition("1e3", "one_of", ["1000"]), ["matched"])

    def test_auto_type_parses_decimal_and_fractional_numeric_values(self):
        self.assertEqual(self._run_condition("1.5", "equals", 1.5), ["matched"])
        self.assertEqual(self._run_condition(".5", "equals", 0.5), ["matched"])
        self.assertEqual(self._run_condition("-2.25e2", "equals", -225.0), ["matched"])


class ConditionalGlobalResolverProcessControlTests(unittest.TestCase):
    def test_global_name_lookup_does_not_swallow_keyboard_interrupt(self):
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "~flag~",
                       "operator": "equals", "value": True},
            "children": [],
        }])
        context = ExecutionContext(metadata={
            "_native_action_persisted_global_resolver":
                lambda *_: (_ for _ in ()).throw(KeyboardInterrupt())
        })
        with self.assertRaises(KeyboardInterrupt):
            ActionExecutionEngine(SubActionExecutorRegistry()).execute(
                definition, context=context)

    def test_global_value_token_lookup_does_not_swallow_system_exit(self):
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "actual",
                       "operator": "equals", "value": "~expected~"},
            "children": [],
        }])
        context = ExecutionContext(
            variables={"actual": "value"},
            metadata={"_native_action_persisted_global_resolver":
                lambda *_: (_ for _ in ()).throw(SystemExit(17))},
        )
        with self.assertRaises(SystemExit) as raised:
            ActionExecutionEngine(SubActionExecutorRegistry()).execute(
                definition, context=context)
        self.assertEqual(raised.exception.code, 17)


class ConditionalMembershipAutoTypeTests(unittest.TestCase):
    def test_one_of_and_not_one_of_stringify_list_values_when_auto_type_is_disabled(self):
        registry = SubActionExecutorRegistry()
        observed = []
        registry.register("record", lambda config, context, cancel: observed.append(config["value"]))
        for operator, value, expected in (
            ("one_of", 7, ["matched"]),
            ("not_one_of", 8, ["matched"]),
            ("not_one_of", 7, ["not-matched"]),
        ):
            observed.clear()
            definition = action([{
                "id": "condition", "type": "condition", "enabled": True,
                "config": {"source": "variable", "name": "target",
                           "operator": operator, "auto_type": False, "value": [7]},
                "children": [step("yes", "record", {"value": "matched"})],
                "else_children": [step("no", "record", {"value": "not-matched"})],
            }])
            result = ActionExecutionEngine(registry).execute(
                definition, context=ExecutionContext(variables={"target": value}))
            self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
            self.assertEqual(observed, expected)


class ConditionalRawValueOperatorTests(unittest.TestCase):
    def _run(self, operator, value, auto_type=False):
        calls = []
        registry = SubActionExecutorRegistry()
        registry.register("record", lambda config, context, cancel: calls.append(config["value"]))
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "value",
                       "operator": operator, "auto_type": auto_type},
            "children": [step("yes", "record", {"value": "yes"})],
            "else_children": [step("no", "record", {"value": "no"})],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"value": value}))
        return result, calls

    def test_empty_operators_preserve_none_and_empty_values_when_auto_type_disabled(self):
        for operator in ("is_empty", "null_or_empty"):
            with self.subTest(operator=operator):
                result, calls = self._run(operator, None)
                self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
                self.assertEqual(calls, ["yes"])
        result, calls = self._run("is_not_empty", None)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["no"])
        result, calls = self._run("is_empty", "")
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["yes"])

    def test_truthy_and_falsy_use_native_value_when_auto_type_disabled(self):
        result, calls = self._run("truthy", None)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["no"])
        result, calls = self._run("falsy", None)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["yes"])


class ConditionalNotEqualsExecutionTests(unittest.TestCase):
    def _execute(self, actual, expected, auto_type=True):
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "value",
                       "operator": "not_equals", "value": expected,
                       "auto_type": auto_type},
            "children": [],
        }])
        return ActionExecutionEngine(SubActionExecutorRegistry()).execute(
            definition, context=ExecutionContext(variables={"value": actual}))

    def test_not_equals_selects_else_branch_for_equal_values(self):
        calls = []
        registry = SubActionExecutorRegistry()
        registry.register("record", lambda config, context, cancel: calls.append(config["value"]))
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "value",
                       "operator": "not_equals", "value": "same"},
            "children": [step("yes", "record", {"value": "yes"})],
            "else_children": [step("no", "record", {"value": "no"})],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"value": "same"}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["no"])

    def test_not_equals_selects_children_for_different_values(self):
        calls = []
        registry = SubActionExecutorRegistry()
        registry.register("record", lambda config, context, cancel: calls.append(config["value"]))
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "value",
                       "operator": "not_equals", "value": "same"},
            "children": [step("yes", "record", {"value": "yes"})],
            "else_children": [step("no", "record", {"value": "no"})],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"value": "different"}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["yes"])

    def test_not_equals_uses_strict_types_after_auto_type_conversion(self):
        converted = self._execute("10", 10, auto_type=True)
        self.assertEqual(converted.status, ActionExecutionStatus.COMPLETED)
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "value",
                       "operator": "not_equals", "value": 10, "auto_type": False},
            "children": [],
        }])
        result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
            definition, context=ExecutionContext(variables={"value": "10"}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)


class ConditionalRegexExecutionTests(unittest.TestCase):
    def _execute(self, pattern, actual="ABC-123"):
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "message",
                       "operator": "regex_match", "value": pattern},
            "children": [],
        }])
        return ActionExecutionEngine(SubActionExecutorRegistry()).execute(
            definition, context=ExecutionContext(variables={"message": actual}))

    def test_regex_match_supports_dotnet_named_capture_forms_and_exports_captures(self):
        context = ExecutionContext(variables={"message": "ABC-123"})
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "message",
                       "operator": "regex_match",
                       "value": "(?<word>[A-Z]+)-(?'digits'[0-9]+)"},
            "children": [],
        }])
        result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
            definition, context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("match.count").value, 3)
        self.assertEqual(context.variables.lookup("match[0]").value, "ABC-123")
        self.assertEqual(context.variables.lookup("match[1]").value, "ABC")
        self.assertEqual(context.variables.lookup("match[2]").value, "123")
        self.assertEqual(context.variables.lookup("word").value, "ABC")
        self.assertEqual(context.variables.lookup("digits").value, "123")

    def test_regex_match_rejects_unsafe_constructs_at_runtime(self):
        for pattern in (r"(a)\1", r"(?=a)a", r"(?!b)a", r"(?<=a)b",
                        r"(?<!a)b", r"(?>a)", r"(?(1)a|b)"):
            with self.subTest(pattern=pattern):
                result = self._execute(pattern, "aaaa")
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)

    def test_regex_match_rejects_quantified_groups_and_excessive_captures(self):
        self.assertEqual(self._execute("(ab)+", "abab").status,
                         ActionExecutionStatus.FAILED)
        self.assertEqual(self._execute("".join("(a)" for _ in range(33)), "a" * 33).status,
                         ActionExecutionStatus.FAILED)

    def test_regex_match_enforces_input_and_pattern_limits(self):
        self.assertEqual(self._execute("a", "a" * 4097).status,
                         ActionExecutionStatus.FAILED)
        self.assertEqual(self._execute("a" * 257, "a").status,
                         ActionExecutionStatus.FAILED)


class ConditionalTypeSafetyTests(unittest.TestCase):
    def test_equality_does_not_conflate_boolean_and_number(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(True))
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "flag", "operator": "equals", "value": 1},
            "children": [step("inside", "test")],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"flag": True}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, [])

    def test_false_condition_marks_nested_descendants_skipped(self):
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "flag", "operator": "truthy"},
            "children": [step("outer", "group", {"random": False}, children=[
                step("inner", "delay", {"milliseconds": 0}),
            ])],
        }])
        result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
            definition, context=ExecutionContext(variables={"flag": False}))
        statuses = {record.step_id: record.status for record in result.steps}
        self.assertEqual(statuses["outer"], StepExecutionStatus.SKIPPED)
        self.assertEqual(statuses["inner"], StepExecutionStatus.SKIPPED)


    def test_contains_comparison_preserves_json_scalar_types(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(True))
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "values", "operator": "contains", "value": 1},
            "children": [step("inside", "test")],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"values": [True]}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, [])

class ConditionalCaseInsensitiveOperatorExecutionTests(unittest.TestCase):
    def test_case_insensitive_equality_uses_unicode_casefold(self):
        for operator, actual, expected in (
            ("equals_ignore_case", "Straße", "STRASSE"),
            ("not_equals_ignore_case", "Moderator", "viewer"),
        ):
            with self.subTest(operator=operator):
                calls = []
                registry = SubActionExecutorRegistry()
                registry.register("test", lambda config, context, cancel: calls.append(True))
                definition = action([{
                    "id": "condition", "type": "condition", "enabled": True,
                    "config": {"source": "variable", "name": "value",
                               "operator": operator, "value": expected},
                    "children": [step("inside", "test")],
                }])
                result = ActionExecutionEngine(registry).execute(
                    definition, context=ExecutionContext(variables={"value": actual}))
                self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
                self.assertEqual(calls, [True])

    def test_case_insensitive_equality_rejects_non_text_values(self):
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "value",
                       "operator": "equals_ignore_case", "value": "1"},
            "children": [],
        }])
        result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
            definition, context=ExecutionContext(variables={"value": 1}))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)


class ConditionalStringOperatorExecutionTests(unittest.TestCase):
    def test_starts_with_and_ends_with_match_text(self):
        for operator, actual, expected in (
            ("starts_with", "hello world", "hello"),
            ("ends_with", "hello world", "world"),
        ):
            with self.subTest(operator=operator):
                registry = SubActionExecutorRegistry()
                calls = []
                registry.register("test", lambda config, context, cancel: calls.append(True))
                definition = action([{
                    "id": "condition", "type": "condition", "enabled": True,
                    "config": {"source": "variable", "name": "message",
                               "operator": operator, "value": expected},
                    "children": [step("inside", "test")],
                }])
                result = ActionExecutionEngine(registry).execute(
                    definition, context=ExecutionContext(variables={"message": actual}))
                self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
                self.assertEqual(calls, [True])

    def test_case_insensitive_membership_conditions_use_unicode_casefold(self):
        for operator, actual, expected, should_match in (
            ("one_of_ignore_case", "Straße", ["STRASSE", "other"], True),
            ("not_one_of_ignore_case", "Straße", ["STRASSE"], False),
            ("one_of_ignore_case", "Moderator", ["viewer"], False),
        ):
            with self.subTest(operator=operator):
                calls = []
                registry = SubActionExecutorRegistry()
                registry.register("test", lambda config, context, cancel: calls.append(True))
                definition = action([{"id": "condition", "type": "condition", "enabled": True,
                                     "config": {"source": "variable", "name": "message",
                                                "operator": operator, "value": expected,
                                                "auto_type": False},
                                     "children": [step("inside", "test")]}])
                result = ActionExecutionEngine(registry).execute(
                    definition, context=ExecutionContext(variables={"message": actual}))
                self.assertEqual(result.status, ActionExecutionStatus.COMPLETED,
                                 msg=f"{result.error!r}; steps={result.steps!r}")
                self.assertEqual(calls, [True] if should_match else [])
    def test_case_insensitive_string_operators_use_unicode_casefold_boundaries(self):
        cases = (
            ("contains_ignore_case", "xßy", "ss", True),
            ("contains_ignore_case", "xßy", "s", False),
            ("starts_with_ignore_case", "ßeta", "ss", True),
            ("starts_with_ignore_case", "ßeta", "s", False),
            ("ends_with_ignore_case", "Straße", "SSE", True),
            ("ends_with_ignore_case", "Straße", "SE", False),
        )
        for operator, actual, expected, should_match in cases:
            with self.subTest(operator=operator, actual=actual, expected=expected):
                calls = []
                registry = SubActionExecutorRegistry()
                registry.register("test", lambda config, context, cancel: calls.append(True))
                definition = action([{"id": "condition", "type": "condition", "enabled": True,
                                     "config": {"source": "variable", "name": "message",
                                                "operator": operator, "value": expected,
                                                "auto_type": False},
                                     "children": [step("inside", "test")]}])
                result = ActionExecutionEngine(registry).execute(
                    definition, context=ExecutionContext(variables={"message": actual}))
                self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
                self.assertEqual(calls, [True] if should_match else [])
    def test_case_insensitive_string_operators_reject_empty_search_values(self):
        for operator in ("contains_ignore_case", "starts_with_ignore_case", "ends_with_ignore_case"):
            with self.subTest(operator=operator):
                definition = action([{
                    "id": "condition", "type": "condition", "enabled": True,
                    "config": {"source": "variable", "name": "value",
                               "operator": operator, "value": "", "auto_type": False},
                    "children": [],
                }])
                result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
                    definition, context=ExecutionContext(variables={"value": "anything"}))
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)

    def test_string_operators_fail_closed_for_non_text_values(self):
        registry = SubActionExecutorRegistry()
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "value",
                       "operator": "starts_with", "value": "1"},
            "children": [],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"value": 1}))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)

class ConditionalEmptyOperatorExecutionTests(unittest.TestCase):
    def test_empty_operators_cover_null_empty_text_list_and_object(self):
        cases = ((None, True), ("", True), ([], True), ({}, True),
                 (0, False), (False, False), ("x", False), ([0], False), ({"x": 1}, False))
        for operator in ("is_empty", "is_not_empty"):
            for value, is_empty in cases:
                with self.subTest(operator=operator, value=value):
                    calls = []
                    registry = SubActionExecutorRegistry()
                    registry.register("test", lambda config, context, cancel: calls.append(True))
                    definition = action([{
                        "id": "condition", "type": "condition", "enabled": True,
                        "config": {"source": "variable", "name": "value", "operator": operator},
                        "children": [step("inside", "test")],
                    }])
                    result = ActionExecutionEngine(registry).execute(
                        definition, context=ExecutionContext(variables={"value": value}))
                    self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
                    expected = is_empty if operator == "is_empty" else not is_empty
                    self.assertEqual(bool(calls), expected)


class ConditionalExistenceOperatorExecutionTests(unittest.TestCase):
    def test_exists_and_not_exists_distinguish_missing_from_explicit_null(self):
        cases = (
            ("exists", {}, False),
            ("not_exists", {}, True),
            ("exists", {"optional": None}, True),
            ("not_exists", {"optional": None}, False),
            ("exists", {"optional": False}, True),
            ("not_exists", {"optional": False}, False),
        )
        for operator, variables, expected_to_run in cases:
            with self.subTest(operator=operator, variables=variables):
                calls = []
                registry = SubActionExecutorRegistry()
                registry.register("test", lambda config, context, cancel: calls.append(True))
                definition = action([{
                    "id": "condition", "type": "condition", "enabled": True,
                    "config": {"source": "variable", "name": "optional", "operator": operator},
                    "children": [step("inside", "test")],
                }])
                result = ActionExecutionEngine(registry).execute(
                    definition, context=ExecutionContext(variables=variables))
                self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
                self.assertEqual(bool(calls), expected_to_run)

    def test_exists_checks_event_arguments(self):
        calls = []
        registry = SubActionExecutorRegistry()
        registry.register("test", lambda config, context, cancel: calls.append(True))
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "argument", "name": "optional", "operator": "exists"},
            "children": [step("inside", "test")],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(arguments={"optional": "present"}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, [True])


class ConditionalMembershipOperatorExecutionTests(unittest.TestCase):
    def test_membership_operators_preserve_json_scalar_types(self):
        cases = (
            ("one_of", "vip", ["guest", "vip"], True),
            ("one_of", 1, [True, 2], False),
            ("one_of", False, [0, False], True),
            ("not_one_of", "guest", ["vip", "moderator"], True),
            ("not_one_of", None, [None, "vip"], False),
            ("not_one_of", 2, [True, 1], True),
        )
        for operator, actual, expected, should_run in cases:
            with self.subTest(operator=operator, actual=actual):
                calls = []
                registry = SubActionExecutorRegistry()
                registry.register("test", lambda config, context, cancel: calls.append(True))
                definition = action([{
                    "id": "condition", "type": "condition", "enabled": True,
                    "config": {"source": "variable", "name": "value",
                               "operator": operator, "value": expected},
                    "children": [step("inside", "test")],
                }])
                result = ActionExecutionEngine(registry).execute(
                    definition, context=ExecutionContext(variables={"value": actual}))
                self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
                self.assertEqual(bool(calls), should_run)


class ConditionalElseBranchExecutionTests(unittest.TestCase):
    def _run_case(self, value, expected_calls, expected_skipped):
        calls = []
        registry = SubActionExecutorRegistry()
        registry.register("test", lambda config, context, cancel: calls.append(config["label"]))
        definition = action([{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "flag", "operator": "truthy"},
            "children": [step("yes", "test", {"label": "yes"})],
            "else_children": [step("no", "test", {"label": "no"})],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"flag": value}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, expected_calls)
        skipped_ids = {record.step_id for record in result.steps
                       if record.status == StepExecutionStatus.SKIPPED}
        self.assertEqual(skipped_ids, expected_skipped)

    def test_true_condition_runs_true_branch_and_records_else_as_skipped(self):
        self._run_case(True, ["yes"], {"no"})

    def test_false_condition_runs_else_branch_and_records_true_as_skipped(self):
        self._run_case(False, ["no"], {"yes"})


class NativeActionFlowControlTests(unittest.TestCase):
    def test_stop_flow_skips_remaining_siblings_and_nested_descendants(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config["value"]))
        result = ActionExecutionEngine(registry).execute(action([
            step("before", "test", {"value": "before"}),
            step("stop", "flow.stop"),
            step("after", "test", {"value": "after"}),
            step("after-group", "group", {"random": False}, children=[
                step("nested-after", "test", {"value": "nested"})
            ]),
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["before"])
        statuses = {record.step_id: record.status for record in result.steps}
        self.assertEqual(statuses["stop"], StepExecutionStatus.COMPLETED)
        self.assertEqual(statuses["after"], StepExecutionStatus.SKIPPED)
        self.assertEqual(statuses["after-group"], StepExecutionStatus.SKIPPED)
        self.assertEqual(statuses["nested-after"], StepExecutionStatus.SKIPPED)

    def test_stop_flow_bounds_deep_skipped_branch_history(self):
        registry = SubActionExecutorRegistry()
        nested = step("deep-leaf", "test")
        for index in range(1500):
            nested = step(f"deep-{index}", "group", {"random": False}, children=[nested])
        result = ActionExecutionEngine(registry, max_steps=10).execute(action([
            step("stop", "flow.stop"),
            nested,
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        skipped = [record for record in result.steps if record.status == StepExecutionStatus.SKIPPED]
        self.assertEqual(len(skipped), 9)
        self.assertLessEqual(len(result.steps), 10)

    def test_stop_flow_inside_nested_group_stops_parent_sequence(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config["value"]))
        result = ActionExecutionEngine(registry).execute(action([
            step("group", "group", {"random": False}, children=[
                step("stop", "flow.stop"),
                step("nested-after", "test", {"value": "nested"}),
            ]),
            step("parent-after", "test", {"value": "parent"}),
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, [])
        statuses = {record.step_id: record.status for record in result.steps}
        self.assertEqual(statuses["nested-after"], StepExecutionStatus.SKIPPED)
        self.assertEqual(statuses["parent-after"], StepExecutionStatus.SKIPPED)

    def test_stop_flow_flag_does_not_leak_between_reused_contexts(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config["value"]))
        engine = ActionExecutionEngine(registry)
        context = ExecutionContext()
        first = engine.execute(action([step("stop", "flow.stop")]), context=context)
        second = engine.execute(action([step("after", "test", {"value": "second"})]), context=context)
        self.assertEqual(first.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(second.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["second"])


    def test_core_break_stops_action_and_records_remaining_steps_as_skipped(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config["value"]))
        result = ActionExecutionEngine(registry).execute(action([
            step("before", "test", {"value": "before"}),
            step("break", "logic.break"),
            step("after", "test", {"value": "after"}),
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["before"])
        statuses = {record.step_id: record.status for record in result.steps}
        self.assertEqual(statuses["break"], StepExecutionStatus.COMPLETED)
        self.assertEqual(statuses["after"], StepExecutionStatus.SKIPPED)


    def test_core_break_stops_action_and_records_remaining_steps_as_skipped(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config["value"]))
        result = ActionExecutionEngine(registry).execute(action([
            step("before", "test", {"value": "before"}),
            step("break", "logic.break"),
            step("after", "test", {"value": "after"}),
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["before"])
        statuses = {record.step_id: record.status for record in result.steps}
        self.assertEqual(statuses["break"], StepExecutionStatus.COMPLETED)
        self.assertEqual(statuses["after"], StepExecutionStatus.SKIPPED)




    def test_comment_annotations_do_not_consume_execution_budget_or_history(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("record", lambda config, context, cancel: calls.append(config["value"]))
        engine = ActionExecutionEngine(registry, max_steps=1)
        result = engine.execute(action([
            step("annotation", "comment", {"text": "explain this section"}),
            step("real-step", "record", {"value": "ran"}),
        ]))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["ran"])
        self.assertEqual([record.step_id for record in result.steps], ["real-step"])

    def test_switch_executes_only_first_exact_typed_matching_case_and_skips_others(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("record", lambda config, context, cancel: calls.append(config["value"]))
        switch = step("switch", "logic.switch", {"source": "variable", "name": "choice"}, children=[
            step("case-string", "logic.case", {"value": "1"}, children=[step("string-child", "record", {"value": "string"})]),
            step("case-number", "logic.case", {"value": 1}, children=[step("number-child", "record", {"value": "number"})]),
            step("case-other", "logic.case", {"value": 2}, children=[step("other-child", "record", {"value": "other"})]),
            step("default", "logic.default", children=[step("default-child", "record", {"value": "default"})]),
        ])
        result = ActionExecutionEngine(registry).execute(
            action([switch]), context=ExecutionContext(variables={"choice": 1}),
        )
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["number"])
        statuses = {record.step_id: record.status for record in result.steps}
        self.assertEqual(statuses["case-number"], StepExecutionStatus.COMPLETED)
        self.assertEqual(statuses["case-string"], StepExecutionStatus.SKIPPED)
        self.assertEqual(statuses["string-child"], StepExecutionStatus.SKIPPED)
        self.assertEqual(statuses["case-other"], StepExecutionStatus.SKIPPED)
        self.assertEqual(statuses["default-child"], StepExecutionStatus.SKIPPED)

    def test_switch_runs_default_when_no_case_matches_and_fails_for_missing_value(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("record", lambda config, context, cancel: calls.append(config["value"]))
        switch = step("switch", "logic.switch", {"source": "argument", "name": "mode"}, children=[
            step("case-a", "logic.case", {"value": "a"}, children=[step("a-child", "record", {"value": "a"})]),
            step("default", "logic.default", children=[step("fallback", "record", {"value": "fallback"})]),
        ])
        engine = ActionExecutionEngine(registry)
        result = engine.execute(action([switch]), context=ExecutionContext(arguments={"mode": "unknown"}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["fallback"])
        missing = engine.execute(action([switch]), context=ExecutionContext())
        self.assertEqual(missing.status, ActionExecutionStatus.FAILED)

    def test_switch_rejects_non_scalar_and_non_finite_case_values(self):
        for value in ([], {}, float("nan"), float("inf")):
            with self.subTest(value=value):
                switch = step("switch", "logic.switch", {"source": "variable", "name": "choice"}, children=[
                    step("bad-case", "logic.case", {"value": value}, children=[]),
                ])
                result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
                    action([switch]), context=ExecutionContext(variables={"choice": "other"}),
                )
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(result.error, "Switch branch definition is invalid.")

    def test_switch_rejects_unsupported_branch_fields(self):
        for extra in ({"else_children": []}, {"unexpected": True}):
            with self.subTest(extra=extra):
                branch = step("case", "logic.case", {"value": "yes"}, children=[])
                branch.update(extra)
                switch = step("switch", "logic.switch", {"source": "variable", "name": "choice"}, children=[branch])
                result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
                    action([switch]), context=ExecutionContext(variables={"choice": "yes"}),
                )
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(result.error, "Switch branch definition is invalid.")

    def test_switch_rejects_malformed_branch_metadata(self):
        invalid_updates = (
            {"id": "not valid"},
            {"id": ""},
            {"name": "   "},
            {"name": "x" * 161},
            {"weight": True},
            {"weight": 0},
            {"weight": 1_000_001},
        )
        for updates in invalid_updates:
            with self.subTest(updates=updates):
                branch = step("case", "logic.case", {"value": "yes"}, children=[])
                branch.update(updates)
                switch = step("switch", "logic.switch", {"source": "variable", "name": "choice"}, children=[branch])
                result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
                    action([switch]), context=ExecutionContext(variables={"choice": "yes"}),
                )
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(result.error, "Switch branch definition is invalid.")

    def test_switch_rejects_empty_branches_and_untrimmed_input_name(self):
        registry = SubActionExecutorRegistry()
        empty = step("switch", "logic.switch", {"source": "variable", "name": "choice"}, children=[])
        result = ActionExecutionEngine(registry).execute(
            action([empty]), context=ExecutionContext(variables={"choice": "yes"}),
        )
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "Switch configuration is invalid.")

        padded = step("switch", "logic.switch", {"source": "variable", "name": " choice "},
                      children=[step("case", "logic.case", {"value": "yes"}, children=[])])
        result = ActionExecutionEngine(registry).execute(
            action([padded]), context=ExecutionContext(variables={"choice": "yes"}),
        )
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "Switch configuration is invalid.")

    def test_switch_rejects_padded_branch_names(self):
        branch = step("case", "logic.case", {"value": "yes"}, children=[])
        branch["name"] = " named "
        switch = step("switch", "logic.switch", {"source": "variable", "name": "choice"}, children=[branch])
        result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
            action([switch]), context=ExecutionContext(variables={"choice": "yes"}),
        )
        self.assertEqual(result.status, ActionExecutionStatus.FAILED, msg=f"switch result={result!r}")
        self.assertEqual(result.error, "Switch branch definition is invalid.")

    def test_switch_does_not_execute_disabled_default_branch(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("record", lambda config, context, cancel: calls.append(config["value"]))
        switch = step("switch", "logic.switch", {"source": "variable", "name": "choice"}, children=[
            step("case-a", "logic.case", {"value": "a"},
                 children=[step("case-child", "record", {"value": "case"})]),
            step("default", "logic.default", enabled=False,
                 children=[step("fallback", "record", {"value": "fallback"})]),
        ])
        result = ActionExecutionEngine(registry).execute(
            action([switch]), context=ExecutionContext(variables={"choice": "unknown"}),
        )
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, [])
        statuses = {record.step_id: record.status for record in result.steps}
        self.assertEqual(statuses["default"], StepExecutionStatus.SKIPPED)
        self.assertEqual(statuses["fallback"], StepExecutionStatus.SKIPPED)

    def test_switch_rejects_whitespace_and_overlong_names(self):
        for name in (" ", "x" * 65):
            with self.subTest(name=name):
                result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
                    action([{
                        "id": "switch", "type": "logic.switch", "enabled": True,
                        "config": {"source": "variable", "name": name},
                        "children": [],
                    }]), context=ExecutionContext(variables={"flag": True}),
                )
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(result.error, "Switch configuration is invalid.")

    def test_while_rejects_invalid_iteration_limits_without_raising(self):
        for maximum in (None, [], {}, True, 0, 1001, 1.5):
            for flag in (False, True):
                with self.subTest(max_iterations=maximum, flag=flag):
                    definition = action([{
                        "id": "loop", "type": "logic.while", "enabled": True,
                        "config": {
                            "source": "variable", "name": "flag",
                            "operator": "equals", "value": True,
                            "max_iterations": maximum,
                        },
                        "children": [],
                    }])
                    result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
                        definition, context=ExecutionContext(variables={"flag": flag}),
                    )
                    self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                    self.assertEqual(
                        result.error,
                        "While iteration limit must be an integer from 1 to 1000.",
                    )

    def test_while_accepts_schema_maximum_iteration_limit(self):
        definition = action([{
            "id": "loop", "type": "logic.while", "enabled": True,
            "config": {
                "source": "variable", "name": "flag",
                "operator": "equals", "value": True,
                "max_iterations": 1000,
            },
            "children": [],
        }])
        result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
            definition, context=ExecutionContext(variables={"flag": False}),
        )
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)

    def test_while_rejects_malformed_condition_configuration_without_raising(self):
        for field, value in (
            ("source", []), ("name", {}), ("operator", []),
            ("operator", "unknown"), ("ignore_case", "yes"),
        ):
            with self.subTest(field=field, value=value):
                config = {
                    "source": "variable", "name": "flag",
                    "operator": "equals", "value": True,
                    "max_iterations": 2, "ignore_case": False,
                }
                config[field] = value
                definition = action([{
                    "id": "loop", "type": "logic.while", "enabled": True,
                    "config": config, "children": [],
                }])
                result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
                    definition, context=ExecutionContext(variables={"flag": False}),
                )
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(result.error, "While condition configuration is invalid.")

    def test_while_rejects_missing_value_unsupported_fields_and_invalid_names(self):
        invalid_configs = (
            {"source": "variable", "name": "flag", "operator": "equals"},
            {"source": "variable", "name": "flag", "operator": "equals", "value": True, "extra": 1},
            {"source": "variable", "name": " " , "operator": "equals", "value": True},
            {"source": "variable", "name": "x" * 65, "operator": "equals", "value": True},
        )
        for config in invalid_configs:
            with self.subTest(config=config):
                result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(
                    action([{
                        "id": "loop", "type": "logic.while", "enabled": True,
                        "config": config, "children": [],
                    }]), context=ExecutionContext(variables={"flag": None}),
                )
                self.assertEqual(result.status, ActionExecutionStatus.FAILED)
                self.assertEqual(result.error, "While condition configuration is invalid.")

    def test_while_rechecks_runtime_authorization_each_iteration(self):
        authorization = {"allowed": True, "checks": 0}
        calls = []
        registry = SubActionExecutorRegistry()
        registry.register("test.record", lambda config, context, cancel: calls.append("inside"))

        def safety_check():
            authorization["checks"] += 1
            if calls:
                authorization["allowed"] = False
            return authorization["allowed"]

        definition = action([{
            "id": "loop", "type": "logic.while", "enabled": True,
            "config": {"source": "argument", "name": "flag", "operator": "equals", "value": True, "max_iterations": 5},
            "children": [step("record", "test.record")],
        }])
        context = ExecutionContext(arguments={"flag": True}, metadata={"_native_action_safety_check": safety_check})
        result = ActionExecutionEngine(registry).execute(definition, context)

        self.assertEqual(result.status, ActionExecutionStatus.CANCELLED)
        self.assertEqual(calls, ["inside"])
        self.assertEqual(result.error, "Runtime authorization was revoked.")

    def test_while_rechecks_live_variable_until_condition_is_false(self):
        registry = SubActionExecutorRegistry()
        registry.register("increment", lambda config, context, cancel: context.variables.set("count", context.variables.lookup("count").value + 1))
        definition = action([{
            "id": "loop", "type": "logic.while", "enabled": True,
            "config": {"source": "variable", "name": "count", "operator": "less_than", "value": 3, "max_iterations": 5},
            "children": [step("increment", "increment")],
        }])
        result = ActionExecutionEngine(registry).execute(definition, context=ExecutionContext(variables={"count": 0}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)

    def test_while_fails_closed_when_iteration_limit_is_exceeded(self):
        registry = SubActionExecutorRegistry()
        registry.register("noop", lambda config, context, cancel: None)
        definition = action([{
            "id": "loop", "type": "logic.while", "enabled": True,
            "config": {"source": "variable", "name": "flag", "operator": "equals", "value": True, "max_iterations": 2},
            "children": [step("noop", "noop")],
        }])
        result = ActionExecutionEngine(registry).execute(definition, context=ExecutionContext(variables={"flag": True}))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)


    def test_loop_break_exits_nearest_while_and_continues_parent(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("record", lambda config, context, cancel: calls.append(config["value"]))
        definition = action([
            {"id":"loop","type":"logic.while","enabled":True,"config":{"source":"variable","name":"flag","operator":"equals","value":True,"max_iterations":4},"children":[step("record","record",{"value":"inside"}),step("break","logic.loop-break")]},
            step("after","record",{"value":"after"}),
        ])
        result = ActionExecutionEngine(registry).execute(definition, context=ExecutionContext(variables={"flag":True}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["inside","after"])

    def test_loop_continue_skips_remaining_iteration_and_outside_loop_fails(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("record", lambda config, context, cancel: calls.append(config["value"]))
        registry.register("increment", lambda config, context, cancel: context.variables.set("count", context.variables.lookup("count").value + 1))
        definition = action([{"id":"loop","type":"logic.while","enabled":True,"config":{"source":"variable","name":"count","operator":"less_than","value":3,"max_iterations":4},"children":[step("increment","increment"),step("continue","logic.loop-continue"),step("unreachable","record",{"value":"bad"})]}])
        result = ActionExecutionEngine(registry).execute(definition, context=ExecutionContext(variables={"count":0}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context_value := result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, [])
        invalid = ActionExecutionEngine(registry).execute(action([step("break","logic.loop-break")]))
        self.assertEqual(invalid.status, ActionExecutionStatus.FAILED)


class SwitchBranchValidationTests(unittest.TestCase):
    def test_switch_rejects_duplicate_case_values_before_execution(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(True))
        result = ActionExecutionEngine(registry).execute(action([{
            "id": "switch", "type": "logic.switch", "enabled": True,
            "config": {"source": "variable", "name": "choice"},
            "children": [
                {"id": "case-one", "type": "logic.case", "enabled": True,
                 "config": {"value": "same"}, "children": [step("first", "test")]},
                {"id": "case-two", "type": "logic.case", "enabled": True,
                 "config": {"value": "same"}, "children": [step("second", "test")]},
            ],
        }]), context=ExecutionContext(variables={"choice": "same"}))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "Switch branch definition is invalid.")
        self.assertEqual(calls, [])

    def test_switch_rejects_default_before_case_even_when_default_disabled(self):
        registry = SubActionExecutorRegistry()
        result = ActionExecutionEngine(registry).execute(action([{
            "id": "switch", "type": "logic.switch", "enabled": True,
            "config": {"source": "variable", "name": "choice"},
            "children": [
                {"id": "default", "type": "logic.default", "enabled": False,
                 "config": {}, "children": []},
                {"id": "case", "type": "logic.case", "enabled": True,
                 "config": {"value": "match"}, "children": []},
            ],
        }]), context=ExecutionContext(variables={"choice": "match"}))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "Switch branch definition is invalid.")



    def test_switch_rejects_multiple_enabled_default_branches(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config.get("value")))
        definition = action([{
            "id": "switch", "type": "logic.switch", "enabled": True,
            "config": {"source": "variable", "name": "choice"},
            "children": [
                {"id": "default-one", "type": "logic.default", "enabled": True,
                 "config": {}, "children": [step("first", "test", {"value": "first"})]},
                {"id": "default-two", "type": "logic.default", "enabled": True,
                 "config": {}, "children": [step("second", "test", {"value": "second"})]},
            ],
        }])
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"choice": "unmatched"}))
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "Switch branch definition is invalid.")
        self.assertEqual(calls, [])


class SwitchSkippedBranchBudgetTests(unittest.TestCase):
    def test_prior_execution_does_not_double_charge_skipped_branch_record_budget(self):
        registry = SubActionExecutorRegistry()
        registry.register("test", lambda config, context, cancel: None)
        preceding = [step(f"before-{index}", "test") for index in range(20)]
        branches = [
            {"id": "selected", "type": "logic.case", "enabled": True,
             "config": {"value": "match"}, "children": []},
        ] + [
            {"id": f"skipped-{index}", "type": "logic.case", "enabled": True,
             "config": {"value": f"other-{index}"}, "children": []}
            for index in range(30)
        ]
        definition = action(preceding + [{
            "id": "switch", "type": "logic.switch", "enabled": True,
            "config": {"source": "variable", "name": "choice"}, "children": branches,
        }])
        result = ActionExecutionEngine(registry, max_steps=64).execute(
            definition, context=ExecutionContext(variables={"choice": "match"}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        skipped = [record for record in result.steps
                   if record.step_id.startswith("skipped-")]
        self.assertEqual(len(skipped), 30)
        self.assertLessEqual(len(result.steps), 64)

    def test_unselected_switch_branches_share_one_traversal_budget(self):
        class CountingBranches(list):
            iterations = []
            def __iter__(self):
                count = 0
                try:
                    for item in super().__iter__():
                        count += 1
                        yield item
                finally:
                    # The bounded skipped-branch traversal intentionally stops
                    # early; record partial iteration when that iterator closes.
                    self.iterations.append(count)

        branches = CountingBranches([
            {"id": f"case-{index}", "type": "logic.case", "enabled": True,
             "config": {"value": f"other-{index}"}, "children": []}
            for index in range(5000)
        ])
        branches.insert(0, {
            "id": "selected", "type": "logic.case", "enabled": True,
            "config": {"value": "match"}, "children": [],
        })
        definition = action([{
            "id": "switch", "type": "logic.switch", "enabled": True,
            "config": {"source": "variable", "name": "choice"}, "children": branches,
        }])
        result = ActionExecutionEngine(SubActionExecutorRegistry(), max_steps=64).execute(
            definition, context=ExecutionContext(variables={"choice": "match"}))
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(len(branches.iterations), 2)
        self.assertLessEqual(len(result.steps), 64)

class RandomGroupSkippedHistoryTests(unittest.TestCase):
    def test_random_group_does_not_swallow_process_control_exceptions(self):
        class InterruptingChoice:
            def choices(self, population, *, weights, k):
                raise KeyboardInterrupt()

        registry = SubActionExecutorRegistry()
        registry.register("test", lambda config, context, cancel: None)
        context = ExecutionContext(metadata={"_native_action_random": InterruptingChoice()})
        definition = action([{
            "id": "random-group", "type": "group", "enabled": True,
            "config": {"random": True},
            "children": [step("candidate", "test", {})],
        }])
        with self.assertRaises(KeyboardInterrupt):
            ActionExecutionEngine(registry).execute(definition, context=context)

    def test_many_comment_only_unselected_branches_share_one_visit_budget(self):
        class CountingChildren(list):
            iterations = []
            def __iter__(self):
                count = 0
                try:
                    for item in super().__iter__():
                        count += 1
                        yield item
                finally:
                    self.iterations.append(count)

        class FirstChoice:
            def choices(self, population, *, weights, k):
                return [population[0]]

        children = CountingChildren([
            {"id": f"comment-{index}", "type": "comment", "enabled": True,
             "config": {}, "children": []}
            for index in range(5000)
        ])
        selected = step("selected", "test")
        children.insert(0, selected)
        registry = SubActionExecutorRegistry()
        registry.register("test", lambda config, context, cancel: None)
        context = ExecutionContext(metadata={"_native_action_random": FirstChoice()})
        result = ActionExecutionEngine(registry, max_steps=64).execute(
            action([{
                "id": "random-group", "type": "group", "enabled": True,
                "config": {"random": True}, "children": children,
            }]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(len(children.iterations), 2, msg=f"iterations={children.iterations!r}")
        self.assertLessEqual(children.iterations[-1], 64)

    def test_random_group_records_all_descendants_of_unselected_branch(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config.get("value")))
        skipped_group = step("unselected-group", "group", {"random": False}, children=[
            step("nested-step", "test", {"value": "must-not-run"}),
            step("nested-condition", "condition", {"source": "argument", "name": "missing",
                 "operator": "exists"}, children=[step("deep-step", "test", {"value": "must-not-run"})],
                 ),
        ])
        class FirstChoice:
            def choices(self, population, *, weights, k):
                return [population[0]]

        context = ExecutionContext(metadata={"_native_action_random": FirstChoice()})
        result = ActionExecutionEngine(registry).execute(action([
            step("random-group", "group", {"random": True}, children=[
                step("only-selected", "test", {"value": "selected"}),
                skipped_group,
            ])
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["selected"])
        statuses = {record.step_id: record.status for record in result.steps}
        self.assertEqual(statuses["unselected-group"], StepExecutionStatus.SKIPPED)
        self.assertEqual(statuses["nested-step"], StepExecutionStatus.SKIPPED)
        self.assertEqual(statuses["nested-condition"], StepExecutionStatus.SKIPPED)
        self.assertEqual(statuses["deep-step"], StepExecutionStatus.SKIPPED)


class SkippedBranchHistoryBudgetTests(unittest.TestCase):
    class FirstChoice:
        def choices(self, population, *, weights, k):
            return [population[0]]

    def test_random_group_reserves_history_for_selected_work_before_skips(self):
        registry = SubActionExecutorRegistry()
        registry.register("test", lambda config, context, cancel: None)
        selected = step("selected-group", "group", {"random": False}, children=[
            step(f"selected-{index}", "test") for index in range(10)
        ])
        unselected = [step(f"skipped-{index}", "test") for index in range(100)]
        context = ExecutionContext(metadata={"_native_action_random": self.FirstChoice()})
        result = ActionExecutionEngine(registry, max_steps=64).execute(
            action([step("random-group", "group", {"random": True},
                         children=[selected, *unselected])]),
            context=context,
        )
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertLessEqual(len(result.steps), 64)
        self.assertTrue(any(record.step_id == "selected-9" for record in result.steps))

    def test_condition_reserves_history_for_selected_work_before_skips(self):
        registry = SubActionExecutorRegistry()
        registry.register("test", lambda config, context, cancel: None)
        selected = [step(f"selected-{index}", "test") for index in range(10)]
        unselected = [step(f"skipped-{index}", "test") for index in range(100)]
        result = ActionExecutionEngine(registry, max_steps=64).execute(
            action([{
                "id": "condition", "type": "condition", "enabled": True,
                "config": {"source": "variable", "name": "flag",
                           "operator": "equals", "value": True},
                "children": selected,
                "else_children": unselected,
            }]),
            context=ExecutionContext(variables={"flag": True}),
        )
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertLessEqual(len(result.steps), 64)
        self.assertTrue(any(record.step_id == "selected-9" for record in result.steps))


class RandomGroupSelectionFailureTests(unittest.TestCase):
    def test_random_group_contains_fatal_random_source_failure(self):
        class FatalRandomSource:
            def choices(self, population, *, weights, k):
                raise SystemExit("sensitive random provider detail")

        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config.get("value")))
        context = ExecutionContext(metadata={"_native_action_random": FatalRandomSource()})
        result = ActionExecutionEngine(registry).execute(action([
            step("random-group", "group", {"random": True}, children=[
                step("candidate", "test", {"value": "must-not-run"}),
            ])
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(calls, [])
        self.assertNotIn("sensitive random provider detail", result.error or "")

    def test_random_group_rejects_selection_outside_eligible_children(self):
        class InvalidRandomSource:
            def choices(self, population, *, weights, k):
                return [{"id": "not-an-eligible-child"}]

        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(True))
        context = ExecutionContext(metadata={"_native_action_random": InvalidRandomSource()})
        result = ActionExecutionEngine(registry).execute(action([
            step("random-group", "group", {"random": True}, children=[
                step("candidate", "test"),
            ])
        ]), context=context)
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(calls, [])


class FatalProgressObserverIsolationTests(unittest.TestCase):
    def test_fatal_progress_observer_failure_does_not_escape_execution(self):
        registry = SubActionExecutorRegistry()
        calls = []
        registry.register("test", lambda config, context, cancel: calls.append(config.get("value")))

        def fatal_progress(_update):
            raise SystemExit("observer failure must remain isolated")

        context = ExecutionContext(metadata={"_native_action_progress": fatal_progress})
        result = ActionExecutionEngine(registry).execute(
            action([step("one", "test", {"value": "executed"})]),
            context=context,
        )
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["executed"])


class WhileIterationLimitComparisonRegressionTests(unittest.TestCase):
    def test_iteration_limit_recheck_honors_ignore_case(self):
        definition = action([{
            "id": "loop", "type": "logic.while", "enabled": True,
            "config": {"source": "variable", "name": "mode", "operator": "equals",
                       "value": "a", "ignore_case": True, "max_iterations": 1},
            "children": [step("noop", "noop")],
        }])
        registry = SubActionExecutorRegistry()
        registry.register("noop", lambda config, context, cancel: None)
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"mode": "A"})
        )
        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertEqual(result.error, "While iteration limit exceeded.")

    def test_iteration_limit_recheck_does_not_ignore_strict_value_types(self):
        definition = action([{
            "id": "loop", "type": "logic.while", "enabled": True,
            "config": {"source": "variable", "name": "value", "operator": "equals",
                       "value": True, "max_iterations": 1},
            "children": [step("noop", "noop")],
        }])
        registry = SubActionExecutorRegistry()
        registry.register("noop", lambda config, context, cancel: None)
        result = ActionExecutionEngine(registry).execute(
            definition, context=ExecutionContext(variables={"value": 1})
        )
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)


class JsonObjectRenameKeyTests(unittest.TestCase):
    def _run(self, source, key="old", new_key="new"):
        registry = SubActionExecutorRegistry()
        register_core_scope_executors(registry)
        context = ExecutionContext(variables={"source": source})
        definition = action([step("rename", "core.json.object-rename", {
            "source_name": "source", "key": key, "new_key": new_key, "target_name": "result"
        })])
        return ActionExecutionEngine(registry).execute(definition, context=context), context

    def test_renames_property_without_mutating_source_and_preserves_order(self):
        source = {"first": 1, "old": None, "last": False}
        result, context = self._run(source)
        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(context.variables.lookup("result").value,
                         {"first": 1, "new": None, "last": False})
        self.assertEqual(source, {"first": 1, "old": None, "last": False})

    def test_rejects_missing_or_colliding_keys_without_overwriting_target(self):
        for source, old, new in [({"other": 1}, "missing", "new"),
                                 ({"old": 1, "new": 2}, "old", "new")]:
            result, _context = self._run(source, old, new)
            self.assertEqual(result.status, ActionExecutionStatus.FAILED)
