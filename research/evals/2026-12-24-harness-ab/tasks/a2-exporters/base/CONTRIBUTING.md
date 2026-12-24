# Contributing

- Output is a contract. People diff exported files, so a change that alters one byte of an existing
  format is a breaking change and needs its own release.
- `rows` may be any iterable or async iterable, and may be far larger than memory. An exporter handles one
  row at a time, never collects them, and waits for the writer when it is full.
- If a row or the writer fails, the export rejects with that error and closes the row source.
- Exporters never end or close `out`; the caller owns it.
- A bad value throws `ExportError` with the column key and the zero-based row number.
- Every format is registered in `src/exporters/index.ts`, listed in the README table, and noted in
  `CHANGELOG.md` under Unreleased.
