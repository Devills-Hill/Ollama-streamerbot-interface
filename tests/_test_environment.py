"""Shared isolated environment for tests that import the web application.

Importing webapp initializes its dashboard token. Keep that initialization
inside a disposable test directory rather than the production /data mount.
"""
import os
import tempfile

_TEST_DATA = tempfile.TemporaryDirectory(prefix="nr5-web-tests-")
os.environ["APP_DATA_DIR"] = _TEST_DATA.name
os.environ["WEB_UI_TOKEN"] = "test-token-that-is-long-enough-123456"
os.environ["WEB_AUTH_MODE"] = "token"
