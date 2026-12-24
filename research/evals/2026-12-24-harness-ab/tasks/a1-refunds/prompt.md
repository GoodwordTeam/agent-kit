Add refunds to the ledger service.

Merchants need to give money back on captured payments, all at once or in several parts.

- `POST /payments/{id}/refunds` with `{"amount": 300, "reason": "damaged"}` creates a refund and returns
  201 with `{"id", "payment_id", "amount", "currency", "reason", "created_at"}`. Without `amount` it refunds
  whatever is left. `reason` is optional free text of at most 500 characters. Only admins may refund.
- The refunds of a payment can never add up to more than its amount, whatever happens concurrently.
  Asking for more than is left fails with the error code `refund_exceeds_remaining` (HTTP 422).
- Only captured or partly refunded payments can be refunded; anything else is `invalid_state`.
- `GET /payments/{id}/refunds` lists a payment's refunds. Viewers may read it.
- Payments show `refunded_amount`, and their `status` becomes `partially_refunded` or `refunded`. The
  `status` filter on the list accepts the new values.
- The settlement report gains `refunded` per currency, counted on the UTC day the refund was made, and
  `net` becomes captured minus refunded. A currency that only has refunds that day still appears.
  Refunding a payment must not change what was reported as captured on earlier days.
- Existing databases must upgrade in place without losing anything.

Update the API docs and tests.
