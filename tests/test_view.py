import pytest
from in2parquet.viewer import ParquetViewer
import duckdb


def test_reads_parquet_metadata(sample_geoparquet):
    """Should successfully read parquet file metadata using DuckDB"""
    viewer = ParquetViewer()

    # Read metadata using DuckDB
    conn = duckdb.connect()
    conn.install_extension("spatial")
    conn.load_extension("spatial")

    result = conn.execute(f"""
        SELECT
            MIN(ST_XMin(geometry)) as minx,
            MIN(ST_YMin(geometry)) as miny,
            MAX(ST_XMax(geometry)) as maxx,
            MAX(ST_YMax(geometry)) as maxy,
            COUNT(*) as total_features
        FROM read_parquet('{sample_geoparquet}')
    """).fetchone()

    minx, miny, maxx, maxy, total_features = result
    conn.close()

    # Should have valid bounds
    assert minx is not None
    assert miny is not None
    assert maxx is not None
    assert maxy is not None
    assert total_features > 0


def test_viewer_can_be_instantiated():
    """Should be able to create a ParquetViewer instance"""
    viewer = ParquetViewer()
    assert viewer is not None
    assert hasattr(viewer, 'view')
    assert hasattr(viewer, '_serve_map_duckdb')
