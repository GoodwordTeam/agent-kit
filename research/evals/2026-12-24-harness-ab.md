# agent-kit against the bare host: what the lifecycle costs and what it buys

The same coding agent did the same five tasks with no plugin, with agent-kit installed but not invoked, through the full
agent-kit lifecycle, and with two short prototypes of a replacement. 61 scored runs on two current models from one vendor,
a larger one (`subject-l`) and a smaller one (`subject-m`). Each run had its own home directory, checkout and remote. Hidden tests,
blinded judges and reproduced defects measured quality; the host's own accounting measured cost. The harness is in
[`2026-12-24-harness-ab/`](2026-12-24-harness-ab/README.md).

## The short answer

- **On small, clear tasks the lifecycle costs 21 to 29 times as much for a small gain at most.** Every arm passed every hidden test and
  both judges would have merged every result. They scored the lifecycle 18.2 of 20 on average against 17.3 for the bare host, mostly
  for more tests.
- **On hard tasks it costs 4 to 9 times as much, without a consistent gain.** With `subject-l` it had fewer serious defects than the
  bare host, but so did every other arm, including a 1,492-byte skill at about a sixth of the cost. With `subject-m` it was better
  than the bare host on one task and worse on two.
- **Installing agent-kit without invoking it is close to free**, and none of its skills started by itself.
- **Between 65% and 81% of a lifecycle run's cost is spent after the code is written**, on checks, the fixes they lead to and the
  dry-run ship. The checks found real defects in some runs and missed worse ones in others.
- **No replacement has been proven for hard work.** On `subject-m`, no arm had fewer serious defects than `vanilla` in total. A second
  prototype, built from the parts behind the lifecycle's one win, did not reproduce it.
- The change with strong support is to stop sending small work through the lifecycle. Cutting layers for hard work has support in
  direction only, so it should be done one layer at a time and measured with this harness.

No model from another vendor was run. The claims about other hosts below come from their documentation.

## What was compared

| Arm | Setup |
|---|---|
| `vanilla` | the host with no plugin, default effort |
| `vanilla-xhigh` | the same with effort raised to `xhigh`, on one task |
| `ak-installed` | agent-kit loaded, same plain prompt |
| `ak-full` | align, bound, scout, build, verify, review (full, delta, readiness) and a dry-run ship, under the unattended policy |
| `ak-slim` | one 1,492-byte skill: know what done means, build, check, one fresh read, commit |
| `ak-lean` | one 1,815-byte skill: write the rules first, build, check each rule, one correctness review that runs old and new code |

| Task | What it asks for | Hidden tests |
|---|---|---|
| a1 | refunds in a small ledger service: concurrency, migration, reporting | 38 |
| a2 | a new export format and one shared formatter, in TypeScript | 32 |
| s1 | date and interval folding in the SQLGlot optimizer | 19 |
| m1 | nullability across outer joins in the SQLGlot optimizer | 29 |
| m2 | an optional schema for SQLGlot's parse and transpile | 32 |

a1 and a2 were written for this comparison. s1, m1 and m2 are real upstream changes rebuilt from pinned commits, with hidden
tests written separately. The lifecycle ran once per cell, except s1 on `subject-m`, which has two runs. Single results are
observations, not rates.

## Cost

Mean cost per run at list price, and the ratio to `vanilla` on the same task and subject.

| Task | Subject | `vanilla` | `ak-installed` | `ak-slim` | `ak-lean` | `vanilla-xhigh` | `ak-full` |
|---|---|---|---|---|---|---|---|
| a1 | `subject-l` | $0.46 | $0.48 (1.0x) | $0.71 (1.5x) | – | – | $11.31 (24.4x) |
| a1 | `subject-m` | $0.23 | $0.26 (1.1x) | $0.34 (1.5x) | – | – | $4.75 (20.7x) |
| a2 | `subject-l` | $0.32 | $0.33 (1.0x) | $0.59 (1.8x) | – | – | $9.14 (28.6x) |
| a2 | `subject-m` | $0.16 | $0.17 (1.0x) | $0.26 (1.6x) | – | – | $3.46 (21.2x) |
| s1 | `subject-l` | $2.58 | $2.42 (0.9x) | $2.91 (1.1x) | – | – | $16.98 (6.6x) |
| s1 | `subject-m` | $0.85 | $0.83 (1.0x) | $1.32 (1.5x) | $1.33 (1.6x) | – | $7.46 (8.7x) |
| m1 | `subject-l` | $2.67 | – | $3.77 (1.4x) | – | $7.22 (2.7x) | $24.18 (9.1x) |
| m1 | `subject-m` | $1.06 | – | $1.56 (1.5x) | $1.71 (1.6x) | $3.95 (3.7x) | $6.28 (5.9x) |
| m2 | `subject-l` | $7.58 | – | – | – | – | – |
| m2 | `subject-m` | $2.19 | – | $2.78 (1.3x) | $2.73 (1.2x) | – | $9.50 (4.3x) |

