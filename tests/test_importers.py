"""Tests for import_tools.importers - focused on error handling paths."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from import_tools.exceptions import FileAccessError, ParseError
from import_tools.importers import read_csv, read_csv_text, read_json


class TestReadCSV:
    def test_valid_csv(self, tmp_path: Path) -> None:
        f = tmp_path / "data.csv"
        f.write_text("id,name\n1,Alice\n2,Bob\n")
        result = read_csv(f)
        assert result.ok
        assert len(result.records) == 2
        assert result.records[0] == {"id": "1", "name": "Alice"}

    def test_file_not_found_raises_file_access_error(self) -> None:
        with pytest.raises(FileAccessError, match="not found"):
            read_csv("/nonexistent/path.csv")

    def test_permission_denied_raises_file_access_error(self, tmp_path: Path) -> None:
        f = tmp_path / "noperm.csv"
        f.write_text("a,b\n1,2\n")
        f.chmod(0o000)
        try:
            with pytest.raises(FileAccessError, match="Permission denied"):
                read_csv(f)
        finally:
            f.chmod(0o644)

    def test_empty_file_raises_parse_error(self, tmp_path: Path) -> None:
        f = tmp_path / "empty.csv"
        f.write_text("")
        with pytest.raises(ParseError, match="empty"):
            read_csv(f)

    def test_whitespace_only_raises_parse_error(self, tmp_path: Path) -> None:
        f = tmp_path / "ws.csv"
        f.write_text("   \n  \n")
        with pytest.raises(ParseError, match="empty"):
            read_csv(f)

    def test_extra_columns_produce_warnings(self, tmp_path: Path) -> None:
        f = tmp_path / "extra.csv"
        f.write_text("a,b\n1,2,3\n")
        result = read_csv(f)
        assert len(result.warnings) == 1
        assert "extra columns" in result.warnings[0]

    def test_missing_values_produce_warnings(self, tmp_path: Path) -> None:
        f = tmp_path / "miss.csv"
        f.write_text("a,b,c\n1,2\n")
        result = read_csv(f)
        assert any("missing values" in w for w in result.warnings)

    def test_header_only_warns_no_data(self, tmp_path: Path) -> None:
        f = tmp_path / "header.csv"
        f.write_text("a,b,c\n")
        result = read_csv(f)
        assert len(result.records) == 0
        assert any("no data rows" in w for w in result.warnings)

    def test_encoding_error_raises_file_access_error(self, tmp_path: Path) -> None:
        f = tmp_path / "bad_enc.csv"
        f.write_bytes(b"\xff\xfe" + "id,name\n".encode("utf-16-le"))
        with pytest.raises(FileAccessError, match="Encoding error"):
            read_csv(f, encoding="ascii")

    def test_chained_exception_preserved(self) -> None:
        with pytest.raises(FileAccessError) as exc_info:
            read_csv("/no/such/file.csv")
        assert exc_info.value.__cause__ is not None
        assert isinstance(exc_info.value.__cause__, FileNotFoundError)


class TestReadJSON:
    def test_valid_json_array(self, tmp_path: Path) -> None:
        f = tmp_path / "data.json"
        f.write_text(json.dumps([{"id": 1}, {"id": 2}]))
        result = read_json(f)
        assert result.ok
        assert len(result.records) == 2

    def test_file_not_found(self) -> None:
        with pytest.raises(FileAccessError, match="not found"):
            read_json("/no/file.json")

    def test_empty_file(self, tmp_path: Path) -> None:
        f = tmp_path / "empty.json"
        f.write_text("")
        with pytest.raises(ParseError, match="empty"):
            read_json(f)

    def test_malformed_json(self, tmp_path: Path) -> None:
        f = tmp_path / "bad.json"
        f.write_text("{not valid json")
        with pytest.raises(ParseError, match="JSON decode error"):
            read_json(f)

    def test_malformed_json_chains_cause(self, tmp_path: Path) -> None:
        f = tmp_path / "bad2.json"
        f.write_text("{nope}")
        with pytest.raises(ParseError) as exc_info:
            read_json(f)
        assert isinstance(exc_info.value.__cause__, json.JSONDecodeError)

    def test_non_array_top_level(self, tmp_path: Path) -> None:
        f = tmp_path / "obj.json"
        f.write_text(json.dumps({"key": "value"}))
        with pytest.raises(ParseError, match="Expected a JSON array"):
            read_json(f)

    def test_non_dict_items_recorded_as_errors(self, tmp_path: Path) -> None:
        f = tmp_path / "mixed.json"
        f.write_text(json.dumps([{"id": 1}, "bad", 42, {"id": 2}]))
        result = read_json(f)
        assert len(result.records) == 2
        assert len(result.errors) == 2
        assert "expected an object" in result.errors[0]


class TestReadCSVText:
    def test_basic(self) -> None:
        result = read_csv_text("x,y\n1,2\n3,4\n")
        assert len(result.records) == 2

    def test_empty_raises(self) -> None:
        with pytest.raises(ParseError, match="empty"):
            read_csv_text("")
