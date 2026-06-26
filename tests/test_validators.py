"""Tests for import_tools.validators - focused on error propagation."""

from __future__ import annotations

import pytest

from import_tools.exceptions import FieldError, ImportResult, ValidationError
from import_tools.validators import (
    require_fields,
    validate_custom,
    validate_pattern,
    validate_types,
)


def _result_with(records: list[dict]) -> ImportResult:
    r = ImportResult()
    r.records = records
    return r


class TestRequireFields:
    def test_all_present(self) -> None:
        result = _result_with([{"id": "1", "name": "Alice"}])
        out = require_fields(result, ["id", "name"])
        assert out.ok

    def test_missing_field_strict_raises(self) -> None:
        result = _result_with([{"id": "1"}])
        with pytest.raises(ValidationError, match="required-field") as exc_info:
            require_fields(result, ["id", "name"])
        assert len(exc_info.value.field_errors) == 1
        assert exc_info.value.field_errors[0].field == "name"

    def test_empty_string_is_missing(self) -> None:
        result = _result_with([{"id": "1", "name": "  "}])
        with pytest.raises(ValidationError):
            require_fields(result, ["name"])

    def test_non_strict_records_errors(self) -> None:
        result = _result_with([{"id": "1"}])
        out = require_fields(result, ["id", "name"], strict=False)
        assert not out.ok
        assert len(out.errors) == 1

    def test_multiple_records_multiple_errors(self) -> None:
        result = _result_with([{"id": "1"}, {"name": "Bob"}])
        with pytest.raises(ValidationError) as exc_info:
            require_fields(result, ["id", "name"])
        assert len(exc_info.value.field_errors) == 2


class TestValidateTypes:
    def test_correct_types_pass(self) -> None:
        result = _result_with([{"age": 25, "name": "Alice"}])
        out = validate_types(result, {"age": int, "name": str})
        assert out.ok

    def test_wrong_type_strict_raises(self) -> None:
        result = _result_with([{"age": "twenty-five"}])
        with pytest.raises(ValidationError, match="type violation"):
            validate_types(result, {"age": int})

    def test_none_values_skipped(self) -> None:
        result = _result_with([{"age": None}])
        out = validate_types(result, {"age": int})
        assert out.ok

    def test_non_strict_records_errors(self) -> None:
        result = _result_with([{"age": "old"}])
        out = validate_types(result, {"age": int}, strict=False)
        assert not out.ok


class TestValidatePattern:
    def test_matching_pattern_passes(self) -> None:
        result = _result_with([{"email": "a@b.com"}])
        out = validate_pattern(result, "email", r".+@.+\..+")
        assert out.ok

    def test_non_matching_raises(self) -> None:
        result = _result_with([{"email": "notanemail"}])
        with pytest.raises(ValidationError, match="pattern violation"):
            validate_pattern(result, "email", r".+@.+\..+")

    def test_non_string_value_raises(self) -> None:
        result = _result_with([{"email": 12345}])
        with pytest.raises(ValidationError, match="pattern violation") as exc_info:
            validate_pattern(result, "email", r".+")
        assert any("non-string" in fe.message for fe in exc_info.value.field_errors)


class TestValidateCustom:
    def test_valid_records_pass(self) -> None:
        result = _result_with([{"val": 5}])
        out = validate_custom(result, lambda i, r: [])
        assert out.ok

    def test_errors_from_check_raised(self) -> None:
        def check(idx: int, record: dict) -> list[FieldError]:
            if record.get("val", 0) < 0:
                return [FieldError(idx, "val", "must be non-negative", record["val"])]
            return []

        result = _result_with([{"val": -1}])
        with pytest.raises(ValidationError, match="custom validation"):
            validate_custom(result, check)

    def test_check_exception_wrapped(self) -> None:
        def bad_check(idx: int, record: dict) -> list[FieldError]:
            raise RuntimeError("boom")

        result = _result_with([{"val": 1}])
        with pytest.raises(ValidationError, match="unexpected error") as exc_info:
            validate_custom(result, bad_check)
        assert isinstance(exc_info.value.__cause__, RuntimeError)
