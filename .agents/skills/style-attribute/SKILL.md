---
name: style-attribute
description: Help the author find out and record who wrote what in the project's sources - the agent, the author, or someone or something else - from the style checkpoints, and mark each uncertain interval with the author's own decision. Use when the author asks which changes are theirs, before a digest when intervals are own-commits, external or uncertain, or when the author says something was written by someone else (a coauthor, a file sync, another tool).
---

# Who wrote what

The checkpoints (`agenttools style checkpoint`) separate the agent's work (a "before X" -> "after X" interval) from
the author's (an "after" -> "before" interval). A guard on the project's git decides whether an author interval
counts: `author` (HEAD did not move), `own-commits` (only the author's own plain commits: counted, but to confirm),
`external` (a pull, merge, rebase, another identity, an AI trailer: never counted). Coauthors are never attributed.
A file sync (Syncthing) that changes files without git is not seen by the guard: its changes look like the author's.
This skill is where the author sorts that out.

Input: optionally the files or the passage in question, and what the author already said about them.

## Procedure

1. **List.** `agenttools style checkpoint pairs --all` (every interval since the last digest, with its status), and
   for the files involved `agenttools style checkpoint who FILE --summary` (who last wrote each line, per interval).
2. **Pick the uncertain ones:** `own-commits` and `external` intervals, intervals the author doubts, and passages
   whose attribution matters for what the author asked (a digest, a coauthor's version).
3. **Show each briefly**, one at a time or in a short batch: the interval (labels, dates), why it is uncertain (the
   commits that moved HEAD, the identity, the trailer, or the author's own doubt), and a short excerpt of its diff
   (`agenttools style checkpoint diff A B`, the lines that show the style, not all of it).
4. **The author decides** for each: theirs (`author`), the agent's (`agent`), or neither (`exclude`: a coauthor, a
   sync, another tool, unsure).
5. **Record** each decision: `agenttools style checkpoint mark A..B author|agent|exclude --note "<the author's words>"`.
   A mark overrides the automatic status for `pairs`, `who` and the digest.

## Do not

- Mark anything as the author's without the author's explicit word. Silence, "probably", or "I think so" is not a
  yes: leave it unmarked or mark it `exclude`.
- Guess a coauthor's identity, or record one: there is no coauthor attribution.
- Change any source file or rule file.
