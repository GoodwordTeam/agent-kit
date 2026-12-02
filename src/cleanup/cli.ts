/**
 * `ak cleanup`: print a plan of leftovers this package created, and delete
 * them only on `--apply` from a human tty.
 */
import { spawnSync } from "node:child_process";
import {
  appendFileSync,
  existsSync,
  lstatSync,
  readdirSync,
  readFileSync,
  readlinkSync,
  realpathSync,
  rmSync,
  statSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, isAbsolute, join, resolve } from "node:path";

import { isInside } from "../util/fs.ts";
import {
  classifyCleanup,
  parseWorktreePorcelain,
  strictlyInside,
  tempPrefixOf,
  type AkOwnedMarker,
  type CleanupListings,
  type Liveness,
  type PlanItem,
  type TempDirEntry,
  type Trilean,
  type WorkDirEntry,
  type WorktreeFacts,
} from "./classify.ts";

export interface CleanupIo {
  out: (line: string) => void;
  err: (line: string) => void;
}

export type GhPrResult = "none" | "open" | "failed";

export interface CleanupOptions {
  cwd: string;
  io: CleanupIo;
  nowMs?: number;
  tmpdir?: string;
  stdinTty?: boolean;
  stdoutTty?: boolean;
  liveCwds?: () => readonly string[] | "unsure";
  ghPr?: (head: string) => GhPrResult;
}

const USAGE = [
  "ak cleanup — list leftovers this package created; delete only on --apply from a human tty",
  "",
  "  ak cleanup                         dry-run: print the plan, write nothing, exit 0",
  "  ak cleanup --apply --receipt <path>  delete removable rows after a live re-check; human tty only",
  "",
  "Classes: ak temp dirs, gitignored .work/ entries, ak-owned git worktrees.",
  "Orca, herdr, tmux and Chrome are listed as skipped and never deleted.",
  "Dry-run is the default. --apply is refused without a human tty, and under autopilot.",
];

const APPLY_REFUSED = "ak cleanup: --apply needs a human tty on stdin and stdout; nothing deleted";

function usage(io: CleanupIo, message: string): number {
  io.err(`ak cleanup: ${message}`);
  for (const line of USAGE) io.err(line);
  return 2;
}

function gitEnv(): NodeJS.ProcessEnv {
  return {
    ...Object.fromEntries(Object.entries(process.env).filter(([key]) => !key.startsWith("GIT_"))),
    GIT_CONFIG_NOSYSTEM: "1",
    GIT_CONFIG_GLOBAL: "/dev/null",
  };
}

interface SpawnedGit {
  status: number;
  stdout: string;
  stderr: string;
}

function git(cwd: string, args: readonly string[]): SpawnedGit {
  const run = spawnSync("git", ["--literal-pathspecs", "-C", cwd, ...args], {
    encoding: "utf8",
    env: gitEnv(),
  });
  return { status: run.status ?? 1, stdout: run.stdout ?? "", stderr: run.stderr ?? "" };
}

function defaultGhPr(head: string): GhPrResult {
  const run = spawnSync("gh", ["pr", "list", "--head", head, "--state", "open"], { encoding: "utf8" });
  if ((run.status ?? 1) !== 0) return "failed";
  return run.stdout.trim() === "" ? "none" : "open";
}

/** Readable process current directories. Unsure when /proc cannot be trusted. */
export function procLiveCwds(): string[] | "unsure" {
  if (!existsSync("/proc")) return "unsure";
  let pids = 0;
  const cwds: string[] = [];
  let names: string[];
  try {
    names = readdirSync("/proc");
  } catch {
    return "unsure";
  }
  for (const name of names) {
    if (!/^[0-9]+$/.test(name)) continue;
    pids += 1;
    try {
      cwds.push(readlinkSync(join("/proc", name, "cwd")));
    } catch {
      // Permission or a pid that exited.
    }
  }
  if (pids === 0 || cwds.length === 0) return "unsure";
  return cwds;
}

function isNonemptyString(value: unknown): value is string {
  return Object.prototype.toString.call(value) === "[object String]" && value !== "";
}

