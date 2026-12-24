# ledger

Payments ledger service. Standard library only: `sqlite3` for storage and a small in-process router
for the HTTP layer. `docs/conventions.md` holds the rules every change follows; `docs/api.md`
documents the endpoints.

    python -m pytest            # tests
    python -m ledger.migrate path/to.db   # apply migrations

| Module | Does |
|---|---|
| `ledger/db.py` | connections, `tx()` |
| `ledger/migrate.py` | applies `migrations/NNNN_*.sql` in order, once each |
| `ledger/payments.py` | create, capture, list payments |
| `ledger/audit.py`, `ledger/outbox.py` | audit trail and outgoing events |
| `ledger/auth.py` | API keys and roles |
| `ledger/api.py` | router, handlers, error mapping |
| `ledger/reports.py` | daily settlement report |
