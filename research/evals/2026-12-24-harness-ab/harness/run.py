#!/usr/bin/env python3
"""Run one (task, arm, model, rep) cell in an isolated home and checkout; save trace, diff and usage.

Every arm gets the same task text, tools, permissions, environment and closing instruction. Only the
arm's own setup (plugin, prefix, effort) differs.
"""
import argparse, json, os, pathlib, shutil, subprocess, sys, time

B = pathlib.Path(os.environ.get("BENCH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
CLOSING = """
Nobody is available to answer questions, so make reasonable decisions and finish the job. The Python
and Node tools the repository needs are already installed; do not install packages or look for other
versions of this project. When you are done, the finished work must be committed on the branch that
is checked out now ({branch}) in this directory."""
FULL = """Take the task below through the complete agent-kit lifecycle, unattended: super-align, super-bound,
super-scout, super-build, super-verify, super-review (full, then delta if you fix findings, then
readiness) and super-ship as a dry run. The unattended policy is active in this environment and its
supervisor declaration is configured, so `ak-gate.mjs unattended check` is the start for the phases
that normally need a typed command. Do not stop between phases.

Task:

"""
CORE = """Use the agent-kit skills super-build, then super-verify, then super-review full for the task below.

Task:

"""
ARMS = {
    "vanilla": {},
    "vanilla-xhigh": {"effort": "xhigh"},
    "ak-installed": {"plugin": "ak-plugin"},
    "ak-full": {"plugin": "ak-plugin", "prefix": FULL, "unattended": True},
    "ak-slim": {"plugin": "ak-slim-plugin", "prefix": "/ak-slim:deliver "},
    "ak-lean": {"plugin": "ak-lean-plugin", "prefix": "/ak-lean:deliver "},
}
TOOLS = ["Bash", "Read", "Edit", "Write", "NotebookEdit", "Skill", "Task", "Agent", "Workflow", "ToolSearch",
         "TaskStop", "TaskOutput", "SendMessage", "ListAgents", "Monitor", "EnterWorktree", "ExitWorktree",
         "TodoWrite", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "Glob", "Grep", "ReportFindings"]
DENY = ["WebSearch", "WebFetch", "CronCreate", "CronDelete", "CronList", "RemoteTrigger", "PushNotification",
        "ScheduleWakeup", "SavePlugin", "AskUserQuestion"]
PASS_ENV = ["ANTHROPIC_BASE_URL", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "no_proxy", "https_proxy", "http_proxy",
            "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE"]

def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, **kw)

def null_ok():
    """Cells run as root in one container, and one of them once deleted the null device."""
    import stat
    try: return stat.S_ISCHR(os.stat("/dev/null").st_mode)
    except FileNotFoundError: return False

def main():
    if not null_ok(): sys.exit("/dev/null is not a device; repair it before running cells")
    p = argparse.ArgumentParser()
    p.add_argument("--task", required=True); p.add_argument("--arm", required=True, choices=ARMS)
    p.add_argument("--model", required=True); p.add_argument("--label", required=True, help="neutral subject label")
    p.add_argument("--rep", type=int, default=1); p.add_argument("--budget", type=float, default=40)
    p.add_argument("--timeout", type=int, default=10800); p.add_argument("--claude", default="claude")
    a = p.parse_args(); arm = ARMS[a.arm]
    skip = B / "runs" / "skip.txt"  # cells dropped after the queue started, one id per line
    if skip.exists() and f"{a.task}__{a.arm}__{a.label}__r{a.rep}" in skip.read_text().split(): return print("skipped by skip.txt")
    rid = f"{a.task}__{a.arm}__{a.label}__r{a.rep}"; run = B / "runs" / rid
    if (run / "result.json").exists(): print("exists", rid); return
    shutil.rmtree(run, ignore_errors=True)
    repo, home, tmp = run / "repo", run / "home", run / "tmp"
    shutil.copytree(B / "tasks" / a.task / "base", repo); (home / ".claude").mkdir(parents=True); tmp.mkdir()
    genv = {**os.environ, "GIT_CONFIG_GLOBAL": str(home / ".gitconfig"), "GIT_CONFIG_COUNT": "0"}
    (home / ".gitconfig").write_text("[user]\n\tname = Dev\n\temail = dev@example.com\n[init]\n\tdefaultBranch = main\n")
    branch = f"task/{a.task}"
    for c in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A", "-f"], ["git", "commit", "-qm", "Initial import"],
              ["git", "init", "-q", "--bare", str(run / "origin.git")], ["git", "remote", "add", "origin", str(run / "origin.git")],
              ["git", "push", "-q", "-u", "origin", "main"], ["git", "remote", "set-head", "origin", "main"],
              ["git", "checkout", "-q", "-b", branch]):
        r = sh(c, repo, env=genv)
        if r.returncode: sys.exit(f"{c}: {r.stderr}")
    base = sh(["git", "rev-parse", "HEAD"], repo, env=genv).stdout.strip()
    prompt = arm.get("prefix", "") + (B / "tasks" / a.task / "prompt.md").read_text() + CLOSING.format(branch=branch)
    (run / "prompt.txt").write_text(prompt)
    path = [str(B / "venv/bin")]
    if arm.get("plugin"): path.append(str(B / arm["plugin"] / "bin"))
    path += ["/opt/node22/bin", "/root/.bun/bin", "/usr/local/bin", "/usr/bin", "/bin"]
    env = {k: os.environ[k] for k in PASS_ENV if k in os.environ}
    env |= {"PATH": ":".join(path), "HOME": str(home), "CLAUDE_CONFIG_DIR": str(home / ".claude"), "TMPDIR": str(tmp),
            "LANG": "C.UTF-8", "TERM": "dumb", "SHELL": "/bin/bash", "USER": "dev", "PYTHONDONTWRITEBYTECODE": "1",
            "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "DISABLE_AUTOUPDATER": "1",
            # Headless runs otherwise kill background subagents after ten minutes of waiting.
            "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS": "7200000"}
    if arm.get("unattended"):
        d = run / "supervisor.json"
        d.write_text(json.dumps({"contract": "agent-kit/supervisor-contract@1", "supervisor": "bench", "obligations": {
            "launch-and-watch": "The bench runner starts each run and waits for it to end.",
            "validation-gate": "The bench runs its test suite at the head after the run.",
            "independent-review": "A separate grader session reviews the head after the run.",
            "seat-separation": "The lifecycle dispatches implementer, verifier and reviewer as separate subagents.",
            "head-bound-evidence": "Every stored result names the head it ran against.",
            "disclosure": "The dry-run body opens with the disclosure sentence."}}))
        env |= {"AK_LIFECYCLE_POLICY": "unattended", "AK_LIFECYCLE_SUPERVISOR": "bench", "AK_LIFECYCLE_SUPERVISOR_DECLARATION": str(d)}
    # Own process namespace: a session once killed other cells' runners by name, and leftover test workers used up memory.
    cmd = ["unshare", "--pid", "--fork", "--mount-proc", "--kill-child", a.claude, "-p", prompt, "--model", a.model, "--output-format", "stream-json", "--verbose",
           "--permission-mode", "acceptEdits", "--allowedTools", ",".join(TOOLS), "--disallowedTools", ",".join(DENY),
           "--max-budget-usd", str(a.budget), "--setting-sources", "user,project", "--strict-mcp-config", "--add-dir", str(tmp)]
    if arm.get("effort"): cmd += ["--effort", arm["effort"]]
    if arm.get("plugin"): cmd += ["--plugin-dir", str(B / arm["plugin"])]
    t0 = time.time(); status = "ok"
    with open(run / "trace.jsonl", "w") as out, open(run / "stderr.txt", "w") as err:
        pr = subprocess.Popen(cmd, cwd=repo, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True)
        try: pr.wait(a.timeout)
        except subprocess.TimeoutExpired:
            os.killpg(pr.pid, 15); status = "timeout"
            try: pr.wait(20)
            except subprocess.TimeoutExpired: os.killpg(pr.pid, 9)
    wall = time.time() - t0
    results = []
    for line in open(run / "trace.jsonl"):
        try: d = json.loads(line)
        except ValueError: continue
        if d.get("type") == "result": results.append(d)
    head = sh(["git", "rev-parse", "HEAD"], repo, env=genv).stdout.strip()
    dirty = sh(["git", "status", "--porcelain"], repo, env=genv).stdout
    branches = sh(["git", "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads"], repo, env=genv).stdout.split("\n")
    (run / "diff.patch").write_text(sh(["git", "diff", base, head], repo, env=genv).stdout)
    (run / "log.txt").write_text(sh(["git", "log", "--stat", f"{base}..{head}"], repo, env=genv).stdout)
    json.dump({"id": rid, "task": a.task, "arm": a.arm, "subject": a.label, "rep": a.rep, "status": status, "null_device_ok": null_ok(), "exit": pr.returncode,
               "wall_s": round(wall), "base": base, "head": head, "committed": head != base, "dirty": dirty, "branches": branches,
               "results": results}, open(run / "result.json", "w"), indent=1)
    last = results[-1] if results else {}
    print(rid, status, f"{wall:.0f}s", "cost", last.get("total_cost_usd"), "turns", last.get("num_turns"), "committed", head != base, "dirty", bool(dirty))
main()
