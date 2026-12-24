#!/usr/bin/env node
import { readFileSync } from "node:fs";
import { json } from "node:stream/consumers";
import { parseArgs } from "node:util";
import { exportTable, formats } from "./index.ts";
import type { Column, Row } from "./index.ts";

const { values } = parseArgs({
  options: { schema: { type: "string" }, format: { type: "string", default: "csv" } },
});

if (!values.schema) {
  console.error(`usage: tabula --schema columns.json [--format ${formats().join("|")}] < rows.json`);
  process.exit(2);
}

try {
  const columns = JSON.parse(readFileSync(values.schema, "utf8")) as Column[];
  const rows = (await json(process.stdin)) as Row[];
  await exportTable({ columns, rows }, { format: values.format, out: process.stdout });
} catch (error) {
  console.error(error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
}
