Folding a date plus an interval in the optimizer loses the time of day.

`sqlglot.optimizer.simplify.simplify` turns `DATE '2024-01-31' + INTERVAL 12 HOUR` (DuckDB) into a
plain DATE literal when the expression has not been type-annotated first, so the 12 hours disappear.
In DuckDB the original expression is a TIMESTAMP, and this filter returns different rows before and
after `optimizer.optimize`:

    SELECT ts
    FROM (VALUES (TIMESTAMP '2024-01-31 06:00:00'), (TIMESTAMP '2024-01-31 18:00:00')) AS t(ts)
    WHERE ts < DATE '2024-01-31' + INTERVAL 12 HOUR

Fix it so that folding a date literal with an interval never changes the value or the type the
source dialect gives the expression. It should hold for addition and subtraction, for the interval
on either side of `+`, and for the DATE_ADD / DATE_SUB / DATEADD function forms. If a fold cannot be
done without losing information, leave the expression as it was written.
