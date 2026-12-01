# Python code

Read this, together with `_docs/style/dev/code.md`, before writing or changing Python code. It binds the dev kit's
rules to Python and adds what only Python has. Module, class, function and method docstrings in detail (DS4–DS8): `docstrings.md`.

## Reading order (C2)

Organise a file by narrative importance:

1. General imports first.
2. Local, optional, heavy, platform-specific or one-off imports next to the code that first needs them (PY1).
3. The public entry point, command handler or central workflow before the low-level implementation.
4. Supporting helpers later, grouped by purpose.
5. A short section comment (`# Reading the settings`) where a file has distinct groups of helpers.

**PY1. Imports go at the top**, except an optional, heavy, platform-specific or one-off import, which goes next to
the code that first needs it. A function-local import is right for a module that is slow to import and needed on one
path, for a dependency that is optional or exists on one platform, and for a command used once. It is wrong as a way
around an import cycle: the cycle is a design problem (C10).

**PY3. The module docstring describes the module's public purpose and behaviour**, not where to start reading the
source (DS2, DS4). Narration of the source belongs in comments.

## Narrated blocks (D8)

A nontrivial function reads as a sequence of short blocks, each introduced by a one- or two-line comment that says
what the next few lines accomplish.

Bad, the comment repeats the line:

```python
# Loop over the paths.
for path in paths:
    copy(path)
```

Good, the comment says what the block establishes and why:

```python
# Resolve every input before creating outputs, so invalid globs fail without
# leaving a partially populated build directory.
for path in paths:
    copy(path)
```

## Errors

**PY2. Raise immediately with a clear message** when a value is invalid: the exception names what was wrong and the
value; never catch an exception only to continue silently. Raise the most specific built-in exception that fits (`ValueError`, `FileNotFoundError`,
`KeyError`), or one exception class of the project's own where callers need to tell its errors apart. An `except`
clause names the exceptions it expects and either handles them or re-raises with context (`raise ... from error`).

## Classes (C4)

A class is right for meaningful persistent state, invariants, several instances, or a natural object interface. A
`@dataclass` is the plain way to hold a record. A module of functions is the namespace for related functions, never a
class of static methods.

## Constants (C7)

Keep a one-use constant next to its consumer. A module-level constant is for a value that is reused, conceptually
important, or likely to change, and it has a comment that says its role.

Bad, the reader must look up two names to read the function:

```python
USER_FIELDS = ("id", "name", "email")
ORDER_FIELDS = ("id", "total", "created_at")


def export_rows(user, order):
    user_row = {field: getattr(user, field) for field in USER_FIELDS}
    order_row = {field: getattr(order, field) for field in ORDER_FIELDS}
    return user_row, order_row
```

Good:

```python
def export_rows(user, order):
    # Keep each export schema next to the row it constructs.
    user_fields = ("id", "name", "email")
    user_row = {field: getattr(user, field) for field in user_fields}

    # The order row is independent of the user row and has its own schema.
    order_fields = ("id", "total", "created_at")
    order_row = {field: getattr(order, field) for field in order_fields}

    return user_row, order_row
```

## Docstrings (DS1–DS3)

- **DS1. Every docstring starts with exactly one declarative summary sentence**: "Return the ...", "Copy declared
  inputs ...". Every module has a module docstring (D5); every public module, class, function and method has a
  docstring with NumPy-style sections (D6); a private helper has at least the summary sentence. It is declarative ("Return the ...", "Copy declared inputs ...").
- **DS2. A docstring describes the contract, never the source.** No "start with", "helpers below", "read ... first".
  Do not describe the order of definitions in the file, and do not
  use a docstring to make up for missing block comments inside the code (D8).
- **DS3. NumPy-style section headers**, each underlined with hyphens of the same length as the header.
- Describe observable behaviour, inputs, outputs, side effects, guarantees and limitations.
- Mention important public entry points where that helps users know how to call the module or object.
