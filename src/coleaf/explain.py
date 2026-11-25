"""Help for people: the guide, `status` in words, and `doctor`. Nothing here uses the network."""

import os
import shutil
from datetime import datetime
from pathlib import Path

from coleaf import excludes, keepalive, logins, repo

GUIDE = Path(__file__).resolve().parents[2] / "docs" / "guide"


def topics():
    """Return topic -> (title, file), in reading order."""
    files = sorted(GUIDE.glob("*-*.md"), key=lambda p: int(p.name.split("-")[0]))
    found = {}
    for path in files:
        title = path.read_text(encoding="utf-8").splitlines()[0].removeprefix("# ")
        found[path.stem.split("-", 1)[1]] = (title, path)
    return found


def guide(topic=None):
    """Return the text of a topic, or the list of topics; None for an unknown one."""
    if topic is None:
        lines = [title for title, _ in topics().values()]
        return "\n".join(["The guide. Read one with: git coleaf guide TOPIC", "", *("  " + line for line in lines)])
    if topic not in topics():
        return None
    return topics()[topic][1].read_text(encoding="utf-8").rstrip()


def plural(number, what):
    return f"{number} {what}{'' if number == 1 else 's'}"


def changed(old, new):
    """Return the files that differ between two commits, as git shows them (`M path`)."""
    out = repo.split(repo.git("diff", "--name-status", "--no-renames", "-z", old, new))
    return [f"{status} {path}" for status, path in zip(out[0::2], out[1::2])]


def some(items, limit=10):
    lines = ["    " + item for item in items[:limit]]
    return lines + ([f"    ... and {len(items) - limit} more"] if len(items) > limit else [])


def status():
    """Return lines that say where this repository and Overleaf stand, and what to do next."""
    if repo.text("rev-parse", "--absolute-git-dir", check=False) is None:
        return ["This folder is not a git repository.", "Next: git coleaf guide start"]
    found = repo.remotes()
    if not found:
        return ["This repository is not connected to an Overleaf project.", "Next: git coleaf guide existing"]
    lines = []
    for name, project in found.items():
        lines += status_of(name, project)
    return lines


def status_of(name, project):
    branch = repo.text("symbolic-ref", "--quiet", "--short", "HEAD", check=False)
    head, theirs = repo.commit_of("HEAD"), repo.commit_of(f"refs/remotes/{name}/main")
    lines = [f"Remote {name}: https://www.overleaf.com/project/{project}  (id {project})"]
    if not excludes.file_of(name).is_file():
        return [*lines, "It has no exclude file, so it does not work yet.", *excludes.how_to_make(name).splitlines()]
    if theirs is None:
        return [*lines, "Nothing has been downloaded yet.", f"Next: git pull {name} main"]
    when = logged_time(name)
    lines.append(f"What follows is as of the last fetch, push or pull{when}; `git fetch {name}` asks again.")
    git_dir = Path(repo.text("rev-parse", "--absolute-git-dir"))
    if (git_dir / "MERGE_HEAD").exists():
        return [*lines, "You are in the middle of a merge with conflicts.", "Next: git coleaf guide conflicts"]
    if head is None:
        return [*lines, "You have no commit yet.", f"Next: git pull {name} main"]
    dirty = [line for line in repo.split(repo.git("status", "--porcelain", "-z", "--no-renames"))]
    tracked = [line for line in dirty if not line.startswith("??")]
    if tracked:
        lines += [f"{plural(len(tracked), 'change')} not committed (a push does not send them):", *some(tracked)]
    if len(dirty) > len(tracked):
        new = [line[3:] for line in dirty if line.startswith("??")]
        lines += [f"{plural(len(new), 'new file')} that git does not track (`git add` or ignore them):", *some(new)]
    back = sorted(excludes.matching(repo.entries(repo.tree_of(head)), excludes.files_for(project)))
    if back:
        lines += [f"Held back from {name} ({excludes.relative(name)}):", *some(back)]
    if repo.text("merge-base", head, theirs, check=False) is None:
        return [*lines, "Your files and Overleaf's have no common past.", "Next: git coleaf guide existing"]
    to_pull = int(repo.text("rev-list", "--count", f"{head}..{theirs}"))
    to_push = int(repo.text("rev-list", "--count", f"{theirs}..{head}"))
    if to_pull:
        base = repo.text("merge-base", head, theirs)
        lines += [
            f"On Overleaf, and not in your branch {branch or ''}:".replace(" :", ":"),
            *some(changed(base, theirs)),
        ]
    if to_push:
        base = repo.text("merge-base", head, theirs)
        sent = [line for line in changed(base, head) if line.split(" ", 1)[1] not in back]
        lines += [f"{plural(to_push, 'commit')} of yours not sent; files that differ:", *(some(sent) or ["    (none)"])]
    if to_pull:
        step = f"git pull {name} main" + (", then push" if to_push else "")
    elif tracked:
        step = "git add and git commit, then push"
    elif to_push:
        step = f"git push {name} HEAD:main"
    else:
        lines.append("Your branch and Overleaf are the same.")
        step = "nothing"
    return [*lines, f"Next: {step}"]


