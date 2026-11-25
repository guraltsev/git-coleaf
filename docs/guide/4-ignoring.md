# ignoring: which files go to Overleaf

Every file that git tracks is sent by a push, unless it is held back (below). A file that git does not track never is.

| You want | Put the pattern into |
| --- | --- |
| git to ignore it: files that LaTeX makes (`*.aux`, `*.log`) | `.gitignore` |
| the same, on this computer only: private notes | `.git/info/exclude` |
| git to track it, and Overleaf not to get it: `CLAUDE.md`, scripts | `.git/info/exclude-remote-branch/overleaf/main/exclude` |

The third is for one remote: `<remote>/<branch>/exclude`, and Overleaf's only branch is main. Other remotes, such as
GitHub, still get these files. `git coleaf status` shows what is held back. All three use the same syntax (https://git-scm.com/docs/gitignore).

What is held back is not sent, not downloaded, and not deleted on either side. If Overleaf has the file already, it stays
there as it is: delete it there by hand. If you remove a pattern, the next push sends the file; if Overleaf has another
version, the push is refused, and you choose: delete it there, or `git push --force`.

**Without the file the remote does not work**: nothing is sent or downloaded. It may be blank; then every tracked file is
sent. It is never made by itself:

    git coleaf exclude --suggested    # with a first list: .gitignore, .gitattributes, .agents, AGENTS.md, CLAUDE.md
    git coleaf exclude --blank        # blank
    git coleaf exclude                # show it

The list is **in this clone only**. Make the same one on your other computers. After `git remote rename`, rename its
folder too.

Files on Overleaf that `.gitignore` or `.git/info/exclude` ignore are not downloaded, and not deleted there.

Already tracked by mistake? `git rm --cached FILE` and commit: your copy stays, and the next push deletes it on Overleaf.
