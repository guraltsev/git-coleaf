"""Logging in by pasting the cookie of the browser."""

import json
import os
import subprocess
import sys

import pytest

from coleaf import account
from coleaf.client import OverleafError

VALUE = "s%3Aabc-DEF_123456789.q%2Bw%2Fe%3DrtyUIOP"
DECODED = "s:abc-DEF_123456789.q+w/e=rtyUIOP"


@pytest.mark.parametrize(
    "pasted",
    [
        VALUE,
        f"  {VALUE}\n",
        f'"{VALUE}"',
        DECODED,
        f"overleaf_session2={VALUE}",
        f'overleaf_session2:"{VALUE}"',
        f"overleaf_session2\t{VALUE}\twww.overleaf.com",
        f"Cookie: GCLB=xyz; overleaf_session2={VALUE}; other=1",
    ],
)
def test_what_may_be_pasted(pasted):
    assert account.read_pasted(pasted) == VALUE


@pytest.mark.parametrize(
    "pasted", ["", "overleaf_session2", "GCLB=xyz", "s%3A", "my password", "s%3Aabc def" + "x" * 30]
)
def test_what_is_no_cookie(pasted):
    with pytest.raises(OverleafError):
        account.read_pasted(pasted)


def log_in(home, pasted, *args):
    return subprocess.run(
        ["git", "coleaf", "login", *args], cwd=home, input=pasted + "\n", capture_output=True, text=True, check=False
    )


def test_login(git, fake, home):
    path = home / "state/git-coleaf/login.json"
    path.unlink()
    done = log_in(home, VALUE)
    assert done.returncode == 0 and "access to 1 project" in done.stdout and "F12" in done.stdout
    assert VALUE not in done.stdout + done.stderr
    assert json.loads(path.read_text()) == {"cookie": VALUE, "csrf": "token"}
    assert path.stat().st_mode & 0o77 == 0
    assert "is valid" in log_in(home, "").stdout  # nothing to paste


def test_a_cookie_that_overleaf_refuses_is_not_saved(git, fake, home):
    path = home / "state/git-coleaf/login.json"
    before = path.read_text()
    fake.logged_in = False
    done = log_in(home, VALUE)
    assert done.returncode == 1 and "expired" in done.stdout and "does not accept" in done.stderr
    assert path.read_text() == before
    assert "not the value" in log_in(home, "nonsense").stderr
    assert log_in(home, "").returncode == 1


def test_login_local(git, fake, paper):
    done = log_in(paper, VALUE, "--local", "--new")
    assert done.returncode == 0 and (paper / ".git/git-coleaf/login.json").is_file()
    assert "is used instead" in log_in(paper, VALUE, "--new").stdout


@pytest.mark.skipif(sys.platform == "win32", reason="needs a pseudo-terminal")
def test_in_a_terminal_the_value_is_not_shown(git, fake, home):
    import pty

    (home / "state/git-coleaf/login.json").unlink()
    parent, child = pty.openpty()
    with subprocess.Popen(
        ["git", "coleaf", "login"], cwd=home, stdin=child, stdout=child, stderr=child, start_new_session=True
    ) as process:
        os.close(child)
        shown = b""
        while b"then Enter: " not in shown:
            shown += os.read(parent, 1000)
        os.write(parent, VALUE.encode() + b"\n")
        try:
            while data := os.read(parent, 1000):
                shown += data
        except OSError:
            pass  # the other end is closed
        assert process.wait() == 0
    os.close(parent)
    assert VALUE.encode() not in shown and b"Logged in" in shown
