import pytest
import httpx
import re
from in2parquet.clients.esri import EsriClient, esri_to_shapely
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


def test_fetch_all_single_page(httpx_mock, sample_service_info, sample_esri_response_single_page):
    """Should fetch all features when response fits in one page"""
    url = "https://example.com/FeatureServer/0"

    # Mock service info request
    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}\\?f=json"),
        json=sample_service_info
    )

    # Mock the query response
    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}/query.*"),
        json=sample_esri_response_single_page
    )

    client = EsriClient(url)
    features, crs = client.fetch_all(show_progress=False)

    assert len(features) == 2
    assert features[0]["attributes"]["name"] == "Feature 1"
    assert features[1]["attributes"]["name"] == "Feature 2"
    assert crs == "EPSG:4326"


def test_fetch_all_with_pagination(httpx_mock, sample_service_info, sample_esri_response_page_1, sample_esri_response_page_2):
    """Should handle pagination when exceededTransferLimit is True"""
    url = "https://example.com/FeatureServer/0"

    # Mock service info request
    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}\\?f=json"),
        json=sample_service_info
    )

    # Mock first request (with pagination needed)
    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}/query.*"),
        json=sample_esri_response_page_1
    )

    # Mock second request (final page)
    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}/query.*"),
        json=sample_esri_response_page_2
    )

    client = EsriClient(url)
    features, crs = client.fetch_all(show_progress=False)

    # Should have combined features from both pages
    assert len(features) == 2
    assert features[0]["attributes"]["OBJECTID"] == 1
    assert features[1]["attributes"]["OBJECTID"] == 2


def test_handles_http_error(httpx_mock, sample_service_info):
    """Should raise error for HTTP failures"""
    url = "https://example.com/FeatureServer/0"

    # Mock service info request
    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}\\?f=json"),
        json=sample_service_info
    )

    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}/query.*"),
        status_code=404
    )

    client = EsriClient(url)

    with pytest.raises(httpx.HTTPStatusError):
        client.fetch_all(show_progress=False)


def test_fetch_all_converts_geometries_to_shapely(httpx_mock, sample_service_info):
    """Should convert Esri geometries to Shapely in the returned features"""
    url = "https://example.com/FeatureServer/0"

    esri_response = {
        "features": [
            {
                "attributes": {"OBJECTID": 1, "name": "Point A"},
                "geometry": {"x": -122.4, "y": 37.8}
            }
        ],
        "exceededTransferLimit": False
    }

    # Mock service info request
    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}\\?f=json"),
        json=sample_service_info
    )

    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}/query.*"),
        json=esri_response
    )

    client = EsriClient(url)
    features, crs = client.fetch_all(show_progress=False)

    # Should have converted geometry to Shapely
    assert len(features) == 1
    assert isinstance(features[0]['geometry'], Point)
    assert features[0]['attributes']['name'] == "Point A"


def test_fetch_with_custom_where_clause(httpx_mock, sample_service_info, sample_esri_response_single_page):
    """Should use custom WHERE clause when provided"""
    url = "https://example.com/FeatureServer/0"

    # Mock service info request
    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}\\?f=json"),
        json=sample_service_info
    )

    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}/query.*"),
        json=sample_esri_response_single_page
    )

    client = EsriClient(url)
    features, crs = client.fetch_all(where='Year_built IS NOT NULL', show_progress=False)

    # Verify the WHERE clause was used in the request
    request = httpx_mock.get_requests()[1]  # Second request (first is service info)
    assert 'Year_built' in str(request.url)


def test_uses_custom_timeout(httpx_mock, sample_service_info, sample_esri_response_single_page):
    """Should accept custom timeout settings"""
    url = "https://example.com/FeatureServer/0"

    # Mock service info request
    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}\\?f=json"),
        json=sample_service_info
    )

    httpx_mock.add_response(
        method="GET",
        url=re.compile(f"{re.escape(url)}/query.*"),
        json=sample_esri_response_single_page
    )

    # Should be able to specify longer timeout
    client = EsriClient(url, timeout=300)  # 5 minutes
    features, crs = client.fetch_all(show_progress=False)

    assert len(features) == 2


def test_esri_to_shapely_point():
    """Should convert Esri point to Shapely Point"""
    esri_geom = {"x": -122.4, "y": 37.8}
    shapely_geom = esri_to_shapely(esri_geom)

    assert isinstance(shapely_geom, Point)
    assert shapely_geom.x == -122.4
    assert shapely_geom.y == 37.8


def test_esri_to_shapely_polygon():
    """Should convert Esri polygon to Shapely Polygon"""
    esri_geom = {
        "rings": [[
            [-122.4, 37.8],
            [-122.4, 37.9],
            [-122.3, 37.9],
            [-122.3, 37.8],
            [-122.4, 37.8]
        ]]
    }
    shapely_geom = esri_to_shapely(esri_geom)

    assert isinstance(shapely_geom, Polygon)

def test_reprojection_actually_transforms_coordinates(httpx_mock):
    """Test that coordinates are actually transformed, not just relabeled"""
    # Service is in State Plane (EPSG:2273) - NOT WGS84
    service_info = {
        "currentVersion": 10.91,
        "serviceDescription": "Test service",
        "spatialReference": {
            "wkid": 2273,  # State Plane South Carolina
            "latestWkid": 2273
        }
    }

    httpx_mock.add_response(
        method="GET",
        url=re.compile(r".*/FeatureServer/0\?f=json"),
        json=service_info  # Use State Plane service info
    )

    # Response with State Plane coordinates
    response_data = {
        "features": [
            {
                "geometry": {"x": 2327318.0, "y": 350791.5},  # State Plane
                "attributes": {"OBJECTID": 1, "name": "Park A"}
            }
        ]
    }

    httpx_mock.add_response(
        method="GET",
        url=re.compile(r".*/FeatureServer/0/query.*"),
        json=response_data
    )

    client = EsriClient("https://example.com/FeatureServer/0")
    features, crs = client.fetch_all(show_progress=False)

    # Verify CRS is WGS84
    assert crs == "EPSG:4326"

    # Verify coordinates are ACTUALLY transformed to lat/lon
    geom = features[0]['geometry']
    x, y = geom.x, geom.y

    # State Plane coords are in hundreds of thousands/millions
    # WGS84 should be around -80, 32 for Charleston
    assert -81 < x < -79, f"X coordinate {x} is still in State Plane, not WGS84!"
    assert 32 < y < 34, f"Y coordinate {y} is still in State Plane, not WGS84!"
