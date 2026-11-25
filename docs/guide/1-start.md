# start: from nothing to the first push

    git coleaf login                          # once per computer: Overleaf's login page in a small window
    git coleaf list                           # your projects
    git coleaf init "My paper" paper          # a folder "paper" with a git repository, connected to the project
    cd paper
    git coleaf exclude --suggested            # which tracked files Overleaf does not get; or --blank for "gets all"
    git pull                                  # download the files

Now edit, then:

    git add .                                 # choose what goes into the next commit: here, all changes
    git commit -m "Rewrite the introduction"  # keep them in the history, on this computer
    git push                                  # send them to Overleaf

Before the first push, `git push --dry-run` lists what would be sent. Nothing is sent until you push, and nothing in
your folder changes until you pull.

Next: `git coleaf guide daily`.
