"""`git coleaf`: what git has no command for. Fetching and pushing are git's own commands."""

import argparse
import getpass
import re
import subprocess
import sys
from pathlib import Path

from coleaf import __version__, excludes, explain, keepalive, logins, repo
from coleaf.account import connect, is_valid, log_in
from coleaf.client import NotLoggedIn, OverleafError

DISCLAIMER = "Whether Overleaf's terms allow your use is your responsibility; see the disclaimer in the README."


HOW_TO_LOG_IN = """\
1. Log in at https://www.overleaf.com/project in your browser. Best in a private window, which you close afterwards
   without logging out: logging out in the browser ends this login too.
2. Press F12. Firefox: Storage. Chrome, Edge: Application. Safari: Storage (Develop menu on).
3. Cookies > https://www.overleaf.com > overleaf_session2: copy its value. It starts with s%3A.
It gives access to your Overleaf account: do not show it to anybody, and do not write it into a command.
"""


class Failure(Exception):
    """A message for the user; `code` is the exit status."""

    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


def resolve(given):
    """Return the id of the project given by address, id or name."""
    found = repo.project_id(given)
    if found:
        return found
    same = [p["id"] for p in connect().projects() if p["name"] == given]
    if not same:
        raise Failure(f"There is no active project {given!r} (git coleaf list).")
    if len(same) > 1:
        raise Failure(f"Several projects are called {given!r}; give an id: {', '.join(same)}")
    return same[0]


def run_git(*args, cwd):
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False)
    if done.returncode != 0:
        raise Failure(f"git {args[0]}: {done.stderr.strip()}")
    return done.stdout.strip()


def command_init(args):
    """Make a repository if there is none, and register the project as a remote."""
    project = resolve(args.project)
    folder = Path(args.folder)
    folder.mkdir(parents=True, exist_ok=True)
    inside = (
        subprocess.run(["git", "rev-parse", "--git-dir"], cwd=folder, capture_output=True, check=False).returncode == 0
    )
    if not inside:
        run_git("init", "-q", "-b", "main", cwd=folder)
        print(f"Made a repository in {folder.resolve()}.")
    branch = run_git("symbolic-ref", "--short", "HEAD", cwd=folder)
    name = args.remote
    run_git("remote", "add", name, f"coleaf::https://www.overleaf.com/project/{project}", cwd=folder)
    settings = {
        f"remote.{name}.tagOpt": "--no-tags",
        # Plain `git push overleaf` sends this branch. Other commands that go through all remotes leave Overleaf alone.
        f"remote.{name}.push": f"refs/heads/{branch}:refs/heads/main",
        f"remote.{name}.skipFetchAll": "true",
    }
    upstream = subprocess.run(
        ["git", "config", f"branch.{branch}.remote"], cwd=folder, capture_output=True, check=False
    )
    if upstream.returncode != 0 and not inside:
        settings.update({f"branch.{branch}.remote": name, f"branch.{branch}.merge": "refs/heads/main"})
    # Without this, `git pull` refuses to run when both sides have changed, until one has chosen how to join them.
    chosen = subprocess.run(["git", "config", "pull.rebase"], cwd=folder, capture_output=True, check=False)
    if chosen.returncode != 0:
        settings[f"branch.{branch}.rebase"] = "false"
    for key, value in settings.items():
        run_git("config", key, value, cwd=folder)
    print(f"Added the remote {name}. Nothing has been sent or downloaded yet.")
    if folder != Path():
        print(f"Next: cd {folder}")
    print(f"Next: say which files {name} does not get; until then it does not work. " + excludes.how_to_make(name))
    if inside:
        print("Then: git coleaf guide existing")
    else:
        print("Then: git pull")
        print("New to this? git coleaf guide daily")


def command_guide(args):
    """Print the guide."""
    found = explain.guide(args.topic)
    if found is None:
        raise Failure(f"There is no topic {args.topic!r}. Topics: {', '.join(explain.topics())}", 2)
    print(found)


