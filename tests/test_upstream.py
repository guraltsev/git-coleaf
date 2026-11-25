"""Tests of upstream.py: a git upstream and clone in a temporary folder. Copy with upstream.py."""
import os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from coleaf import upstream


def git(*a, cwd):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a], cwd=cwd,
                   check=True, capture_output=True)


def write(path, text, mode="w"):
    with open(path, mode) as f:
        f.write(text)


def read(path):
    with open(path) as f:
        return f.read()


def setup():
    t = tempfile.mkdtemp()
    up, co = f"{t}/up", f"{t}/co"
    os.mkdir(up); write(f"{up}/a", "1\n"); write(f"{up}/b", "1\n")
    git("init", "-q", "-b", "main", cwd=up); git("add", "-A", cwd=up); git("commit", "-qm", "one", cwd=up)
    git("clone", "-q", up, co, cwd=t)
    return t, up, co


def newer(up, f="a", msg="two"):
    write(f"{up}/{f}", msg + "\n", "a"); git("commit", "-qam", msg, cwd=up)


def test_all():
    t, up, co = setup()
    try:
        _cases(t, up, co)
    finally:
        os.environ.pop("GIT_DIR", None)
        shutil.rmtree(t, ignore_errors=True)


def _cases(t, up, co):
    write(f"{co}/.venv-like", "x")   # untracked files (a .venv, caches) are not changes
    st = upstream.check(co); assert (st.upstream, st.behind, st.ahead) == ("origin/main", 0, 0) and upstream.hint(co, st, "p") == []
    assert upstream.pull_ff(co, st) is False
    newer(up); st = upstream.check(co); assert st.behind == 1
    h = upstream.hint(co, st, "p"); assert "1 newer commit" in h[0] and "  two" in h and h[-1] == "to pull and install them: p install --ff"
    write(f"{co}/a", "mine\n", "a")
    assert "uncommitted" in upstream.hint(co, st, "p")[0]
    try: upstream.pull_ff(co, st); raise AssertionError("pulled over a local change")
    except upstream.UpstreamError as e: assert "in the way" in str(e)
    assert read(f"{co}/a").endswith("mine\n")
    git("checkout", "--", "a", cwd=co); write(f"{co}/b", "mine\n", "a")
    assert upstream.pull_ff(co, upstream.check(co)) is True and "two" in read(f"{co}/a") and "mine" in read(f"{co}/b")
    git("commit", "-qam", "mine", cwd=co); newer(up, msg="three"); st = upstream.check(co); assert (st.ahead, st.behind) == (1, 1)
    try: upstream.pull_ff(co, st); raise AssertionError
    except upstream.UpstreamError as e: assert "cannot fast-forward" in str(e)
    assert "solve it there" in upstream.hint(co, st, "p")[0]
    os.rename(up, up + ".away"); st = upstream.check(co); assert not st.upstream and st.why.startswith("could not ask")
    assert upstream.hint(co, st, "p")[0].startswith("warning: could not ask")
    try: upstream.pull_ff(co, st); raise AssertionError
    except upstream.UpstreamError as e: assert "could not ask" in str(e)
    os.rename(up + ".away", up)
    plain = f"{t}/plain"; os.mkdir(plain); assert "not a git repository" in upstream.check(plain).why
    sub = f"{co}/sub"; os.mkdir(sub); assert "not a git repository" in upstream.check(sub).why
    git("checkout", "-q", "--detach", cwd=co); assert "no upstream" in upstream.check(co).why
    git("checkout", "-q", "main", cwd=co); os.environ["GIT_DIR"] = "/nonexistent"   # a caller inside a git hook
    assert upstream.check(co).upstream == "origin/main"


if __name__ == "__main__":
    test_all(); print("ok")
