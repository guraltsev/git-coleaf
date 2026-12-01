# Docstrings of public modules, classes, functions and methods

Read this before writing the docstring of a public module, class, function or method. The summary rules (DS1–DS3)
are in `_docs/style/python/code.md`.

## Module docstrings

**DS4.** A module docstring describes the module's public responsibility, intended use, and general implementation
approach. It may name public entry points, but only to explain how users interact with the module.

For substantive public modules, use this order:

1. Summary: one sentence describing the module's capability.
2. Extended summary: one paragraph describing important behaviour, scope, inputs and outputs, side effects, generated
   files, safety checks, or limitations.
3. Usage and API: one paragraph describing the public entry points (import from Python, command line, and so on) and
   their intended roles.
4. Implementation Approach: a description of the high-level strategy used to provide the module's behaviour.
5. See Also: optional, when another public module or function is essential context.

Trivial wrapper modules, package `__init__.py` files and small internal modules may use a summary alone, or refer to
the main package, when the other parts would convey nothing.

`Implementation Approach` is an architectural overview, not a source-code tour. Describe concepts such as the parsing
or traversal model, transformation boundaries, preservation rules, shared infrastructure, the safety model, or the
steps that establish the module's key guarantees. Do not describe definition order, direct readers to a location in
the file, enumerate private helpers, or narrate private call chains.

Use this template:

```python
"""Brief declarative description of the module's capability.

Describe the module's observable behaviour, scope, important guarantees, and
limitations.

Usage and API
-------------
Call ``public_function(...)`` from Python. The command-line interface delegates
to ``main(...)`` for file, clipboard, or standard-stream workflows.

Implementation Approach
-----------------------
Describe the high-level representation, selection, transformation, and
preservation strategy that makes the public behaviour reliable.
"""
```

Do not include `Parameters`, `Returns` or `Raises` sections in ordinary module docstrings.

Bad, the docstring navigates the source:

```python
"""Copy declared pipeline inputs into a managed build directory.

Start with ``run(...)`` for the library workflow and ``main(...)`` for the CLI
wrapper. The support helpers below expand inputs, resolve output paths, and
perform the copies.
"""
```

Good:

```python
"""Convert Unicode Greek letters in LaTeX math to LaTeX macros.

Only recognised Greek letters in parsed math delimiters and supported math
environments are converted; prose, preambles, and unsupported regions remain
unchanged.

Usage and API
-------------
Call ``transform_text(...)`` to transform a LaTeX fragment or document from
Python. The command-line interface delegates to ``main(...)`` for file,
clipboard, and standard-stream workflows.

Implementation Approach
-----------------------
The module parses the source, selects supported math regions, replaces each
recognised glyph through a shared mapping, and reconstructs every other region
without modification.
"""
```

Avoid source-navigation language (DS2), especially:

- "Start with ..."
- "read ... first"
- "helpers below"
- "below them"
- "remaining sections"
- "implementation stays ..."
- "the workflow comes first"
- "support helpers below"
- "low-level details below"

Architectural language is encouraged when it explains the module's strategy without becoming source navigation:

- "The module parses supported math regions before applying replacements."
- "Inputs are validated before outputs are created to avoid partial results."
- "A shared mapping preserves distinct spellings for visually similar glyphs."

Usage-oriented mentions of entry points are fine:

- "Call ``run(...)`` to copy inputs into the build directory."
- "The command-line interface delegates to ``main(...)``."
- "Most callers should use ``freeze_numbers(...)`` rather than lower-level manifest helpers."

## Public functions and methods

**DS5.** Use this section order:

1. Summary, required.
2. Extended summary, optional.
3. Parameters, required when the callable accepts public parameters.
4. Returns, required when the callable returns a public value.
5. Raises, required for intentional exceptions raised by the callable.
6. Notes, optional.
7. Examples, required for substantive public APIs and optional for trivial wrappers.
8. See Also, optional.

Function and method docstrings describe the public contract of the callable. Put algorithm narration in code
comments, not in the docstring.

## Public classes

**DS6.** Use this section order:

