# undo: something went wrong

Commits are hard to lose. So commit before you try anything.

    git restore FILE                 # forget changes to FILE that are not committed
    git revert COMMIT                # a new commit that undoes an old one; then push
    git merge --abort                # leave a merge with conflicts
    git log                          # find commits (q leaves the list)
    git show COMMIT:FILE             # an old version of a file

**Pushed something wrong?** `git revert HEAD` and `git push`. (A merge: `git revert -m 1 HEAD`.)

**Overwrote a coauthor's work with --force?** What was on Overleaf is still here:

    git reflog show refs/coleaf/PROJECT-ID       # `git coleaf status` shows the id
    git diff COMMIT main

Overleaf also has its own History, in the editor.
