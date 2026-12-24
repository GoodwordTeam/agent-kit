#!/usr/bin/env python3
"""Every defect either judge called a blocker on the hard tasks, reproduced and tested on every fix.

Judges disagreed on whether to merge, so arms are compared on these instead. Each check returns True when the defect
is present. The list was built from the judges' reports after judging, so it covers what they looked at and no more.
usage: defects.py            all fixes, using each checkout's own code
       defects.py --one s1   run inside one checkout (internal)
"""
import json, os, pathlib, re, subprocess, sys
B = pathlib.Path(os.environ.get("BENCH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
def s1():
    import sqlglot
    from sqlglot import exp, optimizer
    from sqlglot.optimizer.simplify import simplify
    f = lambda q, d: simplify(sqlglot.parse_one(q, read=d), dialect=d)
    def crash(d, q):
        try: f(q, d); optimizer.optimize(q, schema={"t": {"d": "DATE"}}, dialect=d); return False
        except TypeError: return True
    lst = "SELECT * FROM t WHERE DATE_TRUNC('month', d) IN (DATE '2024-01-01' + INTERVAL '1' MONTH, DATE '2024-01-01')"
    half = lambda q, d: bool(re.search(r"\) - INTERVAL", f(q, d).sql(d)))
    tree = f("SELECT * FROM t WHERE x + INTERVAL 1 MICROSECOND = DATE '2024-01-31'", "mysql")
    return {"crash on DATE_TRUNC IN list": crash("duckdb", lst) or crash("postgres", lst) or crash("bigquery", "SELECT * FROM t WHERE DATE_TRUNC(d, MONTH) IN (DATE '2024-01-01' + INTERVAL 1 MONTH, DATE '2024-01-01')"),
            "invalid T-SQL, day interval": half("DATEADD(DAY, 1, x) > CAST('2024-01-31 10:00:00' AS DATETIME2)", "tsql") or half("DATEADD(DAY, 1, x) > CAST('2024-01-31' AS DATETIMEOFFSET)", "tsql"),
            "half-rewritten sub-day comparison": half("DATEADD(HOUR, 1, x) = CAST('2024-01-31' AS DATE)", "tsql") or half("x + INTERVAL '1' HOUR > CAST('2024-01-31' AS DATE)", "presto"),
            "ClickHouse type becomes Nullable": any("Nullable" in f(q, "clickhouse").sql("clickhouse") for q in ("CAST('2024-01-31' AS DATE) + INTERVAL 1 DAY", "CAST('2024-01-31 10:00:00' AS DateTime) + INTERVAL 1 HOUR", "CAST('2024-01-31' AS DATE) + INTERVAL 12 HOUR")),
            "DuckDB TIMESTAMP_NS loses its type": "INTERVAL" not in (o := f("CAST('2024-01-31 10:00:00' AS TIMESTAMP_NS) + INTERVAL 12 HOUR", "duckdb").sql("duckdb")) and "TIMESTAMP_NS" not in o,
            "MySQL microsecond lost": "DATETIME)" in f("x < CAST('2024-01-31' AS DATE) + INTERVAL 1 MICROSECOND", "mysql").sql("mysql"),
            "corrupt parent pointers": any(c.parent is not n for n in tree.walk() for v in n.args.values() for c in (v if isinstance(v, list) else [v]) if isinstance(c, exp.Expression))}
def m1():
    import duckdb, sqlglot
    from sqlglot import exp, optimizer
    from sqlglot.optimizer.annotate_types import annotate_types
    from sqlglot.optimizer.qualify import qualify
    sch = {t: {c: exp.DataType.build(y, nullable=False) for c, y in {"k": "INT", "flag": "BOOLEAN"}.items()} for t in ("l", "r", "s")}
    con = duckdb.connect()
    for t, v in dict(l="(1,true),(2,false),(3,true)", r="(1,true),(4,false)", s="(1,true),(3,false)").items(): con.execute(f"create table {t}(k int not null, flag boolean not null); insert into {t} values {v}")
    rows = lambda q: sorted(map(str, con.execute(q).fetchall()))
    wrong = lambda q: rows(q) != rows(optimizer.optimize(q, schema=sch, dialect="duckdb").sql("duckdb"))
    a = {"t": {"a": "Array(Int32)"}}
    kind = sqlglot.parse_one("SELECT l.k FROM l JOIN r ON l.k = r.k WHERE r.flag OR NOT r.flag", read="duckdb"); kind.args["joins"][0].set("kind", "LEFT")
    return {"POSITIONAL JOIN wrong rows": wrong("SELECT l.k, r.k AS rk FROM l POSITIONAL JOIN r WHERE r.flag OR NOT r.flag"),
            "LATERAL wrong rows": wrong("SELECT l.k, z.k AS zk FROM l LEFT JOIN r ON l.k = r.k CROSS JOIN LATERAL (SELECT s.k FROM s WHERE r.flag OR NOT r.flag) AS z"),
            "ClickHouse subscript type changed": annotate_types(qualify(sqlglot.parse_one("SELECT a[1] AS x FROM t", read="clickhouse"), schema=a, dialect="clickhouse"), schema=a, dialect="clickhouse").selects[0].type.sql("clickhouse") != "Int32",
            "(not from judges) side in kind treated as inner": any(c.meta.get("nonnull") for c in annotate_types(qualify(kind, schema=sch, dialect="duckdb"), schema=sch, dialect="duckdb").find_all(exp.Column) if c.table == "r" and c.name == "flag"),
            "(not from judges) pushdown wrong rows": wrong("SELECT q.flag FROM (SELECT * FROM l LEFT JOIN r USING (k)) AS q WHERE q.flag OR NOT q.flag")}
def m2():
    import duckdb, sqlglot
    con = duckdb.connect(); con.execute("create table t(k int, a int[], x double, flag boolean)")
    T = lambda q, r, w, sch: sqlglot.transpile(q, read=r, write=w, schema=sch)[0]
    arr = {"t": {"k": "INT", "a": "INT[]"}}
    def rejected(q):
        out = T(q, "trino", "duckdb", {"t": {"x": "DOUBLE"}})
        try: con.execute(out); return False
        except duckdb.Error: return True
    typ = lambda q, sch, d="duckdb": (lambda t: t.this.name if t else None)(sqlglot.parse_one(q, read=d, schema=sch).selects[0].unalias().type)
    known = lambda t: t not in (None, "UNKNOWN", "NULL")
    return {"approximate quantile becomes invalid SQL": rejected("SELECT APPROX_PERCENTILE(x, 0.5) FILTER (WHERE x > 1) FROM t") or rejected("SELECT APPROX_PERCENTILE(x, 0.5) OVER (PARTITION BY k) FROM t"),
            "invalid T-SQL for a BOOLEAN filter": "<> 0" not in T("SELECT 1 FROM t WHERE flag", "postgres", "tsql", {"t": {"flag": "BOOLEAN"}}),
            "HAVING or QUALIFY keeps the old array index": "HAVING a[1]" in T("SELECT k FROM t GROUP BY k, a[1] HAVING a[1] > 1", "duckdb", "spark", arr) or "ORDER BY a[2]" in T("SELECT k FROM t QUALIFY ROW_NUMBER() OVER (PARTITION BY a[1] ORDER BY a[2]) = 1", "duckdb", "databricks", arr),
            "ORDER BY aggregate keeps the old array index": "ORDER BY MAX(a[1])" in T("SELECT k, MAX(a[1]) FROM t GROUP BY k ORDER BY MAX(a[1])", "duckdb", "spark", arr),
            "inner column typed from the outer table": "a[0]" in T("SELECT (SELECT a[1] FROM u) FROM t", "duckdb", "spark", {"t": {"a": "INT[]"}}),
            "wrong type through a star union or table function": typ("SELECT b FROM (SELECT * FROM t UNION ALL SELECT * FROM u) AS q", {"t": {"b": "INT", "c": "INT"}, "u": {"c": "TEXT", "b": "TEXT"}}) == "INT" or known(typ("SELECT a FROM t(1)", {"t": {"a": "INT"}}))}
if __name__ == "__main__":
    if sys.argv[1:2] == ["--one"]: print("@@" + json.dumps(globals()[sys.argv[2]]())); sys.exit()
    out = {}
    for t in ("s1", "m1", "m2"):
        dirs = ([] if t == "m2" else [next((B / "tasks").glob(t + "-*")) / "base"]) + sorted((B / "runs").glob(t + "-*/repo")); print("\n" + t)
        for d in dirs:
            if d.name == "repo" and not (d.parent / "result.json").exists(): continue
            r = subprocess.run([str(B / "venv/bin/python"), "-B", str(pathlib.Path(__file__).resolve()), "--one", t], cwd=d, env={**os.environ, "PYTHONPATH": "."}, text=True, capture_output=True)
            line = next((x for x in r.stdout.splitlines() if x.startswith("@@")), None); name = "original code" if d.name == "base" else d.parent.name.split("__", 1)[1]
            if not line: print(name, "ERROR", r.stderr[-300:]); continue
            res = json.loads(line[2:]); out[t + " " + name] = res
            j = {k: v for k, v in res.items() if not k.startswith("(")}
            print(f"  {name:32} {sum(j.values())}/{len(j)}  " + "; ".join(k for k, v in res.items() if v))
    json.dump(out, open(B / "out" / "defects.json", "w"), indent=1)
