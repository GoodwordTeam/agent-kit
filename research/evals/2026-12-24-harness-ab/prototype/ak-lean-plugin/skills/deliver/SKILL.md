---
name: deliver
description: Take a code change from request to a verified, committed result. Use for any feature, fix or refactor that will be merged.
---

# Deliver

The result is a commit another engineer can merge without rework: it does what was asked, follows this
repository's own conventions, and its claims were checked by running something.

1. **Write the rules first.** Read the request, the code it touches, everything that calls or depends on that
   code, and the repository's written rules. Then write down, before editing, what must be true of the finished
   change: a short list of general rules, not examples. Include what the request implies but does not say, what
   every other path through the changed code must do, and what must stay exactly as it is now. Where the request
   is open to more than one reading, choose one and say so in the report.
2. **Build it** the way this codebase already does things. Reuse what exists. Keep the diff to the task.
   Add tests that would fail without the change.
3. **Check it** by running the project's own checks and by exercising each rule.
4. **Get one correctness review** from a subagent that has not seen your reasoning. Give it the request, your
   rules and the commit to compare against. Ask it to run the original and the changed code side by side, on the
   cases the rules cover and on every path that depends on the changed code, and to report each rule that breaks
   and each thing that used to work and no longer does, with the input that shows it. Fix what you can reproduce,
   rerun the checks and the reported inputs, and stop there: one review, not a loop.
5. **Commit** and report what changed, what you ran and what it showed, and anything left undone.

Scale the effort to the change. A one-line fix needs steps 2, 3 and 5.
