"""Data importers for CSV and JSON files.

Design principles:
  * Never silently swallow errors - every failure is either raised or
    recorded in ImportResult.
  * OS-level errors (missing file, permission denied) are wrapped in
    FileAccessError with the original exception chained.
  * Parse-level errors (malformed CSV/JSON) are wrapped in ParseError.
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Union

from import_tools.exceptions import (
    FileAccessError,
    ImportResult,
    ParseError,
)

PathLike = Union[str, Path]


def read_csv(source: PathLike, *, encoding: str = "utf-8") -> ImportResult:
    """Read a CSV file and return an ImportResult with parsed records.

    Each record is a dict keyed by the header row.  Missing or extra columns
    are reported as warnings, never silently ignored.
    """
    result = ImportResult()
    path = Path(source)

    try:
        text = path.read_text(encoding=encoding)
    except FileNotFoundError as exc:
        raise FileAccessError(f"CSV file not found: {path}") from exc
    except PermissionError as exc:
        raise FileAccessError(f"Permission denied reading CSV: {path}") from exc
    except OSError as exc:
        raise FileAccessError(f"OS error reading CSV file {path}: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise FileAccessError(
            f"Encoding error reading {path} as {encoding}: {exc}"
        ) from exc

    if not text.strip():
        raise ParseError("CSV file is empty or contains only whitespace", line=0)

    try:
        reader = csv.DictReader(io.StringIO(text))
        if reader.fieldnames is None:
            raise ParseError("CSV file has no header row", line=1)

        for row_num, row in enumerate(reader, start=2):
            if None in row:
                extra_values = row.pop(None)
                result.add_warning(
                    f"Row {row_num}: extra columns detected "
                    f"({len(extra_values)} extra value(s))"
                )
            missing = [k for k, v in row.items() if v is None]
            if missing:
                result.add_warning(
                    f"Row {row_num}: missing values for columns: {missing}"
                )
            result.records.append(row)
    except csv.Error as exc:
        raise ParseError(f"CSV parse error: {exc}") from exc

    if not result.records:
        result.add_warning("CSV file contained a header but no data rows")

    return result


def read_json(source: PathLike, *, encoding: str = "utf-8") -> ImportResult:
    """Read a JSON file and return an ImportResult.

    Expects the top-level value to be a list of objects.  Anything else
    raises ParseError with a clear message.
    """
    result = ImportResult()
    path = Path(source)

    try:
        raw = path.read_text(encoding=encoding)
    except FileNotFoundError as exc:
        raise FileAccessError(f"JSON file not found: {path}") from exc
    except PermissionError as exc:
        raise FileAccessError(f"Permission denied reading JSON: {path}") from exc
    except OSError as exc:
        raise FileAccessError(f"OS error reading JSON file {path}: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise FileAccessError(
            f"Encoding error reading {path} as {encoding}: {exc}"
        ) from exc

    if not raw.strip():
        raise ParseError("JSON file is empty or contains only whitespace")

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ParseError(
            f"JSON decode error at line {exc.lineno}, col {exc.colno}: {exc.msg}",
            line=exc.lineno,
        ) from exc

    if not isinstance(data, list):
        raise ParseError(
            f"Expected a JSON array of objects, got {type(data).__name__}"
        )

    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            result.add_error(
                f"Record {idx}: expected an object, got {type(item).__name__}"
            )
            continue
        result.records.append(item)

    return result


def read_csv_text(text: str) -> ImportResult:
    """Parse CSV from an in-memory string (convenience for tests / APIs)."""
    if not text.strip():
        raise ParseError("CSV text is empty or contains only whitespace")

    result = ImportResult()
    try:
        reader = csv.DictReader(io.StringIO(text))
        if reader.fieldnames is None:
            raise ParseError("CSV text has no header row", line=1)

        for row_num, row in enumerate(reader, start=2):
            if None in row:
                extra_values = row.pop(None)
                result.add_warning(
                    f"Row {row_num}: extra columns detected "
                    f"({len(extra_values)} extra value(s))"
                )
            missing = [k for k, v in row.items() if v is None]
            if missing:
                result.add_warning(
                    f"Row {row_num}: missing values for columns: {missing}"
                )
            result.records.append(row)
    except csv.Error as exc:
        raise ParseError(f"CSV parse error: {exc}") from exc

    return result
