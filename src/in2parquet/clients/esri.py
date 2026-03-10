import httpx
from tqdm import tqdm
from shapely.geometry import Point, Polygon
from shapely import ops
from pyproj import Transformer

def esri_to_shapely(esri_geom):
    """
    Convert Esri JSON geometry to Shapely geometry.

    Args:
        esri_geom: Esri geometry dict

    Returns:
        Shapely geometry object
    """
    if not esri_geom:
        return None

    # Point geometry
    if "x" in esri_geom and "y" in esri_geom:
        return Point(esri_geom["x"], esri_geom["y"])

    # Polygon geometry
    elif "rings" in esri_geom:
        rings = esri_geom["rings"]
        if not rings:
            return None

        # First ring is exterior, rest are holes
        exterior = rings[0]
        holes = rings[1:] if len(rings) > 1 else []

        return Polygon(exterior, holes)

    # Polyline geometry
    elif "paths" in esri_geom:
        paths = esri_geom["paths"]
        if not paths:
            return None

        if len(paths) == 1:
            return LineString(paths[0])
        else:
            return MultiLineString(paths)

    # Multipoint geometry
    elif "points" in esri_geom:
        points = esri_geom["points"]
        if not points:
            return None
        return MultiPoint([Point(p) for p in points])

    return None


class EsriClient:
    """Client for querying Esri REST API endpoints."""

    def __init__(self, url, timeout: int = 300):
        """
        Initialize Esri client.

        Args:
            url: Base URL of the Esri FeatureServer layer
            timeout: Seconds to wait for 300/60 = 5 minutes
        """
        self.url = url.rstrip("/")
        self.query_url = f"{self.url}/query"
        self.timeout = timeout
        self.service_crs = None  # Will be populated when we query service metadata

    def get_service_info(self):
        """
        Get service metadata including spatial reference.

        Returns:
            Dictionary with service info
        """
        with httpx.Client(timeout=self.timeout) as client:
            response = client.get(
                self.url, params={"f": "json"}, headers={"User-Agent": "in2parquet"}
            )
            response.raise_for_status()
            return response.json()

    def get_crs(self):
        """
        Get the CRS/spatial reference of the service.

        Returns:
            CRS code as string (e.g., 'EPSG:2273' or 'ESRI:102733')
        """
        if self.service_crs:
            return self.service_crs

        info = self.get_service_info()

        # Check for spatial reference - try sourceSpatialReference first
        sr = None
        if "sourceSpatialReference" in info:
            sr = info["sourceSpatialReference"]
        elif "spatialReference" in info:
            sr = info["spatialReference"]

        if sr:
            # Prefer latestWkid over wkid as it's more current
            wkid = sr.get("latestWkid") or sr.get("wkid")

            if wkid:
                # If wkid > 32767, it's an ESRI code, use ESRI authority
                # Otherwise use EPSG
                if wkid > 32767:
                    self.service_crs = f"ESRI:{wkid}"
                else:
                    self.service_crs = f"EPSG:{wkid}"
                return self.service_crs

        # Default to WGS84 if not found
        self.service_crs = "EPSG:4326"
        return self.service_crs

    def fetch_all(
        self,
        where: str = "1=1",
        show_progress: bool = True,
        target_crs: str = "EPSG:4326",
    ):
        """
        Fetch all features from the endpoint, handling pagination.

        Args:
            where: SQL WHERE clause for filtering (default: '1=1' for all records)
            show_progress: Boolean that determines whether to show the progress bar or not
            target_crs: Target CRS for output (default: 'EPSG:4326')

        Returns:
            Tuple of (features, crs) where features is a list of dicts
        """
        # Get the service CRS
        source_crs = self.get_crs()

        if show_progress:
            print(f"Service CRS: {source_crs}")
            if source_crs != target_crs:
                print(f"Will reproject to: {target_crs}")

        all_features = []
        offset = 0
        exceeded_limit = True

        # Create transformer if reprojection needed
        transformer = None
        print (source_crs, target_crs)
        if source_crs != target_crs:
            transformer = Transformer.from_crs(source_crs, target_crs, always_xy=True)


        # Create progress bar
        pbar = tqdm(
            desc="Fetching features", unit=" features", disable=not show_progress
        )

        with httpx.Client(timeout=self.timeout) as client:
            while exceeded_limit:
                params = {
                    "where": where,
                    "outFields": "*",
                    "f": "json",
                    "resultOffset": offset,
                }

                try:
                    response = client.get(
                        self.query_url,
                        params=params,
                        headers={"User-Agent": "in2parquet"},
                    )

                    response.raise_for_status()

                except httpx.ReadTimeout:
                    pbar.close()
                    raise Exception(
                        f"Request timed out after {self.timeout} seconds. "
                        f"Try increasing timeout with --timeout option or use a more specific WHERE clause to reduce data size."
                    )

                data = response.json()
                esri_features = data.get("features", [])

                # Convert Esri features to generic format with Shapely geometries
                for feature in esri_features:
                    geom = esri_to_shapely(feature.get('geometry', {}))

                    # Reproject geometry if needed
                    if transformer and geom:
                        geom = ops.transform(transformer.transform, geom)

                    generic_feature = {
                        'attributes': feature.get('attributes', {}),
                        'geometry': geom
                    }
                    all_features.append(generic_feature)

                pbar.update(len(esri_features))
                pbar.set_postfix({"total": len(all_features)})

                # Check if we need to fetch more
                exceeded_limit = data.get("exceededTransferLimit", False)
                offset += len(esri_features)

                # Safety check - if we got 0 features, stop
                if len(esri_features) == 0:
                    break
        pbar.close()

        return all_features, target_crs
