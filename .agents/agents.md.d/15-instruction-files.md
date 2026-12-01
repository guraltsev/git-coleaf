---
order: 15
description: Agents must change these instructions through the fragments, never in the generated files.
---

## Changing these instructions

Do not edit `AGENTS.md` or `CLAUDE.md` directly. They are generated from `.agents/agents.md.d/`, and direct edits are
moved aside by the next build. If the instructions need to change, edit the fragments in `.agents/agents.md.d/` or
create new ones. The fragment format: run `agenttools agents-md format`. Then run `agenttools agents-md build`. Running it is subject to the
same restrictions as editing the fragments.
