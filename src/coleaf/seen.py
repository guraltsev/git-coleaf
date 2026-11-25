"""Whether a download can be skipped: the version that Overleaf's history had when the last one was made.

Overleaf counts every change of a project, and works off what is still queued before it answers. The version is asked
for *before* the download, so that a change in between makes the next one necessary. A remembered version counts only
while everything else that a download depends on is the same: the last known commit and the exclude and ignore rules;
and for a day, because in rare failures Overleaf keeps a change without counting it.
"""

import hashlib
import os
import time
from pathlib import Path

from coleaf import excludes, logins, repo

MAX_AGE = 24 * 3600


def path_of(project):
    return excludes.common_dir() / "git-coleaf" / f"seen-{project}.json"


def rules(project):
    """Return a digest of the exclude files of the project and of git's ignore files outside the project."""
    files = [*excludes.files_for(project), excludes.common_dir() / "info" / "exclude"]
    default = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "git" / "ignore"
    named = repo.text("config", "--type=path", "core.excludesFile", check=False)
    files.append(Path(named) if named else default)
    digest = hashlib.sha256()
    for path in files:
        digest.update(str(path).encode() + b"\0" + (path.read_bytes() if path.is_file() else b"-") + b"\0")
    return digest.hexdigest()


def remember(project, version):
    """Note that the last known commit is what the project held at `version` (None: not known)."""
    if version is None:
        path_of(project).unlink(missing_ok=True)
        return
    commit = repo.commit_of(repo.ref(project))
    entry = {"version": version, "commit": commit, "rules": rules(project), "time": time.time()}
    logins.write_json(path_of(project), entry)


def downloaded(project):
    """Return when the last download was (seconds since 1970)."""
    return logins.read_json(path_of(project), {}).get("time", 0)


def advance(project, version, downloaded):
    """Like `remember`, after a push; `downloaded` is when the last download was."""
    remember(project, version)
    entry = logins.read_json(path_of(project), {})
    if entry:
        logins.write_json(path_of(project), {**entry, "time": downloaded})


def version(project):
    """Return the version at which the last known commit was all there is; None if it has to be downloaded."""
    entry = logins.read_json(path_of(project), {})
    if (
        not isinstance(entry.get("version"), int)
        or repo.text("config", "--type=bool", "coleaf.full", check=False) == "true"
    ):
        return None
    commit = repo.commit_of(repo.ref(project))
    if commit is None or entry.get("commit") != commit or entry.get("rules") != rules(project):
        return None
    return entry["version"] if 0 <= time.time() - entry.get("time", 0) < MAX_AGE else None
