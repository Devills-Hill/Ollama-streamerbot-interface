"""Durable transactional points ledger for native automation.

Balances are integer minor units, scoped by definition + platform + immutable user ID.
Every mutation and its audit record publish in one atomic document replacement.
"""
from __future__ import annotations

import json
import math
import os
import stat
import tempfile
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping

SCHEMA_VERSION = 1
MAX_STORE_BYTES = 64 * 1024 * 1024
MAX_DEFINITIONS = 64
MAX_BALANCES = 500_000
MAX_LEDGER = 200_000
MAX_GROUPS = 10_000
MAX_TEXT = 256
MAX_BALANCE = 2**53 - 1
_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


class InsufficientPointsError(ValueError):
    """Raised when a spend would debit more points than the user owns."""


class PointsStore:
    """Concurrency-safe, atomic points definitions, balances and ledger."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        with _LOCKS_GUARD:
            self._lock = _LOCKS.setdefault(str(self.path.absolute()), threading.RLock())

    @contextmanager
    def _guard(self) -> Iterator[None]:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        info = self.path.parent.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise OSError("Unsafe points store directory.")
        if os.name == "posix":
            if info.st_uid != os.geteuid():
                raise OSError("Unsafe points store directory owner.")
            os.chmod(self.path.parent, 0o700)
        with self._lock:
            fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
            try:
                lock_info = os.fstat(fd)
                if not stat.S_ISREG(lock_info.st_mode) or lock_info.st_nlink != 1:
                    raise OSError("Unsafe points store lock.")
                if os.name == "posix":
                    if lock_info.st_uid != os.geteuid() or stat.S_IMODE(lock_info.st_mode) & 0o077:
                        raise OSError("Unsafe points store lock permissions.")
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_EX)
                else:
                    import msvcrt
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
                yield
            finally:
                try:
                    if os.name == "posix":
                        import fcntl
                        fcntl.flock(fd, fcntl.LOCK_UN)
                    else:
                        import msvcrt
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                finally:
                    os.close(fd)

    @staticmethod
    def _text(value: Any, label: str, maximum: int = MAX_TEXT) -> str:
        if not isinstance(value, str) or not value.strip() or len(value) > maximum:
            raise ValueError(f"{label} must be non-empty bounded text.")
        if any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
            raise ValueError(f"{label} contains unsupported characters.")
        value.encode("utf-8")
        return value.strip()

    @staticmethod
    def _amount(value: Any, label: str = "Amount", *, allow_zero: bool = True) -> int:
        if type(value) is not int or (not allow_zero and value == 0) or abs(value) > MAX_BALANCE:
            raise ValueError(f"{label} must be a bounded integer.")
        return value

    @staticmethod
    def _empty() -> dict[str, Any]:
        return {"schema_version": SCHEMA_VERSION, "definitions": {}, "balances": {},
                "user_multipliers": {}, "group_multipliers": {}, "memberships": {},
                "ledger": [], "operation_ids": []}

    @classmethod
    def _validate(cls, d: Any) -> dict[str, Any]:
        required = {"schema_version", "definitions", "balances", "user_multipliers",
                    "group_multipliers", "memberships", "ledger", "operation_ids"}
        if not isinstance(d, dict) or set(d) != required or type(d["schema_version"]) is not int or d["schema_version"] != SCHEMA_VERSION:
            raise ValueError("Points store schema is invalid.")
        limits = (("definitions", MAX_DEFINITIONS), ("balances", MAX_BALANCES),
                  ("user_multipliers", MAX_BALANCES), ("group_multipliers", MAX_GROUPS),
                  ("memberships", MAX_BALANCES), ("ledger", MAX_LEDGER), ("operation_ids", MAX_LEDGER))
        for key, limit in limits:
            if not isinstance(d[key], (dict, list)) or len(d[key]) > limit:
                raise ValueError("Points store exceeds a collection limit.")
        for definition_id, definition in d["definitions"].items():
            cls._text(definition_id, "Definition ID", 64)
            if (not isinstance(definition, dict) or set(definition) != {"name", "currency", "starting_balance"}
                    or type(definition["starting_balance"]) is not int
                    or not 0 <= definition["starting_balance"] <= MAX_BALANCE):
                raise ValueError("Points definition is invalid.")
            cls._text(definition["name"], "Definition name")
            cls._text(definition["currency"], "Currency")
        for key, value in d["balances"].items():
            cls._text(key, "Balance key", 768)
            cls._amount(value, "Balance")
            if value < 0:
                raise ValueError("Points balances cannot be negative.")
        for key, value in d["user_multipliers"].items():
            cls._text(key, "User multiplier key", 768)
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1000:
                raise ValueError("User multiplier is invalid.")
        for key, value in d["group_multipliers"].items():
            cls._text(key, "Group multiplier key", 512)
            if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1000:
                raise ValueError("Group multiplier is invalid.")
        for key, members in d["memberships"].items():
            cls._text(key, "Membership key", 768)
            if type(members) is not list or len(members) > MAX_BALANCES:
                raise ValueError("Group membership is invalid.")
            # Validate scalar types before hashing: malformed persisted JSON
            # can contain arrays/objects here, and set(members) would otherwise
            # leak TypeError from the store's trust boundary.
            normalized_members = [
                cls._text(member, "Group member", 768)
                for member in members
            ]
            if len(set(normalized_members)) != len(normalized_members):
                raise ValueError("Group membership contains duplicates.")
        for entry in d["ledger"]:
            if (not isinstance(entry, dict) or set(entry) != {"operation_id", "timestamp", "definition_id", "platform", "user_id", "delta", "balance", "reason"}
                    or type(entry["delta"]) is not int or type(entry["balance"]) is not int
                    or not 0 <= entry["balance"] <= MAX_BALANCE or abs(entry["delta"]) > MAX_BALANCE
                    or entry["definition_id"] not in d["definitions"]):
                raise ValueError("Points ledger entry is invalid.")
            cls._text(entry["operation_id"], "Ledger operation ID", 128)
            cls._text(entry["timestamp"], "Ledger timestamp", 80)
            cls._text(entry["platform"], "Ledger platform", 48)
            cls._text(entry["user_id"], "Ledger user ID", 256)
            if not isinstance(entry["reason"], str) or len(entry["reason"]) > 512:
                raise ValueError("Points ledger reason is invalid.")
        for operation_id in d["operation_ids"]:
            cls._text(operation_id, "Operation ID", 160)
        if len(set(d["operation_ids"])) != len(d["operation_ids"]):
            raise ValueError("Points operation IDs are duplicated.")
        if len(d["ledger"]) != len(d["operation_ids"]):
            raise ValueError("Points ledger and operation index are inconsistent.")
        if {entry["operation_id"] for entry in d["ledger"]} != set(d["operation_ids"]):
            raise ValueError("Points ledger operation index is inconsistent.")

        # Validate the append-only per-user balance chain, not just each
        # ledger row in isolation. This catches internally plausible but
        # contradictory history/current-balance documents before they load.
        last_ledger_balance: dict[str, int] = {}
        for entry in d["ledger"]:
            key = cls._balance_key(
                entry["definition_id"], entry["platform"], entry["user_id"],
            )
            previous = last_ledger_balance.get(key)
            if previous is None:
                opening_balance = entry["balance"] - entry["delta"]
                if not 0 <= opening_balance <= MAX_BALANCE:
                    raise ValueError("Points ledger opening balance is inconsistent.")
            elif previous + entry["delta"] != entry["balance"]:
                raise ValueError("Points ledger balance history is inconsistent.")
            last_ledger_balance[key] = entry["balance"]

        for key, balance in d["balances"].items():
            try:
                identity = json.loads(key)
            except (TypeError, ValueError, RecursionError):
                raise ValueError("Points balance identity is invalid.") from None
            if (not isinstance(identity, list) or len(identity) != 3
                    or any(type(part) is not str for part in identity)
                    or identity[0] not in d["definitions"]
                    or key != json.dumps(identity, ensure_ascii=False, separators=(",", ":"))
                    or identity[1] != identity[1].casefold()):
                raise ValueError("Points balance identity is not canonical.")
            if last_ledger_balance.get(key) != balance:
                raise ValueError("Points balance does not match its transaction ledger.")
        if set(last_ledger_balance) != set(d["balances"]):
            raise ValueError("Points ledger and materialized balances are inconsistent.")
        return d

    def _read(self) -> dict[str, Any]:
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return self._empty()
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_STORE_BYTES:
                raise OSError("Points store is unsafe or oversized.")
            if os.name == "posix" and (info.st_uid != os.geteuid() or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o077):
                raise OSError("Points store permissions are unsafe.")
            with os.fdopen(fd, "rb") as stream:
                fd = -1
                raw = stream.read(MAX_STORE_BYTES + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        if len(raw) > MAX_STORE_BYTES:
            raise ValueError("Points store exceeds its size limit.")
        try:
            return self._validate(json.loads(raw.decode("utf-8")))
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            raise ValueError("Points store is corrupt.") from None

    def _write(self, d: dict[str, Any]) -> None:
        raw = json.dumps(self._validate(d), ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        if len(raw) > MAX_STORE_BYTES:
            raise ValueError("Points store exceeds its size limit.")
        fd, tmp = tempfile.mkstemp(prefix=".points-", dir=self.path.parent)
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            os.replace(tmp, self.path)
            directory_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            try: os.unlink(tmp)
            except FileNotFoundError: pass

    def _mutate(self, fn):
        with self._guard():
            d = self._read()
            result, changed = fn(d)
            if changed:
                self._write(d)
            return result

    @staticmethod
    def _balance_key(definition_id: str, platform: str, user_id: str) -> str:
        return json.dumps([definition_id, platform.casefold(), user_id], ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def _multiplier_key(definition_id: str, platform: str, user_id: str) -> str:
        return json.dumps([definition_id, platform.casefold(), user_id], ensure_ascii=False, separators=(",", ":"))

    def define(self, definition_id: Any, name: Any, currency: Any, starting_balance: Any = 0) -> dict[str, Any]:
        definition_id = self._text(definition_id, "Definition ID", 64)
        definition = {"name": self._text(name, "Definition name"),
                      "currency": self._text(currency, "Currency"),
                      "starting_balance": self._amount(starting_balance, "Starting balance")}
        if definition["starting_balance"] < 0:
            raise ValueError("Starting balance cannot be negative.")
        def op(d):
            if definition_id in d["definitions"]:
                raise ValueError("Points definition already exists.")
            if len(d["definitions"]) >= MAX_DEFINITIONS:
                raise ValueError("Points definition capacity reached.")
            d["definitions"][definition_id] = definition
            return dict(definition), True
        return self._mutate(op)

    def get_definition(self, definition_id: Any) -> dict[str, Any] | None:
        definition_id = self._text(definition_id, "Definition ID", 64)
        with self._guard():
            value = self._read()["definitions"].get(definition_id)
            return dict(value) if value else None

    def reset_definition(self, definition_id: Any) -> int:
        """Reset a definition and all materialized user balances to zero atomically.

        Historical ledger rows are retained. The mutation is rejected before
        publication if the audit ledger cannot record every affected balance.
        """
        definition_id = self._text(definition_id, "Definition ID", 64)
        def op(d):
            definition = d["definitions"].get(definition_id)
            if definition is None:
                raise KeyError("Points definition not found.")
            affected = []
            for key, balance in d["balances"].items():
                try:
                    row_definition, platform, user_id = json.loads(key)
                except (TypeError, ValueError):
                    continue
                if row_definition == definition_id and balance:
                    affected.append((key, platform, user_id, balance))
            if len(d["ledger"]) + len(affected) > MAX_LEDGER or len(d["operation_ids"]) + len(affected) > MAX_LEDGER:
                raise ValueError("Points ledger capacity cannot record a definition reset.")
            changed = bool(affected) or definition["starting_balance"] != 0
            if not changed:
                return 0, False
            definition["starting_balance"] = 0
            for key, platform, user_id, balance in affected:
                d["balances"][key] = 0
                operation_id = f"definition-reset:{uuid.uuid4().hex}:{len(d['ledger']) + 1}"
                while operation_id in d["operation_ids"]:
                    operation_id = f"definition-reset:{uuid.uuid4().hex}:{len(d['ledger']) + 1}"
                d["ledger"].append({
                    "operation_id": operation_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "definition_id": definition_id,
                    "platform": platform,
                    "user_id": user_id,
                    "delta": -balance,
                    "balance": 0,
                    "reason": "native points definition reset",
                })
                d["operation_ids"].append(operation_id)
            return len(affected), True
        return self._mutate(op)

    def get_balance(self, definition_id: Any, platform: Any, user_id: Any) -> int:
        definition_id = self._text(definition_id, "Definition ID", 64)
        platform = self._text(platform, "Platform", 48)
        user_id = self._text(user_id, "User ID", 256)
        with self._guard():
            d = self._read()
            if definition_id not in d["definitions"]:
                raise KeyError("Points definition not found.")
            return d["balances"].get(self._balance_key(definition_id, platform, user_id),
                                     d["definitions"][definition_id]["starting_balance"])

    def _change(self, definition_id, platform, user_id, delta, *, operation_id=None, reason="") -> int:
        definition_id = self._text(definition_id, "Definition ID", 64)
        platform = self._text(platform, "Platform", 48)
        user_id = self._text(user_id, "User ID", 256)
        delta = self._amount(delta, allow_zero=True)
        reason = self._text(reason, "Reason", 512) if reason else ""
        op_id = self._text(operation_id, "Operation ID", 128) if operation_id is not None else ""
        key = self._balance_key(definition_id, platform, user_id)
        def op(d):
            if definition_id not in d["definitions"]:
                raise KeyError("Points definition not found.")
            if op_id and op_id in d["operation_ids"]:
                prior = next(entry for entry in d["ledger"] if entry["operation_id"] == op_id)
                if (prior["definition_id"] != definition_id or prior["platform"].casefold() != platform.casefold()
                        or prior["user_id"] != user_id or prior["delta"] != delta or prior["reason"] != reason):
                    raise ValueError("Operation ID was already used for a different points mutation.")
                return prior["balance"], False
            old = d["balances"].get(key, d["definitions"][definition_id]["starting_balance"])
            new = old + delta
            if delta < 0 and new < 0:
                raise InsufficientPointsError("User has insufficient points.")
            if not 0 <= new <= MAX_BALANCE:
                raise ValueError("Points balance would be outside the supported range.")
            if len(d["ledger"]) >= MAX_LEDGER or len(d["operation_ids"]) >= MAX_LEDGER:
                raise ValueError("Points ledger capacity reached.")
            d["balances"][key] = new
            entry_id = op_id or f"ledger-{len(d['ledger']) + 1}"
            d["ledger"].append({"operation_id": entry_id, "timestamp": datetime.now(timezone.utc).isoformat(),
                                "definition_id": definition_id, "platform": platform, "user_id": user_id,
                                "delta": delta, "balance": new, "reason": reason})
            d["operation_ids"].append(entry_id)
            return new, True
        return self._mutate(op)

    def award(self, definition_id, platform, user_id, amount, *, operation_id=None, reason="") -> int:
        amount = self._amount(amount)
        if amount < 0: raise ValueError("Award amount cannot be negative.")
        return self._change(definition_id, platform, user_id, amount, operation_id=operation_id, reason=reason)

    def award_with_multipliers(self, definition_id, platform, user_id, amount, *, group_names=None, operation_id=None, reason="") -> int:
        """Award points using the user's multiplier and every matching points group multiplier.

        Multipliers are evaluated and the resulting ledger mutation is committed
        under the same store lock, so a concurrent multiplier update cannot
        produce a partially applied award.
        """
        definition_id = self._text(definition_id, "Definition ID", 64)
        platform = self._text(platform, "Platform", 48)
        user_id = self._text(user_id, "User ID", 256)
        amount = self._amount(amount, "Award amount")
        if amount < 0:
            raise ValueError("Award amount cannot be negative.")
        reason = self._text(reason, "Reason", 512) if reason else ""
        if group_names is not None:
            if not isinstance(group_names, list) or len(group_names) > MAX_GROUPS:
                raise ValueError("Membership group names are invalid.")
            group_names = list(dict.fromkeys(self._text(name, "Group", 128) for name in group_names))
        op_id = self._text(operation_id, "Operation ID", 128) if operation_id is not None else ""
        balance_key = self._balance_key(definition_id, platform, user_id)
        multiplier_key = self._multiplier_key(definition_id, platform, user_id)

        def op(d):
            definition = d["definitions"].get(definition_id)
            if definition is None:
                raise KeyError("Points definition not found.")
            if op_id and op_id in d["operation_ids"]:
                return d["balances"].get(balance_key, definition["starting_balance"]), False
            multiplier = float(d["user_multipliers"].get(multiplier_key, 1.0))
            if group_names is None:
                platform_key = platform.casefold()
                resolved_groups = []
                for membership_key, members in d["memberships"].items():
                    try:
                        member_platform, group_name = json.loads(membership_key)
                    except (TypeError, ValueError):
                        continue
                    if member_platform == platform_key and user_id in members:
                        resolved_groups.append(group_name)
            else:
                resolved_groups = group_names
            for group_name in resolved_groups:
                group_key = json.dumps([definition_id, group_name.casefold()], separators=(",", ":"))
                multiplier *= float(d["group_multipliers"].get(group_key, 1.0))
                if not math.isfinite(multiplier):
                    raise ValueError("Combined points multiplier is outside the supported range.")
            adjusted = math.floor(amount * multiplier)
            if not 0 <= adjusted <= MAX_BALANCE:
                raise ValueError("Adjusted points award is outside the supported range.")
            old = d["balances"].get(balance_key, definition["starting_balance"])
            new = old + adjusted
            if new > MAX_BALANCE:
                raise ValueError("Points balance would exceed the supported range.")
            if len(d["ledger"]) >= MAX_LEDGER or len(d["operation_ids"]) >= MAX_LEDGER:
                raise ValueError("Points ledger capacity reached.")
            entry_id = op_id or f"ledger-{len(d['ledger']) + 1}"
            d["balances"][balance_key] = new
            d["ledger"].append({
                "operation_id": entry_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "definition_id": definition_id,
                "platform": platform,
                "user_id": user_id,
                "delta": adjusted,
                "balance": new,
                "reason": reason or f"multiplied award (base={amount}, multiplier={multiplier:g})",
            })
            d["operation_ids"].append(entry_id)
            return new, True

        return self._mutate(op)

    def spend(self, definition_id, platform, user_id, amount, *, operation_id=None, reason="") -> int:
        amount = self._amount(amount)
        if amount < 0: raise ValueError("Spend amount cannot be negative.")
        return self._change(definition_id, platform, user_id, -amount, operation_id=operation_id, reason=reason)

    def update(self, definition_id, platform, user_id, delta, *, operation_id=None, reason="") -> int:
        return self._change(definition_id, platform, user_id, self._amount(delta, "Update amount"),
                            operation_id=operation_id, reason=reason)

    def award_many(self, definition_id, members, amount, *, group_names_by_member: Mapping | None = None, operation_id=None, reason="native bulk points award") -> int:
        """Atomically award one bounded batch of distinct platform/user identities."""
        definition_id = self._text(definition_id, "Definition ID", 64)
        amount = self._amount(amount, "Award amount")
        if amount < 0:
            raise ValueError("Award amount cannot be negative.")
        if not isinstance(members, list) or not 1 <= len(members) <= 1000:
            raise ValueError("Bulk award requires between 1 and 1000 members.")
        normalized = []
        seen = set()
        for member in members:
            if not isinstance(member, (tuple, list)) or len(member) != 2:
                raise ValueError("Bulk award member identity is invalid.")
            platform = self._text(member[0], "Platform", 48)
            user_id = self._text(member[1], "User ID", 256)
            key = self._balance_key(definition_id, platform, user_id)
            if key not in seen:
                seen.add(key)
                normalized.append((key, platform, user_id))
        if group_names_by_member is not None:
            if not isinstance(group_names_by_member, Mapping) or len(group_names_by_member) > 1000:
                raise ValueError("Bulk membership multiplier map is invalid.")
            normalized_group_names = {}
            for identity, names in group_names_by_member.items():
                if not isinstance(identity, (tuple, list)) or len(identity) != 2 or not isinstance(names, list) or len(names) > MAX_GROUPS:
                    raise ValueError("Bulk membership multiplier entry is invalid.")
                normalized_identity = (self._text(identity[0], "Platform", 48).casefold(), self._text(identity[1], "User ID", 256))
                normalized_group_names[normalized_identity] = list(dict.fromkeys(self._text(name, "Group", 128) for name in names))
        else:
            normalized_group_names = None
        batch_id = self._text(operation_id, "Operation ID", 128) if operation_id is not None else f"bulk-award:{uuid.uuid4().hex}"
        def op(d):
            definition = d["definitions"].get(definition_id)
            if definition is None:
                raise KeyError("Points definition not found.")
            changes = []
            for index, (key, platform, user_id) in enumerate(normalized):
                # The member index is stable across retries. Using len(changes)
                # would shift later operation IDs when a prior partial batch
                # already contained an earlier member's entry.
                entry_id = f"{batch_id}:{index}"
                if entry_id in d["operation_ids"]:
                    continue
                old = d["balances"].get(key, definition["starting_balance"])
                multiplier_key = self._multiplier_key(definition_id, platform, user_id)
                multiplier = float(d["user_multipliers"].get(multiplier_key, 1.0))
                if normalized_group_names is None:
                    platform_key = platform.casefold()
                    resolved_groups = []
                    for membership_key, group_members in d["memberships"].items():
                        try:
                            member_platform, group_name = json.loads(membership_key)
                        except (TypeError, ValueError):
                            continue
                        if member_platform == platform_key and user_id in group_members:
                            resolved_groups.append(group_name)
                else:
                    resolved_groups = normalized_group_names.get((platform.casefold(), user_id), [])
                for group_name in resolved_groups:
                    group_key = json.dumps([definition_id, group_name.casefold()], separators=(",", ":"))
                    multiplier *= float(d["group_multipliers"].get(group_key, 1.0))
                    if not math.isfinite(multiplier):
                        raise ValueError("Combined points multiplier is outside the supported range.")
                adjusted_amount = math.floor(amount * multiplier)
                if not 0 <= adjusted_amount <= MAX_BALANCE:
                    raise ValueError("Adjusted points award is outside the supported range.")
                new = old + adjusted_amount
                if new > MAX_BALANCE:
                    raise ValueError("A recipient balance would exceed the supported range.")
                changes.append((key, platform, user_id, entry_id, new, adjusted_amount))
            # Capacity is based only on genuinely new ledger entries. A fully
            # committed idempotent retry must remain a no-op even when the
            # ledger has since reached its capacity.
            if len(d["ledger"]) + len(changes) > MAX_LEDGER or len(d["operation_ids"]) + len(changes) > MAX_LEDGER:
                raise ValueError("Points ledger capacity cannot record the entire bulk award.")
            for key, platform, user_id, entry_id, new, adjusted_amount in changes:
                d["balances"][key] = new
                d["ledger"].append({"operation_id": entry_id, "timestamp": datetime.now(timezone.utc).isoformat(),
                                    "definition_id": definition_id, "platform": platform, "user_id": user_id,
                                    "delta": adjusted_amount, "balance": new, "reason": reason})
                d["operation_ids"].append(entry_id)
            return len(changes), bool(changes)
        return self._mutate(op)

    def set_balance(self, definition_id, platform, user_id, amount, *, operation_id=None, reason="") -> int:
        definition_id = self._text(definition_id, "Definition ID", 64)
        platform = self._text(platform, "Platform", 48)
        user_id = self._text(user_id, "User ID", 256)
        amount = self._amount(amount)
        if amount < 0:
            raise ValueError("Points balance cannot be negative.")
        op_id = self._text(operation_id, "Operation ID", 128) if operation_id is not None else ""
        key = self._balance_key(definition_id, platform, user_id)
        def op(d):
            if definition_id not in d["definitions"]:
                raise KeyError("Points definition not found.")
            if op_id and op_id in d["operation_ids"]:
                return d["balances"].get(key, d["definitions"][definition_id]["starting_balance"]), False
            old = d["balances"].get(key, d["definitions"][definition_id]["starting_balance"])
            delta = amount - old
            if len(d["ledger"]) >= MAX_LEDGER or len(d["operation_ids"]) >= MAX_LEDGER:
                raise ValueError("Points ledger capacity reached.")
            d["balances"][key] = amount
            entry_id = op_id or f"ledger-{len(d['ledger']) + 1}"
            d["ledger"].append({"operation_id": entry_id, "timestamp": datetime.now(timezone.utc).isoformat(),
                                "definition_id": definition_id, "platform": platform, "user_id": user_id,
                                "delta": delta, "balance": amount, "reason": reason})
            d["operation_ids"].append(entry_id)
            return amount, True
        return self._mutate(op)

    def transfer(self, definition_id, source_platform, source_id, target_platform, target_id, amount, *, operation_id=None) -> tuple[int, int]:
        definition_id = self._text(definition_id, "Definition ID", 64)
        source_platform = self._text(source_platform, "Source platform", 48)
        target_platform = self._text(target_platform, "Target platform", 48)
        source_id = self._text(source_id, "Source user ID", 256)
        target_id = self._text(target_id, "Target user ID", 256)
        amount = self._amount(amount, allow_zero=False)
        if amount < 0: raise ValueError("Transfer amount must be positive.")
        if source_platform.casefold() == target_platform.casefold() and source_id == target_id:
            raise ValueError("Cannot transfer points to the same user.")
        op_id = self._text(operation_id, "Operation ID", 128) if operation_id is not None else ""
        source_key = self._balance_key(definition_id, source_platform, source_id)
        target_key = self._balance_key(definition_id, target_platform, target_id)
        def op(d):
            if definition_id not in d["definitions"]: raise KeyError("Points definition not found.")
            if op_id and (op_id + ":source" in d["operation_ids"] or op_id + ":target" in d["operation_ids"]):
                prior = {entry["operation_id"]: entry for entry in d["ledger"]
                         if entry["operation_id"] in {op_id + ":source", op_id + ":target"}}
                source_entry, target_entry = prior.get(op_id + ":source"), prior.get(op_id + ":target")
                if (source_entry is None or target_entry is None
                        or source_entry["definition_id"] != definition_id
                        or target_entry["definition_id"] != definition_id
                        or source_entry["platform"].casefold() != source_platform.casefold()
                        or target_entry["platform"].casefold() != target_platform.casefold()
                        or source_entry["user_id"] != source_id or target_entry["user_id"] != target_id
                        or source_entry["delta"] != -amount or target_entry["delta"] != amount
                        or source_entry["reason"] != "transfer" or target_entry["reason"] != "transfer"):
                    raise ValueError("Operation ID was already used for a different points transfer.")
                return (source_entry["balance"], target_entry["balance"]), False
            definition = d["definitions"][definition_id]
            source = d["balances"].get(source_key, definition["starting_balance"])
            target = d["balances"].get(target_key, definition["starting_balance"])
            if source < amount: raise ValueError("Insufficient points.")
            if target + amount > MAX_BALANCE: raise ValueError("Target points balance exceeds the supported range.")
            if len(d["ledger"]) + 2 > MAX_LEDGER or len(d["operation_ids"]) + 2 > MAX_LEDGER:
                raise ValueError("Points ledger capacity reached.")
            source -= amount; target += amount
            timestamp = datetime.now(timezone.utc).isoformat()
            transfer_id = op_id or f"transfer-{len(d['ledger']) + 1}"
            for suffix, platform, user_id, delta, balance in (("source", source_platform, source_id, -amount, source),
                                                               ("target", target_platform, target_id, amount, target)):
                ledger_id = transfer_id + ":" + suffix
                d["ledger"].append({"operation_id": ledger_id, "timestamp": timestamp,
                                    "definition_id": definition_id, "platform": platform, "user_id": user_id,
                                    "delta": delta, "balance": balance, "reason": "transfer"})
                d["operation_ids"].append(ledger_id)
            d["balances"][source_key] = source; d["balances"][target_key] = target
            return (source, target), True
        return self._mutate(op)

    def set_user_multiplier(self, definition_id, platform, user_id, multiplier):
        definition_id = self._text(definition_id, "Definition ID", 64)
        key = self._multiplier_key(definition_id, self._text(platform, "Platform", 48), self._text(user_id, "User ID", 256))
        if type(multiplier) not in (int, float) or not math.isfinite(multiplier) or not 0 <= multiplier <= 1000:
            raise ValueError("Multiplier must be finite and between 0 and 1000.")
        return self._mutate(lambda d: (d["user_multipliers"].__setitem__(key, float(multiplier)) or float(multiplier), True))

    def get_user_multiplier(self, definition_id, platform, user_id):
        key = self._multiplier_key(self._text(definition_id, "Definition ID", 64), self._text(platform, "Platform", 48), self._text(user_id, "User ID", 256))
        with self._guard(): return self._read()["user_multipliers"].get(key, 1.0)

    def set_group_multiplier(self, definition_id, group, multiplier):
        definition_id = self._text(definition_id, "Definition ID", 64)
        group = self._text(group, "Group", 128)
        if type(multiplier) not in (int, float) or not math.isfinite(multiplier) or not 0 <= multiplier <= 1000:
            raise ValueError("Multiplier must be finite and between 0 and 1000.")
        key = json.dumps([definition_id, group.casefold()], separators=(",", ":"))
        def op(d):
            if definition_id not in d["definitions"]: raise KeyError("Points definition not found.")
            d["group_multipliers"][key] = float(multiplier)
            return float(multiplier), True
        return self._mutate(op)

    def get_group_multiplier(self, definition_id, group):
        definition_id = self._text(definition_id, "Definition ID", 64)
        key = json.dumps([definition_id, self._text(group, "Group", 128).casefold()], separators=(",", ":"))
        with self._guard():
            d = self._read()
            if definition_id not in d["definitions"]: raise KeyError("Points definition not found.")
            return d["group_multipliers"].get(key, 1.0)

    def remove_group_multiplier(self, definition_id, group):
        definition_id = self._text(definition_id, "Definition ID", 64)
        key = json.dumps([definition_id, self._text(group, "Group", 128).casefold()], separators=(",", ":"))
        def op(d):
            if definition_id not in d["definitions"]: raise KeyError("Points definition not found.")
            if key not in d["group_multipliers"]: return False, False
            del d["group_multipliers"][key]; return True, True
        return self._mutate(op)

    def set_group_members(self, platform, group, user_ids):
        platform = self._text(platform, "Platform", 48); group = self._text(group, "Group", 128)
        if not isinstance(user_ids, list) or len(user_ids) > MAX_BALANCES: raise ValueError("Group member list is invalid.")
        members = sorted({self._text(user_id, "User ID", 256) for user_id in user_ids})
        key = json.dumps([platform.casefold(), group.casefold()], separators=(",", ":"))
        def op(d):
            if len(d["memberships"]) >= MAX_BALANCES and key not in d["memberships"]:
                raise ValueError("Group membership capacity reached.")
            if d["memberships"].get(key) == members:
                return len(members), False
            d["memberships"][key] = members
            return len(members), True
        return self._mutate(op)

    def leaderboard(self, definition_id, count=10, offset=0, platform=None):
        definition_id = self._text(definition_id, "Definition ID", 64)
        if type(count) is not int or not 1 <= count <= 100 or type(offset) is not int or not 0 <= offset <= 100_000:
            raise ValueError("Leaderboard count/offset is outside supported bounds.")
        with self._guard():
            d = self._read(); definition = d["definitions"].get(definition_id)
            if definition is None: raise KeyError("Points definition not found.")
            rows = []
            for key, balance in d["balances"].items():
                try: def_id, row_platform, user_id = json.loads(key)
                except (ValueError, TypeError): continue
                if def_id == definition_id and (platform is None or row_platform == platform.casefold()):
                    rows.append({"platform": row_platform, "user_id": user_id, "points": balance})
            rows.sort(key=lambda row: (-row["points"], row["platform"], row["user_id"]))
            return rows[offset:offset+count]

    def count_users(self, definition_id, platform=None):
        definition_id = self._text(definition_id, "Definition ID", 64)
        with self._guard():
            d = self._read()
            return sum(1 for key in d["balances"] if (lambda parts: parts[0] == definition_id and (platform is None or parts[1] == platform.casefold()))(json.loads(key)))
