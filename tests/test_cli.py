# tests/test_cli.py
import pytest
from in2parquet.to_parquet import parse_args


def test_no_arguments_shows_help():
    """Should raise SystemExit (shows help) when no arguments provided"""
    with pytest.raises(SystemExit):
        parse_args([])


def test_convert_requires_url_argument():
    """Should raise SystemExit when convert command has no URL"""
    with pytest.raises(SystemExit):
        parse_args(["convert"])


def test_view_requires_file_argument():
    """Should raise SystemExit when view command has no file"""
    with pytest.raises(SystemExit):
        parse_args(["view"])


def test_accepts_url_argument():
    """Should parse URL from arguments"""
    args = parse_args(["https://example.com/api/endpoint"])
    assert args.url == "https://example.com/api/endpoint"


def test_uses_default_output_filename():
    """Should use 'output.parquet' as default output file"""
    args = parse_args(["https://example.com/api"])
    assert args.output == "output.parquet"


def test_accepts_custom_output_filename():
    """Should accept custom output filename"""
    args = parse_args(["https://example.com/api", "--output", "my_data.parquet"])
    assert args.output == "my_data.parquet"


def test_service_type_defaults_to_auto():
    """Should auto-detect service type by default"""
    args = parse_args(["https://example.com/api"])
    assert args.service_type == "auto"


def test_accepts_explicit_service_type():
    """Should accept explicit service type"""
    args = parse_args(["https://example.com/api", "--type", "esri"])
    assert args.service_type == "esri"

    args = parse_args(["https://example.com/api", "--type", "stac"])
    assert args.service_type == "stac"


def test_accepts_where_clause():
    """Should accept SQL where clause for filtering"""
    args = parse_args(["https://example.com/api", "--where", "Year_built IS NOT NULL"])
    assert args.where == "Year_built IS NOT NULL"


def test_where_clause_defaults_to_all():
    """Should default to '1=1' (all records) when no where clause provided"""
    args = parse_args(["https://example.com/api"])
    assert args.where == "1=1"


def test_view_subcommand_accepts_file():
    """Should accept view subcommand with file path"""
    args = parse_args(["view", "data/test.parquet"])
    assert args.command == "view"
    assert args.file == "data/test.parquet"


def test_view_accepts_custom_port():
    """Should accept custom server port"""
    args = parse_args(["view", "data/test.parquet", "--port", "9000"])
    assert args.command == "view"
    assert args.port == 9000


def test_view_port_defaults_to_8000():
    """Should default port to 8000"""
    args = parse_args(["view", "data/test.parquet"])
    assert args.port == 8000


def test_view_accepts_columns():
    """Should accept custom columns"""
    args = parse_args(["view", "data/test.parquet", "--columns", "GENUSE", "LGLACRES", "YRBUILT"])
    assert args.command == "view"
    assert args.columns == ["GENUSE", "LGLACRES", "YRBUILT"]


def test_view_columns_defaults_to_none():
    """Should default columns to None (all columns)"""
    args = parse_args(["view", "data/test.parquet"])
    assert args.columns is None


def test_doctor_subcommand_accepts_file():
    """Should accept doctor subcommand with file path"""
    args = parse_args(["doctor", "data/test.parquet"])
    assert args.command == "doctor"
    assert args.file == "data/test.parquet"