def logged_time(name):
    stamp = repo.text("log", "-1", "-g", "--format=%gd", "--date=unix", f"refs/remotes/{name}/main", check=False)
    try:
        seconds = int(stamp.split("{")[1].rstrip("}"))
    except (AttributeError, IndexError, ValueError):
        return ""
    return f" that changed something ({datetime.fromtimestamp(seconds):%Y-%m-%d %H:%M})"


def doctor():
    """Return (ok, line) pairs: the installation, the login, the settings of this repository."""
    result = []
    for program in ("git", "git-coleaf", "git-remote-coleaf"):
        path = shutil.which(program)
        result.append(
            (path is not None, f"{program}: {path or 'not on PATH; run ./git-coleaf install in the checkout'}")
        )
    version = repo.text("version", check=False) or ""
    numbers = [int(n) if n.isdigit() else 0 for n in version.removeprefix("git version ").split(".")[:2]]
    result.append((numbers >= [2, 31], f"{version} (2.31 or later is needed)"))
    for key in ("user.name", "user.email"):
        value = repo.text("config", key, check=False)
        result.append((bool(value), f"{key}: {value or 'not set; git commit needs it: git config --global ' + key}"))
    path = logins.path_in_use()
    saved = logins.load(path) is not None
    result.append((saved, f"login: {path if saved else 'none; run git coleaf login'}"))
    if saved and os.name != "nt" and path.stat().st_mode & 0o77:
        result.append((False, f"login: others can read {path}; run chmod 600 on it"))
    try:
        import PySide6  # noqa: F401

        result.append((True, "login window: PySide6 is there"))
    except ImportError:
        result.append((False, "login window: PySide6 is missing; run ./git-coleaf install in the checkout"))
    try:
        result.append((True, f"keepalive: {keepalive.schedule() or 'off'}"))
    except OSError as exc:
        result.append((False, f"keepalive: {exc}"))
    if repo.text("rev-parse", "--absolute-git-dir", check=False) is not None:
        for path in excludes.orphans():
            result.append((False, f"{path} belongs to no remote (renamed or removed?); rename its folder or delete it"))
        for name, project in repo.remotes().items():
            result.append((True, f"remote {name}: project {project}"))
            if not excludes.file_of(name).is_file():
                result.append((False, f"remote {name}: no exclude file; run git coleaf exclude --remote {name}"))
            if repo.text("config", f"remote.{name}.skipFetchAll", check=False) != "true":
                result.append(
                    (
                        False,
                        f"remote {name}: background fetches of editors will reach Overleaf; run "
                        f"git config remote.{name}.skipFetchAll true",
                    )
                )
    return result
