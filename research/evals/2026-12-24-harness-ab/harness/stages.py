#!/usr/bin/env python3
"""Lifecycle cost by stage, using subagent dispatches as the stage markers.

Skill loads cannot mark stages: one subject loads several lifecycle skills in a single message. A subagent's
cost goes to the stage its description names; main-thread cost goes to the stage of the latest dispatch.
Traces undercount output tokens, so read the shares, and take totals from result.json.
"""
import collections, glob, json, re, sys
import usage as U
STAGES = [("spec review", r"doc.?review"), ("delta review", r"delta"), ("readiness review", r"readiness"),
          ("build checks", r"build check|check seat|(spec|standards)([- ]axis)? check|trail audit"), ("verify", r"verif"),
          ("review panel", r"seat|review"), ("implement", r"implement")]
def stage(desc):
    for name, pat in STAGES:
        if re.search(pat, desc or "", re.I): return name
    return "other"
def split(path):
    cur = "align and bound"; agg = collections.OrderedDict(); seen = {}; names = {}
    for line in open(path):
        try: d = json.loads(line)
        except ValueError: continue
        if d.get("type") != "assistant": continue
        m = d["message"]; sub = d.get("parent_tool_use_id")
        for c in m.get("content", []):
            if c.get("type") == "tool_use" and c["name"] in ("Agent", "Task"):
                names[c["id"]] = stage(c["input"].get("description"))
                if not sub: cur = names[c["id"]]
        r = seen.setdefault(m["id"], dict(k=names.get(sub, "other") if sub else cur, sub=bool(sub), model=m.get("model", "")))
        r["u"] = m.get("usage") or {}
    for r in seen.values():
        a = agg.setdefault(r["k"], [0., 0., 0]); a[1 if r["sub"] else 0] += U.cost(r); a[2] += 1
    return agg
if __name__ == "__main__":
    for g in sys.argv[1:]:
        for p in sorted(glob.glob(g)):
            a = split(p); t = sum(x[0] + x[1] for x in a.values()); print(p.split("/")[-2], "trace-visible $%.2f" % t)
            for k, x in a.items(): print("   %-17s msgs %3d  main $%.2f  subagents $%.2f  share %4.1f%%" % (k, x[2], x[0], x[1], 100 * (x[0] + x[1]) / t))
