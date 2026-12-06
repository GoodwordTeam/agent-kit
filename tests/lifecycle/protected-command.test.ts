import { expect, spyOn, test } from "bun:test";
import * as child from "node:child_process";
import * as fs from "node:fs";
import { chmodSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import { protectedCommand } from "../../src/lifecycle/protected-command.ts";
import { processScratch } from "../helpers/process-tmp.ts";

const realStat = fs.statSync.bind(fs);

function fixture() {
  const base = processScratch("ak-protected-probe-");
  const worker = join(base, "worker");
  const state = join(base, "state");
  const tree = join(base, "tree");
  const runtime = join(base, "runtime");
  mkdirSync(worker);
  mkdirSync(state, { mode: 0o700 });
  mkdirSync(tree);
  writeFileSync(join(tree, "ok.txt"), "ok\n");
  writeFileSync(runtime, "#!/bin/sh\nexit 0\n");
  chmodSync(runtime, 0o755);
  return { worker, state, tree, runtime };
}

test("protectedCommand isolation probe binds and starts the configured runtime, and a bind miss is unavailable", () => {
  const { worker, state, tree, runtime } = fixture();
  const probes: string[][] = [];
  const stat = spyOn(fs, "statSync").mockImplementation((path, opts) => {
    if (String(path) === "/usr/bin/bwrap")
      return { uid: 0, mode: 0o755, isFile: () => true, isDirectory: () => false } as ReturnType<typeof fs.statSync>;
    return realStat(path, opts);
  });
  const spawn = spyOn(child, "spawnSync").mockImplementation((_cmd, args) => {
    const argv = [...(args ?? [])].map(String);
    probes.push(argv);
    return { status: 0, stderr: "", stdout: "", pid: 1, output: [], signal: null };
  });
  try {
    protectedCommand(state, worker, tree, [runtime, "-e", "0"]);
    const probe = probes[0];
    expect(probe).toBeDefined();
    const dash = probe!.lastIndexOf("--");
    expect(probe!.slice(dash - 3, dash)).toEqual(["--ro-bind", runtime, "/runtime"]);
    expect(probe!.slice(dash)).toEqual(["--", "/runtime"]);

    spawn.mockImplementation(() => ({
      status: 1,
      stderr: `bwrap: Can't find source path ${runtime}: Permission denied\n`,
      stdout: "",
      pid: 1,
      output: [],
      signal: null,
    }));
    expect(() => protectedCommand(state, worker, tree, [runtime, "-e", "0"])).toThrow(/protected command unavailable/);

    spawn.mockImplementation(() => ({
      status: 1,
      stderr: "Usage: bun\n",
      stdout: "",
      pid: 1,
      output: [],
      signal: null,
    }));
    expect(() => protectedCommand(state, worker, tree, [runtime, "-e", "0"])).not.toThrow();
  } finally {
    spawn.mockRestore();
    stat.mockRestore();
  }
});
