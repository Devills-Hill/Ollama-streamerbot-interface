"""Bounded sandboxed file-tail trigger scheduler for native Actions.

A file-tail trigger observes appended UTF-8 lines beneath the action-files root.
It starts at the current end when first enabled, handles truncation/rotation,
and submits lines through the normal action queue and runtime safety gate.
"""
from __future__ import annotations

import logging
import re
import threading
from pathlib import Path
from typing import Any, Callable, Mapping

from action_execution import ExecutionContext


class NativeActionFileTailScheduler:
    MAX_READ_BYTES = 65536
    MAX_PENDING_BYTES = 262144
    MAX_LINE_BYTES = 8192
    MAX_LINES_PER_TICK = 100

    def __init__(self, definitions: Any, file_root: Path | None,
                 submit: Callable[..., str], *, poll_seconds: float = 0.5):
        if not callable(getattr(definitions, "snapshot", None)) or not callable(submit):
            raise ValueError("File-tail scheduler dependencies are invalid.")
        if file_root is not None and not isinstance(file_root, Path):
            raise ValueError("File-tail root must be a pathlib Path.")
        if (isinstance(poll_seconds, bool) or not isinstance(poll_seconds, (int, float))
                or not 0.1 <= poll_seconds <= 5):
            raise ValueError("File-tail polling interval is out of bounds.")
        self.definitions = definitions
        self.file_root = file_root.resolve(strict=False) if file_root is not None else None
        self.submit = submit
        self.poll_seconds = float(poll_seconds)
        self._lock = threading.RLock()
        self._tick_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._safety_check: Callable[[], bool] | None = None
        self._generation = 0
        self._states: dict[tuple[str, str], dict[str, Any]] = {}
        self._last_error = ""
        self._lines_submitted = 0
        self._lines_rejected = 0
        self._watch_errors = 0

    def start(self, safety_check: Callable[[], bool]) -> None:
        if self.file_root is None:
            return
        if not callable(safety_check):
            raise ValueError("A file-tail runtime safety check is required.")
        with self._lock:
            if self._thread and self._thread.is_alive():
                if self._stop.is_set():
                    raise RuntimeError("File-tail scheduler is still stopping.")
                return
            self._generation += 1
            self._stop.clear()
            self._safety_check = safety_check
            self._states.clear()
            self._thread = threading.Thread(
                target=self._run, name="native-action-file-tails", daemon=True
            )
            self._thread.start()

    def _resolve(self, relative: Any) -> Path:
        if (self.file_root is None or not isinstance(relative, str)
                or not relative.strip() or len(relative) > 512):
            raise ValueError("File-tail path is invalid.")
        normalized = relative.strip().replace("\\", "/")
        parts = normalized.split("/")
        if (normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized)
                or any(part in {"", ".", ".."} for part in parts)):
            raise ValueError("File-tail path must stay inside the action-files directory.")
        root = self.file_root.resolve(strict=True)
        if not root.is_dir():
            raise ValueError("File-tail root is unavailable.")
        target = root
        for part in parts:
            target = target / part
            if target.is_symlink():
                raise ValueError("Symbolic links are not allowed in file-tail paths.")
        resolved = target.resolve(strict=False)
        resolved.relative_to(root)
        return resolved

    def _run(self) -> None:
        while not self._stop.wait(self.poll_seconds):
            try:
                self._tick()
            except BaseException as exc:
                with self._lock:
                    self._last_error = type(exc).__name__
                    self._watch_errors += 1
                logging.getLogger("native_actions.file_tails").warning(
                    "File-tail scheduler iteration failed (%s).", type(exc).__name__
                )

    def _tick(self) -> None:
        with self._tick_lock:
            with self._lock:
                if self._stop.is_set() or self._safety_check is None:
                    return
                safety = self._safety_check
                generation = self._generation
            snapshot = self.definitions.snapshot()
            active: set[tuple[str, str]] = set()
            for action in snapshot.get("actions", []):
                if self._stop.is_set():
                    break
                if not isinstance(action, Mapping) or action.get("enabled") is not True:
                    continue
                options = action.get("options", {})
                if not isinstance(options, Mapping) or options.get("enabled") is not True:
                    continue
                action_id = action.get("id")
                for trigger in action.get("triggers", []):
                    if self._stop.is_set():
                        break
                    if (not isinstance(trigger, Mapping)
                            or trigger.get("type") != "file.tail"
                            or trigger.get("enabled") is not True):
                        continue
                    trigger_id = trigger.get("id")
                    config = trigger.get("config", {})
                    if (not isinstance(action_id, str) or not isinstance(trigger_id, str)
                            or not isinstance(config, Mapping)):
                        continue
                    key = (action_id, trigger_id)
                    active.add(key)
                    try:
                        path = self._resolve(config.get("path"))
                        stat = path.stat()
                        if not path.is_file() or stat.st_size > 1_000_000_000:
                            raise ValueError("File-tail target is not a bounded regular file.")
                        signature = (stat.st_dev, stat.st_ino)
                        with self._lock:
                            state = self._states.get(key)
                            if state is None or state.get("path") != str(path):
                                # A newly enabled watcher starts at EOF; old
                                # file contents are not replayed as new events.
                                state = {
                                    "path": str(path), "signature": signature,
                                    "offset": stat.st_size, "pending": b"",
                                    "line_number": 0,
                                }
                                self._states[key] = state
                            elif state["signature"] != signature or stat.st_size < state["offset"]:
                                state.update({
                                    "signature": signature, "offset": 0,
                                    "pending": b"", "line_number": 0,
                                })
                        with path.open("rb") as stream:
                            stream.seek(state["offset"])
                            chunk = stream.read(self.MAX_READ_BYTES)
                            new_offset = stream.tell()
                        if chunk:
                            combined = state["pending"] + chunk
                            if len(combined) > self.MAX_PENDING_BYTES:
                                raise ValueError("File-tail pending buffer exceeded its limit.")
                            state["pending"] = combined
                            state["offset"] = new_offset
                        processed = 0
                        while (processed < self.MAX_LINES_PER_TICK
                               and b"\n" in state["pending"]):
                            raw_line, remainder = state["pending"].split(b"\n", 1)
                            if raw_line.endswith(b"\r"):
                                raw_line = raw_line[:-1]
                            if len(raw_line) > self.MAX_LINE_BYTES:
                                state["pending"] = remainder
                                state["line_number"] += 1
                                with self._lock:
                                    self._lines_rejected += 1
                                continue
                            try:
                                line = raw_line.decode("utf-8", errors="strict")
                            except UnicodeDecodeError:
                                state["pending"] = remainder
                                state["line_number"] += 1
                                with self._lock:
                                    self._lines_rejected += 1
                                continue
                            try:
                                permitted = safety() is True
                            except BaseException:
                                permitted = False
                            if not permitted or self._stop.is_set():
                                break

                            def tail_safety(base=safety, expected=generation):
                                with self._lock:
                                    current = (expected == self._generation
                                               and not self._stop.is_set())
                                if not current:
                                    return False
                                try:
                                    allowed = base() is True
                                except BaseException:
                                    return False
                                with self._lock:
                                    return (allowed and expected == self._generation
                                            and not self._stop.is_set())

                            context = ExecutionContext(arguments={
                                "event_type": "file.tail",
                                "matched_trigger_types": ["file.tail"],
                                "trigger_id": trigger_id,
                                "file_path": config.get("path"),
                                "file_line": line,
                                "file_line_number": state["line_number"] + 1,
                            })
                            try:
                                self.submit(action_id, safety_check=tail_safety, context=context)
                            except BaseException:
                                # Keep this line and subsequent lines pending;
                                # queue pressure must not silently lose events.
                                break
                            state["pending"] = remainder
                            state["line_number"] += 1
                            processed += 1
                            with self._lock:
                                self._lines_submitted += 1
                    except (OSError, RuntimeError, TypeError, ValueError):
                        with self._lock:
                            self._watch_errors += 1
                            self._last_error = "file_unavailable_or_unsafe"
            with self._lock:
                if not self._stop.is_set():
                    self._states = {
                        key: value for key, value in self._states.items()
                        if key in active
                    }

    def stop(self, *, timeout: float = 2.0) -> bool:
        with self._lock:
            thread = self._thread
            self._stop.set()
        if thread and thread is not threading.current_thread():
            thread.join(max(0.0, min(timeout, 5.0)))
        stopped = not thread or not thread.is_alive()
        with self._lock:
            if stopped:
                self._thread = None
                self._states.clear()
                self._safety_check = None
        return stopped

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            thread = self._thread
            running = bool(thread and thread.is_alive() and not self._stop.is_set())
            return {
                "status": "running" if running else (
                    "disabled" if self.file_root is None else "stopped"
                ),
                "tracked_triggers": len(self._states),
                "lines_submitted": self._lines_submitted,
                "lines_rejected": self._lines_rejected,
                "watch_errors": self._watch_errors,
                "last_error": self._last_error,
                "poll_seconds": self.poll_seconds,
                "max_read_bytes": self.MAX_READ_BYTES,
                "max_line_bytes": self.MAX_LINE_BYTES,
            }
