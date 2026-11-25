"""Whole projects: a checked snapshot, and an upload that overwrites nothing unseen.

* A snapshot is complete: Overleaf's ZIP silently lacks files it failed to read, so the names are compared with the
  project's file tree.
* Every file an upload touches must still be on Overleaf as in the base.
* A failed upload can simply be repeated.
"""

import hashlib
import io
import re
import time
import zipfile
from dataclasses import dataclass, field

from coleaf.client import OverleafError

# Overleaf's limits: length of a name, and size of one uploaded file.
MAX_NAME = 150
MAX_SIZE = 50 * 1024 * 1024
# Overleaf's SafePath: characters and (top-level) names it refuses.
BAD_CHARACTERS = re.compile("[/\\\\*\x00-\x1f\x7f\x80-\x9f\ud800-\udfff]")
BLOCKED = {
    "prototype",
    "constructor",
    "toString",
    "toLocaleString",
    "valueOf",
    "hasOwnProperty",
    "isPrototypeOf",
    "propertyIsEnumerable",
    "__defineGetter__",
    "__lookupGetter__",
    "__defineSetter__",
    "__lookupSetter__",
    "__proto__",
}
SNAPSHOT_TRIES = 3


class RemoteChanged(OverleafError):
    """Files on Overleaf differ from the base of an upload; nothing was uploaded."""

    def __init__(self, paths):
        super().__init__("These files have changed on Overleaf: {}. Nothing was uploaded.".format(", ".join(paths)))
        self.paths = paths


class LocalError(OverleafError):
    """A local folder cannot be used as it is."""


@dataclass
class Plan:
    """What an upload does, in paths."""

    upload: list = field(default_factory=list)
    delete: list = field(default_factory=list)

    @property
    def empty(self):
        return not self.upload and not self.delete


def remote_entries(tree):
    """Return the files and folders of the project tree: path -> (kind, id)."""
    found = {}

    def walk(folder, prefix):
        for kind, key in (("doc", "docs"), ("file", "fileRefs")):
            for item in folder.get(key, []):
                found[prefix + item["name"]] = (kind, item["_id"])
        for sub in folder.get("folders", []):
            found[prefix + sub["name"]] = ("folder", sub["_id"])
            walk(sub, prefix + sub["name"] + "/")

    walk(tree["rootFolder"][0], "")
    return found


def check_remote_path(path):
    """Raise unless `path` (from a ZIP file) stays inside the folder it is written to."""
    parts = path.split("/")
    if (
        not path
        or "\\" in path
        or "\0" in path
        or ":" in parts[0]
        or any(part in ("", ".", "..") or part.lower() == ".git" for part in parts)
    ):
        raise OverleafError(f"The project contains a path that cannot be written: {path!r}")


def read_zip(data):
    """Return the files of a ZIP file: path -> bytes. Checksums are verified."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files = {}
            for info in archive.infolist():
                if info.is_dir():
                    continue
                check_remote_path(info.filename)
                files[info.filename] = archive.read(info)
            return files
    except zipfile.BadZipFile as exc:
        raise OverleafError(f"The download is damaged: {exc}") from exc


def size(number):
    """Return a number of bytes for people."""
    return (
        f"{number} bytes" if number < 1000 else f"{number / 1e3:.0f} kB" if number < 1e6 else f"{number / 1e6:.1f} MB"
    )


def snapshot(client, project_id):
    """Return all files of the project (path -> bytes) and its tree.

    The ZIP must hold exactly the files of the tree. Somebody may add a file between the two requests, so this is
    tried a few times.
    """
    for attempt in range(1, SNAPSHOT_TRIES + 1):
        client.note("downloading the project ...")
        files = read_zip(client.download_project(project_id))
        client.note(
            f"{len(files)} file{'' if len(files) == 1 else 's'}, {size(sum(map(len, files.values())))}; "
            "comparing with Overleaf's list of files ..."
        )
        tree = client.project_tree(project_id)
        expected = {p for p, (kind, _) in remote_entries(tree).items() if kind != "folder"}
        if expected == set(files):
            return files, tree
        if attempt < SNAPSHOT_TRIES:
            client.note("they differ (somebody may be adding files); trying again ...")
            time.sleep(2 * attempt)
    missing, extra = sorted(expected - set(files)), sorted(set(files) - expected)
    raise OverleafError(
        "The download does not agree with the project's file tree{}{}. Try again later.".format(
            "; missing in the download: " + ", ".join(missing) if missing else "",
            "; unknown to the tree: " + ", ".join(extra) if extra else "",
        )
    )


def blob_hash(content):
    """Return git's hash of a file; Overleaf uses the same for files that are not documents."""
    return hashlib.sha1(b"blob %d\0" % len(content) + content, usedforsecurity=False).hexdigest()


