#!/usr/bin/env python3
"""One row per judged candidate: scores, merge decision and defect counts. usage: verdicts.py <out.csv>

Both judges are shown side by side in the printed summary, because they often disagree.
"""
import collections, csv, glob, json, os, pathlib, sys
B = pathlib.Path(os.environ.get("BENCH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
rows = []
for f in sorted(glob.glob(str(B / "judge/*/verdict.json"))):
    name = pathlib.Path(f).parent.name; v = json.load(open(f)); key = json.load(open(B / "keys" / f"{name}.json")); task, subject, seed = name.split("__")
    place = {c: i for i, g in enumerate(v["ranking"], 1) for c in ([g] if isinstance(g, str) else g)}
    for c, x in v["candidates"].items():
        run = key[c]["run"]; sev = collections.Counter(d["severity"] for d in x["defects"])
        rows.append(dict(task=task, subject=subject, judge=seed, run=run, arm=run.split("__")[1], place=place[c], of=len(v["candidates"]), **x["scores"], total=sum(x["scores"].values()),
                         mergeable=x["mergeable"], blockers=sum(n for s, n in sev.items() if s != "minor"), minors=sev["minor"]))
with open(sys.argv[1], "w", newline="") as h: w = csv.DictWriter(h, rows[0]); w.writeheader(); w.writerows(rows)
hard = [r for r in rows if r["task"][0] in "sm"]
for title, pick in (("ordinary tasks", [r for r in rows if r["task"][0] == "a"]), ("hard tasks", hard)):
    print("\n" + title); arms = collections.defaultdict(list)
    for r in pick: arms[r["arm"]].append(r)
    for a, rs in sorted(arms.items()):
        m = lambda k: sum(r[k] for r in rs) / len(rs)
        print(f"  {a:14} verdicts {len(rs):2}  total {m('total'):.1f}  correctness {m('correctness'):.1f}  fit {m('fit'):.1f}  simplicity {m('simplicity'):.1f}  tests {m('tests'):.1f}  refused {sum(not r['mergeable'] for r in rs)}/{len(rs)}")
print("\nplaces on hard tasks (judge s1, judge s2)")
for run in sorted({r["run"] for r in hard}): print("  ", run.ljust(52), "  ".join(f"{r['judge']}: {r['place']}/{r['of']} ({r['total']}{'' if r['mergeable'] else ', refused'})" for r in hard if r["run"] == run))
