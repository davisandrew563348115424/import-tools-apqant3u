"""Tests for import_tools.exceptions - ImportResult and exception hierarchy."""

from __future__ import annotations

from import_tools.exceptions import (
    FileAccessError,
    ImportResult,
    ImportToolsError,
    NormalizationError,
    ParseError,
    PipelineError,
    ValidationError,
)


class TestExceptionHierarchy:
    def test_all_derive_from_base(self) -> None:
        assert issubclass(FileAccessError, ImportToolsError)
        assert issubclass(ParseError, ImportToolsError)
        assert issubclass(ValidationError, ImportToolsError)
        assert issubclass(NormalizationError, ImportToolsError)
        assert issubclass(PipelineError, ImportToolsError)

    def test_parse_error_carries_line(self) -> None:
        err = ParseError("bad", line=42)
        assert err.line == 42

    def test_normalization_error_carries_metadata(self) -> None:
        err = NormalizationError("bad", value="foo", target_type="int")
        assert err.value == "foo"
        assert err.target_type == "int"

    def test_pipeline_error_carries_stage_and_cause(self) -> None:
        cause = ValueError("root")
        err = PipelineError("failed", stage="load", cause=cause)
        assert err.stage == "load"
        assert err.cause is cause


class TestImportResult:
    def test_ok_when_no_errors(self) -> None:
        r = ImportResult()
        r.records = [{"a": 1}]
        r.add_warning("warn")
        assert r.ok

    def test_not_ok_when_errors(self) -> None:
        r = ImportResult()
        r.add_error("bad")
        assert not r.ok

    def test_summary_includes_details(self) -> None:
        r = ImportResult()
        r.records = [{"a": 1}]
        r.add_error("err1")
        r.add_warning("warn1")
        s = r.summary()
        assert "Records: 1" in s
        assert "err1" in s
        assert "warn1" in s
