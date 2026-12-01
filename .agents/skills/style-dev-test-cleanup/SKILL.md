---
name: style-dev-test-cleanup
description: Clean up tests at the end of work or area by area - the exit review of an issue's or job's temporary tests (for each test in tests/_temp/<ref>/ decide promote, covered or retire; rewrite the promoted ones; delete the folder; then close the work), and the clean-up of an area listed in the hygiene baseline (map behaviours before and after, remove duplicates and history tests, delete the area's baseline lines). Use when closing an issue or job that has a tests/_temp/<ref>/ folder, when asked to decide the fate of temporary tests, or to pay off the hygiene baseline of an area.
---

# Test clean-up: exit review, and baseline clean-up

Read first: `_docs/style/dev/tests.md` (for the promoted and rewritten tests), `_docs/style/dev/tests-temporary.md`,
and the language kit's tests guide if installed (for Python, `_docs/style/python/tests.md`).

## Exit review of `tests/_temp/<ref>/` (L20)

Input: the reference of the work (`<ref>`, the folder name under `tests/_temp/`), or the issue or job file.

Goal: `tests/_temp/<ref>/` is gone, every behaviour it protected is protected by a permanent test or retired on
purpose, the decisions are in the work's report, and the issue or job is closed last. Read the folder's `README.md`
and every file in it.

1. **List** every test in `tests/_temp/<ref>/` with the behaviour it protects, in one sentence (Q1), and the `fate:`
   line its README gives.
2. **Decide** for each test, starting from its `fate:` line but checking it:
   - **covered**: a permanent test already protects the behaviour. Name it (`file::test`) after reading it and
     confirming that it fails for the same reason.
   - **retire**: the behaviour mattered only during the work: a seam that is gone, a comparison with deleted code, a
     report.
   - **promote**: the behaviour matters permanently and no permanent test covers it.

   Expect most tests to be retired or covered. If more than a small part is promoted, check each promotion again.
3. **Promote** each test marked promote by rewriting it, not moving it: into the existing feature file of its area
   (T5), to the full policy (Q1–Q10, T10–T15), in the lowest tier that proves the behaviour. Prove it by breaking the
   behaviour on purpose, seeing it fail with a message that names the behaviour, and restoring the code (T38).
4. **Convert manual checks** the work needed (L21): each becomes a test, a `tests/manual_smoke.md` entry with its
   setup, or is declared not needed.
5. **Delete** `tests/_temp/<ref>/` entirely, then run the tiers the promoted tests belong to and the hygiene command.
   Both must pass; the hygiene command must report no H3 import of the deleted folder.
6. **Report**, in the work's report:

   ```text
   Exit review of tests/_temp/<ref>/:
   | Test | Behaviour | Decision | Now protected by / reason retired | Proof (for promoted) |
   Manual checks: <each one and what it became>.
   Ran: <tiers and counts>; hygiene: <exit code and findings>.
   ```

7. **Close** the issue or job only after steps 1–6. Have the promoted tests reviewed by a fresh agent (skill
   style-dev-review) when the work is large.

**L21.** The same exit applies to manual checks a piece of work needed: each one is converted to a test, added to
`tests/manual_smoke.md` with its setup, or declared not needed. None is left only in the work's report.

## The baseline, and cleaning up an area

A suite that existed before these rules breaks many at once; new work does not wait for it.

- **L25. A baseline file lists the known violations**, one line each: `<rule> <path>` or `<rule> <path>::<name>`, as
  the hygiene commands print them. The automatic checks (`agenttools style hygiene`) fail on any violation that is *not* in the baseline, so
  new code meets the policy from the first day.
- **L26. The baseline only shrinks**. A change may remove lines from it, never add them. A line whose
  violation is gone is itself a finding (H10): remove it in the change that fixed the violation.
- **L27. Clean up area by area.** Each area is cleaned in one piece of work:
  - map every behaviour its tests protected before to the test that protects it after;
  - remove duplicates, history tests and tests of internals;
  - move the files into the area folder;
  - delete the area's baseline lines.

  The map of behaviours before and after is what makes deleting safe. Without it, do not delete.

## Do not

- Move a temporary file into a feature file unchanged. Promotion is a rewrite.
- Leave a `fate:` line `undecided`, or close the work before the folder is deleted.
- Keep a test "just in case". If you cannot say which behaviour it protects, it is retired.
- Delete a test in an area clean-up without its line in the map of behaviours before and after.
