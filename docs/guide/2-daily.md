# daily: the everyday workflow

    git pull                     # 1. start with what your coauthors did
    ...                          # 2. edit, compile
    git add .                    # 3. record your work, as often as you like
    git commit -m "What I did"
    git pull                     # 4. before sending: what did they do meanwhile?
    git push                     # 5. send

If you and they changed different places, git joins the two in step 4 by itself (an editor may open with a message:
save and close it). If you changed the same place, see `git coleaf guide conflicts`.

Where am I?

    git coleaf status            # in words: what is recorded, what is not sent, what to do next
    git status                   # git's own answer

What did the others change?

    git fetch overleaf           # download without touching your files
    git log -p main..overleaf/main
    git merge overleaf/main      # take it

Push when a piece of work is done, not after every line: each push replaces files that others may have open.
