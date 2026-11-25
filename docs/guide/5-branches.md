# branches: trying something, and working with GitHub as well

Overleaf has one branch, `main`. Your repository can have as many as you like:

    git switch -c new-section        # try something; commit as usual
    git switch main                  # back; your coauthors see nothing of it
    git pull
    git merge new-section            # done: take it into main
    git push

**A second remote** (GitHub, GitLab, a server) keeps the full history, with all branches:

    git remote add origin ADDRESS
    git push origin --all

    git pull overleaf main           # what coauthors did on Overleaf
    git push overleaf                # to Overleaf
    git push origin                  # to GitHub

**A fork on GitHub**, or pull requests there: review and merge them on GitHub as usual, then carry the result over:

    git pull origin main
    git pull overleaf main
    git push overleaf
    git push origin main

One person should do that carrying over, or everyone who does should pull from both first.
