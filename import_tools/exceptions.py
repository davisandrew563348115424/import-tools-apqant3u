"""Custom exception hierarchy for import-tools.

Every error raised by this package derives from ImportToolsError so callers
can catch broad or narrow as needed.  No exception is ever silently swallowed;
lower-level OS / stdlib errors are chained via ``raise ... from err``.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class ImportToolsError(Exception):
    """Base exception for all import-tools errors."""


class FileAccessError(ImportToolsError):
    """Raised when a source file cannot be opened or read."""


class ParseError(ImportToolsError):
    """Raised when raw data cannot be parsed into records."""

    def __init__(self, message: str, line: int | None = None) -> None:
        self.line = line
        super().__init__(message)


class ValidationError(ImportToolsError):
    """Raised when one or more records fail validation rules.

    Carries a list of per-field issues so the caller can inspect or report
    every problem rather than stopping at the first one.
    """

    def __init__(self, message: str, field_errors: list[FieldError] | None = None) -> None:
        self.field_errors: list[FieldError] = field_errors or []
        super().__init__(message)


class NormalizationError(ImportToolsError):
    """Raised when a value cannot be converted to its target type/format."""

    def __init__(self, message: str, value: object = None, target_type: str = "") -> None:
        self.value = value
        self.target_type = target_type
        super().__init__(message)


class PipelineError(ImportToolsError):
    """Raised when the import pipeline fails at any stage.

    Wraps the stage name and the underlying cause for easy triage.
    """

    def __init__(self, message: str, stage: str = "", cause: Exception | None = None) -> None:
        self.stage = stage
        self.cause = cause
        super().__init__(message)


@dataclass
class FieldError:
    """Describes a single field-level validation failure."""

    record_index: int
    field: str
    message: str
    value: object = None


@dataclass
class ImportResult:
    """Accumulates records, warnings, and errors across all pipeline stages."""

    records: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0

    def add_warning(self, msg: str) -> None:
        self.warnings.append(msg)

    def add_error(self, msg: str) -> None:
        self.errors.append(msg)

    def summary(self) -> str:
        lines = [
            f"Records: {len(self.records)}",
            f"Warnings: {len(self.warnings)}",
            f"Errors: {len(self.errors)}",
        ]
        if self.errors:
            lines.append("Error details:")
            for e in self.errors:
                lines.append(f"  - {e}")
        if self.warnings:
            lines.append("Warning details:")
            for w in self.warnings:
                lines.append(f"  - {w}")
        return "\n".join(lines)
