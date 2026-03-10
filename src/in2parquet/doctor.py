import geopandas as gpd
from pathlib import Path
import numpy as np


class ParquetDoctor:
    """Diagnostic tool for GeoParquet files."""

    def diagnose(self, parquet_path):
        """
        Diagnose a GeoParquet file for potential issues.

        Args:
            parquet_path: Path to GeoParquet file

        Returns:
            Dictionary with diagnostic information
        """
        gdf = gpd.read_parquet(parquet_path)

        # Get basic info
        total_features = len(gdf)

        # Get CRS as EPSG code if possible
        if gdf.crs:
            try:
                # Try to get EPSG code
                crs = gdf.crs.to_string()
            except:
                crs = str(gdf.crs)
        else:
            crs = "None"

        # Get geometry types, filtering out NaN/None values
        geom_types_raw = gdf.geometry.geom_type.unique()
        geom_types = [
            str(g) for g in geom_types_raw if not (isinstance(g, float) and np.isnan(g))
        ]

        bounds = gdf.total_bounds.tolist()

        # Check if it's WGS84 - compare using the CRS object
        is_wgs84 = False
        if gdf.crs:
            # Check if CRS is WGS84 (EPSG:4326)
            try:
                is_wgs84 = gdf.crs.to_epsg() == 4326
            except:
                is_wgs84 = gdf.crs == "EPSG:4326"

        # Get sample coordinates from first valid geometry
        first_geom = None
        for geom in gdf.geometry:
            if geom is not None and not (isinstance(geom, float) and np.isnan(geom)):
                first_geom = geom
                break

        sample_coords = None
        if first_geom:
            if hasattr(first_geom, "exterior"):
                coords = list(first_geom.exterior.coords)[:3]
                sample_coords = coords
            elif hasattr(first_geom, "coords"):
                coords = list(first_geom.coords)[:3]
                sample_coords = coords

        # Analyze coordinate system
        x, y = bounds[0], bounds[1]  # min_x, min_y

        coord_analysis = {}
        if abs(x) > 180 or abs(y) > 90:
            coord_analysis["type"] = "projected"
            coord_analysis["message"] = (
                "Coordinates appear to be in a projected system (not lat/lon)"
            )
        else:
            coord_analysis["type"] = "geographic"
            coord_analysis["message"] = "Coordinates appear to be in lat/lon format"

        needs_reprojection = not is_wgs84 and coord_analysis["type"] == "projected"

        # Count null geometries
        null_geom_count = gdf.geometry.isna().sum()

        return {
            "file": parquet_path,
            "total_features": total_features,
            "null_geometries": null_geom_count,
            "crs": crs,
            "is_wgs84": is_wgs84,
            "geometry_types": geom_types,
            "bounds": bounds,
            "sample_coords": sample_coords,
            "coord_analysis": coord_analysis,
            "needs_reprojection": needs_reprojection,
        }

    def print_report(self, report):
        """
        Print a diagnostic report.

        Args:
            report: Dictionary from diagnose()
        """
        print("\n" + "=" * 60)
        print("GeoParquet Diagnostic Report")
        print("=" * 60)

        print(f"\n📁 File: {report['file']}")
        print(f"📊 Total features: {report['total_features']}")

        if report["null_geometries"] > 0:
            print(f"⚠️  Null geometries: {report['null_geometries']}")

        print(f"🗺️  CRS: {report['crs']}")
        print(
            f"📐 Geometry types: {', '.join(report['geometry_types']) if report['geometry_types'] else 'None'}"
        )

        print(f"\n📍 Bounds (minx, miny, maxx, maxy):")
        print(f"   {report['bounds']}")

        if report["sample_coords"]:
            print(f"\n🔍 Sample coordinates (first 3 points):")
            for i, coord in enumerate(report["sample_coords"][:3]):
                print(f"   {i + 1}. {coord}")

        print(f"\n🎯 Coordinate Analysis:")
        print(f"   Type: {report['coord_analysis']['type']}")
        print(f"   {report['coord_analysis']['message']}")

        if report["is_wgs84"]:
            print(f"\n✅ Status: File is in WGS84 (EPSG:4326) - Good for web mapping!")
        elif report["needs_reprojection"]:
            print(
                f"\n⚠️  Warning: File needs reprojection to WGS84 for proper web display"
            )
            print(f"   Current CRS: {report['crs']}")
            print(f"   Recommended: Reproject to EPSG:4326")
        else:
            print(f"\n❓ Status: CRS is set to {report['crs']}")

        print("\n" + "=" * 60 + "\n")