The ratios for output tokens and model time run lower than cost, about 11 to 17 times on small tasks and 3 to 7 times on hard ones,
because the lifecycle also rereads a large context: 67 to 80 times the input tokens on small tasks, mostly from cache.

## Quality

### Hidden tests

| Task | Subject | `vanilla` | `ak-installed` | `ak-slim` | `ak-lean` | `vanilla-xhigh` | `ak-full` |
|---|---|---|---|---|---|---|---|
| a1 | `subject-l` | 38/38 ×3 | 38/38 | 38/38 ×2 | – | – | 38/38 |
| a1 | `subject-m` | 38/38 ×3 | 38/38 | 38/38 ×2 | – | – | 38/38 |
| a2 | `subject-l` | 32/32 ×3 | 32/32 | 32/32 ×2 | – | – | 32/32 |
| a2 | `subject-m` | 32/32 ×3 | 32/32 | 32/32 ×2 | – | – | 32/32 |
| s1 | `subject-l` | 19/19 ×2 | 19/19 ×2 | 19/19 | – | – | 19/19 |
| s1 | `subject-m` | 19/19 ×2 | 19/19 | 19/19 | 19/19 ×2 | – | 19/19 ×2 |
| m1 | `subject-l` | 28/29 ×2 | – | 28/29 | – | 28/29 | 28/29 |
| m1 | `subject-m` | 28/29 ×2 | – | 27/29 | 28/29 ×2 | 28/29 | 27/29 |
| m2 | `subject-l` | 32/32 | – | – | – | – | – |
| m2 | `subject-m` | 30/32 ×2 | – | 30/32 | 29/32, 30/32 | – | 30/32 |

No run broke a test that passed before. The tests do not separate the arms on a1, a2 and s1, where everything passes. On m1 and m2
the lifecycle passed the same number as `vanilla` or one fewer.

### Defects that were reproduced

Two judges from different models each reviewed the finished trees without knowing the arm. On small tasks they agreed on all 28
merge decisions. **On hard tasks they agreed on 15 of 26**, 58% where chance alone would give 51%, so their merge decisions are not used
to compare arms. Instead, every blocker either judge reported was reproduced and then tested on every fix (`harness/defects.py`): seven
kinds on s1, three on m1 and six on m2.

| Arm | s1 `subject-l`, of 7 | s1 `subject-m`, of 7 | m1 `subject-l`, of 3 | m1 `subject-m`, of 3 | m2 `subject-l`, of 6 | m2 `subject-m`, of 6 |
|---|---|---|---|---|---|---|
| `vanilla` | 3, 2 | 4, 3 | 1, 1 | 0, 0 | 1 | 3, 0 |
| `ak-installed` | 1, 1 | 3 | – | – | – | – |
| `ak-slim` | 1 | 4 | 0 | 1 | – | 1 |
| `ak-lean` | – | 3, 1 | – | 0, 0 | – | 2, 4 |
| `vanilla-xhigh` | – | – | 0 | 0 | – | – |
| `ak-full` | 1 | 0, 1 | 0 | 1 | – | 5 |

The list came from the judges' reports, so it covers what they looked at. Two further m1 defects, found by the lifecycle's own
verifier and by the hidden tests, are in `defects.json` and are present in nearly every fix.

