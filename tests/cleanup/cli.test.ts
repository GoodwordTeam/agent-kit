import { afterEach, describe, expect, test } from "bun:test";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, symlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import { CLEANUP_APPLY_REFUSED, runCleanup, type CleanupOptions } from "../../src/cleanup/cli.ts";
import { parseJson } from "../helpers/json.ts";
import { processScratch } from "../helpers/process-tmp.ts";

const OWNED = {
  tool: "ak-review",
  class: "ak-temp",
  run_id: "run-1",
  created_at: "2020-01-01T00:00:00.000Z",
};

const FUTURE = Date.now() + 48 * 60 * 60 * 1000;

const liveChildren: Array<ReturnType<typeof Bun.spawn>> = [];
afterEach(() => {
  for (const child of liveChildren.splice(0)) child.kill();
});

interface SpawnedGit {
  status: number;
  stdout: string;
  stderr: string;
}

function git(cwd: string, args: readonly string[]): SpawnedGit {
  const spawned = spawnSync("git", ["-C", cwd, ...args], {
    encoding: "utf8",
    env: {
      ...process.env,
      GIT_CONFIG_GLOBAL: "/dev/null",
      GIT_CONFIG_NOSYSTEM: "1",
    },
  });
  return { status: spawned.status ?? 1, stdout: spawned.stdout ?? "", stderr: spawned.stderr ?? "" };
}

function gitOk(cwd: string, args: readonly string[]): string {
  const spawned = git(cwd, args);
  if (spawned.status !== 0) throw new Error(`${args.join(" ")}\n${spawned.stderr}`);
  return spawned.stdout;
}

function initRepo(dir: string): string {
  mkdirSync(dir, { recursive: true });
  const init = spawnSync("git", ["init", "-q", dir], { encoding: "utf8" });
  if (init.status !== 0) throw new Error(init.stderr);
  gitOk(dir, ["config", "user.name", "t"]);
  gitOk(dir, ["config", "user.email", "t@t"]);
  gitOk(dir, ["commit", "--allow-empty", "-qm", "init"]);
  gitOk(dir, ["checkout", "-B", "main"]);
  const sha = gitOk(dir, ["rev-parse", "HEAD"]).trim();
  gitOk(dir, ["update-ref", "refs/remotes/origin/main", sha]);
  gitOk(dir, ["symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main"]);
  return sha;
}

function writeOwned(dir: string, extra: Record<string, string> = {}): void {
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, ".ak-owned"), JSON.stringify({ ...OWNED, ...extra }));
}

function capture() {
  const out: string[] = [];
  const err: string[] = [];
  return {
    out,
    err,
    io: { out: (line: string) => out.push(line), err: (line: string) => err.push(line) },
    text: () => out.join("\n"),
  };
}

function run(argv: readonly string[], partial: Partial<CleanupOptions> & Pick<CleanupOptions, "cwd">) {
  const cap = capture();
  const code = runCleanup(argv, {
    io: cap.io,
    nowMs: FUTURE,
    liveCwds: () => [],
    ghPr: () => "none",
    stdinTty: false,
    stdoutTty: false,
    ...partial,
  });
  return { code, out: cap.out, err: cap.err, text: cap.text() };
}

function fixture() {
  const root = processScratch("ak-cleanup-");
  const repo = join(root, "repo");
  const tmp = join(root, "tmp");
  const trees = join(root, "trees");
  mkdirSync(tmp);
  mkdirSync(trees);
  const sha = initRepo(repo);
  return { root, repo, tmp, trees, sha };
}

function addWorktree(repo: string, path: string, branch: string, startPoint: string, owned: boolean): void {
  gitOk(repo, ["branch", branch, startPoint]);
  gitOk(repo, ["worktree", "add", path, branch]);
  if (owned) writeOwned(path, { class: "git-worktree" });
}

