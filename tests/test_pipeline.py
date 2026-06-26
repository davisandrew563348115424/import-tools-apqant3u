"""Tests for import_tools.pipeline - focused on error propagation."""

from __future__ import annotations

import pytest

from import_tools.exceptions import (
    FileAccessError,
    ImportResult,
    NormalizationError,
    PipelineError,
    ValidationError,
)
from import_tools.pipeline import ImportPipeline, run_import


def _result_with(records: list[dict]) -> ImportResult:
    r = ImportResult()
    r.records = records
    return r


class TestImportPipeline:
    def test_happy_path(self) -> None:
        result = _result_with([{"x": 1}])
        out = ImportPipeline(result).add_stage("noop", lambda r: r).run()
        assert out.ok
        assert len(out.records) == 1

    def test_fail_fast_wraps_in_pipeline_error(self) -> None:
        result = _result_with([{"x": 1}])

        def bad_stage(r: ImportResult) -> ImportResult:
            raise ValidationError("bad data")

        with pytest.raises(PipelineError, match="stage 'validate'") as exc_info:
            ImportPipeline(result).add_stage("validate", bad_stage).run()
        assert exc_info.value.stage == "validate"
        assert isinstance(exc_info.value.__cause__, ValidationError)

    def test_non_fail_fast_records_errors(self) -> None:
        result = _result_with([{"x": 1}])

        def bad_stage(r: ImportResult) -> ImportResult:
            raise NormalizationError("oops")

        out = (
            ImportPipeline(result, fail_fast=False)
            .add_stage("norm", bad_stage)
            .add_stage("noop", lambda r: r)
            .run()
        )
        assert not out.ok
        assert any("norm" in e for e in out.errors)

    def test_unexpected_exception_always_raises(self) -> None:
        result = _result_with([{"x": 1}])

        def explode(r: ImportResult) -> ImportResult:
            raise RuntimeError("kaboom")

        with pytest.raises(PipelineError, match="Unexpected error") as exc_info:
            ImportPipeline(result, fail_fast=False).add_stage("boom", explode).run()
        assert isinstance(exc_info.value.__cause__, RuntimeError)

    def test_multiple_stages_run_in_order(self) -> None:
        order: list[str] = []
        result = _result_with([])

        def stage_a(r: ImportResult) -> ImportResult:
            order.append("a")
            return r

        def stage_b(r: ImportResult) -> ImportResult:
            order.append("b")
            return r

        ImportPipeline(result).add_stage("a", stage_a).add_stage("b", stage_b).run()
        assert order == ["a", "b"]


class TestRunImport:
    def test_load_error_wrapped(self) -> None:
        def bad_loader() -> ImportResult:
            raise FileAccessError("no file")

        with pytest.raises(PipelineError, match="stage 'load'") as exc_info:
            run_import(bad_loader, [])
        assert exc_info.value.stage == "load"

    def test_load_unexpected_error_wrapped(self) -> None:
        def bad_loader() -> ImportResult:
            raise RuntimeError("surprise")

        with pytest.raises(PipelineError, match="Unexpected error") as exc_info:
            run_import(bad_loader, [])
        assert isinstance(exc_info.value.__cause__, RuntimeError)

    def test_successful_pipeline(self) -> None:
        def loader() -> ImportResult:
            return _result_with([{"id": "1"}])

        out = run_import(loader, [("noop", lambda r: r)])
        assert out.ok
        assert len(out.records) == 1
