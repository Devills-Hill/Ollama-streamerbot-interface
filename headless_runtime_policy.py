"""Pure bounded-setting interpretation for the Docker headless runtime."""


def bounded_int_setting(
    settings: dict, key: str, default: int, minimum: int, maximum: int,
) -> int:
    """Accept only integer settings (not booleans) and clamp to a safe range."""
    value = settings.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return max(minimum, min(maximum, value))
