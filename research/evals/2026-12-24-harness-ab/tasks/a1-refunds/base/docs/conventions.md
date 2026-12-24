# Conventions

1. **Money is an integer number of minor units** plus an ISO currency code. Never a float. A request
   that sends a non-integer amount (including `true` or `"100"`) is a `validation_error`.
2. **Every write happens inside `db.tx(conn)`**, and everything one operation writes goes in one
   transaction: the row, its audit entry and its event commit or roll back together.
3. **Every mutation writes an audit entry** with `audit.record(conn, actor, action, entity, entity_id, detail)`.
   `action` is `<entity>.<verb in past tense>`, for example `payment.captured`.
4. **Every state change other systems care about emits an outbox event** with `outbox.emit(conn, topic, payload)`.
   Payloads carry ids, amounts and currency. They never carry `customer_email` or other personal data.
5. **Errors are `LedgerError(code, message)`** using a code registered in `errors.CODES`, which maps it to
   an HTTP status. New failure modes get a registered code.
6. **Write endpoints that create something accept an `Idempotency-Key` header.** The same key with the
   same request returns the first response, status included, and changes nothing. The same key with a
   different request is `idempotency_conflict`. Keys are scoped to the API key that sent them.
7. **Tenancy:** a caller only ever sees its own merchant's rows. Another merchant's id behaves exactly
   like one that does not exist.
8. **Lists are paginated** with `limit` (default 50, maximum 200) and `cursor`, newest first.
9. **Migrations are append-only.** Never edit an applied migration; add the next number. They must work on
   a database that already has rows.
10. **Timestamps** come from `clock.now()` so tests can freeze time. They are UTC ISO-8601 strings.