describe("ak cleanup dry-run", () => {
  test("prints class, path, reason and hold reason and writes nothing", () => {
    const fx = fixture();
    const stale = join(fx.tmp, "ak-review-stale");
    writeOwned(stale);
    const young = join(fx.tmp, "ak-cgi-young");
    mkdirSync(young);
    const ownedTree = join(fx.trees, "owned");
    addWorktree(fx.repo, ownedTree, "owned", fx.sha, true);
    const unowned = join(fx.trees, "unowned");
    addWorktree(fx.repo, unowned, "fm-unowned", fx.sha, false);
    const { code, text, err } = run([], { cwd: fx.repo, tmpdir: fx.tmp, nowMs: Date.now() });
    expect({ code, err }).toEqual({ code: 0, err: [] });
    expect(text).toContain("ak cleanup: dry-run (nothing deleted)");
    expect(text).toContain(`remove  ak-temp  ${stale}`);
    expect(text).toContain(`hold  ak-temp  ${young}`);
    expect(text).toContain("hold=too-recent");
    expect(text).toContain(`remove  git-worktree  ${ownedTree}`);
    expect(text).toContain(`hold  git-worktree  ${unowned}`);
    expect(text).toContain("hold=unowned");
    expect(text).toContain(`hold  git-worktree  ${fx.repo}`);
    expect(text).toContain("hold=main-tree");
    expect(text).toContain("skip  orca  -  not implemented in this slice (fail closed)");
    expect(text).toContain("skip  herdr");
    expect(text).toContain("skip  tmux");
    expect(text).toContain("skip  chrome");
    expect(existsSync(stale)).toBe(true);
    expect(existsSync(ownedTree)).toBe(true);
  });
});

describe("ak cleanup never deletes live or unmerged work", () => {
  test("a live process cwd is held", () => {
    const fx = fixture();
    const live = join(fx.tmp, "ak-review-live");
    writeOwned(live);
    const child = Bun.spawn(["sleep", "30"], { cwd: live, stdout: "ignore", stderr: "ignore" });
    liveChildren.push(child);
    const { code, text } = run([], {
      cwd: fx.repo,
      tmpdir: fx.tmp,
      liveCwds: () => [live],
    });
    expect(code).toBe(0);
    expect(text).toContain(`hold  ak-temp  ${live}`);
    expect(text).toContain("hold=live");
    expect(existsSync(live)).toBe(true);
  });

  test("a recent heartbeat is held", () => {
    const fx = fixture();
    const dir = join(fx.tmp, "ak-index-beat");
    writeOwned(dir, { heartbeat_at: new Date(FUTURE - 1000).toISOString() });
    const { text } = run([], { cwd: fx.repo, tmpdir: fx.tmp });
    expect(text).toContain(`hold  ak-temp  ${dir}`);
    expect(text).toContain("hold=live");
  });

  test("unmerged commits are held", () => {
    const fx = fixture();
    const wt = join(fx.trees, "unmerged");
    addWorktree(fx.repo, wt, "unmerged", fx.sha, true);
    gitOk(wt, ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "--allow-empty", "-qm", "ahead"]);
    const { text } = run([], { cwd: fx.repo, tmpdir: fx.tmp });
    expect(text).toContain(`hold  git-worktree  ${wt}`);
    expect(text).toContain("hold=unmerged");
  });

  test("a dirty tree is held", () => {
    const fx = fixture();
    const wt = join(fx.trees, "dirty");
    addWorktree(fx.repo, wt, "dirty", fx.sha, true);
    writeFileSync(join(wt, "dirt.txt"), "no\n");
    const { text } = run([], { cwd: fx.repo, tmpdir: fx.tmp });
    expect(text).toContain(`hold  git-worktree  ${wt}`);
    expect(text).toContain("hold=dirty");
  });

  test("a stash is held", () => {
    const fx = fixture();
    const wt = join(fx.trees, "stash");
    addWorktree(fx.repo, wt, "stash", fx.sha, true);
    writeFileSync(join(wt, "stashed.txt"), "s\n");
    gitOk(wt, ["add", "stashed.txt"]);
    gitOk(wt, ["stash", "push", "-m", "wip"]);
    const { text } = run([], { cwd: fx.repo, tmpdir: fx.tmp });
    expect(text).toContain(`hold  git-worktree  ${wt}`);
    expect(text).toContain("hold=stash");
  });

  test("an open pull request is held", () => {
    const fx = fixture();
    const wt = join(fx.trees, "pr");
    addWorktree(fx.repo, wt, "pr-branch", fx.sha, true);
    const { text } = run([], {
      cwd: fx.repo,
      tmpdir: fx.tmp,
      ghPr: (head) => (head === "pr-branch" ? "open" : "none"),
    });
    expect(text).toContain(`hold  git-worktree  ${wt}`);
    expect(text).toContain("hold=open-pr");
  });

  test("gh failure is held", () => {
    const fx = fixture();
    const wt = join(fx.trees, "ghfail");
    addWorktree(fx.repo, wt, "gh-fail", fx.sha, true);
    const { text } = run([], { cwd: fx.repo, tmpdir: fx.tmp, ghPr: () => "failed" });
    expect(text).toContain(`hold  git-worktree  ${wt}`);
    expect(text).toContain("hold=gh-failure");
  });
});

