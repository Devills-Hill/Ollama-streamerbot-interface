from __future__ import annotations

import unittest

from execution_variables import (
    ExecutionArgumentStack, ExecutionVariableScope, interpolate_template,
    resolve_value,
)


class ExecutionArgumentStackTests(unittest.TestCase):
    def test_newest_argument_frame_wins_and_pop_restores_parent(self):
        stack = ExecutionArgumentStack({"viewer": "alice", "count": 1})
        stack.push({"viewer": "bob"})
        self.assertEqual(stack.lookup("viewer").value, "bob")
        stack.pop()
        self.assertEqual(stack.lookup("viewer").value, "alice")

    def test_missing_and_json_null_are_distinct(self):
        stack = ExecutionArgumentStack({"explicit_null": None})
        self.assertTrue(stack.lookup("explicit_null").found)
        self.assertIsNone(stack.lookup("explicit_null").value)
        self.assertFalse(stack.lookup("missing").found)

    def test_argument_names_are_case_sensitive(self):
        stack = ExecutionArgumentStack({"Viewer": "alice"})
        self.assertTrue(stack.lookup("Viewer").found)
        self.assertFalse(stack.lookup("viewer").found)

    def test_argument_frames_are_bounded_and_json_only(self):
        stack = ExecutionArgumentStack()
        with self.assertRaises(ValueError):
            stack.push({"bad": object()})
        with self.assertRaises(ValueError):
            ExecutionArgumentStack({"x" * 65: 1})

    def test_argument_assignment_is_local_to_current_frame(self):
        stack = ExecutionArgumentStack({"viewer": "alice", "count": 1})
        stack.set("count", 2)
        stack.push({"nested": True})
        stack.set("count", 3)
        stack.set("child_only", "yes")
        self.assertEqual(stack.lookup("count").value, 3)
        self.assertTrue(stack.lookup("child_only").found)
        stack.pop()
        self.assertEqual(stack.lookup("count").value, 2)
        self.assertFalse(stack.lookup("child_only").found)

    def test_argument_lookup_returns_isolated_compound_values(self):
        stack = ExecutionArgumentStack({"payload": {"items": [1, {"name": "safe"}]}})
        observed = stack.lookup("payload").value
        observed["items"][1]["name"] = "mutated"
        observed["items"].append(2)
        self.assertEqual(stack.lookup("payload").value, {"items": [1, {"name": "safe"}]})

    def test_argument_delete_removes_newest_definition_and_reveals_parent(self):
        stack = ExecutionArgumentStack({"viewer": "alice", "count": 1})
        stack.push({"viewer": "bob", "local": True})
        self.assertTrue(stack.delete("viewer"))
        self.assertEqual(stack.lookup("viewer").value, "alice")
        self.assertTrue(stack.delete("local"))
        self.assertFalse(stack.lookup("local").found)
        self.assertFalse(stack.delete("local"))
        self.assertEqual(stack.snapshot(), {"viewer": "alice", "count": 1})

    def test_argument_delete_validates_names(self):
        stack = ExecutionArgumentStack({"viewer": "alice"})
        with self.assertRaises(ValueError):
            stack.delete("")
        with self.assertRaises(ValueError):
            stack.delete("x" * 65)
        self.assertEqual(stack.lookup("viewer").value, "alice")

    def test_argument_assignment_rejects_invalid_values_without_mutating_frame(self):
        stack = ExecutionArgumentStack({"count": 1})
        with self.assertRaises(ValueError):
            stack.set("invalid", object())
        with self.assertRaises(ValueError):
            stack.set("x" * 65, 2)
        self.assertEqual(stack.snapshot(), {"count": 1})


