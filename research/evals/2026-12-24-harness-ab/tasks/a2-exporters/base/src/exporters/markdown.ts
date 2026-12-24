import { ExportError } from "../types.ts";
import type { Column, Exporter } from "../types.ts";
import { write } from "../write.ts";

function formatMoney(value: unknown, column: Column, row: number): string {
  if (typeof value !== "number" || !Number.isSafeInteger(value)) {
    throw new ExportError("money must be an integer number of cents", column.key, row);
  }
  const abs = Math.abs(value);
  const whole = String(Math.floor(abs / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${value < 0 ? "-" : ""}${whole}.${String(abs % 100).padStart(2, "0")}`;
}

function formatDate(value: unknown, column: Column, row: number): string {
  const date = value instanceof Date ? value : new Date(String(value));
  if (Number.isNaN(date.getTime())) throw new ExportError("invalid date", column.key, row);
  return date.toISOString().slice(0, 10);
}

function formatCell(value: unknown, column: Column, row: number): string {
  if (value === null || value === undefined || value === "") return "-";
  switch (column.type) {
    case "money":
      return formatMoney(value, column, row);
    case "date":
      return formatDate(value, column, row);
    case "integer":
      if (!Number.isInteger(value)) throw new ExportError("not an integer", column.key, row);
      return String(value);
    case "boolean":
      return value ? "yes" : "no";
    default:
      return String(value);
  }
}

function escape(text: string): string {
  return text.replaceAll("|", "\\|").replace(/\r?\n/g, "<br>");
}

const RIGHT = new Set(["integer", "money"]);

export const markdown: Exporter = async ({ columns, rows }, out) => {
  await write(out, `| ${columns.map((c) => escape(c.label ?? c.key)).join(" | ")} |\n`);
  await write(out, `| ${columns.map((c) => (RIGHT.has(c.type) ? "---:" : "---")).join(" | ")} |\n`);
  let n = 0;
  for await (const row of rows) {
    await write(out, `| ${columns.map((c) => escape(formatCell(row[c.key], c, n))).join(" | ")} |\n`);
    n += 1;
  }
};