describe("ak cleanup --apply", () => {
  test("non-tty --apply is refused and deletes nothing", () => {
    const fx = fixture();
    const stale = join(fx.tmp, "ak-review-stale");
    writeOwned(stale);
    const receipt = join(fx.root, "receipt.jsonl");
    const { code, err } = run(["--apply", "--receipt", receipt], {
      cwd: fx.repo,
      tmpdir: fx.tmp,
      stdinTty: false,
      stdoutTty: false,
    });
    expect(code).toBe(1);
    expect(err.join("\n")).toContain(CLEANUP_APPLY_REFUSED);
    expect(existsSync(stale)).toBe(true);
    expect(existsSync(receipt)).toBe(false);
  });

  test("tty apply writes a receipt, deletes the removable row, and a second run reports absent", () => {
    const fx = fixture();
    const stale = join(fx.tmp, "ak-council-gone");
    writeOwned(stale);
    const keep = join(fx.tmp, "ak-review-live");
    writeOwned(keep);
    const work = join(fx.repo, ".work", "old");
    mkdirSync(work, { recursive: true });
    writeFileSync(join(work, "x"), "x\n");
    const orca = join(fx.tmp, "orca-cache");
    mkdirSync(orca);
    const receipt = join(fx.root, "receipt.jsonl");
    const first = run(["--apply", "--receipt", receipt], {
      cwd: fx.repo,
      tmpdir: fx.tmp,
      stdinTty: true,
      stdoutTty: true,
      liveCwds: () => [keep],
    });
    expect(first.code).toBe(0);
    expect(existsSync(stale)).toBe(false);
    expect(existsSync(keep)).toBe(true);
    expect(existsSync(work)).toBe(false);
    expect(existsSync(orca)).toBe(true);
    const lines = readFileSync(receipt, "utf8").trim().split("\n");
    expect(lines.length).toBeGreaterThanOrEqual(1);
    expect(parseJson(lines[0] ?? "{}")).toMatchObject({
      class: "ak-temp",
      path: stale,
      dry_run: false,
      command: `rm -rf -- ${stale}`,
    });
    const second = run(["--apply", "--receipt", receipt], {
      cwd: fx.repo,
      tmpdir: fx.tmp,
      stdinTty: true,
      stdoutTty: true,
      liveCwds: () => [keep],
    });
    expect(second.code).toBe(0);
    expect(second.text).toContain(`absent  ak-temp  ${stale}`);
  });

  test("a symlink out of the parent is refused and the target stays", () => {
    const fx = fixture();
    const outside = join(fx.root, "secret");
    mkdirSync(outside);
    writeFileSync(join(outside, "keep.txt"), "keep\n");
    const link = join(fx.tmp, "ak-review-escape");
    symlinkSync(outside, link);
    const receipt = join(fx.root, "receipt.jsonl");
    const { code, text } = run(["--apply", "--receipt", receipt], {
      cwd: fx.repo,
      tmpdir: fx.tmp,
      stdinTty: true,
      stdoutTty: true,
    });
    expect(code).toBe(0);
    expect(text).toContain(`hold  ak-temp  ${link}`);
    expect(text).toContain("hold=path-escape");
    expect(existsSync(join(outside, "keep.txt"))).toBe(true);
    expect(readFileSync(join(outside, "keep.txt"), "utf8")).toBe("keep\n");
    expect(existsSync(receipt) ? readFileSync(receipt, "utf8").trim() : "").toBe("");
  });
});
