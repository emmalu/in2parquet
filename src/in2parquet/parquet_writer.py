import geopandas as gpd
from pathlib import Path


class ParquetWriter:
    """Write features to GeoParquet format using GeoPandas."""

    def write(self, features, output_path, crs="EPSG:4326"):
        """
        Write features to GeoParquet file.

        Expects features in generic format with Shapely geometries.

        Args:
            features: List of feature dictionaries with 'attributes' and 'geometry'
            output_path: Path to output .parquet file
            crs: Coordinate reference system (default: EPSG:4326)
        """
        if not features:
            raise ValueError("No features to write")

        # Ensure parent directory exists
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # Separate attributes and geometries
        rows = []
        geometries = []

        for feature in features:
            attrs = feature.get('attributes', {})
            geom = feature.get('geometry')

            rows.append(attrs)
            geometries.append(geom)

        # Create GeoDataFrame with specified CRS
        gdf = gpd.GeoDataFrame(rows, geometry=geometries, crs=crs)

        # Write to GeoParquet
        gdf.to_parquet(str(output_file), compression="snappy")