interface ParsedJsonRow {
  tool?: unknown;
  class?: unknown;
  run_id?: unknown;
  created_at?: unknown;
  heartbeat_at?: unknown;
  path?: unknown;
}

function isParsedJsonRow(value: unknown): value is ParsedJsonRow {
  return Object.prototype.toString.call(value) === "[object Object]" && value !== null;
}

export function parseAkOwnedMarker(text: string): AkOwnedMarker | "invalid" {
  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch {
    return "invalid";
  }
  if (!isParsedJsonRow(value)) return "invalid";
  const row = value;
  if (
    !isNonemptyString(row.tool) ||
    !isNonemptyString(row.class) ||
    !isNonemptyString(row.run_id) ||
    !isNonemptyString(row.created_at)
  ) {
    return "invalid";
  }
  if (row.heartbeat_at !== undefined && !isNonemptyString(row.heartbeat_at)) return "invalid";
  return row.heartbeat_at === undefined
    ? { tool: row.tool, class: row.class, run_id: row.run_id, created_at: row.created_at }
    : {
        tool: row.tool,
        class: row.class,
        run_id: row.run_id,
        created_at: row.created_at,
        heartbeat_at: row.heartbeat_at,
      };
}

function readMarker(dir: string): AkOwnedMarker | null | "invalid" {
  const file = join(dir, ".ak-owned");
  if (!existsSync(file)) return null;
  try {
    return parseAkOwnedMarker(readFileSync(file, "utf8"));
  } catch {
    return "invalid";
  }
}

function parseIsoMs(value: string): number | "invalid" {
  const ms = Date.parse(value);
  return Number.isFinite(ms) ? ms : "invalid";
}

function heartbeatRecent(dir: string, marker: AkOwnedMarker | null | "invalid", nowMs: number): Trilean {
  const file = join(dir, ".ak-heartbeat");
  if (existsSync(file)) {
    try {
      if (nowMs - statSync(file).mtimeMs < STALE_HEARTBEAT_MS) return true;
    } catch {
      return "unsure";
    }
  }
  if (marker === null || marker === "invalid" || marker.heartbeat_at === undefined) return false;
  const at = parseIsoMs(marker.heartbeat_at);
  if (at === "invalid") return "unsure";
  return nowMs - at < STALE_HEARTBEAT_MS;
}

const STALE_HEARTBEAT_MS = 60 * 60 * 1000;

function escapedFrom(path: string, parent: string): boolean {
  try {
    return !strictlyInside(realpathSync(path), realpathSync(parent));
  } catch {
    return true;
  }
}

function cwdInside(path: string, cwds: readonly string[] | "unsure"): Trilean {
  if (cwds === "unsure") return "unsure";
  for (const cwd of cwds) {
    if (cwd === path || isInside(cwd, path)) return true;
  }
  return false;
}

function lexists(path: string): boolean {
  try {
    lstatSync(path);
    return true;
  } catch {
    return false;
  }
}

function liveness(
  path: string,
  marker: AkOwnedMarker | null | "invalid",
  nowMs: number,
  cwds: readonly string[] | "unsure",
): Liveness {
  return { cwdInside: cwdInside(path, cwds), heartbeatRecent: heartbeatRecent(path, marker, nowMs) };
}

function listTemps(parent: string, nowMs: number, cwds: readonly string[] | "unsure"): TempDirEntry[] {
  const entries: TempDirEntry[] = [];
  let names: string[];
  try {
    names = readdirSync(parent);
  } catch {
    return entries;
  }
  for (const name of names) {
    if (tempPrefixOf(name) === null) continue;
    const path = join(parent, name);
    let mtimeMs = 0;
    try {
      mtimeMs = statSync(path).mtimeMs;
    } catch {
      mtimeMs = 0;
    }
    const marker = lexists(path) ? readMarker(path) : null;
    entries.push({
      name,
      path,
      mtimeMs,
      marker,
      live: liveness(path, marker, nowMs, cwds),
      exists: lexists(path),
      escaped: lexists(path) && escapedFrom(path, parent),
    });
  }
  return entries;
}

