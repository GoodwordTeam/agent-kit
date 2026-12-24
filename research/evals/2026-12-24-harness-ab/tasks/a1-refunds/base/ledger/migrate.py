import pathlib
import sys

from ledger import db

MIGRATIONS = pathlib.Path(__file__).resolve().parent.parent / "migrations"


def _statements(sql: str) -> list[str]:
    lines = [line for line in sql.splitlines() if not line.strip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


def migrate(conn, directory: pathlib.Path = MIGRATIONS, upto: str | None = None) -> list[str]:
    """Apply pending migrations in order. `upto` stops after that number, for tests."""
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY)")
    done = {row["version"] for row in conn.execute("SELECT version FROM schema_migrations")}
    applied = []
    for path in sorted(directory.glob("[0-9][0-9][0-9][0-9]_*.sql")):
        version = path.name[:4]
        if upto and version > upto:
            break
        if version in done:
            continue
        with db.tx(conn):
            for statement in _statements(path.read_text()):
                conn.execute(statement)
            conn.execute("INSERT INTO schema_migrations (version) VALUES (?)", (version,))
        applied.append(version)
    return applied


if __name__ == "__main__":
    print("applied:", ", ".join(migrate(db.connect(sys.argv[1]))) or "nothing")
