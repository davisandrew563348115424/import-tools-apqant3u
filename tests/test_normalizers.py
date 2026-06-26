"""Tests for import_tools.normalizers - focused on error propagation."""

from __future__ import annotations

from datetime import date

import pytest

from import_tools.exceptions import ImportResult, NormalizationError
from import_tools.normalizers import (
    apply_mapping,
    coerce_date,
    coerce_float,
    coerce_int,
    normalize_custom,
    strip_whitespace,
    to_lowercase,
)


def _result_with(records: list[dict]) -> ImportResult:
    r = ImportResult()
    r.records = records
    return r


class TestStripWhitespace:
    def test_strips_all_fields(self) -> None:
        result = _result_with([{"a": "  hello  ", "b": " world "}])
        out = strip_whitespace(result)
        assert out.records[0] == {"a": "hello", "b": "world"}

    def test_strips_specific_fields(self) -> None:
        result = _result_with([{"a": "  x  ", "b": "  y  "}])
        out = strip_whitespace(result, fields=["a"])
        assert out.records[0]["a"] == "x"
        assert out.records[0]["b"] == "  y  "


class TestToLowercase:
    def test_lowercases_strings(self) -> None:
        result = _result_with([{"name": "ALICE"}])
        out = to_lowercase(result, ["name"])
        assert out.records[0]["name"] == "alice"

    def test_non_string_produces_warning(self) -> None:
        result = _result_with([{"val": 42}])
        out = to_lowercase(result, ["val"])
        assert len(out.warnings) == 1
        assert "non-string" in out.warnings[0]


class TestCoerceInt:
    def test_string_to_int(self) -> None:
        result = _result_with([{"age": "25"}])
        out = coerce_int(result, ["age"])
        assert out.records[0]["age"] == 25

    def test_invalid_string_raises(self) -> None:
        result = _result_with([{"age": "abc"}])
        with pytest.raises(NormalizationError, match="cannot convert") as exc_info:
            coerce_int(result, ["age"])
        assert exc_info.value.__cause__ is not None

    def test_float_to_int_when_whole(self) -> None:
        result = _result_with([{"count": 3.0}])
        out = coerce_int(result, ["count"])
        assert out.records[0]["count"] == 3

    def test_none_skipped(self) -> None:
        result = _result_with([{"age": None}])
        out = coerce_int(result, ["age"])
        assert out.records[0]["age"] is None


class TestCoerceFloat:
    def test_string_to_float(self) -> None:
        result = _result_with([{"price": "9.99"}])
        out = coerce_float(result, ["price"])
        assert out.records[0]["price"] == 9.99

    def test_invalid_raises(self) -> None:
        result = _result_with([{"price": "free"}])
        with pytest.raises(NormalizationError, match="cannot convert"):
            coerce_float(result, ["price"])

    def test_int_to_float(self) -> None:
        result = _result_with([{"val": 5}])
        out = coerce_float(result, ["val"])
        assert out.records[0]["val"] == 5.0


class TestCoerceDate:
    def test_valid_date_string(self) -> None:
        result = _result_with([{"d": "2024-01-15"}])
        out = coerce_date(result, ["d"])
        assert out.records[0]["d"] == date(2024, 1, 15)

    def test_invalid_date_raises(self) -> None:
        result = _result_with([{"d": "not-a-date"}])
        with pytest.raises(NormalizationError, match="cannot parse"):
            coerce_date(result, ["d"])

    def test_non_string_raises(self) -> None:
        result = _result_with([{"d": 12345}])
        with pytest.raises(NormalizationError, match="expected string"):
            coerce_date(result, ["d"])

    def test_custom_format(self) -> None:
        result = _result_with([{"d": "15/01/2024"}])
        out = coerce_date(result, ["d"], fmt="%d/%m/%Y")
        assert out.records[0]["d"] == date(2024, 1, 15)


class TestApplyMapping:
    def test_valid_mapping(self) -> None:
        result = _result_with([{"status": "A"}])
        out = apply_mapping(result, "status", {"A": "Active", "I": "Inactive"})
        assert out.records[0]["status"] == "Active"

    def test_unmapped_strict_raises(self) -> None:
        result = _result_with([{"status": "X"}])
        with pytest.raises(NormalizationError, match="no mapping"):
            apply_mapping(result, "status", {"A": "Active"})

    def test_unmapped_with_default(self) -> None:
        result = _result_with([{"status": "X"}])
        out = apply_mapping(result, "status", {"A": "Active"}, default="Unknown")
        assert out.records[0]["status"] == "Unknown"
        assert len(out.warnings) == 1

    def test_unmapped_non_strict_warns(self) -> None:
        result = _result_with([{"status": "X"}])
        out = apply_mapping(result, "status", {"A": "Active"}, strict=False)
        assert out.records[0]["status"] == "X"
        assert len(out.warnings) == 1


class TestNormalizeCustom:
    def test_transform_applied(self) -> None:
        result = _result_with([{"x": 1}])
        out = normalize_custom(result, lambda i, r: {**r, "x": r["x"] * 2})
        assert out.records[0]["x"] == 2

    def test_transform_exception_wrapped(self) -> None:
        def bad(idx: int, rec: dict) -> dict:
            raise ValueError("boom")

        result = _result_with([{"x": 1}])
        with pytest.raises(NormalizationError, match="Custom normalizer failed") as exc_info:
            normalize_custom(result, bad)
        assert isinstance(exc_info.value.__cause__, ValueError)
