"""Enforce the test tiers of the style-kit test policy in a pytest run.

Every test module declares exactly one tier in its module-level ``pytestmark``: ``pytest.mark.unit``,
``pytest.mark.process`` or ``pytest.mark.release``. A module that declares none, or more than one, is a collection
error (H1), whatever ``-m`` selects, so a module cannot drift out of every tier unnoticed. In the ``unit`` tier,
starting a process (``subprocess.Popen``, which ``subprocess.run`` and ``asyncio`` subprocesses use, and
``os.system``), connecting a socket (``socket.socket.connect``, which ``socket.create_connection`` uses) or sleeping
longer than 0.01 s with ``time.sleep`` fails the test with a message that names the tier (H2). At the end of the run
the plugin prints the tiers selected, with the outcome counts of their tests, and the tiers not selected.

Usage and API
-------------
Copy this file to ``tests/conftest.py`` when the project has no top-level conftest. Otherwise copy it to
``tests/conftest_tiers.py`` and load it with ``-p conftest_tiers`` (with ``pythonpath = ["tests"]`` in the pytest
configuration), or add ``from conftest_tiers import *`` to ``tests/conftest.py``. Select a tier with ``-m unit``,
``-m "unit or process"``, and so on; the project's own test commands do that.

Implementation Approach
-----------------------
The tier check replaces pytest's module collector with one that reads ``pytestmark`` after importing the module, so
it runs before ``-m`` deselects anything. The unit guard is an autouse fixture that patches the four entry points for
the duration of each ``unit`` test and restores them afterwards. The guard has blind spots, which a reviewer checks
by hand:

- a ``sleep`` imported by name (``from time import sleep``) before the guard is installed keeps the real function;
- ``asyncio.sleep``, ``threading.Event.wait`` and other waits with a timeout are not patched;
- ``os.spawn*``, ``os.exec*``, ``os.fork``, ``os.posix_spawn`` and ``os.startfile`` are not patched, and neither are
  ``socket.socket.connect_ex`` and sockets opened inside C extensions;
- fixtures of module, class or session scope are set up before the function-scoped guard, so they are not guarded;
- work left running in a thread after the test ends is not guarded.
"""

from __future__ import annotations

import os
import socket
import subprocess
import time

import pytest

# The tiers of the policy, with the text pytest shows for --markers.
TIERS = {
    "unit": "touches only its own process: fakes of every boundary, small temporary files",
    "process": "starts real processes, uses real operating-system objects, loopback servers, real timers",
    "release": "builds, serves or runs the shipped product, or runs another repository's checks against this one",
}

# The names a conftest gets from "from conftest_tiers import *".
__all__ = [
    "pytest_collection_finish",
    "pytest_configure",
    "pytest_pycollect_makemodule",
    "pytest_terminal_summary",
    "unit_tier_guard",
]

# The selected tests, kept for the summary, and whether the summary was printed (the plugin may be loaded twice).
_ITEMS = pytest.StashKey[list]()
_REPORTED = pytest.StashKey[bool]()


def pytest_configure(config):
    """Register the tier markers so that ``--strict-markers`` accepts them."""
    for tier, text in TIERS.items():
        config.addinivalue_line("markers", f"{tier}: {text}")


class TieredModule(pytest.Module):
    """A test module that fails to collect unless it declares exactly one tier (H1)."""

    def collect(self):
        """Collect the module's tests after checking its ``pytestmark``."""
        marks = getattr(self.obj, "pytestmark", [])
        marks = marks if isinstance(marks, (list, tuple)) else [marks]
        tiers = sorted({mark.name for mark in marks if getattr(mark, "name", None) in TIERS})
        if len(tiers) != 1:
            found = "no tier" if not tiers else f"{len(tiers)} tiers ({', '.join(tiers)})"
            raise self.CollectError(
                f"{self.path.name} declares {found}. Every test module declares exactly one tier: "
                f"pytestmark = pytest.mark.<tier>, with <tier> one of {', '.join(TIERS)} (H1)."
            )
        return super().collect()


def pytest_pycollect_makemodule(module_path, parent):
    """Collect every test module with ``TieredModule``; package ``__init__.py`` files are left to pytest."""
    if module_path.name == "__init__.py":
        return None
    return TieredModule.from_parent(parent, path=module_path)


@pytest.fixture(autouse=True)
def unit_tier_guard(request):
    """Make a ``unit`` test fail when it starts a process, connects a socket or sleeps (H2)."""
    if request.node.get_closest_marker("unit") is None:
        yield
        return

    def fail(what):
        pytest.fail(
            f"unit tier: the test tried to {what}. A unit test touches only its own process: "
            "fake the boundary, or move the test to a module of the process tier (H2)."
        )

    def refuse(what):
        return lambda *args, **kwargs: fail(what)

    real_sleep = time.sleep

    def sleep(seconds):
        # Short sleeps (a yield to another thread) are allowed; waiting for real time is not.
        if seconds > 0.01:
            fail(f"sleep for {seconds} s (time.sleep); inject the sleep or the clock instead")
        real_sleep(seconds)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(subprocess.Popen, "__init__", refuse("start a process (subprocess.Popen)"))
        patch.setattr(os, "system", refuse("start a process (os.system)"))
        patch.setattr(socket.socket, "connect", refuse("connect a socket (socket.socket.connect)"))
        patch.setattr(time, "sleep", sleep)
        yield


def pytest_collection_finish(session):
    """Keep the tests selected for this run, after ``-m`` and ``-k`` deselection, for the summary."""
    session.config.stash[_ITEMS] = list(session.items)


def pytest_terminal_summary(terminalreporter, config):
    """Print which tiers ran, with the outcome counts of their tests, and which tiers were not selected."""
    if config.stash.get(_REPORTED, False):
        return
    config.stash[_REPORTED] = True

    # Map every selected test to its tier, then count the outcomes pytest recorded for it.
    tier_of = {}
    for item in config.stash.get(_ITEMS, []):
        tier = next((tier for tier in TIERS if item.get_closest_marker(tier)), None)
        tier_of[item.nodeid] = tier
    counts = {tier: {} for tier in TIERS}
    for outcome in ("passed", "failed", "error", "skipped", "xfailed", "xpassed"):
        for report in terminalreporter.stats.get(outcome, []):
            tier = tier_of.get(getattr(report, "nodeid", None))
            if tier:
                counts[tier][outcome] = counts[tier].get(outcome, 0) + 1

    selected = {tier: sum(1 for value in tier_of.values() if value == tier) for tier in TIERS}
    ran = [
        f"{tier} {selected[tier]} ({', '.join(f'{n} {outcome}' for outcome, n in counts[tier].items()) or 'none run'})"
        for tier in TIERS
        if selected[tier]
    ]
    not_selected = [tier for tier in TIERS if not selected[tier]]
    line = f"tiers selected: {'; '.join(ran) if ran else 'none (no test selected)'}"
    if not_selected:
        line += f"; not selected: {', '.join(not_selected)}"
    terminalreporter.write_line(line)
