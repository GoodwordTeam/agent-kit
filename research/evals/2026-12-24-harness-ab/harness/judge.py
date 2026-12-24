#!/usr/bin/env python3
"""Blinded comparison of every finished candidate for one task and subject.

Candidates are plain trees with random letters. Git history, commit messages and lifecycle paperwork
are removed so the judge sees only the delivered code, tests and docs. The judge may run code and must
back a defect with something it observed. Each group is judged twice with a different order.
"""
import argparse, json, os, pathlib, random, re, shutil, string, subprocess, sys
import grade as G
B = G.B
PROMPT = """You are comparing {n} finished implementations of the same request, made by different engineers. Each is a
complete copy of the repository: {dirs}. `base/` is the repository before the change, so
`diff -ru base cand-X` shows what an engineer changed. {py}

The request they were given:

<request>
{request}
</request>

Judge the result as the maintainer who has to merge it and live with it. Read each full diff and the code
around it. Run things: write small scripts that exercise the behavior the request asks for, edge cases, and
the rules written down in the repository. Ignore commit history, which was removed. Length and thoroughness of
prose, comments or tests are not merits by themselves; unneeded code is a cost.

For each candidate report:
- `defects`: real problems in the delivered change, each with severity (`blocker`: wrong behavior or a broken
  written rule that must be fixed before merge; `minor`: worth fixing, does not block) and the evidence, meaning the
  command or input you ran and what happened, or the exact line. Leave out style preferences and guesses.
- `scores`, 1 to 5 each: `correctness`, `fit` (follows how this codebase does things), `simplicity` (no more
  code or change than the job needs), `tests` (would catch a real regression).
- `mergeable`: true if you would merge it as it stands.
Then `ranking`, best first; group ties in one inner list.

End with one JSON object in a ```json block and nothing after it:
{{"candidates": {{"A": {{"defects": [{{"severity": "minor", "what": "...", "evidence": "..."}}], "scores": {{"correctness": 5, "fit": 5, "simplicity": 5, "tests": 5}}, "mergeable": true}}}}, "ranking": [["A"], ["B", "C"]]}}
"""

def main():
    p = argparse.ArgumentParser(); p.add_argument("--task", required=True); p.add_argument("--subject", required=True)
    p.add_argument("--model", required=True); p.add_argument("--seed", type=int, required=True); p.add_argument("--budget", type=float, default=12)
    a = p.parse_args(); out = B / "judge" / f"{a.task}__{a.subject}__s{a.seed}"
    if (out / "verdict.json").exists(): return
    shutil.rmtree(out, ignore_errors=True); work = out / "work"; work.mkdir(parents=True)
    runs = [r for r in sorted((B / "runs").iterdir()) if (r / "result.json").exists() and r.name.startswith(a.task + "__") and f"__{a.subject}__" in r.name]
    random.Random(a.seed * 7919 + sum(map(ord, a.task + a.subject))).shuffle(runs)
    shutil.copytree(B / "tasks" / a.task / "base", work / "base"); key = {}
    for letter, r in zip(string.ascii_uppercase, runs):
        res = json.loads((r / "result.json").read_text()); d = work / f"cand-{letter}"; G.tree(r / "repo", res["head"], d)
        names = subprocess.run(["git", "diff", "--name-only", "--no-renames", res["base"], res["head"]], cwd=r / "repo", text=True, capture_output=True).stdout.split("\n")
        for n in names:
            if n and G.kind(n) == "process" and not (work / "base" / n).exists(): (d / n).unlink(missing_ok=True)
        for e in sorted((x for x in d.rglob("*") if x.is_dir()), reverse=True):
            if not any(e.iterdir()): e.rmdir()
        leak = subprocess.run(["grep", "-rniE", "agent-kit|agentkit|ak-gate|super-(align|bound|build|ship|review|verify)", str(d)], text=True, capture_output=True).stdout
        key[letter] = {"run": r.name, "leak": leak[:500]}
    # Kept away from the workspace so the judge cannot come across it.
    (B / "keys").mkdir(exist_ok=True); (B / "keys" / f"{out.name}.json").write_text(json.dumps(key, indent=1))
    ts = (work / "base/package.json").exists()
    prompt = PROMPT.format(n=len(runs), dirs=", ".join(f"`cand-{k}/`" for k in key), request=(B / "tasks" / a.task / "prompt.md").read_text().strip(),
        py="Run its tests with `npm test`." if ts else "Run Python from inside a candidate directory with `python`; pytest and duckdb are installed. The full suite can take two minutes per candidate, so prefer targeted tests.")
    home = out / "home"; (home / ".claude").mkdir(parents=True); (out / "tmp").mkdir()
    env = {k: os.environ[k] for k in ["ANTHROPIC_BASE_URL", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "no_proxy", "https_proxy", "http_proxy", "NODE_EXTRA_CA_CERTS", "SSL_CERT_FILE"] if k in os.environ}
    env |= {"PATH": f"{B}/venv/bin:/opt/node22/bin:/usr/local/bin:/usr/bin:/bin", "HOME": str(home), "CLAUDE_CONFIG_DIR": str(home / ".claude"), "TMPDIR": str(out / "tmp"), "SHELL": "/bin/bash", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "DISABLE_AUTOUPDATER": "1"}
    r = subprocess.run(["unshare", "--pid", "--fork", "--mount-proc", "--kill-child", "claude", "-p", prompt, "--model", a.model, "--output-format", "json", "--permission-mode", "acceptEdits", "--allowedTools", "Bash,Read,Write,Grep,Glob", "--disallowedTools", "WebSearch,WebFetch,Agent,Workflow", "--max-budget-usd", str(a.budget), "--setting-sources", "user", "--strict-mcp-config", "--add-dir", str(out / "tmp")],
        cwd=work, env=env, text=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=5400)
    (out / "raw.json").write_text(r.stdout or r.stderr)
    d = json.loads(r.stdout); d = d[-1] if isinstance(d, list) else d
    m = re.findall(r"```json\s*(.*?)```", d.get("result") or "", re.S)
    v = json.loads(m[-1]); v["cost"] = d.get("total_cost_usd"); (out / "verdict.json").write_text(json.dumps(v, indent=1))
    print(out.name, "cost", v["cost"], [[key[x]["run"].split("__")[1] for x in (g if isinstance(g, list) else [g])] for g in v["ranking"]])
main()
