# existing: you have a repository already

    cd my-repository
    git coleaf init "My paper"       # adds the remote "overleaf"; your files and other remotes stay
    git coleaf exclude --suggested   # which tracked files Overleaf does not get; or --blank
    git fetch overleaf

What next depends on what the two have in common:

- **A commit of yours has exactly the files of the project**: it is recognised. `git pull overleaf main`, then push.
- **The project was made from a commit, and edited since**: say so before the first fetch, `git coleaf base COMMIT`.
  Git then merges as if it had always known.
- **Neither**: `git pull --allow-unrelated-histories overleaf main`. Nothing is deleted on either side; files that
  differ are conflicts.

Then look at `git push --dry-run overleaf`: **every tracked file will be on Overleaf** that you do
not hold back (`git coleaf guide ignoring`).