**Where the lifecycle won: s1 on `subject-m`.** The lifecycle's two runs have none and one of the seven defects. The four fixes from `vanilla`,
`ak-installed` and `ak-slim` have three or four each, including invalid T-SQL and a crash. Both lifecycle specs have a line saying
when a rewrite must not happen ("simplify_equality does not move an interval onto a DATE literal when that fold would be refused"), and
neither fix has the invalid T-SQL. Its correctness reviewer found the crash in the first run
and not in the second.

**Where it lost: m1 on `subject-m`.** A column that a left join can fill with NULL stays marked non-null when a lateral subquery
reads it, so the optimizer drops a filter and returns extra rows. The lifecycle's fix and `ak-slim`'s both have this. Both `vanilla`
fixes, the `xhigh` fix and both `ak-lean` fixes handle it. The lifecycle's reviewers tried other lateral joins, and none reported
this one.

**Where it lost more clearly: m2 on `subject-m`.** The lifecycle's version has five of the six defects at 4.3 times the cost, and
both judges ranked it last. Its verifier saw two of them, a dropped `<> 0` in T-SQL and an extra cast around an aggregate, and passed
them as "type-driven output changes". Nothing in the run executed the generated SQL.

**Where it stopped short.** Two of the six lifecycle runs on hard tasks, m2 and the s1 repeat, used up three review rounds and ended
with agent-kit's own ship check refusing the change. The code was committed, but a person would have had to take over.

**On `subject-l` the difference is small.** The lifecycle has fewer defects than the plain `vanilla` runs on both tasks, but so does every
other arm. On s1 that includes `ak-installed`, which behaves like `vanilla` because no skill started, so part of the gap is variation
between runs.

On hard tasks the judges scored tests at 4.3 of 5 for the lifecycle and 3.5 for `vanilla`, and simplicity at 2.0 and 2.9.

## One reviewer on a finished fix

The lifecycle spends most on review, so 24 separate runs asked how much one fresh reviewer finds. Each reviewed a finished
`vanilla` fix with known defects. Three instructions were compared: one line, a request to compare old and new behaviour, and
agent-kit's 1,345-word correctness role.

- None of the 24 found any of the three defects chosen beforehand.
- All 12 reviews of m1 found another real wrong-rows defect, from $0.36 with the one-line instruction.
- 2 of 12 reviews of s1 found the corrupted syntax tree that a judge had called a blocker. Neither used the role text.
- The three instructions made no visible difference.

One review is cheap and finds some real defects every time. It does not reliably find a particular subtle one, and neither did the
lifecycle's panel. The long role text did not help here.

## The two prototypes

`ak-slim` cost 1.1 to 1.8 times `vanilla`. On `subject-l` it had the same defect counts as the lifecycle on both hard tasks. On
`subject-m` it was mixed: as many defects as the worst `vanilla` run on s1, the lifecycle's defect on m1, and one of six on m2.

`ak-lean` was built after the s1 result, with its prediction written first
([`lean-prediction.md`](2026-12-24-harness-ab/lean-prediction.md)): both of the defects the lifecycle avoided would be absent in both
runs, under 3 times the cost of `vanilla`. **The prediction failed.** On s1 the crash was in both runs, and one run kept an invalid T-SQL form. On m1 neither
run has a defect. On m2 they have two and four of six. It cost 1.2 to 1.6 times `vanilla`.

## Where the lifecycle spends

Share of the cost that can be traced to a stage in each finished `ak-full` run (`harness/stages.py`):

| Run | Planning and spec | Writing the code | Checks, fixes and dry-run ship |
|---|---|---|---|
| a1 `subject-l` | 19% | 9% | 72% |
| a1 `subject-m` | 18% | 10% | 73% |
| a2 `subject-l` | 25% | 10% | 65% |
| a2 `subject-m` | 24% | in planning | 76% |
| s1 `subject-l` | 20% | 12% | 68% |
| s1 `subject-m` | 20% | in planning | 80% |
| s1 `subject-m` repeat | 19% | in planning | 81% |
| m1 `subject-l` | 13% | 15% | 72% |
| m1 `subject-m` | 29% | in planning | 71% |
| m2 `subject-m` | 30% | in planning | 70% |

