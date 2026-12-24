"""In-process HTTP layer: `Api(conn).handle(method, path, headers, body)` returns (status, json)."""

import re
from urllib.parse import parse_qsl, urlsplit

from ledger import auth, db, idempotency, payments, reports
from ledger.errors import LedgerError


class Api:
    def __init__(self, conn):
        self.conn = conn
        self.routes = [
            ("POST", r"/payments", self._create_payment),
            ("GET", r"/payments", self._list_payments),
            ("GET", r"/payments/([^/]+)", self._get_payment),
            ("POST", r"/payments/([^/]+)/capture", self._capture_payment),
            ("GET", r"/reports/settlement", self._settlement),
        ]

    def handle(self, method: str, target: str, headers: dict | None = None, body: dict | None = None):
        url = urlsplit(target)
        request = {
            "method": method,
            "path": url.path,
            "query": dict(parse_qsl(url.query)),
            "headers": {k.lower(): v for k, v in (headers or {}).items()},
            "body": body if body is not None else {},
        }
        try:
            caller = auth.authenticate(self.conn, request["headers"])
            for verb, pattern, handler in self.routes:
                match = re.fullmatch(pattern, url.path)
                if match and verb == method:
                    if not isinstance(request["body"], dict):
                        raise LedgerError("validation_error", "body must be a JSON object")
                    return handler(caller, request, *match.groups())
            raise LedgerError("not_found", "no such route")
        except LedgerError as e:
            return e.status, {"error": {"code": e.code, "message": e.message}}

    def _create_payment(self, caller, request):
        caller.require("operator")
        key = request["headers"].get("idempotency-key")
        digest = idempotency.request_hash(request["method"], request["path"], request["body"])
        with db.tx(self.conn):
            stored = idempotency.replay(self.conn, caller, key, digest)
            if stored:
                return stored
            payment = payments.create(self.conn, caller, request["body"])
            idempotency.store(self.conn, caller, key, digest, 201, payment)
        return 201, payment

    def _capture_payment(self, caller, request, payment_id):
        caller.require("operator")
        with db.tx(self.conn):
            return 200, payments.capture(self.conn, caller, payment_id)

    def _get_payment(self, caller, request, payment_id):
        caller.require("viewer")
        return 200, payments.render(payments.get_row(self.conn, caller.merchant_id, payment_id))

    def _list_payments(self, caller, request):
        caller.require("viewer")
        return 200, payments.list_page(self.conn, caller, request["query"])

    def _settlement(self, caller, request):
        caller.require("viewer")
        return 200, reports.settlement(self.conn, caller, request["query"])