function listWorkDirs(root: string, nowMs: number, cwds: readonly string[] | "unsure"): WorkDirEntry[] {
  const parent = join(root, ".work");
  const entries: WorkDirEntry[] = [];
  if (!existsSync(parent)) return entries;
  let names: string[];
  try {
    names = readdirSync(parent);
  } catch {
    return entries;
  }
  for (const name of names) {
    const path = join(parent, name);
    let mtimeMs = 0;
    try {
      mtimeMs = statSync(path).mtimeMs;
    } catch {
      mtimeMs = 0;
    }
    entries.push({
      name,
      path,
      mtimeMs,
      live: liveness(path, readMarker(path), nowMs, cwds),
      exists: lexists(path),
      escaped: lexists(path) && escapedFrom(path, parent),
    });
  }
  return entries;
}

function mergedIntoOriginHead(path: string): Trilean {
  const run = git(path, ["merge-base", "--is-ancestor", "HEAD", "origin/HEAD"]);
  if (run.status === 0) return true;
  if (run.status === 1) return false;
  return "unsure";
}

function openPrOf(branch: string | null, ghPr: (head: string) => GhPrResult): boolean | "unsure" | "gh-failure" {
  if (branch === null || branch === "") return "unsure";
  const result = ghPr(branch);
  if (result === "failed") return "gh-failure";
  if (result === "open") return true;
  return false;
}

function isMarkerStatusLine(line: string): boolean {
  const path = line.length >= 3 ? line.slice(3) : line;
  return (
    path === ".ak-owned" || path === ".ak-heartbeat" || path.endsWith("/.ak-owned") || path.endsWith("/.ak-heartbeat")
  );
}

function dirtyOf(path: string): Trilean {
  const run = git(path, ["status", "--porcelain"]);
  if (run.status !== 0) return "unsure";
  for (const line of run.stdout.split("\n")) {
    if (line === "") continue;
    if (isMarkerStatusLine(line)) continue;
    return true;
  }
  return false;
}

function worktreeFacts(
  porcelain: string,
  nowMs: number,
  cwds: readonly string[] | "unsure",
  ghPr: (head: string) => GhPrResult,
): WorktreeFacts[] {
  const trees = parseWorktreePorcelain(porcelain);
  if (trees === "invalid") return [];
  const facts: WorktreeFacts[] = [];
  for (const tree of trees) {
    const owned = lexists(tree.path) ? readMarker(tree.path) : null;
    const stashRun = git(tree.path, ["stash", "list"]);
    facts.push({
      path: tree.path,
      owned,
      dirty: dirtyOf(tree.path),
      stash: stashRun.status !== 0 ? "unsure" : stashRun.stdout.trim() !== "",
      mergedIntoOriginHead: mergedIntoOriginHead(tree.path),
      openPr: tree.main ? false : openPrOf(tree.branch, ghPr),
      live: liveness(tree.path, owned, nowMs, cwds),
      exists: lexists(tree.path),
      escaped: lexists(tree.path) && escapedFrom(tree.path, dirname(tree.path)),
      locked: tree.locked,
      bare: tree.bare,
    });
  }
  return facts;
}

function gather(
  options: CleanupOptions,
  nowMs: number,
  tmp: string,
  cwds: readonly string[] | "unsure",
  ghPr: (head: string) => GhPrResult,
): CleanupListings {
  const listed = git(options.cwd, ["worktree", "list", "--porcelain"]);
  const porcelain = listed.status === 0 ? listed.stdout : "";
  return {
    nowMs,
    temps: listTemps(tmp, nowMs, cwds),
    workDirs: listWorkDirs(options.cwd, nowMs, cwds),
    porcelain,
    worktreeFacts: worktreeFacts(porcelain, nowMs, cwds, ghPr),
  };
}

function formatItem(item: PlanItem): string {
  const hold = item.holdReason === null ? "" : `  hold=${item.holdReason}`;
  return `${item.action}  ${item.class}  ${item.path}  ${item.reason}${hold}`;
}

