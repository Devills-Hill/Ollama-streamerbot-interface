import base64
import hashlib
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from twitch_credentials import save_twitch_credentials
from twitch_user_oauth import (
    OPTIONAL_MODERATOR_SCOPES, OPTIONAL_BROADCASTER_SCOPES, REQUIRED_BROADCASTER_SCOPES, REQUIRED_CHAT_SCOPES, OPTIONAL_FOLLOW_SCOPES, REQUESTED_CHAT_SCOPES, REQUESTED_BROADCASTER_SCOPES, TwitchOAuthTransactionStore, TwitchUserOAuthClient,
    TwitchUserOAuthError, TwitchUserOAuthTransientError, TwitchUserTokenStore, TOKEN_URL, VALIDATE_URL,
    _atomic_private_json, _read_private_json, _exclusive_oauth_store_lock,
)


class FakeResponse:
    def __init__(self, status=200, payload=None, chunks=None):
        self.status_code = status
        self.payload = payload or {}
        self.chunks = chunks
        self.closed = False
        self.close_error = False

    def iter_content(self, chunk_size=4096):
        if self.chunks is not None:
            yield from self.chunks
        else:
            yield json.dumps(self.payload).encode("utf-8")

    def close(self):
        self.closed = True
        if self.close_error:
            raise OSError("response cleanup failed")


