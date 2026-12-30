"""Bounded sandboxed file-tail trigger scheduler for native Actions.

A file-tail trigger observes appended UTF-8 lines beneath the action-files root.
It starts at the current end when first enabled, handles truncation/rotation,
and submits lines through the normal action queue and runtime safety gate.
"""
from __future__ import annotations

import logging
import math
import os
import re
import stat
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
        self._root_fd: int | None = None
        self.submit = submit
        self.poll_seconds = float(poll_seconds)
        self._lock = threading.RLock()
        self._tick_lock = threading.Lock()
        # Serializes the final generation check with queue admission and Stop.
        self._admission_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._safety_check: Callable[[], bool] | None = None
        self._generation = 0
        self._states: dict[tuple[str, str], dict[str, Any]] = {}
        self._last_error = ""
        self._lines_submitted = 0
        self._lines_rejected = 0
        self._watch_errors = 0

    def _open_root_directory(self) -> int:
        directory_flag = getattr(os, "O_DIRECTORY", 0)
        nofollow_flag = getattr(os, "O_NOFOLLOW", 0)
        if not directory_flag or not nofollow_flag or not self.file_root or not self.file_root.is_absolute():
            raise RuntimeError("Safe descriptor-relative file watching is unavailable.")
        flags = os.O_RDONLY | directory_flag | nofollow_flag | getattr(os, "O_CLOEXEC", 0)
        current_fd = os.open(os.path.sep, flags)
        try:
            for part in self.file_root.parts[1:]:
                next_fd = os.open(part, flags, dir_fd=current_fd)
                metadata = os.fstat(next_fd)
                if not stat.S_ISDIR(metadata.st_mode):
                    os.close(next_fd)
                    raise RuntimeError("File-tail root contains a non-directory component.")
                os.close(current_fd)
                current_fd = next_fd
            return current_fd
        except BaseException:
            os.close(current_fd)
            raise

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
            if self._root_fd is None:
                self._root_fd = self._open_root_directory()
            self._generation += 1
            self._stop.clear()
            self._safety_check = safety_check
            self._states.clear()
            self._thread = threading.Thread(
                target=self._run, name="native-action-file-tails", daemon=True
            )
            try:
                self._thread.start()
            except BaseException:
                self._thread = None
                self._stop.set()
                os.close(self._root_fd)
                self._root_fd = None
                raise

    def _relative_parts(self, relative: Any) -> tuple[str, ...]:
        if (self.file_root is None or not isinstance(relative, str)
                or not relative.strip() or len(relative) > 512):
            raise ValueError("File-tail path is invalid.")
        normalized = relative.strip().replace("\\", "/")
        parts = normalized.split("/")
        if (normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized)
                or any(part in {"", ".", ".."} for part in parts)):
            raise ValueError("File-tail path must stay inside the action-files directory.")
        return tuple(parts)

    def _open_target(self, relative: Any) -> tuple[int, os.stat_result]:
        parts = self._relative_parts(relative)
        with self._lock:
            root_fd = self._root_fd
            if root_fd is None or self._stop.is_set():
                raise RuntimeError("File-tail scheduler is stopping.")
            parent_fd = root_fd
            owned_parent = False
            try:
                for part in parts[:-1]:
                    next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
                    if owned_parent:
                        os.close(parent_fd)
                    parent_fd = next_fd
                    owned_parent = True
                file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0), dir_fd=parent_fd)
            finally:
                if owned_parent:
                    os.close(parent_fd)
        try:
            metadata = os.fstat(file_fd)
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > 1_000_000_000:
                raise ValueError("File-tail target is not a bounded regular file.")
            return file_fd, metadata
        except BaseException:
            os.close(file_fd)
            raise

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

    @staticmethod
    def _trigger_is_current(snapshot: Any, action_id: str, trigger_id: str, path: str) -> bool:
        """Confirm a file-tail trigger remains enabled and unchanged before admission."""
        if not isinstance(snapshot, Mapping):
            return False
        actions = snapshot.get("actions")
        if not isinstance(actions, list):
            return False
        for action in actions:
            if not isinstance(action, Mapping) or action.get("id") != action_id:
                continue
            options = action.get("options", {})
            if action.get("enabled") is not True or not isinstance(options, Mapping) or options.get("enabled") is not True:
                return False
            triggers = action.get("triggers")
            if not isinstance(triggers, list):
                return False
            for trigger in triggers:
                if not isinstance(trigger, Mapping) or trigger.get("id") != trigger_id:
                    continue
                config = trigger.get("config", {})
                return (
                    trigger.get("type") == "file.tail"
                    and trigger.get("enabled") is True
                    and isinstance(config, Mapping)
                    and config.get("path") == path
                )
            return False
        return False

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
                    # Capture the path before callbacks can mutate a live snapshot.
                    config_path = config.get("path")
                    key = (action_id, trigger_id)
                    active.add(key)
                    # Snapshot the path before any safety/host callback runs.
                    # Definition snapshots may be mutable; re-reading config
                    # after a callback could validate a different path than the
                    # file descriptor that was actually opened.
                    trigger_path = config.get("path")
                    try:
                        file_fd, metadata = self._open_target(trigger_path)
                        signature = (metadata.st_dev, metadata.st_ino)
                        with self._lock:
                            state = self._states.get(key)
                            if state is None or state.get("path") != trigger_path:
                                state = {
                                    "path": trigger_path, "signature": signature,
                                    "offset": metadata.st_size, "pending": b"",
                                    "line_number": 0, "discarding_oversize": False,
                                }
                                self._states[key] = state
                            elif state["signature"] != signature or metadata.st_size < state["offset"]:
                                state.update({
                                    "signature": signature, "offset": 0,
                                    "pending": b"", "line_number": 0,
                                    "discarding_oversize": False,
                                })
                        with os.fdopen(file_fd, "rb") as stream:
                            stream.seek(state["offset"])
                            chunk = stream.read(self.MAX_READ_BYTES)
                            new_offset = stream.tell()
                        if chunk:
                            state["offset"] = new_offset
                            # Discard an oversized unterminated record through its
                            # next newline so one malformed line cannot wedge a watcher.
                            if state.get("discarding_oversize") is True:
                                boundary = chunk.find(b"\n")
                                if boundary < 0:
                                    chunk = b""
                                else:
                                    chunk = chunk[boundary + 1:]
                                    state["discarding_oversize"] = False
                            combined = state["pending"] + chunk
                            if len(combined) > self.MAX_PENDING_BYTES:
                                raise ValueError("File-tail pending buffer exceeded its limit.")
                            state["pending"] = combined
                            if (b"\n" not in state["pending"]
                                    and len(state["pending"]) > self.MAX_LINE_BYTES):
                                state["pending"] = b""
                                state["discarding_oversize"] = True
                                state["line_number"] += 1
                                with self._lock:
                                    self._lines_rejected += 1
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
                                "file_path": trigger_path,
                                "file_line": line,
                                "file_line_number": state["line_number"] + 1,
                            })
                            try:
                                # Stop cannot retire this generation between the
                                # final check and insertion into the runtime queue.
                                with self._admission_lock:
                                    with self._lock:
                                        current = (generation == self._generation
                                                   and not self._stop.is_set())
                                    if not current:
                                        break
                                    latest = self.definitions.snapshot()
                                    if not self._trigger_is_current(
                                            latest, action_id, trigger_id, trigger_path):
                                        break
                                    with self._lock:
                                        current = (generation == self._generation
                                                   and not self._stop.is_set())
                                    if not current:
                                        break
                                    self.submit(action_id, safety_check=tail_safety, context=context)
                            except BaseException as exc:
                                # Keep this line and subsequent lines pending;
                                # queue pressure must not silently lose events.
                                # Also surface the failure class so an admission
                                # stall cannot masquerade as an idle healthy watcher.
                                with self._lock:
                                    self._watch_errors += 1
                                    error_name = type(exc).__name__
                                    self._last_error = (
                                        f"admission_failed:{error_name}"
                                        if isinstance(error_name, str)
                                        and error_name.isascii()
                                        and error_name.isalnum()
                                        else "admission_failed:OtherError"
                                    )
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
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise ValueError("File-tail shutdown timeout must be a finite non-negative number.")
        if isinstance(timeout, float) and not math.isfinite(timeout):
            raise ValueError("File-tail shutdown timeout must be a finite non-negative number.")
        if timeout < 0:
            raise ValueError("File-tail shutdown timeout must be a finite non-negative number.")
        with self._admission_lock:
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
                if self._root_fd is not None:
                    os.close(self._root_fd)
                    self._root_fd = None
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
