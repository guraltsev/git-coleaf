---
name: style-dev-review
description: Review code, documentation and tests in one of two modes - "tests of a change" (every added, changed or removed test against Q1-Q10 and the common test failures, each removed test accounted for) or "final pass" (the end-of-work checklist of tests, code and documents, before a merge or release; also the periodic audit of the suite). Reports findings with the rule and the minimal fix; changes files only when asked. Use when asked to review tests or a change that touches tests (before calling it done), for a final review or pass, a clean-up before a release or merge, or a test-suite audit. Best run by an agent that did not write the change.
---

# Review: tests of a change, or final pass

Input: the mode (default: "tests of a change" when the change touches tests, else "final pass"), the scope (a commit
range, a branch, the uncommitted changes, a folder, or the project), and whether to fix or only report (default:
report).

Read first: `_docs/style/dev/tests.md` (and `tests-temporary.md` if the scope touches `tests/_temp/` or
`tests/_conditional/`, `tests-scenarios.md` if it touches scenarios or manual checks), `_docs/style/dev/code.md` and
`documentation.md` for a final pass, `_docs/style/local.md`, and the language kit's guides if one is installed (for
Python, also run skill `style-python-review`).

## Who reviews (L22)

Every change that touches tests is reviewed against Q1–Q10 by someone other than its author: for an agent, a
different agent with a fresh context. If you wrote the change and no fresh agent is available, review it yourself and
say so in the first line of the report.

## Mode "tests of a change"

1. **List the tests.** From the diff, list every test the change adds, changes, moves or removes, with its file, its
   tier and the behaviour code it exercises. Read the diff of the code under test too: a test is judged against the
   behaviour, not against itself.
