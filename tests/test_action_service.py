from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from action_definitions import ActionDefinitionStore
from action_execution import ExecutionContext
from action_history import ActionExecutionHistoryStore
from action_service import NativeActionService, _normalize_action_file_line, _twitch_delivery_confirmed, _valid_pinned_chat_read_result, _valid_twitch_record_list, _valid_twitch_schedule, _valid_twitch_channel_info, _valid_twitch_follower_record, _valid_twitch_subscriber_record
from action_queue import ActionQueueScheduler, QueueSchedulerError
from action_timer_scheduler import NativeActionTimerScheduler


def definition():
    return {
        "schema_version": 1, "id": "native-test", "name": "Native test", "group": "Tests",
        "description": "Service test", "enabled": True,
        "options": {"enabled": True, "concurrent": False, "always_run": False,
                    "exclude_from_history": False, "random_weight": 1, "queue": "default"},
        "triggers": [], "subactions": [
            {"id": "delay", "type": "delay", "enabled": True, "name": "Wait",
             "config": {"milliseconds": 1}}
        ],
    }


class NativeActionTimerFatalExitTests(unittest.TestCase):
    def test_timer_worker_does_not_swallow_process_control_exceptions(self):
        class FatalDefinitions:
            def snapshot(self):
                raise SystemExit("stop timer worker")

        scheduler = NativeActionTimerScheduler(
            FatalDefinitions(), lambda *_args, **_kwargs: "unused", poll_seconds=0.1,
        )
        exited = threading.Event()
        captured = []
        original_hook = threading.excepthook

        def capture_thread_exception(args):
            captured.append(args.exc_type)
            exited.set()

        threading.excepthook = capture_thread_exception
        try:
            scheduler.start(lambda: True)
            self.assertTrue(exited.wait(2), "fatal timer exception should terminate its worker")
            self.assertEqual(captured, [SystemExit])
            self.assertEqual(scheduler.snapshot()["status"], "stopped")
            self.assertEqual(scheduler.snapshot()["last_error"], "")
        finally:
            threading.excepthook = original_hook
            scheduler.stop(timeout=1)