def remote_hashes(tree):
    """Return the hashes of the files that are not documents: path -> hash."""
    found = {}

    def walk(folder, prefix):
        for item in folder.get("fileRefs", []):
            found[prefix + item["name"]] = item.get("hash")
        for sub in folder.get("folders", []):
            walk(sub, prefix + sub["name"] + "/")

    walk(tree["rootFolder"][0], "")
    return found


def look_at(client, project_id, expected):
    """Return the project's files as far as `expected` concerns them (path -> contents it may have), and its tree.

    Exactly these files are read, by their hash if Overleaf has one. Of all others, only the names are in the result
    (with None).
    """
    tree = client.project_tree(project_id)
    hashes = remote_hashes(tree)
    found = {}
    for path, (kind, entity_id) in remote_entries(tree).items():
        if kind == "folder":
            continue
        found[path] = None
        if path not in expected:
            continue
        known = {blob_hash(content): content for content in expected[path] if content is not None}
        if kind == "file" and hashes.get(path) in known:
            found[path] = known[hashes[path]]
        elif kind == "file":
            found[path] = client.read_file(project_id, entity_id)
        else:
            found[path] = client.read_doc(project_id, entity_id)
    return found, tree


def make_plan(wanted, remote, base):
    """Return the `Plan` that makes the project `wanted` (path -> bytes), knowing that it was `base`.

    Only what differs between the two is sent. `RemoteChanged` is raised if one of these files is on Overleaf
    neither as in `base` nor as wanted. Other files on Overleaf (ignored ones, or new) are left alone.
    """
    changes = {p: wanted.get(p) for p in {*base, *wanted} if base.get(p) != wanted.get(p)}
    conflicts = sorted(p for p, content in changes.items() if remote.get(p) not in (base.get(p), content))
    if conflicts:
        raise RemoteChanged(conflicts)
    plan = Plan()
    for path, content in sorted(changes.items()):
        if remote.get(path) != content:
            (plan.delete if content is None else plan.upload).append(path)
    return plan


def check_plan(plan, local, remote):
    """Raise before anything is sent if Overleaf cannot hold the result."""
    for path in plan.upload:
        parts = path.split("/")
        for part in parts:
            if BAD_CHARACTERS.search(part) or part != part.strip() or part in ("", ".", ".."):
                raise LocalError(f"Overleaf does not allow the name {path!r}.")
            if len(part) > MAX_NAME:
                raise LocalError(f"A name is longer than {MAX_NAME} characters: {path}")
        if len(parts) == 1 and path in BLOCKED:
            raise LocalError(f"Overleaf does not allow the name {path!r}.")
        if len(local[path]) > MAX_SIZE:
            raise LocalError(f"{path} is larger than {MAX_SIZE // 2**20} MB.")
    result = (set(remote) - set(plan.delete)) | set(plan.upload)
    for path in sorted(result):
        parents = path.split("/")[:-1]
        for depth in range(1, len(parents) + 1):
            if "/".join(parents[:depth]) in result:
                raise LocalError("{} would be a file and a folder.".format("/".join(parents[:depth])))


def apply_plan(client, project_id, plan, local, tree, report=lambda word, path: None):
    """Carry out `plan`: uploads first, then deletions.

    So an interruption leaves too many files rather than too few. The exception
    is a file that takes the place of a folder, or the reverse.
    """
    entries = remote_entries(tree)
    folders_first, files_first = [], []
    for path in plan.upload:
        if entries.get(path, ("",))[0] == "folder":
            folders_first.append(path)
        parents = path.split("/")[:-1]
        for depth in range(1, len(parents) + 1):
            prefix = "/".join(parents[:depth])
            if entries.get(prefix, ("folder",))[0] != "folder" and prefix not in files_first:
                files_first.append(prefix)

    def remove(path):
        kind, entity_id = entries[path]
        client.delete_entity(project_id, kind, entity_id)

    early = {p for p in plan.delete if p in files_first or any(p.startswith(f + "/") for f in folders_first)}
    for path in sorted(early):
        report("delete", path)
        remove(path)
    for path in folders_first:
        # Deleting a folder is recursive: look again that nothing new is in it.
        current = remote_entries(client.project_tree(project_id))
        if any(p.startswith(path + "/") and kind != "folder" for p, (kind, _) in current.items()):
            raise RemoteChanged([path])
        remove(path)
    if early or folders_first:
        tree = client.project_tree(project_id)
    for number, path in enumerate(plan.upload, 1):
        report("upload", f"{path} ({number} of {len(plan.upload)}, {size(len(local[path]))})")
        client.upload_file(project_id, tree, path, local[path])
    for path in plan.delete:
        if path not in early:
            report("delete", path)
            remove(path)
