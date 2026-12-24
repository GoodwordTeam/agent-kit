#!/usr/bin/env python3
"""List runs whose background work was killed when the process exited, and which phases each reached."""
import json, pathlib, os
B = pathlib.Path(os.environ.get("BENCH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
def check(run):
    killed = 0; phases = []
    for line in open(run / "trace.jsonl"):
        if '"killed"' in line:
            d = json.loads(line)
            if d.get("subtype") == "task_updated" and d.get("patch", {}).get("status") == "killed": killed += 1
        if '"name":"Skill"' in line:
            d = json.loads(line)
            for c in d.get("message", {}).get("content", []):
                if c.get("type") == "tool_use" and c["name"] == "Skill": phases.append(c["input"].get("skill"))
    return killed, phases
if __name__ == "__main__":
    for r in sorted((B / "runs").iterdir()):
        if (r / "result.json").exists():
            k, p = check(r)
            if k or p: print(r.name, "killed", k, "last phase", p[-1] if p else None, len(p))
