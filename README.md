# git-coleaf

An [Overleaf](https://www.overleaf.com) project as an ordinary git remote. If you know git, you know how to use it:

```sh
git coleaf init https://www.overleaf.com/project/0123456789abcdef01234567 paper
cd paper
git coleaf exclude --suggested    # which tracked files Overleaf does not get
git pull            # what your coauthors changed on Overleaf, as a commit
git push            # your commits, as files on Overleaf
```

Merging, conflicts, rebasing, `status`, `log` and `diff` are git's own. It needs git and Python; not a paid account.

**Read the [disclaimer](#disclaimer) first.** It is in use with overleaf.com on Linux, and its tests run against an
imitation of Overleaf's server. It has not been tried on Windows or macOS yet. Overleaf can change its site at any time,
which can stop it working until it is adapted.

## Install

From the checkout:

```sh
./git-coleaf install      # puts git-coleaf and git-remote-coleaf into ~/.local/bin; asks first
git coleaf login          # tells you how to copy Overleaf's cookie from your browser, and asks for it
```

It needs Python 3.11 or later with `requests` and `beautifulsoup4`. If your Python has them (Fedora: `sudo dnf install
python3-requests python3-beautifulsoup4`), it uses those; otherwise `install` puts them into `.venv` in the checkout, with
[uv](https://docs.astral.sh/uv/) if there is one. `git-coleaf uninstall` removes everything again.

The programs run from the checkout, so what is checked out is what you use. `install` therefore first asks the checkout's
upstream (`git fetch`, 30 seconds at most, never a password prompt; it changes no files) and, after installing, says when
there are newer commits, with their subjects:

```text
$ ./git-coleaf install --yes
...
Installed. Next: git coleaf login
warning: origin/main has 2 newer commit(s), not in use yet:
  Skip the download when nothing has changed on Overleaf
  Say whether a slow download is arriving, and how much
to pull and install them: /home/me/src/git-coleaf/git-coleaf install --ff
```

To update, pull and install in one step:

```sh
./git-coleaf install --ff          # fast-forwards the checkout, then installs the pulled version; asks first
./git-coleaf install --ff --yes    # without asking
```

The install then runs with the pulled code, so new requirements or programs come from the new version. `--ff` only ever
fast-forwards. When that is not possible it says what to solve, and changes nothing (neither the checkout nor what is
installed):

| `--ff` says | Do |
| --- | --- |
| local changes in the checkout are in the way | commit, stash or undo them (`git stash`), then run it again |
| the checkout has commit(s) of its own | `git rebase` (or `git merge`) in the checkout, then run it again |
| could not ask upstream | check the network or the remote; without `--ff` it installs the checkout as it is |
| no upstream, or not a git repository | nothing to pull from: install without `--ff` |

Without `--ff`, uncommitted changes in the checkout are mentioned too, as they are in use. `./git-coleaf install --help` shows the options.

## The common workflow

Once per project:

```sh
git coleaf init "My paper" paper     # name, address or id of the project; makes the folder "paper"
cd paper
git coleaf exclude --suggested       # which tracked files Overleaf does not get; or --blank
git pull                             # download
```

Every day:

```sh
git pull                             # 1. start with what your coauthors did
# ... edit, compile ...
git add .                            # 2. record your work, as often as you like
git commit -m "Rewrite the introduction"
git pull                             # 3. what did they do meanwhile? git joins it with yours
git push                             # 4. send it
```

```text
 your coauthors              your repository
  in the browser
       |                 edit -> add -> commit
       v                           |
   Overleaf  ----- git pull ---->  |   joins both; asks you only if the same lines changed
   (files)   <---- git push -----  |   refused if Overleaf has something you have not seen
```

| You want to | |
| --- | --- |
| know where you stand, in words | `git coleaf status` |
| see what a push would send | `git push --dry-run` |
| see what the others changed, before taking it | `git fetch overleaf`, then `git log -p main..overleaf/main` |
| try something without showing it | `git switch -c idea`, later `git merge idea` on `main` |
| solve a conflict | edit the file, `git add` it, `git commit`, `git push` |
| undo something you pushed | `git revert HEAD`, `git push` |
| keep the project on GitHub too, also with forks and pull requests | a second remote: `git coleaf guide branches` |

## Learn

New to git or to this? The guide is in the program, and in [docs/guide](docs/guide):

```sh
git coleaf guide           # the topics
git coleaf guide start     # start, daily, conflicts, ignoring, branches, existing, computers, undo, problems, words
git coleaf doctor          # checks the installation, the login and the settings
git coleaf help            # the commands (git itself takes --help)
```

While it works, the program says what it does: what it downloads, what changed on Overleaf (or that nothing did), which
files it sends or deletes, and that it is waiting or trying again. `git push -q` is quiet.

## Register a project

```sh
git coleaf init PROJECT [FOLDER]     # PROJECT: its address, id or name
```

makes a git repository if there is none, adds the remote `overleaf` and sets it up: `git push overleaf` sends the current
branch, tags are left out, `git pull` merges unless you chose otherwise, and commands that fetch from all remotes (as
editors do in the background) skip it. After `git remote add NAME coleaf::ADDRESS`, run `git coleaf exclude --remote NAME --suggested` (or `--blank`);
the other settings are then missing. `git clone` is refused, as it cannot know what to hold back.

**A repository that has files already.** If a commit has exactly the files of the project (but for those held back), it is recognised and you can
pull and push at once. If you know the commit the project was made from, say so before the first fetch: `git coleaf base
COMMIT`. Otherwise git knows of no common past: `git pull --allow-unrelated-histories overleaf main` joins the two,
deletes nothing, and shows each file that differs as a conflict.

## What the remote can do

| | |
| --- | --- |
| Branches | Only `main`. Any local branch can be pushed to it: `git push overleaf topic:main`. |
| Tags | None. |
| History | Overleaf has only files. What changed there between two fetches is one commit, "Changes on Overleaf". Pushed commits stay your commits. |
| `push --dry-run` | Lists the files that would be sent and deleted. |
| `push --force` | Replaces what is on Overleaf. What was there stays in `git reflog show refs/coleaf/PROJECT-ID`. |
| Several computers | If they share another remote, fetch from that one first; pushes from the other computer are then recognised. |

**Tracked files are sent, untracked ones never are.** A file that coauthors add on Overleaf becomes tracked, unless it is
ignored by `.gitignore`, `.git/info/exclude` or your global ignore file; then it stays on Overleaf, untouched.

**Files for other remotes only.** To track a file without Overleaf getting it, put it into
`.git/info/exclude-remote-branch/overleaf/main/exclude` (`<remote>/<branch>/exclude`, with `.gitignore` syntax). Such
files are neither sent, nor downloaded, nor deleted on either side; GitHub and other remotes get them as usual. `git coleaf status` shows what is held back. **Without this file the
remote does not work at all**, so that nothing is sent by oversight; it may be blank. It is never made by
itself: `git coleaf exclude --suggested` or `--blank` makes it, `git coleaf exclude` shows it. The list is in this clone only: make the same one on your other computers.

A push sends only the files that differ, and nothing if one of them was changed on Overleaf in the meantime: git says
"fetch first". A download is compared with the project's file list, because Overleaf's ZIP silently lacks files that
Overleaf failed to read. If an upload breaks off, pull and push again.

**Nothing is downloaded when nothing has changed**: Overleaf counts the changes of a project, and git-coleaf asks for that
number first. If it is the same, a fetch ends there, and a push reads only the files it is about to replace. Otherwise, and
once a day, the whole project is downloaded. `git -c coleaf.full=true fetch` downloads it in any case.

Limits: no symbolic links, submodules, Git LFS files, files over 50 MB, or names that Overleaf refuses. Overleaf stores
text with LF line ends and in UTF-8; the next pull brings such changes. A renamed file is a new one to Overleaf (its
comments stay with the old one), and emptied folders remain there. Between the last check and the upload, some seconds
pass in which somebody can still type into a file you send; that is then only in the project's history on Overleaf.

## Logins

You log in to Overleaf in your own browser, with whatever sign-in you use there, and paste the value of the cookie
`overleaf_session2`; `git coleaf login` says where to find it. The value is not shown while you paste it, is checked with
Overleaf, and does not get into the shell's history (do not put it into a command). It is the browser's session: logging
out there ends it here too, so use a private window and close it without logging out.

The cookie, not your password, is stored in a file that only you can read: in
`~/.local/state/git-coleaf/` (Windows: `%LOCALAPPDATA%`, macOS: `~/Library/Application Support`). With `--local`, for a
second account, it is in `.git/git-coleaf/` and used by that repository only. `git coleaf logout [--local]` removes it.

`git coleaf keepalive on [--time HH:MM]` keeps the login from expiring while you work with Overleaf, with a systemd user
timer (Windows: Task Scheduler). It loads the project list at most once a day, and tries again twice at most if that
fails. It makes no request for a login that you used in the last 20 hours, that you have not used for two weeks, or that
has expired. `git coleaf keepalive status` shows it, `off` removes it.

## How it works

`git-remote-coleaf` is a [remote helper](https://git-scm.com/docs/gitremote-helpers): git runs it for `coleaf::`
addresses. The last known state of a project is the commit `refs/coleaf/PROJECT-ID`.

| File in `src/coleaf` | |
| --- | --- |
| `helper.py` | the conversation with git |
| `repo.py` | files to commits and back |
| `excludes.py` | files held back from a remote |
| `project.py` | complete snapshots, careful uploads |
| `seen.py` | whether a download can be skipped |
| `client.py` | Overleaf's undocumented interface, and nothing else knows it |
| `logins.py`, `account.py`, `keepalive.py` | logging in |
| `explain.py` | the guide, `status`, `doctor` |
| `cli.py`, `boot.py` | `git coleaf`, and starting from the checkout |
| `upstream.py` | whether the checkout is behind its upstream, and `install --ff`; shared with other programs, change it there too |

Tests: `python -m pytest` (real git and the real helper, against `tests/fake_overleaf.py`).

## Disclaimer

**You are responsible for how you use this program.** That includes whether your use is allowed by Overleaf's
[terms](https://www.overleaf.com/legal), by those of your institution if it manages your account, and by the owners of
the projects you change.

**Overleaf's terms may not allow it.** The Acceptable Use Policy (read on 25 November 2026, dated 5 May 2026) restricts
automated access, access "by any means other than our publicly supported interfaces", and use that is not "consistent
with normal, manual human interaction". This program is automated and uses interfaces that Overleaf neither documents
nor supports; `keepalive` sends requests while you are away. Overleaf may limit or close an account, and may change these
interfaces at any time. Read the current terms and decide before you log in. Nothing here is legal advice.

**Your work.** The program uploads, replaces and deletes files in projects that you may share with others. Keep backups.
The authors and maintainers accept no responsibility for lost work, blocked accounts or other consequences.

This project is not affiliated with or endorsed by Overleaf. Overleaf is a trademark of its owner.

## Credits

The access to Overleaf is based on [overleaf-sync](https://github.com/moritzgloeckl/overleaf-sync) by Moritz Glöckl and
its contributors. Written with the help of an LLM (Claude). [MIT License](LICENSE).
