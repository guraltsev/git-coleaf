"""Files held back from a branch of a remote: `.git/info/exclude-remote-branch/<remote>/<branch>/exclude`.

The syntax is that of .gitignore, but it concerns tracked files too: they stay in the commits, and only this remote does
not get them. The layout is for every kind of remote; an Overleaf project has only the branch main.

What is held back is not on the remote (or is there in another version), and that must never be taken for a deletion
(or a change), not even after a pattern is removed. So the paths are remembered, in `.git/git-coleaf/held-<project id>`.
"""

import os
import subprocess
import tempfile
from pathlib import Path

from coleaf import logins, repo

BRANCH = "main"
SUGGESTED = """\
# Files that the branch {branch} of the remote {name} does not get, also if git tracks them (.gitignore syntax).
# They are not sent, not downloaded and not deleted there. Other remotes get them.
# This file is in this clone only: make the same one on your other computers.
.gitignore
.gitattributes
.agents
AGENTS.md
CLAUDE.md
"""


def common_dir():
    return Path(repo.text("rev-parse", "--path-format=absolute", "--git-common-dir"))


def folder():
    return common_dir() / "info" / "exclude-remote-branch"


def file_of(remote, branch=BRANCH):
    return folder() / remote / branch / "exclude"


def relative(remote):
    """Return how messages name the exclude file of a remote."""
    return f".git/info/exclude-remote-branch/{remote}/{BRANCH}/exclude"


def create(remote, blank):
    """Write a blank or the suggested list, if the remote has none; return whether it was written."""
    path = file_of(remote)
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("" if blank else SUGGESTED.format(name=remote, branch=BRANCH), encoding="utf-8", newline="\n")
    return True


def files_for(project):
    """Return the exclude files of all remotes that are this project (also used when git is given an address only)."""
    return [
        path for path in map(file_of, sorted(n for n, p in repo.remotes().items() if p == project)) if path.is_file()
    ]


def orphans():
    """Return the exclude files that belong to no remote: the remote was renamed or removed."""
    if not folder().is_dir():
        return []
    names = (repo.text("remote") or "").split()
    files = sorted(path for path in folder().rglob("exclude") if path.is_file())
    return [path for path in files if not any(path.is_relative_to(folder() / name) for name in names)]


def how_to_make(remote):
    """Return the two commands that make the file, for messages."""
    option = "" if remote == "overleaf" else f" --remote {remote}"
    return (
        f"Make it with one of:\n  git coleaf exclude{option} --suggested   (holds back AGENTS.md, .gitignore and the like)"
        f"\n  git coleaf exclude{option} --blank       (every tracked file is sent)"
    )


def require(remote, project):
    """Raise unless the remote has an exclude file, which may be blank. Without one, a push could send anything.

    `remote` is its name, or an address; then one of the remotes that are this project must have the file.
    """
    if remote not in repo.remotes():
        if files_for(project):
            return
        raise repo.RepoError(
            "no remote of this repository is that project with an exclude file, which says what Overleaf does not get. "
            "Register it first: git coleaf init PROJECT"
        )
    if file_of(remote).is_file():
        return
    lost = ", ".join(str(path.relative_to(folder())) for path in orphans())
    raise repo.RepoError(
        f"the remote {remote} has no exclude file (it may be blank):\n  {relative(remote)}\n"
        "It says which files Overleaf does not get; without it nothing is sent or downloaded.\n"
        + how_to_make(remote)
        + ("" if repo.commit_of("HEAD") else f"\n(Not with git clone: git coleaf init {project} FOLDER)")
        + (f"\nOr, if the remote was renamed, rename the folder of: {lost}" if lost else "")
    )


def matching(paths, files):
    """Return those of `paths` that the patterns in `files` match."""
    paths = list(paths)
    if not paths or not files:
        return set()
    with tempfile.TemporaryDirectory(prefix="coleaf-") as scratch:
        env = {
            **os.environ,
            "GIT_INDEX_FILE": str(Path(scratch) / "index"),
            "GIT_WORK_TREE": scratch,
            "GIT_DIR": repo.text("rev-parse", "--absolute-git-dir"),
        }
        empty = repo.git("hash-object", "-w", "--stdin", stdin=b"").strip()
        lines = b"".join(b"100644 " + empty + b"\t" + os.fsencode(path) + b"\0" for path in paths)
        options = [f"--exclude-from={path}" for path in files]
        for args, stdin in (
            (["update-index", "-z", "--index-info"], lines),
            (["ls-files", "-z", "-c", "-i", *options], None),
        ):
            done = subprocess.run(["git", *args], cwd=scratch, env=env, input=stdin, capture_output=True)
            if done.returncode != 0:
                raise repo.RepoError(f"git {args[0]}: {done.stderr.decode(errors='replace').strip()}")
    return set(repo.split(done.stdout))


def held_path(project):
    return common_dir() / "git-coleaf" / f"held-{project}"


def held(project):
    """Return the paths of the last known commit that the remote does not have as they are there."""
    return set(logins.read_json(held_path(project), []))


def set_held(project, paths):
    if set(paths) != held(project):
        logins.write_json(held_path(project), sorted(paths))
