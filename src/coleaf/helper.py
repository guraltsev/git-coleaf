"""`git-remote-coleaf`: what git runs for a remote with the address coleaf::<project> (gitremote-helpers(7)).

Commands come on standard input, answers go to standard output, everything for people to standard error. The remote has
one branch, main, and no tags. The objects are made in this repository while the refs are listed, so that there is
nothing left to fetch afterwards.
"""

import contextlib
import sys
import threading
import time

from coleaf import excludes, explain, repo, seen
from coleaf import project as project_
from coleaf.account import connect
from coleaf.client import NotLoggedIn, OverleafError

MAIN = "refs/heads/main"
# Up to so many files are read one by one; for more, the whole project is downloaded.
SINGLE_FILES = 20


def say(message):
    print("coleaf: " + message.replace("\n", "\ncoleaf: "), file=sys.stderr, flush=True)


@contextlib.contextmanager
def patience(note, state=lambda: "", every=5.0):
    """Say every few seconds that this still goes on."""
    done = threading.Event()

    def speak():
        start = time.monotonic()
        while not done.wait(every):
            parts = [f"{time.monotonic() - start:.0f} s", state(), "Ctrl-C stops, nothing is lost"]
            note(f"... still waiting for Overleaf ({'; '.join(filter(None, parts))})")

    thread = threading.Thread(target=speak, daemon=True)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join()


