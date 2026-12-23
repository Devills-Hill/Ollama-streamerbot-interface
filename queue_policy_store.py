"""Durable, validated native action queue policy storage."""
from __future__ import annotations
import json
import os
import tempfile
import threading
import stat
from pathlib import Path
from typing import Any

class QueuePolicyStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.RLock()

    @staticmethod
    def _validate(document: Any) -> dict:
        if not isinstance(document, dict) or set(document) != {"schema_version", "queues"} or document.get("schema_version") != 1 or isinstance(document.get("schema_version"), bool):
            raise ValueError("Queue policy document is invalid.")
        queues = document["queues"]
        if not isinstance(queues, list) or len(queues) > 32:
            raise ValueError("Queue policy list is invalid.")
        result, seen = [], set()
        for item in queues:
            if not isinstance(item, dict) or set(item) != {"id", "capacity", "workers", "action_capacity_percent", "action_worker_percent"}:
                raise ValueError("Queue policy entry is invalid.")
            qid=item["id"]
            if not isinstance(qid,str) or not qid or len(qid)>64 or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-" for c in qid) or qid in seen:
                raise ValueError("Queue policy identifier is invalid.")
            seen.add(qid)
            bounds={"capacity":(1,1000),"workers":(1,8),"action_capacity_percent":(1,100),"action_worker_percent":(1,100)}
            for key,(low,high) in bounds.items():
                value=item[key]
                if isinstance(value,bool) or not isinstance(value,int) or not low<=value<=high:
                    raise ValueError("Queue policy numeric setting is invalid.")
            result.append(dict(item))
        return {"schema_version":1,"queues":result}

    def snapshot(self) -> dict:
        with self._lock:
            try:
                fd=os.open(self.path,os.O_RDONLY | getattr(os,"O_NOFOLLOW",0))
            except FileNotFoundError:
                return {"schema_version":1,"queues":[]}
            try:
                st=os.fstat(fd)
                if not stat.S_ISREG(st.st_mode) or st.st_size>65536 or (st.st_mode & 0o077):
                    raise ValueError("Queue policy file is unsafe.")
                with os.fdopen(fd,"r",encoding="utf-8",closefd=False) as handle:
                    raw=json.load(handle)
            finally:
                os.close(fd)
            return self._validate(raw)

    def reset(self) -> dict:
        """Atomically replace any existing policy document with safe defaults."""
        with self._lock:
            candidate = {"schema_version": 1, "queues": []}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".queue-policy-reset-", suffix=".tmp", dir=self.path.parent)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    os.fchmod(handle.fileno(), 0o600)
                    json.dump(candidate, handle, separators=(",", ":"), sort_keys=True)
                    handle.write("\\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(tmp, self.path)
            except Exception:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
            return candidate

    def replace_all(self, queues: list[dict]) -> dict:
        """Atomically replace the complete durable policy set after validation."""
        with self._lock:
            candidate = self._validate({"schema_version": 1, "queues": queues})
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".queue-policy-replace-", suffix=".tmp", dir=self.path.parent)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    os.fchmod(handle.fileno(), 0o600)
                    json.dump(candidate, handle, separators=(",", ":"), sort_keys=True)
                    handle.write("\\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(tmp, self.path)
            except Exception:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
            return candidate

    def save(self, queue: dict) -> dict:
        with self._lock:
            current=self.snapshot()
            entries={item["id"]:item for item in current["queues"]}
            entries[queue["id"]]=queue
            candidate=self._validate({"schema_version":1,"queues":list(entries.values())})
            self.path.parent.mkdir(parents=True,exist_ok=True)
            fd,tmp=tempfile.mkstemp(prefix=".queue-policy-",suffix=".tmp",dir=self.path.parent)
            try:
                with os.fdopen(fd,"w",encoding="utf-8") as handle:
                    os.fchmod(handle.fileno(),0o600)
                    json.dump(candidate,handle,separators=(",",":"),sort_keys=True)
                    handle.write("\\n");handle.flush();os.fsync(handle.fileno())
                os.replace(tmp,self.path)
            except Exception:
                try: os.unlink(tmp)
                except OSError: pass
                raise
            return candidate
