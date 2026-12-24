"""Contracts for pure headless runtime setting policy."""

from headless_runtime_policy import bounded_int_setting


def test_bounded_integer_setting_accepts_and_clamps_integer_values():
    assert bounded_int_setting({"limit": 12}, "limit", 5, 1, 10) == 10
    assert bounded_int_setting({"limit": -4}, "limit", 5, 1, 10) == 1
    assert bounded_int_setting({"limit": 7}, "limit", 5, 1, 10) == 7


def test_bounded_integer_setting_rejects_booleans_and_non_integers():
    for value in (True, False, "7", 7.0, None):
        assert bounded_int_setting({"limit": value}, "limit", 5, 1, 10) == 5


def test_bounded_integer_setting_uses_default_for_missing_key():
    assert bounded_int_setting({}, "limit", 5, 1, 10) == 5
