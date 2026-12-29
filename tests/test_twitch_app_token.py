from __future__ import annotations

import tempfile
import json
import threading
import unittest
from pathlib import Path

from twitch_credentials import save_twitch_credentials
from twitch_app_token import TwitchAppTokenProvider, TwitchTokenError, TOKEN_URL


class FakeResponse:
    def __init__(self, status=200, payload=None, chunks=None):
        self.status_code = status
        self.payload = payload or {}
        self.body = json.dumps(self.payload).encode("utf-8")
        self.chunks = chunks
        self.closed = False

    def iter_content(self, chunk_size):
        if self.chunks is not None:
            yield from self.chunks
        else:
            for offset in range(0, len(self.body), chunk_size):
                yield self.body[offset:offset + chunk_size]

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class Clock:
    def __init__(self):
        self.value = 100.0

    def __call__(self):
        return self.value


class TwitchAppTokenTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.data = Path(self.temp.name)
        save_twitch_credentials(self.data, {"client_id": "id", "client_secret": "secret"})
        self.clock = Clock()

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def response(token="app-token", expires=3600):
        return FakeResponse(payload={
            "access_token": token, "expires_in": expires, "token_type": "bearer"
        })

    def test_invalid_cache_clock_is_sanitized_before_token_request(self):
        for value in (float("nan"), float("inf"), True, "100"):
            with self.subTest(value=value):
                session = FakeSession([self.response()])
                provider = TwitchAppTokenProvider(
                    self.data, session=session, clock=lambda: value
                )
                with self.assertRaisesRegex(TwitchTokenError, "clock is unavailable"):
                    provider.get_access_token()
                self.assertEqual(session.calls, [])

    def test_cache_clock_exception_is_sanitized(self):
        def broken_clock():
            raise RuntimeError("internal clock detail")
        provider = TwitchAppTokenProvider(
            self.data, session=FakeSession([self.response()]), clock=broken_clock
        )
        with self.assertRaises(TwitchTokenError) as caught:
            provider.get_access_token()
        self.assertNotIn("internal clock detail", str(caught.exception))

    def test_token_expiry_uses_single_pre_request_clock_sample(self):
        class CountingClock:
            def __init__(self):
                self.calls = 0
            def __call__(self):
                self.calls += 1
                return 100.0

        clock = CountingClock()
        provider = TwitchAppTokenProvider(
            self.data, session=FakeSession([self.response()]), clock=clock
        )
        self.assertEqual(provider.get_access_token(), "app-token")
        self.assertEqual(clock.calls, 1)
        self.assertEqual(provider._expires_at, 100.0 + 3600 - 60)

    def test_acquires_and_caches_token_without_repeated_http(self):
        session = FakeSession([self.response()])
        provider = TwitchAppTokenProvider(self.data, session=session, clock=self.clock)
        self.assertEqual(provider.get_access_token(), "app-token")
        self.assertEqual(provider.get_access_token(), "app-token")
        self.assertEqual(len(session.calls), 1)
        url, kwargs = session.calls[0]
        self.assertEqual(url, TOKEN_URL)
        self.assertEqual(kwargs["data"]["grant_type"], "client_credentials")
        self.assertEqual(kwargs["timeout"], (5, 15))
        self.assertTrue(kwargs["stream"])
        self.assertTrue(session.responses == [])


    def test_oversized_streamed_token_response_is_rejected_and_closed(self):
        response = FakeResponse(chunks=[b"x" * 4096 for _ in range(9)])
        provider = TwitchAppTokenProvider(self.data, session=FakeSession([response]), clock=self.clock)
        with self.assertRaises(TwitchTokenError):
            provider.get_access_token()
        self.assertTrue(response.closed)

    def test_interrupted_token_response_is_sanitized_and_closed(self):
        import requests
        def interrupted():
            yield b'{"access_token":'
            raise requests.ConnectionError("network detail")
        response = FakeResponse(chunks=interrupted())
        provider = TwitchAppTokenProvider(self.data, session=FakeSession([response]), clock=self.clock)
        with self.assertRaises(TwitchTokenError) as caught:
            provider.get_access_token()
        self.assertNotIn("network detail", str(caught.exception))
        self.assertTrue(response.closed)

    def test_reacquires_before_expiry(self):
        session = FakeSession([self.response("first", 120), self.response("second", 3600)])
        provider = TwitchAppTokenProvider(self.data, session=session, clock=self.clock)
        self.assertEqual(provider.get_access_token(), "first")
        self.clock.value += 61
        self.assertEqual(provider.get_access_token(), "second")
        self.assertEqual(len(session.calls), 2)

    def test_invalidate_forces_reacquisition(self):
        session = FakeSession([self.response("one"), self.response("two")])
        provider = TwitchAppTokenProvider(self.data, session=session, clock=self.clock)
        self.assertEqual(provider.get_access_token(), "one")
        provider.invalidate()
        self.assertEqual(provider.get_access_token(), "two")

    def test_stale_rejection_does_not_invalidate_newer_cached_token(self):
        session = FakeSession([self.response("old"), self.response("new")])
        provider = TwitchAppTokenProvider(self.data, session=session, clock=self.clock)
        self.assertEqual(provider.get_access_token(), "old")
        provider.invalidate()
        self.assertEqual(provider.get_access_token(), "new")
        provider.invalidate("old")
        self.assertEqual(provider.get_access_token(), "new")
        self.assertEqual(len(session.calls), 2)

    def test_rejected_token_invalidates_matching_cached_token(self):
        session = FakeSession([self.response("old"), self.response("new")])
        provider = TwitchAppTokenProvider(self.data, session=session, clock=self.clock)
        self.assertEqual(provider.get_access_token(), "old")
        provider.invalidate("old")
        self.assertEqual(provider.get_access_token(), "new")
        self.assertEqual(len(session.calls), 2)

    def test_changed_credentials_invalidate_cached_token(self):
        session = FakeSession([self.response("one"), self.response("two")])
        provider = TwitchAppTokenProvider(self.data, session=session, clock=self.clock)
        self.assertEqual(provider.get_access_token(), "one")
        save_twitch_credentials(self.data, {"client_id": "new-id", "client_secret": "new-secret"})
        self.assertEqual(provider.get_access_token(), "two")

    def test_missing_credentials_and_endpoint_errors_are_sanitized(self):
        empty = tempfile.TemporaryDirectory()
        try:
            with self.assertRaisesRegex(TwitchTokenError, "not configured"):
                TwitchAppTokenProvider(Path(empty.name), environ={}).get_access_token()
        finally:
            empty.cleanup()
        provider = TwitchAppTokenProvider(
            self.data, session=FakeSession([FakeResponse(401, {"message": "secret leak"})]),
            clock=self.clock,
        )
        with self.assertRaises(TwitchTokenError) as caught:
            provider.get_access_token()
        self.assertNotIn("secret leak", str(caught.exception))

    def test_transient_token_endpoint_statuses_are_retryable_and_closed(self):
        for status in (408, 425, 429, 503):
            with self.subTest(status=status):
                response = FakeResponse(status=status)
                provider = TwitchAppTokenProvider(
                    self.data, session=FakeSession([response]), clock=self.clock
                )
                from twitch_app_token import TwitchTokenTransientError
                with self.assertRaises(TwitchTokenTransientError):
                    provider.get_access_token()
                self.assertTrue(response.closed)

    def test_token_transport_failure_is_classified_as_transient(self):
        import requests
        from twitch_app_token import TwitchTokenTransientError
        provider = TwitchAppTokenProvider(
            self.data,
            session=FakeSession([requests.ConnectionError("private network detail")]),
            clock=self.clock,
        )
        with self.assertRaises(TwitchTokenTransientError) as caught:
            provider.get_access_token()
        self.assertNotIn("private network detail", str(caught.exception))

    def test_rejects_malformed_or_unsafe_token_response(self):
        for payload in (
            {},
            {"access_token": "x", "expires_in": 100, "token_type": "bearer"},
            {"access_token": "x", "expires_in": 3600, "token_type": "mac"},
            {"access_token": "bad\x7f", "expires_in": 3600, "token_type": "bearer"},
            {"access_token": "tökén", "expires_in": 3600, "token_type": "bearer"},
            {"access_token": "bad,token", "expires_in": 3600, "token_type": "bearer"},
            {"access_token": "bad=middle", "expires_in": 3600, "token_type": "bearer"},
        ):
            provider = TwitchAppTokenProvider(
                self.data, session=FakeSession([FakeResponse(payload=payload)]), clock=self.clock
            )
            with self.assertRaises(TwitchTokenError):
                provider.get_access_token()


    def test_accepts_bearer_token_padding_at_end(self):
        provider = TwitchAppTokenProvider(
            self.data, session=FakeSession([self.response("abc==")]), clock=self.clock
        )
        self.assertEqual(provider.get_access_token(), "abc==")

    def test_rejects_unreasonably_large_token_lifetime(self):
        for expires in (31_536_001, 10 ** 1000):
            with self.subTest(expires_digits=len(str(expires))):
                response = self.response(expires=expires)
                provider = TwitchAppTokenProvider(
                    self.data, session=FakeSession([response]), clock=self.clock
                )
                with self.assertRaises(TwitchTokenError):
                    provider.get_access_token()
                self.assertTrue(response.closed)

    def test_concurrent_callers_share_one_token_request(self):
        session = FakeSession([self.response()])
        provider = TwitchAppTokenProvider(self.data, session=session, clock=self.clock)
        values = []
        threads = [threading.Thread(target=lambda: values.append(provider.get_access_token()))
                   for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(values, ["app-token"] * 8)
        self.assertEqual(len(session.calls), 1)


if __name__ == "__main__":
    unittest.main()
