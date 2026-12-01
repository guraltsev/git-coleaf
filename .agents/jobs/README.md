# Jobs

This folder holds job descriptions: work orders for long agent work, one file each (`NN_<topic>.md`). Finished
jobs move to `_done/`.

## Writing a job

A job file says, in whatever form suits the project and the work: what the job delivers, what to read first, what
it may and may not change, and how to tell it is done. Keep it as short as the work allows.

## Carrying out a job

- Read the job file whole, and what it says to read first. The design notes it names are decided: do not reopen
  them.
- Change only what its scope allows.
- Pass its gate (the commands and their expected results) before calling it done.
- End with the report the job asks for: the commits, the gate output, every deviation from the scope or the design
  with its reason, open points.
- Never merge, force-push or rewrite history.

## Launching a job as a subagent

- One job per subagent; give it the job file's path and this README.
- When it returns, verify it yourself; do not trust its summary: run the gate, and check with `git log --stat`
  that it changed only what the scope allows.
- If something fails, continue the same subagent with the exact failing output, at most twice; then stop and
  report.
- On success, move the job file to `_done/` and commit `jobs: job NN done`.
