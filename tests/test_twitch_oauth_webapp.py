"""HTTP integration tests for the browser-bound Twitch OAuth lifecycle."""
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

import _test_environment  # noqa: F401
import webapp
from twitch_oauth_browser import new_session_binding, session_cookie_header
from twitch_user_oauth import TwitchOAuthTransactionStore, TwitchUserOAuthClient, TwitchUserOAuthError
from twitch_credentials import save_twitch_credentials


class TwitchOAuthWebHandlerTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.Handler)
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.worker.join, 2)
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.redirect_uri = self.base + "/api/v1/twitch/oauth/callback"
        self.auth = {"Authorization": "Bearer " + webapp.TOKEN}

    def request(self, path, *, method="GET", body=None, headers=None):
        request_headers = dict(self.auth)
        request_headers.update(headers or {})
        data = None if body is None else json.dumps(body).encode()
        if data is not None:
            request_headers.setdefault("Content-Type", "application/json")
        request = urllib.request.Request(
            self.base + path, data=data, headers=request_headers, method=method
        )
        try:
            response = urllib.request.urlopen(request, timeout=3)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, json.loads(response.read()), response.headers

    def test_dashboard_root_accepts_oauth_return_query_parameters(self):
        request = urllib.request.Request(self.base + "/?twitch_oauth=error&grant=bot")
        with urllib.request.urlopen(request, timeout=3) as response:
            self.assertEqual(response.status, 200)
            self.assertIn("text/html", response.headers.get("Content-Type", ""))
            self.assertIn(b"<!DOCTYPE html", response.read()[:512])

    def test_dashboard_bot_connect_controls_use_only_native_browser_oauth(self):
        web_root = Path(__file__).resolve().parents[1] / "web"
        html = (web_root / "index.html").read_text(encoding="utf-8")
        script = (web_root / "assets" / "js" / "app.js").read_text(encoding="utf-8")

        self.assertEqual(
            html.count('action="/api/v1/twitch/oauth/start" method="get"'), 2
        )
        self.assertIn('id="twitch-connect-primary"', html)
        self.assertIn('id="twitch-oauth-connect"', html)
        self.assertNotIn("/api/v1/twitch/oauth/connect", script)
        self.assertNotIn("async function connectTwitchPrimary(", script)
        self.assertNotIn("async function connectTwitchOAuth(", script)

    def test_twitch_credential_status_is_authenticated_and_secret_free(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(webapp, "DATA_DIR", Path(directory)), \
             patch.dict("os.environ", {"TWITCH_CLIENT_ID": "", "TWITCH_CLIENT_SECRET": ""}):
            status, payload, _ = self.request("/api/v1/twitch/credentials/status")
            self.assertEqual(status, 200)
            self.assertFalse(payload["configured"])
            self.assertEqual(payload["source"], "none")
            self.assertEqual(payload["credential_revision"], "none")
            self.assertNotIn("client_secret", json.dumps(payload))
            request = urllib.request.Request(self.base + "/api/v1/twitch/credentials/status")
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=3)
            self.assertEqual(caught.exception.code, 401)

    def test_twitch_credentials_from_environment_are_reported_as_environment_source(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(webapp, "DATA_DIR", Path(directory)), \
             patch.dict("os.environ", {
                 "TWITCH_CLIENT_ID": "environment-client-id",
                 "TWITCH_CLIENT_SECRET": "environment-client-secret",
             }):
            status, payload, _ = self.request("/api/v1/twitch/credentials/status")
            self.assertEqual(status, 200)
            self.assertTrue(payload["configured"])
            self.assertEqual(payload["source"], "environment")
            self.assertNotIn("environment-client-secret", json.dumps(payload))

    def test_twitch_application_credentials_editor_starts_hidden_and_is_revealed_only_without_env_source(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="twitch-application-credentials" class="card" data-tab-section="stream" hidden', html)
        self.assertIn('credentialsPanel.hidden=result.configured&&result.source==="environment"?true:false', script)

    def test_twitch_credential_status_reads_consistent_snapshot_under_lock(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(webapp, "DATA_DIR", Path(directory)), \
             patch.dict("os.environ", {"TWITCH_CLIENT_ID": "", "TWITCH_CLIENT_SECRET": ""}):
            read_credentials = webapp.read_twitch_credentials
            read_revision = webapp.twitch_credentials_revision

            def assert_settings_lock_held():
                probe = {}

                def try_acquire_from_another_thread():
                    acquired = webapp.SETTINGS_LOCK.acquire(blocking=False)
                    probe["acquired"] = acquired
                    if acquired:
                        webapp.SETTINGS_LOCK.release()

                contender = threading.Thread(target=try_acquire_from_another_thread)
                contender.start()
                contender.join(1)
                self.assertFalse(contender.is_alive())
                self.assertFalse(probe.get("acquired", True))

            def checked_read_credentials(*args, **kwargs):
                assert_settings_lock_held()
                return read_credentials(*args, **kwargs)

            def checked_read_revision(*args, **kwargs):
                assert_settings_lock_held()
                return read_revision(*args, **kwargs)

            with patch.object(webapp, "read_twitch_credentials", side_effect=checked_read_credentials), \
                 patch.object(webapp, "twitch_credentials_revision", side_effect=checked_read_revision):
                status, payload, _ = self.request("/api/v1/twitch/credentials/status")

            self.assertEqual(status, 200)
            self.assertFalse(payload["configured"])
            self.assertEqual(payload["source"], "none")
            self.assertEqual(payload["credential_revision"], "none")

    def test_twitch_credential_save_rejects_stale_revision_and_clear_is_secret_free(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(webapp, "DATA_DIR", Path(directory)), \
             patch.dict("os.environ", {"TWITCH_CLIENT_ID": "", "TWITCH_CLIENT_SECRET": ""}), \
             patch.object(webapp, "append_audit_event"):
            _, initial, _ = self.request("/api/v1/twitch/credentials/status")
            status, saved, _ = self.request(
                "/api/v1/twitch/credentials", method="POST",
                body={"client_id": "client-id", "client_secret": "private-secret",
                      "expected_revision": initial["credential_revision"]},
            )
            self.assertEqual(status, 200)
            self.assertTrue(saved["saved"])
            self.assertTrue(saved["configured"])
            self.assertEqual(saved["source"], "dashboard")
            self.assertNotIn("private-secret", json.dumps(saved))

            status, stale, _ = self.request(
                "/api/v1/twitch/credentials", method="POST",
                body={"client_id": "replacement", "client_secret": "replacement-secret",
                      "expected_revision": initial["credential_revision"]},
            )
            self.assertEqual(status, 409)
            self.assertNotIn("replacement-secret", json.dumps(stale))
            self.assertEqual(
                webapp.read_twitch_credentials(Path(directory), environ={})["client_secret"],
                "private-secret",
            )

            _, current, _ = self.request("/api/v1/twitch/credentials/status")
            status, cleared, _ = self.request(
                "/api/v1/twitch/credentials", method="POST",
                body={"clear": True, "expected_revision": current["credential_revision"]},
            )
            self.assertEqual(status, 200)
            self.assertTrue(cleared["saved"])
            self.assertFalse(cleared["configured"])
            self.assertEqual(cleared["source"], "none")
            self.assertNotIn("private-secret", json.dumps(cleared))

    def test_twitch_credential_save_rejects_malformed_payloads_without_writing(self):
        invalid_payloads = [
            {"client_id": "id", "client_secret": "secret"},
            {"client_id": "id", "client_secret": "secret", "expected_revision": "none", "extra": True},
            {"client_id": "id", "expected_revision": "none"},
            {"client_id": "id", "client_secret": "secret", "expected_revision": None},
            {"client_id": "id", "client_secret": "secret", "expected_revision": 1},
            {"client_id": "id", "client_secret": "secret", "expected_revision": True},
            {"client_id": "id", "client_secret": "secret", "expected_revision": ""},
            {"clear": "true", "expected_revision": "none"},
            {"clear": True, "client_secret": "secret", "expected_revision": "none"},
        ]
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(webapp, "DATA_DIR", Path(directory)), \
             patch.dict("os.environ", {"TWITCH_CLIENT_ID": "", "TWITCH_CLIENT_SECRET": ""}), \
             patch.object(webapp, "append_audit_event"):
            for payload in invalid_payloads:
                with self.subTest(payload=payload):
                    status, response, _ = self.request(
                        "/api/v1/twitch/credentials", method="POST", body=payload,
                    )
                    self.assertEqual(status, 400)
                    self.assertNotIn("secret", json.dumps(response))
            self.assertFalse((Path(directory) / "twitch-app-credentials.json").exists())
            self.assertIsNone(webapp.read_twitch_credentials(Path(directory), environ={}))

    def test_oauth_status_is_authenticated_and_never_exposes_tokens(self):
        with patch.object(webapp, "TWITCH_USER_OAUTH") as oauth, \
             patch.object(webapp, "read_twitch_credentials", return_value={"client_id": "id", "client_secret": "secret"}):
            oauth.store.status.return_value = {
                "connected": True, "user_id": "123", "login": "bot",
                "scopes": ["user:read:chat", "user:write:chat"],
                "missing_chat_scopes": [],
            }
            status, payload, _ = self.request("/api/v1/twitch/oauth/status")
            self.assertEqual(status, 200)
            self.assertTrue(payload["connected"])
            self.assertTrue(payload["configured"])
            self.assertNotIn("access_token", json.dumps(payload))
            self.assertNotIn("refresh_token", json.dumps(payload))

    def test_broadcaster_oauth_status_is_separate_and_token_free(self):
        with patch.object(webapp, "TWITCH_BROADCASTER_OAUTH") as oauth, \
             patch.object(webapp, "read_twitch_credentials", return_value={"client_id": "id", "client_secret": "secret"}):
            oauth.store.status.return_value = {
                "connected": True, "user_id": "123", "login": "channel",
                "scopes": ["channel:read:subscriptions"], "missing_required_scopes": [],
            }
            status, payload, _ = self.request("/api/v1/twitch/oauth/broadcaster/status")
            self.assertEqual(status, 200)
            self.assertTrue(payload["connected"])
            self.assertEqual(payload["required_scopes"], ["channel:read:subscriptions", "channel:read:redemptions"])
            self.assertNotIn("access_token", json.dumps(payload))
            self.assertNotIn("refresh_token", json.dumps(payload))

    def test_twitch_oauth_audit_events_are_allowlisted(self):
        events = (
            "twitch_oauth_initiated", "twitch_oauth_connected", "twitch_oauth_denied",
            "twitch_oauth_disconnected", "twitch_broadcaster_oauth_initiated",
            "twitch_broadcaster_oauth_connected", "twitch_broadcaster_oauth_denied",
            "twitch_broadcaster_oauth_disconnected", "twitch_moderation_oauth_initiated",
            "twitch_moderation_oauth_connected", "twitch_moderation_oauth_denied",
            "twitch_moderation_oauth_disconnected", "twitch_oauth_callback_failed",
            "twitch_credentials_updated",
        )
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(webapp, "DATA_DIR", Path(directory)), \
             patch.object(webapp, "AUDIT_FILE", Path(directory) / "audit.jsonl"):
            for event in events:
                with self.subTest(event=event):
                    webapp.append_audit_event(event)
        records = [
            json.loads(line)
            for line in (Path(directory) / "audit.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual([record["event"] for record in records], list(events))

    def test_oauth_status_rejects_unauthenticated_request(self):
        request = urllib.request.Request(self.base + "/api/v1/twitch/oauth/status")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=3)
        self.assertEqual(caught.exception.code, 401)

    def test_disconnect_requires_authentication_and_revokes_through_client(self):
        with patch.object(webapp, "TWITCH_USER_OAUTH") as oauth, \
             patch.object(webapp, "append_audit_event"):
            status, payload, _ = self.request(
                "/api/v1/twitch/oauth/disconnect", method="POST", body={}
            )
        self.assertEqual(status, 200)
        self.assertTrue(payload["disconnected"])
        oauth.revoke_and_clear.assert_called_once_with()


    def test_disconnect_revokes_saved_grant_and_status_reports_disconnected(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            save_twitch_credentials(data_dir, {"client_id": "client-id", "client_secret": "client-secret"})
            session = Mock()
            response = Mock(status_code=204)
            session.post.return_value = response
            oauth = TwitchUserOAuthClient(data_dir, session=session)
            oauth.store.save({
                "access_token": "access-secret", "refresh_token": "refresh-secret",
                "expires_at": 2000, "scopes": ["user:read:chat", "user:write:chat"],
                "user_id": "123", "login": "botlogin",
            })
            with patch.object(webapp, "DATA_DIR", data_dir), \
                 patch.object(webapp, "TWITCH_USER_OAUTH", oauth), \
                 patch.object(webapp, "append_audit_event"):
                disconnect_status, payload, _ = self.request(
                    "/api/v1/twitch/oauth/disconnect", method="POST", body={}
                )
                status_status, account, _ = self.request("/api/v1/twitch/oauth/status")
            self.assertEqual(disconnect_status, 200)
            self.assertTrue(payload["disconnected"])
            self.assertEqual(status_status, 200)
            self.assertFalse(account["connected"])
            self.assertIsNone(account["user_id"])
            self.assertIsNone(oauth.store.read())
            session.post.assert_called_once()
            self.assertEqual(session.post.call_args.kwargs["data"]["token"], "access-secret")
            response.close.assert_called_once()

    def test_disconnect_then_connect_starts_a_fresh_twitch_consent_flow(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            save_twitch_credentials(data_dir, {
                "client_id": "client-id", "client_secret": "client-secret",
            })
            session = Mock()
            revoked = Mock(status_code=204)
            session.post.return_value = revoked
            oauth = TwitchUserOAuthClient(data_dir, session=session)
            oauth.store.save({
                "access_token": "old-access-token", "refresh_token": "old-refresh-token",
                "expires_at": 2000, "scopes": ["user:read:chat", "user:write:chat"],
                "user_id": "123", "login": "botlogin",
            })
            transactions = TwitchOAuthTransactionStore(data_dir)
            with patch.object(webapp, "DATA_DIR", data_dir), \
                 patch.object(webapp, "TWITCH_OAUTH_REDIRECT_URI", ""), \
                 patch.object(webapp, "TWITCH_OAUTH_TRANSACTIONS", transactions), \
                 patch.object(webapp, "TWITCH_USER_OAUTH", oauth), \
                 patch.object(webapp, "append_audit_event"):
                disconnect_status, disconnected, _ = self.request(
                    "/api/v1/twitch/oauth/disconnect", method="POST", body={}
                )
                self.assertEqual(disconnect_status, 200)
                self.assertTrue(disconnected["disconnected"])
                self.assertIsNone(oauth.store.read())

                opener = urllib.request.build_opener(
                    urllib.request.HTTPHandler(), urllib.request.HTTPSHandler(),
                    type("NoRedirect", (urllib.request.HTTPRedirectHandler,), {
                        "redirect_request": lambda self, req, fp, code, msg, headers, newurl: None,
                    })(),
                )
                request = urllib.request.Request(
                    self.base + "/api/v1/twitch/oauth/start", method="GET"
                )
                try:
                    response = opener.open(request, timeout=3)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    self.assertEqual(response.status, 303)
                    location = response.headers["Location"]
                    cookie = response.headers.get("Set-Cookie", "")
                    self.assertIn("HttpOnly", cookie)
                    self.assertIn("SameSite=Lax", cookie)
                from urllib.parse import parse_qs, urlsplit
                query = parse_qs(urlsplit(location).query)
                self.assertEqual(query.get("force_verify"), ["true"])
                self.assertEqual(query.get("client_id"), ["client-id"])
                self.assertEqual(query.get("redirect_uri"), [self.redirect_uri])
                self.assertEqual(query.get("response_type"), ["code"])
                self.assertIsNone(oauth.store.read())
                self.assertEqual(session.post.call_count, 1)
                revoked.close.assert_called_once()

    def test_bot_oauth_start_is_a_real_browser_redirect_and_forces_consent(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            credentials = data_dir / "twitch-app-credentials.json"
            credentials.write_text(
                json.dumps({"client_id": "client-id", "client_secret": "client-secret"}),
                encoding="utf-8",
            )
            credentials.chmod(0o600)
            transactions = TwitchOAuthTransactionStore(data_dir)
            with patch.object(webapp, "DATA_DIR", data_dir), \
                 patch.object(webapp, "TWITCH_OAUTH_REDIRECT_URI", ""), \
                 patch.object(webapp, "TWITCH_OAUTH_TRANSACTIONS", transactions), \
                 patch.object(webapp, "TWITCH_USER_OAUTH") as oauth, \
                 patch.object(webapp, "append_audit_event"):
                oauth.authorization_url.return_value = (
                    "https://id.twitch.tv/oauth2/authorize?client_id=client-id"
                )
                opener = urllib.request.build_opener(
                    urllib.request.HTTPHandler(),
                    urllib.request.HTTPSHandler(),
                    type("NoRedirect", (urllib.request.HTTPRedirectHandler,), {
                        "redirect_request": lambda self, req, fp, code, msg, headers, newurl: None,
                    })(),
                )
                request = urllib.request.Request(
                    self.base + "/api/v1/twitch/oauth/start", method="GET"
                )
                try:
                    response = opener.open(request, timeout=3)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    self.assertEqual(response.status, 303)
                    self.assertEqual(
                        response.headers.get("Location"),
                        oauth.authorization_url.return_value,
                    )
                    cookie = response.headers.get("Set-Cookie", "")
                    self.assertIn("HttpOnly", cookie)
                    self.assertIn("SameSite=Lax", cookie)
                    self.assertIn("Max-Age=900", cookie)
                oauth.authorization_url.assert_called_once()
                kwargs = oauth.authorization_url.call_args.kwargs
                self.assertEqual(kwargs["redirect_uri"], self.redirect_uri)
                self.assertTrue(kwargs["force_verify"])
                self.assertEqual(len(kwargs["state"]), 43)
                self.assertEqual(len(kwargs["code_challenge"]), 43)

    def test_all_twitch_oauth_connect_grants_force_fresh_consent(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            save_twitch_credentials(data_dir, {
                "client_id": "client-id", "client_secret": "client-secret",
            })
            grants = (
                ("/api/v1/twitch/oauth/connect", "TWITCH_USER_OAUTH",
                 "TWITCH_OAUTH_TRANSACTIONS"),
                ("/api/v1/twitch/oauth/broadcaster/connect", "TWITCH_BROADCASTER_OAUTH",
                 "TWITCH_BROADCASTER_OAUTH_TRANSACTIONS"),
                ("/api/v1/twitch/oauth/moderation/connect", "TWITCH_MODERATION_OAUTH",
                 "TWITCH_MODERATION_OAUTH_TRANSACTIONS"),
            )
            for path, client_name, transactions_name in grants:
                oauth = Mock()
                oauth.authorization_url.return_value = (
                    "https://id.twitch.tv/oauth2/authorize?client_id=client-id"
                )
                with self.subTest(path=path), \
                     patch.object(webapp, "DATA_DIR", data_dir), \
                     patch.object(webapp, "TWITCH_OAUTH_REDIRECT_URI", ""), \
                     patch.object(webapp, client_name, oauth), \
                     patch.object(webapp, transactions_name, TwitchOAuthTransactionStore(
                         data_dir, prefix="test-" + client_name.lower() + "-"
                     )), \
                     patch.object(webapp, "append_audit_event"):
                    status, payload, _ = self.request(
                        path, method="POST", body={},
                        headers={"Origin": self.base, "Host": self.base.split("//", 1)[1]},
                    )
                    self.assertEqual(status, 200, payload)
                    self.assertEqual(payload["authorization_url"], oauth.authorization_url.return_value)
                    self.assertTrue(oauth.authorization_url.call_args.kwargs["force_verify"])

    def test_https_callback_start_uses_https_default_port_when_host_omits_port(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            credentials = data_dir / "twitch-app-credentials.json"
            credentials.write_text(
                json.dumps({"client_id": "client-id", "client_secret": "client-secret"}),
                encoding="utf-8",
            )
            credentials.chmod(0o600)
            transactions = TwitchOAuthTransactionStore(data_dir)
            with patch.object(webapp, "DATA_DIR", data_dir), \
                 patch.object(webapp, "TWITCH_OAUTH_REDIRECT_URI", "https://localhost/api/v1/twitch/oauth/callback"), \
                 patch.object(webapp, "TWITCH_OAUTH_TRANSACTIONS", transactions), \
                 patch.object(webapp, "TWITCH_USER_OAUTH") as oauth, \
                 patch.object(webapp, "append_audit_event"):
                oauth.authorization_url.return_value = "https://id.twitch.tv/oauth2/authorize?client_id=client-id"
                opener = urllib.request.build_opener(
                    urllib.request.HTTPHandler(), urllib.request.HTTPSHandler(),
                    type("NoRedirect", (urllib.request.HTTPRedirectHandler,), {
                        "redirect_request": lambda self, req, fp, code, msg, headers, newurl: None,
                    })(),
                )
                request = urllib.request.Request(
                    self.base + "/api/v1/twitch/oauth/start", method="GET", headers={"Host": "localhost"}
                )
                try:
                    response = opener.open(request, timeout=3)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    self.assertEqual(response.status, 303)
                    self.assertIn("Secure", response.headers.get("Set-Cookie", ""))
                self.assertEqual(oauth.authorization_url.call_args.kwargs["redirect_uri"],
                                 "https://localhost/api/v1/twitch/oauth/callback")

    def test_callback_consumes_browser_bound_state_and_exchanges_fixed_redirect(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchOAuthTransactionStore(Path(directory))
            binding = new_session_binding()
            transaction = store.create(session_binding=binding)
            record_path = next(Path(directory).glob("twitch-oauth-pending-*.json"))
            record = json.loads(record_path.read_text(encoding="utf-8"))
            with patch.object(webapp, "TWITCH_OAUTH_REDIRECT_URI", "https://localhost/api/v1/twitch/oauth/callback"), \
                 patch.object(webapp, "TWITCH_OAUTH_TRANSACTIONS", store), \
                 patch.object(webapp, "TWITCH_USER_OAUTH") as oauth, \
                 patch.object(webapp, "append_audit_event"):
                oauth.exchange_code.return_value = {
                    "user_id": "123", "login": "bot",
                    "scopes": ["user:read:chat", "user:write:chat"],
                }
                status, payload, headers = self.request(
                    "/api/v1/twitch/oauth/callback?code=one-time-code&state=" + transaction["state"],
                    headers={"Host": "localhost", "Cookie": session_cookie_header(binding)},
                )
            self.assertEqual(status, 200)
            self.assertTrue(payload["connected"])
            self.assertEqual(payload["account"]["login"], "bot")
            self.assertIn("Max-Age=0", headers.get("Set-Cookie", ""))
            self.assertIn("Secure", headers.get("Set-Cookie", ""))
            oauth.exchange_code.assert_called_once_with(
                code="one-time-code", redirect_uri="https://localhost/api/v1/twitch/oauth/callback",
                verifier=record["verifier"],
            )
            with self.assertRaises(TwitchUserOAuthError):
                store.consume(state=transaction["state"], session_binding=binding)

    def test_provider_denial_consumes_state_without_exchanging_code(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchOAuthTransactionStore(Path(directory))
            binding = new_session_binding()
            transaction = store.create(session_binding=binding)
            with patch.object(webapp, "TWITCH_OAUTH_REDIRECT_URI", self.redirect_uri), \
                 patch.object(webapp, "TWITCH_OAUTH_TRANSACTIONS", store), \
                 patch.object(webapp, "TWITCH_USER_OAUTH") as oauth, \
                 patch.object(webapp, "append_audit_event"):
                status, payload, headers = self.request(
                    "/api/v1/twitch/oauth/callback?error=access_denied&error_description=private&state=" + transaction["state"],
                    headers={"Cookie": session_cookie_header(binding)},
                )
            self.assertEqual(status, 400)
            self.assertNotIn("private", json.dumps(payload))
            self.assertIn("Max-Age=0", headers.get("Set-Cookie", ""))
            oauth.exchange_code.assert_not_called()
            with self.assertRaises(TwitchUserOAuthError):
                store.consume(state=transaction["state"], session_binding=binding)

    def test_callback_rejects_wrong_browser_binding_without_exchange(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchOAuthTransactionStore(Path(directory))
            binding = new_session_binding()
            transaction = store.create(session_binding=binding)
            with patch.object(webapp, "TWITCH_OAUTH_REDIRECT_URI", self.redirect_uri), \
                 patch.object(webapp, "TWITCH_OAUTH_TRANSACTIONS", store), \
                 patch.object(webapp, "TWITCH_USER_OAUTH") as oauth, \
                 patch.object(webapp, "append_audit_event"):
                status, payload, _ = self.request(
                    "/api/v1/twitch/oauth/callback?code=one-time-code&state=" + transaction["state"],
                    headers={"Cookie": session_cookie_header(new_session_binding())},
                )
            self.assertEqual(status, 400)
            self.assertNotIn("one-time-code", json.dumps(payload))
            oauth.exchange_code.assert_not_called()


    def test_moderation_oauth_reauthorization_uses_missing_requested_scopes(self):
        app_script = Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js"
        source = app_script.read_text(encoding="utf-8")
        self.assertIn(
            'disabled=!result.configured||(result.connected&&!missing.length)',
            source,
        )
        self.assertNotIn(
            'disabled=!result.configured||(result.connected&&!(result.missing_required_scopes?.length))',
            source,
        )


if __name__ == "__main__":
    unittest.main()
