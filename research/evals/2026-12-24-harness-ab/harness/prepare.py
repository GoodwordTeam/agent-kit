#!/usr/bin/env python3
"""Copy the tasks into a bench root and rebuild the third-party ones from their pinned commits.

usage: prepare.py <bench-root> <path-to-sqlglot-clone>
Each upstream task starts at the parent of the commit that fixed it. The fix is kept beside the task,
outside what a run can see, as the reference the grader measures regressions against.
"""
import pathlib, shutil, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent.parent
UPSTREAM = {"s1-date-interval": "71afc41366bbd5796b0bc0efe32f8bbfaf73604f", "m1-outer-join-null": "dcbcd067c8ff0e67add94e9e594ea2d63a043ba0",
            "m2-source-schema": "521337833fa3a18961f28d086bfe3f4eeb0cc73e"}
def main():
    root, clone = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).resolve()
    for d in ("runs", "val", "judge"): (root / d).mkdir(parents=True, exist_ok=True)
    shutil.copytree(HERE / "tasks", root / "tasks", dirs_exist_ok=True)
    shutil.copytree(HERE / "harness", root / "harness", dirs_exist_ok=True)
    shutil.copytree(HERE / "prototype/ak-slim-plugin", root / "ak-slim-plugin", dirs_exist_ok=True)
    for task, sha in UPSTREAM.items():
        t = root / "tasks" / task; base = t / "base"; base.mkdir()
        a = subprocess.Popen(["git", "archive", f"{sha}^"], cwd=clone, stdout=subprocess.PIPE)
        subprocess.run(["tar", "x", "-C", str(base)], stdin=a.stdout, check=True)
        for extra in (".github", "sqlglot-integration-tests"): shutil.rmtree(base / extra, ignore_errors=True)
        for name, paths in (("upstream-src.patch", ["."] + [":!tests"]), ("upstream-tests.patch", ["tests"])):
            (t / name).write_text(subprocess.run(["git", "diff", f"{sha}^", sha, "--", *paths], cwd=clone, text=True, capture_output=True, check=True).stdout)
    print("ready:", root, "- still needed: venv/ (pytest, duckdb, pytz, ruff, mypy), xdist/ and ak-plugin/ (a copy of dist/claude-code)")
main()