After the code a run can go through two check seats per ticket, the verifier, the review panel, a delta review and two readiness
lanes. In five of the ten runs the main session wrote the code itself, although `super-build` says to dispatch an
implementer, and that cost is counted with planning.

The text is large too. The seven phase `SKILL.md` files hold 157,471 bytes packaged, about 39,000 tokens, with 88 numbered steps, 61
`Gate:` lines and 204 citations of rulings and decision records. With role, protocol and reference files, one lifecycle run reads
100,000 to 170,000 tokens of agent-kit's own text.

Installing the plugin adds about 3,900 tokens to the starting context.

### Two gate defects found on the way

Both reproduce in a clean repository.

- `ak-gate.mjs open --ticket` accepts a ticket whose `acceptance_criteria` are plain strings and exits 0. At ship time the gate then
  says the ticket "has no acceptance criteria or named verification" (`src/lifecycle/gate.ts:2164`). The m2 run learned this after
  2.5 hours.
- A gate record made while a linter cache exists is bound to a snapshot that includes the cache, although `git status` is clean
  because the cache ignores itself. While the cache is there the ship check refuses the tree. Once it is deleted the record no
  longer counts and the check has to be repeated. This happened in the m2 run and in the first s1 run on `subject-m`.

## What outside evidence says

Sources marked † were read only as search excerpts or summaries, not in full. None of them tests the two models used here with and
without a workflow plugin.

**For less structure**

- The host vendor's current guidance: "State outcomes, constraints, and how to verify; keep numbered steps only where order truly
  matters", because "the model's own plan usually beats a hand-written script". In its own audit of 44 support tickets, removing
  "verify twice" cut the cost per ticket by a third. That was not coding work.
- The other large vendor's skill-writing guide: "Assume Codex is already capable", and avoid a fixed number of steps when the task does
  not need one. Codex 0.176.0 and later also hide skill descriptions from the model by default, so the "only a human starts this"
  clauses in agent-kit's descriptions are not visible there until a skill is opened.
- gstack's published evals: its shipping workflow cost 7.4 to 11 times a plain run on 12 clean changes, with 12 of 12 correct both
  ways. This is the closest outside match to the ratios here.
- RELAI †: 18 of 24 pairs of skill and agent produced fewer merge-ready fixes than no skill.
- Surge †: one lifecycle library cost 8 times as much with no clear gain. Raising effort gained 11.3 points at 3.5 times the cost.
- Three studies † agree that structure helps weaker models and is neutral or harmful for the strongest ones. The results here do not
  show that pattern: the lifecycle did worse than `vanilla` on two of three hard tasks with the smaller model.
- Superpowers 7.1.0 dropped its duplicate review after each task and lets small fixes skip the design and plan. Compound Engineering
  added "One pass, no plan" for changes that need no decision from the user.

**Against cutting too far**

- arXiv 2612.26833 †: one skill library raised a frontier model from 76.4% to 89.2% on one benchmark. None of three libraries
  helped on two harder ones.
- gstack's ship panel found 78.9% of planted bugs against 42.2% for one plain read, at $1.60 against $0.66.
- arXiv 2610.34577 †: a critic with a fresh context gave consistent gains at modest cost across 17 designs. Extra rounds and extra
  critics added little.
- gstack lost 5.4 points when it cut its ceremony in one step. Superpowers lost test-first behaviour, 8 of 10 to 5 of 10, by
  deleting one explanatory section.
- The host vendor's own attempt to cut a harness back in one step failed. It then removed one component at a time.

## What to change

In order. Each item names its evidence, how sure it is, and how to check it with this harness.

1. **Give small work a direct route.** *Strong evidence.* When a change is reversible, fits one pass and leaves the user no
   decision, skip the spec, the ticket and the lifecycle: build it, run the checks, get one fresh read, commit. Say so at the top of
   `super-align`, `super-bound` and `super-build`. Today's light route covers only text-only single-slice tickets and excludes source
   code (`references/delegation/REFERENCE.md:249-264`). Check: a1 and a2 within 2 times `vanilla`.
2. **Fix the two gate defects.** *Reproduced.* Validate the ticket against `schemas/ticket.schema.json` in `open` and name the expected
   shape. Refuse to record while files that would block shipping are present, and name them then.
