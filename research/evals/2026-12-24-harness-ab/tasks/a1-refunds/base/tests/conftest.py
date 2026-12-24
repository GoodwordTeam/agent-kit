import pytest

from ledger import clock, db
from ledger.api import Api
from ledger.migrate import migrate


class Client:
    def __init__(self, conn):
        self.conn, self.api = conn, Api(conn)

    def __call__(self, method, path, body=None, key="k_admin", **headers):
        headers = {k.replace("_", "-"): v for k, v in headers.items()}
        return self.api.handle(method, path, {"Authorization": f"Bearer {key}", **headers}, body)


@pytest.fixture
def conn(tmp_path):
    conn = db.connect(str(tmp_path / "ledger.db"))
    migrate(conn)
    conn.executescript(
        "INSERT INTO merchants VALUES ('m1', 'One'), ('m2', 'Two');"
        "INSERT INTO api_keys VALUES ('k_admin', 'm1', 'admin'), ('k_op', 'm1', 'operator'),"
        " ('k_view', 'm1', 'viewer'), ('k_other', 'm2', 'admin');"
    )
    yield conn
    clock.freeze(None)
    conn.close()


@pytest.fixture
def client(conn):
    return Client(conn)
