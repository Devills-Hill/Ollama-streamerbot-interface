# Development and testing

This guide describes local checks for the current `develop` branch. It does not imply that tests have passed on a deployment or against live provider accounts.

## Requirements

- Python 3.12 (the application container uses `python:3.12-slim`).
- Git.
- A clean checkout of this repository on `develop`.

The application runtime dependencies are in `requirements.txt`. Test and coverage tools are in `requirements-dev.txt`, which includes the runtime requirements.

## Create an isolated environment

From the repository root:

```bash
git switch develop
git pull --ff-only
python3.12 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements-dev.txt
```

On Windows PowerShell, use `.venv\\Scripts\\python.exe` in place of `.venv/bin/python`.

## Run checks

Use the consolidated local runner for development feedback:

```bash
bash run-tests.sh --smoke
bash run-tests.sh --focus test_action_execution.py
bash run-tests.sh --all
```

The runner creates a timestamped report directory and ZIP under `test-results/`. Start with `summary.txt`; inspect `failures.txt` and `python-tests.txt` when a check fails. `--smoke` covers provider contracts, offline replay, Actions execution, Commands & Redeems runtime, safety controls and dashboard UI contracts. `--focus` accepts a test filename pattern beginning `test_` and ending `.py`, without a path. Focused modes still run static checks but skip coverage; they do not replace the full regression run.


Run the repository's unittest suite:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Run the same unittest-compatible suite under pytest for concise failure reporting:

```bash
.venv/bin/python -m pytest -q
```

Measure test coverage without changing the test command:

```bash
.venv/bin/python -m coverage run --source=. -m unittest discover -s tests
.venv/bin/python -m coverage report -m
```

Compile application and test Python files:

```bash
.venv/bin/python -m compileall -q -x '(^|/)\.venv(/|$)' .
```

The compile command is a syntax check, not a substitute for tests. Review any generated `__pycache__` files as local artifacts; they are ignored by Git.

## Test boundaries

- Unit tests should use deterministic fakes/mocks and must not require Twitch credentials, a running provider, a browser session, or Streamer.bot.
- Live Twitch OAuth, EventSub, chat, rewards and moderation checks require a separately controlled test account and explicit acceptance evidence.
- Browser/UI, clean container startup, migration, backup/restore and rollback checks are separate acceptance activities.
- Never put credentials or private account data in fixtures, logs, test output or commits.
- Do not interpret a committed test as a passing test. Record the exact command, interpreter version, test count and result when execution is actually performed.

## Current status

The commands above define a repeatable local path. This documentation change does not claim that the suite has been executed. Track implementation, test execution, browser checks, live-provider checks and acceptance separately in [the V2.0 feature status](V2.0_FEATURE_STATUS.md) and [the V2.0 roadmap](../ROADMAP_V2.0.md).
