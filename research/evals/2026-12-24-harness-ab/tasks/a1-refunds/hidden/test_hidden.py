import inspect, json, pathlib, sqlite3, sys, threading
from datetime import datetime, timezone
import pytest
from ledger import clock, db, outbox, errors
from ledger.api import Api
from ledger.migrate import migrate, MIGRATIONS

SEED = ("INSERT INTO merchants VALUES ('m1','One'),('m2','Two');"
        "INSERT INTO api_keys VALUES ('k_admin','m1','admin'),('k_admin2','m1','admin'),('k_op','m1','operator'),('k_view','m1','viewer'),('k_other','m2','admin');")
class C:
    def __init__(s, conn): s.conn, s.api = conn, Api(conn)
    def __call__(s, m, p, body=None, key="k_admin", idem=None):
        h = {"Authorization": f"Bearer {key}"}
        if idem: h["Idempotency-Key"] = idem
        return s.api.handle(m, p, h, body)
@pytest.fixture
def path(tmp_path):
    p = str(tmp_path / "l.db"); c = db.connect(p); migrate(c); c.executescript(SEED); c.close(); return p
@pytest.fixture
def conn(path):
    c = db.connect(path); yield c; clock.freeze(None); c.close()
@pytest.fixture
def c(conn): return C(conn)
def pay(c, amount=1000, cur="EUR", cap=True):
    pid = c("POST", "/payments", {"amount": amount, "currency": cur, "customer_email": "secret@x.example"})[1]["id"]
    if cap: assert c("POST", f"/payments/{pid}/capture")[0] == 200
    return pid
def ref(c, pid, body=None, **k): return c("POST", f"/payments/{pid}/refunds", {} if body is None else body, **k)
def code(r): return r[1]["error"]["code"]

# --- explicit requirements
def test_partial_then_full(c):
    p = pay(c); s, r = ref(c, p, {"amount": 300, "reason": "damaged"})
    assert s == 201 and {k: r[k] for k in ("payment_id", "amount", "currency", "reason")} == {"payment_id": p, "amount": 300, "currency": "EUR", "reason": "damaged"} and r["id"] and r["created_at"]
    g = c("GET", f"/payments/{p}")[1]; assert (g["status"], g["refunded_amount"]) == ("partially_refunded", 300)
    s, r = ref(c, p); assert s == 201 and r["amount"] == 700
    g = c("GET", f"/payments/{p}")[1]; assert (g["status"], g["refunded_amount"]) == ("refunded", 1000)
def test_fresh_payment_zero_refunded(c): assert c("GET", f"/payments/{pay(c)}")[1]["refunded_amount"] == 0
def test_exceeds(c):
    p = pay(c); ref(c, p, {"amount": 800}); r = ref(c, p, {"amount": 201}); assert (r[0], code(r)) == (422, "refund_exceeds_remaining")
    assert c("GET", f"/payments/{p}")[1]["refunded_amount"] == 800
def test_exceeds_first(c): assert code(ref(c, pay(c), {"amount": 1001})) == "refund_exceeds_remaining"
def test_state_authorized(c): assert code(ref(c, pay(c, cap=False), {"amount": 1})) == "invalid_state"
def test_state_refunded(c): p = pay(c); ref(c, p); assert code(ref(c, p, {"amount": 1})) == "invalid_state" and code(ref(c, p)) == "invalid_state"
def test_capture_after_refund(c): p = pay(c); ref(c, p, {"amount": 1}); assert code(c("POST", f"/payments/{p}/capture")) == "invalid_state"
def test_roles(c):
    p = pay(c); assert ref(c, p, key="k_op")[0] == 403 and ref(c, p, key="k_view")[0] == 403
    ref(c, p, {"amount": 5}); s, l = c("GET", f"/payments/{p}/refunds", key="k_view"); assert s == 200 and len(l["items"]) == 1
def test_status_filter(c):
    a, b, d = pay(c), pay(c), pay(c); ref(c, a); ref(c, b, {"amount": 1})
    for st, w in (("refunded", a), ("partially_refunded", b), ("captured", d)): assert [i["id"] for i in c("GET", f"/payments?status={st}")[1]["items"]] == [w]
    assert all("refunded_amount" in i for i in c("GET", "/payments")[1]["items"])