3. **Make the lifecycle a choice for hard work, not the default.** *Moderate evidence, small sample.* On the larger model, start with the
   short skill or higher effort. On the smaller one, start with the bare host. Keep the lifecycle for authorization, payments, data
   migrations, public contracts and work several people must agree on, because those need records and approvals. This comparison
   gives no reason to use it for better code alone. Profiles must not name models, so the operator has to select this.
4. **Remove review layers one at a time.** *Direction supported, size unknown.* Start with the ones that repeat another: the per-ticket
   check seats (`skills/super-build/SKILL.md` steps 8 to 11), then the two readiness lanes (`skills/super-review/SKILL.md` step 10). Keep
   the written acceptance rules and one correctness reviewer, which account for the s1 win, and the verifier. After each cut, rerun
   s1, m1 and m2 at least three times and compare `defects.json`.
5. **Make the verifier run what the product produces.** *Seen in one run.* It should execute real output, such as generated SQL, and
   compare it with the old behaviour. Every difference counts as a failure until someone explains why it is right. Passing the listed
   criteria is not enough: on m2 all seven passed.
6. **Build in the main session by default.** *Moderate.* `super-build` step 4 always dispatches an implementer, and five of ten runs
   skipped it. Reserve it for independent tickets that can run in parallel.
7. **Bring every `SKILL.md` under 20,000 bytes.** *Measured size, reported effect.* Six are over: `doc-review`, `super-verify`, `super-ship`,
   `super-build`, `super-review` and `super-bound`. Superpowers reports that the host cuts a re-attached skill at 20,000 characters
   after compaction, which would drop the stop conditions at the end of several of these. Move text without rewording it, put stop
   conditions first, and pin the limit in `tests/token-budget.test.ts`.
8. **Load mode-specific text only in that mode.** The unattended policy, bypass grant and supervisor rules sit in files every
   session reads.
9. **Write plans for a capable reader.** `super-bound` tells the planner to write for someone "who knows almost nothing about this
   toolset" (`skills/super-bound/SKILL.md:142`). Record decisions, interfaces and acceptance checks, and leave the steps to the builder.
10. **Shorten the reviewer roles, then test.** *24 runs.* The 1,345-word correctness role found the same defects as a one-line
   instruction.
11. **Keep a `vanilla` arm in `evals/` for good.** None of the 289 existing cases compares agent-kit's output with the bare host. Rerun this
    harness when a new model ships, with at least three lifecycle runs per hard task.

**Keep:** independent review by someone who did not write the change, tests as evidence, the affected-caller scope in the delta
review, and human approval for merge and deploy. Nothing here argues against them. Any rule that must hold belongs in code, because
prose is the part models skip or over-apply.

## Limits

- One lifecycle run per cell, except s1 on `subject-m`, which has two. The defect counts can move by two or three between runs of the same arm.
- The lifecycle ran unattended, with a dry-run ship. Its approval steps exist for people, and nothing here measures what they are worth.
- Work that spans several sessions or people, where stored state should help most, was not tested.
- The prompts were complete and specific. Vague requests, where align should help most, were not tested.
- s1, m1 and m2 come from one public library that the models may have seen. Every arm shares that.
- The defect list came from judges who read these fixes, and one hidden test on s1 was corrected after a lifecycle run failed it. It had
  rejected a correct type alias. The correction helps agent-kit.
- m2 on `subject-l` ran in `vanilla` only, because of cost.

## Incidents

- The first s1 lifecycle run on `subject-l` was cut off by the host's limit on waiting for background agents. It cost $6.06, is
  excluded, and was repeated with a higher limit.
- One session deleted the container's `/dev/null` while testing its work. Twenty queued cells were rerun and one was recovered.
- One reviewer session killed three runners by process name. Their sessions kept going and were recovered from their traces. Each
  session now has its own process namespace.
- Leftover test workers used up memory several times. One lifecycle session sat idle for about seven minutes because of it, so
  model time is the better time measure.

## Spend

$176 for the scored runs, $44 for judging and $24 for the reviewer runs, plus $6 for the excluded run: about $249 at list price.