class TwitchOAuthTransactionTests(unittest.TestCase):
    def test_private_oauth_storage_rejects_duplicate_keys_and_nonstandard_constants(self):
        invalid_documents = (
            '{"access_token":"first","access_token":"second"}',
            '{"access_token":"token","metadata":{"expires_at":1,"expires_at":2}}',
            '{"access_token":"token","extension":NaN}',
            '{"access_token":"token","extension":Infinity}',
            '{"access_token":"token","extension":-Infinity}',
        )
        invalid_documents += (
            '{"nested":' + '[' * 1100 + '0' + ']' * 1100 + '}',
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "oauth.json"
            for raw in invalid_documents:
                with self.subTest(raw=raw):
                    path.write_text(raw, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "OAuth storage is unreadable"):
                        _read_private_json(path, 32768)

    def test_callback_transaction_is_single_use_across_store_instances(self):
        stores = [
            TwitchOAuthTransactionStore(self.root, clock=self.clock),
            TwitchOAuthTransactionStore(self.root, clock=self.clock),
        ]
        binding = "s" * 48
        transaction = stores[0].create(session_binding=binding)
        barrier = threading.Barrier(2)
        consumed = []
        rejected = []
        result_lock = threading.Lock()

        def consume(store):
            barrier.wait()
            try:
                verifier = store.consume(
                    state=transaction["state"], session_binding=binding,
                )
                with result_lock:
                    consumed.append(verifier)
            except TwitchUserOAuthError:
                with result_lock:
                    rejected.append(True)

        workers = [threading.Thread(target=consume, args=(store,)) for store in stores]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=5)
        self.assertTrue(all(not worker.is_alive() for worker in workers))
        self.assertEqual(len(consumed), 1)
        self.assertGreaterEqual(len(consumed[0]), 43)
        self.assertEqual(len(rejected), 1)


    def test_pending_transaction_capacity_is_shared_across_store_instances(self):
        stores = [
            TwitchOAuthTransactionStore(self.root, clock=self.clock),
            TwitchOAuthTransactionStore(self.root, clock=self.clock),
        ]
        binding = "b" * 48
        successes = []
        failures = []
        result_lock = threading.Lock()
        barrier = threading.Barrier(20)

        def create(index):
            barrier.wait()
            try:
                transaction = stores[index % 2].create(session_binding=binding)
                with result_lock:
                    successes.append(transaction["state"])
            except TwitchUserOAuthError:
                with result_lock:
                    failures.append(index)

        workers = [threading.Thread(target=create, args=(index,)) for index in range(20)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=8)
        self.assertTrue(all(not worker.is_alive() for worker in workers))
        self.assertEqual(len(successes), 16)
        self.assertEqual(len(failures), 4)
        self.assertEqual(len(set(successes)), 16)


    def test_transaction_creation_rejects_unusable_clock_without_writing_state(self):
        for clock in (
            Mock(side_effect=RuntimeError("clock unavailable")),
            Mock(return_value=float("nan")), Mock(return_value=float("inf")),
            Mock(return_value=True), Mock(return_value="1000"),
            Mock(return_value=-1), Mock(return_value=253402300800),
        ):
            with self.subTest(clock=clock):
                store = TwitchOAuthTransactionStore(self.root, clock=clock)
                with self.assertRaises(TwitchUserOAuthTransientError):
                    store.create(session_binding="c" * 48)
                self.assertEqual(list(self.root.glob("twitch-oauth-pending-*.json")), [])

    def test_transaction_pruning_removes_out_of_range_expiry_records(self):
        store = TwitchOAuthTransactionStore(self.root, clock=self.clock)
        transaction = store.create(session_binding="e" * 48)
        path = store._path_for_state(transaction["state"])
        record = json.loads(path.read_text(encoding="utf-8"))
        record["expires_at"] = 253402300800
        path.write_text(json.dumps(record), encoding="utf-8")
        with store._lock:
            active = store._prune_expired_locked(1000)
        self.assertEqual(active, [])
        self.assertFalse(path.exists())

    def test_transaction_creation_recovers_from_corrupt_pending_state(self):
        store = TwitchOAuthTransactionStore(self.root, clock=self.clock)
        stale = store.create(session_binding="g" * 48)
        corrupt_path = store._path_for_state(stale["state"])
        corrupt_path.write_text('{"state":', encoding="utf-8")

        replacement = store.create(session_binding="h" * 48)

        self.assertFalse(corrupt_path.exists())
        self.assertTrue(store._path_for_state(replacement["state"]).is_file())

    def test_transaction_consume_rejects_and_removes_corrupt_pending_state(self):
        store = TwitchOAuthTransactionStore(self.root, clock=self.clock)
        transaction = store.create(session_binding="i" * 48)
        path = store._path_for_state(transaction["state"])
        path.write_text('{"state":', encoding="utf-8")

        with self.assertRaisesRegex(TwitchUserOAuthError, "invalid or expired"):
            store.consume(
                state=transaction["state"], session_binding="i" * 48,
            )
        self.assertFalse(path.exists())

    def test_transaction_consume_rejects_out_of_range_expiry_record(self):
        store = TwitchOAuthTransactionStore(self.root, clock=self.clock)
        transaction = store.create(session_binding="f" * 48)
        path = store._path_for_state(transaction["state"])
        record = json.loads(path.read_text(encoding="utf-8"))
        record["expires_at"] = 253402300800
        path.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaises(TwitchUserOAuthError):
            store.consume(state=transaction["state"], session_binding="f" * 48)
        self.assertFalse(path.exists())

    def test_transaction_creation_rejects_clock_that_would_overflow_expiry_range(self):
        store = TwitchOAuthTransactionStore(
            self.root, clock=Mock(return_value=253402300799),
        )
        with self.assertRaises(TwitchUserOAuthTransientError):
            store.create(session_binding="d" * 48)
        self.assertEqual(list(self.root.glob("twitch-oauth-pending-*.json")), [])

    def test_transaction_consume_clock_failure_is_retryable_and_preserves_state(self):
        store = TwitchOAuthTransactionStore(self.root, clock=self.clock)
        transaction = store.create(session_binding="c" * 48)
        store.clock = Mock(side_effect=RuntimeError("clock unavailable"))
        with self.assertRaises(TwitchUserOAuthTransientError):
            store.consume(state=transaction["state"], session_binding="c" * 48)
        self.assertTrue(store._path_for_state(transaction["state"]).is_file())
        store.clock = Mock(return_value=1000)
        self.assertTrue(store.consume(state=transaction["state"], session_binding="c" * 48))

    def test_broadcaster_authorization_omits_unsupported_stream_schedule_scope(self):
        from urllib.parse import parse_qs, urlsplit
        self.assertNotIn("channel:read:stream_schedule", OPTIONAL_BROADCASTER_SCOPES)
        client = TwitchUserOAuthClient(
            self.root, required_scopes=REQUIRED_BROADCASTER_SCOPES,
            authorization_scopes=REQUESTED_BROADCASTER_SCOPES,
        )
        url = client.authorization_url(
            redirect_uri="http://localhost/callback",
            state="s" * 32, code_challenge="c" * 43,
        )
        scopes = set(parse_qs(urlsplit(url).query)["scope"][0].split())
        self.assertNotIn("channel:read:stream_schedule", scopes)
        self.assertTrue(REQUIRED_BROADCASTER_SCOPES.issubset(scopes))


    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.clock = Mock(return_value=1000)

    def test_private_json_read_preserves_primary_fdopen_error_when_close_fails(self):
        target = self.root / "oauth-state.json"
        target.write_text('{"state":"opaque"}', encoding="utf-8")
        real_close = os.close
        closed = []
        def close_then_raise(fd):
            real_close(fd)
            closed.append(fd)
            raise OSError("descriptor cleanup failed")
        with patch("twitch_user_oauth.os.fdopen", side_effect=RuntimeError("fdopen failed")), \
                patch("twitch_user_oauth.os.close", side_effect=close_then_raise):
            with self.assertRaisesRegex(RuntimeError, "fdopen failed"):
                _read_private_json(target, 4096)
        self.assertEqual(len(closed), 1)


    def test_atomic_oauth_json_survives_directory_descriptor_close_error(self):
        target = self.root / "oauth-state.json"
        real_close = os.close
        close_calls = []
        def close_then_raise(fd):
            real_close(fd)
            close_calls.append(fd)
            raise OSError("directory descriptor cleanup failed")
        with patch("twitch_user_oauth.os.close", side_effect=close_then_raise):
            _atomic_private_json(target, {"state": "opaque"}, 4096)
        self.assertEqual(len(close_calls), 1)
        self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"state": "opaque"})
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)


    def test_atomic_oauth_json_fsyncs_file_and_parent_directory(self):
        target = self.root / "oauth-state.json"
        real_fsync = os.fsync
        fsync_calls = []
        def record_fsync(fd):
            fsync_calls.append(os.fstat(fd).st_mode)
            return real_fsync(fd)
        with patch("twitch_user_oauth.os.fsync", side_effect=record_fsync):
            _atomic_private_json(target, {"state": "opaque"}, 4096)
        self.assertEqual(len(fsync_calls), 2)
        self.assertTrue(target.is_file())
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"state": "opaque"})

    def test_oauth_transaction_namespaces_are_isolated_by_grant(self):
        root = Path(tempfile.mkdtemp())
        bot_transactions = TwitchOAuthTransactionStore(root)
        broadcaster_transactions = TwitchOAuthTransactionStore(
            root, prefix="twitch-broadcaster-oauth-pending-",
        )
        bot = bot_transactions.create(session_binding="b" * 43)
        broadcaster = broadcaster_transactions.create(session_binding="b" * 43)
        with self.assertRaises(TwitchUserOAuthError):
            bot_transactions.consume(state=broadcaster["state"], session_binding="b" * 43)
        with self.assertRaises(TwitchUserOAuthError):
            broadcaster_transactions.consume(state=bot["state"], session_binding="b" * 43)
        self.assertTrue(bot_transactions.consume(state=bot["state"], session_binding="b" * 43))
        self.assertTrue(broadcaster_transactions.consume(state=broadcaster["state"], session_binding="b" * 43))

    def test_token_expiry_clock_failure_is_retryable_and_does_not_refresh(self):
        self.client.store.save({
            "access_token": "still-valid", "refresh_token": "refresh",
            "expires_at": 5000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        for clock in (
            Mock(side_effect=RuntimeError("clock unavailable")),
            Mock(return_value=float("nan")),
            Mock(return_value=float("inf")),
            Mock(return_value=True),
            Mock(return_value="1000"),
        ):
            with self.subTest(clock=clock):
                self.client.clock = clock
                self.session.get.return_value = FakeResponse(payload=self.validated)
                with self.assertRaises(TwitchUserOAuthTransientError):
                    self.client.get_valid_access_token()
                self.session.post.assert_not_called()
                self.assertEqual(self.client.store.read()["access_token"], "still-valid")
    def test_user_token_refresh_transport_failure_is_retryable(self):
        class BrokenSession:
            def post(self, *args, **kwargs):
                import requests
                raise requests.Timeout("simulated refresh timeout")
        client = TwitchUserOAuthClient(self.root, session=BrokenSession(), clock=self.clock)
        client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "viewer",
        })
        save_twitch_credentials(self.root, {"client_id": "client", "client_secret": "secret"})
        with self.assertRaises(TwitchUserOAuthTransientError):
            client.get_valid_access_token()

    def test_authorization_url_can_force_twitch_consent_verification(self):
        from urllib.parse import parse_qs, urlsplit
        save_twitch_credentials(self.root, {"client_id": "client", "client_secret": "secret"})
        client = TwitchUserOAuthClient(self.root)
        url = client.authorization_url(
            redirect_uri="http://localhost/callback",
            state="s" * 32, code_challenge="c" * 43, force_verify=True,
        )
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query.get("force_verify"), ["true"])
        self.assertEqual(query.get("response_type"), ["code"])

    def test_optional_moderator_scope_is_requested_without_becoming_required(self):
        from urllib.parse import parse_qs, urlsplit
        required = frozenset({
            "moderator:manage:banned_users", "moderator:read:moderators",
        })
        requested = required | {"moderator:manage:shoutouts", "moderator:manage:chat_messages", "moderator:manage:chat_settings", "moderation:read", "moderator:read:shield_mode", "moderator:read:suspicious_users", "moderator:read:unban_requests", "moderator:read:warnings"} | OPTIONAL_MODERATOR_SCOPES
        client = TwitchUserOAuthClient(
            self.root, required_scopes=required, authorization_scopes=frozenset(requested),
        )
        url = client.authorization_url(
            redirect_uri="http://localhost/callback",
            state="s" * 32, code_challenge="c" * 43,
        )
        scopes = set(parse_qs(urlsplit(url).query)["scope"][0].split())
        self.assertIn("moderator:manage:shoutouts", scopes)
        self.assertIn("moderator:manage:chat_settings", scopes)
        self.assertIn("moderation:read", scopes)
        self.assertIn("moderator:read:shield_mode", scopes)
        self.assertIn("moderator:read:suspicious_users", scopes)
        self.assertIn("moderator:read:unban_requests", scopes)
        self.assertIn("moderator:read:warnings", scopes)
        self.assertIn("user:manage:chat_color", scopes)
        status = client.store.status()
        self.assertNotIn("user:manage:chat_color", status["missing_required_scopes"])
        self.assertEqual(status["missing_required_scopes"], sorted(required))
        self.assertNotIn("moderator:manage:shoutouts", status["missing_required_scopes"])
        self.assertNotIn("moderation:read", status["missing_required_scopes"])
        self.assertNotIn("moderator:read:shield_mode", status["missing_required_scopes"])
        self.assertNotIn("moderator:read:suspicious_users", status["missing_required_scopes"])
        self.assertNotIn("moderator:read:unban_requests", status["missing_required_scopes"])
        self.assertNotIn("moderator:read:warnings", status["missing_required_scopes"])

    def test_moderator_status_reports_ungranted_requested_scopes(self):
        required = frozenset()
        requested = frozenset({"moderator:manage:banned_users", "moderator:manage:shoutouts"})
        client = TwitchUserOAuthClient(
            self.root, required_scopes=required, authorization_scopes=requested,
        )
        client.store.save({
            "access_token": "access", "refresh_token": "refresh",
            "expires_at": 2000, "scopes": ["moderator:manage:banned_users"],
            "user_id": "12345", "login": "moderator",
        })
        status = client.store.status()
        self.assertTrue(status["connected"])
        self.assertEqual(status["missing_required_scopes"], [])
        self.assertEqual(status["missing_authorization_scopes"], ["moderator:manage:shoutouts"])

    def test_follow_scope_is_included_in_authorization_request(self):
        from urllib.parse import parse_qs, urlsplit
        self.assertNotIn("moderator:read:followers", REQUIRED_CHAT_SCOPES)
        self.assertIn("moderator:read:followers", OPTIONAL_FOLLOW_SCOPES)
        self.assertIn("moderator:read:followers", REQUESTED_CHAT_SCOPES)
        client = TwitchUserOAuthClient(self.root)
        url = client.authorization_url(
            redirect_uri="http://localhost/callback",
            state="s" * 32, code_challenge="c" * 43,
        )
        scopes = set(parse_qs(urlsplit(url).query)["scope"][0].split())
        self.assertIn("moderator:read:followers", scopes)

    def test_state_is_bound_to_session_pkce_and_single_use(self):
        store = TwitchOAuthTransactionStore(self.root, clock=self.clock)
        created = store.create(session_binding="s" * 48)
        self.assertEqual(len(created["state"]), 43)
        self.assertEqual(created["code_challenge_method"], "S256")
        record = json.loads(next(self.root.glob("twitch-oauth-pending-*.json")).read_text())
        expected = base64.urlsafe_b64encode(hashlib.sha256(record["verifier"].encode()).digest()).rstrip(b"=").decode()
        self.assertEqual(created["code_challenge"], expected)
        self.assertEqual(store.consume(state=created["state"], session_binding="s" * 48), record["verifier"])
        with self.assertRaises(TwitchUserOAuthError):
            store.consume(state=created["state"], session_binding="s" * 48)

    def test_oauth_state_is_single_use_across_independent_workers(self):
        store_a = TwitchOAuthTransactionStore(self.root, clock=self.clock)
        store_b = TwitchOAuthTransactionStore(self.root, clock=self.clock)
        binding = "w" * 48
        transaction = store_a.create(session_binding=binding)
        target = store_a._path_for_state(transaction["state"])
        import twitch_user_oauth
        original_read = twitch_user_oauth._read_private_json
        both_read = threading.Barrier(2)
        def synchronized_read(path, max_bytes):
            record = original_read(path, max_bytes)
            if Path(path) == target and record is not None:
                both_read.wait(timeout=3)
            return record
        results = []
        def consume(store):
            try:
                results.append(("ok", store.consume(
                    state=transaction["state"], session_binding=binding,
                )))
            except TwitchUserOAuthError:
                results.append(("rejected", None))
        with patch("twitch_user_oauth._read_private_json", side_effect=synchronized_read):
            workers = [
                threading.Thread(target=consume, args=(store_a,)),
                threading.Thread(target=consume, args=(store_b,)),
            ]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join(timeout=5)
        self.assertTrue(all(not worker.is_alive() for worker in workers))
        self.assertEqual(sorted(result[0] for result in results), ["ok", "rejected"])
        self.assertEqual(sum(result[1] == "ok" for result in results), 1)
        self.assertFalse(target.exists())
        self.assertEqual(list(self.root.glob("twitch-oauth-pending-*.claimed-*")), [])

    def test_consume_rejects_malformed_pkce_verifier_and_removes_transaction(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchOAuthTransactionStore(Path(directory))
            binding = new_session_binding()
            transaction = store.create(session_binding=binding)
            path = store._path_for_state(transaction["state"])
            record = json.loads(path.read_text(encoding="utf-8"))
            record["verifier"] = "not-a-valid-pkce-verifier!"
            path.write_text(json.dumps(record), encoding="utf-8")
            path.chmod(0o600)
            with self.assertRaises(TwitchUserOAuthError):
                store.consume(state=transaction["state"], session_binding=binding)
            self.assertFalse(path.exists())

    def test_consume_rejects_unexpected_transaction_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchOAuthTransactionStore(Path(directory))
            binding = new_session_binding()
            transaction = store.create(session_binding=binding)
            path = store._path_for_state(transaction["state"])
            record = json.loads(path.read_text(encoding="utf-8"))
            record["unexpected"] = True
            path.write_text(json.dumps(record), encoding="utf-8")
            path.chmod(0o600)
            with self.assertRaises(TwitchUserOAuthError):
                store.consume(state=transaction["state"], session_binding=binding)
            self.assertFalse(path.exists())

    def test_state_rejects_wrong_session_and_expiry_and_is_consumed(self):
        store = TwitchOAuthTransactionStore(self.root, clock=self.clock)
        created = store.create(session_binding="a" * 48)
        with self.assertRaises(TwitchUserOAuthError):
            store.consume(state=created["state"], session_binding="b" * 48)
        # A wrong browser session must not consume the rightful session transaction.
        self.assertEqual(len(list(self.root.glob("twitch-oauth-pending-*.json"))), 1)
        self.assertTrue(store.consume(state=created["state"], session_binding="a" * 48))
        created = store.create(session_binding="a" * 48)
        # The expiry instant itself is outside the valid transaction window.
        self.clock.return_value = 1600
        with self.assertRaises(TwitchUserOAuthError):
            store.consume(state=created["state"], session_binding="a" * 48)
        self.assertEqual(list(self.root.glob("twitch-oauth-pending-*.json")), [])

    def test_multiple_sessions_keep_independent_pending_transactions(self):
        store = TwitchOAuthTransactionStore(self.root, clock=self.clock)
        first = store.create(session_binding="a" * 48)
        second = store.create(session_binding="b" * 48)
        self.assertNotEqual(first["state"], second["state"])
        self.assertEqual(len(list(self.root.glob("twitch-oauth-pending-*.json"))), 2)
        with self.assertRaises(TwitchUserOAuthError):
            store.consume(state=first["state"], session_binding="b" * 48)
        self.assertTrue(store.consume(state=second["state"], session_binding="b" * 48))
        self.assertTrue(store.consume(state=first["state"], session_binding="a" * 48))
        self.assertEqual(list(self.root.glob("twitch-oauth-pending-*.json")), [])

    def test_pending_transaction_limit_and_expired_cleanup(self):
        store = TwitchOAuthTransactionStore(self.root, clock=self.clock)
        for index in range(16):
            store.create(session_binding=(str(index) * 48)[:48])
        with self.assertRaises(TwitchUserOAuthError):
            store.create(session_binding="z" * 48)
        self.clock.return_value = 2000
        created = store.create(session_binding="z" * 48)
        self.assertEqual(len(list(self.root.glob("twitch-oauth-pending-*.json"))), 1)
        self.assertTrue(store.consume(state=created["state"], session_binding="z" * 48))

    def test_rejects_weak_session_binding(self):
        with self.assertRaises(ValueError):
            TwitchOAuthTransactionStore(self.root).create(session_binding="short")


class TwitchUserTokenStoreTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.store = TwitchUserTokenStore(self.root)
        self.record = {
            "access_token": "access-secret", "refresh_token": "refresh-secret",
            "expires_at": 2000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        }

    def test_private_atomic_storage_status_and_clear(self):
        self.store.save(self.record)
        self.assertEqual(self.store.read(), self.record)
        self.assertEqual(os.stat(self.store.path).st_mode & 0o777, 0o600)
        status = self.store.status()
        self.assertEqual(status["login"], "botlogin")
        self.assertEqual(status["missing_chat_scopes"], [])
        self.assertNotIn("access_token", status)
        self.store.clear()
        self.assertFalse(self.store.path.exists())

    def test_save_persists_validated_snapshot_when_caller_mutates_payload(self):
        import twitch_user_oauth
        original_write = twitch_user_oauth._atomic_private_json
        def mutate_after_validation(path, snapshot, max_bytes):
            self.record["access_token"] = "mutated-after-validation"
            self.record["scopes"].append("admin")
            original_write(path, snapshot, max_bytes)
        with patch("twitch_user_oauth._atomic_private_json", side_effect=mutate_after_validation):
            self.store.save(self.record)
        stored = self.store.read()
        self.assertEqual(stored["access_token"], "access-secret")
        self.assertEqual(stored["scopes"], sorted(REQUIRED_CHAT_SCOPES))


    def test_rejects_incomplete_or_invalid_token_records(self):
        with self.assertRaises(ValueError):
            self.store.save({"access_token": "secret"})
        bad = dict(self.record, expires_at=True)
        with self.assertRaises(ValueError):
            self.store.save(bad)

    def test_token_expiry_must_be_a_positive_bounded_unix_timestamp(self):
        for expiry in (0, -1, 253402300800):
            with self.subTest(expiry=expiry):
                with self.assertRaises(ValueError):
                    self.store.save(dict(self.record, expires_at=expiry))
                invalid = dict(self.record, expires_at=expiry)
                self.store.path.write_text(json.dumps(invalid), encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.store.read()

    def test_read_rejects_oversized_or_control_character_tokens(self):
        invalid_records = (
            dict(self.record, access_token="a" * 8193),
            dict(self.record, refresh_token="r" * 8193),
            dict(self.record, access_token="access\nadmin"),
            dict(self.record, refresh_token="refresh\tadmin"),
        )
        for record in invalid_records:
            with self.subTest(access_length=len(record["access_token"]),
                              refresh_length=len(record["refresh_token"])):
                self.store.path.write_text(json.dumps(record), encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.store.read()

    def test_read_rejects_more_scopes_than_save_accepts(self):
        record = dict(self.record, scopes=[f"scope-{index}" for index in range(65)])
        self.store.path.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.read()


    def test_direct_save_waits_for_cross_worker_refresh_lock(self):
        lock_path = self.store.path.with_name(self.store.path.name + ".lock")
        started = threading.Event()
        completed = threading.Event()
        errors = []

        def save():
            started.set()
            try:
                self.store.save(self.record)
            except Exception as exc:
                errors.append(exc)
            finally:
                completed.set()

        with _exclusive_oauth_store_lock(lock_path):
            worker = threading.Thread(target=save)
            worker.start()
            self.assertTrue(started.wait(timeout=1))
            self.assertFalse(completed.wait(timeout=0.15))
        worker.join(timeout=3)
        self.assertFalse(worker.is_alive())
        self.assertTrue(completed.is_set())
        self.assertEqual(errors, [])
        self.assertEqual(self.store.read()["access_token"], self.record["access_token"])


    def test_direct_clear_waits_for_cross_worker_refresh_lock(self):
        self.store.save(self.record)
        lock_path = self.store.path.with_name(self.store.path.name + ".lock")
        started = threading.Event()
        completed = threading.Event()
        errors = []

        def clear():
            started.set()
            try:
                self.store.clear()
            except Exception as exc:
                errors.append(exc)
            finally:
                completed.set()

        with _exclusive_oauth_store_lock(lock_path):
            worker = threading.Thread(target=clear)
            worker.start()
            self.assertTrue(started.wait(timeout=1))
            self.assertFalse(completed.wait(timeout=0.15))
        worker.join(timeout=3)
        self.assertFalse(worker.is_alive())
        self.assertTrue(completed.is_set())
        self.assertEqual(errors, [])
        self.assertIsNone(self.store.read())


    def test_read_rejects_boolean_expiry_metadata(self):
        self.store.path.write_text(json.dumps(dict(self.record, expires_at=True)))
        with self.assertRaises(ValueError):
            self.store.read()

    def test_save_rejects_duplicate_and_malformed_scopes(self):
        for scopes in (["user:read:chat", "user:read:chat"], ["Bad Scope"], ["scope\nadmin"]):
            with self.subTest(scopes=scopes):
                with self.assertRaises(ValueError):
                    self.store.save(dict(self.record, scopes=scopes))

    def test_read_rejects_duplicate_or_malformed_persisted_scopes(self):
        for scopes in (["user:read:chat", "user:read:chat"], ["Bad Scope"], ["scope\nadmin"]):
            with self.subTest(scopes=scopes):
                self.store.path.write_text(json.dumps(dict(self.record, scopes=scopes)))
                with self.assertRaises(ValueError):
                    self.store.read()

    def test_refuses_symlink(self):
        target = self.root / "target"
        target.write_text("{}")
        self.store.path.symlink_to(target)
        with self.assertRaises(ValueError):
            self.store.save(self.record)


class TwitchUserOAuthClientTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "client-secret"})
        self.session = Mock()
        self.clock = Mock(return_value=1000)
        self.client = TwitchUserOAuthClient(self.root, session=self.session, clock=self.clock)
        self.validated = {
            "client_id": "client-id", "user_id": "123", "login": "botlogin",
            "scopes": sorted(REQUIRED_CHAT_SCOPES), "expires_in": 3600,
        }

    def test_oauth_http_responses_reject_excessive_json_nesting_cleanly(self):
        deeply_nested = ("[" * 1100 + "0" + "]" * 1100).encode("utf-8")

        exchange_response = FakeResponse(chunks=[deeply_nested])
        self.session.post.return_value = exchange_response
        with self.assertRaisesRegex(TwitchUserOAuthError, "exchange returned invalid data"):
            self.client.exchange_code(
                code="code", redirect_uri="http://localhost/callback",
                verifier="v" * 64,
            )
        self.assertTrue(exchange_response.closed)
        self.assertIsNone(self.client.store.read())

        token_response = FakeResponse(payload={
            "access_token": "access", "refresh_token": "refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        validation_response = FakeResponse(chunks=[deeply_nested])
        self.session.post.return_value = token_response
        self.session.get.return_value = validation_response
        with self.assertRaisesRegex(TwitchUserOAuthError, "validation returned invalid data"):
            self.client.exchange_code(
                code="code", redirect_uri="http://localhost/callback",
                verifier="v" * 64,
            )
        self.assertTrue(token_response.closed)
        self.assertTrue(validation_response.closed)
        self.assertIsNone(self.client.store.read())

    def test_refresh_rejects_deeply_nested_error_body_without_clearing_grant(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        response = FakeResponse(status=400, chunks=[
            ("[" * 1100 + "0" + "]" * 1100).encode("utf-8")
        ])
        self.session.post.return_value = response

        with self.assertRaisesRegex(TwitchUserOAuthError, "rejected the refresh request"):
            self.client.get_valid_access_token()

        self.assertTrue(response.closed)
        self.assertEqual(self.client.store.read()["refresh_token"], "old-refresh")

    def test_token_issuance_rejects_unusable_clock_without_persisting_credentials(self):
        for clock in (
            Mock(side_effect=RuntimeError("clock unavailable")),
            Mock(return_value=float("nan")), Mock(return_value=float("inf")),
            Mock(return_value=True), Mock(return_value="1000"),
            Mock(return_value=253402300799),
        ):
            with self.subTest(clock=clock):
                self.client.clock = clock
                self.session.get.return_value = FakeResponse(payload=self.validated)
                with self.assertRaises(TwitchUserOAuthTransientError):
                    self.client._validate_and_store({
                        "access_token": "access", "refresh_token": "refresh",
                        "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
                    })
                self.assertIsNone(self.client.store.read())

    def test_token_issuance_accepts_exact_maximum_expiry_timestamp(self):
        expires_in = 3600
        self.client.clock = Mock(return_value=253402300799 - expires_in)
        self.session.get.return_value = FakeResponse(payload=self.validated)
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "access", "refresh_token": "refresh",
            "expires_in": expires_in, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        result = self.client._validate_and_store({
            "access_token": "access", "refresh_token": "refresh",
            "expires_in": expires_in, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.assertTrue(result["connected"])
        self.assertEqual(self.client.store.read()["expires_at"], 253402300799)

    def test_scope_configuration_rejects_malformed_and_oversized_sets(self):
        for invalid in (
            frozenset({"user:read:chat", "INVALID"}),
            frozenset({"user:read:chat", "scope with spaces"}),
            frozenset({"x" * 129}),
            frozenset(f"scope:{index}" for index in range(65)),
        ):
            with self.subTest(scopes=len(invalid)):
                with self.assertRaises(ValueError):
                    TwitchUserOAuthClient(
                        self.root, required_scopes=frozenset({"user:read:chat"}),
                        authorization_scopes=invalid,
                    )
                with self.assertRaises(ValueError):
                    TwitchUserTokenStore(self.root, required_scopes=invalid)

    def test_broadcaster_grant_uses_separate_scope_and_private_store(self):
        required = frozenset({"channel:read:subscriptions"})
        broadcaster = TwitchUserOAuthClient(
            self.root, session=self.session, clock=self.clock,
            token_file="twitch-broadcaster-user-token.json", required_scopes=required,
        )
        url = broadcaster.authorization_url(
            redirect_uri="http://localhost:8080/api/v1/twitch/oauth/callback",
            state="b" * 43, code_challenge="c" * 43,
        )
        self.assertIn("channel%3Aread%3Asubscriptions", url)
        self.assertIn("channel%3Aread%3Aredemptions", url)
        self.assertNotIn("user%3Awrite%3Achat", url)
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "broadcaster-access", "refresh_token": "broadcaster-refresh",
            "expires_in": 3600, "scope": ["channel:read:subscriptions", "channel:read:redemptions"],
        })
        self.session.get.return_value = FakeResponse(payload={
            "client_id": "client-id", "user_id": "123", "login": "channel",
            "scopes": ["channel:read:subscriptions", "channel:read:redemptions"], "expires_in": 3600,
        })
        result = broadcaster.exchange_code(
            code="broadcaster-code", redirect_uri="http://localhost/callback", verifier="v" * 64,
        )
        self.assertTrue(result["connected"])
        self.assertEqual(broadcaster.store.path.name, "twitch-broadcaster-user-token.json")
        self.assertEqual(broadcaster.store.read()["user_id"], "123")
        self.assertIsNone(self.client.store.read())
        self.assertEqual(broadcaster.store.status()["missing_required_scopes"], [])

    def test_authorization_url_requests_only_minimum_scopes_and_s256(self):
        url = self.client.authorization_url(
            redirect_uri="http://localhost:8080/api/v1/twitch/oauth/callback",
            state="s" * 43, code_challenge="c" * 43,
        )
        self.assertIn("user%3Aread%3Achat", url)
        self.assertIn("user%3Awrite%3Achat", url)
        self.assertIn("code_challenge_method=S256", url)
        self.assertNotIn("user%3Aread%3Aemail", url)

    def test_exchange_validates_identity_and_stores_only_minimum_metadata(self):
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "access-secret", "refresh_token": "refresh-secret",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = FakeResponse(payload=self.validated)
        result = self.client.exchange_code(code="auth-code", redirect_uri="http://localhost/callback", verifier="v" * 64)
        self.assertTrue(result["connected"])
        self.assertEqual(result["user_id"], "123")
        self.assertEqual(self.client.store.read()["access_token"], "access-secret")
        self.assertEqual(self.session.post.call_args.kwargs["data"]["code_verifier"], "v" * 64)
        self.assertTrue(self.session.post.call_args.kwargs["stream"])
        self.assertTrue(self.session.get.call_args.kwargs["stream"])
        self.assertTrue(self.session.post.return_value.closed)
        self.assertTrue(self.session.get.return_value.closed)

    def test_exchange_rejects_wrong_client_or_missing_scopes_without_persisting(self):
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "access", "refresh_token": "refresh", "expires_in": 3600,
            "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = FakeResponse(payload=dict(self.validated, client_id="other"))
        with self.assertRaises(TwitchUserOAuthError):
            self.client.exchange_code(code="code", redirect_uri="http://localhost/callback", verifier="v" * 64)
        self.assertIsNone(self.client.store.read())
        self.session.get.return_value = FakeResponse(payload=dict(self.validated, scopes=["user:read:chat"]))
        with self.assertRaises(TwitchUserOAuthError):
            self.client.exchange_code(code="code", redirect_uri="http://localhost/callback", verifier="v" * 64)

    def test_exchange_failure_is_sanitized(self):
        self.session.post.return_value = FakeResponse(status=400, payload={"message": "secret detail"})
        with self.assertRaises(TwitchUserOAuthError) as caught:
            self.client.exchange_code(code="code", redirect_uri="http://localhost/callback", verifier="v" * 64)
        self.assertNotIn("secret detail", str(caught.exception))

    def test_valid_token_reused_without_network(self):
        self.client.store.save({
            "access_token": "still-valid", "refresh_token": "refresh",
            "expires_at": 5000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.assertEqual(self.client.get_valid_access_token(), "still-valid")
        self.session.post.assert_not_called()

    def test_deadline_timeout_is_applied_to_refresh_and_validation(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1050, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "new-access", "refresh_token": "new-refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = FakeResponse(payload=self.validated)
        self.assertEqual(
            self.client.get_valid_access_token_with_timeout((1.25, 2.5)),
            "new-access",
        )
        self.assertEqual(self.session.post.call_args.kwargs["timeout"], (1.25, 2.5))
        self.assertEqual(self.session.get.call_args.kwargs["timeout"], (1.25, 2.5))

    def test_timeout_provider_is_re_evaluated_between_refresh_and_validation(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1050, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "new-access", "refresh_token": "new-refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = FakeResponse(payload=self.validated)
        budgets = iter(((2.0, 4.0), (2.0, 4.0), (0.75, 1.5)))
        self.assertEqual(
            self.client.get_valid_access_token_with_timeout_provider(lambda: next(budgets)),
            "new-access",
        )
        self.assertEqual(self.session.post.call_args.kwargs["timeout"], (2.0, 4.0))
        self.assertEqual(self.session.get.call_args.kwargs["timeout"], (0.75, 1.5))

    def test_timeout_provider_bounds_wait_for_refresh_lock(self):
        client = self.client
        client._refresh_lock.acquire()
        try:
            with self.assertRaises(TwitchUserOAuthTransientError):
                client.get_valid_access_token_with_timeout_provider(
                    lambda: (0.01, 0.01),
                )
        finally:
            client._refresh_lock.release()

    def test_lock_descriptor_close_failure_does_not_mask_token_operation(self):
        real_close = os.close
        closed = []
        def close_then_raise(fd):
            real_close(fd)
            closed.append(fd)
            raise OSError("descriptor cleanup failed")
        with patch("twitch_user_oauth.os.close", side_effect=close_then_raise):
            with self.client._refresh_guard((0.2, 0.2), None):
                pass
        self.assertEqual(len(closed), 1)
        self.assertFalse(self.client._refresh_lock.locked())


    def test_refresh_lock_descriptor_is_close_on_exec(self):
        real_open = os.open
        opened_flags = []
        def capture_open(path, flags, *args, **kwargs):
            opened_flags.append(flags)
            return real_open(path, flags, *args, **kwargs)
        with patch("twitch_user_oauth.os.open", side_effect=capture_open):
            with self.client._refresh_guard((0.2, 0.2), None):
                pass
        self.assertEqual(len(opened_flags), 1)
        if hasattr(os, "O_CLOEXEC"):
            self.assertTrue(opened_flags[0] & os.O_CLOEXEC)


    def test_explicit_timeout_bounds_wait_for_refresh_lock(self):
        client = self.client
        client._refresh_lock.acquire()
        try:
            with self.assertRaises(TwitchUserOAuthTransientError):
                client.get_valid_access_token_with_timeout((0.01, 0.01))
        finally:
            client._refresh_lock.release()

    def test_timeout_provider_rejects_non_finite_budgets(self):
        for timeout in ((float("nan"), 1), (1, float("inf")), (float("-inf"), 1), (10**1000, 1), (1, float("1e300"))):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    self.client.get_valid_access_token_with_timeout_provider(lambda: timeout)

    def test_timeout_provider_must_be_callable(self):
        with self.assertRaises(ValueError):
            self.client.get_valid_access_token_with_timeout_provider((1, 2))

    def test_deadline_timeout_rejects_invalid_values(self):
        for timeout in ((0, 1), (1,), (True, 1), (float("nan"), 1), (1, float("inf")), (float("-inf"), 1), (10**1000, 1), (1, float("1e300")), "5"):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    self.client.get_valid_access_token_with_timeout(timeout)

    def test_successful_refresh_with_token_store_write_failure_clears_stale_pair(self):
        from unittest.mock import patch
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1050, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "rotated-access", "refresh_token": "rotated-refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = FakeResponse(payload=self.validated)
        with patch.object(self.client.store, "save", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                self.client.get_valid_access_token()
        self.assertIsNone(self.client.store.read())

    def test_successful_refresh_with_transient_validation_failure_clears_stale_pair(self):
        import requests
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1050, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "rotated-access", "refresh_token": "rotated-refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.side_effect = requests.Timeout("validation timed out")
        with self.assertRaises(TwitchUserOAuthTransientError):
            self.client.get_valid_access_token()
        self.assertIsNone(self.client.store.read())
        self.assertFalse(self.client.store.status()["connected"])

    def test_oversized_successful_refresh_response_clears_stale_credentials(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(chunks=[b"x" * 32769])
        with self.assertRaisesRegex(TwitchUserOAuthError, "response could not be read"):
            self.client.get_valid_access_token()
        self.assertIsNone(self.client.store.read())
        self.assertFalse(self.client.store.status()["connected"])
        self.assertTrue(self.session.post.return_value.closed)

    def test_invalid_refresh_grant_clears_connected_bot_credentials(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "revoked-refresh",
            "expires_at": 1000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(status=400, payload={"message": "invalid_grant"})
        with self.assertRaisesRegex(TwitchUserOAuthError, "no longer valid"):
            self.client.get_valid_access_token()
        self.assertIsNone(self.client.store.read())
        self.assertFalse(self.client.store.status()["connected"])
        self.assertTrue(self.session.post.return_value.closed)

    def test_invalid_grant_message_clears_connected_bot_credentials(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "revoked-refresh",
            "expires_at": 1000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(
            status=400, payload={"message": "invalid_grant"},
        )
        with self.assertRaisesRegex(TwitchUserOAuthError, "no longer valid"):
            self.client.get_valid_access_token()
        self.assertIsNone(self.client.store.read())
        self.assertFalse(self.client.store.status()["connected"])

    def test_other_bad_refresh_request_preserves_connected_credentials(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "retry-refresh",
            "expires_at": 1000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(
            status=400, payload={"message": "Invalid client secret"},
        )
        with self.assertRaisesRegex(TwitchUserOAuthError, "check application credentials"):
            self.client.get_valid_access_token()
        self.assertEqual(self.client.store.read()["refresh_token"], "retry-refresh")
        self.assertTrue(self.client.store.status()["connected"])
        self.assertTrue(self.session.post.return_value.closed)

    def test_twitch_refresh_timeout_and_too_early_are_transient_and_preserve_credentials(self):
        for status in (408, 425):
            with self.subTest(status=status):
                self.client.store.save({
                    "access_token": "old-access", "refresh_token": "retry-refresh",
                    "expires_at": 1000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
                    "user_id": "123", "login": "botlogin",
                })
                response = FakeResponse(status=status)
                self.session.post.return_value = response
                with self.assertRaises(TwitchUserOAuthTransientError):
                    self.client.get_valid_access_token()
                self.assertEqual(self.client.store.read()["refresh_token"], "retry-refresh")
                self.assertTrue(response.closed)

    def test_twitch_refresh_rate_limit_is_transient_and_preserves_credentials(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "retry-refresh",
            "expires_at": 1000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(status=429)
        with self.assertRaises(TwitchUserOAuthTransientError):
            self.client.get_valid_access_token()
        self.assertEqual(self.client.store.read()["refresh_token"], "retry-refresh")
        self.assertTrue(self.session.post.return_value.closed)

    def test_twitch_refresh_server_error_is_transient_and_preserves_credentials(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "retry-refresh",
            "expires_at": 1000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(status=503)
        with self.assertRaises(TwitchUserOAuthTransientError):
            self.client.get_valid_access_token()
        self.assertEqual(self.client.store.read()["refresh_token"], "retry-refresh")
        self.assertTrue(self.session.post.return_value.closed)

    def test_expired_token_refresh_rotates_pair_and_validates_account(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1050, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "new-access", "refresh_token": "new-refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = FakeResponse(payload=self.validated)
        self.assertEqual(self.client.get_valid_access_token(), "new-access")
        stored = self.client.store.read()
        self.assertEqual(stored["refresh_token"], "new-refresh")
        self.assertEqual(self.session.post.call_args.kwargs["data"]["grant_type"], "refresh_token")
        self.assertTrue(self.session.post.call_args.kwargs["stream"])
        self.assertTrue(self.session.get.call_args.kwargs["stream"])
        self.assertTrue(self.session.post.return_value.closed)
        self.assertTrue(self.session.get.return_value.closed)

    def test_refresh_keeps_rotated_pair_when_response_cleanup_fails_after_body_read(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1050, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        refresh_response = FakeResponse(payload={
            "access_token": "new-access", "refresh_token": "new-refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        validation_response = FakeResponse(payload=self.validated)
        refresh_response.close_error = True
        validation_response.close_error = True
        self.session.post.return_value = refresh_response
        self.session.get.return_value = validation_response
        self.assertEqual(self.client.get_valid_access_token(), "new-access")
        stored = self.client.store.read()
        self.assertEqual(stored["access_token"], "new-access")
        self.assertEqual(stored["refresh_token"], "new-refresh")
        self.assertTrue(refresh_response.closed)
        self.assertTrue(validation_response.closed)

    def test_refresh_rejects_changed_identity_before_persisting_rotated_pair(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1001, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "rotated-access", "refresh_token": "rotated-refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = FakeResponse(payload=dict(
            self.validated, user_id="999", login="differentbot",
        ))
        with self.assertRaisesRegex(TwitchUserOAuthError, "different account"):
            self.client.get_valid_access_token()
        self.assertIsNone(self.client.store.read())

    def test_refresh_rejects_changed_bot_identity(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1001, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "new-access", "refresh_token": "new-refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = FakeResponse(payload=dict(self.validated, user_id="999"))
        with self.assertRaises(TwitchUserOAuthError):
            self.client.get_valid_access_token()
        self.assertIsNone(self.client.store.read())

    def test_token_rotation_lock_is_shared_between_client_instances(self):
        second = TwitchUserOAuthClient(self.root, session=Mock(), clock=lambda: 1000)
        with self.client._refresh_guard((0.2, 0.2), None):
            with self.assertRaises(TwitchUserOAuthTransientError):
                with second._refresh_guard((0.05, 0.05), None):
                    self.fail("A second worker entered the shared token lock.")
        lock_path = self.client.store.path.with_name(self.client.store.path.name + ".lock")
        self.assertTrue(lock_path.is_file())
        self.assertEqual(lock_path.stat().st_mode & 0o777, 0o600)

    def test_authorization_exchange_waits_for_shared_worker_token_lock(self):
        second = TwitchUserOAuthClient(self.root, session=Mock(), clock=lambda: 1000)
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "new-access", "refresh_token": "new-refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = FakeResponse(payload=self.validated)
        started = threading.Event()
        finished = threading.Event()
        errors = []
        def exchange():
            started.set()
            try:
                self.client.exchange_code(
                    code="authorization-code",
                    redirect_uri="http://localhost/callback",
                    verifier="v" * 64,
                )
            except Exception as exc:
                errors.append(exc)
            finally:
                finished.set()
        with second._refresh_guard((0.2, 0.2), None):
            worker = threading.Thread(target=exchange)
            worker.start()
            self.assertTrue(started.wait(timeout=1))
            self.assertFalse(finished.wait(timeout=0.1))
            self.assertFalse(self.session.post.called)
        worker.join(timeout=2)
        self.assertTrue(finished.is_set())
        self.assertEqual(errors, [])
        self.assertEqual(self.client.store.read()["access_token"], "new-access")

    def test_authorization_exchange_waits_for_revocation_lock(self):
        import threading

        self.session.post.return_value = FakeResponse(payload={
            "access_token": "new-access", "refresh_token": "new-refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = FakeResponse(payload=self.validated)
        started = threading.Event()
        finished = threading.Event()
        errors = []

        def exchange():
            started.set()
            try:
                self.client.exchange_code(
                    code="authorization-code",
                    redirect_uri="http://localhost/callback",
                    verifier="v" * 64,
                )
            except Exception as exc:
                errors.append(exc)
            finally:
                finished.set()

        self.client._refresh_lock.acquire()
        worker = threading.Thread(target=exchange)
        try:
            worker.start()
            self.assertTrue(started.wait(timeout=1))
            self.assertFalse(finished.wait(timeout=0.05))
            self.assertFalse(self.session.post.called)
        finally:
            self.client._refresh_lock.release()
        worker.join(timeout=2)
        self.assertTrue(finished.is_set())
        self.assertEqual(errors, [])
        self.assertEqual(self.client.store.read()["access_token"], "new-access")

    def test_revoke_waits_for_refresh_and_uses_rotated_access_token(self):
        import threading

        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 2000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(status=204)
        started = threading.Event()
        finished = threading.Event()

        def revoke():
            started.set()
            try:
                self.client.revoke_and_clear()
            finally:
                finished.set()

        self.client._refresh_lock.acquire()
        worker = threading.Thread(target=revoke)
        try:
            worker.start()
            self.assertTrue(started.wait(timeout=1))
            self.assertFalse(finished.wait(timeout=0.05))
            self.assertFalse(self.session.post.called)
            self.client.store.save({
                "access_token": "rotated-access", "refresh_token": "rotated-refresh",
                "expires_at": 3000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
                "user_id": "123", "login": "botlogin",
            })
        finally:
            self.client._refresh_lock.release()
        worker.join(timeout=1)
        self.assertTrue(finished.is_set())
        self.assertEqual(self.session.post.call_args.kwargs["data"]["token"], "rotated-access")
        self.assertIsNone(self.client.store.read())

    def test_token_validation_transient_http_statuses_are_retryable_and_closed(self):
        for status in (408, 425, 429, 503):
            with self.subTest(status=status):
                self.session.post.return_value = FakeResponse(payload={
                    "access_token": "access", "refresh_token": "refresh",
                    "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
                })
                validation_response = FakeResponse(status=status)
                self.session.get.return_value = validation_response
                with self.assertRaises(TwitchUserOAuthTransientError):
                    self.client.exchange_code(
                        code="code", redirect_uri="http://localhost/callback",
                        verifier="v" * 64,
                    )
                self.assertTrue(validation_response.closed)
                self.assertIsNone(self.client.store.read())

    def test_refresh_validation_transient_http_status_clears_unvalidated_rotated_pair(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "rotated-access", "refresh_token": "rotated-refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        validation_response = FakeResponse(status=429)
        self.session.get.return_value = validation_response
        with self.assertRaises(TwitchUserOAuthTransientError):
            self.client.get_valid_access_token()
        self.assertTrue(validation_response.closed)
        # Twitch already rotated the refresh grant, but the replacement token
        # could not be validated. Never fall back to the now-stale old grant.
        self.assertIsNone(self.client.store.read())

    def test_token_validation_rejects_malformed_validated_scope_entries(self):
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "access", "refresh_token": "refresh",
            "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = FakeResponse(payload=dict(
            self.validated, scopes=sorted(REQUIRED_CHAT_SCOPES) + [[]]
        ))
        with self.assertRaises(TwitchUserOAuthError):
            self.client.exchange_code(code="code", redirect_uri="http://localhost/callback", verifier="v" * 64)
        self.assertIsNone(self.client.store.read())

    def test_token_validation_rejects_malformed_twitch_account_identity(self):
        for identity in (
            {"user_id": "not-numeric", "login": "botlogin"},
            {"user_id": "123", "login": "bad login"},
            {"user_id": "123", "login": "x" * 26},
            {"user_id": "123", "login": "bot\nlogin"},
        ):
            with self.subTest(identity=identity):
                self.session.post.return_value = FakeResponse(payload={
                    "access_token": "access", "refresh_token": "refresh",
                    "expires_in": 3600, "scope": sorted(REQUIRED_CHAT_SCOPES),
                })
                self.session.get.return_value = FakeResponse(payload=dict(
                    self.validated, **identity,
                ))
                with self.assertRaises(TwitchUserOAuthError):
                    self.client.exchange_code(
                        code="code", redirect_uri="http://localhost/callback",
                        verifier="v" * 64,
                    )
                self.assertIsNone(self.client.store.read())

    def test_token_validation_rejects_duplicate_and_invalid_scope_tokens(self):
        for scopes in (
            sorted(REQUIRED_CHAT_SCOPES) + [next(iter(REQUIRED_CHAT_SCOPES))],
            sorted(REQUIRED_CHAT_SCOPES) + ["x" * 129],
            sorted(REQUIRED_CHAT_SCOPES) + ["invalid scope"],
        ):
            with self.subTest(scopes=scopes):
                self.session.post.return_value = FakeResponse(payload={
                    "access_token": "access", "refresh_token": "refresh",
                    "expires_in": 3600, "scope": scopes,
                })
                with self.assertRaises(TwitchUserOAuthError):
                    self.client.exchange_code(code="code", redirect_uri="http://localhost/callback", verifier="v" * 64)
                self.assertIsNone(self.client.store.read())

    def test_revoke_clears_only_after_remote_success(self):
        self.client.store.save({
            "access_token": "access", "refresh_token": "refresh",
            "expires_at": 2000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(status=204)
        self.client.revoke_and_clear()
        self.assertIsNone(self.client.store.read())
        self.assertEqual(self.session.post.call_args.kwargs["data"]["token"], "access")
        self.assertTrue(self.session.post.call_args.kwargs["stream"])
        self.assertTrue(self.session.post.return_value.closed)


    def test_exchange_rate_limit_is_retryable_and_response_is_closed(self):
        self.session.post.return_value = FakeResponse(status=429)
        with self.assertRaises(TwitchUserOAuthTransientError):
            self.client.exchange_code(
                code="code", redirect_uri="http://localhost/callback",
                verifier="v" * 64,
            )
        self.assertIsNone(self.client.store.read())
        self.assertTrue(self.session.post.return_value.closed)

    def test_exchange_server_error_is_retryable_and_response_is_closed(self):
        self.session.post.return_value = FakeResponse(status=503)
        with self.assertRaises(TwitchUserOAuthTransientError):
            self.client.exchange_code(
                code="code", redirect_uri="http://localhost/callback",
                verifier="v" * 64,
            )
        self.assertIsNone(self.client.store.read())
        self.assertTrue(self.session.post.return_value.closed)

    def test_oversized_exchange_response_is_rejected_and_closed(self):
        self.session.post.return_value = FakeResponse(chunks=[b"x" * 32769])
        with self.assertRaises(TwitchUserOAuthError):
            self.client.exchange_code(code="code", redirect_uri="http://localhost/callback", verifier="v" * 64)
        self.assertTrue(self.session.post.return_value.closed)
        self.assertIsNone(self.client.store.read())

    def test_interrupted_validation_stream_is_sanitized_and_closed(self):
        import requests
        class BrokenResponse(FakeResponse):
            def iter_content(self, chunk_size=4096):
                yield b'{"client_id":'
                raise requests.RequestException("private transport detail")
        self.session.post.return_value = FakeResponse(payload={
            "access_token": "access", "refresh_token": "refresh", "expires_in": 3600,
            "scope": sorted(REQUIRED_CHAT_SCOPES),
        })
        self.session.get.return_value = BrokenResponse()
        with self.assertRaises(TwitchUserOAuthError) as caught:
            self.client.exchange_code(code="code", redirect_uri="http://localhost/callback", verifier="v" * 64)
        self.assertNotIn("private transport detail", str(caught.exception))
        self.assertTrue(self.session.post.return_value.closed)
        self.assertTrue(self.session.get.return_value.closed)
        self.assertIsNone(self.client.store.read())

    def test_non_success_exchange_response_is_closed(self):
        self.session.post.return_value = FakeResponse(status=400)
        with self.assertRaises(TwitchUserOAuthError):
            self.client.exchange_code(code="code", redirect_uri="http://localhost/callback", verifier="v" * 64)
        self.assertTrue(self.session.post.return_value.closed)
    def test_token_lock_directory_failure_is_retryable_and_sanitized(self):
        self.client.store.save({
            "access_token": "old-access", "refresh_token": "old-refresh",
            "expires_at": 1000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        with patch.object(Path, "mkdir", side_effect=OSError("private filesystem detail")):
            with self.assertRaises(TwitchUserOAuthTransientError) as caught:
                self.client.get_valid_access_token()
        self.assertNotIn("private filesystem detail", str(caught.exception))
        self.assertEqual(self.client.store.read()["refresh_token"], "old-refresh")
        self.session.post.assert_not_called()

    def test_revoke_lock_contention_is_bounded_and_keeps_credentials(self):
        self.client.store.save({
            "access_token": "access", "refresh_token": "refresh",
            "expires_at": 2000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.client._refresh_lock.acquire()
        try:
            with self.assertRaises(TwitchUserOAuthTransientError):
                self.client.revoke_and_clear()
        finally:
            self.client._refresh_lock.release()
        self.session.post.assert_not_called()
        self.assertEqual(self.client.store.read()["access_token"], "access")

    def test_revoke_rate_limit_is_retryable_and_retains_local_token(self):
        self.client.store.save({
            "access_token": "access", "refresh_token": "refresh",
            "expires_at": 2000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(status=429)
        with self.assertRaises(TwitchUserOAuthTransientError):
            self.client.revoke_and_clear()
        self.assertEqual(self.client.store.read()["access_token"], "access")
        self.assertTrue(self.session.post.return_value.closed)

    def test_revoke_timeout_is_retryable_and_retains_local_token(self):
        import requests
        self.client.store.save({
            "access_token": "access", "refresh_token": "refresh",
            "expires_at": 2000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.side_effect = requests.Timeout("private transport detail")
        with self.assertRaises(TwitchUserOAuthTransientError) as caught:
            self.client.revoke_and_clear()
        self.assertNotIn("private transport detail", str(caught.exception))
        self.assertEqual(self.client.store.read()["access_token"], "access")

    def test_revoke_failure_retains_local_token(self):
        self.client.store.save({
            "access_token": "access", "refresh_token": "refresh",
            "expires_at": 2000, "scopes": sorted(REQUIRED_CHAT_SCOPES),
            "user_id": "123", "login": "botlogin",
        })
        self.session.post.return_value = FakeResponse(status=500)
        with self.assertRaises(TwitchUserOAuthTransientError):
            self.client.revoke_and_clear()
        self.assertIsNotNone(self.client.store.read())
        self.assertTrue(self.session.post.return_value.closed)


    def test_requested_moderator_scope_set_includes_every_native_grant(self):
        from twitch_user_oauth import OPTIONAL_MODERATOR_SCOPES, REQUESTED_MODERATOR_SCOPES
        self.assertTrue(OPTIONAL_MODERATOR_SCOPES.issubset(REQUESTED_MODERATOR_SCOPES))
        self.assertEqual(REQUESTED_MODERATOR_SCOPES - OPTIONAL_MODERATOR_SCOPES, frozenset({
            "moderator:manage:banned_users", "moderator:read:moderators",
            "moderator:manage:shoutouts", "moderator:manage:chat_messages",
            "moderator:read:chat_messages", "moderator:manage:announcements", "moderator:manage:chat_settings",
            "moderator:manage:shield_mode", "moderator:manage:blocked_terms",
            "moderator:manage:automod_settings", "moderator:manage:automod",
            "moderator:read:automod_settings", "moderator:read:shoutouts",
            "moderator:read:shield_mode", "moderator:read:suspicious_users",
            "moderator:read:unban_requests", "moderator:read:warnings",
            "moderator:manage:unban_requests", "moderator:manage:warnings",
            "moderator:manage:suspicious_users",
        }))


    def test_native_twitch_grants_are_isolated_and_cover_action_scopes(self):
        from twitch_user_oauth import (
            REQUESTED_BROADCASTER_SCOPES, REQUESTED_MODERATOR_SCOPES,
            REQUIRED_BROADCASTER_SCOPES,
        )
        # Broadcaster-owned Helix mutations must never be authorized by the
        # dedicated moderator grant, and moderator actions must not leak into
        # the broadcaster grant.
        self.assertTrue(REQUIRED_BROADCASTER_SCOPES.issubset(REQUESTED_BROADCASTER_SCOPES))
        self.assertTrue({
            "channel:manage:raids", "channel:manage:polls",
            "channel:manage:predictions", "channel:manage:redemptions",
            "channel:manage:broadcast",
        }.issubset(REQUESTED_BROADCASTER_SCOPES))
        self.assertTrue({
            "moderator:manage:banned_users", "moderator:manage:shoutouts",
            "moderator:manage:chat_messages", "moderator:read:chat_messages",
            "moderator:manage:announcements", "moderator:manage:chat_settings",
            "moderator:manage:shield_mode", "moderator:manage:blocked_terms",
            "moderator:manage:automod_settings", "moderator:manage:automod",
            "moderator:read:automod_settings", "moderator:read:shoutouts",
            "moderator:read:shield_mode", "moderator:read:suspicious_users",
            "moderator:read:unban_requests", "moderator:read:warnings",
            "moderator:manage:unban_requests", "moderator:manage:warnings",
            "moderator:manage:suspicious_users",
            "user:manage:chat_color",
        }.issubset(REQUESTED_MODERATOR_SCOPES))
        self.assertTrue(REQUESTED_BROADCASTER_SCOPES.isdisjoint(REQUESTED_MODERATOR_SCOPES))


if __name__ == "__main__":
    unittest.main()
