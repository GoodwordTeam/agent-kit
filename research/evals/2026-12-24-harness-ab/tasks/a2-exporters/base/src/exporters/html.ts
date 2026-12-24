import { ExportError } from "../types.ts";
import type { Column, Exporter } from "../types.ts";
import { write } from "../write.ts";

function formatMoney(value: unknown, column: Column, row: number): string {
  if (typeof value !== "number" || !Number.isSafeInteger(value)) {
    throw new ExportError("money must be an integer number of cents", column.key, row);
  }
  const abs = Math.abs(value);
  const whole = String(Math.floor(abs / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const text = `${whole}.${String(abs % 100).padStart(2, "0")}`;
  return value < 0 ? `(${text})` : text;
}

function formatDate(value: unknown, column: Column, row: number): string {
  const date = value instanceof Date ? value : new Date(String(value));
  if (Number.isNaN(date.getTime())) throw new ExportError("invalid date", column.key, row);
  return date.toISOString().slice(0, 10);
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
      return value ? "yes" : "no";
    default:
      return String(value).trim();
  }
}

const ENTITIES: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };

function escape(text: string): string {
  return text.replace(/[&<>"]/g, (c) => ENTITIES[c]);
}

export const html: Exporter = async ({ columns, rows }, out) => {
  await write(out, `<table>\n<thead><tr>${columns.map((c) => `<th>${escape(c.label ?? c.key)}</th>`).join("")}</tr></thead>\n<tbody>\n`);
  let n = 0;
  for await (const row of rows) {
    await write(out, `<tr>${columns.map((c) => `<td>${escape(formatCell(row[c.key], c, n))}</td>`).join("")}</tr>\n`);
    n += 1;
  }
  await write(out, "</tbody>\n</table>\n");
};
