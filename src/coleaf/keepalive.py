"""Keeping the logins alive while you work with Overleaf, with as few requests as possible.

At most one page is loaded per login and day: none if you used the login yourself in the last day, none once you have
not used it for two weeks (it may then expire), and none after it has expired until you log in again.

The schedule is a systemd user timer on Linux and the Task Scheduler on Windows. Both catch up on a run that was missed because the
computer was off. Elsewhere, run `git coleaf keepalive run` daily with what the system has.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from coleaf import logins

NAME = "git-coleaf-keepalive"
WINDOWS_NAME = "git-coleaf keepalive"
RECENT = 20 * 3600  # seconds; used that recently, a login needs nothing
PAUSE_AFTER = 14 * 24 * 3600  # seconds without a use of yours
SERVICE = """\
# Written by "git coleaf keepalive on"; "git coleaf keepalive off" removes it.
[Unit]
Description=Keep the Overleaf logins of git-coleaf alive
StartLimitIntervalSec=12h
StartLimitBurst=3

[Service]
Type=oneshot
{environment}ExecStart={command}
# No network yet, or Overleaf is down: try again, twice at most. Status 4 means that only a new login helps.
Restart=on-failure
RestartSec=2h
RestartPreventExitStatus=4
"""
TIMER = """\
# Written by "git coleaf keepalive on"; "git coleaf keepalive off" removes it.
[Unit]
Description=Keep the Overleaf logins of git-coleaf alive

[Timer]
OnCalendar=*-*-* {at}:00
RandomizedDelaySec=10min
Persistent=true

[Install]
WantedBy=timers.target
"""
TASK = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers><CalendarTrigger>
    <StartBoundary>2026-01-01T{at}:00</StartBoundary>
    <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>
  </CalendarTrigger></Triggers>
  <Settings>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
  </Settings>
  <Actions><Exec><Command>{program}</Command><Arguments>{arguments}</Arguments></Exec></Actions>
</Task>
"""


class ScheduleError(Exception):
    """The schedule could not be changed."""


# --- the daily run ---------------------------------------------------------------------------------------------------


def state_path():
    return logins.data_dir() / "keepalive.json"


def run(refresh, report):
    """Use each known login that needs it; return the results ("ok", "recently used", "paused", "expired", "error").

    `refresh(path)` returns whether the login is still valid, and raises if that cannot be found out. The first time
    one is found expired, a desktop notification says so.
    """
    before = logins.read_json(state_path(), {})
    results = {}
    newly_expired = []
    for path in logins.known():
        result = skipped(path, before.get(str(path), {}))
        try:
            result = result or ("ok" if refresh(path) else "expired")
        except Exception as exc:
            result = f"error: {exc}"
        results[str(path)] = result
        report(f"{path}: {result}")
        if result == "expired" and before.get(str(path), {}).get("result") != "expired":
            newly_expired.append("git coleaf login" if path == logins.global_path() else f"login of {path}")
    now = datetime.now().astimezone().isoformat()
    logins.write_json(state_path(), {p: {"when": now, "result": r} for p, r in results.items()})
    if newly_expired:
        notify("Expired, log in again: " + ", ".join(newly_expired))
    return results


def skipped(path, last):
    """Return why a login is left alone now, or None."""
    now, used, saved = time.time(), logins.last_use(path), path.stat().st_mtime
    if last.get("result") == "expired" and max(used, saved) < datetime.fromisoformat(last["when"]).timestamp():
        return "expired"
    if now - used < RECENT:
        return "recently used"
    if now - max(used, 0 if used else saved) > PAUSE_AFTER:
        return "paused"
    return None


def notify(text):
    """Show a desktop notification where that is possible; never fail."""
    if shutil.which("notify-send"):
        try:
            subprocess.run(
                ["notify-send", "--app-name=git-coleaf", "Overleaf", text], capture_output=True, timeout=5, check=False
            )
        except (OSError, subprocess.SubprocessError):
            pass


# --- the schedule ----------------------------------------------------------------------------------------------------


