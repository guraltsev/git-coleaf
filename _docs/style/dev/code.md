# Code

Read this before writing or changing code, including its doc comments and comments. The reader in mind is a
professional who knows the domain well, programs at an intermediate level, and works with LLM agents heavily: they
must be able to check what the code does without being an expert in the language or its frameworks. A language kit
adds its bindings (for Python, `_docs/style/python/code.md`).

## Scope of a change

**C1. Make the smallest change that does the task**.

- A refactor, a rename or a clean-up that the task did not ask for is a separate change. Propose it in the report.
- The diff shows only what the task needed: an unrelated reformat hides the real change from the reviewer.
- Do not build what the project says it is not doing. If the task seems to need it, ask.
- When the task cannot be done within its scope (a fix needs a change elsewhere), say so before widening it.

## Structure

**C2. Write code as an explained calculation.** A reader should understand the role of each small block before reading
every line inside it.

- Put the public entry point, command handler or central workflow before the low-level details, and the supporting
  helpers after it, grouped by purpose.
- Do not start a file with a long catalogue of constants, helpers, types and configuration unless the reader needs
  those names immediately.
- Each nontrivial block is introduced by a comment (D8).

**C3. Avoid enterprise architecture**.

- "Might be needed later" is not a requirement. Add the layer when the second real use arrives, and then the
  smallest one that serves both.
- If the project names a sanctioned extension mechanism, it is the only one. Do not add another.

**C4. A class only for state**. Several instances of the same kind of state also justify a class. Loosely
related functions stay functions in a module. Keep state close to the behaviour that owns it, and avoid generic
registries or configuration objects that hold everyone's state.

**C5. Control flow stays direct.** Keep simple logic local and readable in one pass.

- Keep validation and action together when the validation is used once.
- Iterate directly over values.
- Raise or return an error immediately, with a message that says what was wrong and with which value.
- Do not add normalisation or conversion layers, extra state or containers that correctness does not need.
- Do not hide the main behaviour behind indirection.

**C6. A helper must name a real concept**, isolate a side effect, remove genuine repetition, or make behaviour
independently testable. Do not extract one-off validation or a few lines into a tiny helper merely to make the code
look organised. Heuristic: if the reader must jump between functions to follow one simple operation, inline it.

**C7. Constants live next to their use** unless they are reused, conceptually important, or likely to change. A
module-level constant has a short comment that says its role.

**C8. Public modules are small and named after a behaviour or a concept** (`compile_spec`, `move_player`,
`checksum`), not after a kind of code. Do not put the whole program (its loop, its compiler, its rules and its user
interface) in one module or one class. The entry point (`main`) stays small: it reads the configuration, builds the
initial state and connects the parts; it holds no domain logic.

## Boundaries

**C9. Keep domain code apart from glue**. The test of the split: a reader understands the domain without
opening a framework file, and the glue can be replaced without touching the domain. Where the project names its
layers, they say which folders are domain and which are glue.

**C10. Follow the import direction.** A lower layer never imports from a higher one. Domain code never imports from glue. Where a needed import would
break the direction, the design needs a seam (an injected function, a returned value); raise it instead of importing.
Do not hide a cycle with an import inside a function.

## Names

**C11. No vague names**.

- The domain's names are used for types, modules and functions, and kept stable: a
  concept has one name everywhere, in code, documents and tests.
- A vague word is acceptable only where it is the domain's own term (a hardware controller is a `Controller`).
- A module named `utils` or `helpers` is allowed only as a temporary first-pass placeholder and is split during
  clean-up (skill style-dev-review, final pass).
- A name says what a thing is or does now. It never cites an issue, a job or a version (D10).

## Numbers

**C12. Tolerances are explicit near the code that uses them.** Do not put a large global tolerance catalogue at the
top of the project. When a tolerance is part of a public contract, document it (D7) and test behaviour around it
(T29).

## Doc comments

**D5. Every module starts with a header doc comment**. It comes before the imports. "Where it sits" names
the layer or the step of the program's pipeline. Package initialisers and trivial wrappers may have a
summary alone; the language kit says when.

**D6. Every public declaration has a doc comment**. The first sentence must make sense alone, because tools
that generate references copy it alone. Private helpers have a short doc comment that states their role.

**D7. A doc comment documents the contract, not the code.**

- State the intended use, observable behaviour, guarantees, limitations, inputs, outputs, side effects and intentional
  errors.
- State units (metres, radians, seconds), coordinate frames, preconditions, and failure behaviour (raises, or returns
  an empty value).
- Do not use a doc comment as a tour of the source. If a function has a dense algorithm, narrate it in comments inside
  the function (D8).
- Mathematics that spans modules lives in one document, which the doc comments reference, instead of being repeated
  in each of them.

## Comments inside code

**D8. Narrate nontrivial blocks**. The comment is one or two lines and answers one of: what are we
establishing, what case are we handling, what object are we constructing, what invariant or safety property are we
preserving, what side effect is about to happen. A comment is good if it lets the reader skip the next few lines.

Comment, in particular, before:

- validation or normalisation steps;
- loops that collect, transform, filter, copy or verify data;
- corner-case handling and fallbacks;
- file-system, process, network or other side effects;
- conversions between public inputs and internal representations;
- the construction of summaries, manifests, reports or output records;
- safety checks;
- dense imperative sequences.

A reader should rarely meet more than about ten lines of nontrivial imperative code without a leading comment. Tiny
one-line operations need none.

**D9. Comments and doc comments describe the code as it is.** Update them in the same change that changes the
behaviour they describe. A comment that contradicts the code is worse than none.

**D10. No history in code, names or comments**. "New" and "old" in names are history too: a name says what
the thing is now. A comment may point to a design note that explains a decision, by its path; that is a reference, not
history. Removing history the author wrote earlier waits for the final pass (skill style-dev-review).
