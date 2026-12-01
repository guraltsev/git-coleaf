# Python tests (pytest)

Read this, together with `_docs/style/dev/tests.md`, before writing, changing or removing a Python test. It binds
the dev kit's test rules to pytest and does not repeat them.

## Tiers

**PT1. Every test module declares one tier** (T45, H1). The tiers are the markers `unit`, `process` and `release`:

```python
pytestmark = pytest.mark.unit
```

The declaration is the module-level `pytestmark`, not a mark on single tests or classes, so a module's tier is visible
at its top and cannot be mixed. A module whose tests need two tiers is two modules.

**PT6. The tier plugin enforces the tiers.** Copy `_docs/style/python/conftest_tiers.py` into the
suite: as `tests/conftest.py` when there is none, or as `tests/conftest_tiers.py` loaded with `-p conftest_tiers`
(and `pythonpath = ["tests"]` in the pytest configuration) or with `from conftest_tiers import *` in
`tests/conftest.py`. The plugin:

- registers the three markers;
- makes a module without exactly one tier a collection error (H1), whatever `-m` selects;
- in the `unit` tier, fails a test that starts a process (`subprocess.Popen`, so also `subprocess.run`, and
  `os.system`), connects a socket (`socket.socket.connect`, so also `socket.create_connection`) or calls `time.sleep`
  for more than 0.01 s, with a message naming the tier (H2);
- prints, at the end, the tiers selected with the outcome counts of their tests, and the tiers not selected.

**PT7. Review what the guard cannot see** (T46). Its blind spots, listed in the plugin's docstring: a `sleep` imported
by name (`from time import sleep`) before the guard is installed; `asyncio.sleep` and other waits with a timeout;
`os.spawn*`, `os.exec*`, `os.fork`, `os.posix_spawn`, `os.startfile`, `socket.connect_ex` and sockets opened in C
extensions; fixtures of module, class or session scope, which are set up before the guard; work left running in a
thread. A reviewer checks these by reading.

**PT8. Select tiers with `-m`**, through the project's commands: `-m unit`, `-m "unit or process"`, no
`-m` for every tier. Report the plugin's summary line, which names the tiers that ran (T48).

## Layout and names

**PT9. The suite's files:**

```text
tests/
  conftest.py            suite-wide fixtures, the tier plugin, autouse setup every test needs (T18)
  support/               helpers that are not fixtures, a package imported as `support` (pythonpath = ["tests"])
  fixtures/<area>/       data files, small and written for the tests
  <area>/
    conftest.py          the area's shared fixtures (T16)
    test_<feature>.py    one module per feature (T3)
  _conditional/<name>/   README.md and test modules (dev tests-temporary.md)
  _temp/<ref>/           README.md and test modules (dev tests-temporary.md)
  manual_smoke.md
```

- An autouse fixture lives only in the top `conftest.py`. A fixture used by one area lives in that area's
  `conftest.py`; a fixture used by one module lives in that module.
- A test module never imports another test module or a `conftest.py` (T6, H3). Shared code goes into a `conftest.py`
  as a fixture, or into `support/`.
- Names of feature files say what a user or caller sees: `test_install.py`, `test_checksum.py`, `test_launchers.py`.
  Never `test_issue_42.py`, `test_cases.py`, `test_hardening.py` (T4).
- A test function's name is `test_` followed by the behaviour, present tense, in at most 90 characters including the
  prefix (T10, H6): `test_an_update_keeps_the_previous_version_until_the_new_one_works`. A class `TestInstall` may
  group the tests of one subject when the full name then reads better; it holds no setup of its own.

## Docstrings of tests

**PT2. Every test module and every test has a docstring**. They follow T11–T15 and the summary rule of
DS1.

- The module docstring describes the feature as its user or caller sees it: what it is for, its rules and guarantees,
  its edges and failures, the section of the documentation that describes it, and, in a last short paragraph, what the
  tests fake.
- A test's docstring starts with one sentence that states the behaviour in the product's terms; a paragraph follows
  when the behaviour needs it. The docstrings use no NumPy sections.

```python
"""Installing a package copies its files into the root and records a receipt.

An install either completes or leaves the root as it was: ... The tests use the
in-memory system fake and real temporary folders.
"""

import pytest

pytestmark = pytest.mark.unit


def test_a_failed_install_leaves_the_previous_version_in_place(tmp_path, fake_system):
    """A failure while copying keeps the version that was installed before.

    The user can go on working with the old version and retry; nothing half-copied
    is ever started.
    """
```

## Parametrisation

**PT3. Every case has a readable id**, written for a person reading the test report (T20, H11):

```python
@pytest.mark.parametrize(
    "name",
    [
        pytest.param("ab..cd", id="two dots in a row"),
        pytest.param("-abc", id="leading hyphen"),
    ],
)
```

or `ids=[...]` with one id per case. One case per class of input (T19); an `if` on the parameter means two tests
(T21).

## Fakes, patches and files

- **PT4. Never patch the project's own code**. The hygiene command finds `mock.patch`, `mocker.patch`,
  `mocker.spy`, `patch.object` and `monkeypatch.setattr` whose target is the project's code, and imports of its
  `_private` names (H4). The project's packages are those in `[python] packages` of `.agents/style.d/config.toml`, or the packages and
  modules in `src/`. A name the product exports only for tests (T60) is found by review, not by the command.
- **PT10. `monkeypatch` is for boundaries:** `setenv` and `delenv` for environment variables, `chdir` for the current
  directory, `setattr` on a module of the standard library or a third-party package that is a real boundary (the
  network, the clock, processes). A fake of a project boundary is injected, not patched in (T23, T26).
- **PT5. Files go under `tmp_path`**, or `tmp_path_factory` for a fixture of module or session scope. A
  fake that writes files writes only below the folder it is given.
- **PT11. Expensive read-only setup is a fixture of module or session scope** (T34): `@pytest.fixture(scope="module")`.
  Use it only when no test changes what it returns.

## Skips and gates

**PT12. No `skip`, `skipif`, `importorskip`, `pytest.skip()` or environment gate outside `_temp/`** (H9). A test that
needs a person is a `manual_smoke.md` entry (T9); a test that needs a condition that will end is a conditional test; a
benchmark is a script (T35); a test that needs another tier is a module of that tier. A missing optional dependency
is a fact of the environment the project's commands set up, not a reason to skip.

## Temporary reports

**PT13. A report module in `_temp/<ref>/` is named `report_<name>.py`**, so pytest's default collection (`test_*.py`)
leaves it out of every normal run. It declares a tier like any module. Run it by its path, with output shown:
`pytest tests/_temp/<ref>/report_<name>.py -s` (L16).

## The hygiene command

**PT14. `agenttools style hygiene` checks what can be read from the code**: H1, H3, H4, H5, H6, H9 and H11, and runs the
dev kit's H7, H8 and H10 with the same baseline. H2 is checked at run time by the tier plugin. Wire the command into
the command that runs the `process` tier, so that it runs before a change is called done. It parses the
files without importing them; it reads permanent tests (outside `_temp/`) for every rule, and temporary tests for H1
and H3 only (L17).
