import type { Exporter } from "../types.ts";
import { csv } from "./csv.ts";
import { html } from "./html.ts";
import { markdown } from "./markdown.ts";

export const exporters: Record<string, Exporter> = { csv, html, markdown };
