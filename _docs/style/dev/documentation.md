# Documentation

Read this before writing or changing a document, a README, a design note or an issue. Doc comments and comments
inside code are in `_docs/style/dev/code.md`. Documentation makes future work safer; it is not a second product.

## Documents

**D1. Public documents hold durable project context:**

- what the project is for;
- what it is explicitly not doing yet;
- which architectural boundaries matter;
- which decisions should not be relitigated without new evidence;
- how to install, run, test, build and release it.

Do not build a documentation site or a parallel description of the code. A document that repeats what the code or its
doc comments say goes out of date and misleads.

**D2. The documentation folder has an index.** Its `README.md` lists every living document with one line saying what
it is for, the documents to read first at the top. Historical records (closed issues, finished jobs, superseded designs)
are listed apart, so that current work consults the living documents first.

**D3. Links and references in documents resolve.** A relative link points to an existing file and heading
(`agenttools style links` checks this). Where the project has a checker for references from documents to code symbols,
keep those references in the form it checks.

**D4. Introduce code before showing it.** In documents, reviews, reports and design notes, say what a piece of code
shows before the code, so the reader knows what to look for. Do not put the only explanation after the code as a
retrospective tour.

## Decisions and issues

**D11. A decision that could be relitigated gets a design note**, numbered in order in the project's design folder.
A superseded note says so at its top and links its successor; it is not deleted. A note has a status line and
four sections:

```markdown
# NNN: <the decision, as a short statement>

Status: accepted, <YYYY-MM-DD>. <If superseded: "Superseded by NNN-<topic>.md.">

## What we decided        <specific enough that a later change can be checked against it>
## Why now                <the problem or evidence; the options weighed, one line each with why it lost>
## What we are not deciding
## What would make us revisit this
```

**D12. A problem is an issue.** It says what is wrong, with evidence, and how to tell it is fixed:

```markdown
# NN: <what is wrong, as a short statement>

Found: <command and output, file and line>. Related: <paths>.

## Problem       <one numbered item per distinct defect, each with its evidence>
## Acceptance    <checkable criteria: commands that must pass, behaviours a test must protect>
## Resolution    <written when closing: the verdict, then one line per defect and per criterion, with evidence>
```

Closed issues are records, not living context: what they established that still matters moves into a living
document (D1) before they are closed. Where issues live and how they are numbered is in the project's instructions.
