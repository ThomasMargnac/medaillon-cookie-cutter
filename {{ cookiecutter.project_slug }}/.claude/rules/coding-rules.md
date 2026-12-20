---
paths:
  - "src/**/*.py"
  - "tests/**/*.py"
---

# 4. Coding rules

Section 4 of `CLAUDE.md`, loaded only when working on Python files in `src/` or `tests/`.

These rules apply to everything in `src/` and `tests/`. Tools enforce what they can (ruff and mypy in pre-commit); the data-architect checks the rest in the conformity review.

### 4.1. Docstring

#### 4.1.1 Expected

Every function and method in `src/`, public or private, has a numpy-style docstring with these parts:

- **Short description**: one sentence, on the line after the opening `"""`, ending with a period.
- **Long description**: what the function does and why, in a few sentences. It covers business rules, references to the spec (`AC-n`) and side effects such as writing a file or calling an API.
- **Parameters**: one entry per parameter, written `<name> : <type>` with a space before and after the colon, followed by an indented description of what is expected (format, allowed values, default behaviour). The types match the type hints.
- **Returns**: the return type, followed by an indented description of what is returned. Omit this section when the function returns `None`.
- **Raises**: one entry per exception that the function raises itself or lets through on purpose, with what triggers it. Omit this section when the function raises nothing explicitly.
- Keep the docstring up to date when the signature or behaviour changes.
- Test functions in `tests/` don't follow this template. Their docstring names the acceptance criteria (`AC-n`) and quality rules (`QR-n`) they cover (`data-testing` skill, "Naming").

**Checked by**: ruff checks missing docstrings on public functions, the section format, the first line, and that every parameter is documented. It doesn't check private functions (`_name`), the content of `Returns` and `Raises`, or the types. The data-architect checks those.

#### 4.1.2 Do

```python
def parse_decimal(value: str, decimal_separator: str = ",") -> float:
    """
    Parse a decimal number written with a custom decimal separator.

    Replaces the decimal separator with a period, then converts the result
    to a float. Thousands separators are not supported.

    Parameters
    ----------
    value : str
        The number to parse, e.g. "12,50".
    decimal_separator : str
        The character used as decimal separator. Defaults to ",".

    Returns
    -------
    float
        The parsed number.

    Raises
    ------
    ValueError
        If `value` is not a valid number once the separator is replaced.
    """
```

A test function:

```python
def test_parse_decimal_with_comma_separator() -> None:
    """AC-2: a number written with a comma decimal separator is parsed as a float."""
```

#### 4.1.3 Don't

```python
def parse_decimal(value: str, decimal_separator: str = ",") -> float:
    """parse the value"""
```

- The short description is vague, starts without a capital letter and doesn't end with a period.
- There is no long description, and `Parameters`, `Returns` and `Raises` are missing: the caller doesn't know what `"12,50"` gives, what the default separator is or what can fail.

```python
def parse_decimal(value: str, decimal_separator: str = ",") -> float:
    """
    Parse a decimal number.

    Parameters
    ----------
    value: int
        The value.

    Returns
    -------
    float
        The result.
    """
```

- `value: int` has no space before the colon, and the type doesn't match the hint (`str`).
- "The value." and "The result." say nothing about the expected format or what is returned.
- `decimal_separator` is not documented.
- `Raises` is missing, although the function can raise `ValueError`.

### 4.2. Logging

#### 4.2.1 Expected

- Every output goes through `logging`. Declare `logger = logging.getLogger(__name__)` at module level, then call `logger.debug/info/warning/error/exception`. `print` is forbidden.
- Use lazy formatting: pass the values as arguments (`logger.info("Imported %d records from %s", n, path)`) rather than building the message with an f-string.
- Use the right level:

| Level | When |
|---|---|
| `debug` | Details that are only useful when diagnosing a problem |
| `info` | Normal progress: items read, processed, written |
| `warning` | An anomaly that the program survives |
| `error` / `exception` | A failure (`exception` also logs the traceback) |

- Never log secrets (passwords, tokens, API keys, URLs with credentials), personal data or whole records containing personal data. Log counts, field names and URLs without credentials instead.

**Checked by**: ruff `T20` forbids `print`. The data-architect checks levels, formatting and the content of the messages.

#### 4.2.2 Do

```python
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def import_customers(path: Path) -> int:
    logger.info("Reading customers from %s", path)
    ...
    if n_invalid:
        logger.warning("Skipped %d invalid records", n_invalid)
    logger.info("Imported %d customers", n_imported)
    return n_imported
```

#### 4.2.3 Don't

```python
print(f"Imported {n} customers")                 # print is forbidden
logger.info(f"Imported {n} customers")           # not lazy
logger.debug("Connecting with token %s", token)  # leaks a secret
logger.warning("Invalid customer: %s", customer) # may leak personal data
```

### 4.3. Errors

#### 4.3.1 Expected

- Use `try` / `except` / `else`. `try` holds only the code that can fail. `except` catches **specific** exceptions (`ValueError`, `KeyError`, `FileNotFoundError`, `urllib.error.HTTPError`...). `else` holds what runs when the `try` succeeded.
- Never write a bare `except:`, and never write an `except Exception` that doesn't re-raise.
- Never silence an error. When you catch one, log it with context and without sensitive data, then either:
  - re-raise it, using `raise ValueError("...") from exc` to add context; or
  - handle it: retry, set the invalid item aside and record why, or use an explicit fallback written in the spec.
- Catch an error only where you can do something about it. Retrying a network call is the typical case. Otherwise, let it propagate to the caller.

**Checked by**: ruff flags bare `except:`. The data-architect checks the rest.

#### 4.3.2 Do

```python
def parse_quantity(raw: str) -> int:
    try:
        quantity = int(raw)
    except ValueError as exc:
        logger.error("Invalid quantity %r", raw)
        raise ValueError(f"Quantity must be an integer, got {raw!r}") from exc
    else:
        return quantity
```

#### 4.3.3 Don't

```python
try:
    process(order)
except Exception:  # blind catch, no re-raise
    pass           # the error is silenced

try:
    lines = read_lines(path)
except FileNotFoundError as exc:
    logger.error("File not found: %s", exc)
    lines = []     # logged but swallowed: the caller thinks the file was empty
```

### 4.4. Types

#### 4.4.1 Expected

- Annotate the parameters and return type of every function in `src/`; otherwise mypy `strict` fails. In `tests/`, annotations are optional, but the code is still type-checked.
- Avoid `Any` and `# type: ignore`. When one is needed, name the error code and add a comment explaining why.

**Checked by**: mypy in pre-commit (`strict`), on `src/` and `tests/`. The data-architect checks that each `Any` or `# type: ignore` is justified.

#### 4.4.2 Do

```python
def apply_discount(
    prices: dict[str, float],
    rate: float,
    rounding: int | None = None,
) -> dict[str, float]:
    ...


import some_lib  # type: ignore[import-untyped]  # lib ships no stubs
```

#### 4.4.3 Don't

```python
def apply_discount(prices, rate, rounding=None):  # no annotations
    ...


def clean(record: Any) -> Any:  # Any hides type errors
    ...


import some_lib  # type: ignore  # no error code, no reason
```
