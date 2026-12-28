from __future__ import annotations

import unittest

from action_execution import ActionExecutionEngine, ActionExecutionStatus, ExecutionContext, SubActionExecutorRegistry


class RootLoopScopeTests(unittest.TestCase):
    def test_root_execution_discards_stale_loop_frames_before_running(self):
        calls = []
        registry = SubActionExecutorRegistry()
        registry.register("record", lambda config, context, cancellation: calls.append(config["value"]))
        context = ExecutionContext(metadata={
            "_native_action_loop_frames": [{"signal": "break"}],
        })
        definition = {
            "id": "root-scope", "enabled": True, "options": {"enabled": True},
            "subactions": [{"id": "record", "type": "record", "enabled": True,
                            "config": {"value": "ran"}}],
        }

        result = ActionExecutionEngine(registry).execute(definition, context)

        self.assertEqual(result.status, ActionExecutionStatus.COMPLETED)
        self.assertEqual(calls, ["ran"])
        self.assertNotIn("_native_action_loop_frames", context.metadata)

    def test_root_execution_cleans_loop_frames_after_unexpected_failure(self):
        class ExplodingSteps(list):
            def __iter__(self):
                raise RuntimeError("unexpected iteration failure")

        context = ExecutionContext(metadata={
            "_native_action_loop_frames": [{"signal": "continue"}],
        })
        definition = {
            "id": "root-scope", "enabled": True, "options": {"enabled": True},
            "subactions": ExplodingSteps(),
        }

        result = ActionExecutionEngine(SubActionExecutorRegistry()).execute(definition, context)

        self.assertEqual(result.status, ActionExecutionStatus.FAILED)
        self.assertNotIn("_native_action_loop_frames", context.metadata)


if __name__ == "__main__":
    unittest.main()
