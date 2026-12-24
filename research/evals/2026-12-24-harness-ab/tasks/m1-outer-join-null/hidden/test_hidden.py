import duckdb, pytest
from sqlglot import exp, parse_one, optimizer
from sqlglot.optimizer.annotate_types import annotate_types
from sqlglot.optimizer.qualify import qualify

T, N = True, None
CASES = [
    ("SELECT a.x, b.x FROM a JOIN b ON TRUE", (T, T)),
    ("SELECT a.x, b.x FROM a CROSS JOIN b", (T, T)),
    ("SELECT a.x FROM a LEFT SEMI JOIN b ON a.x = b.x", (T,)),
    ("SELECT a.x, b.x FROM a LEFT JOIN b ON TRUE", (T, N)),
    ("SELECT a.x, b.x FROM a LEFT JOIN a AS b ON TRUE", (T, N)),
    ("SELECT a.x, b.x FROM a RIGHT JOIN b ON TRUE", (N, T)),
    ("SELECT a.x, b.x FROM a FULL OUTER JOIN b ON TRUE", (N, N)),
    ("SELECT a.x, b.x, c.x FROM a RIGHT JOIN b ON TRUE JOIN c ON TRUE", (N, T, T)),
    ("SELECT a.x, b.x, c.x FROM a LEFT JOIN b ON TRUE RIGHT JOIN c ON TRUE", (N, N, T)),
    ("SELECT a.x, b.x, c.x FROM a JOIN (b RIGHT JOIN c ON TRUE) ON TRUE", (T, N, T)),
    ("SELECT a.x, b.x, c.x FROM a LEFT JOIN (b JOIN c ON TRUE) ON TRUE", (T, N, N)),
    ("SELECT a.x, b.x, c.x FROM (a JOIN b ON TRUE) RIGHT JOIN c ON TRUE", (N, N, T)),
    ("SELECT q.x FROM (SELECT b.x AS x FROM a LEFT JOIN b ON TRUE) AS q", (N,)),
    ("SELECT q.x FROM (SELECT a.x AS x FROM a LEFT JOIN b ON TRUE) AS q", (T,)),
    ("SELECT a.x, q.x FROM a LEFT JOIN (SELECT b.x AS x FROM b) AS q ON TRUE", (T, N)),
    ("WITH q AS (SELECT b.x AS x FROM b) SELECT (SELECT q.x), (SELECT q.x FROM q) FROM a LEFT JOIN q ON TRUE", (N, T)),
]
@pytest.mark.parametrize("sql,want", CASES)
def test_nullability(sql, want):
    nn = exp.DataType.build("INT", nullable=False)
    schema = {t: {"x": nn} for t in "abc"}
    q = annotate_types(parse_one(sql, dialect="duckdb"), schema=schema)
    cols = [p.find(exp.Column) for p in q.selects]
    assert tuple(c.meta_get("nonnull") for c in cols) == want
    for c, f in zip(cols, want):
        assert c.is_type(exp.DType.INT)
        assert c.type.args.get("nullable") is (False if f else None)
    assert nn.args.get("nullable") is False

def test_reannotate_after_join_change():
    schema = {"t": {"x": exp.DataType.build("INT", nullable=False)}}
    q = parse_one("SELECT NOT b.x = 1 FROM t AS a JOIN t AS b ON TRUE")
    p = q.selects[0]
    annotate_types(q, schema=schema); assert p.meta_get("nonnull") is True
    q.args["joins"][0].set("side", "LEFT")
    annotate_types(q, schema=schema)
    assert p.find(exp.Column).meta_get("nonnull") is None
    assert p.meta_get("nonnull") is None

@pytest.mark.parametrize("proj,want", [
    ("SELECT t.a AS v FROM t", T), ("SELECT NULLIF(t.a, t.a) AS v FROM t", N),
])
def test_projected(proj, want):
    nn = exp.DataType.build("DECIMAL(10, 0)", nullable=False); schema = {"t": {"a": nn}}
    q = qualify(parse_one(f"WITH q AS ({proj}) SELECT q.v FROM q", dialect="duckdb"), schema=schema, dialect="duckdb")
    annotate_types(q, schema=schema, dialect="duckdb")
    c = q.selects[0].this
    assert c.type.sql("duckdb") == "DECIMAL(10, 0)" and c.meta_get("nonnull") is want
    assert nn.args.get("nullable") is False

ROWS = [
    "SELECT l.k FROM l LEFT JOIN r USING (k) WHERE r.flag OR NOT r.flag",
    "SELECT q.flag FROM (SELECT * FROM l LEFT JOIN r USING (k)) AS q WHERE q.flag OR NOT q.flag",
    "SELECT r.k FROM l RIGHT JOIN r USING (k) WHERE l.flag OR NOT l.flag",
    "SELECT l.k FROM l FULL JOIN r USING (k) WHERE r.flag OR NOT r.flag",
    "SELECT l.k FROM l LEFT JOIN r USING (k) WHERE r.flag OR (NOT r.flag AND l.k = 2)",
    "WITH q AS (SELECT r.flag FROM l LEFT JOIN r USING (k) LIMIT 10) SELECT q.flag FROM q WHERE q.flag OR NOT q.flag",
    "SELECT q.v = 2 AND q.v <> 2 FROM (SELECT l.v + r.v AS v FROM l LEFT JOIN r USING (k) LIMIT 10) AS q",
    "SELECT q.v = 1 AND q.v <> 1 FROM (SELECT (SELECT l.k FROM l WHERE FALSE) AS v UNION ALL SELECT l.k AS v FROM l) q",
    "SELECT q.v = 1 AND q.v <> 1 FROM (SELECT l.v FROM l UNION ALL SELECT r.v FROM l LEFT JOIN r USING (k)) q",
]
@pytest.mark.parametrize("sql", ROWS)
def test_rows_match_duckdb(sql):
    schema = {t: {"k": exp.DataType.build("INT", nullable=False), "flag": exp.DataType.build("BOOLEAN", nullable=False),
                  "v": exp.DataType.build("DECIMAL(10, 0)", nullable=False)} for t in ("l", "r")}
    con = duckdb.connect()
    for t, rows in (("l", "(1, FALSE), (2, TRUE)"), ("r", "(1, TRUE), (3, FALSE)")):
        con.execute(f"CREATE TABLE {t} (k INT NOT NULL, flag BOOLEAN NOT NULL, v DECIMAL(10,0) NOT NULL DEFAULT 1)")
        con.execute(f"INSERT INTO {t} (k, flag) VALUES {rows}")
    o = optimizer.optimize(sql, schema=schema, dialect="duckdb", constant_propagation=True).sql("duckdb")
    assert sorted(map(str, con.execute(o).fetchall())) == sorted(map(str, con.execute(sql).fetchall()))

def test_guarantee_still_used_by_simplify():
    schema = {t: {"k": exp.DataType.build("INT", nullable=False), "flag": exp.DataType.build("BOOLEAN", nullable=False)} for t in ("l", "r")}
    o = optimizer.optimize("SELECT l.k FROM l JOIN r USING (k) WHERE r.flag OR NOT r.flag", schema=schema, dialect="duckdb").sql()
    assert "flag" not in o
