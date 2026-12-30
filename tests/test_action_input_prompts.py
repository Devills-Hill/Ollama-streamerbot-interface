from __future__ import annotations

import threading
import time
import unittest
import tempfile
from pathlib import Path

from action_input_prompts import InputPromptBroker
from action_definitions import ActionDefinitionStore, validate_action_definition
from action_history import ActionExecutionHistoryStore
from action_execution import ExecutionContext, StepExecutionOutcome
from action_service import NativeActionService


def action_with_input(config):
    return {
        "id": "input-action", "name": "Input action", "enabled": True,
        "options": {"enabled": True}, "triggers": [],
        "subactions": [{"id": "input-step", "type": "input.get", "enabled": True,
                        "name": "Get input", "config": config}],
    }


class InputPromptBrokerTests(unittest.TestCase):
    def _request(self, broker, **overrides):
        values = {
            "prompt": "Enter a value", "input_type": "text", "placeholder": "",
            "required": True, "choices": [], "timeout_seconds": 5,
            "cancellation": threading.Event(), "execution_deadline": time.monotonic() + 5,
        }
        values.update(overrides)
        result = []
        worker = threading.Thread(target=lambda: result.append(broker.request(**values)))
        worker.start()
        return worker, result

    def test_typed_response_is_returned_to_waiting_execution(self):
        broker = InputPromptBroker()
        worker, result = self._request(broker, input_type="number")
        prompt = None
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline and prompt is None:
            pending = broker.list_pending()["prompts"]
            prompt = pending[0] if pending else None
            time.sleep(0.01)
        self.assertIsNotNone(prompt)
        broker.respond(prompt["prompt_id"], 12.5)
        worker.join(1)
        self.assertFalse(worker.is_alive())
        self.assertEqual(result[0], {"status": "answered", "value": 12.5})

    def test_choice_response_must_match_offered_option(self):
        broker = InputPromptBroker()
        worker, result = self._request(broker, input_type="choice", choices=["red", "blue"])
        deadline = time.monotonic() + 1
        prompt = None
        while time.monotonic() < deadline and prompt is None:
            pending = broker.list_pending()["prompts"]
            prompt = pending[0] if pending else None
            time.sleep(0.01)
        self.assertIsNotNone(prompt)
        with self.assertRaises(ValueError):
            broker.respond(prompt["prompt_id"], "green")
        broker.respond(prompt["prompt_id"], "blue")
        worker.join(1)
        self.assertEqual(result[0]["value"], "blue")

    def test_cancelled_execution_releases_prompt(self):
        broker = InputPromptBroker()
        broker.list_pending()
        cancellation = threading.Event()
        worker, result = self._request(broker, cancellation=cancellation)
        cancellation.set()
        worker.join(1)
        self.assertFalse(worker.is_alive())
        self.assertEqual(result[0]["status"], "cancelled")
        self.assertEqual(broker.list_pending()["prompts"], [])


    def test_operator_dismissal_returns_dismissed_status(self):
        broker = InputPromptBroker()
        worker, result = self._request(broker)
        deadline = time.monotonic() + 1
        prompt = None
        while time.monotonic() < deadline and prompt is None:
            pending = broker.list_pending()["prompts"]
            prompt = pending[0] if pending else None
            time.sleep(0.01)
        self.assertIsNotNone(prompt)
        broker.cancel(prompt["prompt_id"])
        worker.join(1)
        self.assertEqual(result[0]["status"], "dismissed")

    def test_operator_disconnect_expires_waiting_prompt(self):
        import action_input_prompts
        old_lease = action_input_prompts.OPERATOR_LEASE_SECONDS
        old_initial = action_input_prompts.INITIAL_OPERATOR_WAIT_SECONDS
        action_input_prompts.OPERATOR_LEASE_SECONDS = 0.03
        action_input_prompts.INITIAL_OPERATOR_WAIT_SECONDS = 0.03
        try:
            broker = InputPromptBroker()
            broker.list_pending()
            worker, result = self._request(broker, timeout_seconds=5,
                                           execution_deadline=time.monotonic() + 5)
            worker.join(1)
            self.assertFalse(worker.is_alive())
            self.assertEqual(result[0]["status"], "operator_disconnected")
        finally:
            action_input_prompts.OPERATOR_LEASE_SECONDS = old_lease
            action_input_prompts.INITIAL_OPERATOR_WAIT_SECONDS = old_initial

    def test_prompt_capacity_is_bounded(self):
        broker = InputPromptBroker(max_pending=1)
        broker.list_pending()
        first, first_result = self._request(broker, timeout_seconds=1, execution_deadline=time.monotonic()+1)
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline and not broker.list_pending()["prompts"]:
            time.sleep(0.01)
        second, second_result = self._request(broker)
        second.join(1)
        self.assertEqual(second_result[0]["status"], "capacity")
        first.join(2)
        self.assertFalse(first.is_alive())


class GetInputDefinitionAndServiceTests(unittest.TestCase):
    def test_schema_accepts_choice_prompt_and_rejects_invalid_choice_contract(self):
        valid = action_with_input({
            "prompt": "Choose", "input_type": "choice", "variable_name": "choice",
            "success_variable": "inputSuccess", "choices": ["A", "B"],
            "timeout_seconds": 20, "required": True, "placeholder": "",
        })
        normalized = validate_action_definition(valid)
        self.assertEqual(normalized["subactions"][0]["config"]["choices"], ["A", "B"])
        invalid = action_with_input({
            "prompt": "Choose", "input_type": "choice", "variable_name": "choice",
            "success_variable": "inputSuccess", "choices": ["A", "A"],
        })
        with self.assertRaises(ValueError):
            validate_action_definition(invalid)

    def test_service_executor_stores_response_and_success_in_execution_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            broker = InputPromptBroker()
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                input_prompt_broker=broker,
            )
            try:
                context = ExecutionContext()
                cancellation = threading.Event()
                outcomes = []
                config = {
                    "prompt": "What is your name?", "input_type": "text",
                    "variable_name": "operatorName", "success_variable": "inputSuccess",
                    "timeout_seconds": 5, "required": True, "placeholder": "",
                }
                worker = threading.Thread(target=lambda: outcomes.append(
                    service.executors.get("input.get")(config, context, cancellation)
                ))
                worker.start()
                deadline = time.monotonic() + 1
                prompt = None
                while time.monotonic() < deadline and prompt is None:
                    pending = broker.list_pending()["prompts"]
                    prompt = pending[0] if pending else None
                    time.sleep(0.01)
                self.assertIsNotNone(prompt)
                broker.respond(prompt["prompt_id"], "LocalCast")
                worker.join(1)
                self.assertFalse(worker.is_alive())
                self.assertIsInstance(outcomes[0], StepExecutionOutcome)
                self.assertTrue(outcomes[0].has_result)
                self.assertEqual(outcomes[0].result, {"answered": True, "inputType": "text", "value": "LocalCast"})
                self.assertEqual(context.variables.lookup("operatorName").value, "LocalCast")
                self.assertIs(context.variables.lookup("inputSuccess").value, True)
            finally:
                service.shutdown(wait=True)


if __name__ == "__main__":
    unittest.main()
