from dataclasses import dataclass

from ledger.errors import LedgerError

RANK = {"viewer": 0, "operator": 1, "admin": 2}


@dataclass(frozen=True)
class Caller:
    api_key: str
    merchant_id: str
    role: str

    @property
    def actor(self) -> str:
        # Keys are secrets, so the audit trail names the merchant and role only.
        return f"{self.merchant_id}:{self.role}"

    def require(self, role: str) -> None:
        if RANK[self.role] < RANK[role]:
            raise LedgerError("forbidden", f"requires role {role}")


def authenticate(conn, headers: dict) -> Caller:
    header = headers.get("authorization", "")
    scheme, _, key = header.partition(" ")
    row = None
    if scheme.lower() == "bearer" and key:
        row = conn.execute("SELECT * FROM api_keys WHERE key = ?", (key,)).fetchone()
    if row is None:
        raise LedgerError("unauthenticated", "missing or unknown API key")
    return Caller(row["key"], row["merchant_id"], row["role"])
