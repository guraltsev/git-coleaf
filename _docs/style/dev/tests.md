# Tests

Read this before writing, changing or removing a test. What a good test is, where it goes, which tier runs it.
Tests that drive the program through its public API or user interface, and manual checks, are in
`_docs/style/dev/tests-scenarios.md`. A language kit binds the rules to its framework (for Python,
`_docs/style/python/tests.md`).

## 1. Purpose

A test suite exists to tell you, quickly and truthfully, when a change breaks something a user or caller relies on.
Every test costs something every time it runs, and again every time someone (a person or an agent) has to read it,
keep it consistent or change it. So a test must earn its place, and **fewer, better tests beat many narrow ones**.
Coverage, the test count and how long a test is are not goals.

A check a person repeats by hand becomes an automated test wherever a machine can observe the behaviour
(`tests-scenarios.md`).

## 2. The test of a test

A test is accepted only if every **must** holds; a failed **must** is a blocking defect. A failed **should** is debt:
do not add to it.

| #  | Question | Level |
| --- | :--- | --- |
| Q1 | **Behaviour.** Can you say in one sentence, in words a user or caller would understand, what is broken when this test fails? | must |
| Q2 | **Proven.** Did the test fail on code without the behaviour it protects, and pass with it? Both runs were seen. | must |
| Q3 | **Owner.** Is this the layer that decides the rule? If not, is it the *one* case that shows the rule is wired in here? | must |
| Q4 | **Unique.** Is it the only test that fails for exactly this reason? | must |
| Q5 | **Robust.** Would it still pass after a refactor that keeps the behaviour? (It uses public entry points and fakes only real boundaries.) | must |
| Q6 | **Deterministic.** Does it give the same result on every run, on every machine, in any order? (No real network, no real clock, no timing races, no unseeded randomness.) | must |
| Q7  | **Cheap.** Does it run in the lowest tier that can prove the behaviour (§5), and do no more work than the behaviour needs (§4.7)? | should |
| Q8  | **Current.** Does it describe what the product does now, not what an old version did or which issue added it? | should |
| Q9  | **Documented.** Does the name state the behaviour? Does its doc comment explain it in the product's terms, assert everything it claims, and agree with the official documentation (§4.2)? | should |
| Q10 | **Readable.** Is the body short enough to check at a glance, with the action and the assertion visible? | should |

## 3. Where tests live

```text
tests/
  support/               helpers shared by several areas (builders, boundary fakes, the scenario runner); never tests
  fixtures/<area>/       data and builders, small and written for the tests
  <area>/                one folder per real boundary of the code (a package, a layer, or a program)
    <feature> test file  one file per feature of that area
  _conditional/<name>/   tests that last while a stated condition holds (tests-temporary.md)
  _temp/<ref>/           temporary tests, each folder linked to an open issue or job (tests-temporary.md)
  manual_smoke.md        checks that only a person on a real device can do (tests-scenarios.md)
```

The language kit names the test files and the shared setup files (for pytest: `test_<feature>.py` and `conftest.py`).

- **T1. An area is one real boundary of the code:** a package, a layer, or a program, that has its own responsibility.
  - Areas mirror those boundaries, so the tests of a piece of code are found where the code is, and a change to one
    package touches one test area.
  - A boundary that exists only in the tests (a "kind" of test such as contract, regression, or hardening) is not an
    area. Keep the areas few.
  - If no area fits some code, that says something about the code's structure. Raise it; do not invent an area.
- **T2. Tests follow the code.** When code moves to another area, its tests move with it in the same change, not
  before.
- **T3. A feature file is one behaviour of its area**, usually one module. Name it after what a user or caller sees,
  or after the module it tests.
- **T4. Never name an area or a file after history:** an issue, a task, a review round, or a kind of hardening
  (`*_cases`, `*_security`, `*_hardening`, `*_issue_42`).
- **T5. A new test goes into the existing file of its feature**. The reason for a new file is that no
  existing file fits; say it in the report.
- **T6. Test modules never import from each other** (H3). Shared code goes into `support/`, `fixtures/<area>/` or the
  framework's shared setup file.
- **T7. Support code is not tested for its own sake.** A precondition of a generator or builder is an assertion inside
  it, not a test file beside it.
- **T8. Fixture data belongs to the repository that owns it.** Never copy another repository's real data into this
  one's tests. If the two must agree, that check runs in the other repository, or in the release tier against a real
  checkout of it.
- **T9. Tests that need a person go into `manual_smoke.md`** as numbered entries, not into skipped tests, and not into
  work reports.

## 4. Writing a test

### 4.1 Names

**T10.** A test name is a statement of behaviour, in the present tense: `keeps the previous version until the new one
works`. Where the framework groups tests, the group names the subject, so the full name reads as a sentence. Aim for
under 70 characters, and do not go over 90 (H6). It names no issue, task, plan step or version (H5).

