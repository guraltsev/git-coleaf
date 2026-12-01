---
name: style-observe
description: Record one observation of the author's style - a preference they stated, or a correction of your wording - in a small file, and carry on. Use whenever the author says how they want something written, corrects how you wrote something, or rewrites your text in a way that shows a preference. Never a reason to stop the task or ask a question.
---

# Record an observation of the author's style

Goal: the observation is written down in a minute, and the task goes on. The rules change later, only through the
skill `style-digest`.

1. `agenttools style observe <short-slug>` (the slug names the preference: `no-we-in-proofs`, `short-test-names`).
   It creates `_docs/style/observations/<YYYY-MM-DD>-<short-slug>.md` from the template and prints its path. Without
   the command, copy `_docs/style/core/templates/observation.md` to that path yourself.
2. Fill in the front matter (`source`: `stated` when the author said it, `correction` when they corrected you; `where`:
   the file and place) and the two sections: what the author seems to prefer, in one or two sentences of your own,
   and the evidence (before and after, or the author's words, quoted).
3. Say "noted" in one line and go on with the task.

## Do not

- Ask a follow-up question about the preference.
- Change any rule file (`_docs/style/`), skill or setting.
- Apply the observation beyond the passage at hand: one remark is not yet a rule.
- Write one observation per edit: one per preference, with one or two examples.
