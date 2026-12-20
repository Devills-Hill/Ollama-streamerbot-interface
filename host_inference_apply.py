#!/usr/bin/env python3
"""Narrow systemd socket-activated bridge for the llama-only apply helper."""
import fcntl
import json
import os
import resource
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAX_REQUEST = 1024
MAX_OUTPUT = 12000
MAX_CAPTURE_FILE = 1024 * 1024
APPLY_LOCK_WAIT = 30


@contextmanager
def _exclusive_apply_lock():
    """Serialize host apply transactions across socket-activated processes."""
    runtime_dir = ROOT / "runtime"
    runtime_dir.mkdir(mode=0o755, parents=True, exist_ok=True)
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(runtime_dir / "inference-apply.lock", flags, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Inference apply lock is not a regular file.")
        deadline = time.monotonic() + APPLY_LOCK_WAIT
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Another inference apply is still running; no new apply was started.")
                time.sleep(0.1)
        yield
    finally:
        os.close(fd)




def _limit_child_output_file_size():
    """Keep combined child stdout/stderr from exhausting the host temp volume."""
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_CAPTURE_FILE, MAX_CAPTURE_FILE))


def main():
    raw = sys.stdin.buffer.readline(MAX_REQUEST + 1)
    if len(raw) > MAX_REQUEST or not raw.endswith(b"\n"):
        raise ValueError("Request is missing, oversized or unterminated.")
    request = json.loads(raw.decode("utf-8"))
    if request != {"action": "apply"}:
        raise ValueError("Only the fixed inference apply action is supported.")
    # Capture to a temporary file rather than PIPE: truncating after
    # subprocess.run would still allow unbounded child output in RAM.
    with _exclusive_apply_lock():
        with tempfile.TemporaryFile(mode="w+b") as output:
            result = subprocess.run(
                ["bash", str(ROOT / "docker-apply-inference.sh")],
                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=output,
                stderr=subprocess.STDOUT, timeout=900, check=False,
                env=None, preexec_fn=_limit_child_output_file_size,
            )
            output.seek(0, 2)
            output_size = output.tell()
            output.seek(max(0, output_size - MAX_OUTPUT))
            captured = output.read(MAX_OUTPUT).decode("utf-8", errors="replace")
    response = {
        "success": result.returncode == 0,
        "exit_code": result.returncode,
        "output": captured,
    }
    sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.TimeoutExpired:
        sys.stdout.write(json.dumps({"success": False, "error": "Inference apply exceeded the 15-minute host limit."}) + "\n")
        sys.stdout.flush()
        raise SystemExit(1)
    except Exception as exc:
        sys.stdout.write(json.dumps({"success": False, "error": str(exc)[:300]}) + "\n")
        sys.stdout.flush()
        raise SystemExit(1)
