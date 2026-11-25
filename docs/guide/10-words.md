# words: git in one minute

- **repository**: a folder with a history, kept in its hidden folder `.git`.
- **commit**: a saved state of all tracked files, with a message. `git commit` makes one, on this computer only.
- **remote**: another place with the same project. Here: Overleaf, under the name `overleaf`.
- **pull**: get the remote's commits and join them with yours. It is **fetch** (get) and **merge** (join).
- **push**: send your commits to the remote.
- **branch**: a line of commits with a name. `overleaf/main` is what Overleaf had when you last asked.
- **conflict**: two changes of the same lines, which git leaves to you.
- **tracked**: known to git, because you once ran `git add` on it.

What is special about Overleaf: it has files but no commits. git-coleaf remembers, in your repository, which commit
Overleaf is at. Whatever others changed since becomes one commit, "Changes on Overleaf". Your commits reach Overleaf only
as files: coauthors do not see your messages.

To learn git itself: https://git-scm.com/book
