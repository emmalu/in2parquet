import pytest
from pathlib import Path
import geopandas as gpd
from shapely.geometry import Point, Polygon
from in2parquet.parquet_writer import ParquetWriter


def test_writes_geoparquet_file(tmp_path, sample_generic_point_features):
    """Should write features to GeoParquet file"""
    output_file = tmp_path / "test.parquet"

    writer = ParquetWriter()
    writer.write(sample_generic_point_features, str(output_file))

    # File should exist
    assert output_file.exists()


def test_geoparquet_has_correct_rows(tmp_path, sample_generic_point_features):
    """Should write correct number of rows"""
    output_file = tmp_path / "test.parquet"
    writer = ParquetWriter()
    writer.write(sample_generic_point_features, str(output_file))

    # Read back and verify
    gdf = gpd.read_parquet(output_file)
    assert len(gdf) == 2


def test_geoparquet_has_geometry_column(tmp_path, sample_generic_point_features):
    """Should include geometry column"""
    output_file = tmp_path / "test.parquet"
    writer = ParquetWriter()
    writer.write(sample_generic_point_features, str(output_file))

    # Check for geometry column
    gdf = gpd.read_parquet(output_file)
    assert "geometry" in gdf.columns
    assert gdf.geometry is not None


def test_preserves_attributes(tmp_path, sample_generic_point_features):
    """Should preserve all attribute fields"""
    output_file = tmp_path / "test.parquet"
    writer = ParquetWriter()
    writer.write(sample_generic_point_features, str(output_file))

    gdf = gpd.read_parquet(output_file)
    gdf = gdf.sort_values("OBJECTID")

    assert gdf.iloc[0]["name"] == "Point A"
    assert gdf.iloc[0]["value"] == 100
    assert gdf.iloc[1]["name"] == "Point B"
    assert gdf.iloc[1]["value"] == 200


def test_handles_polygon_geometries(tmp_path, sample_generic_polygon_features):
    """Should handle Shapely Polygon geometries"""
    output_file = tmp_path / "polygons.parquet"
    writer = ParquetWriter()
    writer.write(sample_generic_polygon_features, str(output_file))

    gdf = gpd.read_parquet(output_file)
    assert len(gdf) == 1
    assert gdf.geometry.geom_type[0] == "Polygon"
    assert gdf.iloc[0]["name"] == "Park A"


def test_creates_parent_directories(tmp_path, sample_generic_point_features):
    """Should create parent directories if they don't exist"""
    output_file = tmp_path / "nested" / "dir" / "test.parquet"

    writer = ParquetWriter()
    writer.write(sample_generic_point_features, str(output_file))

    # File and parent directories should exist
    assert output_file.exists()
    assert output_file.parent.exists()