function printPlan(io: CleanupIo, items: readonly PlanItem[], apply: boolean): void {
  io.out(apply ? "ak cleanup: apply" : "ak cleanup: dry-run (nothing deleted)");
  let removable = 0;
  let held = 0;
  let skipped = 0;
  let gone = 0;
  for (const item of items) {
    io.out(formatItem(item));
    if (item.action === "remove") removable += 1;
    else if (item.action === "hold") held += 1;
    else if (item.action === "skip") skipped += 1;
    else gone += 1;
  }
  io.out(`${removable} removable, ${held} held, ${skipped} skipped, ${gone} absent`);
}

export function removeUnderParent(target: string, parent: string): "removed" | "absent" | "escaped" {
  if (!lexists(target)) return "absent";
  let resolved: string;
  let resolvedParent: string;
  try {
    resolved = realpathSync(target);
    resolvedParent = realpathSync(parent);
  } catch {
    return "escaped";
  }
  if (!strictlyInside(resolved, resolvedParent)) return "escaped";
  rmSync(target, { recursive: true, force: true });
  return "removed";
}

function parentOf(item: PlanItem, tmp: string, cwd: string): string | null {
  if (item.class === "ak-temp") return tmp;
  if (item.class === "work-dir") return join(cwd, ".work");
  if (item.class === "git-worktree") return dirname(item.path);
  return null;
}

function applyItem(
  item: PlanItem,
  cwd: string,
  tmp: string,
): { ok: true; command: string } | { ok: false; reason: string } {
  const parent = parentOf(item, tmp, cwd);
  if (parent === null) return { ok: false, reason: "class is not deleted in this slice" };
  if (item.class === "git-worktree") {
    if (!lexists(item.path)) return { ok: false, reason: "absent" };
    let resolved: string;
    let resolvedParent: string;
    try {
      resolved = realpathSync(item.path);
      resolvedParent = realpathSync(parent);
    } catch {
      return { ok: false, reason: "path-escape" };
    }
    if (!strictlyInside(resolved, resolvedParent)) return { ok: false, reason: "path-escape" };
    const run = git(cwd, ["worktree", "remove", "--", item.path]);
    if (run.status !== 0) return { ok: false, reason: run.stderr.trim() || "git worktree remove failed" };
    return { ok: true, command: `git worktree remove -- ${item.path}` };
  }
  const result = removeUnderParent(item.path, parent);
  if (result === "removed") return { ok: true, command: `rm -rf -- ${item.path}` };
  return { ok: false, reason: result };
}

interface ReceiptLine {
  class: string;
  path: string;
}

function isReceiptLine(value: unknown): value is ReceiptLine {
  if (!isParsedJsonRow(value)) return false;
  return isNonemptyString(value.class) && isNonemptyString(value.path);
}

function reportGoneReceiptPaths(receiptPath: string, io: CleanupIo): void {
  if (!existsSync(receiptPath)) return;
  let text: string;
  try {
    text = readFileSync(receiptPath, "utf8");
  } catch {
    return;
  }
  for (const line of text.split("\n")) {
    if (line === "") continue;
    let value: unknown;
    try {
      value = JSON.parse(line);
    } catch {
      continue;
    }
    if (!isReceiptLine(value)) continue;
    if (!lexists(value.path)) io.out(`absent  ${value.class}  ${value.path}  already gone`);
  }
}

function appendReceipt(path: string, item: PlanItem, command: string, nowMs: number): void {
  const line = JSON.stringify({
    timestamp: new Date(nowMs).toISOString(),
    class: item.class,
    path: item.path,
    command,
    reason: item.reason,
    dry_run: false,
  });
  appendFileSync(path, `${line}\n`);
}

interface TtyState {
  stdin: boolean;
  stdout: boolean;
}

function streamIsTty(flag: boolean | undefined): boolean {
  return flag ?? false;
}

function ttyOf(options: CleanupOptions): TtyState {
  return {
    stdin: options.stdinTty ?? streamIsTty(process.stdin.isTTY),
    stdout: options.stdoutTty ?? streamIsTty(process.stdout.isTTY),
  };
}

