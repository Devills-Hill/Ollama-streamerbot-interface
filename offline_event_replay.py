"""Bounded offline replay of normalized-event fixtures.

Matching-only replay has no execution side effects. The opt-in execution path uses
the native queue and engine with temporary stores and an in-memory fake output sink;
it never constructs a provider adapter or network/inference client.
"""
from __future__ import annotations

import json
import random
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from action_trigger_router import NativeActionTriggerRouter
from action_definitions import ActionDefinitionStore
from action_history import ActionExecutionHistoryStore
from action_service import NativeActionService
from provider_contracts import DeliveryResult, NormalizedEvent

MAX_FIXTURE_BYTES = 1024 * 1024
MAX_FIXTURE_EVENTS = 500
_FIXTURE_FIELDS = {
    "provider", "platform", "event_type", "account_id", "channel_id", "actor_id",
    "occurred_at", "delivery_id", "data", "version",
}
_REQUIRED_FIELDS = {"provider", "platform", "event_type", "data"}


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Offline event fixture contains a duplicate JSON key.")
        result[key] = value
    return result


def parse_event_fixture(raw: str | bytes) -> list[NormalizedEvent]:
    """Parse a bounded version-1 JSON fixture into validated normalized events."""
    if isinstance(raw, bytes):
        if len(raw) > MAX_FIXTURE_BYTES:
            raise ValueError("Offline event fixture exceeds the size limit.")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Offline event fixture must be UTF-8.") from exc
    elif isinstance(raw, str):
        try:
            encoded = raw.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValueError("Offline event fixture must be valid UTF-8 text.") from exc
        if len(encoded) > MAX_FIXTURE_BYTES:
            raise ValueError("Offline event fixture exceeds the size limit.")
        text = raw
    else:
        raise ValueError("Offline event fixture must be text or bytes.")

    try:
        document = json.loads(text, object_pairs_hook=_unique_object)
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError("Offline event fixture is not valid JSON.") from exc
    if not isinstance(document, dict) or set(document) != {"schema_version", "events"}:
        raise ValueError("Offline event fixture has an invalid document shape.")
    version = document.get("schema_version")
    events = document.get("events")
    if isinstance(version, bool) or not isinstance(version, int) or version != 1 or not isinstance(events, list):
        raise ValueError("Offline event fixture version or events list is invalid.")
    if len(events) > MAX_FIXTURE_EVENTS:
        raise ValueError("Offline event fixture contains too many events.")

    parsed: list[NormalizedEvent] = []
    for index, item in enumerate(events):
        if (not isinstance(item, dict) or not _REQUIRED_FIELDS.issubset(item)
                or set(item) - _FIXTURE_FIELDS):
            raise ValueError(f"Offline event fixture entry {index} has an invalid shape.")
        try:
            parsed.append(NormalizedEvent(
                provider=item["provider"],
                platform=item["platform"],
                event_type=item["event_type"],
                channel_id=item.get("channel_id"),
                actor_id=item.get("actor_id"),
                occurred_at=item.get("occurred_at"),
                delivery_id=item.get("delivery_id"),
                data=item["data"],
                version=item.get("version", 1),
                account_id=item.get("account_id"),
            ))
        except (TypeError, ValueError, RecursionError) as exc:
            raise ValueError(f"Offline event fixture entry {index} is invalid.") from exc
    return parsed


