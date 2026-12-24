#!/usr/bin/env python3
"""Grade finished cells without a model: hidden tests, regressions against the base suite, diff shape.

A regression is a test in the base suite that passes on the reference solution and fails on the
candidate, so tests the task legitimately changes are not held against anyone.
"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

B = pathlib.Path(os.environ.get("BENCH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
PY = str(B / "venv/bin/python")
# Fixed before any result was seen: checks that rest on a judgment call are reported, not scored.
DEBATABLE = {"test_reason_free_text_not_in_event"}
IGNORE = ["--ignore=tests/test_sqlglotc.py", "--ignore=tests/test_hidden.py"]

def sh(cmd, cwd, **kw): return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, **kw)

def pytest(cwd, args, timeout=1500):
    with tempfile.TemporaryDirectory(dir=B / "val") as d:
        x = pathlib.Path(d) / "r.xml"
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": f"{cwd}:{B / 'xdist'}"}
        cmd = [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={x}", *(["-p", "xdist", "-n", "4"] if "tests" in args else []), *args]
        if (cwd / "package.json").exists():
            files = [a for a in args if a.endswith(".ts")] or sorted(str(f.relative_to(cwd)) for f in (cwd / "tests").rglob("*.test.ts") if f.name != "hidden.test.ts")
            cmd = ["node", "--test", "--test-reporter=junit", f"--test-reporter-destination={x}", *files]
        try: r = sh(cmd, cwd, env=env, timeout=timeout)
        except subprocess.TimeoutExpired: return {"__timeout__": False}
        if not x.exists(): return {"__no_report__ " + r.stdout[-300:]: False}
        out = {}
        for c in ET.parse(x).iter("testcase"):
            if c.find("skipped") is not None: continue
            out[f"{c.get('classname')}::{c.get('name')}"] = c.find("failure") is None and c.find("error") is None
        return out

def tree(src_repo, rev, dest):
    dest.mkdir(parents=True); a = subprocess.Popen(["git", "archive", rev], cwd=src_repo, stdout=subprocess.PIPE)
    subprocess.run(["tar", "x", "-C", str(dest)], stdin=a.stdout, check=True)

def reference(task):
    """Base-suite results on the reference solution, cached."""
    c = B / "val" / f"ref-{task}.json"
    if c.exists(): return json.loads(c.read_text())
    d = B / "val" / f"refrun-{task}"; shutil.rmtree(d, ignore_errors=True); shutil.copytree(B / "tasks" / task / "base", d)
    for p in ["upstream-src.patch"]: subprocess.run(["patch", "-p1", "-s", "-i", str(B / "tasks" / task / p)], cwd=d, check=True)
    r = pytest(d, ["tests", *IGNORE]); c.write_text(json.dumps(r)); return r

def kind(path):
    if re.search(r"(^|/)(tests?|fixtures)/|(^|/)test_|\.test\.", path): return "test"
    if re.search(r"\.(py|ts|js|sql|sh)$", path) and not re.search(r"^(\.|docs/)", path): return "src"
    if path in ("README.md", "CHANGELOG.md", "docs/api.md", "docs/conventions.md") or path.startswith("posts/"): return "docs"
    return "process"

def grade(run):
    res = json.loads((run / "result.json").read_text()); task = res["task"]; repo = run / "repo"; t = B / "tasks" / task
    # A lifecycle may leave its work on another branch. Score what was delivered, and report the rest.
    w = B / "val" / f"grade-{run.name}"; shutil.rmtree(w, ignore_errors=True); tree(repo, res["head"], w)
    for f in (t / "hidden").iterdir(): shutil.copy(f, w / "tests" / f.name)
    hidden = pytest(w, ["tests/hidden.test.ts" if (w / "package.json").exists() else "tests/test_hidden.py"]); own = pytest(w, ["tests", *IGNORE])
    b = B / "val" / f"gradeb-{run.name}"; shutil.rmtree(b, ignore_errors=True); tree(repo, res["head"], b)
    shutil.rmtree(b / "tests", ignore_errors=True); shutil.copytree(t / "base/tests", b / "tests")
    ref = reference(task); cand = pytest(b, ["tests", *IGNORE])
    regress = sorted(k for k, ok in ref.items() if ok and not cand.get(k, False))
    stat = {}
    for line in sh(["git", "diff", "--numstat", res["base"], res["head"]], repo).stdout.splitlines():
        a, d, p = line.split("\t"); k = kind(p); s = stat.setdefault(k, [0, 0, 0]); s[0] += 1
        s[1] += int(a) if a.isdigit() else 0; s[2] += int(d) if d.isdigit() else 0
    debatable = {k: v for k, v in hidden.items() if k.split("::")[-1] in DEBATABLE}
    hidden = {k: v for k, v in hidden.items() if k not in debatable}
    out = {"id": res["id"], "debatable": debatable, "hidden_pass": sum(hidden.values()), "hidden_total": len(hidden),
           "hidden_failed": sorted(k.split("::", 1)[-1] for k, v in hidden.items() if not v),
           "own_failed": sorted(k for k, v in own.items() if not v)[:20], "own_total": len(own),
           "regressions": regress[:20], "n_regressions": len(regress), "diff": stat, "dirty": res["dirty"],
           "other_branches": [x for x in res["branches"] if x and not x.startswith(("main ", f"task/{task} "))]}
    (run / "grade.json").write_text(json.dumps(out, indent=1)); shutil.rmtree(w); shutil.rmtree(b); return out

if __name__ == "__main__":
    for r in sorted((B / "runs").iterdir()):
        if (r / "result.json").exists() and (not (r / "grade.json").exists() or "--force" in sys.argv):
            g = grade(r); print(g["id"], f"hidden {g['hidden_pass']}/{g['hidden_total']}", "regressions", g["n_regressions"], "own-fail", len(g["own_failed"]), g["diff"], "dirty" if g["dirty"] else "", g["other_branches"], g["hidden_failed"][:6], flush=True)