class NativeActionServiceTests(unittest.TestCase):
    def test_action_file_auto_type_never_emits_non_finite_floats(self):
        for value in ("1e999", "-9.9e999", ".9e999"):
            with self.subTest(value=value):
                self.assertEqual(_normalize_action_file_line(value, True), value)
        self.assertEqual(_normalize_action_file_line("1.25e2", True), 125.0)
        self.assertEqual(_normalize_action_file_line("true", True), True)
        self.assertEqual(_normalize_action_file_line("1e999", False), "1e999")

    def test_twitch_subscriber_record_requires_safe_identity_and_exact_types(self):
        valid = {"user_id": "123", "login": "viewer_1", "name": "Viewer One",
                 "tier": "1000", "is_gift": False}
        self.assertEqual(_valid_twitch_subscriber_record(valid), {
            "userId": "123", "login": "viewer_1", "name": "Viewer One",
            "tier": "1000", "isGift": False,
        })
        for field, value in (("user_id", "12x"), ("login", "bad login"),
                             ("name", "bad\nname"), ("name", "bad\ud800name"),
                             ("tier", "4000"), ("is_gift", 0)):
            invalid = dict(valid)
            invalid[field] = value
            self.assertIsNone(_valid_twitch_subscriber_record(invalid))

    def test_pinned_chat_read_requires_exact_boolean_presence_flag(self):
        self.assertTrue(_valid_pinned_chat_read_result({"found": True}))
        self.assertTrue(_valid_pinned_chat_read_result({"found": False, "message": None}))
        self.assertFalse(_valid_pinned_chat_read_result({"found": 1}))
        self.assertFalse(_valid_pinned_chat_read_result({"found": 0}))
        self.assertFalse(_valid_pinned_chat_read_result({"found": "true"}))
        self.assertFalse(_valid_pinned_chat_read_result([]))
        self.assertFalse(_valid_pinned_chat_read_result({}))

    def test_twitch_lookup_collections_are_bounded_and_structurally_valid(self):
        self.assertTrue(_valid_twitch_record_list([{"id": "1"}]))
        self.assertTrue(_valid_twitch_record_list([]))
        self.assertFalse(_valid_twitch_record_list(None))
        self.assertFalse(_valid_twitch_record_list([{"id": "1"}, "invalid"]))
        self.assertFalse(_valid_twitch_record_list([{}] * 101))
        self.assertTrue(_valid_twitch_schedule({"segments": [], "cursor": None}))
        self.assertTrue(_valid_twitch_schedule({"segments": [{"id": "1"}], "cursor": "next"}))
        self.assertFalse(_valid_twitch_schedule({"segments": [None], "cursor": None}))
        self.assertFalse(_valid_twitch_schedule({"segments": [{}] * 26, "cursor": None}))
        self.assertFalse(_valid_twitch_schedule({"segments": [], "cursor": "x" * 513}))
        self.assertFalse(_valid_twitch_schedule([]))

    def test_twitch_channel_metadata_must_match_and_be_bounded(self):
        from types import SimpleNamespace

        valid = SimpleNamespace(
            broadcaster_id="123", broadcaster_name="Streamer", broadcaster_language="en",
            game_id="42", game_name="Game", title="Live", delay=0, tags=["tag"],
            content_classification_labels=[], is_branded_content=False,
        )
        self.assertTrue(_valid_twitch_channel_info(valid, "123"))
        self.assertFalse(_valid_twitch_channel_info(valid, "999"))
        self.assertFalse(_valid_twitch_channel_info(
            SimpleNamespace(**{**vars(valid), "delay": True}), "123"
        ))
        self.assertFalse(_valid_twitch_channel_info(
            SimpleNamespace(**{**vars(valid), "is_branded_content": 0}), "123"
        ))
        self.assertFalse(_valid_twitch_channel_info(
            SimpleNamespace(**{**vars(valid), "title": "x" * 501}), "123"
        ))
        self.assertFalse(_valid_twitch_channel_info(
            SimpleNamespace(**{**vars(valid), "tags": ["x" * 65]}), "123"
        ))

    def test_twitch_follower_record_requires_valid_identity_and_past_timestamp(self):
        from datetime import datetime, timezone, timedelta

        past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        record = {"user_id": "123", "login": "viewer_1", "name": "Viewer", "followed_at": past}
        self.assertEqual(_valid_twitch_follower_record(record)["userId"], "123")
        self.assertIsNone(_valid_twitch_follower_record({**record, "user_id": 123}))
        self.assertIsNone(_valid_twitch_follower_record({**record, "login": "invalid login"}))
        self.assertIsNone(_valid_twitch_follower_record({**record, "name": "bad\nname"}))
        self.assertIsNone(_valid_twitch_follower_record({**record, "followed_at": "not-a-date"}))
        self.assertIsNone(_valid_twitch_follower_record({**record, "followed_at": "2026-01-01T00:00:00"}))
        future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        self.assertIsNone(_valid_twitch_follower_record({**record, "followed_at": future}))

    def test_native_twitch_action_delivery_requires_twitch_provider_and_platform(self):
        from provider_contracts import DeliveryResult

        self.assertTrue(_twitch_delivery_confirmed(DeliveryResult("twitch", "twitch", "sent")))
        self.assertFalse(_twitch_delivery_confirmed(DeliveryResult("youtube", "twitch", "sent")))
        self.assertFalse(_twitch_delivery_confirmed(DeliveryResult("twitch", "youtube", "sent")))
        self.assertFalse(_twitch_delivery_confirmed(DeliveryResult("twitch", "twitch", "unknown")))
        self.assertFalse(_twitch_delivery_confirmed({"provider": "twitch", "platform": "twitch", "status": "sent"}))

    def test_executor_capabilities_distinguish_advertised_and_executable_types(self):
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                capabilities = service.executor_capabilities()
                self.assertIn("core.arguments.set-argument", capabilities["registered_types"])
                self.assertIn("twitch.channel.set_title", capabilities["advertised_types"])
                self.assertEqual(
                    capabilities["unsupported_count"],
                    len(capabilities["unsupported_types"]),
                )
                executable = set(capabilities["executable_types"])
                engine_native = {
                    "comment", "condition", "flow.stop", "group", "logic.break",
                    "logic.case", "logic.default", "logic.loop-break",
                    "logic.loop-continue", "logic.switch", "logic.while",
                }
                self.assertEqual(set(capabilities["engine_native_types"]), engine_native)
                self.assertTrue(engine_native.issubset(executable))
                self.assertTrue(set(capabilities["registered_types"]).issubset(executable))
                self.assertEqual(
                    set(capabilities["unsupported_types"]),
                    set(capabilities["advertised_types"]) - executable,
                )
                self.assertTrue(set(capabilities["unsupported_types"]).isdisjoint(executable))
                self.assertEqual(capabilities["executable_count"],
                                 len(set(capabilities["advertised_types"]) & executable))
            finally:
                service.shutdown()

    def test_unexpected_execution_failure_logs_only_exception_category(self):
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                def explode(*args, **kwargs):
                    raise RuntimeError("sensitive provider response")
                service.engine._run_sequence = explode
                with self.assertLogs("native_actions.execution", level="WARNING") as captured:
                    result = service.engine.execute(definition())
                self.assertEqual(result.status.value, "failed")
                self.assertEqual(result.error, "Action execution failed unexpectedly.")
                self.assertEqual(len(captured.output), 1)
                self.assertIn("RuntimeError", captured.output[0])
                self.assertNotIn("sensitive provider response", captured.output[0])
            finally:
                service.shutdown()

    def test_default_service_registers_core_scope_executors(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                self.assertIn("core.arguments.set-argument", service.executors.supported_types())
                context = ExecutionContext(arguments={"viewer": "alice"})
                result = service.engine.execute({
                    "id": "core-scope", "enabled": True,
                    "options": {"enabled": True},
                    "subactions": [{
                        "id": "set-viewer", "type": "core.arguments.set-argument",
                        "enabled": True, "config": {"name": "viewer", "value": "bob"},
                    }],
                }, context=context)
                self.assertEqual(result.status.value, "completed")
                self.assertEqual(context.arguments.lookup("viewer").value, "bob")
            finally:
                service.shutdown()

    def test_charity_campaign_action_publishes_campaign_and_found_fields(self):
        from action_execution import ExecutionContext
        campaign = {
            "id": "campaign-1", "broadcaster_id": "123", "charity_name": "Example",
            "current_amount": {"value": 1234, "decimal_places": 2, "currency": "EUR"},
        }
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_charity_campaign_lookup=lambda broadcaster_id: calls.append(broadcaster_id) or campaign,
            )
            try:
                self.assertIn("twitch.charity.campaign.get", service.executors.supported_types())
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.charity.campaign.get")(
                    {"variable_name": "campaign"}, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result, campaign)
                self.assertEqual(calls, ["123"])
                self.assertTrue(context.lookup("campaignFound").value)
                self.assertEqual(context.lookup("campaignCharityName").value, "Example")
                self.assertTrue(context.lookup("twitchCharityCampaignFound").value)
            finally:
                service.shutdown()

    def test_charity_campaign_action_handles_no_campaign_and_broadcaster_mismatch(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_charity_campaign_lookup=lambda _broadcaster_id: None,
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.charity.campaign.get")(
                    {}, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertIsNone(outcome.result)
                self.assertFalse(context.lookup("twitchCharityCampaignFound").value)
            finally:
                service.shutdown()

        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_charity_campaign_lookup=lambda _broadcaster_id: {
                    "broadcaster_id": "999", "id": "campaign-1"},
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.charity.campaign.get")(
                    {}, context, threading.Event())
                self.assertIsNotNone(outcome.error)
                self.assertFalse(context.lookup("twitchCharityCampaignFound").value)
            finally:
                service.shutdown()

    def test_prediction_create_action_checks_safety_and_publishes_result(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_prediction_create=lambda *args: calls.append(args) or {
                    "prediction_id": "prediction-1", "broadcaster_id": "123",
                    "title": "Will it happen?", "status": "ACTIVE",
                    "outcomes": [{"id": "yes", "title": "Yes"}, {"id": "no", "title": "No"}]},
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.prediction.create")(
                    {"title": "Will it happen?", "outcomes": ["Yes", "No"], "prediction_window": 300},
                    context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertEqual(calls, [("123", "Will it happen?", ["Yes", "No"], 300)])
                self.assertTrue(context.lookup("twitchPredictionCreated").value)
                self.assertFalse(context.lookup("twitchPredictionOutcomeUnknown").value)
            finally:
                service.shutdown()

    def test_prediction_end_action_suppresses_ambiguous_retry(self):
        from action_execution import ExecutionContext
        class UnknownOutcome(RuntimeError):
            outcome_unknown = True
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_prediction_end=lambda *args: calls.append(args) or (_ for _ in ()).throw(UnknownOutcome()),
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.prediction.resolve")(
                    {"prediction_id": "prediction-1", "winning_outcome_id": "outcome-1"},
                    context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertTrue(context.lookup("twitchPredictionOutcomeUnknown").value)
                self.assertFalse(context.lookup("twitchPredictionEnded").value)
                self.assertEqual(calls, [("123", "prediction-1", "outcome-1", False)])
            finally:
                service.shutdown()

    def test_group_points_award_rejects_members_from_another_account(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                group = service.membership_group_store.create_group("VIP")
                service.membership_group_store.add_member(group["id"], {
                    "provider": "twitch", "platform": "twitch",
                    "account_id": "1001", "user_id": "2002",
                })
                calls = []
                service.points_store.award_many = lambda *args, **kwargs: calls.append(args)
                context = ExecutionContext(
                    arguments={"provider": "twitch", "platform": "twitch", "account_id": "broadcaster-2"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("points.award_group")(
                    {"group_id": group["id"], "definition_id": "credits", "amount": "5"},
                    context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertEqual(calls, [])
                self.assertFalse(context.lookup("success").value)
            finally:
                service.shutdown()

    def test_membership_group_management_publishes_bounded_results(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                context = ExecutionContext(metadata={"_native_action_safety_check": lambda: True})
                created = service.executors.get("membership.group.create")(
                    {"name": "VIP"}, context, threading.Event(),
                )
                self.assertTrue(created.has_result)
                group_id = created.result["groupId"]
                self.assertEqual(created.result, {
                    "groupId": group_id, "name": "VIP", "memberCount": 0,
                })

                listed = service.executors.get("membership.group.list")(
                    {}, context, threading.Event(),
                )
                self.assertTrue(listed.has_result)
                self.assertEqual(listed.result["count"], 1)
                self.assertEqual(listed.result["groups"], [{
                    "groupId": group_id, "name": "VIP", "memberCount": 0,
                }])

                renamed = service.executors.get("membership.group.rename")(
                    {"group_id": group_id, "name": "Founders"}, context, threading.Event(),
                )
                self.assertEqual(renamed.result["name"], "Founders")
                deleted = service.executors.get("membership.group.delete")(
                    {"group_id": group_id}, context, threading.Event(),
                )
                self.assertEqual(deleted.result, {"groupId": group_id, "deleted": True})
            finally:
                service.shutdown()

    def test_membership_group_add_remove_use_verified_invoking_identity(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                safety = {"_native_action_safety_check": lambda: True}
                created = service.executors.get("membership.group.create")(
                    {"name": "VIP"}, ExecutionContext(metadata=safety), threading.Event(),
                )
                group_id = created.result["groupId"]
                identity = {
                    "provider": "twitch", "platform": "twitch", "account_id": "broadcaster-1",
                    "actor_id": "viewer-7", "key": "twitch:twitch:broadcaster-1:viewer-7",
                }
                context = ExecutionContext(arguments={"actor_identity": identity}, metadata=safety)
                added = service.executors.get("membership.group.add_member")(
                    {"group_id": group_id}, context, threading.Event(),
                )
                self.assertEqual(added.result, {
                    "groupId": group_id, "operation": "add", "changed": "added",
                })
                self.assertEqual(len(next(iter(service.membership_group_store.snapshot()["groups"].values()))["members"]), 1)
                removed = service.executors.get("membership.group.remove_member")(
                    {"group_id": group_id}, context, threading.Event(),
                )
                self.assertEqual(removed.result, {
                    "groupId": group_id, "operation": "remove", "changed": "removed",
                })
                self.assertEqual(next(iter(service.membership_group_store.snapshot()["groups"].values()))["members"], {})
            finally:
                service.shutdown()

    def test_group_points_award_uses_application_membership_store_by_default(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                group = service.membership_group_store.create_group("VIP")
                service.membership_group_store.add_member(group["id"], {
                    "provider": "twitch", "platform": "twitch",
                    "account_id": "broadcaster-1", "user_id": "viewer-7",
                    "login": "viewer", "display_name": "Viewer",
                })
                awarded = []
                service.points_store.award_many = lambda definition_id, members, amount, **kwargs: (
                    awarded.append((definition_id, members, amount, kwargs)) or len(members)
                )
                context = ExecutionContext(
                    arguments={"provider": "twitch", "platform": "twitch", "account_id": "broadcaster-1"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("points.award_group")(
                    {"group_id": group["id"], "definition_id": "credits", "amount": "5"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(awarded[0][0:3], ("credits", [("twitch", "viewer-7")], 5))
                self.assertEqual(awarded[0][3]["reason"], "native action membership group award")
            finally:
                service.shutdown()

    def test_membership_group_member_change_rejects_unverified_identity(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                created = service.membership_group_store.create_group("VIP")
                context = ExecutionContext(
                    arguments={"actor_id": "forged-viewer"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("membership.group.add_member")(
                    {"group_id": created["id"]}, context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertIn("verified", outcome.error or "")
                self.assertEqual(next(iter(service.membership_group_store.snapshot()["groups"].values()))["members"], {})
            finally:
                service.shutdown()

    def test_operator_input_answer_publishes_structured_result(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                service.input_prompt_broker.request = lambda **kwargs: {
                    "status": "answered", "value": "ready",
                }
                context = ExecutionContext()
                outcome = service.executors.get("input.get")({
                    "prompt": "Enter status", "input_type": "text",
                    "variable_name": "operatorValue", "success_variable": "operatorSuccess",
                }, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result, {
                    "answered": True, "inputType": "text", "value": "ready",
                })
                self.assertEqual(context.lookup("operatorValue").value, "ready")
                self.assertTrue(context.lookup("operatorSuccess").value)
            finally:
                service.shutdown()

    def test_points_lookup_and_award_publish_structured_results(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                service.points_store.get_balance = lambda *args: 42
                context = ExecutionContext(arguments={"provider": "twitch", "platform": "twitch", "account_id": "123456", "actor_id": "viewer-a"})
                lookup = service.executors.get("points.get")(
                    {"definition_id": "credits"}, context, threading.Event(),
                )
                self.assertTrue(lookup.has_result)
                self.assertEqual(lookup.result, {
                    "definitionId": "credits", "platform": "twitch", "balance": 42,
                })

                service.points_store.award_with_multipliers = lambda *args, **kwargs: 52
                award_context = ExecutionContext(
                    arguments={"provider": "twitch", "platform": "twitch", "account_id": "broadcaster-1", "actor_id": "viewer-a"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                awarded = service.executors.get("points.award")(
                    {"definition_id": "credits", "amount": 10},
                    award_context, threading.Event(),
                )
                self.assertTrue(awarded.has_result)
                self.assertEqual(awarded.result, {
                    "definitionId": "credits", "operation": "award",
                    "balance": 52, "success": True,
                })
            finally:
                service.shutdown()

    def test_local_signal_send_rejects_non_text_payload_keys_before_enqueue(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                sender = ExecutionContext(
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("signal.send")(
                    {"name": "  workflow.ready  ", "arguments": {7: "value"}},
                    sender, threading.Event(),
                )
                self.assertEqual(
                    outcome.error, "Local signal payload keys must be text.",
                )
                self.assertEqual(service.local_signal_broker.snapshot()["queued"], 0)

                delivered = service.executors.get("signal.send")(
                    {"name": "  workflow.ready  ", "arguments": {"ready": True}},
                    sender, threading.Event(),
                )
                self.assertTrue(delivered.has_result)
                self.assertEqual(delivered.result["name"], "workflow.ready")
                self.assertEqual(delivered.result["payloadKeys"], ["ready"])
            finally:
                service.shutdown()


    def test_custom_event_validates_runtime_config_and_dispatches_normalized_name(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                dispatched = []
                service.dispatch_event = lambda event, safety_check=None: dispatched.append(event)
                context = ExecutionContext(
                    metadata={"_native_action_safety_check": lambda: True},
                )
                execute = service.executors.get("event.custom")
                for config in (
                    None,
                    {"event_name": "ready", "use_args": "yes"},
                    {"event_name": "ready", "unexpected": True},
                    {"event_name": "bad\nevent"},
                ):
                    with self.subTest(config=config):
                        outcome = execute(config, context, threading.Event())
                        self.assertEqual(
                            outcome.error, "Custom event configuration is invalid.",
                        )
                self.assertEqual(dispatched, [])

                outcome = execute(
                    {"event_name": "  workflow.ready  "},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result["name"], "workflow.ready")
                self.assertEqual(len(dispatched), 1)
                self.assertEqual(dispatched[0].event_type, "custom.event")
                self.assertEqual(dispatched[0].data["event_name"], "workflow.ready")
            finally:
                service.shutdown()


    def test_local_signal_executors_reject_malformed_configuration_before_side_effects(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                metadata = {"_native_action_safety_check": lambda: True}
                sender = ExecutionContext(metadata=metadata)
                send = service.executors.get("signal.send")
                for config in (
                    None,
                    {"name": "ready", "queue_signal": "yes"},
                    {"name": "ready", "arguments": []},
                    {"name": "ready", "unknown": True},
                ):
                    with self.subTest(send_config=config):
                        outcome = send(config, sender, threading.Event())
                        self.assertEqual(
                            outcome.error, "Local signal configuration is invalid.",
                        )
                self.assertEqual(service.local_signal_broker.snapshot()["queued"], 0)

                receiver = ExecutionContext(metadata=metadata)
                wait = service.executors.get("signal.wait")
                for config in (
                    None,
                    {"name": "ready", "timeout_ms": True},
                    {"name": "ready", "timeout_ms": 0},
                    {"name": "ready", "timeout_ms": 30_001},
                    {"name": "ready", "timeout_ms": 100, "overwrite_variables": "false"},
                    {"name": "ready", "timeout_ms": 100, "unknown": True},
                ):
                    with self.subTest(wait_config=config):
                        outcome = wait(config, receiver, threading.Event())
                        self.assertEqual(
                            outcome.error, "Local signal wait configuration is invalid.",
                        )
                self.assertFalse(receiver.variables.lookup("signalTimeout").found)
            finally:
                service.shutdown()

    def test_local_signal_send_and_wait_publish_composable_results(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                metadata = {"_native_action_safety_check": lambda: True}
                sender = ExecutionContext(metadata=metadata)
                sent = service.executors.get("signal.send")(
                    {"name": "workflow.ready", "arguments": {"count": 3}},
                    sender, threading.Event(),
                )
                self.assertIsInstance(sent, __import__("action_execution").StepExecutionOutcome)
                self.assertTrue(sent.has_result)
                self.assertEqual(sent.result["name"], "workflow.ready")
                self.assertTrue(sent.result["delivered"])

                receiver = ExecutionContext(metadata=metadata)
                received = service.executors.get("signal.wait")(
                    {"name": "workflow.ready", "timeout_ms": 100},
                    receiver, threading.Event(),
                )
                self.assertTrue(received.has_result)
                self.assertEqual(received.result, {
                    "name": "workflow.ready", "received": True, "payload": {"count": 3},
                })
                self.assertEqual(receiver.lookup("count").value, 3)
            finally:
                service.shutdown()

    def test_local_signal_wait_assigns_payload_variables_atomically(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                service.local_signal_broker.wait = lambda *args: {
                    "firstValue": 10,
                    "x" * 65: 20,
                }
                receiver = ExecutionContext(
                    metadata={"_native_action_safety_check": lambda: True},
                )
                received = service.executors.get("signal.wait")(
                    {"name": "workflow.ready", "timeout_ms": 100},
                    receiver, threading.Event(),
                )
                self.assertEqual(
                    received.error,
                    "Local signal arguments could not be assigned to execution variables.",
                )
                self.assertFalse(receiver.variables.lookup("firstValue").found)
                self.assertFalse(receiver.variables.lookup("signalTimeout").found)
                self.assertFalse(receiver.variables.lookup("hasResult").found)
            finally:
                service.shutdown()

    def test_local_signal_wait_preserves_existing_variables_when_overwrite_disabled(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                service.local_signal_broker.wait = lambda *args: {
                    "count": 99, "newCount": 4,
                }
                receiver = ExecutionContext(
                    variables={"count": 3},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                received = service.executors.get("signal.wait")(
                    {"name": "workflow.ready", "timeout_ms": 100,
                     "overwrite_variables": False},
                    receiver, threading.Event(),
                )
                self.assertTrue(received.has_result)
                self.assertEqual(receiver.lookup("count").value, 3)
                self.assertEqual(receiver.lookup("newCount").value, 4)
                self.assertFalse(receiver.lookup("signalTimeout").value)
            finally:
                service.shutdown()

    def test_default_service_executes_core_scope_actions_from_saved_definition(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = ActionDefinitionStore(root / "actions.json")
            item = definition()
            item["subactions"] = [
                {"id": "set", "type": "core.variables.set", "enabled": True,
                 "name": "Set counter", "config": {"name": "counter", "value": 4}},
                {"id": "increment", "type": "core.variables.increment", "enabled": True,
                 "name": "Increment counter", "config": {"name": "counter", "amount": 3}},
            ]
            store.save(item, 0)
            service = NativeActionService(
                store, ActionExecutionHistoryStore(root / "history.json"),
            )
            try:
                job_id = service.submit("native-test", safety_check=lambda: True)
                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next((entry for entry in service.snapshot(include_completed=True)["jobs"]
                                if entry["id"] == job_id), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertIsNotNone(job)
                self.assertEqual(job["status"], "completed")
                records = service.history.snapshot()["records"]
                execution = next(record for record in records
                                 if record["action_id"] == "native-test")
                self.assertEqual(
                    [record["step_id"] for record in execution["steps"]],
                    ["set", "increment"],
                )
            finally:
                service.shutdown()

    def test_default_service_registers_reviewed_core_scope_actions(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                expected = {
                    "core.arguments.set-argument",
                    "core.arguments.delete-argument",
                    "core.variables.set",
                    "core.variables.increment",
                    "core.variables.delete",
                }
                self.assertTrue(expected.issubset(set(service.executors.supported_types())))
                context = ExecutionContext(arguments={"viewer": "alice"})
                outcome = service.executors.get("core.variables.set")(
                    {"name": "greeting", "value": "hello"}, context, threading.Event(),
                )
                self.assertIsNone(outcome)
                self.assertEqual(context.lookup("greeting").value, "hello")
            finally:
                service.shutdown()

    def test_sub_counter_increment_updates_count_and_rollover_variables(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "channel-123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("sub_counter.increment")(
                    {"amount": 3, "rollover_at": 5}, context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(service.sub_counter_store.get("channel-123"),
                                 {"count": 3, "rollover": 0, "rollover_count": 0})
                self.assertEqual(context.variables.lookup("subCounter.count").value, 3)
                outcome = service.executors.get("sub_counter.increment")(
                    {"amount": 4, "rollover_at": 5}, context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(service.sub_counter_store.get("channel-123"),
                                 {"count": 2, "rollover": 2, "rollover_count": 1})
                self.assertEqual(context.variables.lookup("subCounter.rolloverCount").value, 1)
            finally:
                service.shutdown()

    def test_sub_counter_increment_fails_closed_without_safety_or_channel(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                executor = service.executors.get("sub_counter.increment")
                denied = ExecutionContext(
                    arguments={"broadcaster_id": "channel-123"},
                    metadata={"_native_action_safety_check": lambda: False},
                )
                self.assertIsNotNone(executor({"amount": 1}, denied, threading.Event()))
                self.assertEqual(service.sub_counter_store.get("channel-123")["count"], 0)
                missing = ExecutionContext(metadata={"_native_action_safety_check": lambda: True})
                self.assertIsNotNone(executor({"amount": 1}, missing, threading.Event()))
                self.assertEqual(service.sub_counter_store.get("channel-123")["count"], 0)
            finally:
                service.shutdown()
    def test_provider_delivery_is_not_replayed_after_service_restart(self):
        from provider_contracts import NormalizedEvent
        from action_invocation_journal import ActionInvocationJournal
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = ActionDefinitionStore(root / "actions.json")
            history_path = root / "history.json"
            journal_path = root / "invocations.json"
            item = definition()
            item["triggers"] = [{"id": "follow", "type": "channel.follow",
                                 "enabled": True, "config": {}}]
            store.save(item, 0)
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.follow",
                account_id="52669597", channel_id="52669597", actor_id="1171297606",
                occurred_at="2026-12-29T12:00:00Z", delivery_id="restart-safe-delivery", data={
                    "broadcaster_user_id": "52669597",
                    "broadcaster_user_login": "devills_hill",
                    "broadcaster_user_name": "Devills_Hill",
                    "user_id": "1171297606",
                    "user_login": "saint_prototype_nr5",
                    "user_name": "Saint_Prototype_NR5",
                    "followed_at": "2026-12-28T12:00:00Z",
                },
            )
            first = NativeActionService(
                store, ActionExecutionHistoryStore(history_path),
                invocation_journal=ActionInvocationJournal(journal_path),
            )
            try:
                self.assertEqual(len(first.dispatch_event(
                    event, safety_check=lambda: True,
                )), 1)
            finally:
                first.shutdown()

            restarted = NativeActionService(
                store, ActionExecutionHistoryStore(history_path),
                invocation_journal=ActionInvocationJournal(journal_path),
            )
            try:
                with self.assertRaises(QueueSchedulerError):
                    restarted.dispatch_event(event, safety_check=lambda: True)
                self.assertEqual(restarted.scheduler._jobs, {})
            finally:
                restarted.shutdown()

    def test_provider_delivery_identity_is_passed_to_durable_queue_admission(self):
        from provider_contracts import NormalizedEvent
        import hashlib
        import json
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            item = definition()
            item["triggers"] = [{"id": "follow", "type": "channel.follow",
                                 "enabled": True, "config": {}}]
            store.save(item, 0)
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.follow",
                account_id="52669597", channel_id="52669597", actor_id="1171297606",
                occurred_at="2026-12-29T12:00:00Z", delivery_id="durable-delivery-id", data={
                    "broadcaster_user_id": "52669597",
                    "broadcaster_user_login": "devills_hill",
                    "broadcaster_user_name": "Devills_Hill",
                    "user_id": "1171297606",
                    "user_login": "saint_prototype_nr5",
                    "user_name": "Saint_Prototype_NR5",
                    "followed_at": "2026-12-28T12:00:00Z",
                },
            )
            expected = hashlib.sha256(json.dumps(
                [event.deduplication_key, item["id"]], ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")).hexdigest()
            try:
                self.assertEqual(len(service.dispatch_event(
                    event, safety_check=lambda: True,
                )), 1)
                self.assertEqual(service.scheduler._idempotency_keys.get(expected),
                                 next(iter(service.scheduler._jobs)))
                self.assertEqual(len(service.scheduler._idempotency_keys), 1)
            finally:
                service.shutdown()

    def test_subscription_lifecycle_replay_is_deduplicated_across_event_type_aliases(self):
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            item = definition()
            item["triggers"] = [{
                "id": "subscription", "type": "channel.subscription",
                "enabled": True, "config": {},
            }]
            store.save(item, 0)
            first = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.subscription.gift",
                account_id="52669597", channel_id="52669597",
                actor_id="1171297606", occurred_at="2026-12-28T12:00:00Z",
                delivery_id="subscription-delivery-shared", data={
                    "broadcaster_user_id": "52669597",
                    "broadcaster_user_login": "devills_hill",
                    "broadcaster_user_name": "Devills_Hill",
                    "gifter_user_id": "1171297606",
                    "gifter_user_login": "saint_prototype_nr5",
                    "gifter_user_name": "Saint_Prototype_NR5",
                    "total": 1,
                    "cumulative_total": 1,
                    "tier": "1000",
                    "is_anonymous": False,
                    "is_gift": True,
                    "gifter_user_id": "1171297606",
                    "gifter_user_login": "saint_prototype_nr5",
                    "gifter_user_name": "Saint_Prototype_NR5",
                    "is_gift": True,
                },
            )
            replay_alias = NormalizedEvent(
                provider="twitch", platform="twitch",
                event_type="channel.subscription.message",
                account_id="52669597", channel_id="52669597",
                actor_id="1171297606", occurred_at="2026-12-28T12:00:01Z",
                delivery_id="subscription-delivery-shared", data={
                    "broadcaster_user_id": "52669597",
                    "broadcaster_user_login": "devills_hill",
                    "broadcaster_user_name": "Devills_Hill",
                    "user_id": "1171297606",
                    "user_login": "saint_prototype_nr5",
                    "user_name": "Saint_Prototype_NR5",
                    "tier": "1000",
                    "is_gift": False,
                    "is_anonymous": False,
                    "cumulative_months": 2,
                    "streak_months": 2,
                    "duration_months": 2,
                    "message": {"text": "Thanks for the support!", "emotes": []},
                },
            )
            try:
                self.assertEqual(len(service.dispatch_event(
                    first, safety_check=lambda: True,
                )), 1)
                self.assertEqual(service.dispatch_event(
                    replay_alias, safety_check=lambda: True,
                ), [])
                jobs = [
                    job for job in service.snapshot(include_completed=True)["jobs"]
                    if job["action_id"] == item["id"]
                ]
                self.assertEqual(len(jobs), 1)
            finally:
                service.shutdown()

    def test_claim_finalization_failure_keeps_admitted_delivery_deduplicated(self):
        from unittest.mock import patch
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            item = definition()
            item["triggers"] = [{"id": "follow", "type": "channel.follow",
                                 "enabled": True, "config": {}}]
            store.save(item, 0)
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.follow",
                account_id="52669597", channel_id="52669597", actor_id="1171297606",
                occurred_at="2026-12-29T12:00:00Z", delivery_id="claim-finalize-failure", data={
                    "broadcaster_user_id": "52669597",
                    "broadcaster_user_login": "devills_hill",
                    "broadcaster_user_name": "Devills_Hill",
                    "user_id": "1171297606",
                    "user_login": "saint_prototype_nr5",
                    "user_name": "Saint_Prototype_NR5",
                    "followed_at": "2026-12-28T12:00:00Z",
                },
            )
            try:
                from action_execution import ExecutionContext
                # Isolate dispatch's post-admission claim-finalization boundary;
                # trigger matching itself is covered by router contract tests.
                original_commit = service.trigger_router.commit_claim
                commit_calls = [0]

                def fail_first_commit(*args):
                    commit_calls[0] += 1
                    if commit_calls[0] == 1:
                        raise RuntimeError("finalization failed")
                    return original_commit(*args)

                with patch.object(service.trigger_router, "route",
                                  return_value=[(item["id"], ExecutionContext())]):
                    with patch.object(service.trigger_router, "commit_claim",
                                      side_effect=fail_first_commit):
                        with self.assertRaises(RuntimeError):
                            service.dispatch_event(event, safety_check=lambda: True)
                        jobs = service.snapshot(include_completed=True)["jobs"]
                        self.assertEqual(len([job for job in jobs if job["action_id"] == item["id"]]), 1)
                        # Even with a repeated match, the scheduler's durable
                        # idempotency key must return the admitted invocation.
                        service.dispatch_event(event, safety_check=lambda: True)
                        self.assertEqual(len([job for job in service.snapshot(include_completed=True)["jobs"]
                                              if job["action_id"] == item["id"]]), 1)
            finally:
                service.shutdown()

    def test_duplicate_action_ids_in_snapshot_are_not_routed_or_claimed(self):
        from unittest.mock import patch
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            first = definition()
            first["triggers"] = [{"id": "follow-a", "type": "channel.follow",
                                  "enabled": True, "config": {}}]
            second = definition()
            second["triggers"] = [{"id": "follow-b", "type": "channel.follow",
                                   "enabled": True, "config": {}}]
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.follow",
                channel_id="channel", account_id="channel", actor_id="viewer", occurred_at=None,
                delivery_id="ambiguous-action-id", data={},
            )
            try:
                with patch.object(store, "snapshot", return_value={"actions": [first, second]}):
                    self.assertEqual(service.dispatch_event(event, safety_check=lambda: True), [])
                self.assertEqual(service.trigger_router._seen, {})
                self.assertEqual(service.snapshot(include_completed=True)["jobs"], [])
            finally:
                service.shutdown()

    def test_inflight_delivery_claims_are_not_evicted_by_unrelated_traffic(self):
        from provider_contracts import NormalizedEvent
        from action_trigger_router import NativeActionTriggerRouter
        router = NativeActionTriggerRouter(max_seen_deliveries=1)
        def event(delivery_id):
            return NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.follow",
                account_id="52669597", channel_id="52669597", actor_id="1171297606",
                occurred_at="2026-12-29T12:00:00Z", delivery_id=delivery_id, data={
                    "broadcaster_user_id": "52669597",
                    "broadcaster_user_login": "devills_hill",
                    "broadcaster_user_name": "Devills_Hill",
                    "user_id": "1171297606",
                    "user_login": "saint_prototype_nr5",
                    "user_name": "Saint_Prototype_NR5",
                    "followed_at": "2026-12-28T12:00:00Z",
                },
            )
        definition = [{
            "id": "follow-action", "enabled": True,
            "options": {"enabled": True},
            "triggers": [{"type": "channel.follow", "enabled": True, "config": {}}],
        }]
        first = event("delivery-one")
        self.assertEqual(len(router.route(first, definition)), 1)
        # A second distinct delivery cannot evict the first while its admission
        # is pending; it fails closed without partially claiming its own key.
        with self.assertRaises(RuntimeError):
            router.route(event("delivery-two"), definition)
        self.assertEqual(router.route(first, definition), [])
        router.commit_claim(first, "follow-action")
        second = event("delivery-two")
        self.assertEqual(len(router.route(second, definition)), 1)
        router.release_claim(second, "follow-action")
        self.assertEqual(len(router.route(second, definition)), 1)

    def test_runtime_safety_blocks_native_configuration_and_queue_mutations(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            definitions = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(
                definitions, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            mutations = []
            definitions.set_action_state = lambda *args: mutations.append(("action", args))
            service.scheduler.pause = lambda *args, **kwargs: mutations.append(("queue", args))
            try:
                context = ExecutionContext(metadata={"_native_action_safety_check": lambda: False})
                cancellation = threading.Event()
                action_result = service.executors.get("action.set_state")(
                    {"action_id": "native-test", "state": "disabled"}, context, cancellation,
                )
                queue_result = service.executors.get("queue.pause")(
                    {"queue_id": "default"}, context, cancellation,
                )
                self.assertIsNotNone(action_result)
                self.assertIsNotNone(queue_result)
                self.assertEqual(mutations, [])
            finally:
                service.shutdown()

    def test_points_award_rechecks_safety_immediately_before_ledger_mutation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            calls = []
            checks = {"count": 0}
            def safety_check():
                checks["count"] += 1
                return checks["count"] == 1
            service.points_store.award = lambda *args, **kwargs: calls.append(args)
            try:
                context = ExecutionContext(
                    arguments={"platform": "twitch", "actor_id": "viewer-a"},
                    metadata={"_native_action_safety_check": safety_check},
                )
                outcome = service.executors.get("points.award")(
                    {"definition_id": "credits", "amount": 10},
                    context, threading.Event(),
                )
                self.assertIsNotNone(outcome)
                self.assertEqual(checks["count"], 2)
                self.assertEqual(calls, [])
                self.assertIs(context.variables.lookup("success").value, False)
            finally:
                service.shutdown()

    def test_points_transfer_rechecks_safety_immediately_before_ledger_mutation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            calls = []
            checks = {"count": 0}
            def safety_check():
                checks["count"] += 1
                return checks["count"] == 1
            service.points_store.transfer = lambda *args, **kwargs: calls.append(args)
            try:
                context = ExecutionContext(metadata={"_native_action_safety_check": safety_check})
                outcome = service.executors.get("points.transfer")({
                    "definition_id": "credits",
                    "source_platform": "twitch",
                    "target_platform": "twitch",
                    "source_user_id": "viewer-a",
                    "target_user_id": "viewer-b",
                    "amount": 10,
                }, context, threading.Event())
                self.assertIsNotNone(outcome)
                self.assertEqual(checks["count"], 2)
                self.assertEqual(calls, [])
                self.assertIs(context.variables.lookup("success").value, False)
            finally:
                service.shutdown()

    def test_file_read_line_parses_percent_variables(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "action-files"
            root.mkdir()
            (root / "greeting.txt").write_text("Hello %viewer%", encoding="utf-8")
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                file_root=root,
            )
            try:
                context = ExecutionContext(arguments={"viewer": "Ada"})
                outcome = service.executors.get("file.read_line")(
                    {"path": "greeting.txt", "line_number": 1,
                     "variable_name": "greeting", "parse_variables": True},
                    context, threading.Event(),
                )
                self.assertIsNotNone(outcome)
                self.assertTrue(outcome.has_result)
                self.assertEqual(context.variables.lookup("greeting").value, "Hello Ada")
            finally:
                service.shutdown()

    def test_file_read_lines_parses_percent_variables_before_type_normalization(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "action-files"
            root.mkdir()
            (root / "values.txt").write_text("%viewer%\n42", encoding="utf-8")
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                file_root=root,
            )
            try:
                context = ExecutionContext(arguments={"viewer": "Ada"})
                outcome = service.executors.get("file.read_lines")(
                    {"path": "values.txt", "variable_name": "values",
                     "parse_variables": True, "auto_type": True},
                    context, threading.Event(),
                )
                self.assertIsNotNone(outcome)
                self.assertTrue(outcome.has_result)
                self.assertEqual(context.variables.lookup("values").value, ["Ada", 42])
                self.assertEqual(context.variables.lookup("values0").value, "Ada")
                self.assertEqual(context.variables.lookup("values1").value, 42)
            finally:
                service.shutdown()

    def test_file_write_obeys_emergency_stop_before_creating_target(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "action-files"
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                file_root=root,
            )
            try:
                context = ExecutionContext(metadata={"_native_action_safety_check": lambda: False})
                outcome = service.executors.get("file.write")(
                    {"path": "nested/result.txt", "content": "must not persist"},
                    context, threading.Event(),
                )
                self.assertIsNotNone(outcome)
                self.assertFalse((root / "nested" / "result.txt").exists())
                self.assertFalse(root.exists())
            finally:
                service.shutdown()

    def test_file_write_does_not_create_directories_if_safety_changes_before_lock(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "action-files"
            root.mkdir()
            checks = {"count": 0}
            def safety_check():
                checks["count"] += 1
                return checks["count"] < 2
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                file_root=root,
            )
            try:
                context = ExecutionContext(metadata={"_native_action_safety_check": safety_check})
                outcome = service.executors.get("file.write")(
                    {"path": "nested/result.txt", "content": "must not persist"},
                    context, threading.Event(),
                )
                self.assertIsNotNone(outcome)
                self.assertEqual(checks["count"], 2)
                self.assertFalse((root / "nested").exists())
            finally:
                service.shutdown()

    def test_file_write_rechecks_safety_before_atomic_publication(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "action-files"
            root.mkdir()
            target = root / "result.txt"
            target.write_text("original", encoding="utf-8")
            checks = {"count": 0}
            def safety_check():
                checks["count"] += 1
                return checks["count"] < 4
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                file_root=root,
            )
            try:
                context = ExecutionContext(metadata={"_native_action_safety_check": safety_check})
                outcome = service.executors.get("file.write")(
                    {"path": "result.txt", "content": "replacement"},
                    context, threading.Event(),
                )
                self.assertIsNotNone(outcome)
                self.assertEqual(target.read_text(encoding="utf-8"), "original")
                self.assertEqual(list(root.glob(".native-action-*.tmp")), [])
            finally:
                service.shutdown()

    def test_expired_root_budget_blocks_all_native_provider_side_effects(self):
        from action_execution import ExecutionBudget, ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            calls = []
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=lambda message, safety: (
                    calls.append(("chat", safety())), DeliveryResult("twitch", "twitch", "sent")
                )[1],
                moderation_timeout=lambda user, duration, reason, safety: (
                    calls.append(("timeout", safety())), DeliveryResult("twitch", "twitch", "sent")
                )[1],
                moderation_action=lambda operation, user, reason, safety: (
                    calls.append((operation, safety())), DeliveryResult("twitch", "twitch", "sent")
                )[1],
            )
            try:
                context = ExecutionContext(
                    arguments={
                        "actor_id": "viewer-1",
                        "event_type": "channel.chat.message",
                        "matched_trigger_types": ["chat.command"],
                    },
                    metadata={
                        "_native_action_safety_check": lambda: True,
                        "_native_action_execution_budget": ExecutionBudget(
                            deadline=time.monotonic() - 1, max_steps=10, max_depth=4,
                        ),
                    },
                )
                cancellation = threading.Event()
                outcomes = [
                    service.executors.get("chat.send")(
                        {"message": "Hello"}, context, cancellation,
                    ),
                    service.executors.get("moderation.timeout")(
                        {"duration_seconds": 30, "reason": "Test"}, context, cancellation,
                    ),
                    service.executors.get("moderation.ban")(
                        {"reason": "Test"}, context, cancellation,
                    ),
                    service.executors.get("moderation.unban")(
                        {}, context, cancellation,
                    ),
                ]
                self.assertTrue(all(outcome is not None for outcome in outcomes))
                self.assertEqual(calls, [])
            finally:
                service.shutdown()

    def test_fatal_moderation_transport_returns_unknown_without_retry(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            calls = []
            def fatal_timeout(user, duration, reason, safety):
                calls.append("timeout")
                raise SystemExit("sensitive provider detail")
            def fatal_action(operation, user, reason, safety):
                calls.append(operation)
                raise SystemExit("sensitive provider detail")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                moderation_timeout=fatal_timeout, moderation_action=fatal_action,
            )
            try:
                context = ExecutionContext(
                    arguments={"actor_id": "verified-actor", "event_type": "channel.chat.message",
                               "matched_trigger_types": ["chat.command"]},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                cancellation = threading.Event()
                outcomes = [
                    service.executors.get("moderation.timeout")(
                        {"duration_seconds": 30, "reason": "test"}, context, cancellation,
                    ),
                    service.executors.get("moderation.ban")(
                        {"reason": "test"}, context, cancellation,
                    ),
                    service.executors.get("moderation.unban")(
                        {}, context, cancellation,
                    ),
                ]
                self.assertEqual(calls, ["timeout", "ban", "unban"])
                for outcome in outcomes:
                    self.assertIsNotNone(outcome)
                    self.assertIn("outcome is unknown", outcome.error)
                    self.assertIn("do not retry automatically", outcome.error)
                    self.assertNotIn("sensitive provider detail", outcome.error)
            finally:
                service.shutdown()

    def test_file_and_folder_existence_actions_are_sandboxed_and_set_boolean_variables(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "action-files"
            root.mkdir()
            (root / "present.txt").write_text("private contents", encoding="utf-8")
            (root / "assets").mkdir()
            outside = Path(directory) / "outside.txt"
            outside.write_text("outside", encoding="utf-8")
            try:
                (root / "outside-link.txt").symlink_to(outside)
            except (OSError, NotImplementedError):
                pass

            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                file_root=root,
            )
            try:
                context = ExecutionContext()
                cancellation = threading.Event()
                exists = service.executors.get("file.exists")(
                    {"path": "present.txt"}, context, cancellation,
                )
                self.assertTrue(exists.has_result)
                self.assertTrue(exists.result["exists"])
                self.assertIs(context.variables.lookup("fileExists").value, True)
                folder = service.executors.get("folder.exists")(
                    {"path": "assets"}, context, cancellation,
                )
                self.assertTrue(folder.has_result)
                self.assertTrue(folder.result["exists"])
                self.assertIs(context.variables.lookup("folderExists").value, True)
                missing = service.executors.get("file.exists")(
                    {"path": "missing.txt", "variable_name": "missingFile"}, context, cancellation,
                )
                self.assertTrue(missing.has_result)
                self.assertFalse(missing.result["exists"])
                self.assertIs(context.variables.lookup("missingFile").value, False)

                traversal = service.executors.get("file.exists")(
                    {"path": "../outside.txt", "variable_name": "escape"}, context, cancellation,
                )
                self.assertIsNotNone(traversal)
                self.assertFalse(context.variables.lookup("escape").found)

                if (root / "outside-link.txt").is_symlink():
                    symlink = service.executors.get("file.exists")(
                        {"path": "outside-link.txt", "variable_name": "linked"}, context, cancellation,
                    )
                    self.assertIsNotNone(symlink)
                    self.assertFalse(context.variables.lookup("linked").found)
            finally:
                service.shutdown()

    def test_native_log_write_interpolates_to_bounded_application_logger(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "log", "type": "log.write", "enabled": True,
                "name": "Log", "config": {"message": "Viewer ${viewer}", "level": "warning"},
            }]
            store.save(item, 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            try:
                with self.assertLogs("native_actions", level="WARNING") as captured:
                    job_id = service.submit(
                        "native-test", safety_check=lambda: True,
                        context=ExecutionContext(arguments={"viewer": "Ada"}),
                    )
                    deadline = time.monotonic() + 2
                    job = None
                    while time.monotonic() < deadline:
                        job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
                        if job and job["status"] in {"completed", "failed", "cancelled"}:
                            break
                        time.sleep(0.01)
                self.assertEqual(job["status"], "completed")
                self.assertEqual(captured.output[-1].split(":", 2)[-1].strip(), "Viewer Ada")
            finally:
                service.shutdown()

    def test_native_chat_reply_uses_verified_trigger_message_id(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "reply", "type": "chat.reply", "enabled": True,
                "name": "Reply", "config": {"message": "Thanks ${viewer}!"},
            }]
            store.save(item, 0)
            sent = []
            def sender(message, safety_check):
                self.assertTrue(safety_check())
                sent.append(message)
                return DeliveryResult("twitch", message.platform, "sent", delivery_id="reply-1")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=sender,
            )
            try:
                job_id = service.submit(
                    "native-test", safety_check=lambda: True,
                    context=ExecutionContext(arguments={
                        "viewer": "Ada", "provider": "twitch", "platform": "twitch",
                        "event_type": "channel.chat.message", "channel_id": "123",
                        "event": {"broadcaster_user_id": "123", "message_id": "original-chat-42"},
                    }),
                )
                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertEqual(job["status"], "completed")
                self.assertEqual(len(sent), 1)
                self.assertEqual(sent[0].message, "Thanks Ada!")
                self.assertEqual(sent[0].reply_parent_message_id, "original-chat-42")
                self.assertEqual(sent[0].reply_channel_id, "123")
            finally:
                service.shutdown()

    def test_native_chat_reply_fails_closed_without_verified_message_id(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "reply", "type": "chat.reply", "enabled": True,
                "name": "Reply", "config": {"message": "No fabricated target"},
            }]
            store.save(item, 0)
            sent = []
            def sender(message, safety_check):
                sent.append(message)
                return DeliveryResult("twitch", message.platform, "sent")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=sender,
            )
            try:
                job_id = service.submit(
                    "native-test", safety_check=lambda: True,
                    context=ExecutionContext(arguments={"event": {"message": "hello"}}),
                )
                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertEqual(job["status"], "failed")
                self.assertEqual(sent, [])
            finally:
                service.shutdown()

    def test_native_chat_send_interpolates_and_uses_injected_provider(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "send", "type": "chat.send", "enabled": True,
                "name": "Send greeting", "config": {
                    "message": "Hello ${viewer}!", "platform": "twitch",
                },
            }]
            store.save(item, 0)
            sent = []
            def sender(message, safety_check):
                self.assertTrue(safety_check())
                sent.append(message)
                return DeliveryResult("twitch", message.platform, "sent", delivery_id="message-1")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=sender,
            )
            try:
                job_id = service.submit(
                    "native-test", safety_check=lambda: True,
                    context=ExecutionContext(arguments={"viewer": "Ada"}),
                )
                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertEqual(job["status"], "completed")
                self.assertEqual(len(sent), 1)
                self.assertEqual(sent[0].message, "Hello Ada!")
                self.assertEqual(sent[0].platform, "twitch")
            finally:
                service.shutdown()

    def test_chat_and_moderation_executors_return_confirmed_delivery_results(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            sent = DeliveryResult("twitch", "twitch", "sent", "message-123")
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=lambda message, safety: sent,
                moderation_timeout=lambda user, duration, reason, safety: (
                    self.assertEqual((user, duration, reason), ("viewer-42", 60, "test")) or sent
                ),
                moderation_action=lambda operation, user, reason, safety: sent,
            )
            try:
                context = ExecutionContext(
                    arguments={"actor_id": "viewer-42", "event_type": "channel.chat.message",
                               "matched_trigger_types": ["chat.command"]},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                chat = service.executors.get("chat.send")(
                    {"message": "Hello"}, context, threading.Event(),
                )
                self.assertTrue(chat.has_result)
                self.assertEqual(chat.result["deliveryId"], "message-123")
                timeout = service.executors.get("moderation.timeout")(
                    {"duration_seconds": 60, "reason": "test"}, context, threading.Event(),
                )
                self.assertTrue(timeout.has_result)
                self.assertEqual(timeout.result["operation"], "timeout")
                ban = service.executors.get("moderation.ban")(
                    {"reason": "rule", "operator_confirmed": True}, context, threading.Event(),
                )
                self.assertTrue(ban.has_result)
                self.assertEqual(ban.result["operation"], "ban")
                unban = service.executors.get("moderation.unban")(
                    {}, context, threading.Event(),
                )
                self.assertTrue(unban.has_result)
                self.assertEqual(unban.result["operation"], "unban")
            finally:
                service.shutdown()

    def test_native_chat_send_rejects_oversized_interpolated_twitch_message(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "send", "type": "chat.send", "enabled": True,
                "name": "Bounded send", "config": {"message": "${payload}", "platform": "twitch"},
            }]
            store.save(item, 0)
            calls = []
            def sender(message, safety_check):
                calls.append(message)
                return DeliveryResult("twitch", message.platform, "sent")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=sender,
            )
            try:
                job_id = service.submit(
                    "native-test", safety_check=lambda: True,
                    context=ExecutionContext(arguments={"payload": "x" * 501}),
                )
                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertEqual(job["status"], "failed")
                self.assertEqual(calls, [])
            finally:
                service.shutdown()

    def test_native_chat_send_fails_closed_when_delivery_is_unknown(self):
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "send", "type": "chat.send", "enabled": True,
                "name": "Send once", "config": {"message": "Do not duplicate"},
            }]
            store.save(item, 0)
            calls = []
            def sender(message, safety_check):
                calls.append(message)
                return DeliveryResult("twitch", message.platform, "unknown", detail="acknowledgement unavailable")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=sender,
            )
            try:
                job_id = service.submit("native-test", safety_check=lambda: True)
                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertEqual(job["status"], "failed")
                self.assertEqual(len(calls), 1)
            finally:
                service.shutdown()

    def test_chat_send_preserves_process_control_exceptions(self):
        from action_execution import ExecutionContext
        for fatal in (KeyboardInterrupt, SystemExit):
            with self.subTest(exception=fatal.__name__), tempfile.TemporaryDirectory() as directory:
                def sender(message, safety, exception=fatal):
                    raise exception("stop requested")
                service = NativeActionService(
                    ActionDefinitionStore(Path(directory) / "actions.json"),
                    ActionExecutionHistoryStore(Path(directory) / "history.json"),
                    chat_sender=sender,
                )
                try:
                    context = ExecutionContext(
                        metadata={"_native_action_safety_check": lambda: True},
                    )
                    with self.assertRaises(fatal):
                        service.executors.get("chat.send")(
                            {"message": "hello", "platform": "twitch"},
                            context, threading.Event(),
                        )
                finally:
                    service.shutdown()

    def test_chat_send_rejects_mismatched_delivery_identity(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=lambda message, safety: DeliveryResult(
                    "youtube", "youtube", "sent", delivery_id="foreign-delivery",
                ),
            )
            try:
                context = ExecutionContext(
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("chat.send")(
                    {"message": "hello", "platform": "twitch"},
                    context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertIn("mismatched", outcome.error)
            finally:
                service.shutdown()

    def test_chat_send_preserves_runtime_policy_failure_diagnostics(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=lambda message, safety: DeliveryResult(
                    "runtime", "twitch", "permanent_failure",
                    detail="Current chat-output permissions block public delivery.",
                ),
            )
            try:
                context = ExecutionContext(
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("chat.send")(
                    {"message": "hello", "platform": "twitch"},
                    context, threading.Event(),
                )
                self.assertIn("permissions block public delivery", outcome.error)
            finally:
                service.shutdown()

    def test_chat_send_rejects_success_from_mismatched_provider_identity(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=lambda message, safety: DeliveryResult(
                    "runtime", "twitch", "sent", delivery_id="unverified",
                ),
            )
            try:
                context = ExecutionContext(
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("chat.send")(
                    {"message": "hello", "platform": "twitch"},
                    context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertIn("mismatched", outcome.error)
            finally:
                service.shutdown()

    def test_chat_send_includes_bounded_provider_delivery_diagnostics(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=lambda message, safety: DeliveryResult(
                    "twitch", "twitch", "retryable_failure",
                    detail="Twitch chat is rate limited.", retry_after_seconds=12,
                ),
            )
            try:
                context = ExecutionContext(
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("chat.send")(
                    {"message": "hello", "platform": "twitch"},
                    context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertIn("Twitch chat is rate limited.", outcome.error)
                self.assertIn("Retry after 12 seconds.", outcome.error)
            finally:
                service.shutdown()

    def test_native_chat_send_requires_a_live_safety_check_at_transport(self):
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "send", "type": "chat.send", "enabled": True,
                "name": "Guarded send", "config": {"message": "Blocked"},
            }]
            store.save(item, 0)
            calls = []
            def sender(message, safety_check):
                allowed = safety_check()
                calls.append((message, allowed))
                return DeliveryResult(
                    "twitch", message.platform,
                    "sent" if allowed else "permanent_failure",
                )
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=sender,
            )
            try:
                checks = {"count": 0}
                def safety_check():
                    checks["count"] += 1
                    return checks["count"] <= 7
                job_id = service.submit("native-test", safety_check=safety_check)
                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertEqual(job["status"], "failed")
                self.assertEqual(len(calls), 1)
                self.assertFalse(calls[0][1])
            finally:
                service.shutdown()

    def test_service_shutdown_rejects_submissions_and_owned_scheduler_restarts(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(definition(), 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            original = service.scheduler
            service.shutdown(cancel_pending=True, wait=True)
            self.assertTrue(original.is_stopped)
            with self.assertRaises(Exception):
                service.submit("native-test", safety_check=lambda: True)
            service.start()
            self.assertIsNot(service.scheduler, original)
            job_id = service.submit("native-test", safety_check=lambda: True)
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                job = next((item for item in service.snapshot(include_completed=True)["jobs"] if item["id"] == job_id), None)
                if job and job["status"] in {"completed", "failed", "cancelled"}:
                    break
                time.sleep(0.01)
            self.assertEqual(job["status"], "completed")
            service.shutdown()

    def test_normalized_event_dispatch_queues_each_matching_action_once(self):
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["triggers"] = [{"id": "chat-trigger", "type": "chat.message",
                                 "enabled": True, "config": {}}]
            store.save(item, 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            try:
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.chat.message",
                    channel_id="channel", account_id="channel", actor_id="actor", occurred_at=None,
                    delivery_id="delivery", data={"text": "hello"},
                )
                first = service.dispatch_event(event, safety_check=lambda: True)
                second = service.dispatch_event(event, safety_check=lambda: True)
                self.assertEqual(len(first), 1)
                self.assertEqual(second, [])
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == first[0]), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertEqual(job["status"], "completed")
            finally:
                service.shutdown()

    def test_normalized_event_dispatch_requires_safety_interlocks(self):
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["triggers"] = [{"id": "chat-trigger", "type": "chat.message",
                                 "enabled": True, "config": {}}]
            store.save(item, 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.chat.message",
                channel_id="channel", account_id="channel", actor_id="actor", occurred_at=None,
                delivery_id="delivery", data={"text": "hello"},
            )
            try:
                with self.assertRaises(PermissionError):
                    service.dispatch_event(event, safety_check=lambda: False)
            finally:
                service.shutdown()

    def test_fatal_safety_callbacks_fail_closed_at_admission_and_execution(self):
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{"id": "send", "type": "chat.send", "enabled": True,
                "name": "Guarded send", "config": {"message": "Must not send"}}]
            item["triggers"] = [{"id": "trigger", "type": "chat.message", "enabled": True, "config": {}}]
            store.save(item, 0)
            sent = []
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=lambda message, safety: (sent.append(message.message), None)[1],
            )
            try:
                def fatal_check():
                    raise SystemExit("sensitive safety callback detail")
                with self.assertRaises(PermissionError):
                    service.submit("native-test", safety_check=fatal_check)
                event = NormalizedEvent(provider="twitch", platform="twitch",
                    event_type="channel.chat.message", channel_id="channel", account_id="channel", actor_id="actor",
                    occurred_at=None, delivery_id="delivery-fatal-safety", data={"text": "hello"})
                with self.assertRaises(PermissionError):
                    service.dispatch_event(event, safety_check=fatal_check)
                checks = {"count": 0}
                def becomes_fatal():
                    checks["count"] += 1
                    if checks["count"] >= 4:
                        raise SystemExit("sensitive execution safety detail")
                    return True
                job_id = service.submit("native-test", safety_check=becomes_fatal)
                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertIsNotNone(job)
                self.assertNotEqual(job["status"], "running")
                self.assertEqual(sent, [])
            finally:
                service.shutdown(wait=True)

    def test_submit_requires_runtime_safety_interlock(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(definition(), 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            try:
                with self.assertRaises(PermissionError):
                    service.submit("native-test", safety_check=lambda: False)
            finally:
                service.scheduler.shutdown()

    def test_submission_uses_saved_definition_queue_and_records_execution_result(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(definition(), 0)
            history = ActionExecutionHistoryStore(Path(directory) / "history.json")
            service = NativeActionService(store, history)
            try:
                job_id = service.submit("native-test", safety_check=lambda: True)
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    jobs = service.snapshot(include_completed=True)["jobs"]
                    job = next((item for item in jobs if item["id"] == job_id), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertIsNotNone(job)
                self.assertEqual(job["status"], "completed")
                records = history.snapshot()["records"]
                self.assertEqual(records[0]["action_id"], "native-test")
                self.assertEqual(records[0]["status"], "completed")
            finally:
                service.scheduler.shutdown()


    def test_native_variable_and_random_executors_are_registered_and_isolated(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [
                {"id": "set", "type": "variable.set", "enabled": True,
                 "name": "Set", "config": {"name": "counter", "value": 4}},
                {"id": "inc", "type": "variable.increment", "enabled": True,
                 "name": "Increment", "config": {"name": "counter", "amount": 3}},
                {"id": "rng", "type": "random.number", "enabled": True,
                 "name": "Random", "config": {"minimum": 5, "maximum": 5, "variable": "roll"}},
            ]
            store.save(item, 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            context = ExecutionContext(metadata={"_native_action_random": __import__("random").SystemRandom()})
            try:
                result = service.engine.execute(item, context=context)
                self.assertEqual(result.status.value, "completed")
                self.assertEqual(context.lookup("counter").value, 7)
                self.assertEqual(context.lookup("roll").value, 5)
            finally:
                service.scheduler.shutdown()

    def test_random_number_supports_documented_float_outputs(self):
        from action_execution import ExecutionContext
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "rng-float", "type": "random.number", "enabled": True,
                "name": "Random float", "config": {"mode": "float", "variable": "custom_float"},
            }]
            store.save(item, 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            context = ExecutionContext(metadata={"_native_action_random": service.random_source_factory()})
            try:
                with patch("action_service.random.SystemRandom") as random_source:
                    random_source.return_value.random.return_value = 0.375
                    context.metadata["_native_action_random"] = random_source.return_value
                    result = service.engine.execute(item, context=context)
                self.assertEqual(result.status.value, "completed")
                self.assertEqual(context.lookup("randomFloat").value, 0.375)
                self.assertEqual(context.lookup("randomPercent").value, 38)
                self.assertEqual(context.lookup("custom_float").value, 0.375)
            finally:
                service.scheduler.shutdown()

    def test_variable_assignment_rejects_unknown_fields_and_non_mapping_config(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                context = ExecutionContext()
                assign = service.executors.get("variable.set")
                for config in (
                    {"name": "score", "value": 10, "scope": "global"},
                    None,
                    ["score", 10],
                ):
                    with self.subTest(config=config):
                        outcome = assign(config, context, threading.Event())
                        self.assertEqual(
                            outcome.error,
                            "Variable assignment configuration is invalid.",
                        )
                        self.assertFalse(context.variables.lookup("score").found)
            finally:
                service.scheduler.shutdown()


    def test_global_variable_delete_and_clear_reject_invalid_configuration(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                context = ExecutionContext()
                delete = service.executors.get("global.delete")
                clear = service.executors.get("global.clear_non_persisted")
                for config in (
                    None,
                    {"name": "score", "scope": "channel"},
                    {"name": "score", "scope": ["global"]},
                    {"name": "score", "persisted": "false"},
                    {"name": "score", "unexpected": True},
                    {"scope": "global"},
                ):
                    with self.subTest(config=config):
                        outcome = delete(config, context, threading.Event())
                        self.assertEqual(
                            outcome.error,
                            "Global variable deletion configuration is invalid.",
                        )
                for config in (None, {"unexpected": True}):
                    with self.subTest(clear_config=config):
                        outcome = clear(config, context, threading.Event())
                        self.assertEqual(
                            outcome.error,
                            "Global variable clear configuration is invalid.",
                        )
            finally:
                service.shutdown()


    def test_global_variable_read_and_write_reject_unknown_fields_before_store_access(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                context = ExecutionContext()
                get_global = service.executors.get("global.get")
                set_global = service.executors.get("global.set")
                invalid_read = get_global(
                    {"name": "score", "variable_name": "score", "unexpected": True},
                    context, threading.Event(),
                )
                self.assertEqual(
                    invalid_read.error,
                    "Global variable read configuration is invalid.",
                )
                invalid_write = set_global(
                    {"name": "score", "value": 10, "unexpected": True},
                    context, threading.Event(),
                )
                self.assertEqual(
                    invalid_write.error,
                    "Global variable write configuration is invalid.",
                )
                self.assertEqual(
                    set_global(None, context, threading.Event()).error,
                    "Global variable write configuration is invalid.",
                )
            finally:
                service.shutdown()


    def test_argument_and_variable_mutators_reject_unknown_fields(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                context = ExecutionContext()
                assign = service.executors.get("argument.set")
                increment = service.executors.get("variable.increment")

                invalid_assign = assign(
                    {"name": "target", "value": "ok", "overwrite": True},
                    context, threading.Event(),
                )
                self.assertEqual(
                    invalid_assign.error,
                    "Argument assignment configuration is invalid.",
                )
                self.assertFalse(context.arguments.lookup("target").found)

                invalid_increment = increment(
                    {"name": "count", "amount": 1, "initial": 100},
                    context, threading.Event(),
                )
                self.assertEqual(
                    invalid_increment.error,
                    "Variable increment configuration is invalid.",
                )
                self.assertFalse(context.variables.lookup("count").found)

                invalid_mapping = increment(
                    None, context, threading.Event(),
                )
                self.assertEqual(
                    invalid_mapping.error,
                    "Variable increment configuration is invalid.",
                )
            finally:
                service.scheduler.shutdown()


    def test_random_number_requires_only_the_mode_specific_random_method(self):
        from action_execution import ExecutionContext
        class FloatOnlyRandom:
            def random(self):
                return 0.25
        class IntegerOnlyRandom:
            def randint(self, low, high):
                return low
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                float_context = ExecutionContext(
                    metadata={"_native_action_random": FloatOnlyRandom()},
                )
                floating = service.executors.get("random.number")(
                    {"mode": "float"}, float_context, threading.Event(),
                )
                self.assertTrue(floating.has_result)
                self.assertEqual(floating.result, {"mode": "float", "value": 0.25})

                integer_context = ExecutionContext(
                    metadata={"_native_action_random": IntegerOnlyRandom()},
                )
                integer = service.executors.get("random.number")(
                    {"minimum": 3, "maximum": 9}, integer_context, threading.Event(),
                )
                self.assertTrue(integer.has_result)
                self.assertEqual(integer.result, {"mode": "between", "value": 3})

                malformed = service.executors.get("random.number")(
                    None, integer_context, threading.Event(),
                )
                self.assertEqual(malformed.error, "Random number configuration is invalid.")
            finally:
                service.scheduler.shutdown()


    def test_random_number_rejects_invalid_values_from_injected_sources(self):
        from action_execution import ExecutionContext
        class InvalidFloatRandom:
            def random(self):
                return float("nan")
        class InvalidIntegerRandom:
            def randint(self, low, high):
                return high + 1
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                float_context = ExecutionContext(
                    metadata={"_native_action_random": InvalidFloatRandom()},
                )
                float_result = service.executors.get("random.number")(
                    {"mode": "float", "variable": "must_not_be_set"},
                    float_context, threading.Event(),
                )
                self.assertEqual(
                    float_result.error,
                    "Random number source returned an invalid float.",
                )
                self.assertFalse(float_context.lookup("must_not_be_set").found)

                integer_context = ExecutionContext(
                    metadata={"_native_action_random": InvalidIntegerRandom()},
                )
                integer_result = service.executors.get("random.number")(
                    {"minimum": 2, "maximum": 5},
                    integer_context, threading.Event(),
                )
                self.assertEqual(
                    integer_result.error,
                    "Random number source returned an invalid integer.",
                )
                self.assertFalse(integer_context.lookup("randomNumber").found)
            finally:
                service.scheduler.shutdown()


    def test_random_number_publishes_structured_integer_and_float_results(self):
        import random
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                context = ExecutionContext(
                    metadata={"_native_action_random": random.Random(7)},
                )
                integer = service.executors.get("random.number")(
                    {"mode": "between", "minimum": 4, "maximum": 4},
                    context, threading.Event(),
                )
                self.assertTrue(integer.has_result)
                self.assertEqual(integer.result, {"mode": "between", "value": 4})
                floating = service.executors.get("random.number")(
                    {"mode": "float"}, context, threading.Event(),
                )
                self.assertTrue(floating.has_result)
                self.assertEqual(floating.result["mode"], "float")
                self.assertIsInstance(floating.result["value"], float)
            finally:
                service.scheduler.shutdown()

    def test_random_number_preserves_integer_aliases(self):
        from action_execution import ExecutionContext
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "rng-int", "type": "random.number", "enabled": True,
                "name": "Random integer", "config": {"minimum": 5, "maximum": 5},
            }]
            store.save(item, 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            context = ExecutionContext(metadata={"_native_action_random": service.random_source_factory()})
            try:
                with patch("action_service.random.SystemRandom") as random_source:
                    random_source.return_value.randint.return_value = 5
                    result = service.engine.execute(item, context=context)
                self.assertEqual(result.status.value, "completed")
                self.assertEqual(context.lookup("randomNumber").value, 5)
                self.assertEqual(context.lookup("random_number").value, 5)
            finally:
                service.scheduler.shutdown()

    def test_injected_executor_registry_is_composed_without_overwriting_custom_handlers(self):
        from action_execution import SubActionExecutorRegistry
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            custom_calls = []
            registry = SubActionExecutorRegistry()
            custom = lambda config, context, cancellation: custom_calls.append("custom")
            registry.register("variable.set", custom)
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                executors=registry,
            )
            try:
                self.assertIs(registry.get("variable.set"), custom)
                self.assertTrue({"variable.increment", "random.number", "delay"}.issubset(
                    set(registry.supported_types())
                ))
                registry.get("variable.set")({}, __import__("action_execution").ExecutionContext(),
                                             __import__("threading").Event())
                self.assertEqual(custom_calls, ["custom"])
            finally:
                service.scheduler.shutdown()

    def test_nested_action_executes_with_inherited_arguments_and_isolated_variables(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            child = definition()
            child.update({"id": "child-action", "name": "Child"})
            child["subactions"] = [{
                "id": "child-increment", "type": "variable.increment", "enabled": True,
                "name": "Child increment", "config": {"name": "counter", "amount": 10},
            }]
            parent = definition()
            parent["subactions"] = [
                {"id": "set", "type": "variable.set", "enabled": True, "name": "Set",
                 "config": {"name": "counter", "value": 2}},
                {"id": "nested", "type": "action.run", "enabled": True, "name": "Run child",
                 "config": {"action_id": "child-action", "arguments": {"origin": "parent"}}},
                {"id": "increment", "type": "variable.increment", "enabled": True, "name": "Increment",
                 "config": {"name": "counter", "amount": 1}},
            ]
            store.save(parent, 0)
            store.save(child, 1)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            context = ExecutionContext(metadata={"_native_action_safety_check": lambda: True})
            try:
                result = service.engine.execute(parent, context=context)
                self.assertEqual(result.status.value, "completed")
                self.assertEqual(context.lookup("counter").value, 3)
                self.assertFalse(context.lookup("origin").found)
                history_ids = {record["action_id"] for record in service.history.snapshot()["records"]}
                self.assertEqual(history_ids, {"native-test", "child-action"})
            finally:
                service.scheduler.shutdown()

    def test_nested_action_cycle_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "self", "type": "action.run", "enabled": True,
                "name": "Recursive", "config": {"action_id": "native-test"},
            }]
            store.save(item, 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            try:
                result = service.engine.execute(item)
                self.assertEqual(result.status.value, "failed")
                self.assertEqual(result.steps[0].status.value, "failed")
            finally:
                service.scheduler.shutdown()

    def test_indirect_nested_action_cycle_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            first = definition()
            first["subactions"] = [{
                "id": "to-second", "type": "action.run", "enabled": True,
                "name": "Second", "config": {"action_id": "second"},
            }]
            second = definition()
            second.update({"id": "second", "name": "Second"})
            second["subactions"] = [{
                "id": "to-first", "type": "action.run", "enabled": True,
                "name": "First", "config": {"action_id": "native-test"},
            }]
            store.save(first, 0)
            store.save(second, 1)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            try:
                result = service.engine.execute(first)
                self.assertEqual(result.status.value, "failed")
                self.assertEqual(result.steps[0].status.value, "failed")
            finally:
                service.scheduler.shutdown()

    def test_nested_action_observes_parent_cancellation(self):
        import threading
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            parent = definition()
            parent["subactions"] = [{
                "id": "nested", "type": "action.run", "enabled": True,
                "name": "Run child", "config": {"action_id": "slow-child"},
            }]
            child = definition()
            child.update({"id": "slow-child", "name": "Slow child"})
            child["subactions"] = [{
                "id": "delay", "type": "delay", "enabled": True,
                "name": "Wait", "config": {"milliseconds": 5000},
            }]
            store.save(parent, 0)
            store.save(child, 1)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            cancellation = threading.Event()
            timer = threading.Timer(0.03, cancellation.set)
            timer.start()
            try:
                result = service.engine.execute(parent, context=ExecutionContext(metadata={"_native_action_safety_check": lambda: True}), cancellation=cancellation)
                self.assertEqual(result.status.value, "cancelled")
            finally:
                timer.cancel()
                service.scheduler.shutdown()

    def test_nested_actions_share_the_root_step_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            parent = definition()
            parent["subactions"] = [{
                "id": "nested", "type": "action.run", "enabled": True,
                "name": "Run child", "config": {"action_id": "large-child"},
            }]
            child = definition()
            child.update({"id": "large-child", "name": "Large child"})
            child["subactions"] = [
                {"id": f"set-{index}", "type": "variable.set", "enabled": True,
                 "name": "Set", "config": {"name": f"value_{index}", "value": index}}
                for index in range(500)
            ]
            store.save(parent, 0)
            store.save(child, 1)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            try:
                result = service.engine.execute(parent)
                self.assertEqual(result.status.value, "failed")
                self.assertEqual(result.steps[0].status.value, "failed")
            finally:
                service.scheduler.shutdown()

    def test_nested_actions_share_the_root_wall_clock_deadline(self):
        from action_execution import ActionExecutionEngine, SubActionExecutorRegistry
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            parent = definition()
            parent["subactions"] = [{
                "id": "nested", "type": "action.run", "enabled": True,
                "name": "Run child", "config": {"action_id": "slow-child"},
            }]
            child = definition()
            child.update({"id": "slow-child", "name": "Slow child"})
            child["subactions"] = [{
                "id": "delay", "type": "delay", "enabled": True,
                "name": "Wait", "config": {"milliseconds": 80},
            }]
            store.save(parent, 0)
            store.save(child, 1)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            service.engine = ActionExecutionEngine(
                service.executors, max_seconds=0.05, history_store=service.history,
            )
            started = time.monotonic()
            try:
                result = service.engine.execute(parent, context=__import__("action_execution").ExecutionContext(metadata={"_native_action_safety_check": lambda: True}))
                elapsed = time.monotonic() - started
                self.assertEqual(result.status.value, "timed_out")
                self.assertLess(elapsed, 0.075, "delay must stop at the shared root deadline, not its own longer duration")
            finally:
                service.shutdown(wait=True, timeout=2)

    def test_nested_action_depth_limit_is_enforced_at_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            chain = []
            for index in range(13):
                item = definition()
                item.update({"id": f"depth-{index}", "name": f"Depth {index}"})
                item["subactions"] = ([] if index == 12 else [{
                    "id": f"next-{index}", "type": "action.run", "enabled": True,
                    "name": "Next", "config": {"action_id": f"depth-{index + 1}"},
                }])
                chain.append(item)
            revision = 0
            for item in chain:
                revision = store.save(item, revision)["revision"]
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            try:
                result = service.engine.execute(chain[0])
                self.assertEqual(result.status.value, "failed")
                self.assertEqual(result.steps[0].status.value, "failed")
                self.assertIsNotNone(result.steps[0].error)
                self.assertTrue(any(record["status"] == "failed" for record in service.history.snapshot()["records"]))
            finally:
                service.shutdown()

    def test_native_delay_rejects_unknown_configuration_fields(self):
        import threading
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                delay = service.executors.get("delay")
                for config in (
                    {"milliseconds": 0, "millseconds": 10},
                    {"milliseconds": 0, "random": "yes", "to_milliseconds": 1},
                    {"milliseconds": 0, "unexpected": True},
                ):
                    with self.subTest(config=config):
                        outcome = delay(config, ExecutionContext(), threading.Event())
                        self.assertIsNotNone(outcome)
                        self.assertEqual(outcome.error, "Delay configuration is invalid.")
            finally:
                service.shutdown()

    def test_native_delay_honours_cancellation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "wait", "type": "delay", "enabled": True, "name": "Wait",
                "config": {"milliseconds": 5000},
            }]
            store.save(item, 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            import threading
            cancellation = threading.Event()
            cancellation.set()
            try:
                result = service.engine.execute(item, context=ExecutionContext(), cancellation=cancellation)
                self.assertEqual(result.status.value, "cancelled")
            finally:
                service.scheduler.shutdown()


class QueueHealthDiagnosticsTests(unittest.TestCase):
    def test_health_snapshot_reports_queue_ages_workers_and_retention(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(definition(), 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            try:
                service.scheduler.pause()
                service.submit("native-test", safety_check=lambda: True)
                snapshot = service.health_snapshot()["scheduler"]
                self.assertEqual(snapshot["pending_jobs"], 1)
                self.assertGreaterEqual(snapshot["oldest_pending_age_seconds"], 0)
                self.assertEqual(snapshot["pending_over_120_seconds"], 0)
                self.assertEqual(snapshot["worker_threads_alive"], snapshot["worker_threads_expected"])
                self.assertEqual(snapshot["retention_capacity"], 2000)
                self.assertEqual(snapshot["status"], "running")
                self.assertEqual(len(snapshot["queues"]), 1)
                queue = snapshot["queues"][0]
                self.assertEqual(queue["status"], "paused")
                self.assertEqual(queue["pending"], 1)
                self.assertGreaterEqual(queue["pending_capacity_percent"], 0)
                self.assertGreaterEqual(queue["oldest_pending_age_seconds"], 0)
            finally:
                service.shutdown(wait=True)


class ConcurrentEventDispatchRetryTests(unittest.TestCase):
    def test_interrupted_lock_acquire_releases_reserved_registry_reference(self):
        from provider_contracts import NormalizedEvent

        class InterruptedLock:
            def acquire(self, *, timeout):
                raise RuntimeError("simulated interrupted acquire")

        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.chat.message", channel_id="channel-1", account_id="channel-1", actor_id="actor-1",
                occurred_at=None, delivery_id="interrupted-acquire", data={"text": "hello"})
            service._event_dispatch_locks[event.deduplication_key] = [InterruptedLock(), 0]
            try:
                with self.assertRaisesRegex(RuntimeError, "simulated interrupted acquire"):
                    with service._event_dispatch_guard(event):
                        self.fail("dispatch guard must not be entered")
                self.assertEqual(service._event_dispatch_locks, {})
            finally:
                service.shutdown()


    def test_duplicate_delivery_wait_is_bounded_and_registry_entry_is_released(self):
        from concurrent.futures import ThreadPoolExecutor
        from action_queue import QueueSchedulerError
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            service._event_dispatch_lock_timeout_seconds = 0.01
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.chat.message", channel_id="channel-1", account_id="channel-1", actor_id="actor-1",
                occurred_at=None, delivery_id="bounded-lock-wait", data={"text": "hello"})
            entered = threading.Event()
            release = threading.Event()

            def hold_delivery():
                with service._event_dispatch_guard(event):
                    entered.set()
                    if not release.wait(timeout=2):
                        raise TimeoutError("test synchronization timed out")

            try:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    holder = pool.submit(hold_delivery)
                    self.assertTrue(entered.wait(timeout=1))
                    with self.assertRaises(QueueSchedulerError):
                        service.dispatch_event(event, safety_check=lambda: True)
                    release.set()
                    holder.result(timeout=2)
                self.assertEqual(service._event_dispatch_locks, {})
            finally:
                release.set()
                service.shutdown()


    def test_concurrent_duplicate_waits_for_failed_admission_then_routes_released_action(self):
        from concurrent.futures import ThreadPoolExecutor
        from action_queue import QueueSchedulerError
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            for action_id, revision in (("first-action", 0), ("second-action", 1)):
                item = definition()
                item["id"] = action_id
                item["triggers"] = [{"id": "t1", "type": "chat.message", "enabled": True, "config": {}}]
                store.save(item, revision)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.chat.message", channel_id="channel-1", account_id="channel-1", actor_id="actor-1",
                occurred_at=None, delivery_id="concurrent-admission-retry", data={"text": "hello"})
            original_submit = service._submit_definition
            first_entered = threading.Event()
            release_first = threading.Event()
            second_call_started = threading.Event()
            fail_second_once = [True]

            def controlled_submit(action, *, safety_check, context=None, idempotency_key=None, source_event_type=None):
                if action["id"] == "first-action":
                    first_entered.set()
                    if not release_first.wait(timeout=3):
                        raise TimeoutError("test synchronization timed out")
                elif action["id"] == "second-action" and fail_second_once[0]:
                    fail_second_once[0] = False
                    raise QueueSchedulerError("temporarily unavailable")
                return original_submit(action, safety_check=safety_check, context=context, idempotency_key=idempotency_key, source_event_type=source_event_type)

            service._submit_definition = controlled_submit

            def first_dispatch():
                try:
                    return service.dispatch_event(event, safety_check=lambda: True)
                except QueueSchedulerError:
                    return "admission-failed"

            def duplicate_dispatch():
                second_call_started.set()
                return service.dispatch_event(event, safety_check=lambda: True)

            try:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    first = pool.submit(first_dispatch)
                    self.assertTrue(first_entered.wait(timeout=2))
                    duplicate = pool.submit(duplicate_dispatch)
                    self.assertTrue(second_call_started.wait(timeout=2))
                    deadline = time.monotonic() + 2
                    while time.monotonic() < deadline:
                        with service._event_dispatch_locks_guard:
                            entry = service._event_dispatch_locks.get(event.deduplication_key)
                            if entry is not None and entry[1] == 2:
                                break
                        time.sleep(0.005)
                    else:
                        self.fail("duplicate callback did not join the in-flight delivery")
                    release_first.set()
                    self.assertEqual(first.result(timeout=3), "admission-failed")
                    retry_ids = duplicate.result(timeout=3)
                self.assertEqual(len(retry_ids), 1)
                jobs = service.snapshot(include_completed=True)["jobs"]
                self.assertEqual(sum(job["action_id"] == "first-action" for job in jobs), 1)
                self.assertEqual(sum(job["action_id"] == "second-action" for job in jobs), 1)
                self.assertEqual(service._event_dispatch_locks, {})
            finally:
                release_first.set()
                service.shutdown()


class OfflineLifecycleExecutionPolicyTests(unittest.TestCase):
    def test_event_queue_admission_failure_releases_only_unadmitted_action_claims(self):
        from action_queue import QueueSchedulerError
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            for action_id, revision in (("first-action", 0), ("second-action", 1)):
                item = definition()
                item["id"] = action_id
                item["triggers"] = [{"id": "t1", "type": "chat.message", "enabled": True, "config": {}}]
                store.save(item, revision)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="channel.chat.message", channel_id="channel-1", account_id="channel-1", actor_id="actor-1",
                occurred_at=None, delivery_id="queue-admission-retry", data={"text": "hello"})
            original_submit = service._submit_definition
            def fail_second(action, *, safety_check, context=None, idempotency_key=None, source_event_type=None):
                if action["id"] == "second-action":
                    raise QueueSchedulerError("temporarily unavailable")
                return original_submit(action, safety_check=safety_check, context=context,
                                       idempotency_key=idempotency_key, source_event_type=source_event_type)
            service._submit_definition = fail_second
            try:
                with self.assertRaises(QueueSchedulerError):
                    service.dispatch_event(event, safety_check=lambda: True)
                service._submit_definition = original_submit
                retry_ids = service.dispatch_event(event, safety_check=lambda: True)
                self.assertEqual(len(retry_ids), 1)
                jobs = service.snapshot(include_completed=True)["jobs"]
                self.assertEqual(sum(job["action_id"] == "first-action" for job in jobs), 1)
                self.assertEqual(sum(job["action_id"] == "second-action" for job in jobs), 1)
            finally:
                service.shutdown()

    def test_fatal_queue_admission_failure_releases_unattempted_delivery_claims(self):
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            for action_id, revision in (("first-action", 0), ("second-action", 1)):
                item = definition()
                item["id"] = action_id
                item["triggers"] = [{"id": "t1", "type": "chat.message", "enabled": True, "config": {}}]
                store.save(item, revision)
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="channel.chat.message",
                channel_id="channel-1", account_id="channel-1", actor_id="actor-1", occurred_at=None,
                delivery_id="fatal-queue-admission-retry", data={"text": "hello"},
            )
            original_submit = service._submit_definition
            fail_once = [True]

            def fail_second(action, *, safety_check, context=None, idempotency_key=None, source_event_type=None):
                if action["id"] == "second-action" and fail_once[0]:
                    fail_once[0] = False
                    raise SystemExit("fatal scheduler extension failure")
                return original_submit(action, safety_check=safety_check, context=context,
                                       idempotency_key=idempotency_key, source_event_type=source_event_type)

            service._submit_definition = fail_second
            try:
                with self.assertRaises(SystemExit):
                    service.dispatch_event(event, safety_check=lambda: True)
                service._submit_definition = original_submit
                retry_ids = service.dispatch_event(event, safety_check=lambda: True)
                self.assertEqual(len(retry_ids), 1)
                jobs = service.snapshot(include_completed=True)["jobs"]
                self.assertEqual(sum(job["action_id"] == "first-action" for job in jobs), 1)
                self.assertEqual(sum(job["action_id"] == "second-action" for job in jobs), 1)
            finally:
                service.shutdown()

    def test_offline_unsafe_action_does_not_consume_delivery_claim(self):
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["id"] = "offline-action"
            item["options"]["offline_safe"] = False
            item["triggers"] = [{"id": "t1", "type": "stream.offline", "enabled": True, "config": {}}]
            store.save(item, 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            event = NormalizedEvent(provider="twitch", platform="twitch",
                event_type="stream.offline", channel_id="channel-1", account_id="channel-1", actor_id=None,
                occurred_at=None, delivery_id="offline-policy-filter", data={})
            try:
                self.assertEqual(service.dispatch_event(event, safety_check=lambda: True), [])
                self.assertEqual(len(service.trigger_router._seen), 0)
            finally:
                service.shutdown()

    def test_offline_dispatch_queues_the_same_definition_snapshot_it_validated(self):
        from provider_contracts import DeliveryResult, NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            local = definition()
            local["triggers"] = [{"id": "offline", "type": "stream.offline",
                                  "enabled": True, "config": {}}]
            local["options"]["offline_safe"] = True
            local["subactions"] = [{"id": "log", "type": "log.write", "enabled": True,
                "name": "Local", "config": {"message": "safe snapshot", "level": "info"}}]
            store.save(local, 0)
            sent = []
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=lambda message, safety: (
                    sent.append(message) or DeliveryResult("twitch", "twitch", "sent")),
            )
            original_route = service.trigger_router.route

            def route_then_replace(event, definitions):
                matches = original_route(event, definitions)
                changed = dict(local)
                changed["subactions"] = [{"id": "send", "type": "chat.send", "enabled": True,
                    "name": "External", "config": {"message": "must not send", "platform": "twitch"}}]
                store.save(changed, 1)
                return matches

            service.trigger_router.route = route_then_replace
            try:
                event = NormalizedEvent(provider="twitch", platform="twitch",
                    event_type="stream.offline", channel_id="1001", account_id="1001", actor_id=None,
                    occurred_at="2026-12-29T12:00:00Z", delivery_id="offline-snapshot-race",
                    data={"broadcaster_user_id": "1001"})
                jobs = service.dispatch_event(event, safety_check=lambda: True)
                self.assertEqual(len(jobs), 1)
                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next((item for item in service.snapshot(include_completed=True)["jobs"] if item["id"] == jobs[0]), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertEqual(job["status"], "completed")
                self.assertEqual(sent, [])
            finally:
                service.shutdown()


    def test_offline_event_runs_only_opted_in_local_only_actions(self):
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            local = definition()
            local["triggers"] = [{"id": "offline", "type": "stream.offline", "enabled": True, "config": {}}]
            local["options"]["offline_safe"] = True
            local["subactions"] = [{"id": "log", "type": "log.write", "enabled": True,
                "name": "Log", "config": {"message": "offline", "level": "info"}}]
            store.save(local, 0)
            unsafe = definition()
            unsafe["id"] = "unsafe"
            unsafe["triggers"] = [{"id": "offline-unsafe", "type": "stream.offline", "enabled": True, "config": {}}]
            unsafe["options"]["offline_safe"] = True
            unsafe["subactions"] = [{"id": "send", "type": "chat.send", "enabled": True,
                "name": "Send", "config": {"message": "must not send", "platform": "twitch"}}]
            store.save(unsafe, 1)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            try:
                event = NormalizedEvent(provider="twitch", platform="twitch", event_type="stream.offline",
                    channel_id="1001", account_id="1001", actor_id=None, occurred_at="2026-12-29T12:00:00Z",
                    delivery_id="offline-1", data={"broadcaster_user_id": "1001"})
                jobs = service.dispatch_event(event, safety_check=lambda: True)
                self.assertEqual(len(jobs), 1)
                deadline = time.monotonic() + 2
                while time.monotonic() < deadline:
                    job = next((item for item in service.snapshot(include_completed=True)["jobs"] if item["id"] == jobs[0]), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(0.01)
                self.assertEqual(job["status"], "completed")
                self.assertFalse(any(item["action_id"] == "unsafe" for item in service.snapshot(include_completed=True)["jobs"]))
            finally:
                service.shutdown()

    def test_event_dispatch_passes_one_bounded_queue_wait_budget_to_scheduler(self):
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            action = definition()
            action["triggers"] = [{
                "id": "offline", "type": "stream.offline",
                "enabled": True, "config": {},
            }]
            action["options"]["offline_safe"] = True
            action["subactions"] = [{
                "id": "log", "type": "log.write", "enabled": True,
                "name": "Log", "config": {"message": "offline", "level": "info"},
            }]
            store.save(action, 0)
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            original_submit = service.scheduler.submit
            captured = []
            def capture_submit(action_id, runner, **kwargs):
                captured.append(dict(kwargs))
                return original_submit(action_id, runner, **kwargs)
            service.scheduler.submit = capture_submit
            event = NormalizedEvent(
                provider="twitch", platform="twitch", event_type="stream.offline",
                channel_id="1001", account_id="1001", actor_id=None,
                occurred_at="2026-12-29T12:00:00Z", delivery_id="offline-blocking-admission",
                data={"broadcaster_user_id": "1001"},
            )
            try:
                jobs = service.dispatch_event(
                    event, safety_check=lambda: True, queue_wait_timeout=1.5,
                )
                self.assertEqual(len(jobs), 1)
                self.assertEqual(len(captured), 1)
                self.assertIs(captured[0]["block"], True)
                self.assertGreater(captured[0]["timeout"], 0)
                self.assertLessEqual(captured[0]["timeout"], 1.5)
            finally:
                service.shutdown()

    def test_offline_safe_rejects_nested_action_run_and_unknown_steps(self):
        action = definition()
        action["options"]["offline_safe"] = True
        action["subactions"] = [{"id": "nested", "type": "action.run", "enabled": True,
            "name": "Nested", "config": {"action_id": "other"}}]
        self.assertFalse(NativeActionService._offline_safe_definition(action))


class NativeModerationTimeoutExecutorTests(unittest.TestCase):
    def test_timeout_targets_verified_trigger_actor(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{"id": "timeout", "type": "moderation.timeout", "enabled": True,
                "name": "Timeout", "config": {"duration_seconds": 60, "reason": "Rule violation"}}]
            store.save(item, 0)
            calls = []
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                moderation_timeout=lambda user, duration, reason, safety: (
                    calls.append((user, duration, reason, safety())) or
                    DeliveryResult("twitch", "twitch", "sent", detail="confirmed")))
            try:
                context = ExecutionContext(arguments={"actor_id": "verified-actor",
                    "event": {"user_id": "untrusted-event-field"}},
                    metadata={"_native_action_safety_check": lambda: True})
                job_id = service.submit("native-test", safety_check=lambda: True, context=context)
                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(.01)
                self.assertEqual(job["status"], "completed")
                self.assertEqual(calls, [("verified-actor", 60, "Rule violation", True)])
            finally:
                service.shutdown()


class NativeModerationBanExecutorTests(unittest.TestCase):
    def _run_operation(self, operation):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            config = {"reason": "Rule ${rule}", "operator_confirmed": True} if operation == "moderation.ban" else {}
            if operation == "moderation.ban":
                item["triggers"] = [{"id": "ban-command", "type": "chat.command", "enabled": True,
                    "config": {"command": "!ban"}}]
            item["subactions"] = [{"id": "step-" + operation.replace(".", "-"), "type": operation, "enabled": True,
                "name": operation, "config": config}]
            store.save(item, 0)
            calls = []
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                moderation_action=lambda op, user, reason, safety: (
                    calls.append((op, user, reason, safety())) or
                    DeliveryResult("twitch", "twitch", "sent", detail="confirmed")))
            try:
                context = ExecutionContext(arguments={"actor_id": "trusted-actor", "rule": "violation",
                    "event_type": "channel.chat.message", "matched_trigger_types": ["chat.command"]},
                    metadata={"_native_action_safety_check": lambda: True})
                job_id = service.submit("native-test", safety_check=lambda: True, context=context)
                deadline = time.monotonic() + 2
                job = None
                while time.monotonic() < deadline:
                    job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
                    if job and job["status"] in {"completed", "failed", "cancelled"}:
                        break
                    time.sleep(.01)
                self.assertEqual(job["status"], "completed")
                expected_reason = "Rule violation" if operation == "moderation.ban" else ""
                self.assertEqual(calls, [(operation.removeprefix("moderation."), "trusted-actor", expected_reason, True)])
            finally:
                service.shutdown()

    def test_ban_uses_verified_event_actor_and_reason(self):
        self._run_operation("moderation.ban")

    def test_unban_uses_verified_event_actor_without_user_supplied_target(self):
        self._run_operation("moderation.unban")


class NativeActionServiceHealthTests(unittest.TestCase):
    def test_health_snapshot_exposes_scheduler_and_history_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(definition(), 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            try:
                job_id = service.submit("native-test", safety_check=lambda: True)
                deadline = time.monotonic() + 2
                snapshot = service.health_snapshot()
                while time.monotonic() < deadline:
                    snapshot = service.health_snapshot()
                    if snapshot["scheduler"]["retained_job_counts"].get("completed"):
                        break
                    time.sleep(0.01)
                self.assertEqual(snapshot["scheduler"]["status"], "running")
                self.assertEqual(snapshot["scheduler"]["queue_count"], 1)
                self.assertEqual(snapshot["scheduler"]["retained_job_counts"].get("completed"), 1)
                self.assertEqual(snapshot["history"]["status"], "healthy")
                self.assertEqual(snapshot["history"]["write_attempts"], 1)
            finally:
                service.shutdown(wait=True)
            self.assertEqual(service.health_snapshot()["scheduler"]["status"], "stopped")

class NativeActionLiveProgressTests(unittest.TestCase):
    def test_service_wires_engine_progress_into_running_job_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{"id": "wait-step", "type": "delay", "enabled": True,
                "name": "Wait here", "config": {"milliseconds": 800}}]
            store.save(item, 0)
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            try:
                job_id = service.submit("native-test", safety_check=lambda: True)
                deadline = time.monotonic() + 1
                found = None
                while time.monotonic() < deadline:
                    found = next((job for job in service.snapshot(include_completed=True)["jobs"] if job["id"] == job_id), None)
                    if found and found.get("progress"): break
                    time.sleep(.01)
                self.assertIsNotNone(found)
                self.assertEqual(found["progress"]["step_id"], "wait-step")
                self.assertEqual(found["progress"]["step_name"], "Wait here")
                self.assertEqual(found["progress"]["state"], "running")
                self.assertGreaterEqual(found["elapsed_seconds"], 0)
                self.assertGreaterEqual(found["progress"]["step_elapsed_seconds"], 0)
                self.assertEqual(found["progress"]["depth"], 0)
            finally:
                service.shutdown(wait=True)


class NativeActionServiceLifecycleRaceTests(unittest.TestCase):
    def test_concurrent_start_and_shutdown_leave_timers_stopped(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            entered = threading.Event()
            release = threading.Event()
            original_start = service.timer_scheduler.start
            def delayed_start(safety_check):
                entered.set()
                if not release.wait(2):
                    raise RuntimeError("test start gate timed out")
                original_start(safety_check)
            service.timer_scheduler.start = delayed_start
            errors = []
            starter = threading.Thread(target=lambda: self._capture(errors, lambda: service.start(timer_safety_check=lambda: True)))
            stopper = threading.Thread(target=lambda: self._capture(errors, service.shutdown))
            try:
                starter.start()
                self.assertTrue(entered.wait(1))
                stopper.start()
                time.sleep(0.05)
                self.assertTrue(stopper.is_alive(), "shutdown should wait for the in-flight start transition")
                release.set()
                starter.join(2)
                stopper.join(2)
                self.assertFalse(starter.is_alive())
                self.assertFalse(stopper.is_alive())
                self.assertEqual(errors, [])
                self.assertEqual(service.timer_scheduler.snapshot()["status"], "stopped")
                self.assertTrue(service.scheduler.is_stopped)
            finally:
                release.set()
                starter.join(2)
                stopper.join(2)
                service.shutdown()

    @staticmethod
    def _capture(errors, operation):
        try:
            operation()
        except Exception as exc:
            errors.append(type(exc).__name__)

class NativeActionServiceShutdownDiagnosticsTests(unittest.TestCase):
    def test_timed_out_shutdown_is_reported_and_second_call_joins_workers(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(store, ActionExecutionHistoryStore(Path(directory) / "history.json"))
            started, release = threading.Event(), threading.Event()
            try:
                service.scheduler.submit("uncooperative", lambda cancel: (started.set(), release.wait(3)))
                self.assertTrue(started.wait(1))
                service.shutdown(cancel_pending=True, wait=True, timeout=0.01)
                snapshot = service.health_snapshot()["scheduler"]
                self.assertEqual(snapshot["lifecycle"], "stopping")
                self.assertTrue(snapshot["shutdown_incomplete"])
                self.assertTrue(snapshot["last_shutdown_wait_timed_out"])
                self.assertEqual(snapshot["running_jobs"], 1)
                release.set()
                service.shutdown(cancel_pending=True, wait=True, timeout=2)
                snapshot = service.health_snapshot()["scheduler"]
                self.assertEqual(snapshot["lifecycle"], "stopped")
                self.assertFalse(snapshot["shutdown_incomplete"])
                self.assertEqual(snapshot["worker_threads_alive"], 0)
            finally:
                release.set()
                service.shutdown(cancel_pending=True, wait=True, timeout=2)



class InvocationJournalHealthDiagnosticsTests(unittest.TestCase):
    def test_health_exposes_restart_required_for_unavailable_journal(self):
        from action_invocation_journal import UnavailableActionInvocationJournal
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                scheduler=ActionQueueScheduler(invocation_journal=UnavailableActionInvocationJournal()),
            )
            try:
                scheduler = service.health_snapshot()["scheduler"]
                self.assertTrue(scheduler["invocation_journal_enabled"])
                self.assertTrue(scheduler["invocation_journal_degraded"])
                self.assertTrue(scheduler["invocation_journal_recovery_requires_restart"])
                self.assertIn("invocation_journal_recovery_requires_restart", scheduler["degraded_reasons"])
            finally:
                service.shutdown()


class NativeActionServiceJournalRecoveryDiagnosticsTests(unittest.TestCase):
    def test_health_snapshot_surfaces_interrupted_invocations_without_exposing_ids(self):
        from action_invocation_journal import ActionInvocationJournal
        with tempfile.TemporaryDirectory() as directory:
            journal_path = Path(directory) / "invocations.json"
            first = ActionInvocationJournal(journal_path)
            first.record("job-interrupted", "action-a", "default", "pending",
                         idempotency_key="provider:twitch:delivery-1:action-a")
            recovered = ActionInvocationJournal(journal_path)
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                invocation_journal=recovered,
            )
            try:
                scheduler = service.health_snapshot()["scheduler"]
                recovery = scheduler["invocation_recovery"]
                self.assertEqual(recovery["status"], "healthy")
                self.assertEqual(recovery["interrupted_count"], 1)
                self.assertEqual(recovery["unacknowledged_count"], 1)
                self.assertEqual(recovery["acknowledged_count"], 0)
                self.assertGreaterEqual(recovery["oldest_unacknowledged_age_seconds"], 0)
                self.assertEqual(recovery["status_counts"]["interrupted"], 1)
                self.assertIn("interrupted_invocations_pending_review", scheduler["degraded_reasons"])
                self.assertNotIn("job-interrupted", str(recovery))
                self.assertNotIn("provider:twitch:delivery-1:action-a", str(recovery))
            finally:
                service.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_health_snapshot_contains_fatal_journal_diagnostics_failure(self):
        from action_invocation_journal import ActionInvocationJournal
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "invocations.json")
            journal.snapshot = lambda: (_ for _ in ()).throw(SystemExit("journal adapter terminated"))
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                invocation_journal=journal,
            )
            try:
                scheduler = service.health_snapshot()["scheduler"]
                self.assertEqual(scheduler["invocation_recovery"]["status"], "unavailable")
                self.assertIn("invocation_journal_diagnostics_unavailable", scheduler["degraded_reasons"])
                self.assertIn("worker_threads_alive", scheduler)
            finally:
                service.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_health_snapshot_reports_unavailable_journal_diagnostics(self):
        from action_invocation_journal import UnavailableActionInvocationJournal
        with tempfile.TemporaryDirectory() as directory:
            journal = UnavailableActionInvocationJournal("unsafe_or_invalid_document")
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                invocation_journal=journal,
            )
            try:
                scheduler = service.health_snapshot()["scheduler"]
                self.assertEqual(scheduler["invocation_recovery"]["status"], "unavailable")
                self.assertIn("invocation_journal_diagnostics_unavailable", scheduler["degraded_reasons"])
            finally:
                service.shutdown(cancel_pending=True, wait=True, timeout=2)


class NativeActionServiceJournalInjectionTests(unittest.TestCase):
    def test_service_constructs_scheduler_with_injected_durable_journal(self):
        from action_invocation_journal import ActionInvocationJournal
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "invocations.json")
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                invocation_journal=journal,
            )
            try:
                self.assertIs(service.scheduler._invocation_journal, journal)
                self.assertTrue(service.health_snapshot()["scheduler"]["invocation_journal_enabled"])
                self.assertFalse(service.health_snapshot()["scheduler"]["invocation_journal_degraded"])
            finally:
                service.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_scheduler_and_journal_cannot_be_ambiguous(self):
        from action_invocation_journal import ActionInvocationJournal
        with tempfile.TemporaryDirectory() as directory:
            scheduler = ActionQueueScheduler()
            try:
                with self.assertRaises(ValueError):
                    NativeActionService(
                        ActionDefinitionStore(Path(directory) / "actions.json"),
                        ActionExecutionHistoryStore(Path(directory) / "history.json"),
                        scheduler=scheduler,
                        invocation_journal=ActionInvocationJournal(Path(directory) / "invocations.json"),
                    )
            finally:
                scheduler.shutdown(cancel_pending=True, wait=True, timeout=2)


class NativeActionServiceJournalRestartTests(unittest.TestCase):
    def test_in_process_restart_keeps_unavailable_journal_fail_closed(self):
        from action_invocation_journal import UnavailableActionInvocationJournal
        journal = UnavailableActionInvocationJournal("unsafe_or_invalid_document")
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                invocation_journal=journal,
            )
            try:
                service.shutdown(cancel_pending=True, wait=True, timeout=2)
                service.start()
                self.assertIs(service.scheduler._invocation_journal, journal)
                self.assertTrue(service.health_snapshot()["scheduler"]["invocation_journal_degraded"])
                called = []
                with self.assertRaises(OSError):
                    service.scheduler.submit("must-remain-blocked", lambda cancel: called.append(True))
                self.assertFalse(called)
            finally:
                service.shutdown(cancel_pending=True, wait=True, timeout=2)

    def test_in_process_restart_keeps_same_healthy_journal(self):
        from action_invocation_journal import ActionInvocationJournal
        with tempfile.TemporaryDirectory() as directory:
            journal = ActionInvocationJournal(Path(directory) / "invocations.json")
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                invocation_journal=journal,
            )
            try:
                service.shutdown(cancel_pending=True, wait=True, timeout=2)
                service.start()
                self.assertIs(service.scheduler._invocation_journal, journal)
                self.assertFalse(service.health_snapshot()["scheduler"]["invocation_journal_degraded"])
            finally:
                service.shutdown(cancel_pending=True, wait=True, timeout=2)


class OfflineSafeConditionTests(unittest.TestCase):
    def test_offline_safe_allows_condition_with_only_local_children(self):
        action = definition()
        action["options"]["offline_safe"] = True
        action["subactions"] = [{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "preview", "operator": "truthy"},
            "children": [{"id": "local", "type": "log.write", "enabled": True,
                          "config": {"message": "preview", "level": "info"}}],
        }]
        self.assertTrue(NativeActionService._offline_safe_definition(action))

    def test_offline_safe_allows_local_else_branch(self):
        action = definition()
        action["options"]["offline_safe"] = True
        action["subactions"] = [{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "preview", "operator": "truthy"},
            "children": [{"id": "true-log", "type": "log.write", "enabled": True,
                          "config": {"message": "true", "level": "info"}}],
            "else_children": [{"id": "false-log", "type": "log.write", "enabled": True,
                               "config": {"message": "false", "level": "info"}}],
        }]
        self.assertTrue(NativeActionService._offline_safe_definition(action))

    def test_offline_safe_rejects_external_else_branch(self):
        action = definition()
        action["options"]["offline_safe"] = True
        action["subactions"] = [{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "preview", "operator": "truthy"},
            "children": [{"id": "true-log", "type": "log.write", "enabled": True,
                          "config": {"message": "true", "level": "info"}}],
            "else_children": [{"id": "false-send", "type": "chat.send", "enabled": True,
                               "config": {"message": "must not send offline"}}],
        }]
        self.assertFalse(NativeActionService._offline_safe_definition(action))

    def test_offline_safe_rejects_condition_with_external_child(self):
        action = definition()
        action["options"]["offline_safe"] = True
        action["subactions"] = [{
            "id": "condition", "type": "condition", "enabled": True,
            "config": {"source": "variable", "name": "preview", "operator": "truthy"},
            "children": [{"id": "send", "type": "chat.send", "enabled": True,
                          "config": {"message": "live"}}],
        }]
        self.assertFalse(NativeActionService._offline_safe_definition(action))



    def test_offline_safe_rejects_malformed_options_and_step_entries(self):
        action = definition()
        action["options"]["offline_safe"] = True
        for options in (None, [], "offline"):
            malformed = dict(action)
            malformed["options"] = options
            with self.subTest(options=options):
                self.assertFalse(NativeActionService._offline_safe_definition(malformed))
        for step in (None, "not-a-step", 7):
            malformed = dict(action)
            malformed["subactions"] = [step]
            with self.subTest(step=step):
                self.assertFalse(NativeActionService._offline_safe_definition(malformed))

    def test_offline_safe_rejects_non_boolean_enabled_flag(self):
        action = definition()
        action["options"]["offline_safe"] = True
        action["subactions"] = [{
            "id": "ambiguous-enabled", "type": "chat.send", "enabled": 1,
            "name": "Malformed", "config": {"message": "must not run offline"},
        }]
        self.assertFalse(NativeActionService._offline_safe_definition(action))



class NativeActionQueuedAuthorizationRevocationTests(unittest.TestCase):
    def test_submit_rejects_invalid_execution_context_cleanly(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(definition(), 0)
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                with self.assertRaisesRegex(ValueError, "valid execution context"):
                    service.submit("native-test", safety_check=lambda: True, context=object())
            finally:
                service.shutdown(wait=True, timeout=2)

    def test_submissions_from_one_context_receive_isolated_invocation_scopes(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            store.save(item, 0)
            scheduler = ActionQueueScheduler()
            scheduler.pause()
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                scheduler=scheduler,
            )
            caller_context = ExecutionContext(
                arguments={"viewer": "original", "payload": {"score": 1}},
                variables={"score": 1},
            )
            caller_context.metadata["caller_tag"] = "preserved"
            captured = []
            original_execute = service.engine.execute

            observed_scores = []

            def capture(action, *, context, cancellation):
                captured.append(context)
                observed_scores.append(context.variables.lookup("score").value)
                return original_execute(action, context=context, cancellation=cancellation)

            service.engine.execute = capture
            try:
                first = service.submit("native-test", safety_check=lambda: True, context=caller_context)
                second = service.submit("native-test", safety_check=lambda: True, context=caller_context)
                caller_context.arguments.set("payload", {"score": 99})
                caller_context.variables.set("score", 99)
                self.assertNotIn("_native_action_safety_check", caller_context.metadata)
                self.assertNotIn("_native_action_progress", caller_context.metadata)
                scheduler.resume()
                self._wait_for_terminal(service, first)
                self._wait_for_terminal(service, second)
                self.assertEqual(len(captured), 2)
                self.assertIsNot(captured[0], captured[1])
                self.assertIsNot(captured[0].arguments, captured[1].arguments)
                self.assertIsNot(captured[0].variables, captured[1].variables)
                self.assertEqual(observed_scores, [1, 1])
                self.assertEqual(captured[0].arguments.lookup("payload").value, {"score": 1})
                self.assertEqual(captured[1].arguments.lookup("payload").value, {"score": 1})
                self.assertEqual(caller_context.arguments.lookup("viewer").value, "original")
                self.assertEqual(caller_context.metadata, {"caller_tag": "preserved"})
            finally:
                service.shutdown(wait=True, timeout=2)


    def _wait_for_terminal(self, service, job_id):
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
            if job and job["status"] in {"completed", "failed", "cancelled", "timed_out"}:
                return job
            time.sleep(0.01)
        self.fail("Queued action did not reach a terminal state.")

    def test_submit_definition_snapshot_does_not_reload_a_different_revision(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            store.save(item, 0)
            validated_action = store.snapshot()["actions"][0]
            scheduler = ActionQueueScheduler()
            scheduler.pause()
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                scheduler=scheduler,
            )
            try:
                with patch.object(store, "snapshot", side_effect=AssertionError(
                    "validated manual-trigger snapshot must be queued without a second lookup"
                )):
                    job_id = service.submit_definition_snapshot(
                        validated_action, safety_check=lambda: True,
                    )
                scheduler.resume()
                job = self._wait_for_terminal(service, job_id)
                self.assertEqual(job["status"], "completed")
            finally:
                service.shutdown(wait=True, timeout=2)

    def test_revoked_authorization_before_worker_start_blocks_queued_chat(self):
        from action_queue import ActionQueueScheduler
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "send", "type": "chat.send", "enabled": True,
                "name": "Queued greeting", "config": {"message": "Must not send"},
            }]
            store.save(item, 0)
            scheduler = ActionQueueScheduler()
            scheduler.pause()
            authorization = {"allowed": True}
            calls = []
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                scheduler=scheduler,
                chat_sender=lambda message, safety: (
                    calls.append(message) or DeliveryResult("twitch", message.platform, "sent")),
            )
            try:
                job_id = service.submit(
                    "native-test", safety_check=lambda: authorization["allowed"] is True,
                )
                authorization["allowed"] = False
                scheduler.resume()
                job = self._wait_for_terminal(service, job_id)
                self.assertEqual(job["status"], "failed")
                self.assertEqual(calls, [])
            finally:
                service.shutdown(wait=True, timeout=2)

    def test_chat_reply_requires_native_twitch_provider_and_channel_bound_message(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                chat_sender=lambda message, safety: (
                    calls.append(message) or DeliveryResult("twitch", "twitch", "sent", "reply-1")),
            )
            executor = service.executors.get("chat.reply")
            try:
                base = {
                    "provider": "twitch", "platform": "twitch",
                    "event_type": "channel.chat.message", "channel_id": "123456",
                    "event": {"message_id": "parent-1", "broadcaster_user_id": "123456"},
                }
                valid = executor({"message": "hello"}, ExecutionContext(
                    arguments=base,
                    metadata={"_native_action_safety_check": lambda: True},
                ), threading.Event())
                self.assertTrue(valid.has_result)
                self.assertEqual(calls[0].reply_parent_message_id, "parent-1")
                self.assertEqual(calls[0].reply_channel_id, "123456")

                invalid_cases = [
                    {**base, "provider": "youtube"},
                    {**base, "platform": "youtube"},
                    {**base, "channel_id": "654321"},
                    {**base, "event_type": "channel.chat.notification"},
                    {**base, "event": {**base["event"], "broadcaster_user_id": "654321"}},
                    {**base, "event": {"broadcaster_user_id": "123456"}},
                    {**base, "channel_id": "not-a-twitch-id"},
                    {**base, "event": {"message_id": "parent\nforged", "broadcaster_user_id": "123456"}},
                    {**base, "event": {"message_id": "parent id", "broadcaster_user_id": "123456"}},
                ]
                for arguments in invalid_cases:
                    with self.subTest(arguments=arguments):
                        outcome = executor({"message": "must not send"}, ExecutionContext(
                            arguments=arguments,
                            metadata={"_native_action_safety_check": lambda: True},
                        ), threading.Event())
                        self.assertFalse(outcome.has_result)
                self.assertEqual(len(calls), 1)
            finally:
                service.shutdown(wait=True, timeout=2)

    def test_revoked_authorization_before_worker_start_blocks_queued_moderation(self):
        from action_queue import ActionQueueScheduler
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            item = definition()
            item["subactions"] = [{
                "id": "timeout", "type": "moderation.timeout", "enabled": True,
                "name": "Queued timeout",
                "config": {"duration_seconds": 60, "reason": "Policy violation"},
            }]
            store.save(item, 0)
            scheduler = ActionQueueScheduler()
            scheduler.pause()
            authorization = {"allowed": True}
            calls = []
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                scheduler=scheduler,
                moderation_timeout=lambda user, duration, reason, safety: (
                    calls.append((user, duration, reason)) or
                    DeliveryResult("twitch", "twitch", "sent")),
            )
            try:
                job_id = service.submit(
                    "native-test",
                    safety_check=lambda: authorization["allowed"] is True,
                    context=ExecutionContext(arguments={"actor_id": "verified-actor"}),
                )
                authorization["allowed"] = False
                scheduler.resume()
                job = self._wait_for_terminal(service, job_id)
                self.assertEqual(job["status"], "failed")
                self.assertEqual(calls, [])
            finally:
                service.shutdown(wait=True, timeout=2)



class NativeActionNestedAuthorizationTests(unittest.TestCase):
    def test_nested_action_rechecks_runtime_authorization_before_child_execution(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            child = definition()
            child["id"] = "nested-child"
            child["name"] = "Nested child"
            child["subactions"] = [{
                "id": "child-log", "type": "log.write", "enabled": True,
                "name": "Child log", "config": {"message": "must not run", "level": "info"},
            }]
            parent = definition()
            parent["subactions"] = [{
                "id": "run-child", "type": "action.run", "enabled": True,
                "name": "Run child", "config": {"action_id": "nested-child"},
            }]
            store.save(child, 0)
            store.save(parent, 1)
            authorization_calls = {"count": 0}
            def safety_check():
                authorization_calls["count"] += 1
                return authorization_calls["count"] < 6
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            original_execute = service.engine.execute
            try:
                with patch.object(service.engine, "execute", wraps=original_execute) as execute:
                    job_id = service.submit("native-test", safety_check=safety_check)
                    deadline = time.monotonic() + 2
                    job = None
                    while time.monotonic() < deadline:
                        job = next((entry for entry in service.snapshot(include_completed=True)["jobs"] if entry["id"] == job_id), None)
                        if job and job["status"] in {"completed", "failed", "cancelled", "timed_out"}:
                            break
                        time.sleep(0.01)
                    self.assertIsNotNone(job)
                    self.assertEqual(job["status"], "failed")
                    self.assertEqual(execute.call_count, 1, "the nested child must not enter the execution engine")
                    self.assertEqual(authorization_calls["count"], 6)
            finally:
                service.shutdown(wait=True, timeout=2)


    def test_nested_action_executes_the_exact_definition_snapshot_it_validated(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            child = definition()
            child["id"] = "nested-child"
            child["name"] = "Nested child"
            child["subactions"] = [{
                "id": "child-log", "type": "log.write", "enabled": True,
                "name": "Child log", "config": {"message": "validated revision", "level": "warning"},
            }]
            parent = definition()
            parent["subactions"] = [{
                "id": "run-child", "type": "action.run", "enabled": True,
                "name": "Run child", "config": {"action_id": "nested-child"},
            }]
            store.save(child, 0)
            store.save(parent, 1)
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            original_snapshot = store.snapshot
            snapshot_calls = {"count": 0}
            def snapshot_then_edit():
                snapshot = original_snapshot()
                snapshot_calls["count"] += 1
                if snapshot_calls["count"] == 2:
                    edited = next(item for item in snapshot["actions"] if item["id"] == "nested-child")
                    edited["subactions"][0]["config"]["message"] = "newer revision"
                    store.save(edited, snapshot["revision"])
                return snapshot
            try:
                with patch.object(store, "snapshot", side_effect=snapshot_then_edit):
                    with self.assertLogs("native_actions", level="WARNING") as captured:
                        job_id = service.submit("native-test", safety_check=lambda: True)
                        deadline = time.monotonic() + 2
                        job = None
                        while time.monotonic() < deadline:
                            job = next((entry for entry in service.snapshot(include_completed=True)["jobs"]
                                        if entry["id"] == job_id), None)
                            if job and job["status"] in {"completed", "failed", "cancelled", "timed_out"}:
                                break
                            time.sleep(0.01)
                self.assertIsNotNone(job)
                self.assertEqual(job["status"], "completed")
                self.assertEqual(snapshot_calls["count"], 2)
                self.assertIn("newer revision", captured.output[-1])
            finally:
                service.shutdown(wait=True, timeout=2)


    def test_each_nested_reference_resolves_latest_definition_at_its_own_entry(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            grandchild = definition()
            grandchild.update({"id": "nested-grandchild", "name": "Nested grandchild"})
            grandchild["subactions"] = [{
                "id": "grandchild-log", "type": "log.write", "enabled": True,
                "name": "Grandchild log",
                "config": {"message": "old grandchild revision", "level": "warning"},
            }]
            child = definition()
            child.update({"id": "nested-child", "name": "Nested child"})
            child["subactions"] = [{
                "id": "run-grandchild", "type": "action.run", "enabled": True,
                "name": "Run grandchild", "config": {"action_id": "nested-grandchild"},
            }]
            parent = definition()
            parent["subactions"] = [{
                "id": "run-child", "type": "action.run", "enabled": True,
                "name": "Run child", "config": {"action_id": "nested-child"},
            }]
            revision = store.save(grandchild, 0)["revision"]
            revision = store.save(child, revision)["revision"]
            store.save(parent, revision)
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            original_snapshot = store.snapshot
            snapshot_calls = {"count": 0}

            def snapshot_then_edit_grandchild():
                snapshot = original_snapshot()
                snapshot_calls["count"] += 1
                if snapshot_calls["count"] == 2:
                    edited = next(
                        item for item in snapshot["actions"]
                        if item["id"] == "nested-grandchild"
                    )
                    edited["subactions"][0]["config"]["message"] = "latest grandchild revision"
                    store.save(edited, snapshot["revision"])
                return snapshot

            try:
                with patch.object(store, "snapshot", side_effect=snapshot_then_edit_grandchild):
                    with self.assertLogs("native_actions", level="WARNING") as captured:
                        job_id = service.submit("native-test", safety_check=lambda: True)
                        deadline = time.monotonic() + 2
                        job = None
                        while time.monotonic() < deadline:
                            job = next(
                                (entry for entry in service.snapshot(include_completed=True)["jobs"]
                                 if entry["id"] == job_id),
                                None,
                            )
                            if job and job["status"] in {
                                "completed", "failed", "cancelled", "timed_out",
                            }:
                                break
                            time.sleep(0.01)
                self.assertIsNotNone(job)
                self.assertEqual(job["status"], "completed")
                self.assertEqual(snapshot_calls["count"], 3)
                self.assertIn("latest grandchild revision", captured.output[-1])
                self.assertNotIn("old grandchild revision", captured.output[-1])
            finally:
                service.shutdown(wait=True, timeout=2)



    def test_invalid_shutdown_flags_leave_service_running(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            service.start(timer_safety_check=lambda: True)
            try:
                with self.assertRaisesRegex(ValueError, "flags must be booleans"):
                    service.shutdown(cancel_pending=1)
                self.assertFalse(service._scheduler_stopped)
                self.assertFalse(service.scheduler.is_stopped)
                self.assertEqual(service.timer_scheduler.snapshot()["status"], "running")
            finally:
                service.shutdown()

    def test_invalid_shutdown_timeout_leaves_service_running(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            service.start(timer_safety_check=lambda: True)
            try:
                with self.assertRaisesRegex(ValueError, "finite non-negative"):
                    service.shutdown(timeout=float("nan"))
                self.assertFalse(service._scheduler_stopped)
                self.assertFalse(service.scheduler.is_stopped)
                self.assertEqual(service.timer_scheduler.snapshot()["status"], "running")
            finally:
                service.shutdown()

    def test_huge_integer_shutdown_timeout_is_rejected_without_stopping_service(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            service.start(timer_safety_check=lambda: True)
            try:
                with self.assertRaisesRegex(ValueError, "finite non-negative"):
                    service.shutdown(timeout=10 ** 10000)
                self.assertFalse(service._scheduler_stopped)
                self.assertFalse(service.scheduler.is_stopped)
                self.assertEqual(service.timer_scheduler.snapshot()["status"], "running")
            finally:
                service.shutdown()

    def test_timer_start_failure_rolls_back_recreated_execution_scheduler(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            service.shutdown()
            original_scheduler = service.scheduler
            def fail_start(_safety_check):
                raise RuntimeError("timer worker is still stopping")
            service.timer_scheduler.start = fail_start
            with self.assertRaisesRegex(RuntimeError, "still stopping"):
                service.start(timer_safety_check=lambda: True)
            self.assertIsNot(service.scheduler, original_scheduler)
            self.assertTrue(service._scheduler_stopped)
            self.assertTrue(service.scheduler.is_stopped)
            self.assertEqual(service.timer_scheduler.snapshot()["status"], "stopped")


    def test_timer_start_failure_does_not_shutdown_injected_scheduler(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            injected = ActionQueueScheduler()
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
                scheduler=injected,
            )
            def fail_start(_safety_check):
                raise RuntimeError("timer worker is still stopping")
            service.timer_scheduler.start = fail_start
            try:
                with self.assertRaisesRegex(RuntimeError, "still stopping"):
                    service.start(timer_safety_check=lambda: True)
                self.assertIs(service.scheduler, injected)
                self.assertFalse(service._scheduler_stopped)
                self.assertFalse(injected.is_stopped)
            finally:
                service.shutdown()


    def test_timer_start_failure_does_not_shutdown_existing_owned_scheduler(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            existing = service.scheduler
            def fail_start(_safety_check):
                raise RuntimeError("timer worker is still stopping")
            service.timer_scheduler.start = fail_start
            try:
                with self.assertRaisesRegex(RuntimeError, "still stopping"):
                    service.start(timer_safety_check=lambda: True)
                self.assertIs(service.scheduler, existing)
                self.assertFalse(service._scheduler_stopped)
                self.assertFalse(existing.is_stopped)
            finally:
                service.shutdown()


    def test_submit_rechecks_safety_at_atomic_queue_admission(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            store.save(definition(), 0)
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            calls = []
            def safety_check():
                calls.append(True)
                return len(calls) == 1
            try:
                with self.assertRaises(PermissionError):
                    service.submit("native-test", safety_check=safety_check)
                self.assertEqual(len(calls), 2)
                self.assertEqual(service.scheduler.snapshot()["jobs"], [])
            finally:
                service.shutdown()


class NativeQueueControlSubActionTests(unittest.TestCase):
    def test_queue_control_subactions_are_registered_and_operational(self):
        from action_execution import ActionExecutionEngine, ExecutionContext
        from action_definitions import validate_action_definition
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            history = ActionExecutionHistoryStore(Path(directory) / "history.json")
            service = NativeActionService(store, history)
            try:
                service.scheduler.configure("secondary", capacity=4, workers=1)
                for step_type, queue_id in (("queue.pause", "secondary"),
                                            ("queue.resume", "secondary"),
                                            ("queue.clear", "all")):
                    normalized = validate_action_definition({
                        "id": "queue-control-" + step_type.replace(".", "-"), "name": "Queue control",
                        "enabled": True, "options": {"enabled": True}, "triggers": [],
                        "subactions": [{"id": "step", "type": step_type, "enabled": True,
                                        "config": {"queue_id": queue_id}}],
                    })
                    result = service.engine.execute(normalized, context=ExecutionContext(
                        metadata={"_native_action_safety_check": lambda: True}))
                    self.assertEqual(result.status.value, "completed")
            finally:
                service.shutdown(wait=True)


class NativeOfflineSafeFlowControlTests(unittest.TestCase):
    def test_flow_stop_is_allowed_in_offline_safe_actions(self):
        from action_definitions import validate_action_definition
        definition_value = validate_action_definition({
            "id": "offline-stop", "name": "Offline stop", "enabled": True,
            "options": {"enabled": True, "offline_safe": True}, "triggers": [],
            "subactions": [
                {"id": "stop", "type": "flow.stop", "enabled": True, "config": {}},
                {"id": "log", "type": "log.write", "enabled": True,
                 "config": {"message": "must be skipped"}},
            ],
        })
        self.assertTrue(NativeActionService._offline_safe_definition(definition_value))

    def test_nested_flow_stop_is_allowed_in_offline_safe_actions(self):
        from action_definitions import validate_action_definition
        definition_value = validate_action_definition({
            "id": "offline-nested-stop", "name": "Offline nested stop", "enabled": True,
            "options": {"enabled": True, "offline_safe": True}, "triggers": [],
            "subactions": [{
                "id": "group", "type": "group", "enabled": True, "config": {"random": False},
                "children": [{"id": "stop", "type": "flow.stop", "enabled": True, "config": {}}],
            }],
        })
        self.assertTrue(NativeActionService._offline_safe_definition(definition_value))


    def test_switch_and_all_branch_children_are_checked_for_offline_safety(self):
        from action_definitions import validate_action_definition
        definition_value = validate_action_definition({
            "id": "offline-switch", "name": "Offline switch", "enabled": True,
            "options": {"enabled": True, "offline_safe": True}, "triggers": [],
            "subactions": [{
                "id": "switch", "type": "logic.switch", "enabled": True,
                "config": {"source": "variable", "name": "mode"},
                "children": [
                    {"id": "case", "type": "logic.case", "enabled": True,
                     "config": {"value": "local"}, "children": [
                         {"id": "log", "type": "log.write", "enabled": True,
                          "config": {"message": "offline local"}},
                     ]},
                    {"id": "default", "type": "logic.default", "enabled": True,
                     "config": {}, "children": []},
                ],
            }],
        })
        self.assertTrue(NativeActionService._offline_safe_definition(definition_value))
        definition_value["subactions"][0]["children"][0]["children"].append({
            "id": "send", "type": "chat.send", "enabled": True,
            "config": {"message": "not offline safe"},
        })
        self.assertFalse(NativeActionService._offline_safe_definition(definition_value))

    def test_twitch_redemption_points_spend_is_idempotent_across_replays(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                service.points_store.define("credits", "Credits", "Credits", 100)
                executor = service.executors.get("points.spend")
                def redemption_context():
                    return ExecutionContext(
                        arguments={
                            "provider": "twitch",
                            "platform": "twitch",
                            "account_id": "123456",
                            "actor_id": "viewer-1",
                            "redemptionId": "redemption-abc",
                        },
                        metadata={"_native_action_safety_check": lambda: True},
                    )
                config = {"definition_id": "credits", "amount": "30"}
                first = executor(config, redemption_context(), threading.Event())
                replay = executor(config, redemption_context(), threading.Event())
                self.assertTrue(first.has_result)
                self.assertTrue(replay.has_result)
                self.assertEqual(first.result["balance"], 70)
                self.assertEqual(replay.result["balance"], 70)
                self.assertEqual(service.points_store.get_balance("credits", "twitch", "viewer-1"), 70)
            finally:
                service.shutdown()

    def test_twitch_redemption_spend_uses_snake_case_alias_when_camel_case_is_null(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                service.points_store.define("credits", "Credits", "Credits", 100)
                def context():
                    return ExecutionContext(
                        arguments={
                            "provider": "twitch", "platform": "twitch",
                            "account_id": "123456", "actor_id": "viewer-1",
                            "redemptionId": None, "redemption_id": "redemption-snake",
                        },
                        metadata={"_native_action_safety_check": lambda: True},
                    )
                executor = service.executors.get("points.spend")
                config = {"definition_id": "credits", "amount": "30"}
                first = executor(config, context(), threading.Event())
                replay = executor(config, context(), threading.Event())
                self.assertTrue(first.has_result)
                self.assertTrue(replay.has_result)
                self.assertEqual(first.result["balance"], 70)
                self.assertEqual(replay.result["balance"], 70)
                self.assertEqual(service.points_store.get_balance("credits", "twitch", "viewer-1"), 70)
            finally:
                service.shutdown()


    def test_twitch_redemption_spend_rejects_missing_broadcaster_identity(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                service.points_store.define("credits", "Credits", "Credits", 100)
                context = ExecutionContext(
                    arguments={
                        "provider": "twitch", "platform": "twitch",
                        "actor_id": "viewer-1", "redemptionId": "redemption-abc",
                    },
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("points.spend")(
                    {"definition_id": "credits", "amount": "30"},
                    context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertEqual(service.points_store.get_balance("credits", "twitch", "viewer-1"), 100)
            finally:
                service.shutdown()


    def test_twitch_redemption_spend_rejects_non_twitch_points_platform(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                service.points_store.define("credits", "Credits", "Credits", 100)
                context = ExecutionContext(
                    arguments={
                        "provider": "twitch", "platform": "youtube",
                        "account_id": "123456", "actor_id": "viewer-1",
                        "redemptionId": "redemption-abc",
                    },
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("points.spend")(
                    {"definition_id": "credits", "amount": "30"},
                    context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertEqual(service.points_store.get_balance("credits", "twitch", "viewer-1"), 100)
                self.assertEqual(service.points_store.get_balance("credits", "youtube", "viewer-1"), 100)
            finally:
                service.shutdown()


    def test_twitch_redemption_spend_rejects_conflicting_identity_aliases(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                service.points_store.define("credits", "Credits", "Credits", 100)
                context = ExecutionContext(
                    arguments={
                        "provider": "twitch", "platform": "twitch",
                        "account_id": "123456", "actor_id": "viewer-1",
                        "redemptionId": "redemption-one",
                        "redemption_id": "redemption-two",
                    },
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("points.spend")(
                    {"definition_id": "credits", "amount": "30"},
                    context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertEqual(service.points_store.get_balance("credits", "twitch", "viewer-1"), 100)
            finally:
                service.shutdown()


    def test_twitch_redemption_reconcile_is_idempotent_when_already_terminal(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            updates = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: {"redemptions": [{
                    "id": "redemption-1", "reward_id": "reward-1", "status": "FULFILLED",
                }], "next_cursor": None},
                twitch_redemption_update=lambda *args: updates.append(args),
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.redemption.reconcile")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertTrue(outcome.result["confirmed"])
                self.assertFalse(outcome.result["changed"])
                self.assertEqual(updates, [])
                self.assertTrue(context.lookup("twitchRedemptionReconciled").value)
            finally:
                service.shutdown()

    def test_twitch_redemption_reconcile_updates_only_verified_unfulfilled_record(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            updates = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: {"redemptions": [{
                    "id": "redemption-1", "reward_id": "reward-1", "status": "UNFULFILLED",
                }], "next_cursor": None},
                twitch_redemption_update=lambda *args: updates.append(args) or {
                    "confirmed": True, "redemption_id": "redemption-1",
                    "reward_id": "reward-1", "status": "FULFILLED", "state_current": True,
                },
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.redemption.reconcile")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertTrue(outcome.result["confirmed"])
                self.assertTrue(outcome.result["changed"])
                self.assertEqual(updates, [("123", "reward-1", "redemption-1", "FULFILLED")])
            finally:
                service.shutdown()

    def test_twitch_redemption_reconcile_rejects_ambiguous_or_invalid_exact_lookup(self):
        from action_execution import ExecutionContext
        invalid_pages = [
            {"redemptions": [{
                "id": "redemption-1", "reward_id": "reward-1", "status": "UNKNOWN",
            }], "next_cursor": None},
            {"redemptions": [{
                "id": "redemption-1", "reward_id": "reward-1", "status": "UNFULFILLED",
            }], "next_cursor": "unexpected-page"},
        ]
        for page in invalid_pages:
            with self.subTest(page=page):
                updates = []
                with tempfile.TemporaryDirectory() as directory:
                    service = NativeActionService(
                        ActionDefinitionStore(Path(directory) / "actions.json"),
                        ActionExecutionHistoryStore(Path(directory) / "history.json"),
                        twitch_redemptions_lookup=lambda *args, **kwargs: page,
                        twitch_redemption_update=lambda *args: updates.append(args),
                    )
                    try:
                        context = ExecutionContext(
                            arguments={"channel_id": "123"},
                            metadata={"_native_action_safety_check": lambda: True},
                        )
                        outcome = service.executors.get("twitch.channel_points.redemption.reconcile")(
                            {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
                            context, threading.Event(),
                        )
                        self.assertFalse(outcome.has_result)
                        self.assertEqual(updates, [])
                        self.assertFalse(context.lookup("twitchRedemptionReconciled").value)
                    finally:
                        service.shutdown()

    def test_twitch_redemption_reconcile_rejects_mismatched_identity_without_mutation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            updates = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: {"redemptions": [{
                    "id": "other-redemption", "reward_id": "reward-1", "status": "UNFULFILLED",
                }], "next_cursor": None},
                twitch_redemption_update=lambda *args: updates.append(args),
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.redemption.reconcile")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
                    context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertEqual(updates, [])
            finally:
                service.shutdown()


    def test_twitch_redemption_reconcile_interpolates_trigger_identity(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            lookups = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: lookups.append((args, kwargs)) or {
                    "redemptions": [{
                        "id": "redemption-from-event", "reward_id": "reward-from-event",
                        "status": "FULFILLED",
                    }],
                    "next_cursor": None,
                },
                twitch_redemption_update=lambda *args: self.fail("terminal redemption must not be mutated"),
            )
            try:
                context = ExecutionContext(
                    arguments={
                        "channel_id": "123", "rewardId": "reward-from-event",
                        "redemptionId": "redemption-from-event",
                    },
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.redemption.reconcile")(
                    {
                        "reward_id": "${rewardId}", "redemption_id": "${redemptionId}",
                        "status": "FULFILLED",
                    },
                    context, threading.Event(),
                )
                self.assertTrue(outcome.result["confirmed"])
                self.assertEqual(len(lookups), 1)
                self.assertEqual(lookups[0][0], ("123", "reward-from-event"))
                self.assertEqual(lookups[0][1]["redemption_id"], "redemption-from-event")
                self.assertIsNone(lookups[0][1]["status"])
            finally:
                service.shutdown()

    def test_twitch_redemption_update_interpolates_trigger_identity(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            updates = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemption_update=lambda *args: updates.append(args) or {
                    "confirmed": True, "redemption_id": "redemption-from-event",
                    "reward_id": "reward-from-event", "status": "FULFILLED",
                    "state_current": True,
                },
            )
            try:
                context = ExecutionContext(
                    arguments={
                        "channel_id": "123", "rewardId": "reward-from-event",
                        "redemptionId": "redemption-from-event",
                    },
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.redemption.update")(
                    {
                        "reward_id": "${rewardId}", "redemption_id": "${redemptionId}",
                        "status": "FULFILLED",
                    },
                    context, threading.Event(),
                )
                self.assertTrue(outcome.result["confirmed"])
                self.assertTrue(context.lookup("twitchRedemptionUpdated").value)
                self.assertEqual(
                    updates,
                    [("123", "reward-from-event", "redemption-from-event", "FULFILLED")],
                )
            finally:
                service.shutdown()


if __name__ == "__main__":
    unittest.main()


    def test_moderation_timeout_executor_revalidates_target_duration_and_reason_bounds(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                moderation_timeout=lambda *args: calls.append(args),
            )
            try:
                cancellation = threading.Event()
                context = ExecutionContext(
                    arguments={"actor_id": "verified-actor"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                invalid_configs = (
                    {"duration_seconds": 0, "reason": "x"},
                    {"duration_seconds": -1, "reason": "x"},
                    {"duration_seconds": 1_209_601, "reason": "x"},
                    {"duration_seconds": True, "reason": "x"},
                    {"duration_seconds": 30, "reason": "x" * 501},
                )
                for config in invalid_configs:
                    with self.subTest(config=config):
                        outcome = service.executors.get("moderation.timeout")(
                            config, context, cancellation,
                        )
                        self.assertIsNotNone(outcome)
                oversized_target = ExecutionContext(
                    arguments={"actor_id": "u" * 257},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("moderation.timeout")(
                    {"duration_seconds": 30, "reason": "x"},
                    oversized_target, cancellation,
                )
                self.assertIsNotNone(outcome)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()


class NativeActionProviderScopedGlobalTests(unittest.TestCase):
    def test_global_subactions_use_provider_platform_account_and_actor_identity(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            cancellation = threading.Event()
            try:
                first = {
                    "provider": "provider-a", "platform": "twitch",
                    "account_id": "broadcaster", "actor_id": "viewer",
                    "actor_identity": {
                        "provider": "provider-a", "platform": "twitch",
                        "account_id": "broadcaster", "actor_id": "viewer",
                        "key": '["provider-a","twitch","broadcaster","viewer"]',
                    },
                }
                second = {
                    **first, "provider": "provider-b",
                    "actor_identity": {
                        "provider": "provider-b", "platform": "twitch",
                        "account_id": "broadcaster", "actor_id": "viewer",
                        "key": '["provider-b","twitch","broadcaster","viewer"]',
                    },
                }
                for identity, value in ((first, 11), (second, 22)):
                    context = ExecutionContext(arguments=identity, metadata={"_native_action_safety_check": lambda: True})
                    outcome = service.executors.get("global.set")(
                        {"name": "score", "value": value, "scope": "user"},
                        context, cancellation,
                    )
                    self.assertIsNone(outcome)
                for identity, expected in ((first, 11), (second, 22)):
                    context = ExecutionContext(arguments=identity)
                    outcome = service.executors.get("global.get")(
                        {"name": "score", "scope": "user", "variable_name": "loaded"},
                        context, cancellation,
                    )
                    self.assertIsNone(outcome)
                    self.assertEqual(context.variables.lookup("loaded").value, expected)
            finally:
                service.shutdown()


class NativeQuoteEventIdentityTests(unittest.TestCase):
    def test_quote_shown_event_does_not_infer_account_from_channel(self):
        from action_execution import ExecutionContext
        from provider_contracts import NormalizedEvent

        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            captured = []
            service.dispatch_event = lambda event, **kwargs: captured.append(event)
            quote = service.quote_store.add(
                "A test quote", author_id="viewer-456", author="Viewer",
                platform="twitch", game="Game",
            )
            context = ExecutionContext(
                arguments={"channel_id": "channel-123", "platform": "twitch"},
                metadata={"_native_action_safety_check": lambda: True},
            )
            try:
                outcome = service.executors.get("quote.get")(
                    {"mode": "specific", "quote_id": quote["id"]},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(len(captured), 1)
                self.assertIsInstance(captured[0], NormalizedEvent)
                self.assertEqual(captured[0].channel_id, "channel-123")
                self.assertIsNone(captured[0].account_id)
            finally:
                service.shutdown()

    def test_quote_added_event_does_not_infer_account_from_channel(self):
        from action_execution import ExecutionContext
        from provider_contracts import NormalizedEvent

        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            captured = []
            service.dispatch_event = lambda event, **kwargs: captured.append(event)
            context = ExecutionContext(
                arguments={
                    "channel_id": "channel-123",
                    "actor_id": "viewer-456",
                    "platform": "twitch",
                },
                metadata={"_native_action_safety_check": lambda: True},
            )
            try:
                outcome = service.executors.get("quote.add")(
                    {"quote": "A test quote"}, context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(len(captured), 1)
                self.assertIsInstance(captured[0], NormalizedEvent)
                self.assertEqual(captured[0].channel_id, "channel-123")
                self.assertIsNone(captured[0].account_id)
            finally:
                service.shutdown()

    def test_twitch_follow_age_success_flag_uses_configured_output_prefix(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_follow_age_lookup=lambda broadcaster, target: {
                    "is_following": False, "user_id": "42", "login": target,
                    "name": target, "followed_at": None,
                },
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "123"},
                    metadata={"actor": {"user_id": "42", "login": "viewer"},
                              "_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.follow_age")(
                    {"variable_name": "customFollow", "target_source": "invoking_user"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result["isFollowing"], False)
                self.assertTrue(context.variables.lookup("customFollowFound").value)
                self.assertTrue(context.variables.lookup("followAgeFound").value)
            finally:
                service.shutdown()

    def test_twitch_stream_marker_create_publishes_confirmation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls=[]
            service=NativeActionService(ActionDefinitionStore(Path(directory)/"actions.json"),ActionExecutionHistoryStore(Path(directory)/"history.json"),
                twitch_stream_marker_create=lambda bid,description: calls.append((bid,description)) or {"marker_id":"marker123","position_seconds":42,"user_id":"123"})
            try:
                context=ExecutionContext(arguments={"channel_id":"123"},metadata={"_native_action_safety_check":lambda:True})
                outcome=service.executors.get("twitch.stream_marker.create")({"description":"Milestone"},context,threading.Event())
                self.assertEqual(outcome.result,{"confirmed":True,"broadcaster_id":"123","marker_id":"marker123","position_seconds":42,"outcome_unknown":False})
                self.assertTrue(context.variables.lookup("twitchStreamMarkerCreated").value)
                self.assertEqual(calls,[("123","Milestone")])
            finally: service.shutdown()

    def test_twitch_stream_marker_transport_cannot_override_confirmation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_stream_marker_create=lambda bid, description: {
                    "confirmed": False, "broadcaster_id": "999",
                    "outcome_unknown": True, "marker_id": "marker123", "user_id": "123",
                },
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.stream_marker.create")(
                    {"description": "Milestone"}, context, threading.Event(),
                )
                self.assertTrue(outcome.result["confirmed"])
                self.assertEqual(outcome.result["broadcaster_id"], "123")
                self.assertFalse(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchStreamMarkerCreated").value)
                self.assertFalse(context.variables.lookup("twitchStreamMarkerOutcomeUnknown").value)
            finally:
                service.shutdown()

    def test_twitch_clip_create_publishes_confirmation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls=[]
            service=NativeActionService(ActionDefinitionStore(Path(directory)/"actions.json"),ActionExecutionHistoryStore(Path(directory)/"history.json"),
                twitch_clip_create=lambda bid,delay: calls.append((bid,delay)) or {"clip_id":"clip123","broadcaster_id":"123"})
            try:
                context=ExecutionContext(arguments={"channel_id":"123"},metadata={"_native_action_safety_check":lambda:True})
                outcome=service.executors.get("twitch.clip.create")({"has_delay":True},context,threading.Event())
                self.assertEqual(outcome.result,{"confirmed":True,"broadcaster_id":"123","clip_id":"clip123","outcome_unknown":False})
                self.assertTrue(context.variables.lookup("twitchClipCreated").value)
                self.assertEqual(calls,[("123",True)])
            finally: service.shutdown()

    def test_stream_marker_create_requires_matching_marker_identity(self):
        from action_execution import ExecutionContext
        for acknowledgement in (None, {}, {"marker_id": ""}, {"marker_id": "marker-1", "user_id": "999"}):
            with self.subTest(acknowledgement=acknowledgement):
                with tempfile.TemporaryDirectory() as directory:
                    service = NativeActionService(
                        ActionDefinitionStore(Path(directory) / "actions.json"),
                        ActionExecutionHistoryStore(Path(directory) / "history.json"),
                        twitch_stream_marker_create=lambda *args, value=acknowledgement: value,
                    )
                    try:
                        context = ExecutionContext(arguments={"channel_id": "123"},
                            metadata={"_native_action_safety_check": lambda: True})
                        outcome = service.executors.get("twitch.stream_marker.create")(
                            {"description": "Milestone"}, context, threading.Event())
                        self.assertTrue(outcome.has_result)
                        self.assertFalse(outcome.result["confirmed"])
                        self.assertTrue(outcome.result["outcome_unknown"])
                        self.assertFalse(context.lookup("twitchStreamMarkerCreated").value)
                        self.assertTrue(context.lookup("twitchStreamMarkerOutcomeUnknown").value)
                    finally:
                        service.shutdown()

    def test_clip_create_requires_valid_clip_and_matching_broadcaster_identity(self):
        from action_execution import ExecutionContext
        for acknowledgement in (None, {}, {"clip_id": ""}, {"clip_id": "clip-1", "broadcaster_id": "999"}):
            with self.subTest(acknowledgement=acknowledgement):
                with tempfile.TemporaryDirectory() as directory:
                    service = NativeActionService(
                        ActionDefinitionStore(Path(directory) / "actions.json"),
                        ActionExecutionHistoryStore(Path(directory) / "history.json"),
                        twitch_clip_create=lambda *args, value=acknowledgement: value,
                    )
                    try:
                        context = ExecutionContext(arguments={"channel_id": "123"},
                            metadata={"_native_action_safety_check": lambda: True})
                        outcome = service.executors.get("twitch.clip.create")(
                            {"has_delay": False}, context, threading.Event())
                        self.assertTrue(outcome.has_result)
                        self.assertFalse(outcome.result["confirmed"])
                        self.assertTrue(outcome.result["outcome_unknown"])
                        self.assertFalse(context.lookup("twitchClipCreated").value)
                        self.assertTrue(context.lookup("twitchClipOutcomeUnknown").value)
                    finally:
                        service.shutdown()

    def test_twitch_channel_language_result_cannot_override_confirmed_target(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_channel_language_update=lambda bid, language: True,
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.set_language")(
                    {"language": "en"}, context, threading.Event(),
                )
                self.assertTrue(outcome.result["confirmed"])
                self.assertEqual(outcome.result["broadcaster_id"], "123")
                self.assertEqual(outcome.result["language"], "en")
                self.assertFalse(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchChannelLanguageUpdated").value)
                self.assertFalse(context.variables.lookup("twitchChannelLanguageOutcomeUnknown").value)
            finally:
                service.shutdown()

    def test_twitch_channel_category_update_publishes_confirmation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_channel_category_update=lambda broadcaster, game: calls.append((broadcaster, game)) or True,
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.channel.set_category")(
                    {"game": "Just Chatting"}, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result, {"confirmed": True, "broadcaster_id": "123", "outcome_unknown": False})
                self.assertEqual(calls, [("123", "Just Chatting")])
                self.assertTrue(context.variables.lookup("twitchChannelCategoryUpdated").value)
            finally:
                service.shutdown()

    def test_channel_metadata_mutations_require_explicit_transport_acknowledgement(self):
        from action_execution import ExecutionContext
        cases = [
            ("twitch.channel.set_language", "twitch_channel_language_update",
             {"language": "en"}, "twitchChannelLanguageUpdated", "twitchChannelLanguageOutcomeUnknown"),
            ("twitch.channel.set_tags", "twitch_channel_tags_update",
             {"tags": ["English"]}, "twitchChannelTagsUpdated", "twitchChannelTagsOutcomeUnknown"),
            ("twitch.channel.set_category", "twitch_channel_category_update",
             {"game": "Just Chatting"}, "twitchChannelCategoryUpdated", "twitchChannelCategoryOutcomeUnknown"),
            ("twitch.channel.set_branded_content", "twitch_channel_branded_content_update",
             {"enabled": True}, "twitchBrandedContentUpdated", "twitchBrandedContentOutcomeUnknown"),
        ]
        for action_name, callback_name, config, updated_name, unknown_name in cases:
            for acknowledgement in (None, False, {}, {"confirmed": True}):
                with self.subTest(action=action_name, acknowledgement=acknowledgement):
                    with tempfile.TemporaryDirectory() as directory:
                        service = NativeActionService(
                            ActionDefinitionStore(Path(directory) / "actions.json"),
                            ActionExecutionHistoryStore(Path(directory) / "history.json"),
                            **{callback_name: lambda *args, value=acknowledgement: value},
                        )
                        try:
                            context = ExecutionContext(
                                arguments={"channel_id": "123"},
                                metadata={"_native_action_safety_check": lambda: True},
                            )
                            outcome = service.executors.get(action_name)(
                                config, context, threading.Event())
                            self.assertTrue(outcome.has_result)
                            self.assertFalse(outcome.result["confirmed"])
                            self.assertTrue(outcome.result["outcome_unknown"])
                            self.assertFalse(context.lookup(updated_name).value)
                            self.assertTrue(context.lookup(unknown_name).value)
                        finally:
                            service.shutdown()

    def test_twitch_branded_content_update_publishes_explicit_state(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls=[]
            service=NativeActionService(ActionDefinitionStore(Path(directory)/"actions.json"),ActionExecutionHistoryStore(Path(directory)/"history.json"),
                twitch_channel_branded_content_update=lambda bid,enabled: calls.append((bid,enabled)) or True)
            try:
                context=ExecutionContext(arguments={"channel_id":"123"},metadata={"_native_action_safety_check":lambda:True})
                outcome=service.executors.get("twitch.channel.set_branded_content")({"enabled":False},context,threading.Event())
                self.assertEqual(outcome.result,{"confirmed":True,"broadcaster_id":"123","is_branded_content":False,"outcome_unknown":False})
                self.assertTrue(context.variables.lookup("twitchBrandedContentUpdated").value)
                self.assertEqual(calls,[("123",False)])
            finally: service.shutdown()

    def test_twitch_content_classification_response_cannot_override_confirmation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_content_classification_labels_update=lambda bid, labels: True,
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.set_content_classification_labels")(
                    {"labels": {"Profanity": True}}, context, threading.Event(),
                )
                self.assertTrue(outcome.result["confirmed"])
                self.assertEqual(outcome.result["broadcaster_id"], "123")
                self.assertFalse(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchContentClassificationLabelsUpdated").value)
                self.assertFalse(context.variables.lookup("twitchContentClassificationLabelsOutcomeUnknown").value)
            finally:
                service.shutdown()

    def test_content_classification_update_requires_explicit_transport_acknowledgement(self):
        from action_execution import ExecutionContext
        for acknowledgement in (None, False, {}, {"confirmed": True}):
            with self.subTest(acknowledgement=acknowledgement):
                with tempfile.TemporaryDirectory() as directory:
                    service = NativeActionService(
                        ActionDefinitionStore(Path(directory) / "actions.json"),
                        ActionExecutionHistoryStore(Path(directory) / "history.json"),
                        twitch_content_classification_labels_update=lambda *args, value=acknowledgement: value,
                    )
                    try:
                        context = ExecutionContext(
                            arguments={"channel_id": "123"},
                            metadata={"_native_action_safety_check": lambda: True},
                        )
                        outcome = service.executors.get("twitch.channel.set_content_classification_labels")(
                            {"labels": {"Profanity": True}}, context, threading.Event(),
                        )
                        self.assertTrue(outcome.has_result)
                        self.assertFalse(outcome.result["confirmed"])
                        self.assertTrue(outcome.result["outcome_unknown"])
                        self.assertFalse(context.lookup("twitchContentClassificationLabelsUpdated").value)
                        self.assertTrue(context.lookup("twitchContentClassificationLabelsOutcomeUnknown").value)
                    finally:
                        service.shutdown()

    def test_twitch_content_classification_labels_action_publishes_confirmation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            labels = {"DrugsIntoxication": True, "Profanity": False}
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_content_classification_labels_update=lambda bid, states: calls.append((bid, states)) or True,
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.set_content_classification_labels")(
                    {"labels": labels}, context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertTrue(outcome.result["confirmed"])
                self.assertEqual(outcome.result["broadcaster_id"], "123")
                self.assertFalse(outcome.result["outcome_unknown"])
                self.assertEqual(calls, [("123", labels)])
                self.assertTrue(context.variables.lookup("twitchContentClassificationLabelsUpdated").value)
                self.assertFalse(context.variables.lookup("twitchContentClassificationLabelsOutcomeUnknown").value)
            finally:
                service.shutdown()

    def test_twitch_content_classification_labels_action_surfaces_unknown_without_retry(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            def update(bid, labels):
                calls.append((bid, labels))
                error = RuntimeError("transport interrupted")
                error.outcome_unknown = True
                raise error
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_content_classification_labels_update=update,
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.set_content_classification_labels")(
                    {"labels": {"Profanity": True}}, context, threading.Event(),
                )
                self.assertEqual(outcome.result, {"confirmed": False, "outcome_unknown": True})
                self.assertTrue(context.variables.lookup("twitchContentClassificationLabelsOutcomeUnknown").value)
                self.assertEqual(len(calls), 1)
            finally:
                service.shutdown()

    def test_twitch_channel_title_update_publishes_confirmation_and_unknown_outcomes(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_channel_title_update=lambda broadcaster, title: calls.append((broadcaster, title)) or True,
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.set_title")(
                    {"title": "Launch night"}, context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result, {
                    "confirmed": True, "broadcaster_id": "123", "title": "Launch night",
                })
                self.assertEqual(calls, [("123", "Launch night")])
                self.assertTrue(context.variables.lookup("twitchChannelTitleUpdated").value)
                self.assertFalse(context.variables.lookup("twitchChannelTitleOutcomeUnknown").value)
            finally:
                service.shutdown()


    def test_twitch_channel_title_update_requires_explicit_transport_acknowledgement(self):
        from action_execution import ExecutionContext
        for acknowledgement in (None, False, {}, {"confirmed": True}):
            with self.subTest(acknowledgement=acknowledgement), tempfile.TemporaryDirectory() as directory:
                calls = []
                service = NativeActionService(
                    ActionDefinitionStore(Path(directory) / "actions.json"),
                    ActionExecutionHistoryStore(Path(directory) / "history.json"),
                    twitch_channel_title_update=lambda *args: calls.append(args) or acknowledgement,
                )
                try:
                    context = ExecutionContext(arguments={"channel_id": "123"},
                        metadata={"_native_action_safety_check": lambda: True})
                    outcome = service.executors.get("twitch.channel.set_title")(
                        {"title": "Launch night"}, context, threading.Event())
                    self.assertTrue(outcome.has_result)
                    self.assertEqual(outcome.result, {"confirmed": False, "outcome_unknown": True})
                    self.assertTrue(context.variables.lookup("twitchChannelTitleOutcomeUnknown").value)
                    self.assertFalse(context.variables.lookup("twitchChannelTitleUpdated").value)
                    self.assertEqual(calls, [("123", "Launch night")])
                finally:
                    service.shutdown()


    def test_twitch_channel_title_update_exposes_ambiguous_result_without_retry(self):
        from action_execution import ExecutionContext
        class AmbiguousMutation(RuntimeError):
            outcome_unknown = True

        def ambiguous(_broadcaster, _title):
            raise AmbiguousMutation("remote acknowledgement unavailable")
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_channel_title_update=ambiguous,
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.set_title")(
                    {"title": "Launch night"}, context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertFalse(context.variables.lookup("twitchChannelTitleUpdated").value)
                self.assertTrue(context.variables.lookup("twitchChannelTitleOutcomeUnknown").value)
            finally:
                service.shutdown()

    def test_twitch_lookup_results_are_published_for_following_action_steps(self):
        from action_execution import ExecutionContext, StepExecutionOutcome
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_user_profile_lookup=lambda **kwargs: SimpleNamespace(
                    user_id="42", login="viewer", display_name="Viewer",
                    broadcaster_type="", description="", profile_image_url="",
                    offline_image_url="", created_at="",
                ),
            )
            try:
                context = ExecutionContext(
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.user.profile")(
                    {"login": "viewer", "variable_name": "profile"}, context, threading.Event(),
                )
                self.assertIsInstance(outcome, StepExecutionOutcome)
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result["id"], "42")
                self.assertEqual(context.variables.lookup("profileFound").value, True)
            finally:
                service.shutdown()

    def test_twitch_count_actions_clear_configured_found_flags_when_lookup_unavailable(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                context = ExecutionContext(metadata={"_native_action_safety_check": lambda: True})
                for kind, prefix in (
                    ("twitch.channel.subscriber_count", "customSubs"),
                    ("twitch.channel.follower_count", "customFollows"),
                ):
                    context.variables.set(prefix + "Found", True)
                    outcome = service.executors.get(kind)(
                        {"variable_name": prefix}, context, threading.Event(),
                    )
                    self.assertIsNotNone(outcome)
                    self.assertFalse(context.variables.lookup(prefix + "Found").value)
            finally:
                service.shutdown()

    def test_twitch_count_actions_clear_configured_found_flags_on_lookup_failure(self):
        from action_execution import ExecutionContext
        def fail(_broadcaster):
            raise LookupError("not available")
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_subscriber_count_lookup=fail,
                twitch_follower_count_lookup=fail,
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                for kind, prefix in (
                    ("twitch.channel.subscriber_count", "customSubs"),
                    ("twitch.channel.follower_count", "customFollows"),
                ):
                    context.variables.set(prefix + "Found", True)
                    outcome = service.executors.get(kind)(
                        {"variable_name": prefix}, context, threading.Event(),
                    )
                    self.assertIsNotNone(outcome)
                    self.assertFalse(context.variables.lookup(prefix + "Found").value)
            finally:
                service.shutdown()

    def test_twitch_count_actions_publish_configured_found_flags(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_subscriber_count_lookup=lambda broadcaster: 321,
                twitch_follower_count_lookup=lambda broadcaster: 654,
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                for kind, prefix in (
                    ("twitch.channel.subscriber_count", "customSubs"),
                    ("twitch.channel.follower_count", "customFollows"),
                ):
                    outcome = service.executors.get(kind)(
                        {"variable_name": prefix}, context, threading.Event(),
                    )
                    self.assertTrue(outcome.has_result)
                    self.assertEqual(outcome.result, 321 if prefix == "customSubs" else 654)
                    self.assertTrue(context.variables.lookup(prefix + "Found").value)
            finally:
                service.shutdown()


class TwitchPollTerminationActionTests(unittest.TestCase):
    def test_poll_end_publishes_confirmation_and_honors_safety(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_poll_end=lambda *args: calls.append(args) or {"poll_id": "poll-123", "broadcaster_id": "123", "status": "TERMINATED"})
            try:
                executor = service.executors.get("twitch.poll.end")
                context = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = executor({"poll_id": "poll-123"}, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result["status"], "TERMINATED")
                self.assertEqual(calls, [("123", "poll-123")])
                unsafe = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: False})
                self.assertFalse(executor({"poll_id": "poll-123"}, unsafe, threading.Event()).has_result)
                self.assertEqual(len(calls), 1)
            finally: service.shutdown()


class TwitchPollCreationActionTests(unittest.TestCase):
    def test_poll_create_publishes_confirmation_and_honors_safety(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_poll_create=lambda *args: calls.append(args) or {"poll_id": "poll-123", "broadcaster_id": "123", "title": "Choose", "status": "ACTIVE"})
            try:
                executor = service.executors.get("twitch.poll.create")
                context = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = executor({"title": "Choose", "choices": ["A", "B"], "duration_seconds": 60},
                    context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result["poll_id"], "poll-123")
                self.assertEqual(calls, [("123", "Choose", ["A", "B"], 60)])
                unsafe = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: False})
                self.assertFalse(executor({"title": "Choose", "choices": ["A", "B"]},
                    unsafe, threading.Event()).has_result)
                self.assertEqual(len(calls), 1)
            finally: service.shutdown()


class TwitchPredictionActionRuntimeTests(unittest.TestCase):
    def test_prediction_create_resolve_and_cancel_dispatch_with_verified_context(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_prediction_create=lambda *args: calls.append(("create", args)) or {"prediction_id": "prediction-1", "broadcaster_id": "123", "title": "Will it happen?", "status": "ACTIVE", "outcomes": [{"id": "yes-1"}, {"id": "no-1"}]},
                twitch_prediction_end=lambda *args: calls.append(("end", args)) or {"prediction_id": args[1], "broadcaster_id": "123", "status": "RESOLVED" if args[2] else "CANCELED"},
            )
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                created = service.executors.get("twitch.prediction.create")(
                    {"title": "Will it happen?", "outcomes": ["Yes", "No"], "prediction_window": 90},
                    context, threading.Event())
                self.assertTrue(created.has_result)
                self.assertEqual(created.result["prediction_id"], "prediction-1")
                self.assertTrue(context.variables.lookup("twitchPredictionCreated").value)

                resolved = service.executors.get("twitch.prediction.resolve")(
                    {"prediction_id": "prediction-1", "winning_outcome_id": "yes-1"},
                    context, threading.Event())
                self.assertTrue(resolved.has_result)
                self.assertEqual(resolved.result["status"], "RESOLVED")
                canceled = service.executors.get("twitch.prediction.cancel")(
                    {"prediction_id": "prediction-2", "cancel": True},
                    context, threading.Event())
                self.assertTrue(canceled.has_result)
                self.assertEqual(canceled.result["status"], "CANCELED")
                self.assertEqual(calls, [
                    ("create", ("123", "Will it happen?", ["Yes", "No"], 90)),
                    ("end", ("123", "prediction-1", "yes-1", False)),
                    ("end", ("123", "prediction-2", None, True)),
                ])
            finally:
                service.shutdown()

    def test_prediction_mutations_recheck_safety_and_reject_invalid_payloads(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_prediction_create=lambda *args: calls.append(("create", args)) or {},
                twitch_prediction_end=lambda *args: calls.append(("end", args)) or {},
            )
            try:
                denied = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: False})
                self.assertFalse(service.executors.get("twitch.prediction.create")(
                    {"title": "Question", "outcomes": ["A", "B"]}, denied, threading.Event()).has_result)
                self.assertFalse(service.executors.get("twitch.prediction.resolve")(
                    {"prediction_id": "p1", "winning_outcome_id": "o1"}, denied, threading.Event()).has_result)
                safe = ExecutionContext(arguments={"broadcaster_id": "not-numeric"},
                    metadata={"_native_action_safety_check": lambda: True})
                self.assertFalse(service.executors.get("twitch.prediction.create")(
                    {"title": "Question", "outcomes": ["A", "B"]}, safe, threading.Event()).has_result)
                self.assertFalse(service.executors.get("twitch.prediction.cancel")(
                    {"prediction_id": "p1", "cancel": True}, safe, threading.Event()).has_result)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()

    def test_prediction_ambiguous_mutation_is_exposed_without_retry(self):
        from action_execution import ExecutionContext
        class UnknownOutcome(RuntimeError):
            outcome_unknown = True
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            def create(*args):
                calls.append(args)
                raise UnknownOutcome("transport lost")
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_prediction_create=create,
            )
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.prediction.create")(
                    {"title": "Question", "outcomes": ["A", "B"]}, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchPredictionOutcomeUnknown").value)
                self.assertEqual(len(calls), 1)
            finally:
                service.shutdown()


    def test_poll_mutations_reject_unverified_acknowledgements_as_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_poll_create=lambda *args: calls.append("create") or {"poll_id": "p1"},
                twitch_poll_end=lambda *args: calls.append("end") or {"poll_id": "wrong", "broadcaster_id": "123", "status": "TERMINATED"})
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                created = service.executors.get("twitch.poll.create")(
                    {"title": "Choose", "choices": ["A", "B"]}, context, threading.Event())
                self.assertTrue(created.has_result)
                self.assertTrue(created.result["outcome_unknown"])
                self.assertFalse(context.variables.lookup("twitchPollCreated").value)
                ended = service.executors.get("twitch.poll.end")(
                    {"poll_id": "p1"}, context, threading.Event())
                self.assertTrue(ended.result["outcome_unknown"])
                self.assertFalse(context.variables.lookup("twitchPollEnded").value)
                self.assertEqual(calls, ["create", "end"])
            finally:
                service.shutdown()

    def test_prediction_mutations_reject_unverified_acknowledgements_as_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_prediction_create=lambda *args: calls.append("create") or {"id": "p1"},
                twitch_prediction_end=lambda *args: calls.append("end") or {"prediction_id": "wrong", "broadcaster_id": "123", "status": "RESOLVED"})
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                created = service.executors.get("twitch.prediction.create")(
                    {"title": "Question", "outcomes": ["A", "B"]}, context, threading.Event())
                self.assertTrue(created.result["outcome_unknown"])
                self.assertFalse(context.variables.lookup("twitchPredictionCreated").value)
                ended = service.executors.get("twitch.prediction.resolve")(
                    {"prediction_id": "p1", "winning_outcome_id": "a1"}, context, threading.Event())
                self.assertTrue(ended.result["outcome_unknown"])
                self.assertFalse(context.variables.lookup("twitchPredictionEnded").value)
                self.assertEqual(calls, ["create", "end"])
            finally:
                service.shutdown()


    def test_poll_and_prediction_creation_reject_unsafe_resource_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_poll_create=lambda *args: {
                    "poll_id": "poll\n123", "broadcaster_id": "123",
                    "title": "Choose", "status": "ACTIVE"},
                twitch_prediction_create=lambda *args: {
                    "prediction_id": "prediction/123", "broadcaster_id": "123",
                    "title": "Question", "status": "ACTIVE",
                    "outcomes": [{"id": "yes"}, {"id": "no"}]},
            )
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                poll = service.executors.get("twitch.poll.create")(
                    {"title": "Choose", "choices": ["A", "B"]}, context, threading.Event())
                self.assertTrue(poll.result["outcome_unknown"])
                self.assertFalse(context.variables.lookup("twitchPollCreated").value)
                prediction = service.executors.get("twitch.prediction.create")(
                    {"title": "Question", "outcomes": ["Yes", "No"]}, context, threading.Event())
                self.assertTrue(prediction.result["outcome_unknown"])
                self.assertFalse(context.variables.lookup("twitchPredictionCreated").value)
            finally:
                service.shutdown()


    def test_poll_and_prediction_end_reject_unsafe_ids_before_dispatch(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_poll_end=lambda *args: calls.append(("poll", args)) or {},
                twitch_prediction_end=lambda *args: calls.append(("prediction", args)) or {},
            )
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                poll = service.executors.get("twitch.poll.end")(
                    {"poll_id": "poll/123"}, context, threading.Event())
                prediction = service.executors.get("twitch.prediction.resolve")(
                    {"prediction_id": "prediction\n123", "winning_outcome_id": "yes"},
                    context, threading.Event())
                self.assertFalse(poll.has_result)
                self.assertFalse(prediction.has_result)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()



class TwitchChatDeletionActionTests(unittest.TestCase):
    def test_chat_deletion_requires_runtime_identity_and_rechecks_safety(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_chat_message_delete=lambda *args: (
                    calls.append(args) or DeliveryResult("twitch", "twitch", "sent")
                ),
            )
            try:
                executor = service.executors.get("twitch.chat.message.delete")
                safe = lambda: True
                context = ExecutionContext(
                    arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    metadata={"_native_action_safety_check": safe},
                )
                outcome = executor({"message_id": "3003"}, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result["operation"], "chat_message_delete")
                self.assertEqual(outcome.result["messageId"], "3003")
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0][:3], ("1001", "2002", "3003"))
                self.assertTrue(calls[0][3]())

                calls.clear()
                denied = executor(
                    {"message_id": "3003"},
                    ExecutionContext(
                        arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                        metadata={"_native_action_safety_check": lambda: False},
                    ),
                    threading.Event(),
                )
                self.assertFalse(denied.has_result)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()

    def test_chat_deletion_rejects_invalid_message_id_and_cancelled_execution(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_chat_message_delete=lambda *args: calls.append(args),
            )
            try:
                executor = service.executors.get("twitch.chat.message.delete")
                context = ExecutionContext(
                    arguments={"broadcaster_id": "1001"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                self.assertFalse(executor(
                    {"message_id": "bad-id"}, context, threading.Event(),
                ).has_result)
                cancelled = threading.Event()
                cancelled.set()
                self.assertFalse(executor(
                    {"message_id": "3003"}, context, cancelled,
                ).has_result)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()

class TwitchSlowModeActionTests(unittest.TestCase):
    def test_slow_mode_action_validates_and_rechecks_safety(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_chat_slow_mode_update=lambda *args: calls.append(args) or DeliveryResult("twitch", "twitch", "sent"),
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                executor = service.executors.get("twitch.chat.slow_mode.set")
                result = executor({"enabled": True, "wait_time": 20}, context, threading.Event())
                self.assertTrue(result.has_result)
                self.assertEqual(calls[0][:4], ("1001", "2002", True, 20))
                self.assertTrue(calls[0][4]())
                self.assertEqual(result.result["operation"], "chat_slow_mode")
                self.assertFalse(executor({"enabled": "true"}, context, threading.Event()).has_result)
            finally:
                service.shutdown()


class TwitchChatModeActionTests(unittest.TestCase):
    def test_follower_and_subscriber_mode_actions_dispatch_validated_values(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_chat_mode_update=lambda *args: calls.append(args) or DeliveryResult("twitch", "twitch", "sent"),
                twitch_blocked_term_update=lambda *args: calls.append(args) or DeliveryResult("twitch", "twitch", "sent"),
                twitch_automod_settings_update=lambda *args: calls.append(args) or DeliveryResult("twitch", "twitch", "sent"))
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    metadata={"_native_action_safety_check": lambda: True})
                follower = service.executors.get("twitch.chat.follower_mode.set")
                subscriber = service.executors.get("twitch.chat.subscriber_mode.set")
                self.assertTrue(follower({"enabled": True, "duration": 30}, context, threading.Event()).has_result)
                self.assertTrue(subscriber({"enabled": True}, context, threading.Event()).has_result)
                self.assertEqual(calls[0][2:5], ("follower", True, 30))
                self.assertEqual(calls[1][2:5], ("subscriber", True, 0))
                self.assertFalse(follower({"enabled": True, "duration": 129601}, context, threading.Event()).has_result)
                emote = service.executors.get("twitch.chat.emote_mode.set")
                unique = service.executors.get("twitch.chat.unique_chat_mode.set")
                self.assertTrue(emote({"enabled": True}, context, threading.Event()).has_result)
                self.assertTrue(unique({"enabled": False}, context, threading.Event()).has_result)
                self.assertEqual(calls[2][2:5], ("emote", True, 0))
                self.assertEqual(calls[3][2:5], ("unique_chat", False, 0))
                delay = service.executors.get("twitch.chat.non_moderator_delay.set")
                self.assertTrue(delay({"enabled": True, "duration": 6}, context, threading.Event()).has_result)
                self.assertEqual(calls[4][2:5], ("non_moderator_delay", True, 6))
                self.assertFalse(delay({"enabled": True, "duration": 3}, context, threading.Event()).has_result)
                shield = service.executors.get("twitch.shield_mode.set")
                self.assertTrue(shield({"enabled": True}, context, threading.Event()).has_result)
                self.assertEqual(calls[5][2:5], ("shield_mode", True, 0))
                automod = service.executors.get("twitch.moderation.automod_settings.set")
                self.assertTrue(automod({"settings": {"overall_level": 3}}, context, threading.Event()).has_result)
                self.assertEqual(calls[6][2], {"overall_level": 3})
                blocked = service.executors.get("twitch.moderation.blocked_term.add")
                self.assertTrue(blocked({"term": "bad phrase"}, context, threading.Event()).has_result)
                self.assertEqual(calls[7][2:4], ("add", "bad phrase"))
                self.assertFalse(automod({"settings": {"overall_level": 5}}, context, threading.Event()).has_result)
            finally:
                service.shutdown()


class TwitchAnnouncementActionTests(unittest.TestCase):
    def test_announcement_action_interpolates_and_rechecks_safety(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_chat_announcement_send=lambda *args: (
                    calls.append(args) or DeliveryResult("twitch", "twitch", "sent")
                ),
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    variables={"eventName": "Raiders"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.chat.announcement.send")(
                    {"message": "Welcome ${eventName}!", "color": "blue"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(calls[0][:4], ("1001", "2002", "Welcome Raiders!", "blue"))
                self.assertTrue(calls[0][4]())
                self.assertEqual(outcome.result["operation"], "chat_announcement")
            finally:
                service.shutdown()

    def test_announcement_action_rejects_bad_color_and_cancelled_execution(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_chat_announcement_send=lambda *args: calls.append(args),
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                executor = service.executors.get("twitch.chat.announcement.send")
                self.assertFalse(executor(
                    {"message": "Hello", "color": "rainbow"}, context, threading.Event(),
                ).has_result)
                cancelled = threading.Event()
                cancelled.set()
                self.assertFalse(executor(
                    {"message": "Hello"}, context, cancelled,
                ).has_result)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()


class TwitchRaidActionTests(unittest.TestCase):
    def test_raid_action_uses_explicit_target_and_rechecks_safety(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_raid_create=lambda *args: (
                    calls.append(args) or DeliveryResult("twitch", "twitch", "sent", delivery_id="raid-1")
                ),
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "1001"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.raid.create")(
                    {"user_id": "3003"}, context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(calls[0][:2], ("1001", "3003"))
                self.assertTrue(calls[0][2]())
                self.assertEqual(outcome.result["operation"], "raid")
                self.assertEqual(outcome.result["targetUserId"], "3003")
            finally:
                service.shutdown()

    def test_raid_cancel_action_requires_broadcaster_and_safety_and_returns_result(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_raid_cancel=lambda *args: calls.append(args) or DeliveryResult("twitch", "twitch", "sent"))
            try:
                executor = service.executors.get("twitch.raid.cancel")
                context = ExecutionContext(arguments={"broadcaster_id": "1001"}, metadata={"_native_action_safety_check": lambda: True})
                outcome = executor({}, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertEqual(calls[0][0], "1001")
                self.assertTrue(calls[0][1]())
                unsafe = ExecutionContext(arguments={"broadcaster_id": "1001"}, metadata={"_native_action_safety_check": lambda: False})
                self.assertFalse(executor({}, unsafe, threading.Event()).has_result)
                self.assertEqual(len(calls), 1)
            finally: service.shutdown()


    def test_raid_action_rejects_self_target_cancelled_or_unsafe_execution(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_raid_create=lambda *args: calls.append(args),
            )
            try:
                executor = service.executors.get("twitch.raid.create")
                context = ExecutionContext(
                    arguments={"broadcaster_id": "1001"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                self.assertFalse(executor({"user_id": "1001"}, context, threading.Event()).has_result)
                unsafe = ExecutionContext(
                    arguments={"broadcaster_id": "1001"},
                    metadata={"_native_action_safety_check": lambda: False},
                )
                self.assertFalse(executor({"user_id": "3003"}, unsafe, threading.Event()).has_result)
                cancelled = threading.Event()
                cancelled.set()
                self.assertFalse(executor({"user_id": "3003"}, context, cancelled).has_result)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()


class MembershipGroupContainsActionTests(unittest.TestCase):
    def test_contains_queries_verified_invoking_identity_and_publishes_result(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                group = service.membership_group_store.create_group("Regulars")
                member = {"provider":"twitch","platform":"twitch",
                    "account_id":"broadcaster-1","user_id":"viewer-7"}
                service.membership_group_store.add_member(group["id"], member)
                context = ExecutionContext(
                    arguments={"actor_identity":{"provider":"twitch","platform":"twitch",
                        "account_id":"broadcaster-1","actor_id":"viewer-7",
                        "key":"twitch:twitch:broadcaster-1:viewer-7"}},
                )
                outcome = service.executors.get("membership.group.contains")(
                    {"group_id":group["id"]}, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertTrue(outcome.result["contains"])
                self.assertTrue(context.lookup("membershipGroupContains").value)
                absent = ExecutionContext(arguments={"actor_identity":{
                    "provider":"twitch","platform":"twitch","account_id":"broadcaster-1","actor_id":"viewer-8",
                    "key":"twitch:twitch:broadcaster-1:viewer-8"}})
                result = service.executors.get("membership.group.contains")(
                    {"group_id":group["id"]}, absent, threading.Event())
                self.assertFalse(result.result["contains"])
                self.assertFalse(absent.lookup("membershipGroupContains").value)
            finally:
                service.shutdown()

    def test_twitch_action_delivery_requires_broadcaster_account_binding(self):
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                for account_id in (None, "another-account"):
                    event = NormalizedEvent(
                        provider="twitch", platform="twitch", event_type="channel.follow",
                        channel_id="broadcaster-1", account_id=account_id,
                        actor_id="viewer-7", occurred_at=None,
                        delivery_id="unbound-action-delivery", data={},
                    )
                    with self.subTest(account_id=account_id):
                        with self.assertRaisesRegex(ValueError, "not bound to its broadcaster account"):
                            service.dispatch_event(event, safety_check=lambda: True)
            finally:
                service.shutdown()

    def test_dispatch_event_carries_verified_viewer_identity_into_membership_resolver(self):
        from provider_contracts import NormalizedEvent
        with tempfile.TemporaryDirectory() as directory:
            store = ActionDefinitionStore(Path(directory) / "actions.json")
            service = NativeActionService(
                store, ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                item = definition()
                item["triggers"] = [{"id": "follow", "type": "channel.follow",
                                     "enabled": True, "config": {}}]
                item["subactions"] = [{
                    "id": "membership-condition", "type": "condition",
                    "enabled": True, "name": "Viewer is a Regular",
                    "config": {
                        "source": "membership_group", "group_id": "pending",
                        "operator": "is_member",
                    },
                    "children": [{
                        "id": "member-delay", "type": "delay", "enabled": True,
                        "name": "Member branch", "config": {"milliseconds": 1},
                    }],
                }]
                store.save(item, 0)
                group = service.membership_group_store.create_group("Regulars")
                item["subactions"][0]["config"]["group_id"] = group["id"]
                store.save(item, 1)
                service.membership_group_store.add_member(group["id"], {
                    "provider": "twitch", "platform": "twitch",
                    "account_id": "1001", "user_id": "2002",
                })
                submitted = {}
                def capture(action, *, safety_check, context, idempotency_key=None, source_event_type=None):
                    submitted["context"] = context
                    submitted["source_event_type"] = source_event_type
                    return "captured-job"
                service._submit_definition = capture
                event = NormalizedEvent(
                    provider="twitch", platform="twitch", event_type="channel.follow",
                    channel_id="1001", account_id="1001",
                    actor_id="2002", occurred_at="2026-12-29T12:00:00Z",
                    delivery_id="membership-identity-dispatch",
                    data={
                        "broadcaster_user_id": "1001",
                        "broadcaster_user_login": "broadcaster",
                        "broadcaster_user_name": "Broadcaster",
                        "user_id": "2002",
                        "user_login": "viewer",
                        "user_name": "Viewer",
                        "followed_at": "2026-12-29T12:00:00Z",
                    },
                )
                self.assertEqual(service.dispatch_event(event, safety_check=lambda: True), ["captured-job"])
                self.assertEqual(submitted["source_event_type"], "channel.follow")
                context = submitted["context"]
                self.assertEqual(context.lookup("actor_identity").value, {
                    "provider": "twitch", "platform": "twitch",
                    "account_id": "1001", "actor_id": "2002",
                    "key": '["twitch","twitch","1001","2002"]',
                })
                # _submit_definition enriches a copied context after this test's
                # capture seam. Exercise the same resolver injection explicitly
                # rather than expecting pre-submit metadata to contain it.
                execution_context = ExecutionContext(
                    arguments=context.arguments,
                    variables=context.variables,
                    metadata={
                        **context.metadata,
                        "_native_action_membership_group_resolver": service.membership_group_resolver,
                    },
                )
                resolver = execution_context.metadata["_native_action_membership_group_resolver"]
                self.assertTrue(resolver(group["id"], execution_context.arguments.snapshot()))
                execution = service.engine.execute(item, context=execution_context)
                self.assertEqual(execution.status.value, "completed", execution.error)
            finally:
                service.shutdown()

    def test_condition_resolver_uses_default_store_and_verified_actor_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                group = service.membership_group_store.create_group("Regulars")
                service.membership_group_store.add_member(group["id"], {
                    "provider": "twitch", "platform": "twitch",
                    "account_id": "broadcaster-1", "user_id": "viewer-7",
                })
                identity = {
                    "provider": "twitch", "platform": "twitch",
                    "account_id": "broadcaster-1", "actor_id": "viewer-7",
                    "key": '["twitch","twitch","broadcaster-1","viewer-7"]',
                }
                self.assertTrue(service.membership_group_resolver(group["id"], {"actor_identity": identity}))
                other_account = {**identity, "account_id": "broadcaster-2"}
                other_account["key"] = '["twitch","twitch","broadcaster-2","viewer-7"]'
                self.assertFalse(service.membership_group_resolver(group["id"], {"actor_identity": other_account}))
                other_user = {**identity, "actor_id": "viewer-8"}
                other_user["key"] = '["twitch","twitch","broadcaster-1","viewer-8"]'
                self.assertFalse(service.membership_group_resolver(group["id"], {"actor_identity": other_user}))
                with self.assertRaisesRegex(ValueError, "verified viewer identity"):
                    service.membership_group_resolver(group["id"], {"actor_id": "viewer-7"})
            finally:
                service.shutdown()

    def test_membership_condition_rejects_noncanonical_or_unsafe_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                group = service.membership_group_store.create_group("Regulars")
                valid = {
                    "provider": "twitch", "platform": "twitch",
                    "account_id": "broadcaster-1", "actor_id": "viewer-7",
                    "key": '["twitch","twitch","broadcaster-1","viewer-7"]',
                }
                invalid = [
                    {**valid, "key": '["twitch","twitch","other-account","viewer-7"]'},
                    {**valid, "actor_id": "viewer-8"},
                    {**valid, "provider": "twitch\n"},
                    {**valid, "actor_id": "x" * 257,
                     "key": json.dumps(["twitch", "twitch", "broadcaster-1", "x" * 257], separators=(",", ":"))},
                ]
                for identity in invalid:
                    with self.subTest(identity=identity):
                        with self.assertRaisesRegex(ValueError, "verified viewer identity"):
                            service.membership_group_resolver(group["id"], {"actor_identity": identity})
            finally:
                service.shutdown()

    def test_contains_rejects_unverified_identity(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
            )
            try:
                group = service.membership_group_store.create_group("Regulars")
                context = ExecutionContext(arguments={"actor_id":"forged"})
                result = service.executors.get("membership.group.contains")(
                    {"group_id":group["id"]}, context, threading.Event())
                self.assertFalse(result.has_result)
                self.assertIn("verified", result.error)
            finally:
                service.shutdown()


class TwitchStreamScheduleActionTests(unittest.TestCase):
    def test_schedule_action_forwards_cursor_and_publishes_page_outputs(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            page = {"segments": [{"id": "segment-1", "title": "Next stream"}], "cursor": "next-page"}
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_stream_schedule_lookup=lambda broadcaster_id, cursor: calls.append(
                    (broadcaster_id, cursor)
                ) or page,
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123", "pageCursor": "opaque-page"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.schedule")(
                    {"cursor": "${pageCursor}", "variable_name": "pageSchedule"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result, page)
                self.assertEqual(calls, [("123", "opaque-page")])
                self.assertEqual(context.lookup("pageSchedule").value, page)
                self.assertEqual(context.lookup("pageScheduleSegments").value, page["segments"])
                self.assertEqual(context.lookup("pageScheduleCount").value, 1)
                self.assertTrue(context.lookup("pageScheduleFound").value)
                self.assertEqual(context.lookup("pageScheduleCursor").value, "next-page")
                self.assertEqual(context.lookup("twitchScheduleCursor").value, "next-page")
            finally:
                service.shutdown()

    def test_schedule_action_fails_closed_when_safety_is_denied(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_stream_schedule_lookup=lambda *args: calls.append(args) or {"segments": [], "cursor": None},
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: False},
                )
                outcome = service.executors.get("twitch.channel.schedule")(
                    {}, context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()


class TwitchChannelTagsActionTests(unittest.TestCase):
    def test_tag_action_interpolates_values_and_publishes_confirmation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_channel_tags_update=lambda bid, tags: calls.append((bid, tags)) or True,
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123", "firstTag": "English"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.set_tags")(
                    {"tags": ["${firstTag}", "Cozy"]}, context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result, {
                    "confirmed": True, "broadcaster_id": "123", "tags": ["English", "Cozy"], "outcome_unknown": False,
                })
                self.assertEqual(calls, [("123", ["English", "Cozy"])])
                self.assertTrue(context.lookup("twitchChannelTagsUpdated").value)
                self.assertFalse(context.lookup("twitchChannelTagsOutcomeUnknown").value)
            finally:
                service.shutdown()

    def test_channel_language_action_interpolates_and_reports_success(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_channel_language_update=lambda bid, language: calls.append((bid, language)) or True,
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123", "lang": "en"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.channel.set_language")(
                    {"language": "${lang}"}, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result, {"confirmed": True, "broadcaster_id": "123", "language": "en", "outcome_unknown": False})
                self.assertEqual(calls, [("123", "en")])
                self.assertTrue(context.lookup("twitchChannelLanguageUpdated").value)
                self.assertFalse(context.lookup("twitchChannelLanguageOutcomeUnknown").value)
            finally:
                service.shutdown()

    def test_channel_language_action_fails_closed_and_suppresses_ambiguous_retry(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_channel_language_update=lambda *args: calls.append(args),
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: False})
                result = service.executors.get("twitch.channel.set_language")(
                    {"language": "en"}, context, threading.Event())
                self.assertFalse(result.has_result)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()

        class UnknownOutcome(RuntimeError):
            outcome_unknown = True
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_channel_language_update=lambda *args: (_ for _ in ()).throw(UnknownOutcome()),
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                result = service.executors.get("twitch.channel.set_language")(
                    {"language": "en"}, context, threading.Event())
                self.assertTrue(result.has_result)
                self.assertTrue(result.result["outcome_unknown"])
                self.assertTrue(context.lookup("twitchChannelLanguageOutcomeUnknown").value)
                self.assertFalse(context.lookup("twitchChannelLanguageUpdated").value)
            finally:
                service.shutdown()

    def test_tag_action_fails_closed_and_reports_ambiguous_outcome(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_channel_tags_update=lambda *args: calls.append(args),
            )
            try:
                denied = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: False})
                result = service.executors.get("twitch.channel.set_tags")(
                    {"tags": ["English"]}, denied, threading.Event())
                self.assertFalse(result.has_result)
                self.assertEqual(calls, [])
                self.assertFalse(denied.lookup("twitchChannelTagsUpdated").value)
            finally:
                service.shutdown()

        class UnknownOutcome(RuntimeError):
            outcome_unknown = True
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_channel_tags_update=lambda *args: (_ for _ in ()).throw(UnknownOutcome()),
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                result = service.executors.get("twitch.channel.set_tags")(
                    {"tags": ["English"]}, context, threading.Event())
                self.assertTrue(result.has_result)
                self.assertTrue(result.result["outcome_unknown"])
                self.assertTrue(context.lookup("twitchChannelTagsOutcomeUnknown").value)
                self.assertFalse(context.lookup("twitchChannelTagsUpdated").value)
            finally:
                service.shutdown()


class TwitchChannelPointsActionServiceTests(unittest.TestCase):
    def test_reward_lookup_publishes_rewards_and_count(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_custom_rewards_lookup=lambda broadcaster, **kwargs: (
                    calls.append((broadcaster, kwargs)) or [{"id": "reward-1"}]),
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"})
                outcome = service.executors.get("twitch.channel_points.rewards.get")(
                    {"manageable_only": True, "variable_name": "rewards"}, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertEqual(calls, [("123", {"only_manageable_rewards": True})])
                self.assertEqual(context.variables.lookup("rewards").value, [{"id": "reward-1"}])
                self.assertEqual(context.variables.lookup("rewardsCount").value, 1)
            finally:
                service.shutdown()

    def test_redemption_lookup_publishes_page_and_cursor(self):
        from action_execution import ExecutionContext
        calls = []
        page = {"redemptions": [{"id": "redemption-1"}], "next_cursor": "next-page"}
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: calls.append((args, kwargs)) or page,
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"})
                outcome = service.executors.get("twitch.channel_points.redemptions.get")(
                    {"reward_id": "reward-1", "status": "UNFULFILLED", "first": 20,
                     "after": "cursor-in", "variable_name": "history"},
                    context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertEqual(calls, [(("123", "reward-1"), {
                    "status": "UNFULFILLED", "first": 20, "after": "cursor-in"})])
                self.assertEqual(context.variables.lookup("history").value, page["redemptions"])
                self.assertEqual(context.variables.lookup("historyCount").value, 1)
                self.assertEqual(context.variables.lookup("historyNextCursor").value, "next-page")
            finally:
                service.shutdown()

    def test_redemption_lookup_interpolates_exact_id_from_redemption_trigger_context(self):
        from action_execution import ExecutionContext
        calls = []
        page = {"redemptions": [{
            "id": "redemption-1", "reward_id": "reward-1", "status": "FULFILLED",
        }], "next_cursor": None}
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: calls.append((args, kwargs)) or page,
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123", "redemptionId": "redemption-1"},
                )
                outcome = service.executors.get("twitch.channel_points.redemptions.get")(
                    {"reward_id": "reward-1", "redemption_id": "${redemptionId}"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(calls, [(("123", "reward-1"), {
                    "status": None, "first": 50, "after": None,
                    "redemption_id": "redemption-1",
                })])
                self.assertTrue(context.variables.lookup("twitchRedemptionsFound").value)
                self.assertEqual(
                    context.variables.lookup("twitchRedemptionsRedemption").value,
                    page["redemptions"][0],
                )
            finally:
                service.shutdown()

    def test_interpolated_redemption_identity_is_validated_before_provider_call(self):
        from action_execution import ExecutionContext
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: calls.append((args, kwargs)),
            )
            try:
                context = ExecutionContext(arguments={
                    "channel_id": "123", "redemptionId": "bad\nidentity",
                })
                outcome = service.executors.get("twitch.channel_points.redemptions.get")(
                    {"reward_id": "reward-1", "redemption_id": "${redemptionId}"},
                    context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()

    def test_redemption_lookup_rejects_oversized_or_malformed_provider_pages(self):
        from action_execution import ExecutionContext
        invalid_pages = [
            {"redemptions": [{"id": "1"}, {"id": "2"}], "next_cursor": None},
            {"redemptions": ["not-an-object"], "next_cursor": None},
            {"redemptions": [], "next_cursor": "x" * 513},
        ]
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: invalid_pages.pop(0),
            )
            try:
                for _ in range(3):
                    context = ExecutionContext(arguments={"channel_id": "123"})
                    outcome = service.executors.get("twitch.channel_points.redemptions.get")(
                        {"reward_id": "reward-1", "first": 1},
                        context, threading.Event(),
                    )
                    self.assertFalse(outcome.has_result)
                    self.assertIsNone(context.variables.lookup("twitchRedemptions").value)
            finally:
                service.shutdown()

    def test_redemption_lookup_rejects_malformed_provider_page(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: {"redemptions": "bad"},
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"})
                outcome = service.executors.get("twitch.channel_points.redemptions.get")(
                    {"reward_id": "reward-1"}, context, threading.Event())
                self.assertFalse(outcome.has_result)
            finally:
                service.shutdown()

    def test_reward_update_requires_safety_and_publishes_confirmation(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_custom_reward_update=lambda *args: calls.append(args) or {"id": "reward-1"},
            )
            try:
                executor = service.executors.get("twitch.channel_points.reward.update")
                denied = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: False})
                self.assertFalse(executor({"reward_id": "reward-1", "updates": {"cost": 250}},
                    denied, threading.Event()).has_result)
                self.assertEqual(calls, [])
                allowed = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                allowed.variables.set("twitchCustomRewardOutcomeUnknown", True)
                outcome = executor({"reward_id": "reward-1", "updates": {"cost": 250}},
                    allowed, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertTrue(allowed.variables.lookup("twitchCustomRewardUpdated").value)
                self.assertFalse(allowed.variables.lookup("twitchCustomRewardOutcomeUnknown").value)
                self.assertEqual(calls, [("123", "reward-1", {"cost": 250})])
            finally:
                service.shutdown()

    def test_redemption_unknown_outcome_is_reported_without_retry(self):
        from action_execution import ExecutionContext
        class UnknownOutcome(RuntimeError):
            outcome_unknown = True
        calls = []
        def update(*args):
            calls.append(args)
            raise UnknownOutcome("acknowledgement lost")
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemption_update=update,
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.channel_points.redemption.update")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
                    context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchRedemptionOutcomeUnknown").value)
                self.assertEqual(len(calls), 1)
            finally:
                service.shutdown()

    def test_redemption_success_clears_previous_unknown_outcome(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemption_update=lambda *args: {"confirmed": True, "redemption_id": "redemption-1", "reward_id": "reward-1", "state_current": True, "status": "FULFILLED"},
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                context.variables.set("twitchRedemptionOutcomeUnknown", True)
                outcome = service.executors.get("twitch.channel_points.redemption.update")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
                    context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertFalse(context.variables.lookup("twitchRedemptionOutcomeUnknown").value)
                self.assertTrue(context.variables.lookup("twitchRedemptionUpdated").value)
            finally:
                service.shutdown()

    def test_reward_create_requires_safety_and_publishes_reward_id(self):
        from action_execution import ExecutionContext
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_custom_reward_create=lambda *args: calls.append(args) or {"id": "123456", "title": "Bonus"},
            )
            try:
                executor = service.executors.get("twitch.channel_points.reward.create")
                denied = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: False})
                self.assertFalse(executor({"reward": {"title": "Bonus", "cost": 100}}, denied,
                    threading.Event()).has_result)
                self.assertEqual(calls, [])
                allowed = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = executor({"reward": {"title": "Bonus", "cost": 100},
                    "variable_name": "newReward"}, allowed, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertTrue(allowed.variables.lookup("newRewardId").found)
                self.assertEqual(allowed.variables.lookup("newRewardId").value, "123456")
                self.assertEqual(calls, [("123", {"title": "Bonus", "cost": 100})])
            finally:
                service.shutdown()

    def test_reward_create_unknown_outcome_is_not_retried(self):
        from action_execution import ExecutionContext
        class UnknownOutcome(RuntimeError):
            outcome_unknown = True
        calls = []
        def create(*args):
            calls.append(args)
            raise UnknownOutcome("acknowledgement lost")
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_custom_reward_create=create,
            )
            try:
                context = ExecutionContext(arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.channel_points.reward.create")(
                    {"reward": {"title": "Bonus", "cost": 100}}, context, threading.Event())
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchCustomRewardCreateOutcomeUnknown").value)
                self.assertEqual(len(calls), 1)
            finally:
                service.shutdown()


    def test_reward_delete_requires_safety_and_publishes_confirmation(self):
        from action_execution import ExecutionContext
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_custom_reward_delete=lambda *args: calls.append(args) or True,
            )
            try:
                denied = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: False})
                outcome = service.executors.get("twitch.channel_points.reward.delete")(
                    {"reward_id": "reward-1"}, denied, threading.Event())
                self.assertFalse(outcome.has_result)
                self.assertEqual(calls, [])
                allowed = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.channel_points.reward.delete")(
                    {"reward_id": "reward-1"}, allowed, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertTrue(allowed.variables.lookup("twitchCustomRewardDeleted").value)
                self.assertEqual(calls, [("123", "reward-1")])
            finally:
                service.shutdown()

    def test_reward_delete_marks_transport_timeout_as_unknown_without_retry(self):
        from action_execution import ExecutionContext
        calls = []
        def delete(*args):
            calls.append(args)
            error = RuntimeError("transport response lost")
            error.outcome_unknown = True
            raise error
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_custom_reward_delete=delete,
            )
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True})
                outcome = service.executors.get("twitch.channel_points.reward.delete")(
                    {"reward_id": "reward-1"}, context, threading.Event())
                self.assertTrue(outcome.has_result)
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchCustomRewardDeleteOutcomeUnknown").value)
                self.assertEqual(len(calls), 1)
            finally:
                service.shutdown()


class TwitchAutoModAndBlockedTermActionServiceTests(unittest.TestCase):
    def _service(self, directory, **callbacks):
        return NativeActionService(
            ActionDefinitionStore(Path(directory) / "actions.json"),
            ActionExecutionHistoryStore(Path(directory) / "history.json"),
            **callbacks,
        )

    def test_blocked_term_operations_require_verified_moderator_and_safety(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            service = self._service(directory,
                twitch_blocked_term_update=lambda *args: calls.append(args) or DeliveryResult("twitch", "twitch", "sent"))
            try:
                executor = service.executors.get("twitch.moderation.blocked_term.add")
                denied = ExecutionContext(arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    metadata={"_native_action_safety_check": lambda: False})
                self.assertFalse(executor({"term": "spoiler"}, denied, threading.Event()).has_result)
                missing_moderator = ExecutionContext(arguments={"broadcaster_id": "1001"},
                    metadata={"_native_action_safety_check": lambda: True})
                self.assertFalse(executor({"term": "spoiler"}, missing_moderator, threading.Event()).has_result)
                self.assertEqual(calls, [])
                allowed = ExecutionContext(arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    metadata={"_native_action_safety_check": lambda: True})
                result = executor({"term": "spoiler"}, allowed, threading.Event())
                self.assertTrue(result.has_result)
                self.assertEqual(calls[0][:4], ("1001", "2002", "add", "spoiler"))
                remove = service.executors.get("twitch.moderation.blocked_term.remove")
                self.assertTrue(remove({"term_id": "term-7"}, allowed, threading.Event()).has_result)
                self.assertEqual(calls[1][:4], ("1001", "2002", "remove", "term-7"))
            finally:
                service.shutdown()

    def test_automod_settings_and_held_message_dispatch_with_safety(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            service = self._service(directory,
                twitch_automod_settings_update=lambda *args: calls.append(("settings", args)) or DeliveryResult("twitch", "twitch", "sent"),
                twitch_automod_message_manage=lambda *args: calls.append(("message", args)) or DeliveryResult("twitch", "twitch", "sent"))
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    metadata={"_native_action_safety_check": lambda: True})
                settings = {"overall_level": 3}
                result = service.executors.get("twitch.moderation.automod_settings.set")(
                    {"settings": settings}, context, threading.Event())
                self.assertTrue(result.has_result)
                self.assertEqual(calls[0][0], "settings")
                self.assertEqual(calls[0][1][:3], ("1001", "2002", settings))
                decision = service.executors.get("twitch.moderation.automod_message.manage")(
                    {"message_id": "held-1", "decision": "DENY"}, context, threading.Event())
                self.assertTrue(decision.has_result)
                self.assertEqual(calls[1][1][:4], ("1001", "2002", "held-1", "DENY"))
                denied = ExecutionContext(arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    metadata={"_native_action_safety_check": lambda: False})
                self.assertFalse(service.executors.get("twitch.moderation.automod_message.manage")(
                    {"message_id": "held-2", "decision": "ALLOW"}, denied, threading.Event()).has_result)
                self.assertEqual(len(calls), 2)
            finally:
                service.shutdown()

    def test_automod_mutation_unknown_outcomes_are_not_retried(self):
        from action_execution import ExecutionContext
        class UnknownOutcome(RuntimeError):
            outcome_unknown = True
        calls = []
        def mutate(*args):
            calls.append(args)
            raise UnknownOutcome("acknowledgement lost")
        with tempfile.TemporaryDirectory() as directory:
            service = self._service(directory,
                twitch_automod_message_manage=mutate)
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    metadata={"_native_action_safety_check": lambda: True})
                result = service.executors.get("twitch.moderation.automod_message.manage")(
                    {"message_id": "held-1", "decision": "ALLOW"}, context, threading.Event())
                self.assertFalse(result.has_result)
                self.assertIn("outcome is unknown", result.error.lower())
                self.assertEqual(len(calls), 1)
            finally:
                service.shutdown()


    def test_invalid_moderation_payloads_are_rejected_before_callbacks(self):
        from action_execution import ExecutionContext
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            service = self._service(directory,
                twitch_blocked_term_update=lambda *args: calls.append(("term", args)),
                twitch_automod_settings_update=lambda *args: calls.append(("settings", args)),
                twitch_automod_message_manage=lambda *args: calls.append(("message", args)))
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    metadata={"_native_action_safety_check": lambda: True})
                cases = (
                    ("twitch.moderation.blocked_term.add", {"term": " "}),
                    ("twitch.moderation.blocked_term.remove", {"term_id": "x" * 501}),
                    ("twitch.moderation.automod_message.manage", {"message_id": "held", "decision": "approve"}),
                    ("twitch.moderation.automod_settings.set", {"settings": {"overall_level": True}}),
                    ("twitch.moderation.automod_settings.set", {"settings": {"swearing": 2}}),
                )
                for kind, config in cases:
                    with self.subTest(kind=kind, config=config):
                        outcome = service.executors.get(kind)(config, context, threading.Event())
                        self.assertFalse(outcome.has_result)
                        self.assertIsNotNone(outcome.error)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()

    def test_blocked_term_rechecks_safety_immediately_before_callback(self):
        from action_execution import ExecutionContext
        checks = []
        calls = []
        def safety():
            checks.append(True)
            return len(checks) == 1
        with tempfile.TemporaryDirectory() as directory:
            service = self._service(directory,
                twitch_blocked_term_update=lambda *args: calls.append(args))
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "1001", "moderator_id": "2002"},
                    metadata={"_native_action_safety_check": safety})
                outcome = service.executors.get("twitch.moderation.blocked_term.add")(
                    {"term": "spoiler"}, context, threading.Event())
                self.assertFalse(outcome.has_result)
                self.assertEqual(len(checks), 2)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()


class TwitchChatColorActionTests(unittest.TestCase):
    def test_chat_color_action_dispatches_with_live_safety_without_trigger_identity(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_chat_color_update=lambda *args: calls.append(args) or DeliveryResult("twitch", "twitch", "sent"),
            )
            try:
                context = ExecutionContext(
                    arguments={},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                executor = service.executors.get("twitch.chat.color.set")
                result = executor({"color": "hot_pink"}, context, threading.Event())
                self.assertTrue(result.has_result)
                self.assertEqual(calls[0][0], "hot_pink")
                self.assertTrue(calls[0][1]())
                self.assertEqual(result.result["operation"], "chat_color")
                self.assertEqual(result.result["color"], "hot_pink")

                denied = ExecutionContext(
                    arguments={},
                    metadata={"_native_action_safety_check": lambda: False},
                )
                self.assertFalse(executor({"color": "blue"}, denied, threading.Event()).has_result)
                self.assertFalse(executor({"color": "#ffffff"}, context, threading.Event()).has_result)
                self.assertEqual(len(calls), 1)
            finally:
                service.shutdown()

    def test_chat_color_action_marks_callback_exception_as_unknown_without_retry(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            def fail(*args):
                calls.append(args)
                raise TimeoutError("simulated uncertain transport")
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_chat_color_update=fail,
            )
            try:
                context = ExecutionContext(
                    arguments={"moderator_id": "2002"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                result = service.executors.get("twitch.chat.color.set")(
                    {"color": "blue"}, context, threading.Event(),
                )
                self.assertFalse(result.has_result)
                self.assertIn("outcome is unknown", result.error.lower())
                self.assertEqual(len(calls), 1)
            finally:
                service.shutdown()


class NativeActionPermanentModerationContextTests(unittest.TestCase):
    def test_ban_and_unban_require_an_explicit_chat_command_context(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            def moderate(operation, user_id, reason, safety):
                calls.append((operation, user_id, reason))
                return DeliveryResult("twitch", "twitch", "sent")
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                moderation_action=moderate,
            )
            try:
                cancellation = threading.Event()
                for operation in ("moderation.ban", "moderation.unban"):
                    executor = service.executors.get(operation)
                    config = {"reason": "policy violation", "operator_confirmed": True} if operation == "moderation.ban" else {}
                    for arguments in (
                        {"actor_id": "123", "event_type": "channel.follow", "matched_trigger_types": ["follow"]},
                        {"actor_id": "123", "event_type": "channel.chat.message", "matched_trigger_types": ["chat.message"]},
                    ):
                        outcome = executor(config, ExecutionContext(
                            arguments=arguments,
                            metadata={"_native_action_safety_check": lambda: True},
                        ), cancellation)
                        self.assertFalse(outcome.has_result)
                self.assertEqual(calls, [])
                for operation in ("moderation.ban", "moderation.unban"):
                    config = {"reason": "policy violation", "operator_confirmed": True} if operation == "moderation.ban" else {}
                    outcome = service.executors.get(operation)(
                        config,
                        ExecutionContext(
                            arguments={"actor_id": "123", "event_type": "channel.chat.message",
                                       "matched_trigger_types": ["chat.command"]},
                            metadata={"_native_action_safety_check": lambda: True},
                        ),
                        cancellation,
                    )
                    self.assertTrue(outcome.has_result)
                self.assertEqual([call[0] for call in calls], ["ban", "unban"])
            finally:
                service.shutdown()



    def test_channel_points_mutations_clear_stale_flags_when_cancelled(self):
        from action_execution import ExecutionContext
        cases = (
            ("twitch.channel_points.reward.update",
             {"reward_id": "reward-1", "updates": {"cost": 200}},
             ("twitchCustomRewardUpdated", "twitchCustomRewardOutcomeUnknown")),
            ("twitch.channel_points.reward.delete",
             {"reward_id": "reward-1"},
             ("twitchCustomRewardDeleted", "twitchCustomRewardDeleteOutcomeUnknown")),
            ("twitch.channel_points.reward.create",
             {"reward": {"title": "Bonus", "cost": 100}},
             ("twitchCustomRewardCreated", "twitchCustomRewardCreateOutcomeUnknown")),
            ("twitch.channel_points.redemption.update",
             {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
             ("twitchRedemptionUpdated", "twitchRedemptionOutcomeUnknown")),
        )
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_custom_reward_update=lambda *args: self.fail("cancelled update called"),
                twitch_custom_reward_delete=lambda *args: self.fail("cancelled delete called"),
                twitch_custom_reward_create=lambda *args: self.fail("cancelled create called"),
                twitch_redemption_update=lambda *args: self.fail("cancelled redemption update called"),
            )
            try:
                for action_type, config, flags in cases:
                    with self.subTest(action_type=action_type):
                        context = ExecutionContext(
                            arguments={"broadcaster_id": "123"},
                            metadata={"_native_action_safety_check": lambda: True},
                        )
                        for name in flags:
                            context.variables.set(name, True)
                        cancelled = threading.Event()
                        cancelled.set()
                        outcome = service.executors.get(action_type)(
                            config, context, cancelled
                        )
                        self.assertFalse(outcome.has_result)
                        for name in flags:
                            self.assertFalse(context.variables.lookup(name).value)
            finally:
                service.shutdown()


    def test_reward_create_malformed_acknowledgement_is_unknown_without_retry(self):
        from action_execution import ExecutionContext
        calls = []
        malformed_ids = ("", "１２３", "x" * 65, "reward-id")
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_custom_reward_create=lambda *args: (
                    calls.append(args) or {"id": malformed_ids[len(calls) - 1]}
                ),
            )
            try:
                executor = service.executors.get("twitch.channel_points.reward.create")
                for _ in malformed_ids:
                    context = ExecutionContext(
                        arguments={"broadcaster_id": "123"},
                        metadata={"_native_action_safety_check": lambda: True},
                    )
                    outcome = executor(
                        {"reward": {"title": "Bonus", "cost": 100}},
                        context, threading.Event(),
                    )
                    self.assertTrue(outcome.has_result)
                    self.assertTrue(outcome.result["outcome_unknown"])
                    self.assertTrue(
                        context.variables.lookup("twitchCustomRewardCreateOutcomeUnknown").value
                    )
                    self.assertFalse(context.variables.lookup("twitchCustomRewardCreated").value)
                self.assertEqual(len(calls), len(malformed_ids))
            finally:
                service.shutdown()


    def test_reward_update_mismatched_acknowledgement_is_unknown(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_custom_reward_update=lambda *args: {"id": "different-reward"},
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.reward.update")(
                    {"reward_id": "reward-1", "updates": {"cost": 250}},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchCustomRewardOutcomeUnknown").value)
                self.assertFalse(context.variables.lookup("twitchCustomRewardUpdated").value)
            finally:
                service.shutdown()

    def test_reward_delete_requires_explicit_true_acknowledgement(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_custom_reward_delete=lambda *args: {"deleted": True},
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.reward.delete")(
                    {"reward_id": "reward-1"}, context, threading.Event(),
                )
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchCustomRewardDeleteOutcomeUnknown").value)
                self.assertFalse(context.variables.lookup("twitchCustomRewardDeleted").value)
            finally:
                service.shutdown()

    def test_redemption_update_stale_eventsub_state_is_not_confirmed(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemption_update=lambda *args: {
                    "confirmed": True, "redemption_id": "redemption-1",
                    "reward_id": "reward-1", "status": "UNFULFILLED",
                    "state_current": False, "stale": True,
                },
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.redemption.update")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchRedemptionOutcomeUnknown").value)
                self.assertFalse(context.variables.lookup("twitchRedemptionUpdated").value)
            finally:
                service.shutdown()

    def test_redemption_update_mismatched_acknowledgement_is_unknown(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemption_update=lambda *args: {
                    "confirmed": True, "redemption_id": "other-redemption",
                    "reward_id": "reward-1", "status": "FULFILLED", "state_current": True,
                },
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.redemption.update")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchRedemptionOutcomeUnknown").value)
                self.assertFalse(context.variables.lookup("twitchRedemptionUpdated").value)
            finally:
                service.shutdown()


class TwitchRedemptionMutationIdentityValidationTests(unittest.TestCase):
    def _run_update(self, *, bid="123", reward_id="reward-1", redemption_id="redemption-1"):
        from action_execution import ExecutionContext
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemption_update=lambda *args: calls.append(args) or {
                    "confirmed": True, "redemption_id": redemption_id,
                    "reward_id": reward_id, "status": "FULFILLED", "state_current": True,
                },
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": bid},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.redemption.update")(
                    {"reward_id": reward_id, "redemption_id": redemption_id, "status": "FULFILLED"},
                    context, threading.Event(),
                )
                return outcome, calls
            finally:
                service.shutdown()

    def test_rejects_malformed_broadcaster_and_redemption_identifiers_before_mutation(self):
        invalid = [
            {"bid": "1" * 33},
            {"reward_id": "reward id"},
            {"reward_id": "reward\nforged"},
            {"reward_id": "réward"},
            {"redemption_id": "redemption id"},
            {"redemption_id": "redemption\tforged"},
            {"redemption_id": "rédeem"},
            {"redemption_id": "x" * 129},
        ]
        for values in invalid:
            with self.subTest(values=values):
                outcome, calls = self._run_update(**values)
                self.assertFalse(outcome.has_result)
                self.assertEqual(calls, [])


class TwitchRedemptionUpdateTransportOutcomeTests(unittest.TestCase):
    def test_connection_error_is_reported_as_unknown_without_retry(self):
        from action_execution import ExecutionContext
        calls = []
        def update(*args):
            calls.append(args)
            raise ConnectionError("acknowledgement was lost")
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemption_update=update,
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.redemption.update")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchRedemptionOutcomeUnknown").value)
                self.assertFalse(context.variables.lookup("twitchRedemptionUpdated").value)
                self.assertEqual(calls, [("123", "reward-1", "redemption-1", "FULFILLED")])
            finally:
                service.shutdown()

    def test_definite_runtime_rejection_is_not_reported_as_unknown(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemption_update=lambda *args: (_ for _ in ()).throw(RuntimeError("rejected")),
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.redemption.update")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertFalse(outcome.result["outcome_unknown"])
                self.assertFalse(context.variables.lookup("twitchRedemptionOutcomeUnknown").value)
                self.assertFalse(context.variables.lookup("twitchRedemptionUpdated").value)
            finally:
                service.shutdown()


class TwitchRedemptionUpdateTimeoutTests(unittest.TestCase):
    def test_timeout_is_reported_as_unknown_without_retry(self):
        from action_execution import ExecutionContext
        calls = []
        def update(*args):
            calls.append(args)
            raise TimeoutError("response timed out")
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemption_update=update,
            )
            try:
                context = ExecutionContext(
                    arguments={"broadcaster_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel_points.redemption.update")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.result["outcome_unknown"])
                self.assertTrue(context.variables.lookup("twitchRedemptionOutcomeUnknown").value)
                self.assertEqual(len(calls), 1)
            finally:
                service.shutdown()


class TwitchRedemptionLookupCursorValidationTests(unittest.TestCase):
    def _execute(self, *, after=None, next_cursor=None):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: {
                    "redemptions": [], "next_cursor": next_cursor,
                },
            )
            try:
                config = {"reward_id": "reward-1"}
                if after is not None:
                    config["after"] = after
                return service.executors.get("twitch.channel_points.redemptions.get")(
                    config, ExecutionContext(arguments={"broadcaster_id": "123"}),
                    threading.Event(),
                )
            finally:
                service.shutdown()

    def test_rejects_malformed_input_cursor_before_provider_call(self):
        for cursor in ("bad cursor", "bad\nvalue", "é", "x" * 513):
            with self.subTest(cursor=cursor):
                called = []
                from action_execution import ExecutionContext
                with tempfile.TemporaryDirectory() as directory:
                    service = NativeActionService(
                        ActionDefinitionStore(Path(directory) / "actions.json"),
                        ActionExecutionHistoryStore(Path(directory) / "history.json"),
                        twitch_redemptions_lookup=lambda *args, **kwargs: called.append(True) or {
                            "redemptions": [], "next_cursor": None,
                        },
                    )
                    try:
                        outcome = service.executors.get("twitch.channel_points.redemptions.get")(
                            {"reward_id": "reward-1", "after": cursor},
                            ExecutionContext(arguments={"broadcaster_id": "123"}), threading.Event(),
                        )
                        self.assertFalse(outcome.has_result)
                        self.assertEqual(called, [])
                    finally:
                        service.shutdown()

    def test_rejects_malformed_provider_next_cursor(self):
        for cursor in ("", "bad cursor", "bad\nvalue", "é", "x" * 513):
            with self.subTest(cursor=cursor):
                outcome = self._execute(next_cursor=cursor)
                self.assertFalse(outcome.has_result)


class TwitchRedemptionExactRecoveryLookupTests(unittest.TestCase):
    def test_lookup_can_target_one_redemption_for_reconciliation(self):
        from action_execution import ExecutionContext
        calls = []
        page = {"redemptions": [{"id": "redemption-1", "reward_id": "reward-1", "status": "FULFILLED"}], "next_cursor": None}
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: calls.append((args, kwargs)) or page,
            )
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"})
                outcome = service.executors.get("twitch.channel_points.redemptions.get")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1", "status": "FULFILLED", "first": 1},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result["redemptions"], page["redemptions"])
                self.assertEqual(calls, [(("123", "reward-1"), {
                    "status": "FULFILLED", "first": 1, "after": None,
                    "redemption_id": "redemption-1",
                })])
            finally:
                service.shutdown()

    def test_exact_lookup_exposes_single_redemption_and_found_variables(self):
        from action_execution import ExecutionContext
        record = {"id": "redemption-1", "reward_id": "reward-1", "status": "FULFILLED"}
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: {
                    "redemptions": [record], "next_cursor": None,
                },
            )
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"})
                outcome = service.executors.get("twitch.channel_points.redemptions.get")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertTrue(outcome.result["found"])
                self.assertEqual(outcome.result["redemption"], record)
                self.assertTrue(context.variables.lookup("twitchRedemptionsFound").value)
                self.assertEqual(context.variables.lookup("twitchRedemptionsRedemption").value, record)
            finally:
                service.shutdown()

    def test_exact_lookup_rejects_mismatched_reward_identity(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: {
                    "redemptions": [{"id": "redemption-1", "reward_id": "other-reward"}],
                    "next_cursor": None,
                },
            )
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"})
                outcome = service.executors.get("twitch.channel_points.redemptions.get")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1"},
                    context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
            finally:
                service.shutdown()

    def test_exact_lookup_reports_not_found_without_claiming_success(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: {
                    "redemptions": [], "next_cursor": None,
                },
            )
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"})
                outcome = service.executors.get("twitch.channel_points.redemptions.get")(
                    {"reward_id": "reward-1", "redemption_id": "redemption-1"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertFalse(outcome.result["found"])
                self.assertFalse(context.variables.lookup("twitchRedemptionsFound").value)
            finally:
                service.shutdown()

    def test_exact_lookup_rejects_malformed_redemption_id_before_callback(self):
        from action_execution import ExecutionContext
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_redemptions_lookup=lambda *args, **kwargs: calls.append(args),
            )
            try:
                context = ExecutionContext(arguments={"broadcaster_id": "123"})
                outcome = service.executors.get("twitch.channel_points.redemptions.get")(
                    {"reward_id": "reward-1", "redemption_id": "bad\nidentity"},
                    context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertEqual(calls, [])
            finally:
                service.shutdown()


class NativeTwitchRecentFollowersActionTests(unittest.TestCase):
    def test_recent_followers_action_publishes_page_and_cursor_variables(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_recent_followers_lookup=lambda bid, **kwargs: (
                    calls.append((bid, kwargs)) or {
                        "followers": [{"user_id": "42", "login": "viewer",
                                       "name": "Viewer", "followed_at": "2026-12-27T12:00:00Z"}],
                        "total": 18, "next_cursor": "next-page",
                    }
                ),
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.recent_followers")(
                    {"first": 5, "after": "cursor-in", "variable_name": "recent"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result["count"], 1)
                self.assertEqual(outcome.result["nextCursor"], "next-page")
                self.assertEqual(context.variables.lookup("recentCount").value, 1)
                self.assertEqual(context.variables.lookup("recentNextCursor").value, "next-page")
                self.assertEqual(calls, [("123", {"first": 5, "after": "cursor-in"})])
            finally:
                service.shutdown()

    def test_recent_followers_action_rejects_bad_page_size_without_lookup(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_recent_followers_lookup=lambda *args, **kwargs: calls.append(args),
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.recent_followers")(
                    {"first": 101}, context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertEqual(calls, [])
                self.assertFalse(context.variables.lookup("twitchRecentFollowersFound").value)
            finally:
                service.shutdown()


    def test_recent_subscriber_action_publishes_page_and_gift_metadata(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_recent_subscribers_lookup=lambda bid, **kwargs: (
                    calls.append((bid, kwargs)) or {
                        "subscribers": [{"user_id": "42", "login": "viewer", "name": "Viewer",
                                         "tier": "1000", "is_gift": True}],
                        "total": 18, "next_cursor": "next-page",
                    }),
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.recent_subscribers")(
                    {"first": 5, "after": "cursor-in", "variable_name": "recent"},
                    context, threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(outcome.result["count"], 1)
                self.assertTrue(outcome.result["subscribers"][0]["isGift"])
                self.assertEqual(context.variables.lookup("recentSubscribers").value[0]["tier"], "1000")
                self.assertEqual(context.variables.lookup("recentCount").value, 1)
                self.assertEqual(context.variables.lookup("recentNextCursor").value, "next-page")
                self.assertEqual(calls, [("123", {"first": 5, "after": "cursor-in"})])
            finally:
                service.shutdown()

    def test_recent_subscriber_action_rejects_bad_page_size_without_lookup(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_recent_subscribers_lookup=lambda *args, **kwargs: calls.append(args),
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.recent_subscribers")(
                    {"first": 101}, context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertEqual(calls, [])
                self.assertFalse(context.variables.lookup("twitchRecentSubscribersFound").value)
            finally:
                service.shutdown()


    def test_recent_follower_action_rejects_timezone_naive_follow_timestamp(self):
        from action_execution import ExecutionContext
        with tempfile.TemporaryDirectory() as directory:
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                twitch_recent_followers_lookup=lambda *args, **kwargs: {
                    "followers": [{"user_id": "42", "login": "viewer", "name": "Viewer",
                                   "followed_at": "2026-12-27T12:00:00"}],
                    "total": 1, "next_cursor": None,
                },
            )
            try:
                context = ExecutionContext(
                    arguments={"channel_id": "123"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("twitch.channel.recent_followers")(
                    {}, context, threading.Event(),
                )
                self.assertFalse(outcome.has_result)
                self.assertFalse(context.variables.lookup("twitchRecentFollowersFound").value)
            finally:
                service.shutdown()

    def test_recent_lookup_actions_reject_control_characters_in_next_cursor(self):
        from action_execution import ExecutionContext
        for kind, lookup in (
            ("twitch.channel.recent_followers", "twitch_recent_followers_lookup"),
            ("twitch.channel.recent_subscribers", "twitch_recent_subscribers_lookup"),
        ):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                payload = {
                    "followers": [{"user_id": "42", "login": "viewer", "name": "Viewer",
                                   "followed_at": "2026-12-27T12:00:00Z"}],
                    "subscribers": [{"user_id": "42", "login": "viewer", "name": "Viewer",
                                    "tier": "1000", "is_gift": False}],
                    "total": 1, "next_cursor": "bad" + chr(10) + "next",
                }
                service = NativeActionService(
                    ActionDefinitionStore(Path(directory) / "actions.json"),
                    ActionExecutionHistoryStore(Path(directory) / "history.json"),
                    **{lookup: lambda *args, **kwargs: payload},
                )
                try:
                    context = ExecutionContext(
                        arguments={"channel_id": "123"},
                        metadata={"_native_action_safety_check": lambda: True},
                    )
                    outcome = service.executors.get(kind)({}, context, threading.Event())
                    self.assertFalse(outcome.has_result)
                    found_name = ("twitchRecentFollowersFound" if kind.endswith("followers")
                                  else "twitchRecentSubscribersFound")
                    self.assertFalse(context.variables.lookup(found_name).value)
                finally:
                    service.shutdown()


class NativeActionServiceSharedStoreTests(unittest.TestCase):
    def test_injected_application_stores_are_shared_with_native_actions(self):
        from membership_groups import MembershipGroupStore
        from sub_counter import SubCounterStore
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            groups = MembershipGroupStore(root / "membership_groups.json")
            counters = SubCounterStore(root / "sub_counters.json")
            service = NativeActionService(
                ActionDefinitionStore(root / "actions.json"),
                ActionExecutionHistoryStore(root / "history.json"),
                membership_group_store=groups,
                sub_counter_store=counters,
            )
            try:
                self.assertIs(service.membership_group_store, groups)
                self.assertIs(service.sub_counter_store, counters)
            finally:
                service.shutdown()


class NativeActionBanInterpolationRegressionTests(unittest.TestCase):
    def test_ban_reason_interpolates_argument_and_variable_scopes(self):
        from action_execution import ExecutionContext
        from provider_contracts import DeliveryResult

        with tempfile.TemporaryDirectory() as directory:
            calls = []
            service = NativeActionService(
                ActionDefinitionStore(Path(directory) / "actions.json"),
                ActionExecutionHistoryStore(Path(directory) / "history.json"),
                moderation_action=lambda operation, actor_id, reason, safety: (
                    calls.append((operation, actor_id, reason)) or
                    DeliveryResult("twitch", "twitch", "sent")
                ),
            )
            try:
                context = ExecutionContext(
                    arguments={
                        "actor_id": "12345",
                        "event_type": "channel.chat.message",
                        "matched_trigger_types": ["chat.command"],
                        "target": "ExampleViewer",
                    },
                    variables={"ruleName": "spam"},
                    metadata={"_native_action_safety_check": lambda: True},
                )
                outcome = service.executors.get("moderation.ban")(
                    {"reason": "Repeated ${ruleName} by ${target}"},
                    context,
                    threading.Event(),
                )
                self.assertTrue(outcome.has_result)
                self.assertEqual(
                    calls,
                    [("ban", "12345", "Repeated spam by ExampleViewer")],
                )
            finally:
                service.shutdown()
