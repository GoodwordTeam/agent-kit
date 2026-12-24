from datetime import datetime, timezone

_frozen = None


def now() -> str:
    value = _frozen or datetime.now(timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def freeze(value) -> None:
    """Fix the clock for a test. Pass None to release it."""
    global _frozen
    _frozen = value
