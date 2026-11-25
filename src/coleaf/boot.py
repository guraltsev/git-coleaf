"""Starting the programs from the checkout: its environment .venv, install and uninstall. Standard library only."""

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from coleaf import upstream

ROOT = Path(__file__).resolve().parents[2]
WINDOWS = os.name == "nt"
VENV_PYTHON = ROOT / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
PROGRAMS = {"git-coleaf": ROOT / "git-coleaf", "git-remote-coleaf": ROOT / "bin" / "git-remote-coleaf"}
MARK = "git-coleaf shim"
CHECKED = "COLEAF_UPSTREAM_CHECKED"  # for the install that --ff runs with the code it pulled


def fail(message):
    sys.exit("git-coleaf: " + message)


def in_environment(script):
    """Run the script again with the Python of .venv, if there is one and this is not it."""
    if not VENV_PYTHON.is_file() or os.environ.get("COLEAF_IN_VENV") == "1":
        os.environ.pop("COLEAF_IN_VENV", None)
        return
    environment = {**os.environ, "COLEAF_IN_VENV": "1"}
    command = [str(VENV_PYTHON), str(script), *sys.argv[1:]]
    if WINDOWS:
        sys.exit(subprocess.run(command, env=environment, check=False).returncode)
    os.execve(command[0], command, environment)


def start(script, module):
    """Run `coleaf.<module>.main`."""
    in_environment(script)
    try:
        import importlib

        main = importlib.import_module("coleaf." + module).main
    except ImportError as exc:
        fail(f"{exc}. Run: {ROOT / 'git-coleaf'} install")
    sys.exit(main(sys.argv))


def is_ours(path, target):
    if path.is_symlink():
        return path.resolve() == target
    return path.is_file() and MARK in path.read_text(encoding="utf-8", errors="replace")


def links():
    """Return (file in the PATH folder, program) pairs."""
    folder = Path.home() / ".local" / "bin"
    pairs = [(folder / name, target) for name, target in PROGRAMS.items()]
    if WINDOWS:
        pairs += [(folder / (name + ".cmd"), target) for name, target in PROGRAMS.items()]
    return pairs


def has_requirements(python):
    """Return whether this Python has what git-coleaf needs (and is new enough)."""
    test = "import sys, requests, bs4; sys.exit(sys.version_info < (3, 11))"
    return subprocess.run([python, "-c", test], capture_output=True, check=False).returncode == 0


def environment_commands():
    """Return the commands that make .venv; none if the Python that the programs are started with suffices."""
    if has_requirements(sys.executable if WINDOWS else shutil.which("python3") or sys.executable):
        return []
    requirements, venv = str(ROOT / "requirements.txt"), str(ROOT / ".venv")
    if shutil.which("uv"):
        return [
            ["uv", "venv", "--clear", venv],
            ["uv", "pip", "install", "--python", str(VENV_PYTHON), "-r", requirements],
        ]
    if sys.version_info < (3, 11):  # noqa: UP036  (this is run directly)
        fail("needs Python 3.11 or later.")
    return [
        [sys.executable, "-m", "venv", "--clear", venv],
        [str(VENV_PYTHON), "-m", "pip", "install", "-r", requirements],
    ]


def install(yes, ff=False):
    """Install from the checkout. Its upstream is asked first: with ff, newer commits are pulled (fast-forward only)
    and the pulled version installs; without, what is newer is said afterwards."""
    if os.environ.pop(CHECKED, None) == "1":
        install_as_it_is(yes)
        return
    status = upstream.check(ROOT)
    if ff:
        try:
            pulled = upstream.pull_ff(ROOT, status)
        except upstream.UpstreamError as exc:
            print(exc, file=sys.stderr)
            sys.exit(1)
        if pulled:
            print(f"Pulled {status.behind} commit(s) of {status.upstream}; installing that version.", flush=True)
            command = [sys.executable, str(ROOT / "git-coleaf"), "install", *(["--yes"] if yes else [])]
            environment = {**os.environ, CHECKED: "1"}
            if WINDOWS:
                sys.exit(subprocess.run(command, env=environment, check=False).returncode)
            os.execve(command[0], command, environment)
    install_as_it_is(yes)
    for line in upstream.hint(ROOT, status, str(ROOT / "git-coleaf")):
        print(line, file=sys.stderr)


def install_as_it_is(yes):
    for path, target in links():
        if os.path.lexists(path) and not is_ours(path, target):
            fail(f"{path} exists and is not ours; remove it first.")
    commands = environment_commands()
    if commands:
        print("This will run (requests and beautifulsoup4 are missing; or install them with your system's packages):")
        for command in commands:
            print("  " + subprocess.list2cmdline(command))
    elif (ROOT / ".venv").is_dir():
        print(f"This will remove {ROOT / '.venv'}, which is not needed: your Python has requests and beautifulsoup4.")
    print("This will put git-coleaf and git-remote-coleaf into", links()[0][0].parent)
    if not yes:
        try:
            answer = input("Go ahead? [y/N] ")
        except EOFError:
            answer = ""
        if answer.strip().lower() not in ("y", "yes"):
            fail("nothing was changed.")
    for command in commands:
        if subprocess.run(command, check=False).returncode != 0:
            fail("that command failed; run install again.")
    if not commands and (ROOT / ".venv").is_dir():
        shutil.rmtree(ROOT / ".venv")
    python = VENV_PYTHON if commands else Path(sys.executable)
    for path, target in links():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        if not WINDOWS:
            path.symlink_to(target)
        elif path.suffix == ".cmd":
            path.write_text(f'@rem {MARK}\n@"{python}" "{target}" %*\n', encoding="utf-8")
        else:  # git for Windows runs this with its sh
            words = f"{shlex.quote(python.as_posix())} {shlex.quote(target.as_posix())}"
            path.write_text(f'#!/bin/sh\n# {MARK}\nexec {words} "$@"\n', encoding="utf-8", newline="\n")
    if str(links()[0][0].parent) not in os.environ.get("PATH", "").split(os.pathsep):
        print(f"Note: {links()[0][0].parent} is not on PATH.")
    print("Installed. Next: git coleaf login")


def uninstall():
    for path, target in links():
        if os.path.lexists(path) and is_ours(path, target):
            path.unlink()
            print("removed", path)
    if (ROOT / ".venv").is_dir():
        shutil.rmtree(ROOT / ".venv")
        print("removed", ROOT / ".venv")