2. **Run the checks.** Run the hygiene command (the language kit's if installed, else `agenttools style hygiene`) and
   the tier the changed tests belong to. Keep the findings that concern the changed files.
3. **Judge each added or changed test** against Q1–Q10, in order:
   - Q1: write the one-sentence behaviour yourself. If you cannot, that is the finding.
   - Q2: look for the evidence that the test failed first (the report, the commit message). If there is none, prove it:
     break the behaviour with a temporary edit of the code under test, run the test, see it fail for the right reason,
     restore the code (T38). Record the edit. If you cannot, mark Q2 unproven.
   - Q3 and Q4: find the owner layer of the rule and search the tests for other tests that fail for the same reason
     (by feature file, then by the user-visible words, T68). Name each duplicate.
   - Q5: private imports, patches or spies of the project's code, assertions on internals (T24, T27).
   - Q6: real clock, real network, unseeded randomness, order dependence, timing.
   - Q7–Q10: tier and cost (`tests.md` §4.7), history in names or doc comments, doc comment claims that are not asserted (T13),
     disagreement with the documentation (T14), readability.
4. **Match the common failures.** For each test, name every row of the table of common failures below it matches.
5. **Account for each removed test.** Name the test that now protects its behaviour (`file::test`), after reading it to
   confirm that it fails for the same reason, or state that the behaviour itself was removed on purpose and where. A
   removed test with neither is a blocking finding.
6. **Check placement.** File and area (T1–T5), names after history (T4), imports between test modules (T6), temporary
   tests outside `tests/_temp/<ref>/` (L14).
7. **Cost (T36).** For each slow test: what does it spend its time on, and does the behaviour need that?

### Common failures

| Smell | Why it is bad | Instead |
| The same rule tested at the validator, the planner, the executor, the command line and the UI | Five tests to update for one change; none of them is "the" test | Test thoroughly at the owner layer, and once elsewhere to show wiring (Q3) |
| "X stays removed" tests (old commands, old keys, old file names) | They test history, and they grow with every removal | One test of the general rule: an unknown command, key or option is refused |
| One case per instance of the same mistake (30 near-miss inputs, every bundled example for a rule that does not depend on the example) | The cases add run time and text and protect nothing more | One case per *class* of input (`tests.md` §4.4) |
| Calling private functions, counting calls, spying on the project's own functions, reading the source text | They break on refactors and pass on real bugs | Drive the public entry point and observe the outcome |
| Asserting internal counters, caches or the identity of objects to prove an optimisation | That is the implementation, not the behaviour | Assert the result; measure cost in a benchmark, not in a test (`tests.md` §4.7) |
| Asserting the layout of a library's objects (child counts, object names, generated markup or shader text) | Breaks on every refactor of the code that builds them | Assert the contract a consumer relies on (the data handed over, what is released) |
| "Removing any single guard fails a test" | That is a mutation-testing goal, not a behaviour | Test each user-visible limit through the public entry point |
| One test file per issue, job, or plan step | The next agent cannot find the existing test, so it writes another | One home per feature (`tests.md` §3) |
| Test names or doc comments with plan ids, issue or job numbers ("A1:", "issue 61", "job 05") | History, and meaningless once the plan is closed | Name the behaviour; history belongs in the commit message |
| Doc comments that restate the code, tell history, or claim checks the test does not make | They explain nothing, and they mislead about what is protected | A comment that states the behaviour contract, every claim asserted, in agreement with the documentation (`tests.md` §4.2) |
| Tests that pass whatever happens (an assertion that cannot fail, a check that a value exists right after building it) | False confidence | Make the test fail first (Q2) |
| Tests built on a frozen copy of another repository's data | They fail when the copy is refreshed, not when the code breaks | Small fixtures written for the test; the other repository tests its own data |
| A real `sleep`, a real retry delay, or a wall-clock time limit inside a test | Minutes of waiting for nothing, and failures on slow machines | Inject the clock or the sleep; time limits are not assertions |
| A benchmark or a report, gated by an environment variable, living among the tests | It asserts nothing and is never run | A benchmark is a script, not a test (`tests.md` §4.7) |
| A manual check written in a work report "to be done by hand" and never repeated | The behaviour is protected once, by luck | A scenario through the public API (`tests-scenarios.md`); a manual entry only if a person is needed |

### Report

```text
Test review of <change>. Reviewer: <fresh agent | the author, no fresh agent available>.
Read: <files>. Ran: <commands, with exit codes and the tiers and counts>.

Blocking (a failed must):
- <file>::<test>: <Qn or rule>: <what is wrong>. Fix: <the change that fixes it>.

Debt (a failed should):
- <file>::<test>: <Qn or rule>: <what is wrong>. Fix: <...>.

Per test:
| Test | Behaviour (Q1) | Tier | Proven (Q2): how | Findings |

Removed tests:
| Removed test | Now protected by, or "behaviour removed: <where>" | Confirmed by reading |

Not checked: <what this review did not cover, and why>.
```

A test with no finding is listed in "Per test" with its behaviour and its proof; "no finding" is not written without
them.

## Mode "final pass"

1. **Run** `agenttools style links` (D3) and `agenttools style hygiene` (H1–H11). Keep what each read and did not
   decide.
2. **Work through the checklist** over the scope. For an item a command checks, read each finding in context and drop
   the false ones; for an item that needs reading, read the files and say which.

   Tests:
   - **H5** (T10, T15): no issue, job, task or plan-step reference in a permanent test's name or doc comment. The
     language kit's hygiene command finds them; rename to the behaviour and delete the reference.
   - **H6** (T10): no test name over 90 characters (the hygiene command). Shorten names over 70 characters where a shorter
     statement of the behaviour exists (by reading).
   - **H6** (T11): every permanent test module has a module doc comment (the hygiene command). Read each one: it says what
     the feature is for, its rules, its edges, where the documentation describes it, and what is faked.
   - **H11** (T20): every parametrised case has a readable name (the hygiene command).
   - **T12**: every test's summary is one sentence in the product's terms, not the test's steps.
   - **T13**: no name or doc comment claims more than its test asserts.
   - **H10** (L26): no baseline line whose violation is gone (the hygiene command).
   - **L19**: no temporary folder older than its README's expected length, or 30 days.
   - **L30**: every `fate:` line of a temporary folder is filled in.

   Code and documents:
   - **D5**: every source module has a header doc comment of at least one full sentence.
   - **D6**: every public declaration has a doc comment whose first sentence stands alone.
   - **D9**: comments and doc comments agree with the code they describe.
   - **D10**: no issue, job or review number, date or "previously" left in code, names or comments, including the
     author's earlier ones.
   - **C7**: every module-level constant has a comment that says its role.
   - **C11**: no module named `utils` or `helpers` is left; split it by concept.
   - **D2**: the documentation index lists every living document with one line, and lists historical records apart.
3. **Report** grouped by item: the place (`path:line`), what breaks the item, the minimal fix; then what the commands
   did not decide and the files you did not read. An empty list covers only what was read: never call the project
   clean.
4. **Fix only when asked**, one item at a time, as minimal edits (C1); run the commands again and report the counts
   before and after.

## Audit of the suite (L23), every release or every few closed issues

- measure the indicators below and compare them with the last audit;
  - read a sample of recently added tests against Q1–Q10;
  - list the behaviours tested more than once and the dangerous workflows with no test;
  - list the manual checks a machine could now do, because the API has gained what they needed;
  - compare the doc comments of a few feature files with the official documentation of those features, and resolve
    every disagreement (T14);
  - record the result in the issue tracker. Open an issue when an indicator moved the wrong way.

| Indicator | Healthy direction |
| Size of the test code compared with the source | Flat or falling. The test code rarely needs to be bigger than the code it tests |
| Wall time of the fast tier, run serially | Under 30 s |
| Number of hygiene violations (the baseline, skill style-dev-test-cleanup) | Only ever falls |
| Temporary tests: how many, and whether each is linked to an open issue or job | Few, and every one linked |
| Behaviours tested more than once at the same layer (from reviews) | Falls |
| Dangerous workflows with no test (from reviews) | Falls. This matters more than any count |
| Disagreements between test doc comments and the official documentation (from reviews) | Zero. Each one found is resolved (`tests.md` §4.2) |
| Manual checks, and how many of them a machine could do (`tests-scenarios.md` §4) | Falls. Every manual entry needs a person or is a gap |

A falling test count is not a goal either: a suite can lose half its tests and gain protection.

## Do not

- Edit tests or code beyond the temporary edit of a proof (T38), which you restore before reporting, unless asked to fix.
- Accept "the test passes" as proof of Q2.
- Propose a new test for a finding: it becomes a case or an assertion of the owner test (L24, T72).
- Add a baseline line to silence a finding (L26).
- Raise final-pass items in ordinary tasks: they wait for this review.
