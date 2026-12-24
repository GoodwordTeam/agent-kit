Add an optional `schema` keyword to `sqlglot.transpile`, `parse` and `parse_one`, and to
`Dialect.transpile` / `Dialect.parse`, so that type-sensitive translations can use the real column
types of the source tables.

Example. Spark's MD5 accepts strings and binary values, Trino's takes binary only:

    sqlglot.transpile("SELECT MD5(b) AS digest FROM t", read="spark", write="trino",
                      schema={"t": {"b": "BINARY"}})
    # ['SELECT LOWER(TO_HEX(MD5(b))) AS digest FROM t']      <- no needless CAST

Requirements:

- `schema` is keyword-only in `transpile`. It accepts a plain mapping or a `Schema` instance such as
  `MappingSchema`.
- `parse` / `parse_one` with a schema return trees whose expressions carry inferred types.
- The schema only adds type information. The SQL must otherwise come out as it was written: no added
  table qualifiers, aliases or quotes, and no errors for columns or tables the schema does not list.
  Those stay untyped.
- An empty mapping opts in too, for queries whose types can be inferred from the SQL alone.
  `schema=None` (the default) keeps today's behaviour exactly, including no types on the tree.
- A missing type is better than a wrong one.
- It has to work for every dialect, for multi-statement input, for `into=`, and for all the places
  where inferred types drive generation (for example array index offsets between DuckDB and Spark).
- Document it in the README and the docstrings.