def replay_event_fixture(
    raw: str | bytes,
    definitions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return deterministic trigger matches without submitting or executing actions."""
    if not isinstance(definitions, list):
        raise ValueError("Action definitions must be a list.")
    events = parse_event_fixture(raw)
    router = NativeActionTriggerRouter()
    results: list[dict[str, Any]] = []
    for index, event in enumerate(events):
        matches = router.route(event, definitions)
        results.append({
            "event_index": index,
            "event_type": event.event_type,
            "delivery_id_present": event.delivery_id is not None,
            "matches": [
                {
                    "action_id": action_id,
                    "matched_trigger_types": context.lookup("matched_trigger_types").value,
                }
                for action_id, context in matches
            ],
        })
    return results


def _validate_random_seed(seed: Any) -> int:
    if isinstance(seed, bool) or not isinstance(seed, int) or not -(2 ** 63) <= seed < 2 ** 63:
        raise ValueError("Offline replay random seed must be a signed 64-bit integer.")
    return seed


def _seeded_random_source_factory(seed: int):
    """Create one reproducible, isolated RNG stream per admitted action invocation."""
    counter = 0
    lock = threading.Lock()

    def create() -> random.Random:
        nonlocal counter
        with lock:
            invocation = counter
            counter += 1
        return random.Random(seed + invocation)

    return create


def _reject_nondeterministic_steps(steps: Any) -> None:
    if not isinstance(steps, list):
        return
    for step in steps:
        if not isinstance(step, dict):
            continue
        kind = step.get("type")
        config = step.get("config", {})
        if not isinstance(config, dict):
            config = {}

        # Replay intentionally promises a deterministic, side-effect-limited
        # subset. The seeded action RNG does not cover every random primitive
        # (notably file selection and future executor implementations), so do
        # not silently accept operations whose outcome is not fixture-stable.
        nondeterministic = (
            kind == "random.number"
            or kind == "file.read_random_line"
            or (kind == "delay" and config.get("random") is True)
            or (kind == "group" and config.get("random") is True)
            or (kind == "quote.get" and config.get("mode", "random") == "random")
        )
        if nondeterministic:
            raise ValueError(
                "Offline replay does not support nondeterministic random sub-actions."
            )

        _reject_nondeterministic_steps(step.get("children", []))
        _reject_nondeterministic_steps(step.get("else_children", []))


def execute_event_fixture(
    raw: str | bytes,
    definitions: list[dict[str, Any]],
    *,
    max_wait_seconds: float = 5.0,
    random_seed: int = 0,
) -> dict[str, Any]:
    """Run fixture events through the native action queue with a local-only output sink.

    The real action definition validator, trigger router, queue scheduler and
    execution engine are used. Chat output is captured in memory and acknowledged
    by a fake DeliveryResult. No provider adapter, network client, inference
    service or real moderation callback is constructed.
    """
    if not isinstance(definitions, list) or len(definitions) > 2000:
        raise ValueError("Offline replay action definitions must be a bounded list.")
    if (isinstance(max_wait_seconds, bool) or not isinstance(max_wait_seconds, (int, float))
            or not 0.05 <= max_wait_seconds <= 30.0):
        raise ValueError("Offline replay wait must be between 0.05 and 30 seconds.")

    seed = _validate_random_seed(random_seed)
    events = parse_event_fixture(raw)
    fake_outputs: list[dict[str, str]] = []
    output_lock = threading.Lock()

    def fake_chat_sender(message, safety_check):
        if not callable(safety_check) or safety_check() is not True:
            return DeliveryResult(
                provider="offline-replay", platform=message.platform,
                status="rejected", detail="Offline replay safety check denied output.",
            )
        with output_lock:
            delivery_number = len(fake_outputs) + 1
            fake_outputs.append({
                "platform": message.platform,
                "message": message.message,
                "reply_parent_message_id": message.reply_parent_message_id or "",
            })
        return DeliveryResult(
            provider="offline-replay", platform=message.platform,
            status="sent", delivery_id=f"offline-{delivery_number}",
            detail="Captured by the offline replay sink.",
        )

    with tempfile.TemporaryDirectory(prefix="native-action-replay-") as directory:
        root = Path(directory)
        store = ActionDefinitionStore(root / "definitions.json")
        revision = 0
        for definition in definitions:
            if not isinstance(definition, dict):
                raise ValueError("Offline replay action definitions must be objects.")
            saved = store.save(definition, revision)
            revision = saved["revision"]

        # Replay must be reproducible. Reject random primitives/groups even
        # when nested; matching-only replay remains available for such actions.
        for saved_action in store.snapshot()["actions"]:
            _reject_nondeterministic_steps(saved_action.get("subactions", []))

        history = ActionExecutionHistoryStore(root / "history.json")
        action_files_root = root / "action-files"
        action_files_root.mkdir(parents=True, exist_ok=True)
        service = NativeActionService(
            store, history, chat_sender=fake_chat_sender,
            # No moderation callbacks are provided: moderation actions fail closed.
            moderation_timeout=None, moderation_action=None,
            file_root=action_files_root,
            random_source_factory=_seeded_random_source_factory(seed),
        )
        event_results: list[dict[str, Any]] = []
        all_job_ids: list[str] = []
        try:
            service.start()
            for index, event in enumerate(events):
                job_ids = service.dispatch_event(event, safety_check=lambda: True)
                all_job_ids.extend(job_ids)
                event_results.append({
                    "event_index": index,
                    "event_type": event.event_type,
                    "delivery_id_present": event.delivery_id is not None,
                    "job_ids": job_ids,
                })

            deadline = time.monotonic() + float(max_wait_seconds)
            terminal = {"completed", "failed", "cancelled", "timed_out", "unsupported", "not_enabled"}
            jobs_by_id: dict[str, dict[str, Any]] = {}
            while time.monotonic() < deadline:
                snapshot = service.scheduler.snapshot(include_completed=True)
                jobs_by_id = {
                    item["id"]: item for item in snapshot.get("jobs", [])
                    if isinstance(item, dict) and isinstance(item.get("id"), str)
                }
                if all(
                    job_id in jobs_by_id and jobs_by_id[job_id].get("status") in terminal
                    for job_id in all_job_ids
                ):
                    break
                time.sleep(0.01)

            unresolved = [
                job_id for job_id in all_job_ids
                if job_id not in jobs_by_id or jobs_by_id[job_id].get("status") not in terminal
            ]
            if unresolved:
                raise TimeoutError("Offline replay did not finish within its bounded wait.")

            job_results = [{
                "job_id": job_id,
                "action_id": jobs_by_id[job_id].get("action_id"),
                "status": jobs_by_id[job_id].get("status"),
                "error": jobs_by_id[job_id].get("error", ""),
            } for job_id in all_job_ids]
            return {
                "events": event_results,
                "jobs": job_results,
                "fake_outputs": list(fake_outputs),
                "history_count": len(history.snapshot(limit=500).get("records", [])),
                "provider_transports_used": False,
                "inference_services_used": False,
                "moderation_callbacks_configured": False,
            }
        finally:
            service.shutdown(cancel_pending=True, wait=True, timeout=2.0)

def execute_runtime_event_fixture(
    raw: str | bytes,
    definitions: list[dict[str, Any]],
    *,
    runtime_settings: dict[str, Any] | None = None,
    max_wait_seconds: float = 5.0,
    random_seed: int = 0,
) -> dict[str, Any]:
    """Replay supported native Twitch events through HeadlessRuntime and its output gate.

    Chat, follow, raid, subscription, reward-redemption and stream-lifecycle
    fixtures pass through the normal event mapper, bounded queue, consumer and
    native action service. A fake connected adapter is injected only as the
    final transport; no socket, provider SDK, inference client or moderation
    callback is created.
    """
    from headless_runtime import HeadlessChatbotRuntime
    from provider_contracts import DeliveryResult
    if not isinstance(definitions, list) or len(definitions) > 2000:
        raise ValueError("Offline replay action definitions must be a bounded list.")
    if (isinstance(max_wait_seconds, bool) or not isinstance(max_wait_seconds, (int, float))
            or not 0.05 <= max_wait_seconds <= 30.0):
        raise ValueError("Offline replay wait must be between 0.05 and 30 seconds.")
    seed = _validate_random_seed(random_seed)
    # Let the production Twitch event mapper define the supported event
    # boundary. Unsupported event types fail closed during queue admission.
    events = parse_event_fixture(raw)
    settings = {
        "bot_login": "",
        "action_execution_enabled": True,
        "offline_mode": False,
        "deduplicate_events": True,
        "send_platform": "twitch",
        "chat_output_enabled": True,
    }
    if runtime_settings is not None:
        if not isinstance(runtime_settings, dict):
            raise ValueError("Runtime replay settings must be an object.")
        allowed_settings = {"offline_mode", "action_execution_enabled", "deduplicate_events", "chat_output_enabled"}
        if set(runtime_settings) - allowed_settings or any(
            not isinstance(value, bool) for value in runtime_settings.values()
        ):
            raise ValueError("Runtime replay accepts only boolean safety-setting overrides.")
        settings.update(runtime_settings)

    captured: list[dict[str, str]] = []
    captured_lock = threading.Lock()

    class FakeConnectedAdapter:
        is_connected = True

        def send_chat(self, message):
            # Action workers may deliver concurrently. Serialize capture and
            # sequence assignment so the fake transport never races its own
            # delivery IDs or returns a partially observed output snapshot.
            with captured_lock:
                captured.append({"platform": message.platform, "message": message.message})
                delivery_number = len(captured)
            return DeliveryResult(
                provider="offline-runtime", platform=message.platform, status="sent",
                delivery_id=f"runtime-fake-{delivery_number}",
                detail="Captured by the offline runtime replay sink.",
            )

    with tempfile.TemporaryDirectory(prefix="headless-runtime-replay-") as directory:
        root = Path(directory)
        runtime = HeadlessChatbotRuntime(
            settings_provider=lambda: dict(settings),
            llama_url="http://llama:8080/v1",
            data_dir=root,
        )
        revision = 0
        for definition in definitions:
            if not isinstance(definition, dict):
                raise ValueError("Offline replay action definitions must be objects.")
            saved = runtime.action_definition_store.save(definition, revision)
            revision = saved["revision"]

        for saved_action in runtime.action_definition_store.snapshot()["actions"]:
            _reject_nondeterministic_steps(saved_action.get("subactions", []))

        runtime.native_twitch_adapter = FakeConnectedAdapter()
        runtime.native_action_service.random_source_factory = _seeded_random_source_factory(seed)
        # Keep an explicit ledger of every action job admitted by this replay.
        # The scheduler intentionally bounds retained job records, so relying
        # only on its final snapshot can silently omit early completed jobs
        # when a fixture creates more jobs than the retention window.
        dispatched_job_ids: list[str] = []
        dispatched_job_ids_lock = threading.Lock()
        original_dispatch_event = runtime.native_action_service.dispatch_event

        def track_dispatched_jobs(*args, **kwargs):
            job_ids = original_dispatch_event(*args, **kwargs)
            with dispatched_job_ids_lock:
                dispatched_job_ids.extend(job_ids)
            return job_ids

        runtime.native_action_service.dispatch_event = track_dispatched_jobs
        consumer_error_count_before = runtime._event_consumer_error_count
        dropped_event_count_before = runtime._dropped_events
        overflow_dropped_count_before = runtime._overflow_dropped_events
        stale_event_count_before = runtime._stale_connection_events
        handled_event_count_before = runtime._handled_events
        duplicate_suppressions = {"count": 0}
        duplicate_count_lock = threading.Lock()
        original_is_duplicate_event = runtime._is_duplicate_event

        def track_duplicate_event(*args, **kwargs):
            duplicate = original_is_duplicate_event(*args, **kwargs)
            if duplicate:
                with duplicate_count_lock:
                    duplicate_suppressions["count"] += 1
            return duplicate

        # A duplicate is the only intentional path that may consume an
        # admitted fixture without incrementing _handled_events.
        runtime._is_duplicate_event = track_duplicate_event
        runtime.connected.set()
        runtime.stream_live.set()
        runtime.stream_state = "live"
        generation = runtime.session_generation
        # This harness replays provider events only. Keep the runtime-owned
        # timer loop inert so unrelated timer triggers cannot enqueue jobs or
        # contaminate the fixture's event-to-action result set.
        runtime.native_action_service.start(timer_safety_check=lambda: False)
        consumer = threading.Thread(
            target=runtime._consume_events, name="offline-runtime-replay-consumer", daemon=True,
        )
        runtime.worker = consumer
        consumer.start()
        admitted: list[bool] = []
        try:
            for event in events:
                admitted.append(runtime.queue_normalized_provider_event(event))
            if not all(admitted):
                raise RuntimeError("One or more fixture events were rejected by the runtime event queue.")

            deadline = time.monotonic() + float(max_wait_seconds)
            # Queue.unfinished_tasks covers only the primary Queue. Native
            # provider intake also has a bounded overflow deque whose items
            # deliberately do not call Queue.task_done(); waiting on that
            # counter alone can report completion while overflow events are
            # still waiting to be consumed. Wait for the semantic completion
            # count (handled + verified duplicate suppression) instead.
            handled_count = 0
            duplicate_count = 0
            while time.monotonic() < deadline:
                if runtime._event_consumer_error_count > consumer_error_count_before:
                    raise RuntimeError("Offline runtime event consumer reported an error.")
                handled_count = runtime._handled_events - handled_event_count_before
                with duplicate_count_lock:
                    duplicate_count = duplicate_suppressions["count"]
                if handled_count + duplicate_count == len(admitted):
                    break
                time.sleep(0.005)
            if handled_count + duplicate_count != len(admitted):
                raise TimeoutError(
                    "Offline runtime event consumer did not handle every admitted fixture event."
                )
            terminal = {"completed", "failed", "cancelled", "timed_out", "unsupported", "not_enabled"}
            jobs_by_id: dict[str, dict[str, Any]] = {}
            while time.monotonic() < deadline:
                snapshot = runtime.native_action_service.scheduler.snapshot(include_completed=True)
                jobs_by_id = {
                    item["id"]: item for item in snapshot.get("jobs", [])
                    if isinstance(item, dict) and isinstance(item.get("id"), str)
                }
                queues = snapshot.get("queues", [])
                queue_busy = any(
                    isinstance(queue, dict)
                    and (queue.get("pending", 0) > 0 or queue.get("running", 0) > 0)
                    for queue in queues
                )
                jobs_terminal = all(item.get("status") in terminal for item in jobs_by_id.values())
                # Event handling completes before dispatch_event returns to the
                # consumer, but the scheduler snapshot can briefly precede job
                # admission. Require both semantic event completion and queue
                # quiescence before declaring replay complete.
                if (handled_count + duplicate_count == len(admitted)
                        and not queue_busy and jobs_terminal):
                    break
                time.sleep(0.01)

            final_snapshot = runtime.native_action_service.scheduler.snapshot(include_completed=True)
            jobs_by_id = {
                item["id"]: item for item in final_snapshot.get("jobs", [])
                if isinstance(item, dict) and isinstance(item.get("id"), str)
            }
            final_queues = final_snapshot.get("queues", [])
            queue_busy = any(
                isinstance(queue, dict)
                and (queue.get("pending", 0) > 0 or queue.get("running", 0) > 0)
                for queue in final_queues
            )
            with dispatched_job_ids_lock:
                expected_job_ids = list(dispatched_job_ids)
            missing_jobs = [
                job_id for job_id in expected_job_ids if job_id not in jobs_by_id
            ]
            unresolved = [
                job_id for job_id in expected_job_ids
                if job_id in jobs_by_id and jobs_by_id[job_id].get("status") not in terminal
            ]
            if missing_jobs:
                # A missing ID means the scheduler's bounded retention window
                # evicted a replay result before it could be reported. Never
                # present an incomplete job list as a successful replay.
                raise RuntimeError(
                    "Offline runtime replay exceeded retained job-result capacity; "
                    "one or more admitted jobs are no longer observable."
                )
            if (handled_count + duplicate_count != len(admitted)
                    or queue_busy or unresolved):
                raise TimeoutError("Offline runtime replay did not finish within its bounded wait.")
            with captured_lock:
                output_snapshot = list(captured)
            # Capture queue pressure and loss counters at the same completed
            # replay boundary as the output snapshot. Keep this explicit and
            # bounded rather than returning the full runtime snapshot, which
            # also contains unrelated operator/account state.
            queue_diagnostics = runtime._event_queue_diagnostics_snapshot()
            replay_diagnostics = {
                **queue_diagnostics,
                "events_dropped": max(0, runtime._dropped_events - dropped_event_count_before),
                "overflow_events_dropped": max(
                    0, runtime._overflow_dropped_events - overflow_dropped_count_before
                ),
                "stale_connection_events": max(
                    0, runtime._stale_connection_events - stale_event_count_before
                ),
                "event_consumer_errors": max(
                    0, runtime._event_consumer_error_count - consumer_error_count_before
                ),
            }
            return {
                "events_admitted": len(admitted),
                # Report this replay's work, not the runtime's cumulative
                # counter (which may already include setup/earlier activity).
                "events_handled": handled_count,
                "duplicate_events_suppressed": duplicate_count,
                "jobs": [{
                    "job_id": job_id,
                    "action_id": jobs_by_id[job_id].get("action_id"),
                    "status": jobs_by_id[job_id].get("status"),
                    "error": jobs_by_id[job_id].get("error", ""),
                } for job_id in expected_job_ids],
                "fake_outputs": output_snapshot,
                "fake_output_count": len(output_snapshot),
                "diagnostics": replay_diagnostics,
                "runtime_connected": runtime.connected.is_set(),
                "stream_live": runtime.stream_live.is_set(),
                "provider_transports_used": False,
                "inference_services_used": False,
                "moderation_callbacks_configured": False,
            }
        finally:
            runtime.stop_event.set()
            consumer.join(timeout=1.0)
            runtime.native_action_service.shutdown(cancel_pending=True, wait=True, timeout=2.0)