def command():
    """Return the command the schedule runs."""
    launcher = Path(__file__).resolve().parents[2] / "git-coleaf"
    if sys.platform == "win32":
        launcher = launcher.with_suffix(".cmd")
    return [str(launcher), "keepalive", "run"]


def call(args, **kwargs):
    return subprocess.run(args, capture_output=True, text=True, check=False, **kwargs)


def must(args, **kwargs):
    done = call(args, **kwargs)
    if done.returncode != 0:
        raise ScheduleError(f"{args[0]} failed: {(done.stderr or done.stdout).strip()}")


def unit(suffix):
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "systemd" / "user" / (NAME + suffix)


def has_systemd():
    """Return whether this user has a systemd manager to talk to."""
    return (
        sys.platform == "linux"
        and shutil.which("systemctl") is not None
        and call(["systemctl", "--user", "show-environment"]).returncode == 0
    )


def quote_unit(word):
    """Quote one word for a unit file."""
    word = word.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
    return f'"{word}"'


def turn_on(at):
    """Write the schedule, replacing an earlier one; return what it is."""
    if sys.platform == "win32":
        program, *arguments = command()
        text = TASK.format(at=at, program=escape(program), arguments=escape(subprocess.list2cmdline(arguments)))
        fd, name = tempfile.mkstemp(suffix=".xml")
        try:
            with os.fdopen(fd, "w", encoding="utf-16") as f:
                f.write(text)
            must(["schtasks", "/Create", "/TN", WINDOWS_NAME, "/XML", name, "/F"])
        finally:
            os.unlink(name)
        return "Task Scheduler"
    if not has_systemd():
        raise ScheduleError(
            "this needs a systemd user manager, or Windows. Run `git coleaf keepalive run` daily by other means."
        )
    environment = ""
    if os.environ.get("XDG_STATE_HOME"):
        environment = "Environment={}\n".format(quote_unit("XDG_STATE_HOME=" + os.environ["XDG_STATE_HOME"]))
    unit(".service").parent.mkdir(parents=True, exist_ok=True)
    unit(".service").write_text(
        SERVICE.format(
            environment=environment, command=" ".join(quote_unit(word).replace("$", "$$") for word in command())
        ),
        encoding="utf-8",
    )
    unit(".timer").write_text(TIMER.format(at=at), encoding="utf-8")
    must(["systemctl", "--user", "daemon-reload"])
    must(["systemctl", "--user", "enable", "--now", NAME + ".timer"])
    must(["systemctl", "--user", "restart", NAME + ".timer"])  # an earlier one may have another time
    return "systemd timer " + NAME


def turn_off():
    """Remove the schedule; return whether there was one."""
    if sys.platform == "win32":
        if call(["schtasks", "/Query", "/TN", WINDOWS_NAME]).returncode != 0:
            return False
        must(["schtasks", "/Delete", "/TN", WINDOWS_NAME, "/F"])
        return True
    found = False
    if unit(".timer").exists() or unit(".service").exists():
        found = True
        if has_systemd():
            must(["systemctl", "--user", "disable", "--now", NAME + ".timer"])
        unit(".timer").unlink(missing_ok=True)
        unit(".service").unlink(missing_ok=True)
        if has_systemd():
            call(["systemctl", "--user", "daemon-reload"])
    return found


def schedule():
    """Return a description of the schedule, or None if there is none."""
    if sys.platform == "win32":
        done = call(["schtasks", "/Query", "/TN", WINDOWS_NAME])
        return "Task Scheduler" if done.returncode == 0 else None
    if unit(".timer").exists():
        if has_systemd():
            if call(["systemctl", "--user", "is-active", NAME + ".timer"]).returncode != 0:
                return "systemd timer " + NAME + " (NOT running; run: git coleaf keepalive on)"
            done = call(["systemctl", "--user", "show", NAME + ".timer", "-p", "NextElapseUSecRealtime", "--value"])
            return f"systemd timer {NAME}, next run {done.stdout.strip()}"
        return "systemd timer " + NAME
    return None
