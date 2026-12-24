#!/usr/bin/env python3
"""Join run results, grades and judge verdicts into runs.csv and print the per-arm tables. No model names are written."""
import collections, csv, glob, json, os, pathlib, statistics as st, sys
B = pathlib.Path(os.environ.get("BENCH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else B
judge = collections.defaultdict(list)
for f in sorted(glob.glob(str(B / "judge/*/verdict.json"))):
    name = pathlib.Path(f).parent.name; key = json.loads((B / "keys" / f"{name}.json").read_text())
    for c, x in json.load(open(f))["candidates"].items():
        s = x["scores"]; sev = collections.Counter(d["severity"] for d in x["defects"])
        judge[key[c]["run"]].append(dict(s, total=sum(s.values()), serious=sum(v for k, v in sev.items() if k != "minor"), minor=sev["minor"], mergeable=x["mergeable"]))
rows = []
for f in sorted(glob.glob(str(B / "runs/*/result.json"))):
    r = json.load(open(f)); l = (r["results"] or [{}])[-1]; t, arm, sub, rep = r["id"].split("__")
    gp = pathlib.Path(f).parent / "grade.json"; g = json.loads(gp.read_text()) if gp.exists() else {}
    mu = l.get("modelUsage", {}).values(); js = judge.get(r["id"], [])
    d = g.get("diff", {}); m = lambda k: round(st.mean(j[k] for j in js), 2) if js else ""
    rows.append(dict(task=t, arm=arm, subject=sub, rep=rep, cost_usd=round(l.get("total_cost_usd") or 0, 2), wall_s=round(r["wall_s"]),
        api_s=round((l.get("duration_api_ms") or 0) / 1000), input_tokens=sum(u["inputTokens"] + u["cacheReadInputTokens"] + u["cacheCreationInputTokens"] for u in mu),
        output_tokens=sum(u["outputTokens"] for u in mu), hidden_pass=g.get("hidden_pass", ""), hidden_total=g.get("hidden_total", ""),
        regressions=g.get("n_regressions", ""), own_failed=len(g["own_failed"]) if g else "", src_lines=sum(d.get("src", [0, 0, 0])[1:]) if g else "",
        test_lines=sum(d.get("test", [0, 0, 0])[1:]) if g else "", judged=len(js), correctness=m("correctness"), fit=m("fit"), simplicity=m("simplicity"),
        tests=m("tests"), judge_total=m("total"), serious_defects=m("serious"), minor_defects=m("minor"), mergeable=all(j["mergeable"] for j in js) if js else ""))
with open(out / "runs.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, rows[0].keys(), lineterminator="\n"); w.writeheader(); w.writerows(rows)
groups = collections.OrderedDict()
for r in rows: groups.setdefault((r["task"], r["subject"], r["arm"]), []).append(r)
print("| Task | Subject | Arm | n | Hidden tests | Regressions | Cost | vs vanilla | Model time | Output tokens | Judge /20 | Serious defects |\n|---|---|---|---|---|---|---|---|---|---|---|---|")
for (t, s, a), rs in sorted(groups.items()):
    mean = lambda k: st.mean(r[k] for r in rs if r[k] != "") if any(r[k] != "" for r in rs) else float("nan")
    base = groups.get((t, s, "vanilla")); ratio = mean("cost_usd") / st.mean(r["cost_usd"] for r in base) if base else float("nan")
    hid = ", ".join(f'{r["hidden_pass"]}/{r["hidden_total"]}' for r in rs)
    print(f'| {t.split("-")[0]} | {s[-1]} | {a} | {len(rs)} | {hid} | {sum(r["regressions"] or 0 for r in rs)} | ${mean("cost_usd"):.2f} | {ratio:.1f}x | {mean("api_s"):.0f}s | {mean("output_tokens")/1000:.0f}k | {mean("judge_total"):.1f} | {mean("serious_defects"):.1f} |')
