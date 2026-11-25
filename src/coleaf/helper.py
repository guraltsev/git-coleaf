"""`git-remote-coleaf`: what git runs for a remote with the address coleaf::<project> (gitremote-helpers(7)).

Commands come on standard input, answers go to standard output, everything for people to standard error. The remote has
one branch, main, and no tags. The objects are made in this repository while the refs are listed, so that there is
nothing left to fetch afterwards.
"""

import sys

from coleaf import excludes, explain, repo
from coleaf import project as project_
from coleaf.account import connect
from coleaf.client import NotLoggedIn, OverleafError

MAIN = "refs/heads/main"


def say(message):
    print("coleaf: " + message, file=sys.stderr, flush=True)


class Helper:
    """One run of the helper."""

    def __init__(self, address, stdin, stdout):
        self.project = repo.project_id(address)
        if self.project is None:
            raise repo.RepoError(f"{address!r} is not an Overleaf project; use coleaf::<address or id of the project>.")
        self.stdin, self.stdout = stdin, stdout
        self.client = None
        self.held = set()
        self.dry_run = False
        self.quiet = False

    def answer(self, *lines):
        self.stdout.write("".join(line + "\n" for line in lines))
        self.stdout.flush()

    def snapshot(self):
        self.client = self.client or connect()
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
                before = repo.commit_of(repo.ref(self.project))
                self.note("asking Overleaf what the project holds ...")
                commit, self.held = repo.record(
                    self.project, self.snapshot()[0], self.hidden, excludes.held(self.project)
                )
                excludes.set_held(self.project, self.held)
                self.report(before, commit)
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

    def hidden(self, paths):
        """Return those of `paths` that this remote does not get."""
        return excludes.matching(paths, excludes.files_for(self.project))

    def note(self, message):
        """Say something that `--quiet` leaves out."""
        if not self.quiet:
            say(message)

    def report(self, before, now):
        """Say what changed on Overleaf."""
        if before is None or before == now:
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
        if excludes.orphans() and not excludes.files_for(self.project):
            names = ", ".join(str(path) for path in excludes.orphans())
            raise repo.RepoError(f"{names} belongs to no remote; was it renamed? Rename its folder or delete it first.")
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
            remote, tree = self.snapshot()
            if force:
                before |= {path: remote[path] for path in released if path in remote}
            plan = project_.make_plan(after, remote, before)
        project_.check_plan(plan, after, remote)
        if self.dry_run:
            for word, paths in (("upload", plan.upload), ("delete", plan.delete)):
                for path in paths:
                    say(f"would {word} {path}")
            return
        if not plan.empty:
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


def main(argv):
    if len(argv) != 3:
        print("git runs this program, for remotes with an address coleaf::<project>.", file=sys.stderr)
        return 2
    for stream in (sys.stdin, sys.stdout):
        stream.reconfigure(encoding="utf-8", newline="\n", errors="surrogateescape")
    try:
        Helper(argv[2], sys.stdin, sys.stdout).run()
    except NotLoggedIn as exc:
        say(f"{exc} Run: git coleaf login")
        return 1
    except (OverleafError, repo.RepoError) as exc:
        say(str(exc))
        return 1
    return 0