### 4.2 Doc comments: the tests document the behaviour

Test doc comments are a specification of the product that a machine checks: read together, the names and doc comments
of a feature file are enough to rebuild the user documentation of that feature.

- **T11. A module doc comment**, at the top of every test file (H6), describes the feature as its user or caller sees
  it:
  - what the feature is for;
  - the rules it follows and the guarantees it gives;
  - what happens at the edges and on failure;
  - where the official documentation describes it (a link to the section);
  - in a last short paragraph, what the tests replace with fakes, if that is not obvious.
- **T12. A test's summary is one sentence:** the first sentence of its doc comment, or its name where the language
  binding does not ask for a doc comment on every test. More follows when the behaviour needs it: the situation, what
  the user sees, and why it matters. It explains the behaviour in the product's terms, not the test's steps.
- **T13. Every claim is asserted.**
  - A test's name and doc comment claim nothing its test does not check.
  - A module doc comment claims nothing its file's tests do not check.
  - A rule that is documented but not tested is a gap: write the test, or move the sentence to the documentation.
- **T14. A doc comment agrees with the official documentation.** When they disagree, one of them is outdated. Find
  out which from the product's actual behaviour:
  - the product does what the test says: fix the documentation;
  - the product does what the documentation says: fix the test;
  - the product does neither: it is a bug, so report it.

  Never leave a disagreement in place. Drift between the two is the signal this rule exists for.
- **T15. What a doc comment never contains:**
  - how the code works internally;
  - a line-by-line restatement of the assertions;
  - history: the issue, decision, task or review that added the test, or what an old version did. Those belong in
    the commit message.

### 4.3 Fixtures and helpers

- **T16.** One fixture for one kind of world, defined once (in `fixtures/<area>/`, `support/` or the area's shared
  setup file). Do not copy it into each file.
- **T17.** A helper may hide setup, but never the behaviour under test: the action and the assertion stay visible in
  the test.
- **T18.** Setup that every test needs (a seed, the guard of the tier) is installed once, by the runner's top-level
  setup file. Nothing else repeats it.

### 4.4 Parametrisation

- **T19.** Parametrise over **classes** of input, not over instances of one class. Ten spellings of the same mistake
  are one case. A long list of hostile inputs is allowed only where each entry is a distinct attack, and then each one
  says which.
- **T20.** Every case has a readable name (H11).
- **T21.** If a parametrised test needs an `if` on its parameter, it is two tests.
- **T22.** Running a rule over every bundled example is a test of the examples, not of the rule. Do it once, in the
  examples' own test, and give the rule one small case per class.

### 4.5 Fakes and mocking

- **T23. Fake only real boundaries**. Missing devices are those the test machine does not have (a GPU, a
  headset, a controller).
- **T24. Do not mock, patch or spy on the project's own functions**. If a test can only observe something
  through a private function, the behaviour is either not observable (then document it, do not test it) or the design
  needs a seam: an injected dependency, or a public query (`tests-scenarios.md`, T59).
- **T25.** An injected callback recorded by the test is not a mock of the project: it is the test standing in for the
  caller.
- **T26.** Prefer one fake of a boundary, shared by every test, to a fake per test. Test the fake against the real
  thing once (a contract test, in the tier the real thing needs), so the two cannot drift. A fake writes only below the
  test's temporary folder, never relative to the current directory.

### 4.6 Assertions

- **T27. Assert outcomes, not internals**. The outcome is what a user or caller sees: the returned value,
  the state a query reports, the output, the files on disk, the exit code, the error message a person reads.
- **T28.** A user-visible message is asserted by its essential words, not byte for byte, unless the exact text is the
  contract (a machine-readable format, a documented message).
- **T29.** Numbers are compared with the tolerance the product itself documents, never with one invented for the test.
- **T30.** Every assertion must be able to fail. Read it again after the test has failed once.

### 4.7 Cost

- **T31. Do the least work that proves the behaviour.** Use the smallest fixture that shows the rule: two packages,
  not a copy of a hundred; depth 3, not depth 10, unless depth is the behaviour. Build only what the test reads.
- **T32. Never wait for real time.** Inject the clock and the sleep. A retry delay or a timeout under test is a
  parameter set to zero.
- **T33. Start a process only where the process is the behaviour.** Many cases that only need the logic go through
  one process, or none.
- **T34. Share expensive setup that is read-only** (a built archive, a parsed document) at file or session scope.
  Share it only when no test changes it and no test depends on another's order.
- **T35. Performance is not asserted in a test.** A benchmark that measures time, allocations or work counts is a
  script with its own command, run on purpose and read by a person. A budget that must hold is checked in the release
  tier or by a person on the target device, never by a wall-clock assertion in the fast tier.