1. Summary, required.
2. Extended summary, optional.
3. Parameters, required when construction accepts public parameters.
4. Methods, required when the class exposes meaningful public methods.
5. Attributes, required when the class exposes public attributes or properties.
6. Raises, required for intentional construction-time exceptions.
7. Notes, optional.
8. Examples, required for substantive public classes and optional for trivial wrappers.
9. See Also, optional.

A class docstring documents the class as an object a user can construct and use. It does not duplicate every method
docstring.

## Section reference

**DS7.** Each section has this content and format.

### Summary

Exactly one declarative sentence describing the object. No filler, no tutorial phrasing, no second sentence.

### Extended summary

Use only when the abstraction, behaviour, scope or interaction model is not obvious from the summary.

Keep it to one to three short paragraphs. Cover the mental model, scope, relationship to adjacent APIs, important
guarantees, or limitations. Do not include parameter lists or examples.

### Parameters

List every public parameter, and describe its meaning and accepted values, not just its name.

```text
Parameters
----------
name : type
    Description of the parameter's meaning and accepted values.
```

### Returns

Document the meaning of the return value, not just its type.

```text
Returns
-------
type
    Description of the returned value.
```

### Methods

List the public methods that matter to the class interface. Omit inherited, private or incidental methods.

```text
Methods
-------
method_name
    Description of the method's role in the class interface.
```

### Attributes

List public attributes and properties; exclude internal state. If a class intentionally exposes no public attributes,
omit this section.

```text
Attributes
----------
name : type
    Description of the attribute's meaning.
```

### Raises

Include intentional exceptions that are part of the public or internal contract. Do not list exceptions that merely
originate from unrelated lower layers unless the object deliberately exposes them.

```text
Raises
------
ExceptionType
    Condition that causes the exception.
```

### Notes

Use `Notes` for important semantics that do not belong elsewhere: invariants, guarantees, limitations, constraints,
side effects, ordering requirements, interoperability notes, and reasons the behaviour should not be simplified. Do
not use it for filler, tutorials or irrelevant implementation detail.

### Examples

Examples are executable doctest-style snippets with their output shown.

- Use named subsections such as `Basic usage`, `Composition`, `Variations`, `Edge cases`, `Interoperability` or
  `Advanced usage`.
- Show output. Do not use assertions as the only visible result.
- Keep the narrative short.

```text
Examples
--------
Basic usage:

>>> obj = make_object()
>>> obj.value
42

Composition:

>>> result = compose(obj)
>>> result.name
'example'
```

### See Also

Include it when at least one meaningful related target exists.

- Put a bare target on the left-hand side.
- Put the target type first in the description, then explain the relationship.
- Use two to six entries when the section is present.

Allowed target types: `<class>`, `<function>`, `<module>`, `<package>`, `<notebook>`, `<external-class>`,
`<external-function>`, `<external-module>`, `<doc>`.

```text
Target : <type> Description of the relationship.
    Optional continuation line.
```

For external URLs, use `<doc>` and start the continuation line with the URL. Do not include `help(...)`, Markdown
formatting, vague references, or type metadata on the left-hand side.

## Private and internal docstrings

**DS8.** Private and internal objects include names beginning with `_`, implementation-only classes, internal modules,
and helpers outside the public API.

A private helper exists only when it earns its place (C6). If it exists, its docstring may be brief, but it states the
helper's internal role. Use this lightweight order when sections are needed:

1. Summary, required.
2. Extended summary, optional for nontrivial helpers.
3. Parameters, optional when the meaning of a parameter is not immediate.
4. Returns, optional when the return value has a non-obvious meaning.
5. Raises, required for intentional internal exceptions.
6. Notes, optional for internal constraints, assumptions, side effects or compatibility quirks.
7. Examples, rare; only for private parsers, renderers, mini-protocols or tricky edge cases.
8. See Also, rare; only when another helper, test, public API or design document is essential context.

Minimal example:

```python
def _declared_doc(obj: Any) -> dict[str, str | None] | None:
    """Return documentation metadata declared directly on an object or its type."""
```
