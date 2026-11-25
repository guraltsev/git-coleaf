"""The git side: the history of a project whose service keeps none.

Overleaf only has files. What it is known to hold is recorded in this repository as a commit, under the private ref
`refs/coleaf/<project id>`. A download with other files becomes a new commit on top of it ("snapshot"); a push moves the
ref to the pushed commit. That gives git the base of every merge.
"""

import os
import re
import subprocess
import tempfile
from pathlib import Path

ZERO = "0" * 40
AUTHOR = {
    f"GIT_{who}_{what}": value
    for who in ("AUTHOR", "COMMITTER")
    for what, value in (("NAME", "Overleaf"), ("EMAIL", "overleaf@invalid"))
}
ADDRESS = re.compile(r"(?:coleaf:(?://|:)?)?(?:https?://[^/]+/project/)?([0-9a-f]{24})(?:[/?#].*)?")


class RepoError(RuntimeError):
    """Something git refuses or that a project cannot hold."""


def project_id(address):
    """Return the project id in an address, or None."""
    found = ADDRESS.fullmatch(address)
    return found[1] if found else None


def git(*args, stdin=None, env=None, check=True):
    """Run git in the current repository (or the one GIT_DIR names) and return its output (bytes)."""
    done = subprocess.run(
        ["git", *args], input=stdin, capture_output=True, check=False, env={**os.environ, **(env or {})}
    )
    if check and done.returncode != 0:
        raise RepoError(f"git {args[0]}: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout if done.returncode == 0 else None


def text(*args, **kwargs):
    out = git(*args, **kwargs)
    return None if out is None else out.decode("utf-8", errors="surrogateescape").strip()


def split(data):
    return [os.fsdecode(item) for item in data.split(b"\0") if item]


def ref(project):
    return f"refs/coleaf/{project}"


def commit_of(name):
    return text("rev-parse", "--verify", "--quiet", name + "^{commit}", check=False)


def tree_of(commit):
    return text("rev-parse", commit + "^{tree}")


def is_ancestor(old, new):
    return git("merge-base", "--is-ancestor", old, new, check=False) is not None


def move(project, new, old, why):
    """Move the private ref, if it is still where we read it."""
    git("update-ref", "-m", "coleaf: " + why, "--create-reflog", ref(project), new, old or ZERO)


def ignored(paths, gitignores, index, scratch):
    """Return those of `paths` that git ignores as untracked files.

    The rules are the `.gitignore` files of the project itself, `.git/info/exclude` and the user's global file. Paths in
    `index` are tracked, so no rule concerns them. The other files are put into `scratch` empty: only names matter.
    """
    for path in paths:
        target = scratch.joinpath(*path.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(gitignores.get(path, b""))
    env = {
        "GIT_WORK_TREE": str(scratch),
        "GIT_INDEX_FILE": str(index),
        "GIT_DIR": text("rev-parse", "--absolute-git-dir"),
    }
    done = subprocess.run(
        ["git", "ls-files", "-z", "-o", "-i", "--exclude-standard"],
        cwd=scratch,
        capture_output=True,
        check=False,
        env={**os.environ, **env},
    )
    if done.returncode != 0:
        raise RepoError(f"git ls-files: {done.stderr.decode(errors='replace').strip()}")
    return set(split(done.stdout))


def write_tree(files, base):
    """Return the tree of `files` (path -> bytes) without the ignored ones; file modes as in the commit `base`.

    The bytes are stored as they are: no line end conversion, no filters.
    """
    with tempfile.TemporaryDirectory(prefix="coleaf-") as folder:
        index, scratch = Path(folder) / "index", Path(folder) / "files"
        scratch.mkdir()
        env = {"GIT_INDEX_FILE": str(index)}
        git("read-tree", base + "^{tree}" if base else "--empty", env=env)
        modes = {}
        for line in split(git("ls-files", "-s", "-z", env=env)):
            meta, path = line.split("\t", 1)
            modes[path] = meta.split(" ")[0]
        gitignores = {p: c for p, c in files.items() if p.rsplit("/", 1)[-1] == ".gitignore"}
        left_out = ignored(files, gitignores, index, scratch) - set(modes)
        kept = {p: c for p, c in files.items() if p not in left_out}
        lines = []
        for path, content in kept.items():
            mode = modes.get(path, "100644")
            mode = mode if mode in ("100644", "100755") else "100644"
            blob = git("hash-object", "-w", "--no-filters", "--stdin", stdin=content).strip()
            lines.append(mode.encode() + b" " + blob + b"\t" + os.fsencode(path) + b"\0")
        git("read-tree", "--empty", env=env)
        git("update-index", "-z", "--index-info", stdin=b"".join(lines), env=env)
        return text("write-tree", env=env)


def find_commit(tree, after):
    """Return the newest commit of this repository with this tree that contains `after` (if given), or None.

    So a project that another computer pushed, or that a broken-off push completed, is recognised as that commit.
    """
    names = text("for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes", "refs/tags").split()
    if not names:
        return None
    lines = text(
        "log", "--topo-order", "--format=%H %T", "--stdin", stdin="\n".join(names).encode() + b"\n"
    ).splitlines()
    for line in lines:
        commit, its_tree = line.split(" ")
        if its_tree == tree and (after is None or is_ancestor(after, commit)):
            return commit
    return None


def record(project, files):
    """Make the private ref say what the project holds now; return the commit."""
    base = commit_of(ref(project))
    tree = write_tree(files, base)
    if base is not None and tree == tree_of(base):
        return base
    if not files and base is not None:
        raise RepoError("the project is empty on Overleaf; not recorded. If that is intended, put a file there.")
    commit = find_commit(tree, base)
    why = "found as a commit"
    if commit is None:
        commit = text("commit-tree", tree, *(["-p", base] if base else []), "-m", "Changes on Overleaf", env=AUTHOR)
        why = "snapshot"
    move(project, commit, base, why)
    return commit


def changed_blobs(old, new):
    """Return the contents that differ between two commits: two dicts path -> bytes. File modes alone do not count."""
    raw = split(git("diff-tree", "-r", "-z", "--raw", "--no-renames", "--full-index", tree_of(old), tree_of(new)))
    before, after, wrong = {}, {}, []
    for meta, path in zip(raw[0::2], raw[1::2]):
        old_mode, new_mode, old_sha, new_sha, _status = meta.lstrip(":").split(" ")
        if new_mode in ("120000", "160000"):
            wrong.append(path)
        elif old_sha != new_sha:
            for mode, sha, files in ((old_mode, old_sha, before), (new_mode, new_sha, after)):
                if mode in ("100644", "100755"):
                    files[path] = git("cat-file", "blob", sha)
    if wrong:
        raise RepoError("Overleaf has no symbolic links and no submodules: " + ", ".join(wrong))
    pointers = [p for p, c in after.items() if c.startswith(b"version https://git-lfs")]
    if pointers:
        raise RepoError("these files are in Git LFS, which Overleaf cannot read: " + ", ".join(pointers))
    return before, after
