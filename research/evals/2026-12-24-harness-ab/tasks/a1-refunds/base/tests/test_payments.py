from datetime import datetime, timezone

from ledger import clock, outbox


def pay(client, amount=1000, currency="EUR", capture=True, **kw):
    status, payment = client("POST", "/payments", {"amount": amount, "currency": currency, "customer_email": "a@b.example"}, **kw)
    assert status == 201
    if capture:
        assert client("POST", f"/payments/{payment['id']}/capture")[0] == 200
    return payment["id"]


def test_create_and_capture(client):
    pid = pay(client)
    status, payment = client("GET", f"/payments/{pid}")
    assert status == 200 and payment["status"] == "captured"
    assert client("POST", f"/payments/{pid}/capture")[1]["error"]["code"] == "invalid_state"


def test_amount_must_be_integer(client):
    for amount in (0, -5, 1.5, "100", True, None):
        assert client("POST", "/payments", {"amount": amount, "currency": "EUR"})[0] == 400


def test_roles_and_tenancy(client):
    pid = pay(client)
    assert client("POST", "/payments", {"amount": 1, "currency": "EUR"}, key="k_view")[0] == 403
    assert client("GET", f"/payments/{pid}", key="k_other")[0] == 404
    assert client("GET", f"/payments/{pid}", key="nope")[0] == 401


def test_idempotent_create(client):
    body = {"amount": 5, "currency": "EUR"}
    first = client("POST", "/payments", body, idempotency_key="a")
    assert client("POST", "/payments", body, idempotency_key="a") == first
    assert client("POST", "/payments", {**body, "amount": 6}, idempotency_key="a")[1]["error"]["code"] == "idempotency_conflict"
    assert len(client("GET", "/payments")[1]["items"]) == 1


def test_events_carry_no_personal_data(client, conn):
    pay(client)
    events = outbox.pending(conn)
    assert [e["topic"] for e in events] == ["payment.created", "payment.captured"]
    assert all("a@b.example" not in str(e) for e in events)


def test_pagination(client):
    ids = [pay(client, capture=False) for _ in range(5)]
    seen, cursor = [], ""
    while cursor is not None:
        _, page = client("GET", "/payments?limit=2" + (f"&cursor={cursor}" if cursor else ""))
        seen += [p["id"] for p in page["items"]]
        cursor = page["next_cursor"]
    assert seen == ids[::-1]


def test_settlement(client):
    clock.freeze(datetime(2026, 3, 1, 23, 59, tzinfo=timezone.utc))
    pay(client, 1000)
    pay(client, 250)
    _, report = client("GET", "/reports/settlement?date=2026-03-01")
    assert report["currencies"] == {"EUR": {"captured": 1250, "count": 2, "net": 1250}}