def command_status(_args):
    """Say where this repository and Overleaf stand."""
    print("\n".join(explain.status()))


def command_doctor(_args):
    """Check the installation, the login and the settings."""
    result = explain.doctor()
    for ok, line in result:
        print(f"{'ok' if ok else 'PROBLEM':<8} {line}")
    if not all(ok for ok, _ in result):
        raise Failure("There are problems (above).")


def command_exclude(args):
    """Show the exclude file of a remote; make it only if asked to."""
    project_of_remote(args.remote)
    path = excludes.file_of(args.remote)
    if args.make and not excludes.create(args.remote, args.make == "blank"):
        raise Failure(f"It is there already; edit it: {path}")
    if not path.is_file():
        raise Failure(f"The remote {args.remote} has no exclude file yet.\n{excludes.how_to_make(args.remote)}")
    print(f"{path}\n{path.read_text(encoding='utf-8').rstrip() or '(blank: every tracked file is sent)'}")


def project_of_remote(name):
    address = repo.text("config", f"remote.{name}.url", check=False)
    found = repo.project_id(address) if address and address.startswith("coleaf:") else None
    if found is None:
        raise Failure(f"The remote {name!r} is not an Overleaf project.")
    return found


def command_base(args):
    """Say from which commit the project was made, when git cannot know."""
    project = project_of_remote(args.remote)
    commit = repo.commit_of(args.commit)
    if commit is None:
        raise Failure(f"{args.commit} is not a commit.")
    old = repo.commit_of(repo.ref(project))
    if old is not None and old != commit and not args.force:
        raise Failure(f"The project is already known to be at {old[:12]}; --force replaces that.")
    repo.move(project, commit, old, "base")
    print(f"The next fetch compares the project with {commit[:12]}.")


def command_list(args):
    """List the projects of the account."""
    for item in sorted(connect().projects(), key=lambda p: p.get("lastUpdated") or "", reverse=True):
        print(f"{(item.get('lastUpdated') or '')[:16].replace('T', ' '):<16}  {item['id']}  {item['name']}")


def login_path(args):
    if not args.local:
        return logins.global_path()
    path = logins.repository_path()
    if path is None:
        raise Failure("--local needs a git repository: the login is kept in its git folder.")
    return path


def command_login(args):
    """Log in, or find that the login is still valid."""
    path = login_path(args)
    if not args.new and logins.load(path) is not None:
        if is_valid(path):
            logins.remember(path)
            print(f"The login is valid ({path}).")
            return
        print("The login has expired.")
    print(HOW_TO_LOG_IN, flush=True)
    try:
        if sys.stdin.isatty():
            pasted = getpass.getpass("Paste the value (it is not shown), then Enter: ")
        else:
            pasted = sys.stdin.readline()
    except (EOFError, KeyboardInterrupt):
        raise Failure("The login was not completed.") from None
    number = log_in(path, pasted)
    print(f"Logged in, with access to {explain.plural(number, 'project')}; saved in {path}.\n{DISCLAIMER}")
    if logins.path_in_use() != path:
        print(
            f"Note: in this repository {logins.path_in_use()} is used instead (git coleaf logout --local removes it)."
        )


def command_logout(args):
    """Delete a login from this computer."""
    path = login_path(args)
    if not path.is_file():
        raise Failure(f"There is no login in {path}.")
    path.unlink()
    print(f"Removed {path}.")