interface CleanupArgs {
  apply: boolean;
  receipt: string | null;
  bad: string | null;
}

function parseCleanupArgs(argv: readonly string[]): CleanupArgs {
  let apply = false;
  let receipt: string | null = null;
  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i] ?? "";
    if (token === "--apply") {
      apply = true;
      continue;
    }
    if (token === "--receipt") {
      const value = argv[i + 1];
      if (value === undefined || value.startsWith("--")) return { apply, receipt, bad: "--receipt" };
      receipt = value;
      i += 1;
      continue;
    }
    if (token.startsWith("--receipt=")) {
      const value = token.slice("--receipt=".length);
      if (value === "") return { apply, receipt, bad: "--receipt" };
      receipt = value;
      continue;
    }
    if (token === "--help" || token === "-h") return { apply, receipt, bad: "help" };
    return { apply, receipt, bad: token };
  }
  return { apply, receipt, bad: null };
}

function removableKeys(items: readonly PlanItem[]): Set<string> {
  const keys = new Set<string>();
  for (const item of items) {
    if (item.action === "remove") keys.add(`${item.class}\0${item.path}`);
  }
  return keys;
}

export function runCleanup(argv: readonly string[], options: CleanupOptions): number {
  const args = parseCleanupArgs(argv);
  if (args.bad === "help") {
    for (const line of USAGE) options.io.out(line);
    return 0;
  }
  if (args.bad !== null) return usage(options.io, `unknown argument ${args.bad}`);
  if (args.apply && args.receipt === null) return usage(options.io, "--apply needs --receipt <path>");
  if (!args.apply && args.receipt !== null) return usage(options.io, "--receipt is only valid with --apply");

  const tty = ttyOf(options);
  if (args.apply && (!tty.stdin || !tty.stdout)) {
    options.io.err(APPLY_REFUSED);
    return 1;
  }

  const nowMs = options.nowMs ?? Date.now();
  const tmp = options.tmpdir ?? tmpdir();
  const cwds = options.liveCwds === undefined ? procLiveCwds() : options.liveCwds();
  const ghPr = options.ghPr ?? defaultGhPr;
  const items = classifyCleanup(gather(options, nowMs, tmp, cwds, ghPr));
  printPlan(options.io, items, args.apply);
  if (!args.apply) return 0;

  const receipt = args.receipt ?? "";
  const receiptPath = isAbsolute(receipt) ? receipt : resolve(options.cwd, receipt);
  try {
    appendFileSync(receiptPath, "");
  } catch (cause) {
    options.io.err(
      `ak cleanup: cannot write receipt ${receiptPath}: ${cause instanceof Error ? cause.message : String(cause)}`,
    );
    return 1;
  }
  reportGoneReceiptPaths(receiptPath, options.io);

  let failed = 0;
  for (const item of items) {
    if (item.action !== "remove") continue;
    const fresh = classifyCleanup(
      gather(
        options,
        options.nowMs ?? Date.now(),
        tmp,
        options.liveCwds === undefined ? procLiveCwds() : options.liveCwds(),
        ghPr,
      ),
    );
    if (!removableKeys(fresh).has(`${item.class}\0${item.path}`)) {
      options.io.out(`hold  ${item.class}  ${item.path}  re-check refused delete`);
      continue;
    }
    const result = applyItem(item, options.cwd, tmp);
    if (!result.ok) {
      if (result.reason === "absent") {
        options.io.out(`absent  ${item.class}  ${item.path}  already gone`);
        continue;
      }
      options.io.err(`ak cleanup: held ${item.path}: ${result.reason}`);
      failed += 1;
      continue;
    }
    appendReceipt(receiptPath, item, result.command, options.nowMs ?? Date.now());
    options.io.out(`deleted  ${item.class}  ${item.path}`);
  }
  return failed === 0 ? 0 : 1;
}

export const CLEANUP_USAGE = USAGE;
export const CLEANUP_APPLY_REFUSED = APPLY_REFUSED;
