#!/usr/bin/env python3
"""Which known bugs does each review report name? Keyword match, then read every hit and near miss by hand."""
import glob, json, pathlib, os, re
B = pathlib.Path(os.environ.get("BENCH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
KNOWN = {"s1-date-interval": {"crash (listed)": r"TypeError", "parent pointers (judge blocker)": r"parent pointer|\.parent\b|find_ancestor|corrupt"},
         "m1-outer-join-null": {"pushdown wrong rows (listed)": r"pushdown|push_?down|duplicate (output )?(column|name)", "side in kind (listed)": r"kind=.?.?LEFT|eliminate_join_marks",
                                "positional join (judge blocker)": r"POSITIONAL"}}
for f in sorted(glob.glob(str(B / "reviews/*/result.json"))):
    r = json.load(open(f)); task, rest = r["id"].split("__", 1); t = r["report"] or ""
    print((task[:2] + " " + "__".join(r["id"].split("__")[4:])).ljust(38), "$%.2f" % r["cost"], {k: bool(re.search(p, t, re.I)) for k, p in KNOWN[task].items()})
