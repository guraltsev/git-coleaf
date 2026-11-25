# conflicts: you and a coauthor changed the same lines

`git pull` then says CONFLICT and names the files. Nothing is lost, and Overleaf is unchanged. In the file you find

    <<<<<<< HEAD
    your version
    =======
    the version on Overleaf
    >>>>>>> ...

1. Edit the file: keep one, or write what should be there, and delete the three marker lines.
2. `git add FILE`, for every file named.
3. `git commit` (keep the message that is offered).
4. `git push`.

To give up and be where you were before the pull: `git merge --abort`.

**"rejected ... (fetch first)" on a push** is not a conflict yet: Overleaf has changes that you do not have. Run
`git pull`, then push again. Do not use `--force`: it replaces their work by yours.
