#!/usr/bin/env python3
"""What the model wrote during a run, in characters of tool input, by what it was for (main thread and subagents).

A rough split by pattern: `process` is text that feeds the lifecycle's own records and commands, `dispatch` is
subagent prompts, `product` is everything else (code, tests, docs, exploration and test commands). Also counts
skill, protocol, role and reference text read into context.
"""
import json, os, pathlib, re, sys
B = pathlib.Path(os.environ.get("BENCH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
PROC = re.compile(r"ak-gate|\bak (review|validate|gate|scope|decide|ticket|receipt)|receipt|ledger|ticket\.json|spec\.json|align\.md|delegation|readiness|supervisor|stretch|trail|canonical JSON|ajv|schemas/|sha256", re.I)
def analyse(path):
    out = dict(process=0, dispatch=0, product=0, calls=0, gate_calls=0, agents=0, plugin_text=0); ids = {}
    for line in open(path):
        try: d = json.loads(line)
        except ValueError: continue
        if d.get("type") not in ("assistant", "user"): continue
        c0 = d["message"].get("content"); cs = c0 if isinstance(c0, list) else []
        for c in cs:
            if c.get("type") == "tool_use":
                s = json.dumps(c["input"]); out["calls"] += 1
                if c["name"] in ("Agent", "Task"): out["dispatch"] += len(s); out["agents"] += 1; continue
                if "ak-plugin" in s or c["name"] == "Skill": ids[c["id"]] = 1
                if re.search(r"ak-gate|\bak (review|validate)", s): out["gate_calls"] += 1
                # Split shell scripts line by line so a mixed command is shared out.
                text = c["input"].get("command") or c["input"].get("content") or s
                for l in text.split("\n"): out["process" if PROC.search(l) else "product"] += len(l)
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in ids:
                t = c.get("content"); out["plugin_text"] += len(t if isinstance(t, str) else json.dumps(t))
            elif c.get("type") == "text" and d["type"] == "user" and c["text"].startswith("Base directory for this skill"): out["plugin_text"] += len(c["text"])
    return out
if __name__ == "__main__":
    for r in sorted((B / "runs").iterdir()):
        if (r / "result.json").exists() and (len(sys.argv) < 2 or re.search(sys.argv[1], r.name)): print(r.name, analyse(r / "trace.jsonl"))
