import unittest
from urllib.parse import urlencode

from twitch_oauth_browser import (
    SESSION_COOKIE_NAME, TwitchOAuthBrowserError, clear_session_cookie_header,
    new_session_binding, parse_callback_query, read_session_binding,
    resolve_redirect_uri, session_cookie_header, validate_redirect_uri,
)


class TwitchOAuthBrowserTests(unittest.TestCase):
    def setUp(self):
        self.state = "s" * 43

    def test_cookie_is_opaque_http_only_lax_and_narrowly_scoped(self):
        binding = new_session_binding()
        self.assertEqual(len(binding), 43)
        header = session_cookie_header(binding, secure=True)
        self.assertIn("HttpOnly", header)
        self.assertIn("SameSite=Lax", header)
        self.assertIn("Secure", header)
        self.assertIn("Path=/api/v1/twitch/oauth", header)
        self.assertEqual(read_session_binding(f"{SESSION_COOKIE_NAME}={binding}"), binding)
        self.assertIn("Max-Age=0", clear_session_cookie_header(secure=True))

    def test_cookie_rejects_duplicate_cookie_headers_and_invalid_values(self):
        binding = new_session_binding()
        with self.assertRaises(TwitchOAuthBrowserError):
            read_session_binding([f"{SESSION_COOKIE_NAME}={binding}", f"{SESSION_COOKIE_NAME}={binding}"])
        with self.assertRaises(TwitchOAuthBrowserError):
            read_session_binding(f"{SESSION_COOKIE_NAME}=bad")

    def test_cookie_policy_rejects_unbounded_lifetime(self):
        with self.assertRaises(ValueError):
            session_cookie_header(new_session_binding(), max_age=901)

    def test_redirect_uri_requires_exact_local_callback_path(self):
        uri = "http://localhost:8080/api/v1/twitch/oauth/callback"
        self.assertEqual(validate_redirect_uri(uri), uri)
        lan_uri = "http://192.168.1.50:8000/api/v1/twitch/oauth/callback"
        self.assertEqual(validate_redirect_uri(lan_uri), lan_uri)
        for bad in (
            "https://evil.example/api/v1/twitch/oauth/callback",
            "http://localhost/callback",
            "http://user@localhost/api/v1/twitch/oauth/callback",
            "http://localhost/api/v1/twitch/oauth/callback?next=/",
            "http://localhost/api/v1/twitch/oauth/callback#fragment",
        ):
            with self.subTest(uri=bad), self.assertRaises(TwitchOAuthBrowserError):
                validate_redirect_uri(bad)

    def test_redirect_uri_auto_uses_local_dashboard_origin(self):
        self.assertEqual(
            resolve_redirect_uri("", "http://localhost:8000"),
            "http://localhost:8000/api/v1/twitch/oauth/callback",
        )
        self.assertEqual(
            resolve_redirect_uri("", "http://127.0.0.1:8000"),
            "http://127.0.0.1:8000/api/v1/twitch/oauth/callback",
        )

    def test_redirect_uri_auto_rejects_lan_and_non_http_origins(self):
        for origin in (
            "http://192.168.1.50:8000",
            "https://localhost:8000",
            "http://evil.example:8000",
            "http://localhost:8000/path",
        ):
            with self.subTest(origin=origin), self.assertRaises(TwitchOAuthBrowserError):
                resolve_redirect_uri("", origin)

    def test_explicit_redirect_uri_takes_precedence(self):
        configured = "http://localhost:8000/api/v1/twitch/oauth/callback"
        self.assertEqual(resolve_redirect_uri(configured, "http://localhost:9000"), configured)

    def test_callback_success_and_provider_error(self):
        success = parse_callback_query(urlencode({"code": "auth-code", "state": self.state}))
        self.assertEqual(success, {"code": "auth-code", "state": self.state})
        denied = parse_callback_query(urlencode({"error": "access_denied", "error_description": "User denied", "state": self.state}))
        self.assertEqual(denied, {"error": "access_denied", "state": self.state})

    def test_callback_accepts_twitch_granted_scope_parameter(self):
        success = parse_callback_query(urlencode({
            "code": "auth-code", "state": self.state,
            "scope": "user:read:chat user:write:chat",
        }))
        self.assertEqual(success, {"code": "auth-code", "state": self.state})

    def test_callback_rejects_invalid_scope_parameter(self):
        for scope in ("user:read:chat%0Aadmin", "x" * 2049):
            query = f"code=auth-code&state={self.state}&scope={scope}"
            with self.subTest(scope=scope[:30]), self.assertRaises(TwitchOAuthBrowserError):
                parse_callback_query(query)

    def test_callback_rejects_duplicate_unknown_mixed_and_malformed_parameters(self):
        bad_queries = (
            f"state={self.state}&state={self.state}&code=x",
            f"state={self.state}&code=x&extra=y",
            f"state={self.state}&code=x&error=access_denied",
            f"state={self.state}&error_description=oops",
            f"state={self.state}&code=",
            "state=short&code=x",
            f"state={self.state}&error=access%0Adenied",
        )
        for query in bad_queries:
            with self.subTest(query=query), self.assertRaises(TwitchOAuthBrowserError):
                parse_callback_query(query)


if __name__ == "__main__":
    unittest.main()
