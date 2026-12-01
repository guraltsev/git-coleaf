---
name: style-digest
description: Turn the observations of the author's style, and the author's own edits recorded in checkpoints, into rules - proposed in conversation, decided by the author, written into the project's rules (_docs/style/local.md), or listed for the author to carry to the kit. Use when the author asks to digest the style notes, learn from their edits, update the style rules, or review what has been observed.
---

# Digest the style notes

Input: optionally a scope ("only the observations about proofs", "only this paper"), and whether to harvest the
author's edits (default: yes).

Goal: what has been observed of the author's style becomes rules, each in the right section, in words the
author accepted, and the rule files stay consistent and free of duplicates. The author decides every rule in conversation;
nothing is filled in by hand.

## Read first

1. `_docs/style/local.md`, the installed kits' sections of `AGENTS.md` (their always-on rules), and the headings of
   the kits' guides in `_docs/style/<kit>/` (open a section when a proposal touches it).
2. Every file in `_docs/style/observations/`.
3. `_docs/style/CHANGELOG.md`, if it exists: rules accepted and proposals rejected earlier. Do not propose a
   rejected rule again unless new evidence contradicts the reason it was rejected.

## Procedure

1. **Harvest the author's edits** (skip if the author said so).
   - `agenttools style checkpoint record --label "before digest"`, so that editing since the last task is included.
   - `agenttools style checkpoint pairs` lists each interval of the author's own editing since the last digest, with
     its status. Read only the `author` intervals (automatic or marked) with
     `agenttools style checkpoint diff <after> <before>`. For an `own-commits` interval, ask the author whether it is
     theirs, or run skill `style-attribute`; never use an `external` interval unless the author marked it `author`.
   - Set aside changes of mathematics or of content (a statement, a hypothesis, an argument, a new result, code
     behaviour) and of formatting. Keep changes of wording, organization, notation choices, naming, structure.
   - An edit of text the agent wrote (the interval starts at an "after <task>" checkpoint, and the passage is the
     task's) is `source: edit-of-agent-text`; an edit of the author's own text is `edit-of-own-text`. Write one
     observation per preference you see (`agenttools style observe <slug>`), with one or two before/after pairs as evidence, not one per edit.
   - If the author says an interval holds a coauthor's edits, leave it out and mark it
     (`agenttools style checkpoint mark A..B exclude`).
2. **Group.** Observations that show the same preference form one group. Name, and set aside, contradicting
   observations and one-off taste. A group that contradicts an existing rule is a proposal to relax, scope, or move
   that rule.
3. **Weigh.** A stated preference is enough for a proposal on its own. A correction needs two of the same kind; an
   inferred edit three. Below that, keep the observations for the next digest and say so.
4. **Propose, in conversation**, most evidence first. For each group:
   - the rule, in the words it would have in the file;
   - its section of `_docs/style/local.md` (Always: must hold in everything written, or the work degrades; When
     building something: how to build things, read when building them; Final review: small corrections for a final
     pass) and why;
   - its scope: this project (`_docs/style/local.md`) or every project (a change to the kit, which the author
     carries to the style-kit repository: `_docs/style/<kit>/` is a copy that `agenttools style update` replaces);
   - where it goes (file and section, next to which rule), and one before/after pair as evidence.
   Ask the author to accept, reject, reword, change the section, or change the scope. Batches of five to ten keep the
   conversation short.
5. **Apply what was accepted.** Rewrite the affected section rather than appending to it: merge with the rule already
   there, keep the section ordered by priority, remove what the new rule makes redundant. Keep rule identifiers
   stable; a new rule gets the next free identifier of its family. Move rules between sections when the author asks (a
   rule that turned out minor goes to Final review). For a kit with a linter, a word-level rule may also become a
   pattern rule in the kit's settings (the math kit: a `[[math.extra]]` rule in `.agents/style.d/config.toml`); run the
   linter to see that it matches the passage that prompted it and nothing it should not. Never edit the kit copies
   in `_docs/style/<kit>/` or the `style-*` skills.
6. **Record.**
   - Append to `_docs/style/CHANGELOG.md` one dated line per accepted or rejected proposal (what, where, the
     reason for a rejection).
   - Delete the observation files that were digested (accepted, rejected, or set aside as one-off). Keep the ones
     still below the threshold.
   - `agenttools style checkpoint digested`.
7. **Report:** the rules added, changed, moved, and rejected; the proposals of scope "every project", listed for the
   author to carry to the kit; the observations kept for later.

## Do not

- Edit the project's work (the paper, the code) in this skill.
- Turn one edit into a rule.
- Append a rule that duplicates or contradicts one already in the files: merge, or propose the change.
- Ask the author to fill in forms or files: decisions are made in conversation.
