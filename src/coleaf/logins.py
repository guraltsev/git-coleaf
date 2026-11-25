"""The saved logins: where they are, reading and writing them.

The global one is used by default. A repository can have its own (another account), inside its git folder, where
git never picks it up. A login is never looked for among the files of a project. The local logins are listed in the
data directory, so that the keep-alive knows them.
"""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FILE_NAME = "login.json"


def data_dir():
    """Return the per-user directory of the global login, its browser profile and the list of logins."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
    return base / "git-coleaf"


def global_path():
    return data_dir() / FILE_NAME


def repository_path():
    """Return where the repository of the current folder has its login (existing or not); None outside of one."""
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError:
        return None
    common = done.stdout.strip()
    return Path(common) / "git-coleaf" / FILE_NAME if done.returncode == 0 and common else None


def path_in_use():
    """Return the login to use: the repository's, or the global one."""
    repository = repository_path()
    return repository if repository is not None and repository.is_file() else global_path()


def profile_dir(path):
    """Return the browser profile of a login. Each login has its own: a profile is signed in to one account."""
    return Path(path).parent / "browser-profile"


def load(path):
    """Return the cookie and the CSRF token of a login; None if there is none that can be read."""
    found = read_json(path, {})
    cookie, csrf = found.get("cookie"), found.get("csrf")
    return (cookie, csrf) if isinstance(cookie, str) and cookie and isinstance(csrf, str) else None


def save(path, cookie, csrf):
    """Store a login, readable by its owner only (`write_json` makes the file so)."""
    write_json(path, {"cookie": cookie, "csrf": csrf})


def read_json(path, default):
    try:
        found = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default
    return found if isinstance(found, type(default)) else default


def write_json(path, value):
    """Replace a file of ours whole, so that another process never reads half of it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".")  # made with mode 600
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(value, f, indent=1)
    os.replace(temporary, path)


def list_path():
    return data_dir() / "logins.json"


def known():
    """Return the files of all logins that exist: the global one first, then the local ones."""
    paths = [global_path(), *(Path(p) for p in read_json(list_path(), []) if isinstance(p, str))]
    return [p for p in dict.fromkeys(paths) if p.is_file()]


def usage_path():
    return data_dir() / "usage.json"


def last_use(path):
    """Return when you last used a login yourself (seconds since 1970); 0 if that is not known."""
    value = read_json(usage_path(), {}).get(str(path), 0)
    return value if isinstance(value, (int, float)) else 0


def remember(path):
    """Note that you used a login, and put a local one on the list; those whose file is gone leave it.

    The keep-alive does not call this: its requests are not yours.
    """
    used = {p: t for p, t in read_json(usage_path(), {}).items() if Path(p).is_file()}
    write_json(usage_path(), {**used, str(Path(path).absolute()): time.time()})
    path = Path(path).absolute()
    local = [str(p) for p in known() if p != global_path()]
    if path != global_path() and str(path) not in local:
        write_json(list_path(), [*local, str(path)])