### 4.8 Proof, and regression tests

- **T37. Prove a new test fails first**. Say in the report which run failed and with what message. A
  failure for another reason (an import error, a typo in the test) proves nothing.
- **T38.** A test that is rewritten or promoted (during a clean-up) is proven by breaking the behaviour it protects on
  purpose (a temporary edit of the code under test), seeing it fail with a message that names the behaviour, and
  restoring the code. Record the edit in the work's report.
- **T39.** A bug fix comes with a test that failed before the fix. But first look for the **existing test of that
  behaviour**. Usually it should gain a case or an assertion, not a sibling. The test describes the behaviour, not the
  bug: name it after what must hold, not after what went wrong or who found it.

### 4.9 Mathematical behaviour and property tests

Where the behaviour is mathematics, the test states it as mathematics.

- **T40. State the property, not an example of it.** "Applying a transform and then its inverse is the identity",
  "composition is associative", "the filter never removes an element the query can reach". A property checked over
  generated inputs replaces many hand-picked examples; keep an example only when it shows something the property does
  not (a documented edge case, a known hard configuration).
- **T41. The doc comment names the property** in the product's mathematical terms and links the section of the
  mathematical documentation that states it.
- **T42. Generators state their domain.** A property that fails on a degenerate set (collinear points, a zero vector)
  excludes that set in the generator, and the doc comment says why it is excluded. Generators assert their own
  preconditions.
- **T43. Properties are deterministic in the suite** (Q6): they run with a fixed seed. Exploration with random seeds is
  done on purpose, outside the suite; a counterexample it finds becomes an example case or a fixed input of the
  property.
- **T44. The number of runs is chosen for cost** (§4.7): enough to cover the classes the generator produces, not as
  many as the time allows.

## 5. Tiers

A tier is defined by **what a test touches**, never by how long it happens to take. So a test's tier can be checked by
a machine, and a test cannot drift into the wrong tier unnoticed.

| Tier | What a test in it may touch | Runs |
| --- | --- | --- |
| `unit` | Only the process itself: fakes of every boundary, small temporary files, read-only files of the repository. No child process, real sleep, network, or system-wide state | While working, as often as it helps; always when a task is complete |
| `process` | Real child processes, real operating-system objects (under names made for the test), loopback servers and sockets, real timers | Before saying a change is done |
| `release` | Builds, serves or runs the shipped product, or runs another repository's checks against this one | Before a commit to the main branch, a merge, a push or a release; after changing the build, install or update path |
| manual | A person on a real device | Before a release, as `manual_smoke.md` lists |

The commands that run each tier are in the project's instructions; ask if they are not.

- **T45. Every test module declares its tier**. A module without a tier is an error (H1), and so is a
  module with two.
- **T46. The `unit` tier is guarded**. Starting a process, sleeping or opening a socket in a `unit` test
  fails it with a message naming the tier (H2). The language kit's guard says what it patches and what it cannot see;
  review its blind spots by hand.
- **T47. Speed is a design concern, not a run-time check** (§4.7): no test fails for being slow.
- **T48. Report which tiers ran and their counts** (R1). A tier that was not run is named as not run, with
  the reason.
- **T49. Parallel runs are allowed, as a convenience.** They are never the reason a tier is fast: its time is measured
  serially.

## 6. Testing work done by agents

Agents add tests easily, almost never remove them, and test whatever they just touched. These rules counter that:

- **T68. Search before adding**. The user-visible words are the message, the option name, the command or
  the documented term, which survive a rename of the code.
- **T69. Start from the behaviour contract, not the implementation**. The contract is the documentation, the
  doc comment of the public entry point, or the task. Where none of them says what should happen, ask; do not decide by
  reading what the code happens to do.
- **T70. Do not record manual checks in reports.** A check the work needs is a scenario (`tests-scenarios.md`), or a `manual_smoke.md`
  entry that the work adds.
- **T71. Report what you added and what you removed** (R1). For each removed test, name the test that now
  protects its behaviour, or say the behaviour was retired.
- **T72. A finding from a review round is a case for the owner test,** not a new test named after the round.

## 7. Changing and removing tests

- **L2. Changing behaviour:** update the owner test of that behaviour. Do not add a second test beside it.
- **L3. Removing code removes its tests**, fixtures and helpers, in the same change; a test of code that no longer
  exists is retired, never "kept just in case".
- **L4. Moving code:** its tests move with it (T2).
- Temporary tests (`tests/_temp/<ref>/`) and conditional tests (`tests/_conditional/<name>/`) have rules of their own:
  read `_docs/style/dev/tests-temporary.md` before creating or changing either.
