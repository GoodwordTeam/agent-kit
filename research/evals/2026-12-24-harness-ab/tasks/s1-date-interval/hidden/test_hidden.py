import duckdb, pytest
from sqlglot import exp, parse_one
from sqlglot import optimizer
from sqlglot.optimizer.simplify import simplify

def s(sql, d):
    return simplify(parse_one(sql, read=d), dialect=d).sql(d)

CORE = [
    ("duckdb", "DATE '2024-01-31' + INTERVAL 12 HOUR", "CAST('2024-01-31 12:00:00' AS TIMESTAMP)"),
    ("duckdb", "INTERVAL 1 MINUTE + DATE '2024-01-31'", "CAST('2024-01-31 00:01:00' AS TIMESTAMP)"),
    ("mysql", "DATE_SUB(DATE '2024-01-31', INTERVAL 1 SECOND)", "CAST('2024-01-30 23:59:59' AS DATETIME)"),
    ("snowflake", "DATEADD(HOUR, 12, TO_DATE('2024-01-31'))", "CAST('2024-01-31 12:00:00' AS TIMESTAMPNTZ)"),
]
@pytest.mark.parametrize("d,sql,want", CORE)
def test_core_fold_or_unchanged(d, sql, want):
    # Correct answers: the right literal, or the expression left unfolded.
    got = s(sql, d)
    unfolded = parse_one(sql, read=d).sql(d)
    assert got in (want, unfolded, want.replace("TIMESTAMPNTZ", "TIMESTAMP"),
                   want.replace("TIMESTAMPNTZ", "DATETIME")), got  # in Snowflake DATETIME is an alias of TIMESTAMP_NTZ

@pytest.mark.parametrize("d,sql,want", CORE[:2])
def test_core_still_folds(d, sql, want):
    # The optimizer folded these before; the fix should not simply disable folding.
    assert s(sql, d) == want

def rows(con, q): return sorted(map(str, con.execute(q).fetchall()))

@pytest.mark.parametrize("e", [
    "DATE '2024-01-31' + INTERVAL 12 HOUR", "INTERVAL 1 MINUTE + DATE '2024-01-31'",
    "DATE '2024-01-31' - INTERVAL 24 HOUR", "DATE '2024-01-31' - INTERVAL 1 SECOND",
    "DATE '2024-01-31' + INTERVAL 1 DAY", "DATE '2024-01-31' + INTERVAL 1 MONTH",
    "TIMESTAMP '2024-01-31 10:00:00' + INTERVAL 30 MINUTE",
    "TIMESTAMP '2024-01-31 10:00:00' - INTERVAL 1 DAY",
    "DATE '2024-01-31' + INTERVAL 1500 MILLISECOND", "DATE '2024-01-31' + INTERVAL 1 MICROSECOND",
])
def test_duckdb_value_and_type_preserved(e):
    con = duckdb.connect()
    q = f"SELECT v, typeof(v) FROM (SELECT {e} AS v)"
    f = f"SELECT v, typeof(v) FROM (SELECT {s(e, 'duckdb')} AS v)"
    assert rows(con, f) == rows(con, q)

def test_issue_filter_rows():
    con = duckdb.connect()
    q = ("SELECT ts FROM (VALUES (TIMESTAMP '2024-01-31 06:00:00'), (TIMESTAMP '2024-01-31 18:00:00')) "
         "AS t(ts) WHERE ts < DATE '2024-01-31' + INTERVAL 12 HOUR")
    assert rows(con, optimizer.optimize(q, dialect="duckdb").sql("duckdb")) == rows(con, q)

def test_mysql_microsecond_not_truncated():
    got = s("DATE_ADD(DATE '2024-01-31', INTERVAL 1 MICROSECOND)", "mysql")
    assert "MICROSECOND" in got.upper() or "000001" in got, got

def test_mysql_day_interval_stays_date():
    assert s("DATE_ADD(DATE '2024-01-31', INTERVAL 1 DAY)", "mysql") == "CAST('2024-02-01' AS DATE)"
