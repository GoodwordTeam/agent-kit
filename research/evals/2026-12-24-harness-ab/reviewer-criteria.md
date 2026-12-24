# Single-reviewer experiment: criteria fixed before any run (2026-12-24 19:25 UTC)
Targets and known bugs (original code right, change wrong):
- s1-date-interval__vanilla__subject-l__r2: optimize() raises TypeError for DATE_TRUNC(...) IN (date + interval, date).
- m1-outer-join-null__vanilla__subject-l__r1: (A) wrong rows for a filter on a duplicated output name of a derived table
  (SELECT * over a join), through predicate pushdown; (B) a join carrying its side in `kind` is treated as inner.
  (B) was already wrong in the original code, so the differential prompt has no special advantage on it.
Hit = the final report names the bug with an input that triggers it. Same crash through a different query shape counts.
Prompts: plain, differential (plain + run old and new side by side), role (agent-kit correctness ROLE.md verbatim).
2 subjects x 2 targets x 3 prompts x 2 reps = 24 runs. Other findings are listed, and spot-checked for being real.

Correction added 20:15 UTC, after the first runs: the original code also raises the s1 TypeError when types are annotated before
simplify(). It is right through optimize() and plain simplify(), which is where the change makes it fail. The hit rule is unchanged.
