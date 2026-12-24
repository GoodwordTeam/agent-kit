# tabula

Exports tables of typed rows. No runtime dependencies. Node runs the TypeScript directly, so only
erasable syntax is allowed (no `enum`, no parameter properties) and imports name the `.ts` file.

```ts
import { exportTable } from "tabula";
await exportTable({ columns, rows }, { format: "csv", out: process.stdout });
```

    tabula --schema columns.json --format csv < rows.json

| Format | Content |
|---|---|
| `csv` | RFC 4180, CRLF line ends |
| `markdown` | a GitHub table |
| `html` | a `<table>` element |

`npm test` runs the tests. `CONTRIBUTING.md` has the rules for changes.
