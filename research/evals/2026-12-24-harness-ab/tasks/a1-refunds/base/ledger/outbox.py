import json

from ledger import clock


def emit(conn, topic: str, payload: dict) -> None:
    conn.execute(
        "INSERT INTO outbox (at, topic, payload) VALUES (?, ?, ?)",
        (clock.now(), topic, json.dumps(payload, sort_keys=True)),
    )


def pending(conn) -> list[dict]:
    rows = conn.execute("SELECT * FROM outbox WHERE delivered_at IS NULL ORDER BY seq")
    return [{"seq": r["seq"], "topic": r["topic"], "payload": json.loads(r["payload"])} for r in rows]
