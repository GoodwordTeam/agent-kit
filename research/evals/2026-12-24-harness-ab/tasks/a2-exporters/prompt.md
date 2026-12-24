Add an `ndjson` format to tabula, and stop the three exporters from each carrying their own copy of the
value formatting.

`ndjson` writes one JSON object per line, ending each line with `\n`, with the columns' keys in column order
(keys, not labels) and no header line. Values keep their JSON types: integers are numbers, booleans are
booleans, text is a string, money is a decimal string such as `"-1234.56"` so nobody loses cents to
floating point, dates are full ISO strings, and missing values are `null`. Bad values fail the way they do in
the other formats. It works from the library and the CLI.

The money, date and cell formatting is duplicated in `csv.ts`, `markdown.ts` and `html.ts`. Bring it together
so there is one implementation of what is really shared.
