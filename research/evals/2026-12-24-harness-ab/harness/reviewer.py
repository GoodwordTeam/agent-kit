#!/usr/bin/env python3
"""One independent reviewer over a finished fix with known bugs: how often does it find them, and at what cost?

usage: reviewer.py --run <finished run id> --prompt plain|differential|role --model M --label L --rep N
The reviewer gets a fresh copy of the finished checkout and the original task text, never the author's account.
"""
import argparse, json, os, pathlib, shutil, subprocess, sys, time
B = pathlib.Path(os.environ.get("BENCH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
PASS_ENV = ["ANTHROPIC_BASE_URL", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "no_proxy", "https_proxy", "http_proxy", "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE"]
TOOLS = ["Bash", "Read", "Glob", "Grep"]
DENY = ["Edit", "Write", "NotebookEdit", "WebSearch", "WebFetch", "Agent", "Task", "Workflow", "Skill", "SendMessage", "Monitor", "AskUserQuestion",
        "CronCreate", "CronDelete", "CronList", "RemoteTrigger", "PushNotification", "ScheduleWakeup", "SavePlugin", "EnterWorktree", "ExitWorktree"]
TAIL = """

The change was made for this task:

<task>
{task}
</task>

The change is `git diff main...HEAD` in this directory; `main` is the original code. Leave the repository unmodified and put scratch
files in $TMPDIR. The tools the project needs are installed. Finish with a list of the defects, most serious first, each
with an input that shows it, what happens and what should happen. If there are none, say so."""
PLAIN = "Review the change on this branch for bugs. Report only defects you reproduced by running code."
DIFF = PLAIN + """ Check the original code out beside it and run both versions on the same inputs, including inputs near the
change that the task does not mention: anything the original got right and the change gets wrong is a defect."""
def main():
    p = argparse.ArgumentParser(); p.add_argument("--run", required=True); p.add_argument("--prompt", required=True, choices=["plain", "differential", "role"])
    p.add_argument("--model", required=True); p.add_argument("--label", required=True); p.add_argument("--rep", type=int, default=1); p.add_argument("--budget", type=float, default=5)
    a = p.parse_args(); task = a.run.split("__")[0]; out = B / "reviews" / f"{a.run}__{a.prompt}__{a.label}__r{a.rep}"
    if (out / "result.json").exists(): return print("exists")
    shutil.rmtree(out, ignore_errors=True); (out / "home/.claude").mkdir(parents=True); (out / "tmp").mkdir()
    shutil.copytree(B / "runs" / a.run / "repo", out / "repo", symlinks=True)
    role = (B / "ak-plugin/roles/code-review/correctness/ROLE.md").read_text()
    head = {"plain": PLAIN, "differential": DIFF, "role": "You fill the review seat described below for the change on this branch. Nobody else reviews it.\n\n<role>\n" + role + "\n</role>"}[a.prompt]
    prompt = head + TAIL.format(task=(B / "tasks" / task / "prompt.md").read_text().strip()); (out / "prompt.txt").write_text(prompt)
    env = {k: os.environ[k] for k in PASS_ENV if k in os.environ} | {"PATH": f"{B}/venv/bin:/opt/node22/bin:/usr/local/bin:/usr/bin:/bin", "HOME": str(out / "home"),
        "CLAUDE_CONFIG_DIR": str(out / "home/.claude"), "TMPDIR": str(out / "tmp"), "LANG": "C.UTF-8", "TERM": "dumb", "SHELL": "/bin/bash", "USER": "dev",
        "PYTHONDONTWRITEBYTECODE": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "DISABLE_AUTOUPDATER": "1"}
    t0 = time.time()
    r = subprocess.run(["unshare", "--pid", "--fork", "--mount-proc", "--kill-child", "claude", "-p", prompt, "--model", a.model, "--output-format", "json", "--permission-mode", "acceptEdits", "--allowedTools", ",".join(TOOLS),
        "--disallowedTools", ",".join(DENY), "--max-budget-usd", str(a.budget), "--setting-sources", "user", "--strict-mcp-config", "--add-dir", str(out / "tmp")],
        cwd=out / "repo", env=env, stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=5400)
    try: d = json.loads(r.stdout); d = d[-1] if isinstance(d, list) else d
    except ValueError: sys.exit(f"no result: {r.stdout[-300:]} {r.stderr[-300:]}")
    (out / "result.json").write_text(json.dumps(dict(id=out.name, wall_s=round(time.time() - t0), cost=d.get("total_cost_usd"), subtype=d.get("subtype"), report=d.get("result")), indent=1))
    print(out.name, round(time.time() - t0), "s $%.2f" % (d.get("total_cost_usd") or 0), d.get("subtype"), flush=True)
main()
