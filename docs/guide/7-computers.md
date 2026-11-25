# computers: more than one computer

Give the repository a second remote that both computers use (GitHub, a server; see `git coleaf guide branches`) and run
`git coleaf init` on each, then make the same list of files to hold back (`git coleaf guide ignoring`). On arrival, pull from that remote first, then from Overleaf:

    git pull origin main
    git pull overleaf main

Commits that the other computer pushed to Overleaf are then recognised as such. In the other order they first arrive as
"Changes on Overleaf": the files are the same, only the history has an extra commit.

Do not let Dropbox, OneDrive or Syncthing carry the folder `.git`. The login is per computer.