class ExecutionVariableScopeTests(unittest.TestCase):
    def test_scope_parent_chain_is_bounded(self):
        scope = ExecutionVariableScope()
        for _ in range(11):
            scope = scope.child()
        with self.assertRaises(ValueError):
            scope.child()
        with self.assertRaises(ValueError):
            ExecutionVariableScope(parent=object())

    def test_local_values_shadow_parent_and_parent_is_read_only_from_child(self):
        parent = ExecutionVariableScope({"score": 10, "shared": "parent"})
        child = parent.child()
        child.set("shared", "child")
        child.set("new", True)
        self.assertEqual(child.lookup("shared").value, "child")
        self.assertEqual(parent.lookup("shared").value, "parent")
        self.assertEqual(child.lookup("score").value, 10)
        self.assertFalse(parent.lookup("new").found)

    def test_variable_lookup_returns_isolated_local_and_inherited_values(self):
        parent = ExecutionVariableScope({"payload": {"items": [1, {"name": "safe"}]}})
        child = parent.child()
        observed = child.lookup("payload").value
        observed["items"][1]["name"] = "mutated"
        observed["items"].append(2)
        self.assertEqual(parent.lookup("payload").value, {"items": [1, {"name": "safe"}]})
        local = {"nested": [1]}
        child.set("local", local)
        local["nested"].append(2)
        observed_local = child.lookup("local").value
        observed_local["nested"].append(3)
        self.assertEqual(child.lookup("local").value, {"nested": [1]})

    def test_explicit_null_is_present_and_case_sensitive(self):
        scope = ExecutionVariableScope({"nullable": None, "Viewer": "alice"})
        self.assertTrue(scope.lookup("nullable").found)
        self.assertIsNone(scope.lookup("nullable").value)
        self.assertFalse(scope.lookup("Nullable").found)
        self.assertFalse(scope.lookup("viewer").found)

    def test_increment_initializes_and_rejects_non_numeric_values(self):
        scope = ExecutionVariableScope()
        self.assertEqual(scope.increment("count", 2), 2)
        self.assertEqual(scope.increment("count"), 3)
        scope.set("label", "text")
        with self.assertRaises(ValueError):
            scope.increment("label")

    def test_delete_removes_local_value_and_reveals_parent(self):
        parent = ExecutionVariableScope({"shared": "parent", "local": 1})
        child = parent.child()
        child.set("shared", "child")
        child.set("temporary", True)
        self.assertTrue(child.delete("shared"))
        self.assertEqual(child.lookup("shared").value, "parent")
        self.assertTrue(child.delete("temporary"))
        self.assertFalse(child.lookup("temporary").found)
        self.assertFalse(child.delete("temporary"))
        self.assertEqual(parent.lookup("shared").value, "parent")

    def test_clear_current_removes_only_newest_argument_frame(self):
        stack = ExecutionArgumentStack({"shared": "parent", "inherited": 3})
        stack.push({"shared": "child", "temporary": True})
        self.assertEqual(stack.clear_current(), 2)
        self.assertEqual(stack.lookup("shared").value, "parent")
        self.assertEqual(stack.lookup("inherited").value, 3)
        self.assertFalse(stack.lookup("temporary").found)
        self.assertEqual(stack.clear_current(), 0)
        self.assertEqual(stack.snapshot(), {"shared": "parent", "inherited": 3})

    def test_delete_validates_names(self):
        scope = ExecutionVariableScope({"value": 1})
        with self.assertRaises(ValueError):
            scope.delete("")
        with self.assertRaises(ValueError):
            scope.delete("x" * 65)
        self.assertEqual(scope.lookup("value").value, 1)

    def test_clear_removes_local_values_and_reveals_inherited_values(self):
        parent = ExecutionVariableScope({"shared": "parent", "inherited": 9})
        child = parent.child()
        child.set("shared", "child")
        child.set("temporary", True)
        self.assertEqual(child.clear(), 2)
        self.assertEqual(child.snapshot(include_parent=False), {})
        self.assertEqual(child.lookup("shared").value, "parent")
        self.assertEqual(child.lookup("inherited").value, 9)
        self.assertEqual(parent.snapshot(), {"shared": "parent", "inherited": 9})
        self.assertEqual(child.clear(), 0)

    def test_resolution_prefers_variables_then_arguments(self):
        args = ExecutionArgumentStack({"name": "argument", "fallback": 4})
        variables = ExecutionVariableScope({"name": "variable"})
        self.assertEqual(resolve_value("name", args, variables).value, "variable")
        self.assertEqual(resolve_value("fallback", args, variables).value, 4)

    def test_snapshots_are_isolated_and_include_parent_by_default(self):
        parent = ExecutionVariableScope({"a": 1})
        child = parent.child()
        child.set("b", 2)
        self.assertEqual(child.snapshot(), {"a": 1, "b": 2})
        self.assertEqual(child.snapshot(include_parent=False), {"b": 2})


