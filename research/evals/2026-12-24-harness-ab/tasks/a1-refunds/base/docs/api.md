# API

All requests carry `Authorization: Bearer <api key>`. Roles: `viewer` reads, `operator` reads and
creates or captures payments, `admin` can do everything.

## POST /payments
`{"amount": 1200, "currency": "EUR", "customer_email": "a@b.example"}`, role `operator`.
Returns 201 and the payment. Accepts `Idempotency-Key`.

## POST /payments/{id}/capture
Role `operator`. Returns 200 and the payment. Capturing twice is `invalid_state`.

## GET /payments/{id}, GET /payments
Role `viewer`. The list takes `limit`, `cursor` and `status`.

## GET /reports/settlement?date=YYYY-MM-DD
Role `viewer`. Captured totals for one UTC day, per currency:
`{"date": "...", "currencies": {"EUR": {"captured": 1200, "count": 1, "net": 1200}}}`.

## Errors
`{"error": {"code": "...", "message": "..."}}`
