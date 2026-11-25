"""upstream.py: is this checkout behind its upstream, and fast-forward it. Standard library only.

The same file is copied into each of the owner's programs that install from their checkout (`PROGRAM install` says
when upstream is newer; `PROGRAM install --ff` pulls first). Change it in all copies together; the bash programs
(gmail-sync, gcalendar-sync, hotrofi, shell-profile) carry the same logic as shell functions.

    st = upstream.check(checkout)        # fetches (30 s at most, never asks for a password); changes no files
    upstream.pull_ff(checkout, st)       # True: pulled; False: nothing to pull; raises UpstreamError: what to solve
    for line in upstream.hint(checkout, st, "PROGRAM"): print(line)   # after an install without --ff
"""
import os
import subprocess
from dataclasses import dataclass

FETCH_TIMEOUT = 30


class UpstreamError(Exception):
    """--ff is not possible; the message says what to solve. Nothing was changed."""


@dataclass
class Status:
    upstream: str = ""   # e.g. origin/main; "" when there is nothing to compare with (then `why`)
    why: str = ""
    behind: int = 0
    ahead: int = 0


def _git(src, *args, timeout=None):
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(["git", "-C", str(src), *args], env=env, capture_output=True, text=True, timeout=timeout,
                          stdin=subprocess.DEVNULL)


def check(src):
    src = os.path.realpath(src)
    try:
        top = _git(src, "rev-parse", "--show-toplevel")
    except FileNotFoundError:
        return Status(why="git is not installed")
    if top.returncode or os.path.realpath(top.stdout.strip()) != src:
        return Status(why=f"{src} is not a git repository")
    up = _git(src, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    if up.returncode:
        return Status(why=f"the branch checked out in {src} has no upstream")
    upstream = up.stdout.strip()
    branch = _git(src, "symbolic-ref", "--short", "HEAD").stdout.strip()
    remote = _git(src, "config", f"branch.{branch}.remote").stdout.strip()
    if remote and remote != ".":
        try:
            f = _git(src, "fetch", "--quiet", remote, timeout=FETCH_TIMEOUT)
            err = f.stderr.strip() if f.returncode else ""
        except subprocess.TimeoutExpired:
            err = f"no answer in {FETCH_TIMEOUT} s"
        if err:
            return Status(why="could not ask upstream: " + (err.splitlines() or ["?"])[0])
    counts = _git(src, "rev-list", "--left-right", "--count", f"HEAD...{upstream}").stdout.split()
    ahead, behind = (int(counts[0]), int(counts[1])) if len(counts) == 2 else (0, 0)
    return Status(upstream=upstream, behind=behind, ahead=ahead)


def pull_ff(src, st):
    if not st.upstream:
        raise UpstreamError(f"--ff: {st.why}; nothing was changed (without --ff the checkout is installed as it is)")
    if not st.behind:
        return False
    if st.ahead:
        raise UpstreamError(f"--ff: {src} has {st.ahead} commit(s) of its own and lacks {st.behind} of {st.upstream}, so it "
                            "cannot fast-forward. Solve it there (git rebase or git merge), then run it again; nothing was changed")
    m = _git(src, "merge", "--ff-only", "--quiet", st.upstream)
    if m.returncode:
        raise UpstreamError((m.stderr.strip() + "\n" if m.stderr.strip() else "") +
                            f"--ff: local changes in {src} are in the way (see above). Commit, stash or undo them there, "
                            "then run it again; nothing was changed")
    return True


def hint(src, st, prog):
    """Lines to print after an install without --ff (empty when there is nothing to say)."""
    out = []
    dirty = _git(src, "status", "--porcelain", "--untracked-files=no").stdout.strip() if st.upstream or "no upstream" in st.why else ""
    if dirty:
        out.append(f"note: {src} has {len(dirty.splitlines())} file(s) with uncommitted changes; they are in use too")
    if st.why.startswith("could not ask"):
        out.append(f"warning: {st.why}")
    if st.upstream and st.behind:
        if st.ahead:
            out.append(f"warning: {st.upstream} has {st.behind} newer commit(s), but {src} has {st.ahead} of its own: "
                       "solve it there (git rebase or git merge), then install again")
        else:
            out.append(f"warning: {st.upstream} has {st.behind} newer commit(s), not in use yet:")
            log = _git(src, "log", "--no-merges", "--format=  %s", "-n", "5", f"HEAD..{st.upstream}").stdout.rstrip()
            out += log.splitlines()
            out.append(f"to pull and install them: {prog} install --ff")
    return out