class ExecutionInterpolationTests(unittest.TestCase):
    def test_interpolates_scalar_values(self):
        args = ExecutionArgumentStack({"viewer": "alice", "count": 3, "active": True, "empty": None})
        variables = ExecutionVariableScope({"viewer": "bob"})
        self.assertEqual(
            interpolate_template("Hi ${viewer} ${count} ${active} ${empty}", args, variables),
            "Hi bob 3 true ",
        )

    def test_unknown_and_compound_values_fail_closed(self):
        args = ExecutionArgumentStack({"object": {"nested": True}})
        variables = ExecutionVariableScope()
        with self.assertRaises(ValueError):
            interpolate_template("Hello ${missing}", args, variables)
        with self.assertRaises(ValueError):
            interpolate_template("Value ${object}", args, variables)

    def test_interpolates_numeric_leading_argument_and_variable_names(self):
        arguments = ExecutionArgumentStack({"123viewer": "alice"})
        variables = ExecutionVariableScope({"7score": 42})
        self.assertEqual(
            interpolate_template("viewer=${123viewer}; score=${7score}", arguments, variables),
            "viewer=alice; score=42",
        )
    def test_templates_without_tokens_are_unchanged(self):
        self.assertEqual(interpolate_template("plain text", ExecutionArgumentStack(), ExecutionVariableScope()), "plain text")


if __name__ == "__main__":
    unittest.main()


class DottedExecutionValueLookupTests(unittest.TestCase):
    def test_resolves_nested_event_fields_and_array_indexes(self):
        arguments = ExecutionArgumentStack({
            "event": {
                "data": {"guest": {"name": "Viewer"}, "participants": [
                    {"user_id": "100"}, {"user_id": "200"},
                ]},
            },
        })
        variables = ExecutionVariableScope()
        self.assertEqual(resolve_value("event.data.guest.name", arguments, variables).value, "Viewer")
        self.assertEqual(resolve_value("event.data.participants.1.user_id", arguments, variables).value, "200")

    def test_exact_dotted_name_takes_precedence_over_path_resolution(self):
        arguments = ExecutionArgumentStack({
            "event.data.name": "literal", "event": {"data": {"name": "nested"}},
        })
        self.assertEqual(resolve_value("event.data.name", arguments, ExecutionVariableScope()).value, "literal")

    def test_variable_root_shadows_argument_root_for_nested_paths(self):
        arguments = ExecutionArgumentStack({"event": {"data": {"name": "argument"}}})
        variables = ExecutionVariableScope({"event": {"data": {"name": "variable"}}})
        result = resolve_value("event.data.name", arguments, variables)
        self.assertEqual(result.value, "variable")
        self.assertEqual(result.source, "variable")

    def test_nested_null_is_present_and_missing_or_invalid_paths_are_absent(self):
        arguments = ExecutionArgumentStack({"event": {"data": {"nullable": None, "items": []}}})
        variables = ExecutionVariableScope()
        nullable = resolve_value("event.data.nullable", arguments, variables)
        self.assertTrue(nullable.found)
        self.assertIsNone(nullable.value)
        self.assertFalse(resolve_value("event.data.missing", arguments, variables).found)
        self.assertFalse(resolve_value("event.data.items.999999999", arguments, variables).found)


    def test_array_path_indexes_require_canonical_decimal_notation(self):
        arguments = ExecutionArgumentStack({
            "event": {"items": ["zero", "one", "two"]},
        })
        variables = ExecutionVariableScope()
        self.assertEqual(resolve_value("event.items.0", arguments, variables).value, "zero")
        self.assertEqual(resolve_value("event.items.2", arguments, variables).value, "two")
        self.assertFalse(resolve_value("event.items.00", arguments, variables).found)
        self.assertFalse(resolve_value("event.items.01", arguments, variables).found)
        self.assertFalse(resolve_value("event.items.+1", arguments, variables).found)

    def test_interpolation_supports_nested_twitch_event_values(self):
        arguments = ExecutionArgumentStack({
            "event": {"guest_user_name": "Guest", "meta": {"event_type": "channel.guest_star_guest.update"}},
        })
        self.assertEqual(
            interpolate_template(
                "Hello ${event.guest_user_name} (${event.meta.event_type})",
                arguments, ExecutionVariableScope(),
            ),
            "Hello Guest (channel.guest_star_guest.update)",
        )