def command_keepalive(args):
    """Keep the logins from expiring while you use them."""
    if args.action == "on":
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", args.time):
            raise Failure("--time must be HH:MM.", 2)
        print(f"On, daily at {args.time} ({keepalive.turn_on(args.time)}).")
    elif args.action == "off":
        print("Off." if keepalive.turn_off() else "It was not on.")
    elif args.action == "run":
        results = keepalive.run(is_valid, print).values()
        if any(result.startswith("error") for result in results):
            raise Failure("Some logins could not be checked.")
        if "expired" in results:
            raise Failure("A login has expired. Run: git coleaf login", 4)
    else:
        print(f"schedule: {keepalive.schedule() or 'off'}")
        last = logins.read_json(keepalive.state_path(), {})
        for path in logins.known():
            check = last.get(str(path))
            state = f"{check['when'][:16].replace('T', ' ')} {check['result']}" if check else "never checked"
            print(f"{'*' if path == logins.path_in_use() else ' '} {path}  {state}")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="git coleaf",
        description="An Overleaf project as a git remote. Use git itself to fetch, pull and push.",
        epilog="git-coleaf install [--yes] [--ff] (from the checkout) puts the programs on PATH, and says when the "
        "checkout's upstream has newer commits; --ff pulls them first (fast-forward only) and installs that version. "
        "git-coleaf uninstall removes them.",
    )
    parser.add_argument("--version", action="version", version=f"git-coleaf {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    guide = sub.add_parser("guide", help="learn: start, daily, conflicts, ... (without a topic: the list)")
    guide.add_argument("topic", nargs="?")
    guide.set_defaults(run=command_guide)
    sub.add_parser("status", help="say in words where you and Overleaf stand, and the next step").set_defaults(
        run=command_status
    )
    sub.add_parser("doctor", help="check the installation, the login and the settings").set_defaults(run=command_doctor)
    init = sub.add_parser("init", help="register a project as a remote (makes a repository if there is none)")
    init.add_argument("project", help="its address, id or name")
    init.add_argument("folder", nargs="?", default=".", help="default: the current one")
    init.add_argument("--remote", default="overleaf", metavar="NAME", help="name of the remote (default: overleaf)")
    exclude = sub.add_parser("exclude", help="show the list of files a remote does not get, or make it")
    exclude.add_argument("--remote", default="overleaf", metavar="NAME")
    exclude.set_defaults(run=command_exclude)
    make = exclude.add_mutually_exclusive_group()
    for word, text in (("suggested", "make it, with the suggested list"), ("blank", "make it, blank")):
        make.add_argument("--" + word, dest="make", action="store_const", const=word, help=text)
    init.set_defaults(run=command_init)
    base = sub.add_parser("base", help="say from which commit the project was made")
    base.add_argument("commit")
    base.add_argument("--remote", default="overleaf", metavar="NAME")
    base.add_argument("--force", action="store_true")
    base.set_defaults(run=command_base)
    helper = sub.add_parser("help", help="this help, or that of a command")
    helper.add_argument("topic", nargs="?", metavar="COMMAND")
    helper.set_defaults(run=lambda args: build_parser().parse_args([args.topic, "-h"] if args.topic else ["-h"]))
    sub.add_parser("list", help="list your projects").set_defaults(run=command_list)
    login = sub.add_parser("login", help="log in to Overleaf, by pasting the cookie of your browser")
    login.add_argument("--new", action="store_true", help="also if the login is still valid")
    logout = sub.add_parser("logout", help="delete a login from this computer")
    for command, run in ((login, command_login), (logout, command_logout)):
        command.add_argument("--local", action="store_true", help="of this repository only, kept in its git folder")
        command.set_defaults(run=run)
    alive = sub.add_parser("keepalive", help="keep the logins from expiring while you use them")
    alive.add_argument("action", choices=("on", "off", "status", "run"))
    alive.add_argument("--time", default="09:00", metavar="HH:MM", help="for on (default: 09:00)")
    alive.set_defaults(run=command_keepalive)
    return parser


def main(argv):
    parser = build_parser()
    args = parser.parse_args(argv[1:])
    if args.command is None:
        parser.print_help()
        print("\nNew here? git coleaf guide start")
        return 0
    try:
        args.run(args)
    except Failure as exc:
        print(f"git-coleaf: {exc}", file=sys.stderr)
        return exc.code
    except NotLoggedIn as exc:
        print(f"git-coleaf: {exc} Run: git coleaf login", file=sys.stderr)
        return 4
    except (OverleafError, repo.RepoError, keepalive.ScheduleError) as exc:
        print(f"git-coleaf: {exc}", file=sys.stderr)
        return 1
    return 0
