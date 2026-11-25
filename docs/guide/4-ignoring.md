# ignoring: which files go to Overleaf

Every file that git tracks is sent by a push. A file that git does not track never is. So:

- Files that LaTeX makes (`*.aux`, `*.log`, ...): list them in `.gitignore`. Coauthors get that file too.
- Private files (notes, drafts): list them in `.git/info/exclude`, which stays on your computer.
- Already tracked by mistake? `git rm --cached FILE` and commit: your copy stays, and the next push deletes it on
  Overleaf. Earlier commits still have it, but Overleaf has no commits.

It works both ways: a file on Overleaf that these lists ignore is not downloaded, and not deleted there.
