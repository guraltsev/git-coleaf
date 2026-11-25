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
# How many commits are searched for one that Overleaf may be at.
SEARCH_LIMIT = 500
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


def remotes():
    """Return remote name -> project id, for the Overleaf projects of this repository."""
    out = text("config", "--get-regexp", r"^remote\..*\.url$", check=False) or ""
    found = {}
    for line in out.splitlines():
        key, _, address = line.partition(" ")
        project = project_id(address) if address.startswith("coleaf:") else None
        if project:
            found[key.removeprefix("remote.").removesuffix(".url")] = project
    return found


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


def entries(tree):
    """Return the files of a tree: path -> (mode, blob)."""
    found = {}
    for line in split(git("ls-tree", "-r", "-z", tree)):
        meta, path = line.split("\t", 1)
        mode, _kind, blob = meta.split(" ")
        found[path] = (mode, blob)
    return found


def make_tree(files):
    """Return the tree with these files: path -> (mode, blob)."""
    with tempfile.TemporaryDirectory(prefix="coleaf-") as folder:
        env = {"GIT_INDEX_FILE": str(Path(folder) / "index")}
        lines = [f"{mode} {blob}\t".encode() + os.fsencode(path) + b"\0" for path, (mode, blob) in files.items()]
        git("update-index", "-z", "--index-info", stdin=b"".join(lines), env=env)
        return text("write-tree", env=env)


def write_tree(files, base, held):
    """Return the tree that the project's `files` (path -> bytes) mean, on top of the commit `base`.

    `held` are paths whose state on Overleaf says nothing: they are as in `base`. Ignored files are left out; file modes
    are those of `base`. The bytes are stored as they are: no line end conversion, no filters.
    """
    before = entries(tree_of(base)) if base else {}
    kept = {path: before[path] for path in held if path in before}
    files = {path: content for path, content in files.items() if path not in held}
    gitignores = {p: c for p, c in files.items() if p.rsplit("/", 1)[-1] == ".gitignore"}
    gitignores |= {p: git("cat-file", "blob", b) for p, (_, b) in kept.items() if p.rsplit("/", 1)[-1] == ".gitignore"}
    with tempfile.TemporaryDirectory(prefix="coleaf-") as folder:
        index, scratch = Path(folder) / "index", Path(folder) / "files"
        scratch.mkdir()
        git("read-tree", base + "^{tree}" if base else "--empty", env={"GIT_INDEX_FILE": str(index)})
        left_out = ignored({*files, *gitignores}, gitignores, index, scratch) - set(before)
    result = dict(kept)
    for path, content in files.items():
        if path not in left_out:
            mode = before.get(path, ("100644",))[0]
            blob = git("hash-object", "-w", "--no-filters", "--stdin", stdin=content).decode().strip()
            result[path] = (mode if mode in ("100644", "100755") else "100644", blob)
    return make_tree(result)


def without(tree, hidden):
    """Return the tree without the paths that the function `hidden` picks."""
    files = entries(tree)
    out = hidden(files)
    return make_tree({path: entry for path, entry in files.items() if path not in out}) if out else tree


def find_commit(tree, after, hidden):
    """Return the newest commit of this repository that is `tree` but for the hidden paths and contains `after`, or None.

    So a project that another computer pushed, or that a broken-off push completed, is recognised as that commit.
    """
    names = text("for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes", "refs/tags").split()
    if not names:
        return None
    wanted = without(tree, hidden)
    names += ["^" + after] if after else []
    log = text(
        "log", "--topo-order", f"-{SEARCH_LIMIT}", "--format=%H %T", "--stdin", stdin="\n".join(names).encode() + b"\n"
    )
    known = {}
    for line in log.splitlines():
        commit, its_tree = line.split(" ")
        if its_tree not in known:
            known[its_tree] = without(its_tree, hidden) == wanted
        if known[its_tree] and (after is None or is_ancestor(after, commit)):
            return commit
    return None


def blobs(commit, paths):
    """Return the contents of these paths in a commit: path -> bytes."""
    found = entries(tree_of(commit))
    return {path: git("cat-file", "blob", found[path][1]) for path in paths if path in found}


def record(project, files, hidden, held):
    """Make the private ref say what the project holds now; return the commit and the paths that stay held back.

    `hidden` is the function that picks the excluded paths, `held` what was held back at the last known commit. A path
    that is no longer excluded stays held until Overleaf has it as in the commit: before that, its absence or another
    version there is no change by anybody.
    """
    base = commit_of(ref(project))
    before = entries(tree_of(base)) if base else {}
    still = {p for p in held if p in before and p not in files}
    for path, content in blobs(base, [p for p in held if p in files]).items() if base else ():
        if content != files[path]:
            still.add(path)
    out = hidden({*files, *before}) | still
    tree = write_tree(files, base, out)
    if base is not None and tree == tree_of(base):
        return base, out & set(before)
    if not files and base is not None:
        raise RepoError("the project is empty on Overleaf; not recorded. If that is intended, put a file there.")
    commit = find_commit(tree, base, hidden)
    why = "found as a commit"
    if commit is None:
        commit = text("commit-tree", tree, *(["-p", base] if base else []), "-m", "Changes on Overleaf", env=AUTHOR)
        why = "snapshot"
    now = entries(tree_of(commit))
    keep = (hidden(now) | still) & set(now)
    from coleaf import excludes  # it needs this module

    excludes.set_held(project, held | keep)  # too many is safe, too few is not: before the ref moves
    move(project, commit, base, why)
    return commit, keep


def changed_blobs(old, new, hidden):
    """Return the contents that differ between two commits: two dicts path -> bytes. File modes alone do not count.

    The paths in `hidden` are left out.
    """
    raw = split(git("diff-tree", "-r", "-z", "--raw", "--no-renames", "--full-index", tree_of(old), tree_of(new)))
    before, after, wrong = {}, {}, []
    for meta, path in zip(raw[0::2], raw[1::2]):
        old_mode, new_mode, old_sha, new_sha, _status = meta.lstrip(":").split(" ")
        if path in hidden:
            continue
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
