import base64
import binascii
import json

from ledger.errors import LedgerError

DEFAULT_LIMIT, MAX_LIMIT = 50, 200


def parse(query: dict) -> tuple[int, tuple[str, str] | None]:
    try:
        limit = int(query.get("limit", DEFAULT_LIMIT))
    except ValueError:
        raise LedgerError("validation_error", "limit must be an integer") from None
    if not 1 <= limit <= MAX_LIMIT:
        raise LedgerError("validation_error", f"limit must be between 1 and {MAX_LIMIT}")
    cursor = query.get("cursor")
    if cursor is None:
        return limit, None
    try:
        created_at, row_id = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        return limit, (str(created_at), str(row_id))
    except (binascii.Error, ValueError, TypeError):
        raise LedgerError("validation_error", "invalid cursor") from None


def page(rows: list, limit: int, render) -> dict:
    """`rows` holds up to limit + 1 rows, newest first."""
    more, rows = len(rows) > limit, rows[:limit]
    cursor = None
    if more:
        last = rows[-1]
        cursor = base64.urlsafe_b64encode(json.dumps([last["created_at"], last["id"]]).encode()).decode()
    return {"items": [render(r) for r in rows], "next_cursor": cursor}
