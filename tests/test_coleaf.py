"""`git coleaf`: registering a project, logins, keepalive."""

import subprocess
import sys

import pytest
from fake_overleaf import PROJECT

from coleaf import keepalive, logins, project
from coleaf.client import OverleafError


@pytest.mark.parametrize("given", [PROJECT, "https://www.overleaf.com/project/" + PROJECT, "Paper"])
def test_init_makes_a_repository(git, fake, tmp_path, given):
    git("coleaf", "init", given, "new", cwd=tmp_path)
    git("coleaf", "exclude", "--suggested", cwd=tmp_path / "new")
    git("pull", cwd=tmp_path / "new")
    assert (tmp_path / "new/main.tex").exists()
    (tmp_path / "new/main.tex").write_text("x\n")
    git("commit", "-qam", "x", cwd=tmp_path / "new")
    git("push", cwd=tmp_path / "new")
    assert fake.files["main.tex"] == b"x\n"


def test_init_in_a_repository_leaves_its_remotes_alone(git, fake, tmp_path):
    repo = tmp_path / "repo"
    git("init", "-q", "-b", "work", str(repo), cwd=tmp_path)
    git("coleaf", "init", PROJECT, cwd=repo)
    assert git("config", "remote.overleaf.push", cwd=repo).stdout == "refs/heads/work:refs/heads/main\n"
    git("config", "branch.work.remote", cwd=repo, ok=False)
    before = list(fake.log)
    git("fetch", "--all", cwd=repo)
    assert fake.log == before  # editors that fetch all the time do not reach Overleaf
    assert "already exists" in git("coleaf", "init", PROJECT, cwd=repo, ok=False).stderr


def test_names(git, fake, tmp_path):
    assert PROJECT in git("coleaf", "list", cwd=tmp_path).stdout
    fake.projects.append({"id": "f" * 24, "name": "Paper"})
    assert "give an id" in git("coleaf", "init", "Paper", "x", cwd=tmp_path, ok=False).stderr
    assert "no active project" in git("coleaf", "init", "Nope", "x", cwd=tmp_path, ok=False).stderr


def test_the_login_of_a_repository_comes_first(git, fake, paper, home):
    local = paper / ".git/git-coleaf/login.json"
    logins.save(local, "local", "")
    assert local.stat().st_mode & 0o77 == 0 or sys.platform == "win32"
    git("fetch")
    assert logins.known() == [home / "state/git-coleaf/login.json", local]
    assert "* " + str(local) in git("coleaf", "keepalive", "status").stdout
    git("coleaf", "logout", "--local")
    assert not local.exists() and git("status", "--porcelain").stdout == ""
    assert "needs a git repository" in git("coleaf", "logout", "--local", cwd=home, ok=False).stderr


def test_login_reports_a_valid_one(git, fake, home):
    assert "is valid" in git("coleaf", "login", cwd=home).stdout


def test_keepalive_makes_no_request_that_is_not_needed(git, fake, paper, home):
    path, day = home / "state/git-coleaf/login.json", 24 * 3600
    before = list(fake.log)
    assert "recently used" in git("coleaf", "keepalive", "run").stdout
    now = keepalive.time.time()
    logins.write_json(logins.usage_path(), {str(path): now - 15 * day})
    assert "paused" in git("coleaf", "keepalive", "run").stdout and fake.log == before
    logins.write_json(logins.usage_path(), {str(path): now - 2 * day})
    assert ": ok" in git("coleaf", "keepalive", "run").stdout and len(fake.log) == len(before) + 1
    assert now - logins.last_use(path) > day  # its request is not a use of yours
    fake.logged_in = False
    assert git("coleaf", "keepalive", "run", ok=False).returncode == 4
    tried = len(fake.log)
    git("coleaf", "keepalive", "run", ok=False)
    assert len(fake.log) == tried  # an expired login is not tried again


@pytest.mark.skipif(sys.platform != "linux", reason="systemd")
def test_the_systemd_timer(home, monkeypatch):
    calls = []

    def call(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(keepalive, "call", call)
    monkeypatch.setattr(keepalive, "command", lambda: ["/a b/100%/git-coleaf", "keepalive", "run"])
    monkeypatch.setattr(keepalive, "has_systemd", lambda: True)
    keepalive.turn_on("08:30")
    assert 'ExecStart="/a b/100%%/git-coleaf" "keepalive" "run"' in keepalive.unit(".service").read_text()
    assert "OnCalendar=*-*-* 08:30:00" in keepalive.unit(".timer").read_text()
    assert ["systemctl", "--user", "enable", "--now", keepalive.NAME + ".timer"] in calls
    assert keepalive.turn_off() and not keepalive.unit(".timer").exists() and not keepalive.turn_off()


@pytest.mark.parametrize("path", ["../x", "/x", "a/../../x", ".git/config", "a\\b", "C:/x"])
def test_dangerous_paths_in_a_zip(path):
    with pytest.raises(OverleafError):
        project.check_remote_path(path)
