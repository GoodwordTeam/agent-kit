# Harness A/B: one coding agent with and without agent-kit

Measures whether the agent-kit lifecycle improves the delivered code, and what it costs, against the same
agent and model with no plugin. The results and their limits are in
[`../2026-12-24-harness-ab.md`](../2026-12-24-harness-ab.md).

| Path | What |
|---|---|
| `harness/prepare.py` | copies the tasks to a bench root and rebuilds the upstream ones from pinned commits |
| `harness/run.py`, `queue.sh` | runs cells: one task, arm, subject and repetition, each in its own home and checkout |
| `harness/grade.py` | hidden tests, regressions against the base suite, diff shape; no model involved |
| `harness/judge.py` | blinded comparison of the finished trees, with git history and lifecycle files removed |
| `harness/reviewer.py` | one independent reviewer over a finished fix with known bugs; criteria in `reviewer-criteria.md` |
| `harness/recollect.py` | records a run whose session outlived its runner |
| `harness/complete.py` | finds runs whose background work was killed at exit; those are not scored |
| `harness/usage.py` | input-side cost by phase and subagent |
| `harness/stages.py` | lifecycle cost by stage, using subagent dispatches as markers |
| `harness/summarize.py` | joins results, grades and verdicts into `runs.csv` and the report tables |
| `harness/verdicts.py` | writes `verdicts.csv` and shows both judges side by side |
| `harness/defects.py` | reproduces every blocker the judges raised on the hard tasks and tests it on every fix |
| `harness/score_reviews.py` | which known bugs each review report names |
| `harness/effort.py` | how much of what the model wrote went to code, to records and to subagent prompts |
| `tasks/` | prompt, hidden tests and, for the two authored tasks, the starting tree and a reference solution |
| `prototype/ak-slim-plugin` | the one-skill lifecycle used as the `ak-slim` arm |
| `prototype/ak-lean-plugin` | the second prototype, used as the `ak-lean` arm: written rules plus one correctness review |
| `lean-prediction.md` | what the second prototype was predicted to do, written before its runs |
| `runs.csv`, `verdicts.csv`, `defects.json` | results per run, per verdict and per defect check |

Arms: `vanilla` (no plugin), `vanilla-xhigh` (no plugin, higher effort), `ak-installed` (plugin present, plain
prompt), `ak-full` (the complete lifecycle, unattended), `ak-slim` and `ak-lean` (the
prototypes).

Cells run with the invoking user's permissions. Run them in a disposable container: one session deleted the
container's `/dev/null` while testing its own work, and one
killed other runs' processes by name. Each session now gets its own process namespace, which needs `unshare` and root.
