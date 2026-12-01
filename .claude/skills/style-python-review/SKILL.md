---
name: style-python-review
description: Review Python code, docstrings and pytest suites against the python kit's checklist, run its hygiene command, confirm each finding by reading, and report the findings with minimal fixes; apply them only when asked. Use when asked to review Python code or tests, for a final review or pass of Python code, or a clean-up before a release or merge. Run it together with style-dev-review.
---

# Review: Python

Input: the scope (a change, a branch, a package, or the project; default: the Python files the current change
touches), and whether to fix or only report (default: report). The dev kit's review (skill `style-dev-review`) covers
the language-neutral rules: run both.

Read first: `_docs/style/python/code.md`, `docstrings.md` and `tests.md` (for an item whose rule is unclear),
`_docs/style/local.md`.

## Procedure

1. **Run** `agenttools style hygiene` (H1, H3–H6, H9, H11 from the test code, and the dev kit's H7, H8, H10). Keep its
   output: what it read and what it did not decide (H4 without known packages).
2. **Work through the checklist** below, over the scope. For an item the command checks, read each finding in context;
   for an item that needs reading, read the files and say which.
3. **Report** grouped by item: the place (`path:line` or `path::test`), what breaks it, the minimal fix; then what the
   command did not decide and the files you did not read. An empty list covers only what was read.
4. **Fix only when asked**, as minimal edits; run the command and the affected tests again and report which tiers ran
   (T48).

## Checklist

### Tests

- **PT1** (H1): every test module has a module-level `pytestmark` with one tier (the command).
- **PT2**: every test has a docstring whose first sentence states the behaviour (by reading; the command checks only
  the module docstring, H6).
- **PT3** (H11): every parametrised case has a readable id (the command finds missing ids; read the ids that exist:
  they name the class of input, not its value).
- **PT9**: feature files are named `test_<feature>.py` after what a user sees.

### Docstrings

- **DS1**: every docstring starts with exactly one declarative sentence; no filler or tutorial phrasing.
- **DS2**: no source-navigation phrase ("start with", "helpers below", "read ... first", the list in
  `_docs/style/python/docstrings.md`); search for them.
- **DS3**: section headers are NumPy-style, each underlined with hyphens of its own length.
- **DS4**: module docstrings of substantive modules have Summary, Extended summary, Usage and API, Implementation
  Approach, in that order, and no Parameters, Returns or Raises.
- **DS5, DS6**: sections of function, method and class docstrings are in the order given there.
- **DS7**: Examples show output; See Also entries have a bare target and a type; Parameters and Returns describe
  meaning, not only types.

### Code

- **PY1**: no function-local import that hides an import cycle; other local imports are optional, heavy,
  platform-specific or one-off.
- **PY3**: module docstrings describe purpose and behaviour, not reading order.

## Do not

- Raise these items in ordinary tasks: they wait for this review.
- Reformat code beyond the item (a formatter's job).
- Add a baseline line to silence a finding (L26).
