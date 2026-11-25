# ignoring: which files go to Overleaf

Every file that git tracks is sent by a push, unless it is held back (below). A file that git does not track never is.

| You want | Put the pattern into |
| --- | --- |
| git to ignore it: files that LaTeX makes (`*.aux`, `*.log`) | `.gitignore` |
| the same, on this computer only: private notes | `.git/info/exclude` |
| git to track it, and Overleaf not to get it: `CLAUDE.md`, scripts | `.git/info/exclude-remote-branch/overleaf/main/exclude` |

The third is for one remote: `<remote>/<branch>/exclude`, and Overleaf's only branch is main. Other remotes, such as
GitHub, still get these files. `git coleaf init` writes the file with a first list; `git coleaf status` shows what is
held back. All three use the same syntax (https://git-scm.com/docs/gitignore).

What is held back is not sent, not downloaded, and not deleted on either side. If Overleaf has the file already, it stays
there as it is: delete it there by hand. If you remove a pattern, the next push sends the file; if Overleaf has another
version, the push is refused, and you choose: delete it there, or `git push --force`.

The list is **in this clone only**. Make the same one on your other computers; otherwise they send those files. After
`git remote rename`, rename its folder too (a push is refused until you do).

Files on Overleaf that `.gitignore` or `.git/info/exclude` ignore are not downloaded, and not deleted there.

Already tracked by mistake? `git rm --cached FILE` and commit: your copy stays, and the next push deletes it on Overleaf.
