import uuid

from ledger import audit, clock, outbox, pagination
from ledger.errors import LedgerError

CURRENCIES = {"EUR", "USD", "GBP", "JPY"}
STATUSES = {"authorized", "captured"}


def render(row) -> dict:
    return {
        "id": row["id"],
        "amount": row["amount"],
        "currency": row["currency"],
        "customer_email": row["customer_email"],
        "status": row["status"],
        "created_at": row["created_at"],
        "captured_at": row["captured_at"],
    }


def validate_amount(amount) -> int:
    if type(amount) is not int or amount <= 0:
        raise LedgerError("validation_error", "amount must be a positive integer of minor units")
    return amount


def get_row(conn, merchant_id: str, payment_id: str):
    row = conn.execute(
        "SELECT * FROM payments WHERE id = ? AND merchant_id = ?", (payment_id, merchant_id)
    ).fetchone()
    if row is None:
        raise LedgerError("not_found", "payment not found")
    return row


def create(conn, caller, body: dict) -> dict:
    amount = validate_amount(body.get("amount"))
    currency = body.get("currency")
    if currency not in CURRENCIES:
        raise LedgerError("validation_error", "unsupported currency")
    payment_id = f"pay_{uuid.uuid4().hex}"
    conn.execute(
        "INSERT INTO payments (id, merchant_id, amount, currency, customer_email, status, created_at)"
        " VALUES (?, ?, ?, ?, ?, 'authorized', ?)",
        (payment_id, caller.merchant_id, amount, currency, body.get("customer_email"), clock.now()),
    )
    event = {"payment_id": payment_id, "amount": amount, "currency": currency}
    audit.record(conn, caller.actor, "payment.created", "payment", payment_id, event)
    outbox.emit(conn, "payment.created", event)
    return render(get_row(conn, caller.merchant_id, payment_id))


def capture(conn, caller, payment_id: str) -> dict:
    row = get_row(conn, caller.merchant_id, payment_id)
    if row["status"] != "authorized":
        raise LedgerError("invalid_state", f"cannot capture a payment that is {row['status']}")
    conn.execute(
        "UPDATE payments SET status = 'captured', captured_at = ? WHERE id = ?", (clock.now(), payment_id)
    )
    event = {"payment_id": payment_id, "amount": row["amount"], "currency": row["currency"]}
    audit.record(conn, caller.actor, "payment.captured", "payment", payment_id, event)
    outbox.emit(conn, "payment.captured", event)
    return render(get_row(conn, caller.merchant_id, payment_id))


def list_page(conn, caller, query: dict) -> dict:
    limit, after = pagination.parse(query)
    sql, params = "SELECT * FROM payments WHERE merchant_id = ?", [caller.merchant_id]
    if "status" in query:
        if query["status"] not in STATUSES:
            raise LedgerError("validation_error", "unknown status")
        sql, params = sql + " AND status = ?", [*params, query["status"]]
    if after:
        sql, params = sql + " AND (created_at, id) < (?, ?)", [*params, *after]
    rows = conn.execute(sql + " ORDER BY created_at DESC, id DESC LIMIT ?", [*params, limit + 1]).fetchall()
    return pagination.page(rows, limit, render)
