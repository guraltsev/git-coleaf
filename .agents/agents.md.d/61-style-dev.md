---
order: 61
description: The dev kit of style-kit: Programs in any language: rules for code, documentation and tests, temporary tests, review and clean-up skills, link and hygiene checks. Written by agenttools style.
---

## Code, documentation and tests (dev kit of style-kit)

Always:

- **C1. Make the smallest change that does the task.** List what else you noticed in the report; do not fix it.
- **D10. No history in code, names, comments or test names:** no issue, job or review numbers, dates, "previously",
  "new"/"old". History goes in the commit message.
- **L3. Removing code removes its tests,** fixtures and helpers, in the same change.
- **L26. Never add a line to the hygiene baseline.** A new finding is a question for the owner.
- **R1. End every task with a report:** what changed (rule ids where a rule decided it), which test tiers ran with
  their counts (T48), the tests added and removed (T71), and the commands you could not run and why.

Read, in `_docs/style/dev/`:

- before writing or changing code, including doc comments and comments: `code.md`;
- before writing a document, README, design note or issue: `documentation.md`;
- before writing, changing or removing a test: `tests.md`;
- before creating or changing anything in `tests/_temp/` or `tests/_conditional/`: `tests-temporary.md`;
- when a test must drive the program through its public API or user interface, check pixels, or replace a manual
  check: `tests-scenarios.md`.

Commands: `agenttools style links` (relative links and anchors of the documents), `agenttools style hygiene` (the
test hygiene checks H1–H11). Both print what they read; an empty list of findings covers only that.
