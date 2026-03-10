import pytest
from pathlib import Path
import geopandas as gpd
from shapely.geometry import Point, Polygon
from in2parquet.doctor import ParquetDoctor

import pytest
from pathlib import Path
import geopandas as gpd
from shapely.geometry import Point, Polygon
from in2parquet.doctor import ParquetDoctor


def test_diagnose_wgs84_file(sample_wgs84_parquet, capsys):
    """Should correctly identify WGS84 coordinates"""
    doctor = ParquetDoctor()
    report = doctor.diagnose(str(sample_wgs84_parquet))

    # CRS string should contain EPSG:4326 or indicate WGS84
    assert "EPSG:4326" in report["crs"] or "WGS 84" in report["crs"]
    assert report["is_wgs84"] == True
    assert report["needs_reprojection"] == False


def test_diagnose_projected_file(sample_projected_parquet, capsys):
    """Should correctly identify projected coordinates"""
    doctor = ParquetDoctor()
    report = doctor.diagnose(str(sample_projected_parquet))

    # CRS should indicate it's not WGS84
    assert report["is_wgs84"] == False
    assert report["needs_reprojection"] == True


def test_print_report_shows_details(sample_wgs84_parquet, capsys):
    """Should print diagnostic report"""
    doctor = ParquetDoctor()
    report = doctor.diagnose(str(sample_wgs84_parquet))
    doctor.print_report(report)

    captured = capsys.readouterr()
    assert "CRS" in captured.out
    assert "WGS" in captured.out or "EPSG" in captured.out
