import hashlib
import json

from ledger import clock
from ledger.errors import LedgerError


def request_hash(method: str, path: str, body: dict) -> str:
    return hashlib.sha256(json.dumps([method, path, body], sort_keys=True).encode()).hexdigest()


def replay(conn, caller, key: str | None, digest: str) -> tuple[int, dict] | None:
    """The stored response for this key, or None. Call inside the write transaction."""
    if key is None:
        return None
    row = conn.execute(
        "SELECT * FROM idempotency_keys WHERE api_key = ? AND key = ?", (caller.api_key, key)
    ).fetchone()
    if row is None:
        return None
    if row["request_hash"] != digest:
        raise LedgerError("idempotency_conflict", "Idempotency-Key was used with a different request")
    return row["status"], json.loads(row["response"])


def store(conn, caller, key: str | None, digest: str, status: int, response: dict) -> None:
    if key is not None:
        conn.execute(
            "INSERT INTO idempotency_keys VALUES (?, ?, ?, ?, ?, ?)",
            (caller.api_key, key, digest, status, json.dumps(response), clock.now()),
        )