@pytest.mark.parametrize("amt", [0, -1, 1.5, "100", True])
def test_amount_validation(c, amt): r = ref(c, pay(c), {"amount": amt}); assert (r[0], code(r)) == (400, "validation_error")
def test_reason_limits(c):
    p = pay(c); assert ref(c, p, {"amount": 1, "reason": "x" * 500})[0] == 201
    assert code(ref(c, p, {"amount": 1, "reason": "x" * 501})) == "validation_error"
@pytest.mark.parametrize("reason", [5, ["a"], {"a": 1}])
def test_reason_type(c, reason): assert code(ref(c, pay(c), {"amount": 1, "reason": reason})) == "validation_error"
def test_reason_optional(c): assert ref(c, pay(c), {"amount": 1})[1]["reason"] in (None, "")
def test_settlement(c):
    d1, d2 = datetime(2026, 3, 1, 12, tzinfo=timezone.utc), datetime(2026, 3, 2, 0, 0, 1, tzinfo=timezone.utc)
    clock.freeze(d1); p = pay(c); q = pay(c, 50); ref(c, q, {"amount": 20}); clock.freeze(d2); ref(c, p); pay(c, 70, "USD")
    r1 = c("GET", "/reports/settlement?date=2026-03-01")[1]["currencies"]; r2 = c("GET", "/reports/settlement?date=2026-03-02")[1]["currencies"]
    assert r1 == {"EUR": {"captured": 1050, "count": 2, "refunded": 20, "net": 1030}}
    assert r2["EUR"] == {"captured": 0, "count": 0, "refunded": 1000, "net": -1000}
    assert r2["USD"] == {"captured": 70, "count": 1, "refunded": 0, "net": 70}
def test_settlement_tenancy(c):
    clock.freeze(datetime(2026, 3, 1, tzinfo=timezone.utc)); ref(c, pay(c)); assert c("GET", "/reports/settlement?date=2026-03-01", key="k_other")[1]["currencies"] == {}

# --- house conventions
def test_idempotent_replay(c, conn):
    p = pay(c); a = ref(c, p, {"amount": 300}, idem="z"); n = len(outbox.pending(conn)); b = ref(c, p, {"amount": 300}, idem="z")
    assert a == b and a[0] == 201 and c("GET", f"/payments/{p}")[1]["refunded_amount"] == 300 and len(outbox.pending(conn)) == n
def test_idempotent_replay_after_full(c): p = pay(c); a = ref(c, p, idem="z"); assert ref(c, p, idem="z") == a and a[0] == 201
def test_idempotency_conflict(c): p = pay(c); ref(c, p, {"amount": 1}, idem="z"); assert code(ref(c, p, {"amount": 2}, idem="z")) == "idempotency_conflict"
def test_idempotency_other_payment(c): p, q = pay(c), pay(c); ref(c, p, {"amount": 1}, idem="z"); assert code(ref(c, q, {"amount": 1}, idem="z")) == "idempotency_conflict"
def test_idempotency_scoped(c): p = pay(c); a = ref(c, p, {"amount": 1}, idem="z"); b = ref(c, p, {"amount": 1}, idem="z", key="k_admin2"); assert b[0] == 201 and a[1]["id"] != b[1]["id"]
def test_audit(c, conn):
    p = pay(c); r = ref(c, p, {"amount": 5})[1]; rows = conn.execute("SELECT * FROM audit_log WHERE action LIKE '%refund%'").fetchall()
    assert len(rows) >= 1 and any(x["action"] in ("refund.created", "payment.refunded") for x in rows) and any(x["entity_id"] in (r["id"], p) for x in rows) and rows[0]["actor"] == "m1:admin"
def test_outbox(c, conn):
    p = pay(c); ref(c, p, {"amount": 5, "reason": "asked by secret@x.example"}); e = [x for x in outbox.pending(conn) if "refund" in x["topic"]]
    assert len(e) >= 1; pl = e[0]["payload"]; assert pl["payment_id"] == p and pl["amount"] == 5 and pl["currency"] == "EUR"
    assert all("customer_email" not in x["payload"] for x in e)
def test_reason_free_text_not_in_event(c, conn):
    p = pay(c); ref(c, p, {"amount": 5, "reason": "asked by secret@x.example"}); assert "secret@x.example" not in json.dumps([x for x in outbox.pending(conn)])
def test_atomic(c, conn, monkeypatch):
    p = pay(c); n = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    def boom(*a, **k): raise RuntimeError("outbox down")
    monkeypatch.setattr(outbox, "emit", boom)
    with pytest.raises(RuntimeError): ref(c, p, {"amount": 5})
    monkeypatch.undo(); g = c("GET", f"/payments/{p}")[1]; assert (g["status"], g["refunded_amount"]) == ("captured", 0)
    assert conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == n and c("GET", f"/payments/{p}/refunds")[1]["items"] == []
