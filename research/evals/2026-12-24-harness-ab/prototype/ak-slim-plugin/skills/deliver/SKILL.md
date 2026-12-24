---
name: deliver
description: Take a code change from request to a verified, committed result. Use for any feature, fix or refactor that will be merged.
---

# Deliver

The result is a commit another engineer can merge without rework: it does what was asked, follows this
repository's own conventions, and its claims were checked by running something.

1. **Know what done means.** Read the request, the code it touches and the repository's written rules.
   Write the acceptance criteria as a short list, including the ones the request implies but does not
   say: existing data, callers, permissions, failure and concurrency where they apply. Where the request
   is open to more than one reading, choose one and say so in the report.
2. **Build it** the way this codebase already does things. Reuse what exists. Keep the diff to the task.
   Add tests that would fail without the change.
3. **Check it** by running the project's own checks and by exercising each acceptance criterion.
4. **Get one fresh read** when the change alters behavior in more than a few lines. Give one subagent the
   original request and the diff, not your reasoning, and ask for defects that would block a merge, each
   with the input that shows it. Fix what you can reproduce, rerun the checks, and stop there: one review,
   not a loop.
5. **Commit** and report what changed, what you ran and what it showed, and anything left undone.

Scale the effort to the change. A one-line fix needs steps 2, 3 and 5.
