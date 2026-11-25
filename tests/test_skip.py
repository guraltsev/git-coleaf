"""No download when nothing has changed; and never a missed change."""

import os
import re
import time

import pytest
from fake_overleaf import PROJECT

from coleaf import logins


def zips(fake):
    return sum(path.endswith("/download/zip") for _, path in fake.log)


def save(git, paper, name, content):
    (paper / name).parent.mkdir(parents=True, exist_ok=True)
    (paper / name).write_bytes(content)
    git("add", "-f", name)
    git("commit", "-q", "-m", "m")


@pytest.fixture
def after(git, fake, paper):
    """Return how many ZIP downloads a command makes."""

    def count(*args, ok=True):
        before = zips(fake)
        count.out = git(*args, ok=ok).text
        return zips(fake) - before

    return count


def test_a_fetch_downloads_only_changes(git, fake, paper, after):
    assert after("fetch") == 0 and "no download is needed" in after.out
    fake.files["main.tex"] = b"theirs\n"
    assert after("pull") == 1 and (paper / "main.tex").read_bytes() == b"theirs\n"
    assert after("fetch") == 0


def test_the_daily_round_after_the_first_download_needs_no_other(git, fake, paper, after):
    save(git, paper, "main.tex", b"mine\n")
    save(git, paper, "fig/b.png", b"\x89PNG")
    git("rm", "-q", "fig/a.png")
    git("commit", "-q", "-m", "m")
    assert after("push") == 0
    assert fake.files == {"main.tex": b"mine\n", "fig/b.png": b"\x89PNG"}
    assert after("pull") == 0 and "no download is needed" in after.out
    save(git, paper, "main.tex", b"more\n")
    assert after("push") == 0 and fake.files["main.tex"] == b"more\n"
    fake.files["main.tex"] = b"theirs\n"
    assert after("pull") == 1 and (paper / "main.tex").read_bytes() == b"theirs\n"


def test_an_edit_during_the_push_of_the_same_file(git, fake, paper, after):
    save(git, paper, "main.tex", b"mine\n")

    def edit(method, path):
        if path.startswith("/socket.io"):
            fake.files["main.tex"] = b"theirs\n"

    fake.on_request = edit
    assert after("push", ok=False) == 0 and "fetch first" in after.out
    assert fake.files["main.tex"] == b"theirs\n"


@pytest.mark.parametrize("name", ["main.tex", "fig/a.png", "new.tex"])
def test_a_change_that_the_history_lost_is_still_not_overwritten(git, fake, paper, after, name):
    git("fetch")
    fake.lost.add(name)
    fake.files[name] = b"theirs\n"
    assert after("fetch") == 0  # not noticed ...
    save(git, paper, name, b"mine\n")
    assert after("push", ok=False) == 0 and "fetch first" in after.out and fake.files[name] == b"theirs\n"
    assert after("-c", "coleaf.full=true", "fetch") == 1  # ... until one asks for everything


@pytest.mark.parametrize("name", ["main.tex", "other.tex"])
def test_an_edit_right_after_the_upload(git, fake, paper, after, name):
    save(git, paper, "main.tex", b"mine\n")

    def edit(method, path):
        if path.endswith("/updates") and fake.files["main.tex"] == b"mine\n":
            fake.files[name] = b"theirs\n"
            fake.on_request = None

    fake.on_request = edit
    git("push")
    assert after("pull") == 1 and (paper / name).read_bytes() == b"theirs\n"


def test_what_overleaf_stores_differently_is_downloaded(git, fake, paper, after):
    git("config", "core.autocrlf", "false")
    save(git, paper, "main.tex", b"a\r\n")
    git("push")
    assert after("pull") == 1 and (paper / "main.tex").read_bytes() == b"a\n"


def test_changed_rules_and_bases_download(git, fake, paper, after, home):
    (paper / ".git/info/exclude").write_text("*.aux\n")
    assert after("fetch") == 1 and after("fetch") == 0
    (paper / ".git/info/exclude-remote-branch/origin/main/exclude").write_text("x\n")
    assert after("fetch") == 1 and after("fetch") == 0
    (home / "config/git").mkdir(parents=True)
    (home / "config/git/ignore").write_text("*.log\n")
    assert after("fetch") == 1 and after("fetch") == 0
    git("update-ref", "refs/coleaf/" + PROJECT, git("commit-tree", "HEAD^{tree}", "-m", "x").stdout.strip())
    assert after("fetch") == 1


def test_once_a_day_everything_is_downloaded(git, fake, paper, after):
    seen = paper / ".git/git-coleaf" / f"seen-{PROJECT}.json"
    entry = logins.read_json(seen, {})
    logins.write_json(seen, {**entry, "time": time.time() - 25 * 3600})
    save(git, paper, "main.tex", b"mine\n")
    assert after("push") == 1  # the age is that of the last download, not of the last push
    logins.write_json(seen, {**logins.read_json(seen, {}), "time": time.time() - 23 * 3600})
    save(git, paper, "main.tex", b"more\n")
    assert after("push") == 0
    assert time.time() - logins.read_json(seen, {})["time"] > 22 * 3600


def test_without_a_history_everything_is_downloaded(git, fake, paper, after):
    fake.no_history = True
    assert after("fetch") == 1 and after("fetch") == 1
    save(git, paper, "main.tex", b"mine\n")
    assert after("push") == 1 and fake.files["main.tex"] == b"mine\n"
    fake.no_history = False
    assert after("fetch") == 1 and after("fetch") == 0


def test_an_edit_between_the_version_and_the_download(git, fake, paper, after):
    fake.files["main.tex"] = b"1\n"

    def edit(method, path):
        if path.startswith("/socket.io"):
            fake.files["late.tex"] = b"late\n"
            fake.on_request = None

    fake.on_request = edit
    assert after("pull") >= 1
    git("pull")
    assert (paper / "late.tex").exists()


def test_many_files_are_compared_by_one_download(git, fake, paper, after):
    for number in range(25):
        (paper / f"f{number}.tex").write_text("x\n")
    git("add", ".")
    git("commit", "-q", "-m", "m")
    assert after("push") == 1 and len(fake.files) == 27
    assert not re.search("fetch first", after.out) and os.path.exists(paper / "f1.tex")
