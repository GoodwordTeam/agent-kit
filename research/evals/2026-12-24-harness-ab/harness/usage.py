#!/usr/bin/env python3
"""Token use and rough list cost from a trace, by thread (main or subagent) and by lifecycle phase."""
import json, os, sys, collections, glob
# input, output, cache read, 5-minute write and 1-hour write rates, in dollars per million tokens
PRICE = tuple(map(float, os.environ["PRICE"].split(",")))
def rows(path):
    seen = {}; phase = "start"; names = {}
    for line in open(path):
        try: d = json.loads(line)
        except ValueError: continue
        if d.get("type") != "assistant": continue
        m = d["message"]; sub = d.get("parent_tool_use_id")
        for c in m.get("content", []):
            if c.get("type") == "tool_use":
                if c["name"] == "Skill" and not sub: phase = c["input"].get("skill", "?")
                if c["name"] in ("Agent", "Task"): names[c["id"]] = c["input"].get("description", "?")
        u = m.get("usage") or {}
        if m["id"] not in seen: seen[m["id"]] = dict(phase=phase, sub=names.get(sub, sub) if sub else None, model=m.get("model", ""), n=0, u=u)
        else: seen[m["id"]]["u"] = u
    return list(seen.values())
def cost(r):
    p = PRICE; u = r["u"]; c = u.get("cache_creation") or {}
    w5, w1 = c.get("ephemeral_5m_input_tokens", 0), c.get("ephemeral_1h_input_tokens", 0)
    return (u.get("input_tokens", 0) * p[0] + u.get("output_tokens", 0) * p[1] + u.get("cache_read_input_tokens", 0) * p[2] + w5 * p[3] + w1 * p[4]) / 1e6
if __name__ == "__main__":
    for f in sys.argv[1:]:
        for path in sorted(glob.glob(f)):
            rs = rows(path); agg = collections.OrderedDict()
            for r in rs:
                k = (r["phase"], r["sub"] or "main"); a = agg.setdefault(k, [0, 0, 0, 0]); u = r["u"]
                a[0] += 1; a[1] += u.get("cache_read_input_tokens", 0); a[2] += u.get("cache_creation_input_tokens", 0); a[3] += cost(r)
            print(path.split("/")[-2], "msgs", len(rs), "input-side cost ~$%.2f (output undercounted in traces)" % sum(map(cost, rs)))
            for k, a in agg.items(): print("   ", *k, "| msgs", a[0], "read", a[1], "write", a[2], "$%.2f" % a[3])
