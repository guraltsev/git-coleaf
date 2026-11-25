"""Real git and the real helper, against a fake Overleaf; a home folder of its own for every test."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fake_overleaf import PROJECT, FakeOverleaf

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = """#!{python}
import sys
sys.path.insert(0, {src!r})
from coleaf import client, {module}
client.BASE_URL = {url!r}
client.time.sleep = lambda seconds: None
sys.exit({module}.main(sys.argv))
"""


@pytest.fixture
def fake():
    server = FakeOverleaf()
    server.files = {"main.tex": b"one\n\ntwo\n\nthree\n", "fig/a.png": b"\x89PNG\r\n"}
    yield server
    server.close()


@pytest.fixture
def home(tmp_path, monkeypatch):
    for name in [n for n in os.environ if n.startswith("GIT_")]:
        monkeypatch.delenv(name)
    home = tmp_path / "home"
    (home / "bin").mkdir(parents=True)
    (home / "gitconfig").write_text("[user]\nname = T\nemail = t@example.com\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_STATE_HOME", str(home / "state"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / "config"))
    monkeypatch.setenv("PATH", str(home / "bin") + os.pathsep + os.environ["PATH"])
    return home


@pytest.fixture
def git(fake, home, tmp_path):
    """Run git (and the programs of coleaf) as a user would."""
    from coleaf import logins

    for name, module in (("git-remote-coleaf", "helper"), ("git-coleaf", "cli")):
        program = home / "bin" / name
        program.write_text(PROGRAM.format(python=sys.executable, src=str(ROOT / "src"), url=fake.url, module=module))
        program.chmod(0o755)
    logins.save(home / "state/git-coleaf/login.json", "cookie", "stale token")

    def run(*args, cwd=tmp_path / "paper", ok=True):
        done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
        done.text = done.stdout + done.stderr
        if ok is not None:
            assert (done.returncode == 0) == ok, f"git {' '.join(args)}: {done.returncode}\n{done.text}"
        return done

    return run


@pytest.fixture
def paper(git, tmp_path):
    """A repository of the project, as remote origin, with a blank exclude file."""
    git("coleaf", "init", "--remote", "origin", PROJECT, "paper", cwd=tmp_path)
    git("coleaf", "exclude", "--remote", "origin", "--blank")
    git("pull", "-q")
    return tmp_path / "paper"
