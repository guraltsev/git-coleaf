# Temporary and conditional tests

Read this before creating or changing anything in `tests/_temp/` or `tests/_conditional/`. Every test is in one
of four states:

| State | Lifetime | Where | Held to |
| --- | --- | --- | --- |
| **Permanent** | Until the behaviour it protects is removed | `tests/<area>/<feature test file>` | Every rule of `tests.md` |
| **Conditional** | Until a stated condition ends | `tests/_conditional/<name>/` | Every rule of `tests.md`, plus the folder's README |
| **Temporary** | Until the exit review of one open issue or job | `tests/_temp/<ref>/` | Determinism (Q6) and the folder's README; the other quality rules are relaxed |
| **Retired** | None | Deleted. Git history keeps it | Nothing |

## Conditional tests

A conditional test protects real behaviour that exists only while a stated condition holds: a compatibility path for
an old layout or format, a workaround for an outside tool, support for a version that is still in use. It is not
scaffolding for a piece of work, so it does not belong in `tests/_temp/`, and it does not last for ever, so it does not
belong among the permanent tests.

- **L8. Held to every rule of `tests.md`:** behaviour, proof that it failed first, a doc comment in the product's
  terms, no issue or version number. Only its lifetime differs from a permanent test.
- **L9. One folder per condition,** `tests/_conditional/<name>/`, named after the behaviour (`old_registry_layout`),
  never after an issue.
- **L10. Every folder has a `README.md`** with:
  - `until:` the condition that ends the tests, written so a person can check it (for example, a constant that is
    removed, a version that is no longer supported);
  - `expires:` a date, `YYYY-MM-DD`, by which the condition is checked again;
  - `purpose:` one paragraph: the behaviour the tests protect and why it is conditional.

  ```text
  until: <the condition that ends these tests, checkable by a person>
  expires: <YYYY-MM-DD>
  purpose: <the behaviour these tests protect, and why it lasts only while the condition holds>
  ```
- **L11. The date makes the condition checked.** After `expires`, the suite fails (H7, `agenttools style hygiene`) until someone confirms the
  condition still holds and moves the date, or the condition has ended and the tests are retired together with the
  code they protect. A date is a reminder to decide, not a reason to delete a test that still protects something.
- **L12. Promote when the condition goes away for good:** a conditional test whose condition turns out to be permanent
  moves to its feature file and the folder is removed.

## Temporary tests: when they are allowed

Long work sometimes needs tests that are not yet good permanent tests:

- **Characterisation tests** that pin today's behaviour before a rewrite, so the rewrite can be checked against them;
- **Scaffolding** for a refactor that spans many tasks: tests of an intermediate seam, or of both old and new paths;
- **Reports**: procedural deep-analysis runs that print facts (counts, timings, a comparison of two implementations,
  a comparison of two builds' output). Their assertions are light sanity checks.

**L13.** They are not allowed as a way around the quality rules for ordinary work. If the work fits in one change, its
tests are permanent from the start. A test that protects a behaviour which lasts beyond the work, but not for ever, is
a conditional test (above), not a temporary one. A measurement that stays useful after the work is a benchmark script,
not a test (T35).

## Temporary tests: the rules

- **L14. Every temporary test is linked**. `<ref>` names exactly one open issue or job. One folder per
  reference; nothing temporary lives anywhere else.
- **L15. Every folder has a `README.md`** with:
  - `ref:` the issue or job, as the path to its file from the project root;
  - `kind:` `guard` (runs with the suite) or `report` (runs only when called explicitly);
  - `purpose:` one paragraph: what the tests protect or measure during the work;
  - `fate:` one line per test module, saying what it becomes at the exit review: `promote to <area>/<file>`, `covered
    by <test>`, or `retire`. The line may say `undecided` while the work runs, but not at the exit review.

  ```text
  ref: <path of the issue or job file, from the project root>
  kind: <guard | report>
  purpose: <what these tests protect or measure while the work runs, and why they cannot be permanent yet>
  expected length: <optional; days, default 30>
  fate:
  - `<test module>`: <promote to <area>/<file> | covered by <test> | retire | undecided>
  ```
- **L16. Guards run in the tier their contents need,** like any other test, so the work is protected while it lasts.
  **Reports** are excluded from normal runs. Run them by their path, with output shown.
- **L17. Temporary tests may break the "should" rules** (Q7–Q10: names and doc comments may mention the issue, and
  cases may be many) and the rules about reaching into internals (Q5, H4), since a seam under work is what they test.
  They may not break determinism (Q6) or machine safety.
- **L18. Nothing outside `_temp/<ref>/` imports from it** (H3). A permanent test never depends on a temporary one.

## Temporary tests: age

**L19.** A temporary folder whose reference is closed is an error: the suite fails until the exit review is done (H8).
A folder older than its work's expected length is a warning to the owner. That expected length is written in the
README, or defaults to 30 days. No tool checks the age; the review of the work does.

## While the work runs

- **L29. Put scaffolding in `tests/_temp/<ref>/` from the start.** Moving it there later means finding it among
  the permanent tests, which is the work this rule avoids.
- **L30. Fill in each module's `fate:` line as soon as you know it.** Do not leave all of them for the end.
- Closing the work closes its temporary tests: skill `style-dev-test-cleanup` (exit review, L20, L21).
