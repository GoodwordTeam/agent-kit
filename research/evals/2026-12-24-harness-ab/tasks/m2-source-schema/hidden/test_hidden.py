import pytest, sqlglot
from sqlglot import Dialect, MappingSchema, exp, parse, parse_one, transpile

SP = dict(read="spark", write="trino")
def test_binary(): assert transpile("SELECT MD5(b) AS digest FROM t", schema={"t": {"b": "BINARY"}}, **SP) == ["SELECT LOWER(TO_HEX(MD5(b))) AS digest FROM t"]
def test_string(): assert transpile("SELECT MD5(s) AS digest FROM t", schema={"t": {"s": "STRING"}}, **SP) == ["SELECT LOWER(TO_HEX(MD5(CAST(s AS VARBINARY)))) AS digest FROM t"]
def test_none_same_as_before():
    q = "SELECT MD5(s) AS digest FROM t"
    assert transpile(q, schema=None, **SP) == transpile(q, **SP)
    assert parse_one("SELECT 1 AS n", schema=None).selects[0].type is None
def test_mapping_schema_and_into():
    sql = "WITH src AS (SELECT value FROM items) SELECT value FROM src"
    sc = MappingSchema({"items": {"value": "FLOAT"}}, dialect="snowflake")
    q = parse_one(sql, dialect="snowflake", into=exp.Select, schema=sc)
    assert q.sql("snowflake") == sql and q.selects[0].is_type(exp.DType.DOUBLE)
def test_unlisted_column():
    q = parse_one("SELECT missing FROM items", read="snowflake", schema={"items": {"value": "FLOAT"}})
    assert q.sql("snowflake") == "SELECT missing FROM items"
    assert q.selects[0].type is None or q.selects[0].is_type(exp.DType.UNKNOWN)
def test_multi_statement():
    first, empty, last = parse("SELECT 1 AS n;; SELECT 2 AS n", schema={})
    assert empty is None and first.selects[0].is_type(exp.DType.INT) and last.selects[0].is_type(exp.DType.INT)
def test_dialect_methods():
    d = Dialect.get_or_raise("spark")
    assert d.parse("SELECT n FROM t", schema={"t": {"n": "INT"}})[0].selects[0].is_type(exp.DType.INT)
    assert d.transpile("SELECT n FROM t", schema={"t": {"n": "INT"}}) == ["SELECT n FROM t"]
def test_athena():
    assert Dialect.get_or_raise("athena").parse("SELECT n FROM t", schema={"t": {"n": "INT"}})[0].selects[0].is_type(exp.DType.INT)
def test_keyword_only():
    with pytest.raises(TypeError): transpile("SELECT 1", None, None, True, None, {})

ASIS = [
    ("SELECT a, b + 1 FROM t", "duckdb"), ("SELECT * FROM t", "duckdb"), ("SELECT t.*, a FROM t", "spark"),
    ("SELECT a FROM (SELECT a FROM t)", "spark"), ("SELECT x.a FROM t AS x JOIN u USING (a)", "postgres"),
    ("SELECT a AS z FROM t GROUP BY 1 ORDER BY z", "postgres"), ("SELECT zzz, a FROM t, nope", "duckdb"),
    ("INSERT INTO t SELECT a FROM u", "postgres"), ("CREATE TABLE n AS SELECT a FROM t", "duckdb"),
    ("UPDATE t SET a = 1 WHERE b = 2", "postgres"), ("DELETE FROM t WHERE a = 1", "postgres"),
    ("SELECT A, \"b\" FROM T", "snowflake"),
]
@pytest.mark.parametrize("sql,d", ASIS)
def test_sql_as_written(sql, d):
    sc = {"t": {"a": "INT", "b": "INT"}, "u": {"a": "INT"}}
    base = transpile(sql, read=d, write=d)
    assert transpile(sql, read=d, write=d, schema=sc) == base
    assert transpile(sql, read=d, write=d, schema={}) == base

@pytest.mark.parametrize("sql,want", [
    ("SELECT [42, 17] AS a, a[1]", "SELECT ARRAY(42, 17) AS a, a[0]"),
    ("SELECT [42] AS a, COALESCE(a, a)[1]", "SELECT ARRAY(42) AS a, COALESCE(a, a)[0]"),
])
def test_array_offset_inferred(sql, want): assert transpile(sql, read="duckdb", write="spark", schema={}) == [want]
def test_array_offset_schema():
    assert transpile("SELECT x[1] FROM t", read="duckdb", write="bigquery", schema={"t": {"x": "INT[]"}}) == ["SELECT x[0] FROM t"]
def test_struct_field_type():
    got = transpile("SELECT MD5(p.s) FROM (SELECT NAMED_STRUCT('s', 'abc') AS p) t", schema={}, **SP)
    assert "MD5(CAST(p.s AS VARBINARY))" in got[0]
def test_star_then_field():
    q = parse_one("SELECT *, p.s FROM (SELECT NAMED_STRUCT('s', 'abc') AS p) t", read="spark", schema={})
    assert q.selects[1].is_type(exp.DType.VARCHAR)
def test_group_by_alias_not_wrong_type():
    q = parse_one("SELECT 'abc' AS a, COUNT(*) FROM (VALUES (1)) t(u) GROUP BY a", read="duckdb", schema={})
    k = q.args["group"].expressions[0]
    assert k.type is None or not k.is_type(exp.DType.INT)
def test_ambiguous_star_not_wrong():
    q = parse_one("SELECT p.*, p.s, t.* FROM (SELECT STRUCT('abc' AS s, 9 AS n) AS p, 1 AS u, 2 AS v) t", read="bigquery", schema={})
    ty = q.selects[1].type
    assert ty is None or q.selects[1].is_type(*exp.DataType.TEXT_TYPES, exp.DType.UNKNOWN)
@pytest.mark.parametrize("sql", ["SELECT 1, ARRAY(1)[0] FROM t", "SELECT STRUCT(a, b) FROM t"])
def test_unknown_same_as_without(sql): assert transpile(sql, schema={}, **SP) == transpile(sql, **SP)
def test_caller_schema_not_mutated():
    sc = {"t": {"b": "BINARY"}}; transpile("SELECT MD5(b) FROM t", schema=sc, **SP); assert sc == {"t": {"b": "BINARY"}}
def test_readme_mentions(): 
    import pathlib; r = pathlib.Path(sqlglot.__file__).parent.parent / "README.md"; assert "schema=" in r.read_text()
