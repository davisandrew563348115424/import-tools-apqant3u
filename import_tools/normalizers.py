"""Normalization module for imported records.

Design principles:
  * Each normalizer transforms values in-place and records any failures
    in the ImportResult rather than silently dropping them.
  * Type-conversion errors are wrapped in NormalizationError with the
    original exception chained.
  * Normalizers are composable - chain them via the pipeline module.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Callable, Sequence

from import_tools.exceptions import (
    ImportResult,
    NormalizationError,
)


def strip_whitespace(result: ImportResult, fields: Sequence[str] | None = None) -> ImportResult:
    """Strip leading/trailing whitespace from string fields.

    If ``fields`` is None, strips all string values in every record.
    """
    for idx, record in enumerate(result.records):
        target_fields = fields if fields is not None else list(record.keys())
        for field_name in target_fields:
            val = record.get(field_name)
            if isinstance(val, str):
                record[field_name] = val.strip()
    return result


def to_lowercase(result: ImportResult, fields: Sequence[str]) -> ImportResult:
    """Convert string fields to lowercase."""
    for idx, record in enumerate(result.records):
        for field_name in fields:
            val = record.get(field_name)
            if isinstance(val, str):
                record[field_name] = val.lower()
            elif val is not None:
                result.add_warning(
                    f"Record {idx}: cannot lowercase non-string "
                    f"field '{field_name}' (type={type(val).__name__})"
                )
    return result


def coerce_int(result: ImportResult, fields: Sequence[str]) -> ImportResult:
    """Convert string values to int, recording errors for unconvertible values."""
    for idx, record in enumerate(result.records):
        for field_name in fields:
            val = record.get(field_name)
            if val is None or isinstance(val, int):
                continue
            if isinstance(val, float) and val == int(val):
                record[field_name] = int(val)
                continue
            try:
                record[field_name] = int(val)
            except (ValueError, TypeError) as exc:
                raise NormalizationError(
                    f"Record {idx}: cannot convert field '{field_name}' "
                    f"value {val!r} to int",
                    value=val,
                    target_type="int",
                ) from exc
    return result


def coerce_float(result: ImportResult, fields: Sequence[str]) -> ImportResult:
    """Convert string values to float, raising on failure."""
    for idx, record in enumerate(result.records):
        for field_name in fields:
            val = record.get(field_name)
            if val is None or isinstance(val, float):
                continue
            if isinstance(val, int):
                record[field_name] = float(val)
                continue
            try:
                record[field_name] = float(val)
            except (ValueError, TypeError) as exc:
                raise NormalizationError(
                    f"Record {idx}: cannot convert field '{field_name}' "
                    f"value {val!r} to float",
                    value=val,
                    target_type="float",
                ) from exc
    return result


def coerce_date(
    result: ImportResult,
    fields: Sequence[str],
    fmt: str = "%Y-%m-%d",
) -> ImportResult:
    """Parse string values into ``datetime.date`` objects."""
    for idx, record in enumerate(result.records):
        for field_name in fields:
            val = record.get(field_name)
            if val is None or isinstance(val, date):
                continue
            if not isinstance(val, str):
                raise NormalizationError(
                    f"Record {idx}: expected string for date field "
                    f"'{field_name}', got {type(val).__name__}",
                    value=val,
                    target_type="date",
                )
            try:
                record[field_name] = datetime.strptime(val, fmt).date()
            except ValueError as exc:
                raise NormalizationError(
                    f"Record {idx}: cannot parse '{field_name}' value "
                    f"{val!r} as date with format {fmt!r}",
                    value=val,
                    target_type="date",
                ) from exc
    return result


def apply_mapping(
    result: ImportResult,
    field_name: str,
    mapping: dict[str, Any],
    *,
    default: Any = None,
    strict: bool = True,
) -> ImportResult:
    """Replace values using a lookup mapping.

    When ``strict=True``, raises NormalizationError for unmapped values
    (unless ``default`` is set).  When ``strict=False``, records a warning.
    """
    for idx, record in enumerate(result.records):
        val = record.get(field_name)
        if val is None:
            continue
        key = str(val)
        if key in mapping:
            record[field_name] = mapping[key]
        elif default is not None:
            record[field_name] = default
            result.add_warning(
                f"Record {idx}: unmapped value {val!r} for '{field_name}', "
                f"using default {default!r}"
            )
        elif strict:
            raise NormalizationError(
                f"Record {idx}: no mapping for value {val!r} in field '{field_name}'",
                value=val,
                target_type="mapped",
            )
        else:
            result.add_warning(
                f"Record {idx}: unmapped value {val!r} for '{field_name}', "
                f"leaving unchanged"
            )
    return result


def normalize_custom(
    result: ImportResult,
    transform: Callable[[int, dict[str, Any]], dict[str, Any]],
) -> ImportResult:
    """Apply an arbitrary transformation to each record.

    The transform callable receives (index, record) and must return the
    transformed record dict.  Exceptions are wrapped in NormalizationError.
    """
    transformed: list[dict] = []
    for idx, record in enumerate(result.records):
        try:
            new_record = transform(idx, record)
        except Exception as exc:
            raise NormalizationError(
                f"Custom normalizer failed on record {idx}: {exc}",
                value=record,
                target_type="custom",
            ) from exc
        transformed.append(new_record)
    result.records = transformed
    return result
