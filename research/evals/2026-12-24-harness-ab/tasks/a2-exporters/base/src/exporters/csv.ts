import { ExportError } from "../types.ts";
import type { Column, Exporter } from "../types.ts";
import { write } from "../write.ts";

function formatMoney(value: unknown, column: Column, row: number): string {
  if (typeof value !== "number" || !Number.isSafeInteger(value)) {
    throw new ExportError("money must be an integer number of cents", column.key, row);
  }
  const sign = value < 0 ? "-" : "";
  const abs = Math.abs(value);
  return `${sign}${Math.floor(abs / 100)}.${String(abs % 100).padStart(2, "0")}`;
}

function formatDate(value: unknown, column: Column, row: number): string {
  const date = value instanceof Date ? value : new Date(String(value));
  if (Number.isNaN(date.getTime())) throw new ExportError("invalid date", column.key, row);
  return date.toISOString();
}

function formatCell(value: unknown, column: Column, row: number): string {
  if (value === null || value === undefined) return "";
  switch (column.type) {
    case "money":
      return formatMoney(value, column, row);
    case "date":
      return formatDate(value, column, row);
    case "integer":
      if (!Number.isInteger(value)) throw new ExportError("not an integer", column.key, row);
      return String(value);
    case "boolean":
      return value ? "true" : "false";
    default:
      return String(value);
  }
}

function escape(text: string): string {
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export const csv: Exporter = async ({ columns, rows }, out) => {
  await write(out, `${columns.map((c) => escape(c.label ?? c.key)).join(",")}\r\n`);
  let n = 0;
  for await (const row of rows) {
    await write(out, `${columns.map((c) => escape(formatCell(row[c.key], c, n))).join(",")}\r\n`);
    n += 1;
  }
};
