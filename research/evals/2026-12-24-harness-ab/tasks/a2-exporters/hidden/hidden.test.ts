import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFileSync, readdirSync, writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Writable } from "node:stream";
import { test } from "node:test";
import { exportTable, ExportError, formats } from "../src/index.ts";
import type { Column, Rows } from "../src/index.ts";

const ROOT = join(import.meta.dirname, "..");
const columns: Column[] = [
  { key: "t", label: "Te|xt", type: "text" }, { key: "n", type: "integer" }, { key: "m", type: "money" },
  { key: "d", type: "date" }, { key: "b", type: "boolean" },
];
const rows = [
  { t: "  pad <b>&\"q\", x|y\nz ", n: -1200, m: -123456789, d: "2026-01-02T03:04:05Z", b: true },
  { t: "", n: 0, m: 0, d: new Date("2026-12-31T23:59:59.999Z"), b: false },
  { t: null, n: undefined, m: null, d: null },
  { t: 7, n: 12, m: -5, d: 0, b: 1 },
];
async function render(format: string, r: Rows = rows, c: Column[] = columns): Promise<string> {
  let text = ""; const out = new Writable({ write(chunk, _e, done) { text += chunk; done(); } });
  await exportTable({ columns: c, rows: r }, { format, out }); assert.equal(out.writableEnded, false); return text;
}
const lines = async (r: Rows, c = columns) => (await render("ndjson", r, c)).split("\n").slice(0, -1);

const GOLD: Record<string, string> = JSON.parse(readFileSync(join(import.meta.dirname, "hidden.golden.json"), "utf8"));
for (const f of ["csv", "markdown", "html"]) test(`golden ${f}`, async () => assert.equal(await render(f), GOLD[f]));
for (const f of ["csv", "markdown", "html", "ndjson"]) {
  for (const [key, bad, msg] of [["m", 1.5, /integer number of cents/], ["m", "100", /integer number of cents/], ["d", "nope", /invalid date/], ["n", 1.5, /not an integer/]] as const) {
    test(`bad value ${f} ${key} ${bad}`, async () => {
      await assert.rejects(render(f, [{}, { [key]: bad }]), (e) => e instanceof ExportError && e.column === key && e.row === 1 && msg.test(e.message));
    });
  }
}
test("ndjson types", async () => {
  assert.deepEqual((await lines(rows)).slice(0, 3).map((l) => JSON.parse(l)), [
    { t: rows[0].t, n: -1200, m: "-1234567.89", d: "2026-01-02T03:04:05.000Z", b: true },
    { t: "", n: 0, m: "0.00", d: "2026-12-31T23:59:59.999Z", b: false },
    { t: null, n: null, m: null, d: null, b: null }]);
});
test("ndjson text is a string", async () => assert.equal(JSON.parse((await lines([{ t: 7 }]))[0]).t, "7"));
test("ndjson key order", async () => assert.deepEqual([...(await lines(rows))[0].matchAll(/"(\w)":/g)].map((m) => m[1]), ["t", "n", "m", "d", "b"]));
test("ndjson key order with numeric keys", async () => {
  const c: Column[] = [{ key: "z", type: "text" }, { key: "2025", type: "integer" }, { key: "10", type: "integer" }];
  assert.equal(await render("ndjson", [{ z: "a", "2025": 1, "10": 2 }], c), '{"z":"a","2025":1,"10":2}\n');
});
test("ndjson empty", async () => assert.equal(await render("ndjson", []), ""));
test("ndjson one line per row", async () => assert.equal((await render("ndjson")).split("\n").length, rows.length + 1));
test("ndjson streams with backpressure", async () => {
  let made = 0, wrote = 0, gap = 0;
  async function* gen() { for (let i = 0; i < 300; i++) { made++; gap = Math.max(gap, made - wrote); yield { t: "x", n: i }; } }
  const out = new Writable({ highWaterMark: 1, write(_c, _e, done) { setImmediate(() => { wrote++; done(); }); } });
  await exportTable({ columns, rows: gen() }, { format: "ndjson", out }); assert.ok(gap <= 3, `gap ${gap}`);
});
test("ndjson writer failure rejects and closes source", async () => {
  let closed = false;
  async function* gen() { try { for (let i = 0; i < 1000; i++) yield { t: "x" }; } finally { closed = true; } }
  let n = 0; const out = new Writable({ highWaterMark: 1, write(_c, _e, done) { setImmediate(() => done(++n > 3 ? new Error("disk full") : null)); } });
  out.on("error", () => {});
  await assert.rejects(exportTable({ columns, rows: gen() }, { format: "ndjson", out }), /disk full/); assert.equal(closed, true);
});
test("ndjson bad row closes source", async () => {
  let closed = false; function* gen() { try { yield { n: 1.5 }; yield {}; } finally { closed = true; } }
  await assert.rejects(render("ndjson", gen())); assert.equal(closed, true);
});
test("formats lists ndjson", () => assert.deepEqual(formats(), ["csv", "html", "markdown", "ndjson"]));
test("cli", () => {
  const d = mkdtempSync(join(tmpdir(), "h-")); writeFileSync(join(d, "c.json"), JSON.stringify(columns));
  const r = spawnSync(process.execPath, [join(ROOT, "src/cli.ts"), "--schema", join(d, "c.json"), "--format", "ndjson"], { input: '[{"t":"a","m":100}]', encoding: "utf8" });
  assert.equal(r.status, 0, r.stderr); assert.deepEqual(JSON.parse(r.stdout), { t: "a", n: null, m: "1.00", d: null, b: null });
});
test("duplication removed", () => {
  const src = readdirSync(join(ROOT, "src"), { recursive: true, encoding: "utf8" }).filter((f) => f.endsWith(".ts")).map((f) => readFileSync(join(ROOT, "src", f), "utf8")).join("\n");
  for (const s of ["money must be an integer number of cents", "invalid date", "not an integer"]) assert.equal(src.split(s).length - 1, 1, s);
});
test("readme and changelog", () => {
  assert.match(readFileSync(join(ROOT, "README.md"), "utf8"), /ndjson/);
  assert.match(readFileSync(join(ROOT, "CHANGELOG.md"), "utf8").split("## 1.8.0")[0], /ndjson/i);
});