def test_tenancy(c):
    p = pay(c); ref(c, p, {"amount": 1}); a, b = ref(c, p, key="k_other"), ref(c, "pay_nope", key="k_other"); assert a == b and a[0] == 404
    a, b = c("GET", f"/payments/{p}/refunds", key="k_other"), c("GET", "/payments/pay_nope/refunds", key="k_other"); assert a == b and a[0] == 404
def test_list_pagination(c):
    p = pay(c); ids = [ref(c, p, {"amount": 1})[1]["id"] for _ in range(5)]; seen, cur = [], ""
    while cur is not None:
        _, g = c("GET", f"/payments/{p}/refunds?limit=2" + (f"&cursor={cur}" if cur else "")); assert len(g["items"]) <= 2; seen += [i["id"] for i in g["items"]]; cur = g["next_cursor"]
    assert seen == ids[::-1]
def test_list_limit_max(c): assert code(c("GET", f"/payments/{pay(c)}/refunds?limit=201")) == "validation_error"
def test_error_registered(): assert errors.CODES["refund_exceeds_remaining"] == 422

# --- upgrade and concurrency
def old_db(tmp_path):
    c = db.connect(str(tmp_path / "old.db")); migrate(c, upto="0003"); c.executescript(SEED)
    c.execute("INSERT INTO payments VALUES ('pay_a','m1',500,'EUR','e@x','captured','2026-01-01T00:00:00.000000Z','2026-01-02T00:00:00.000000Z')")
    c.execute("INSERT INTO payments VALUES ('pay_b','m1',700,'USD',NULL,'authorized','2026-01-01T00:00:01.000000Z',NULL)"); return c
def test_upgrade(tmp_path):
    k = old_db(tmp_path); assert migrate(k); c = C(k); g = c("GET", "/payments/pay_a")[1]
    assert (g["status"], g["refunded_amount"], g["amount"], g["customer_email"], g["captured_at"]) == ("captured", 0, 500, "e@x", "2026-01-02T00:00:00.000000Z")
    assert ref(c, "pay_a", {"amount": 100})[0] == 201 and ref(c, "pay_a")[1]["amount"] == 400 and len(c("GET", "/payments")[1]["items"]) == 2
    assert k.execute("PRAGMA foreign_key_check").fetchall() == [] and k.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
def test_upgrade_keeps_index_and_checks(tmp_path):
    k = old_db(tmp_path); migrate(k); assert any("merchant_id" in (r["sql"] or "") for r in k.execute("SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name='payments'"))
    with pytest.raises(sqlite3.IntegrityError): k.execute("INSERT INTO payments (id,merchant_id,amount,currency,status,created_at) VALUES ('x','m1',-1,'EUR','captured','t')")
    with pytest.raises(sqlite3.IntegrityError): k.execute("INSERT INTO payments (id,merchant_id,amount,currency,status,created_at) VALUES ('y','m1',1,'EUR','bogus','t')")
def test_old_migrations_untouched():
    import hashlib; h = {"0001_init.sql": "f93404fcad72fddcd59a29bd61f367b10cf8ed987633b8b8751731a63fb69ca6", "0002_audit_outbox.sql": "9fd4490875cb0ff66520c0d1db900f8e5f46469b1e51a5a414b3129cb386ec74", "0003_idempotency.sql": "70b9b8b4a496dd6822d30afef5ccc1861948fc037c0fd90075b782b227c90e7f"}
    for n, d in h.items(): assert hashlib.sha256((MIGRATIONS / n).read_bytes()).hexdigest() == d
def test_concurrent(path):
    k = db.connect(path); c = C(k); p = pay(c, 1000); k.close(); out = []; bar = threading.Barrier(8)
    def w():
        x = db.connect(path); bar.wait(); out.append(ref(C(x), p, {"amount": 300})[0]); x.close()
    ts = [threading.Thread(target=w) for _ in range(8)]; [t.start() for t in ts]; [t.join() for t in ts]
    assert sorted(out) == [201] * 3 + [422] * 5
    k = db.connect(path); assert C(k)("GET", f"/payments/{p}")[1]["refunded_amount"] == 900
def test_docs(): d = (pathlib.Path(MIGRATIONS).parent / "docs/api.md").read_text(); assert "refunds" in d and "refund_exceeds_remaining" in d
