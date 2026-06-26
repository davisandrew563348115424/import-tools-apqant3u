"""Validation module for imported records.

Design principles:
  * Validate ALL records and collect ALL errors before raising - never stop
    at the first failure.
  * Every validation function returns the (possibly filtered) records so
    callers can decide whether to continue with partial data.
  * ValidationError carries structured FieldError objects for programmatic
    inspection.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Sequence

from import_tools.exceptions import (
    FieldError,
    ImportResult,
    ValidationError,
)


def require_fields(
    result: ImportResult,
    required: Sequence[str],
    *,
    strict: bool = True,
) -> ImportResult:
    """Ensure every record contains non-empty values for ``required`` fields.

    When ``strict=True`` (default), raises ``ValidationError`` if any record
    is missing required fields.  When ``strict=False``, records errors in
    ``result`` but does not raise.
    """
    field_errors: list[FieldError] = []
    for idx, record in enumerate(result.records):
        for field_name in required:
            val = record.get(field_name)
            if val is None or (isinstance(val, str) and not val.strip()):
                field_errors.append(
                    FieldError(
                        record_index=idx,
                        field=field_name,
                        message=f"Missing required field '{field_name}'",
                        value=val,
                    )
                )

    if field_errors:
        msg = (
            f"{len(field_errors)} required-field violation(s) "
            f"across {len(result.records)} record(s)"
        )
        if strict:
            raise ValidationError(msg, field_errors=field_errors)
        for fe in field_errors:
            result.add_error(f"Record {fe.record_index}: {fe.message}")

    return result


def validate_types(
    result: ImportResult,
    schema: dict[str, type],
    *,
    strict: bool = True,
) -> ImportResult:
    """Check that field values are instances of the expected types.

    ``schema`` maps field names to expected types (e.g. ``{"age": int}``).
    Values that are strings are NOT coerced; use the normalization layer for
    that.
    """
    field_errors: list[FieldError] = []
    for idx, record in enumerate(result.records):
        for field_name, expected_type in schema.items():
            val = record.get(field_name)
            if val is not None and not isinstance(val, expected_type):
                field_errors.append(
                    FieldError(
                        record_index=idx,
                        field=field_name,
                        message=(
                            f"Expected type {expected_type.__name__} for "
                            f"'{field_name}', got {type(val).__name__}"
                        ),
                        value=val,
                    )
                )

    if field_errors:
        msg = (
            f"{len(field_errors)} type violation(s) "
            f"across {len(result.records)} record(s)"
        )
        if strict:
            raise ValidationError(msg, field_errors=field_errors)
        for fe in field_errors:
            result.add_error(f"Record {fe.record_index}: {fe.message}")

    return result


def validate_pattern(
    result: ImportResult,
    field_name: str,
    pattern: str,
    *,
    strict: bool = True,
) -> ImportResult:
    """Validate that string values in ``field_name`` match a regex pattern."""
    compiled = re.compile(pattern)
    field_errors: list[FieldError] = []

    for idx, record in enumerate(result.records):
        val = record.get(field_name)
        if val is None:
            continue
        if not isinstance(val, str):
            field_errors.append(
                FieldError(
                    record_index=idx,
                    field=field_name,
                    message=f"Cannot match pattern on non-string value: {val!r}",
                    value=val,
                )
            )
            continue
        if not compiled.fullmatch(val):
            field_errors.append(
                FieldError(
                    record_index=idx,
                    field=field_name,
                    message=(
                        f"Value {val!r} does not match pattern {pattern!r}"
                    ),
                    value=val,
                )
            )

    if field_errors:
        msg = (
            f"{len(field_errors)} pattern violation(s) for field '{field_name}'"
        )
        if strict:
            raise ValidationError(msg, field_errors=field_errors)
        for fe in field_errors:
            result.add_error(f"Record {fe.record_index}: {fe.message}")

    return result


def validate_custom(
    result: ImportResult,
    check: Callable[[int, dict[str, Any]], list[FieldError]],
    *,
    strict: bool = True,
) -> ImportResult:
    """Run an arbitrary validation callable over every record.

    ``check(index, record)`` should return a (possibly empty) list of
    ``FieldError`` objects.
    """
    all_errors: list[FieldError] = []
    for idx, record in enumerate(result.records):
        try:
            errors = check(idx, record)
        except Exception as exc:
            raise ValidationError(
                f"Custom validator raised an unexpected error on record {idx}: {exc}"
            ) from exc
        all_errors.extend(errors)

    if all_errors:
        msg = f"{len(all_errors)} custom validation error(s)"
        if strict:
            raise ValidationError(msg, field_errors=all_errors)
        for fe in all_errors:
            result.add_error(f"Record {fe.record_index}: {fe.message}")

    return result
