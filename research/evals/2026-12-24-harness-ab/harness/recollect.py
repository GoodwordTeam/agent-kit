#!/usr/bin/env python3
"""Write result.json for runs whose session finished after its runner had been killed. The trace holds the model's own result line."""
import datetime, json, os, pathlib, subprocess, sys
B = pathlib.Path(os.environ.get("BENCH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
for rid in sys.argv[1:]:
    run = B / "runs" / rid; repo = run / "repo"; g = lambda *c: subprocess.run(["git", *c], cwd=repo, text=True, capture_output=True, check=True).stdout
    results = []; stamps = []
    for line in open(run / "trace.jsonl"):
        try: d = json.loads(line)
        except ValueError: continue
        if d.get("type") == "result": results.append(d)
        for k in ("timestamp", "written_at"):
            if d.get(k): stamps.append(d[k]); break
    if (run / "result.json").exists() or not results: print("not ready", rid); continue
    base, head = g("rev-list", "--max-parents=0", "HEAD").strip(), g("rev-parse", "HEAD").strip(); t = lambda s: datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    task, arm, sub, rep = rid.split("__"); wall = (t(max(stamps)) - t(min(stamps))).total_seconds() if stamps else results[-1]["duration_ms"] / 1000
    (run / "diff.patch").write_text(g("diff", base, head)); (run / "log.txt").write_text(g("log", "--stat", f"{base}..{head}"))
    (run / "result.json").write_text(json.dumps(dict(id=rid, task=task, arm=arm, subject=sub, rep=int(rep[1:]), status="ok", recollected=True, wall_s=round(wall), base=base, head=head,
        committed=head != base, dirty=g("status", "--porcelain"), branches=g("for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads").split("\n"), results=results), indent=1))
    print("recollected", rid, round(wall), results[-1].get("total_cost_usd"), results[-1].get("subtype"))
