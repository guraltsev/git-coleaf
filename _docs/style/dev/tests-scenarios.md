# Tests through the public API, and manual checks

Read this when a test must drive the program through its public API or user interface, check pixels, or replace a
manual check. The general rules of `_docs/style/dev/tests.md` hold here too.

A program with a public API (commands that change state, queries that read it) can be tested the way a user uses it,
without its user interface and without a person. This guide says how, and how checks done by hand become such tests.

## 1. Scenarios

A **scenario** is a test that sets up a state, acts, and asserts, **only through the public API**:

1. *Arrange* with commands: load a document, create objects, put the program in a state.
2. *Act* with commands: the operations a user performs, and advancing time.
3. *Assert* with queries: what the state is, what an object's state is, what the last action returned.

- **T50. Only the public API.** No internal module, no global debug object, no selector in the page, no reading of
  on-screen text. If a scenario needs something the API does not offer, see §3.
- **T51. Written against the API, not the transport.** A scenario receives the API as an argument and waits for every
  call. The same scenario then runs wherever the API is reachable: in process, in a browser driven by a test runner, or
  on a remote device. The transport is chosen by the runner, never by the scenario.
- **T52. Time is advanced explicitly.** A scenario advances simulated time with a step command, never by waiting for
  wall time. Where no step command exists yet, it waits for a condition expressed as a query, bounded by a number of
  steps, and its assertions tolerate the step sizes it cannot control. A fixed sleep is never allowed.
- **T53. Assertions are on state, not on pixels**, unless the pixels are the behaviour (§2).
- **T54. A scenario is the one wiring case** (Q3). The rule itself is tested thoroughly at its owner layer; the
  scenario shows that the rule is reached through the API, end to end. It does not repeat the owner's cases.
- **T55. Scenarios are held to every rule of this document**: name, module doc comment, proof, determinism.

## 2. Pixels

Some behaviours are visual: a view has no gaps, an object does not disappear.

- **T56.** Assert a **robust measure** of the image (the count of pixels of a sentinel colour in a region, whether a
  marker is visible at all), never a byte comparison with a stored image: renderers differ between machines and
  versions.
- **T57.** Put the camera or viewport in a state set by a command, so the image does not depend on input timing.
- **T58.** A comparison with a stored image, or with the image of an older build, is a report
  (`tests-temporary.md`) read by a person, not a test.

## 3. When the API lacks a command or a query

The API is the product's, not the tests'. A missing call is a gap in the product's API, so:

- **T59. Add a real public function**, documented like every other, that takes and returns plain data and makes sense
  to every client (a script, an agent, the user interface), not a hook named after a test.
- **T60. Never add a test-only back door** (a flag that skips validation, a function exported "for tests"). Code marked
  as existing for tests is a hygiene violation (H4).
- **T61.** A query that only exists behind a debug option is not public enough for a scenario: either it is part of
  the API in every build, or the behaviour it reads is not part of the API's contract.
- **T62.** Where the API's design is decided elsewhere (a design document), a new function follows that process; until
  it is agreed, the check stays where it is (manual, or a weaker scenario), recorded as a gap.

## 4. Converting a manual check

Every check done by hand is classified, and moved down this ladder as far as it goes:

| Rung | The check becomes | When |
| --- | --- | --- |
| 1 | A test at the owner layer, in the `unit` tier | The behaviour is decided by code that runs without the user interface |
| 2 | A scenario in process, in the `unit` tier | The behaviour needs the whole program, and the program runs without its user interface |
| 3 | A scenario against the shipped product with its real user interface (a real browser, a real terminal), in the `release` tier | The behaviour needs the real user interface or renderer, but no person |
| 4 | A scenario run on the real device, with a person only to start it (for example, to enter a mode that needs a user gesture) | The device is the behaviour, but the outcome is readable through queries |
| 5 | A `manual_smoke.md` entry | Only a person can judge it: perception, comfort, real input hardware, performance on the target device, elevation prompts |

- **T63. Convert at the lowest rung that proves the behaviour** (Q7). Usually rung 1 covers the rule and one higher
  rung covers the wiring.
- **T64. A manual entry is as small as possible.** It starts from a state that a script sets up, and says exactly what
  the person judges and what counts as a failure. Everything readable is asserted by the script, not by the person.
  Each entry of `tests/manual_smoke.md`:

  ```markdown
  ## M1. <what is judged, as a short statement>

  - Needs: <device, browser, operating system, account>
  - Setup: <the command or URL that puts the program in the starting state>
  - Do: <what the person does, step by step>
  - Judge: <what the person looks for>
  - Fails when: <what counts as a failure>
  - Why manual: <what no machine can observe here>

  Runs: | Date | Device and version | Commit | Result |
  ```
- **T65. Converting removes the manual check in the same change**, from every list it appears in (checklists, work
  reports). One behaviour has one home.
- **T66. A check that waits on a missing API function is recorded as a gap** with the function it needs, not dropped.
- **T67. A stale check** (its behaviour no longer exists) is deleted, not converted.

