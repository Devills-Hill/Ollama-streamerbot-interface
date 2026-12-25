"""Durable, bounded quote collection for native action workflows."""
from __future__ import annotations

import json
import os
import secrets
import stat
import tempfile
import threading
from contextlib import contextmanager
from typing import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
MAX_STORE_BYTES = 32 * 1024 * 1024
MAX_QUOTES = 100_000
MAX_QUOTE_LENGTH = 4_000
MAX_METADATA_LENGTH = 256
_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


class QuoteStore:
    """Stable-ID quote store with atomic publication and bounded reads."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        with _LOCKS_GUARD:
            self._lock = _LOCKS.setdefault(str(self.path.absolute()), threading.RLock())

    @contextmanager
    def _guard(self) -> Iterator[None]:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        parent = self.path.parent.lstat()
        if stat.S_ISLNK(parent.st_mode) or not stat.S_ISDIR(parent.st_mode):
            raise OSError("Unsafe quote store directory.")
        if os.name == "posix":
            if parent.st_uid != os.geteuid():
                raise OSError("Unsafe quote store directory owner.")
            os.chmod(self.path.parent, 0o700)
        with self._lock:
            fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise OSError("Unsafe quote store lock.")
                if os.name == "posix":
                    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
                        raise OSError("Unsafe quote store lock permissions.")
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
    def _text(value: Any, label: str, maximum: int, *, empty: bool = False) -> str:
        if not isinstance(value, str) or len(value) > maximum or (not empty and not value.strip()):
            raise ValueError(f"{label} must be bounded text.")
        if any(ord(char) < 32 and char not in "\t\r\n" for char in value) or any(0xD800 <= ord(char) <= 0xDFFF for char in value):
            raise ValueError(f"{label} contains unsupported characters.")
        value.encode("utf-8")
        return value.strip()

    @classmethod
    def _validate_document(cls, document: Any) -> dict[str, Any]:
        if (not isinstance(document, dict) or set(document) != {"schema_version", "next_id", "quotes"}
                or type(document["schema_version"]) is not int or document["schema_version"] != SCHEMA_VERSION
                or type(document["next_id"]) is not int or not 1 <= document["next_id"] <= 2**63 - 1
                or not isinstance(document["quotes"], list) or len(document["quotes"]) > MAX_QUOTES):
            raise ValueError("Quote store schema is invalid.")
        seen: set[int] = set()
        quotes = []
        required = {"id", "timestamp", "author_id", "author", "platform", "game", "text"}
        for item in document["quotes"]:
            if not isinstance(item, dict) or set(item) != required:
                raise ValueError("Quote entry schema is invalid.")
            quote_id = item["id"]
            if type(quote_id) is not int or not 1 <= quote_id < document["next_id"] or quote_id in seen:
                raise ValueError("Quote ID is invalid or duplicated.")
            seen.add(quote_id)
            timestamp = cls._text(item["timestamp"], "Quote timestamp", 80)
            author_id = cls._text(item["author_id"], "Quote author ID", MAX_METADATA_LENGTH, empty=True)
            author = cls._text(item["author"], "Quote author", MAX_METADATA_LENGTH, empty=True)
            platform = cls._text(item["platform"], "Quote platform", 48, empty=True)
            game = cls._text(item["game"], "Quote game", MAX_METADATA_LENGTH, empty=True)
            quote_text = cls._text(item["text"], "Quote text", MAX_QUOTE_LENGTH)
            quotes.append({"id": quote_id, "timestamp": timestamp, "author_id": author_id,
                           "author": author, "platform": platform, "game": game, "text": quote_text})
        return {"schema_version": SCHEMA_VERSION, "next_id": document["next_id"], "quotes": quotes}

    def _read(self) -> dict[str, Any]:
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return {"schema_version": SCHEMA_VERSION, "next_id": 1, "quotes": []}
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_STORE_BYTES:
                raise OSError("Quote store is unsafe or oversized.")
            if os.name == "posix" and (info.st_uid != os.geteuid() or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o077):
                raise OSError("Quote store permissions are unsafe.")
            with os.fdopen(fd, "rb") as stream:
                fd = -1
                raw = stream.read(MAX_STORE_BYTES + 1)
        finally:
            if fd >= 0:
                os.close(fd)
        if len(raw) > MAX_STORE_BYTES:
            raise ValueError("Quote store exceeds its size limit.")
        try:
            document = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            raise ValueError("Quote store is invalid.") from None
        return self._validate_document(document)

    def _write(self, document: dict[str, Any]) -> None:
        raw = json.dumps(document, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        if len(raw) > MAX_STORE_BYTES:
            raise ValueError("Quote store exceeds its size limit.")
        fd, temporary = tempfile.mkstemp(prefix=".quotes-", dir=self.path.parent)
        try:
            if hasattr(os, "fchmod"):
                os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            directory_fd = os.open(self.path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass

    def _mutate(self, operation):
        with self._guard():
            document = self._read()
            result, changed = operation(document)
            if changed:
                validated = self._validate_document(document)
                self._write(validated)
            return result

    def add(self, text: Any, *, author_id: Any = "", author: Any = "",
            platform: Any = "", game: Any = "") -> dict[str, Any]:
        quote_text = self._text(text, "Quote text", MAX_QUOTE_LENGTH)
        metadata = {
            "author_id": self._text(author_id, "Quote author ID", MAX_METADATA_LENGTH, empty=True),
            "author": self._text(author, "Quote author", MAX_METADATA_LENGTH, empty=True),
            "platform": self._text(platform, "Quote platform", 48, empty=True),
            "game": self._text(game, "Quote game", MAX_METADATA_LENGTH, empty=True),
        }
        def operation(document):
            if len(document["quotes"]) >= MAX_QUOTES or document["next_id"] >= 2**63 - 1:
                raise ValueError("Quote store capacity is reached.")
            quote = {"id": document["next_id"], "timestamp": datetime.now(timezone.utc).isoformat(),
                     **metadata, "text": quote_text}
            document["next_id"] += 1
            document["quotes"].append(quote)
            return dict(quote), True
        return self._mutate(operation)

    def delete(self, quote_id: Any) -> bool:
        if type(quote_id) is not int or not 1 <= quote_id < 2**63 - 1:
            raise ValueError("Quote ID must be a positive integer.")
        def operation(document):
            for index, quote in enumerate(document["quotes"]):
                if quote["id"] == quote_id:
                    document["quotes"].pop(index)
                    return True, True
            return False, False
        return self._mutate(operation)

    def get(self, *, quote_id: Any = None, random_source: Any = None) -> dict[str, Any] | None:
        """Return a quote, using the invocation RNG when one is supplied.

        The default remains cryptographically random for non-replay callers.
        Native Actions inject their per-invocation source so offline replay can
        reproduce random quote selection from its configured seed.
        """
        with self._guard():
            quotes = self._read()["quotes"]
            if quote_id is None:
                if not quotes:
                    return None
                if random_source is None:
                    index = secrets.randbelow(len(quotes))
                else:
                    chooser = getattr(random_source, "randrange", None)
                    if not callable(chooser):
                        raise ValueError("Quote selection source is unavailable.")
                    index = chooser(len(quotes))
                    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(quotes):
                        raise ValueError("Quote selection source returned an invalid index.")
                return dict(quotes[index])
            if type(quote_id) is not int or not 1 <= quote_id < 2**63 - 1:
                raise ValueError("Quote ID must be a positive integer.")
            quote = next((item for item in quotes if item["id"] == quote_id), None)
            return dict(quote) if quote is not None else None

    def count(self) -> int:
        with self._guard():
            return len(self._read()["quotes"])
