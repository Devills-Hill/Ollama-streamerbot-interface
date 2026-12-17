#!/usr/bin/env python3
"""Narrow systemd socket-activated bridge for the llama-only apply helper."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAX_REQUEST = 1024
MAX_OUTPUT = 12000


def main():
    raw = sys.stdin.buffer.readline(MAX_REQUEST + 1)
    if len(raw) > MAX_REQUEST or not raw.endswith(b"\n"):
        raise ValueError("Request is missing, oversized or unterminated.")
    request = json.loads(raw.decode("utf-8"))
    if request != {"action": "apply"}:
        raise ValueError("Only the fixed inference apply action is supported.")
    # Capture to a temporary file rather than PIPE: truncating after
    # subprocess.run would still allow unbounded child output in RAM.
    with tempfile.TemporaryFile(mode="w+b") as output:
        result = subprocess.run(
            ["bash", str(ROOT / "docker-apply-inference.sh")],
            cwd=ROOT, stdin=subprocess.DEVNULL, stdout=output,
            stderr=subprocess.STDOUT, timeout=900, check=False,
            env=None,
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
