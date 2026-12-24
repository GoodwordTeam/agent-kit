import { once } from "node:events";
import type { Writable } from "node:stream";

/** Write one chunk and wait if the writer is full. Rejects if the writer fails. */
export async function write(out: Writable, chunk: string): Promise<void> {
  if (out.errored) throw out.errored;
  if (!out.write(chunk)) await once(out, "drain");
}
