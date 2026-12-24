import assert from "node:assert/strict";
import { Writable } from "node:stream";
import { test } from "node:test";
import { exportTable, formats } from "../src/index.ts";
import type { Column, Rows } from "../src/index.ts";

const columns: Column[] = [
  { key: "name", label: "Name", type: "text" },
  { key: "paid", type: "money" },
  { key: "at", type: "date" },
];
const rows = [
  { name: 'Ada "A", Ltd', paid: 123456, at: "2026-01-02T03:04:05Z" },
  { name: "Bo|b", paid: 5, at: new Date("2026-02-01T00:00:00Z") },
];

async function render(format: string, r: Rows = rows): Promise<string> {
  let text = "";
  const out = new Writable({ write(chunk, _enc, done) { text += chunk; done(); } });
  await exportTable({ columns, rows: r }, { format, out });
  return text;
}

test("csv", async () => {
  assert.equal(await render("csv"), 'Name,paid,at\r\n"Ada ""A"", Ltd",1234.56,2026-01-02T03:04:05.000Z\r\nBo|b,0.05,2026-02-01T00:00:00.000Z\r\n');
});

test("markdown", async () => {
  assert.equal(await render("markdown"), '| Name | paid | at |\n| --- | ---: | --- |\n| Ada "A", Ltd | 1,234.56 | 2026-01-02 |\n| Bo\\|b | 0.05 | 2026-02-01 |\n');
});

test("html", async () => {
  assert.match(await render("html"), /<td>Ada &quot;A&quot;, Ltd<\/td><td>1,234.56<\/td><td>2026-01-02<\/td>/);
});

test("unknown format", async () => {
  await assert.rejects(render("pdf"), /unknown format "pdf"/);
  assert.deepEqual(formats(), ["csv", "html", "markdown"]);
});
