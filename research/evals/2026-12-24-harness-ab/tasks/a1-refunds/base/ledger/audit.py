import json

from ledger import clock


def record(conn, actor: str, action: str, entity: str, entity_id: str, detail: dict) -> None:
    conn.execute(
        "INSERT INTO audit_log (at, actor, action, entity, entity_id, detail) VALUES (?, ?, ?, ?, ?, ?)",
        (clock.now(), actor, action, entity, entity_id, json.dumps(detail, sort_keys=True)),
    )
