import pytest
import geopandas as gpd
from shapely.geometry import Point, Polygon



@pytest.fixture
def sample_service_info():
    """Mock Esri service metadata response"""
    return {
        "currentVersion": 10.91,
        "serviceDescription": "Test service",
        "spatialReference": {
            "wkid": 4326,
            "latestWkid": 4326
        }
    }


@pytest.fixture
def sample_esri_response_single_page():
    """Mock response with all features in one page"""
    return {
        "features": [
            {
                "attributes": {"OBJECTID": 1, "name": "Feature 1"},
                "geometry": {"x": -122.4, "y": 37.8}
            },
            {
                "attributes": {"OBJECTID": 2, "name": "Feature 2"},
                "geometry": {"x": -122.5, "y": 37.9}
            }
        ],
        "exceededTransferLimit": False
    }


@pytest.fixture
def sample_esri_response_page_1():
    """Mock response for first page with more data available"""
    return {
        "features": [
            {"attributes": {"OBJECTID": 1, "name": "Feature 1"}, "geometry": {"x": -122.4, "y": 37.8}}
        ],
        "exceededTransferLimit": True
    }


@pytest.fixture
def sample_esri_response_page_2():
    """Mock response for second/final page"""
    return {
        "features": [
            {"attributes": {"OBJECTID": 2, "name": "Feature 2"}, "geometry": {"x": -122.5, "y": 37.9}}
        ],
        "exceededTransferLimit": False
    }


@pytest.fixture
def sample_generic_point_features():
    """Sample features in generic format with Shapely Point geometries"""
    return [
        {
            "attributes": {"OBJECTID": 1, "name": "Point A", "value": 100},
            "geometry": Point(-122.4, 37.8),
        },
        {
            "attributes": {"OBJECTID": 2, "name": "Point B", "value": 200},
            "geometry": Point(-122.5, 37.9),
        },
    ]


@pytest.fixture
def sample_generic_polygon_features():
    """Sample features in generic format with Shapely Polygon geometries"""
    return [
        {
            "attributes": {"OBJECTID": 1, "name": "Park A"},
            "geometry": Polygon(
                [
                    (-122.4, 37.8),
                    (-122.4, 37.9),
                    (-122.3, 37.9),
                    (-122.3, 37.8),
                    (-122.4, 37.8),
                ]
            ),
        }
    ]


@pytest.fixture
def sample_esri_point_features():
    """Sample Esri features with point geometries"""
    return [
        {
            "attributes": {"OBJECTID": 1, "name": "Point A", "value": 100},
            "geometry": {"x": -122.4, "y": 37.8},
        },
        {
            "attributes": {"OBJECTID": 2, "name": "Point B", "value": 200},
            "geometry": {"x": -122.5, "y": 37.9},
        },
    ]


@pytest.fixture
def sample_geoparquet(tmp_path):
    """Create a sample GeoParquet file for testing"""
    gdf = gpd.GeoDataFrame(
        {"name": ["Point A", "Point B"], "value": [100, 200]},
        geometry=[Point(-122.4, 37.8), Point(-122.5, 37.9)],
        crs="EPSG:4326",
    )

    parquet_file = tmp_path / "test.parquet"
    gdf.to_parquet(parquet_file)
    return parquet_file


@pytest.fixture
def sample_wgs84_parquet(tmp_path):
    """Create a sample GeoParquet in WGS84"""
    gdf = gpd.GeoDataFrame(
        {"name": ["Park A"], "value": [100]},
        geometry=[Polygon([(-80, 32), (-80, 33), (-79, 33), (-79, 32), (-80, 32)])],
        crs="EPSG:4326",
    )

    parquet_file = tmp_path / "wgs84.parquet"
    gdf.to_parquet(parquet_file)
    return parquet_file


@pytest.fixture
def sample_projected_parquet(tmp_path):
    """Create a sample GeoParquet in State Plane (projected)"""
    # State Plane South Carolina coordinates (EPSG:2273)
    gdf = gpd.GeoDataFrame(
        {"name": ["Park A"], "value": [100]},
        geometry=[
            Polygon(
                [
                    (2000000, 700000),
                    (2000000, 710000),
                    (2010000, 710000),
                    (2010000, 700000),
                    (2000000, 700000),
                ]
            )
        ],
        crs="EPSG:2273",
    )

    parquet_file = tmp_path / "projected.parquet"
    gdf.to_parquet(parquet_file)
    return parquet_file
