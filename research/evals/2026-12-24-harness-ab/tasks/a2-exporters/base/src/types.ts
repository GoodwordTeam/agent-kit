import type { Writable } from "node:stream";

export type ColumnType = "text" | "integer" | "money" | "date" | "boolean";

export interface Column {
  key: string;
  label?: string;
  type: ColumnType;
}

export type Row = Record<string, unknown>;
export type Rows = Iterable<Row> | AsyncIterable<Row>;

export interface Table {
  columns: Column[];
  rows: Rows;
}

export type Exporter = (table: Table, out: Writable) => Promise<void>;

export class ExportError extends Error {
  readonly column: string;
  readonly row: number;

  constructor(message: string, column: string, row: number) {
    super(`${message} (column "${column}", row ${row})`);
    this.name = "ExportError";
    this.column = column;
    this.row = row;
  }
}
