"""Durable, bounded Twitch reward-redemption status synchronization."""
from __future__ import annotations

import json
import os
import re
import tempfile
from decimal import Decimal
import threading
from datetime import datetime
import stat
from contextlib import contextmanager
from pathlib import Path
from typing import Any

MAX_REDEMPTIONS = 5000
MAX_DELIVERIES = 10000
_STATUSES = {"unfulfilled", "fulfilled", "canceled"}


def _unique_json_object(pairs):
    """Reject duplicate keys instead of silently accepting ambiguous durable state."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key.")
        result[key] = value
    return result


class TwitchRedemptionStatusStore:
    """Persist latest status per broadcaster/redemption and dedupe update deliveries.

    Raw redemption IDs are stored only in this private operational state file;
    snapshots expose no provider identities.
    """

    def __init__(self, path: str | Path, *, max_redemptions: int = MAX_REDEMPTIONS,
                 max_deliveries: int = MAX_DELIVERIES):
        if (type(max_redemptions) is not int or not 1 <= max_redemptions <= MAX_REDEMPTIONS
                or type(max_deliveries) is not int or not 1 <= max_deliveries <= MAX_DELIVERIES):
            raise ValueError("Redemption retention limits are invalid.")
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self.max_redemptions = max_redemptions
        self.max_deliveries = max_deliveries
        self._lock = threading.RLock()

    @staticmethod
    def _identity(value: Any) -> bool:
        return (type(value) is str and 1 <= len(value) <= 256
                and value == value.strip()
                and all(ord(ch) >= 32 and ord(ch) != 127
                        and not 0xD800 <= ord(ch) <= 0xDFFF for ch in value))

    @staticmethod
    def _redemption_identity(value: Any) -> bool:
        return (type(value) is str and 1 <= len(value) <= 256
                and value.isascii()
                and all(33 <= ord(ch) <= 126 for ch in value))

    @staticmethod
    def _redemption_delivery_identity(value: Any) -> bool:
        return (type(value) is str and 1 <= len(value) <= 256
                and value.isascii()
                and all(33 <= ord(ch) <= 126 for ch in value))

    @staticmethod
    def _numeric_identity(value: Any) -> bool:
        """Require canonical ASCII decimal Twitch account/reward identifiers."""
        return type(value) is str and re.fullmatch(r"[0-9]{1,64}", value) is not None

    @staticmethod
    def _reward_identity(value: Any) -> bool:
        """Accept Twitch custom reward UUIDs and legacy numeric identifiers."""
        return type(value) is str and (
            re.fullmatch(r"[0-9]{1,64}", value) is not None
            or re.fullmatch(
                r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}",
                value,
            ) is not None
        )

    @classmethod
    def _compare_timestamps(cls, incoming: str, previous: str) -> int | None:
        """Compare timezone-aware ISO timestamps; return None when unordered."""
        if (not cls._valid_timestamp(incoming)
                or not cls._valid_timestamp(previous)
                or not incoming or not previous):
            return None
        try:
            def precise_value(value: str) -> tuple[datetime, Decimal]:
                fraction = re.search(r"\.([0-9]+)(?=(?:Z|[+-]))", value)
                fractional_seconds = Decimal("0." + fraction.group(1)) if fraction else Decimal(0)
                whole_value = re.sub(r"\.[0-9]+(?=(?:Z|[+-]))", "", value)
                normalized = (whole_value[:-1] + "+00:00"
                              if whole_value.endswith("Z") else whole_value)
                parsed = datetime.fromisoformat(normalized)
                if parsed.tzinfo is None or parsed.utcoffset() is None:
                    raise ValueError("Timezone-aware timestamp required.")
                return parsed, fractional_seconds

            incoming_value = precise_value(incoming)
            previous_value = precise_value(previous)
            return (incoming_value > previous_value) - (incoming_value < previous_value)
        except (TypeError, ValueError, OverflowError):
            return None

    @classmethod
    def _timestamp_is_newer(cls, incoming: str, previous: str) -> bool:
        return cls._compare_timestamps(incoming, previous) == 1

    @classmethod
    def _timestamp_is_parseable(cls, value: str) -> bool:
        return cls._compare_timestamps(value, value) == 0

    @staticmethod
    def _valid_timestamp(value: Any) -> bool:
        """Accept empty legacy timestamps or strict timezone-aware RFC3339 values."""
        if value == "":
            return True
        if (type(value) is not str or not value.isascii() or len(value) > 64
                or re.fullmatch(
                    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
                    r"(?:\.[0-9]+)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])",
                    value,
                ) is None):
            return False
        try:
            parsed = datetime.fromisoformat(
                value[:-1] + "+00:00" if value.endswith("Z") else value
            )
        except ValueError:
            return False
        return parsed.tzinfo is not None and parsed.utcoffset() is not None

    @contextmanager
    def _guard(self):
        """Serialize read/modify/write across threads and runtime processes."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT |
                         getattr(os, "O_NOFOLLOW", 0), 0o600)
            lock_acquired = False
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise OSError("Unsafe redemption status lock.")
                if os.name == "posix":
                    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
                        raise OSError("Redemption status lock permissions are unsafe.")
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_EX)
                    lock_acquired = True
                else:
                    import msvcrt
                    if info.st_size == 0:
                        os.write(fd, b"0")
                        os.fsync(fd)
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                    lock_acquired = True
                yield
            finally:
                try:
                    if lock_acquired and os.name == "posix":
                        import fcntl
                        fcntl.flock(fd, fcntl.LOCK_UN)
                    elif lock_acquired:
                        import msvcrt
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                finally:
                    os.close(fd)

    def _read(self):
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return {"schema_version": 6, "revision": 0, "redemptions": {}, "deliveries": [], "pending": {}, "reconcile_pending": None, "reconcile_cursors": {}, "reconcile_last_reward_id": None, "overflow_last_reward_id": None}
        except OSError:
            raise ValueError("Redemption status state file is unsafe.") from None
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Redemption status state file is unsafe.")
            if os.name == "posix" and (
                    info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077):
                raise ValueError("Redemption status state permissions are unsafe.")
            with os.fdopen(fd, "rb") as stream:
                fd = -1
                encoded = stream.read(2 * 1024 * 1024 + 1)
            if len(encoded) > 2 * 1024 * 1024:
                raise ValueError("Redemption status state is oversized.")
            try:
                raw = encoded.decode("utf-8")
            except UnicodeDecodeError:
                raise ValueError("Redemption status state is invalid UTF-8.") from None
        finally:
            if fd >= 0:
                os.close(fd)
        try:
            data = json.loads(raw, object_pairs_hook=_unique_json_object)
        except (json.JSONDecodeError, RecursionError, TypeError, ValueError):
            raise ValueError("Redemption status state is invalid JSON.") from None
        if type(data) is not dict or type(data.get("schema_version")) is not int:
            raise ValueError("Redemption status state is invalid.")
        if data["schema_version"] == 1 and set(data) == {
                "schema_version", "revision", "redemptions", "deliveries"}:
            data = {**data, "schema_version": 2, "pending": {}}
        if data["schema_version"] == 2 and set(data) == {
                "schema_version", "revision", "redemptions", "deliveries", "pending"}:
            data = {**data, "schema_version": 3, "reconcile_pending": None}
        if data["schema_version"] == 3 and set(data) == {
                "schema_version", "revision", "redemptions", "deliveries",
                "pending", "reconcile_pending"}:
            data = {**data, "schema_version": 4, "reconcile_cursors": {}}
        if data["schema_version"] == 4 and set(data) == {
                "schema_version", "revision", "redemptions", "deliveries",
                "pending", "reconcile_pending", "reconcile_cursors"}:
            data = {**data, "schema_version": 5, "reconcile_last_reward_id": None}
        if data["schema_version"] == 5 and set(data) == {
                "schema_version", "revision", "redemptions", "deliveries",
                "pending", "reconcile_pending", "reconcile_cursors",
                "reconcile_last_reward_id"}:
            data = {**data, "schema_version": 6, "overflow_last_reward_id": None}
        if (set(data) != {"schema_version", "revision", "redemptions", "deliveries",
                          "pending", "reconcile_pending", "reconcile_cursors",
                          "reconcile_last_reward_id", "overflow_last_reward_id"}
                or data["schema_version"] != 6
                or type(data.get("revision")) is not int or data["revision"] < 0
                or type(data.get("redemptions")) is not dict
                or type(data.get("deliveries")) is not list
                or type(data.get("pending")) is not dict
                or type(data.get("reconcile_cursors")) is not dict
                or len(data["reconcile_cursors"]) > 1000
                or len(data["redemptions"]) > self.max_redemptions
                or len(data["deliveries"]) > self.max_deliveries
                or len(data["pending"]) > min(self.max_deliveries, 1024)):
            raise ValueError("Redemption status state is invalid.")
        for key, record in data["redemptions"].items():
            parts = key.split(":", 1) if type(key) is str else []
            if (len(parts) != 2 or not self._numeric_identity(parts[0])
                    or not self._redemption_identity(parts[1])
                    or type(record) is not dict
                    or set(record) != {"reward_id", "status", "updated_at"}
                    or not self._reward_identity(record.get("reward_id"))
                    or type(record.get("status")) is not str
                    or record["status"] not in _STATUSES
                    or not self._valid_timestamp(record.get("updated_at"))):
                raise ValueError("Redemption status record is invalid.")
        if (any(not self._redemption_delivery_identity(item) for item in data["deliveries"])
                or len(set(data["deliveries"])) != len(data["deliveries"])):
            raise ValueError("Redemption delivery history is invalid.")
        last_reward_id = data["reconcile_last_reward_id"]
        if last_reward_id is not None and not self._reward_identity(last_reward_id):
            raise ValueError("Last reconciliation reward identity is invalid.")
        overflow_last_reward_id = data["overflow_last_reward_id"]
        if overflow_last_reward_id is not None and not self._reward_identity(overflow_last_reward_id):
            raise ValueError("Last overflow recovery reward identity is invalid.")
        for reward_id, offset in data["reconcile_cursors"].items():
            if (not self._reward_identity(reward_id) or type(offset) is not int
                    or offset < 0 or offset > self.max_redemptions):
                raise ValueError("Redemption reconciliation cursor is invalid.")
        checkpoint = data["reconcile_pending"]
        if checkpoint is not None:
            if (type(checkpoint) is not dict or set(checkpoint) != {"reward_id", "redemption_ids"}
                    or not self._reward_identity(checkpoint.get("reward_id"))
                    or type(checkpoint.get("redemption_ids")) is not list
                    or not 1 <= len(checkpoint["redemption_ids"]) <= 50
                    or any(not self._redemption_identity(item) for item in checkpoint["redemption_ids"])
                    or len(set(checkpoint["redemption_ids"])) != len(checkpoint["redemption_ids"])):
                raise ValueError("Redemption reconciliation checkpoint is invalid.")
        for delivery_id, pending in data["pending"].items():
            if (not self._redemption_delivery_identity(delivery_id) or type(pending) is not dict
                    or set(pending) != {"kind", "broadcaster_id", "redemption_id",
                                        "reward_id", "status", "updated_at"}
                    or type(pending.get("kind")) is not str
                    or pending["kind"] not in {"creation", "update"}
                    or not self._redemption_identity(pending.get("redemption_id"))
                    or not self._numeric_identity(pending.get("broadcaster_id"))
                    or not self._reward_identity(pending.get("reward_id"))
                    or not self._valid_timestamp(pending.get("updated_at"))):
                raise ValueError("Pending redemption delivery is invalid.")
            validator = (self.validate_creation if pending["kind"] == "creation"
                         else self.validate_update)
            timestamp_key = "created_at" if pending["kind"] == "creation" else "updated_at"
            validator(
                broadcaster_id=pending["broadcaster_id"],
                redemption_id=pending["redemption_id"], reward_id=pending["reward_id"],
                status=pending["status"], delivery_id=delivery_id,
                **{timestamp_key: pending["updated_at"]})
        return data

    def _write(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        encoded = json.dumps(data, separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(encoded) > 2 * 1024 * 1024:
            raise ValueError("Redemption status state would exceed its size limit.")
        fd, temporary = tempfile.mkstemp(prefix=".twitch-redemptions-", suffix=".tmp",
                                         dir=str(self.path.parent))
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            stream = os.fdopen(fd, "wb")
            fd = -1  # ownership transferred to the stream
            with stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            # Refuse to replace an unsafe target if another local process
            # changed the state path after it was read.
            try:
                destination_info = os.lstat(self.path)
            except FileNotFoundError:
                destination_info = None
            if destination_info is not None and (
                    not stat.S_ISREG(destination_info.st_mode)
                    or destination_info.st_nlink != 1
                    or (os.name == "posix" and (
                        destination_info.st_uid != os.geteuid()
                        or stat.S_IMODE(destination_info.st_mode) & 0o077))):
                raise ValueError("Redemption status state file is unsafe.")
            os.replace(temporary, self.path)
            if os.name == "posix":
                directory_fd = os.open(self.path.parent, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
        except Exception:
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    def reconciliation_checkpoint(self) -> dict | None:
        with self._guard():
            checkpoint = self._read()["reconcile_pending"]
            return ({"reward_id": checkpoint["reward_id"],
                     "redemption_ids": list(checkpoint["redemption_ids"])}
                    if checkpoint is not None else None)

    def reconciliation_last_reward_id(self) -> str | None:
        with self._guard():
            return self._read()["reconcile_last_reward_id"]

    def overflow_recovery_last_reward_id(self) -> str | None:
        with self._guard():
            return self._read()["overflow_last_reward_id"]

    def save_overflow_recovery_last_reward_id(self, reward_id: str) -> None:
        if not self._reward_identity(reward_id):
            raise ValueError("Overflow recovery reward identity is invalid.")
        with self._guard():
            data = self._read()
            if data["overflow_last_reward_id"] == reward_id:
                return
            data["overflow_last_reward_id"] = reward_id
            data["revision"] += 1
            self._write(data)

    def reconciliation_cursor(self, reward_id: str) -> int:
        if not self._reward_identity(reward_id):
            raise ValueError("Redemption reward identity is invalid.")
        with self._guard():
            return self._read()["reconcile_cursors"].get(reward_id, 0)

    def save_reconciliation_checkpoint(self, *, reward_id: str,
                                       redemption_ids: list[str],
                                       next_offset: int | None = None,
                                       last_reward_id: str | None = None) -> None:
        if (not self._reward_identity(reward_id) or type(redemption_ids) is not list
                or not 1 <= len(redemption_ids) <= 50
                or any(not self._redemption_identity(item) for item in redemption_ids)
                or len(set(redemption_ids)) != len(redemption_ids)
                or (next_offset is not None and
                    (type(next_offset) is not int or not 0 <= next_offset <= self.max_redemptions))
                or (last_reward_id is not None and not self._reward_identity(last_reward_id))):
            raise ValueError("Redemption reconciliation checkpoint is invalid.")
        checkpoint = {"reward_id": reward_id, "redemption_ids": list(redemption_ids)}
        with self._guard():
            data = self._read()
            changed = data["reconcile_pending"] != checkpoint
            data["reconcile_pending"] = checkpoint
            if next_offset is not None:
                cursors = data["reconcile_cursors"]
                previous_offset = cursors.get(reward_id)
                was_tracked = reward_id in cursors
                # Refresh recency even when the offset is unchanged: reaching
                # this checkpoint is still evidence that the reward is active.
                if was_tracked or next_offset != 0:
                    was_most_recent = was_tracked and next(reversed(cursors)) == reward_id
                    if previous_offset != next_offset or not was_most_recent:
                        cursors.pop(reward_id, None)
                        if len(cursors) >= 1000:
                            cursors.pop(next(iter(cursors)))
                        cursors[reward_id] = next_offset
                        changed = True
            if last_reward_id is not None and data["reconcile_last_reward_id"] != last_reward_id:
                data["reconcile_last_reward_id"] = last_reward_id
                changed = True
            if changed:
                data["revision"] += 1
                self._write(data)

    def clear_reconciliation_checkpoint(self) -> bool:
        with self._guard():
            data = self._read()
            if data["reconcile_pending"] is None:
                return False
            data["reconcile_pending"] = None
            data["revision"] += 1
            self._write(data)
            return True

    def stage_pending_delivery(self, *, kind: str, broadcaster_id: str,
                               redemption_id: str, reward_id: str, status: str,
                               delivery_id: str, updated_at: str = "") -> None:
        """Journal an admitted EventSub delivery until its status is committed."""
        if kind == "creation":
            self.validate_creation(
                broadcaster_id=broadcaster_id, redemption_id=redemption_id,
                reward_id=reward_id, status=status, delivery_id=delivery_id,
                created_at=updated_at)
        elif kind == "update":
            self.validate_update(
                broadcaster_id=broadcaster_id, redemption_id=redemption_id,
                reward_id=reward_id, status=status, delivery_id=delivery_id,
                updated_at=updated_at)
        else:
            raise ValueError("Pending redemption delivery kind is invalid.")
        pending = {"kind": kind, "broadcaster_id": broadcaster_id,
                   "redemption_id": redemption_id, "reward_id": reward_id,
                   "status": status, "updated_at": updated_at}
        with self._guard():
            data = self._read()
            if delivery_id in data["deliveries"]:
                return
            existing = data["pending"].get(delivery_id)
            if existing is not None and existing != pending:
                raise ValueError("Pending redemption delivery identity was reused.")
            if existing is None:
                if len(data["pending"]) >= min(self.max_deliveries, 1024):
                    raise RuntimeError("Pending redemption journal is at capacity.")
                data["pending"][delivery_id] = pending
                data["revision"] += 1
                self._write(data)

    def pending_deliveries(self) -> dict[str, dict[str, str]]:
        with self._guard():
            return {key: dict(value) for key, value in self._read()["pending"].items()}

    def commit_pending_delivery(self, delivery_id: str) -> str:
        """Atomically apply a staged EventSub event and acknowledge its delivery.

        Recovery callers can safely invoke this repeatedly after a crash: the
        redemption state, deduplication ledger and pending-journal removal are
        committed in one durable state-file replacement.
        """
        if not self._redemption_delivery_identity(delivery_id):
            raise ValueError("A canonical delivery identity is required.")
        with self._guard():
            data = self._read()
            pending = data["pending"].get(delivery_id)
            if pending is None:
                return "duplicate" if delivery_id in data["deliveries"] else "missing"
            if delivery_id in data["deliveries"]:
                del data["pending"][delivery_id]
                data["revision"] += 1
                self._write(data)
                return "duplicate"

            key = pending["broadcaster_id"] + ":" + pending["redemption_id"]
            previous = data["redemptions"].get(key)
            if previous is not None and previous["reward_id"] != pending["reward_id"]:
                raise ValueError("Redemption reward identity changed.")

            outcome = "recorded" if pending["kind"] == "creation" else "applied"
            if pending["kind"] == "creation":
                if previous is None:
                    data["redemptions"][key] = {
                        "reward_id": pending["reward_id"],
                        "status": pending["status"],
                        "updated_at": pending["updated_at"],
                    }
            else:
                comparison = (self._compare_timestamps(
                    pending["updated_at"], previous.get("updated_at", ""))
                    if previous is not None else None)
                stale = comparison == -1
                unordered = (previous is not None
                             and self._timestamp_is_parseable(previous.get("updated_at", ""))
                             and not self._timestamp_is_parseable(pending["updated_at"]))
                if stale:
                    outcome = "stale"
                elif unordered:
                    outcome = "unordered"
                else:
                    data["redemptions"][key] = {
                        "reward_id": pending["reward_id"],
                        "status": pending["status"],
                        "updated_at": pending["updated_at"],
                    }

            data["redemptions"] = dict(
                list(data["redemptions"].items())[-self.max_redemptions:])
            data["deliveries"] = (
                data["deliveries"] + [delivery_id])[-self.max_deliveries:]
            del data["pending"][delivery_id]
            data["revision"] += 1
            self._write(data)
            return outcome

    def defer_pending_delivery(self, delivery_id: str) -> bool:
        """Move a failed journal item behind other work without discarding it."""
        if not self._redemption_delivery_identity(delivery_id):
            raise ValueError("A canonical delivery identity is required.")
        with self._guard():
            data = self._read()
            pending = data["pending"]
            if delivery_id not in pending:
                return False
            record = pending.pop(delivery_id)
            pending[delivery_id] = record
            data["revision"] += 1
            self._write(data)
            return True

    def recover_pending_deliveries(self, *, limit: int = 100) -> dict[str, Any]:
        """Replay a bounded, insertion-ordered batch of crash-interrupted deliveries.

        Each item is committed independently so one conflicting legacy record
        cannot block later recoverable deliveries. Failed records remain in the
        journal for inspection or a later retry.
        """
        if type(limit) is not int or not 1 <= limit <= 1024:
            raise ValueError("Recovery batch limit must be between 1 and 1024.")
        pending = list(self.pending_deliveries().items())[:limit]
        # Delivery IDs are provider identities. Keep the per-item outcomes in
        # journal order, but never echo those identifiers into diagnostics/API
        # responses where they could be retained or exposed to dashboard users.
        results: list[str] = []
        failures: dict[str, int] = {}
        for delivery_id, _record in pending:
            try:
                results.append(self.commit_pending_delivery(delivery_id))
            except Exception as exc:
                # Preserve the durable record and rotate it behind unattempted
                # work so a permanently conflicting first item cannot starve
                # later deliveries when recovery runs with a small batch limit.
                results.append("error")
                category = type(exc).__name__[:64]
                failures[category] = failures.get(category, 0) + 1
                try:
                    self.defer_pending_delivery(delivery_id)
                except Exception:
                    # The original failure remains the single failed outcome;
                    # the durable record is still present for the next pass.
                    pass
        return {
            "processed": len(results), "remaining": len(self.pending_deliveries()),
            "failed": sum(failures.values()), "failure_types": failures,
            "results": results,
        }

    def clear_pending_delivery(self, delivery_id: str) -> bool:
        if not self._redemption_delivery_identity(delivery_id):
            raise ValueError("A canonical delivery identity is required.")
        with self._guard():
            data = self._read()
            if delivery_id not in data["pending"]:
                return False
            del data["pending"][delivery_id]
            data["revision"] += 1
            self._write(data)
            return True

    @classmethod
    def validate_creation(cls, *, broadcaster_id: str, redemption_id: str,
                          reward_id: str, status: str, delivery_id: str,
                          created_at: str = "") -> None:
        """Validate a creation notification before any runtime side effect."""
        for value in (broadcaster_id, reward_id):
            if not cls._identity(value):
                raise ValueError("A canonical provider identity is required.")
        if not cls._redemption_delivery_identity(delivery_id):
            raise ValueError("A canonical redemption delivery identity is required.")
        if not cls._redemption_identity(redemption_id):
            raise ValueError("A canonical Twitch redemption identity is required.")
        if (not cls._numeric_identity(broadcaster_id) or not cls._reward_identity(reward_id)
                or type(status) is not str or status != "unfulfilled"):
            raise ValueError("Twitch redemption creation state must be unfulfilled.")
        if not cls._valid_timestamp(created_at):
            raise ValueError("Redemption creation timestamp is invalid.")

    @classmethod
    def validate_update(cls, *, broadcaster_id: str, redemption_id: str,
                        reward_id: str, status: str, delivery_id: str,
                        updated_at: str = "") -> None:
        """Validate a terminal update before any runtime side effect."""
        for value in (broadcaster_id, reward_id):
            if not cls._identity(value):
                raise ValueError("A canonical provider identity is required.")
        if not cls._redemption_delivery_identity(delivery_id):
            raise ValueError("A canonical redemption delivery identity is required.")
        if not cls._redemption_identity(redemption_id):
            raise ValueError("A canonical Twitch redemption identity is required.")
        if not cls._numeric_identity(broadcaster_id) or not cls._reward_identity(reward_id):
            raise ValueError("Twitch account and reward IDs must be numeric.")
        if type(status) is not str or status not in _STATUSES - {"unfulfilled"}:
            raise ValueError("A terminal redemption status is required.")
        if not cls._valid_timestamp(updated_at):
            raise ValueError("Redemption update timestamp is invalid.")

    def record_creation(self, *, broadcaster_id: str, redemption_id: str,
                        reward_id: str, status: str, delivery_id: str,
                        created_at: str = "") -> str:
        """Track a newly observed redemption so periodic Helix reconciliation can recover it."""
        self.validate_creation(
            broadcaster_id=broadcaster_id, redemption_id=redemption_id,
            reward_id=reward_id, status=status, delivery_id=delivery_id,
            created_at=created_at,
        )
        key = broadcaster_id + ":" + redemption_id
        with self._guard():
            data = self._read()
            if delivery_id in data["deliveries"]:
                return "duplicate"
            previous = data["redemptions"].get(key)
            if previous is not None and previous["reward_id"] != reward_id:
                raise ValueError("Redemption reward identity changed.")
            if previous is None:
                data["redemptions"][key] = {
                    "reward_id": reward_id, "status": status, "updated_at": created_at,
                }
            data["redemptions"] = dict(list(data["redemptions"].items())[-self.max_redemptions:])
            data["deliveries"] = (data["deliveries"] + [delivery_id])[-self.max_deliveries:]
            data["revision"] += 1
            self._write(data)
            return "recorded"

    def apply_update(self, *, broadcaster_id: str, redemption_id: str,
                     reward_id: str, status: str, delivery_id: str,
                     updated_at: str = "") -> str:
        """Apply one validated EventSub update; return applied/duplicate."""
        self.validate_update(
            broadcaster_id=broadcaster_id, redemption_id=redemption_id,
            reward_id=reward_id, status=status, delivery_id=delivery_id,
            updated_at=updated_at,
        )
        key = broadcaster_id + ":" + redemption_id
        with self._guard():
            data = self._read()
            if delivery_id in data["deliveries"]:
                return "duplicate"
            previous = data["redemptions"].get(key)
            if previous is not None and previous["reward_id"] != reward_id:
                raise ValueError("Redemption reward identity changed.")
            # EventSub notifications can arrive out of order. When both event
            # timestamps are parseable, never let an older terminal update
            # overwrite a newer status observed for this redemption.
            comparison = (self._compare_timestamps(updated_at, previous.get("updated_at", ""))
                          if previous is not None else None)
            stale = comparison == -1
            unordered = (previous is not None
                         and self._timestamp_is_parseable(previous.get("updated_at", ""))
                         and not self._timestamp_is_parseable(updated_at))
            if not stale and not unordered:
                data["redemptions"][key] = {
                    "reward_id": reward_id, "status": status,
                    "updated_at": updated_at,
                }
            data["deliveries"] = (data["deliveries"] + [delivery_id])[-self.max_deliveries:]
            data["revision"] += 1
            self._write(data)
            return "stale" if stale else "unordered" if unordered else "applied"


    def has_delivery(self, delivery_id: str) -> bool:
        """Check the bounded delivery ledger without consuming a new delivery."""
        if not self._redemption_delivery_identity(delivery_id):
            raise ValueError("A canonical redemption delivery identity is required.")
        with self._guard():
            return delivery_id in self._read()["deliveries"]

    def get(self, broadcaster_id: str, redemption_id: str) -> dict[str, Any] | None:
        if not self._numeric_identity(broadcaster_id) or not self._redemption_identity(redemption_id):
            raise ValueError("A canonical redemption identity is required.")
        with self._guard():
            item = self._read()["redemptions"].get(broadcaster_id + ":" + redemption_id)
            return dict(item) if item is not None else None

    def tracked(self, *, status: str | None = None) -> list[dict[str, str]]:
        """Return bounded minimal redemption identities for Helix reconciliation."""
        if status is not None and (type(status) is not str or status not in _STATUSES):
            raise ValueError("Unsupported redemption status filter.")
        with self._guard():
            data = self._read()
            result = []
            for key, value in data["redemptions"].items():
                broadcaster_id, redemption_id = key.split(":", 1)
                if status is None or value["status"] == status:
                    result.append({
                        "broadcaster_id": broadcaster_id,
                        "redemption_id": redemption_id,
                        "reward_id": value["reward_id"],
                        "status": value["status"],
                        "updated_at": value.get("updated_at", ""),
                    })
            return result

    def reconcile_status(self, *, broadcaster_id: str, redemption_id: str,
                         reward_id: str, status: str, updated_at: str) -> str:
        """Apply authoritative Helix state to an already tracked redemption."""
        for value in (broadcaster_id, reward_id):
            if not self._identity(value):
                raise ValueError("A canonical provider identity is required.")
        if not self._redemption_identity(redemption_id):
            raise ValueError("A canonical Twitch redemption identity is required.")
        if (not self._numeric_identity(broadcaster_id) or not self._reward_identity(reward_id)
                or type(status) is not str or status not in _STATUSES):
            raise ValueError("Helix redemption state is invalid.")
        if not self._valid_timestamp(updated_at):
            raise ValueError("Helix redemption timestamp is invalid.")
        key = broadcaster_id + ":" + redemption_id
        with self._guard():
            data = self._read()
            previous = data["redemptions"].get(key)
            if previous is None:
                return "unknown"
            if previous["reward_id"] != reward_id:
                raise ValueError("Redemption reward identity changed.")
            if previous["status"] == status:
                previous_timestamp = previous.get("updated_at", "")
                if (self._timestamp_is_newer(updated_at, previous_timestamp)
                        or (self._timestamp_is_parseable(updated_at)
                            and not self._timestamp_is_parseable(previous_timestamp))):
                    previous["updated_at"] = updated_at
                    data["revision"] += 1
                    self._write(data)
                    return "refreshed"
                return "unchanged"
            # The Helix response may have been in flight while a newer
            # EventSub update arrived. Its observation timestamp is captured
            # before applying the response, so compare it before overwriting.
            comparison = self._compare_timestamps(updated_at, previous.get("updated_at", ""))
            if comparison == -1:
                return "stale"
            if (self._timestamp_is_parseable(previous.get("updated_at", ""))
                    and not self._timestamp_is_parseable(updated_at)):
                return "unordered"
            data["redemptions"][key] = {
                "reward_id": reward_id, "status": status, "updated_at": updated_at,
            }
            data["revision"] += 1
            self._write(data)
            return "reconciled"


    def reconcile_status_batch(self, *, broadcaster_id: str, reward_id: str,
                                records: list[dict[str, str]]) -> list[tuple[str, str]]:
        """Atomically apply one validated Helix page; return per-record outcomes."""
        if (not self._numeric_identity(broadcaster_id)
                or not self._reward_identity(reward_id)
                or type(records) is not list or len(records) > 50):
            raise ValueError("Helix redemption batch is invalid.")
        seen: set[str] = set()
        validated: list[tuple[str, str, str]] = []
        for record in records:
            if type(record) is not dict or set(record) != {"redemption_id", "status", "updated_at"}:
                raise ValueError("Helix redemption batch record is invalid.")
            redemption_id = record["redemption_id"]
            status = record["status"]
            updated_at = record["updated_at"]
            if (not self._redemption_identity(redemption_id) or redemption_id in seen
                    or type(status) is not str or status not in _STATUSES
                    or not self._valid_timestamp(updated_at)
                    or not self._timestamp_is_parseable(updated_at)):
                raise ValueError("Helix redemption batch record is invalid.")
            seen.add(redemption_id)
            validated.append((redemption_id, status, updated_at))
        with self._guard():
            data = self._read()
            outcomes: list[tuple[str, str]] = []
            changed = False
            for redemption_id, status, updated_at in validated:
                key = broadcaster_id + ":" + redemption_id
                previous = data["redemptions"].get(key)
                if previous is None:
                    outcomes.append((redemption_id, "unknown"))
                    continue
                if previous["reward_id"] != reward_id:
                    raise ValueError("Redemption reward identity changed.")
                if previous["status"] == status:
                    previous_timestamp = previous.get("updated_at", "")
                    if (self._timestamp_is_newer(updated_at, previous_timestamp)
                            or (self._timestamp_is_parseable(updated_at)
                                and not self._timestamp_is_parseable(previous_timestamp))):
                        previous["updated_at"] = updated_at
                        changed = True
                        outcome = "refreshed"
                    else:
                        outcome = "unchanged"
                else:
                    comparison = self._compare_timestamps(
                        updated_at, previous.get("updated_at", ""))
                    if comparison == -1:
                        outcome = "stale"
                    elif (self._timestamp_is_parseable(previous.get("updated_at", ""))
                          and not self._timestamp_is_parseable(updated_at)):
                        outcome = "unordered"
                    else:
                        data["redemptions"][key] = {
                            "reward_id": reward_id, "status": status,
                            "updated_at": updated_at,
                        }
                        changed = True
                        outcome = "reconciled"
                outcomes.append((redemption_id, outcome))
            if changed:
                data["revision"] += 1
                self._write(data)
            return outcomes

    def record_confirmed_status(self, *, broadcaster_id: str, redemption_id: str,
                                reward_id: str, status: str, updated_at: str) -> str:
        """Persist a state only after Helix confirms its exact redemption identity."""
        for value in (broadcaster_id, reward_id):
            if not self._identity(value):
                raise ValueError("A canonical redemption identity is required.")
        if not self._redemption_identity(redemption_id):
            raise ValueError("A canonical Twitch redemption identity is required.")
        if (not self._numeric_identity(broadcaster_id) or not self._reward_identity(reward_id)
                or type(status) is not str or status not in _STATUSES):
            raise ValueError("Confirmed redemption state is invalid.")
        if not self._valid_timestamp(updated_at):
            raise ValueError("Confirmed redemption timestamp is invalid.")
        key = broadcaster_id + ":" + redemption_id
        with self._guard():
            data = self._read()
            previous = data["redemptions"].get(key)
            if previous is not None and previous["reward_id"] != reward_id:
                raise ValueError("Redemption reward identity changed.")
            if previous is not None:
                comparison = self._compare_timestamps(updated_at, previous.get("updated_at", ""))
                if comparison == -1:
                    return "stale"
                if (self._timestamp_is_parseable(previous.get("updated_at", ""))
                        and not self._timestamp_is_parseable(updated_at)):
                    return "unordered"
            if previous is not None and previous["status"] == status:
                previous_timestamp = previous.get("updated_at", "")
                if (self._timestamp_is_newer(updated_at, previous_timestamp)
                        or (self._timestamp_is_parseable(updated_at)
                            and not self._timestamp_is_parseable(previous_timestamp))):
                    previous["updated_at"] = updated_at
                    data["revision"] += 1
                    self._write(data)
                    return "refreshed"
                return "unchanged"
            data["redemptions"][key] = {
                "reward_id": reward_id, "status": status, "updated_at": updated_at,
            }
            data["redemptions"] = dict(list(data["redemptions"].items())[-self.max_redemptions:])
            data["revision"] += 1
            self._write(data)
            return "recorded"

    def snapshot(self) -> dict[str, int]:
        with self._guard():
            data = self._read()
            return {"revision": data["revision"],
                    "tracked_redemptions": len(data["redemptions"]),
                    "retained_deliveries": len(data["deliveries"]),
                    "pending_deliveries": len(data["pending"])}
