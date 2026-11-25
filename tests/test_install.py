"""install and install --ff from a clone of a temporary upstream; the programs go into a temporary home."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=False)


def git(*args, cwd):
    done = run("git", *args, cwd=cwd)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def test_install_says_what_is_newer_and_ff_installs_it(home, tmp_path):
    python3 = home / "bin" / "python3"  # has requests and bs4: no .venv, no network
    python3.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    python3.chmod(0o755)
    up, checkout = tmp_path / "up", tmp_path / "checkout"
    for name in run("git", "ls-files", "--cached", "--others", "--exclude-standard", cwd=ROOT).stdout.splitlines():
        if (ROOT / name).is_file():
            (up / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, up / name)
    git("init", "-q", "-b", "main", cwd=up)
    git("add", "-A", cwd=up)
    git("commit", "-qm", "one", cwd=up)
    git("clone", "-q", str(up), str(checkout), cwd=tmp_path)
    program, installed = str(checkout / "git-coleaf"), home / ".local" / "bin" / "git-coleaf"

    done = run(sys.executable, program, "install", "--yes", cwd=tmp_path)
    assert done.returncode == 0 and "Installed." in done.stdout and done.stderr == "", done.stdout + done.stderr
    assert installed.resolve() == checkout / "git-coleaf"

    boot = up / "src/coleaf/boot.py"
    boot.write_text(boot.read_text().replace("Installed. Next", "Installed the new one. Next"))
    git("commit", "-qam", "A new message", cwd=up)
    done = run(sys.executable, program, "install", "--yes", cwd=tmp_path)
    assert done.returncode == 0 and "Installed. Next" in done.stdout
    assert "warning: origin/main has 1 newer commit(s)" in done.stderr and "  A new message" in done.stderr
    assert f"{program} install --ff" in done.stderr
    assert git("rev-parse", "HEAD", cwd=checkout) != git("rev-parse", "HEAD", cwd=up)

    done = run(sys.executable, program, "install", "--ff", "--yes", cwd=tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Pulled 1 commit(s) of origin/main" in done.stdout and "Installed the new one." in done.stdout
    assert done.stderr == ""  # the pulled version does not ask again
    assert git("rev-parse", "HEAD", cwd=checkout) == git("rev-parse", "HEAD", cwd=up)

    readme = up / "README.md"
    readme.write_text(readme.read_text() + "upstream\n")
    git("commit", "-qam", "Upstream", cwd=up)
    (checkout / "README.md").write_text("mine\n")
    shutil.rmtree(home / ".local")
    head = git("rev-parse", "HEAD", cwd=checkout)
    done = run(sys.executable, program, "install", "--ff", "--yes", cwd=tmp_path)
    assert done.returncode == 1 and "in the way" in done.stderr and "nothing was changed" in done.stderr
    assert not (home / ".local").exists() and git("rev-parse", "HEAD", cwd=checkout) == head
    assert (checkout / "README.md").read_text() == "mine\n"

    for command, options, code in [
        ("install", ["--help"], 0),
        ("install", ["--ff", "-h"], 0),
        ("uninstall", ["--help"], 0),
        ("install", ["--ff", "--bogus"], 2),
        ("install", ["--yes", "--yes"], 2),
        ("uninstall", ["--bogus"], 2),
    ]:
        (checkout / ".venv").mkdir(exist_ok=True)
        done = run(sys.executable, program, command, *options, cwd=tmp_path)
        assert done.returncode == code and ("usage: git-coleaf " + command) in done.stdout + done.stderr, done.stderr
        assert not (home / ".local").exists() and (checkout / ".venv").is_dir()  # nothing was installed or removed
        assert git("rev-parse", "HEAD", cwd=checkout) == head
