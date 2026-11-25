# problems: what a message means

| Message | What to do |
| --- | --- |
| `rejected ... fetch first` or `non-fast-forward` | Overleaf has something you do not have: `git pull`, then push. |
| `CONFLICT` | `git coleaf guide conflicts` |
| `You are not logged in`, `login has expired` | `git coleaf login` |
| `not the value of the cookie` | Copy the value of `overleaf_session2`, not its name or another cookie. |
| `Overleaf does not accept that cookie` | Log in again in the browser, and copy the new value. |
| `The download does not agree with the project's file tree` | Overleaf left a file out, or somebody is adding files. Nothing changed here; try again in a minute. |
| every fetch is slow | Only changes need a download, but then of the whole project: large images make it slow. |
| a change on Overleaf does not arrive | Rare: `git -c coleaf.full=true fetch overleaf` downloads everything. |
| `the upload failed` | Some files may have been sent. `git pull`, then `git push`. |
| `refusing to merge unrelated histories` | `git coleaf guide existing` |
| `has no exclude file` | `git coleaf exclude --suggested` (or `--blank`) makes one. After `git remote rename`: rename its folder in `.git/info/exclude-remote-branch`. |
| `Not with git clone` | `git coleaf init PROJECT FOLDER` instead |
| `has only the branch main` | `git push overleaf main`, or `git push overleaf MYBRANCH:main` |
| `Please tell me who you are` | `git config --global user.name "..."`, the same for `user.email` |
| `'coleaf' is not a git command`, `remote helper 'coleaf'` not found | `./git-coleaf install` in the checkout; is `~/.local/bin` on PATH? |
| `No manual entry for git-coleaf` | `git coleaf help` (git keeps `--help` for manual pages) |
| a file appears as changed after a push | Overleaf stores text with LF line ends and UTF-8. Pull once; it stops. |
| `list of projects cannot be read` | Overleaf changed its site, or shows a CAPTCHA: `git coleaf login --new`. |

`git coleaf doctor` checks the installation, the login and the settings of this repository.
