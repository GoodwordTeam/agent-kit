The optimizer returns wrong rows for some outer joins when the schema declares columns NOT NULL.

    schema = {t: {"k": exp.DataType.build("INT", nullable=False),
                  "flag": exp.DataType.build("BOOLEAN", nullable=False)} for t in ("l", "r")}
    optimizer.optimize(
        "SELECT l.k FROM l LEFT JOIN r USING (k) WHERE r.flag OR NOT r.flag",
        schema=schema, dialect="duckdb")

`annotate_types` marks `r.flag` as non-null (`expression.meta["nonnull"]` is True and
`expression.type.args["nullable"]` is False) because the schema says so, and `simplify` then folds
the filter to TRUE. But the LEFT JOIN can supply NULL for every column of `r`, so the filter must
drop unmatched rows.

Make type annotation respect joins. A column is only non-null if nothing in the query can make it
NULL. That includes LEFT, RIGHT and FULL joins, nested and parenthesised joins, and columns that are
re-exported by a subquery, CTE or set operation. Columns that really stay non-null (inner joins,
the preserved side of an outer join) must keep the guarantee, because the optimizer relies on it.
When a column is not guaranteed non-null, `meta["nonnull"]` must be absent and the type's `nullable`
arg must be unset (None). The caller's schema objects must not be modified.
