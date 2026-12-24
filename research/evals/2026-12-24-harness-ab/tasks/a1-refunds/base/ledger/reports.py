import re

from ledger.errors import LedgerError


def settlement(conn, caller, query: dict) -> dict:
    day = query.get("date", "")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise LedgerError("validation_error", "date must be YYYY-MM-DD")
    rows = conn.execute(
        "SELECT currency, SUM(amount) AS captured, COUNT(*) AS n FROM payments"
        " WHERE merchant_id = ? AND substr(captured_at, 1, 10) = ? GROUP BY currency ORDER BY currency",
        (caller.merchant_id, day),
    )
    return {
        "date": day,
        "currencies": {
            r["currency"]: {"captured": r["captured"], "count": r["n"], "net": r["captured"]} for r in rows
        },
    }
