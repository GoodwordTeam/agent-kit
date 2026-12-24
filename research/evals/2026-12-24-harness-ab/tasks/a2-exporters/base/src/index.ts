import type { Writable } from "node:stream";
import { exporters } from "./exporters/index.ts";
import type { Table } from "./types.ts";

export { ExportError } from "./types.ts";
export type { Column, ColumnType, Row, Rows, Table } from "./types.ts";

export const formats = (): string[] => Object.keys(exporters).sort();

export async function exportTable(table: Table, options: { format: string; out: Writable }): Promise<void> {
  const exporter = Object.hasOwn(exporters, options.format) ? exporters[options.format] : undefined;
  if (!exporter) throw new RangeError(`unknown format "${options.format}"; use one of ${formats().join(", ")}`);
  await exporter(table, options.out);
}