class Helper:
    """One run of the helper."""

    def __init__(self, remote, address, stdin, stdout):
        self.remote = remote
        self.project = repo.project_id(address)
        if self.project is None:
            raise repo.RepoError(f"{address!r} is not an Overleaf project; use coleaf::<address or id of the project>.")
        self.stdin, self.stdout = stdin, stdout
        self.client = None
        self.held = set()
        self.version = None
        self.dry_run = False
        self.quiet = False

    def answer(self, *lines):
        self.stdout.write("".join(line + "\n" for line in lines))
        self.stdout.flush()

    def snapshot(self):
        self.client = self.client or connect()
        self.client.note = self.note
        with patience(self.note, lambda: self.client.state):
            return project_.snapshot(self.client, self.project)

    def run(self):
        pushes = []
        for line in self.stdin:
            word, _, rest = line.rstrip("\n").partition(" ")
            if word == "capabilities":
                self.answer("option", "fetch", "push", "")
            elif word == "option":
                self.answer(self.option(*rest.split(" ", 1)))
            elif word == "list":
                if repo.text("rev-parse", "--absolute-git-dir", check=False) is None:
                    raise repo.RepoError("this needs a git repository (git init).")
                excludes.require(self.remote, self.project)
                before = repo.commit_of(repo.ref(self.project))
                commit = self.look(before)
                self.answer(f"{commit} {MAIN}", f"@{MAIN} HEAD", "")
            elif word == "fetch":
                self.fetching = True
            elif word == "push":
                pushes.append(rest)
            elif word == "" and pushes:
                self.answer(*(self.push(spec) for spec in pushes), "")
                pushes = []
            elif word == "" and getattr(self, "fetching", False):
                self.fetching = False
                self.answer("")
            elif word == "":
                return
            else:
                raise repo.RepoError(f"unknown command of git: {line!r}")

    def look(self, before):
        """Record what the project holds now; return the commit."""
        known = seen.version(self.project)
        self.client = self.client or connect()
        self.client.note = self.note
        self.note("asking Overleaf for the version of the project ...")
        with patience(self.note, lambda: self.client.state):
            self.version = self.client.version(self.project)
        if known is not None and known == self.version:
            self.held = excludes.held(self.project)
            self.note(f"nothing has changed on Overleaf (version {known}); no download is needed.")
            return before
        files = self.snapshot()[0]
        commit, self.held = repo.record(self.project, files, self.hidden, excludes.held(self.project))
        excludes.set_held(self.project, self.held)
        seen.remember(self.project, self.version)
        self.report(before, commit)
        return commit

    def look_again(self, before, after):
        """Return what the project has now where a push concerns it, and its tree."""
        concerned = {*before, *after}
        self.note("looking again, before anything is sent ...")
        if len(concerned) > SINGLE_FILES:
            return self.snapshot()
        expected = {path: (before.get(path), after.get(path)) for path in concerned}
        with patience(self.note, lambda: self.client.state):
            return project_.look_at(self.client, self.project, expected)

    def settle(self, plan, after):
        """After a push: if Overleaf has exactly what was sent, and nobody else changed anything, remember its version."""
        version = None
        touched = {*plan.upload, *plan.delete}
        if self.version is not None and len(touched) <= SINGLE_FILES:
            with contextlib.suppress(OverleafError):  # then the next fetch downloads
                changed = self.client.changed_since(self.project, self.version)
                if changed is not None and changed[1] <= touched:
                    expected = {path: (after.get(path),) for path in touched}
                    now, _ = project_.look_at(self.client, self.project, expected)
                    if all(path in now and now[path] == after[path] for path in plan.upload) and not (
                        set(plan.delete) & set(now)
                    ):
                        version = changed[0]
        seen.advance(self.project, version, seen.downloaded(self.project))

    def hidden(self, paths):
        """Return those of `paths` that this remote does not get."""
        return excludes.matching(paths, excludes.files_for(self.project))

    def note(self, message):
        """Say something that `--quiet` leaves out."""
        if not self.quiet:
            say(message)

    def report(self, before, now):
        """Say what changed on Overleaf."""
        if before is None:
            self.note("downloaded for the first time.")
            return
        if before == now:
            self.note("nothing has changed on Overleaf since you last asked.")
            return
        files = explain.changed(before, now)
        self.note(f"{explain.plural(len(files), 'file')} changed on Overleaf since you last asked:")
        for line in explain.some(files):
            self.note(line)

    def option(self, name, value=""):
        if name == "dry-run":
            self.dry_run = value == "true"
        elif name == "verbosity":
            self.quiet = int(value) < 1
        elif name not in ("progress", "followtags"):
            return "unsupported"
        return "ok"

    def push(self, spec):
        """Carry out one refspec; return the answer for git."""
        force = spec.startswith("+")
        source, _, target = spec.lstrip("+").partition(":")
        if target != MAIN:
            kind = "tags" if target.startswith("refs/tags/") else "other branches"
            return f"error {target} an Overleaf project has only the branch main, no {kind}"
        if not source:
            return f"error {target} the branch main of an Overleaf project cannot be deleted"
        try:
            self.upload(repo.commit_of(source), force)
        except project_.RemoteChanged as exc:
            say(str(exc))
            say("Run git pull, then push again (git coleaf guide conflicts).")
            say("If that changes nothing, git ignores these files there: delete them on Overleaf, or use --force.")
            return f"error {target} fetch first"
        except (OverleafError, repo.RepoError) as exc:
            say(str(exc))
            say("Nothing is lost. If some files were sent already, git pull, then push again.")
            return f"error {target} the upload failed"
        return f"ok {target}"

    def upload(self, commit, force):
        old = repo.commit_of(repo.ref(self.project))
        if commit is None or old is None:
            raise repo.RepoError("there is nothing to push.")
        if not force and not repo.is_ancestor(old, commit):
            raise repo.RepoError("Overleaf has changes that this commit does not contain; fetch first.")
        hidden = self.hidden({*repo.entries(repo.tree_of(old)), *repo.entries(repo.tree_of(commit))})
        before, after = repo.changed_blobs(old, commit, hidden)
        released = self.held - hidden  # excluded before and not now: to be sent as new files
        before = {path: content for path, content in before.items() if path not in released}
        after |= repo.blobs(commit, released)
        if not repo.git("ls-tree", commit):
            raise repo.RepoError("the commit has no files.")
        if not before and not after:
            plan, remote, tree = project_.Plan(), {}, None
        else:  # look again: a pre-push hook may have taken its time
            remote, tree = self.look_again(before, after)
            if force:
                before |= {path: remote[path] for path in {*before, *after} if path in remote}
            plan = project_.make_plan(after, remote, before)
        project_.check_plan(plan, after, remote)
        if self.dry_run:
            for word, paths in (("upload", plan.upload), ("delete", plan.delete)):
                for path in paths:
                    say(f"would {word} {path}")
            return
        if not plan.empty:
            with patience(self.note, lambda: self.client.state):
                project_.apply_plan(
                    self.client,
                    self.project,
                    plan,
                    after,
                    tree,
                    lambda word, path: self.note(f"{word} {path}"),
                )
        if plan.empty:
            self.note("no file differs; nothing was sent.")
        else:
            self.note(f"sent {explain.plural(len(plan.upload), 'file')}, deleted {len(plan.delete)}.")
        kept = hidden & set(repo.entries(repo.tree_of(commit)))
        excludes.set_held(self.project, self.held | kept)
        if commit != old:
            repo.move(self.project, commit, old, "push")
        excludes.set_held(self.project, kept)
        if not plan.empty:
            self.settle(plan, after)
        elif commit != old:
            seen.advance(self.project, self.version, seen.downloaded(self.project))


def main(argv):
    if len(argv) != 3:
        print("git runs this program, for remotes with an address coleaf::<project>.", file=sys.stderr)
        return 2
    for stream in (sys.stdin, sys.stdout):
        stream.reconfigure(encoding="utf-8", newline="\n", errors="surrogateescape")
    try:
        Helper(argv[1], argv[2], sys.stdin, sys.stdout).run()
    except KeyboardInterrupt:
        say("stopped. If files were being sent, git pull, then push again.")
        return 130
    except NotLoggedIn as exc:
        say(f"{exc} Run: git coleaf login")
        return 1
    except (OverleafError, repo.RepoError) as exc:
        say(str(exc))
        return 1
    return 0
