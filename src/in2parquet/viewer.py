from pathlib import Path
import json
from http.server import HTTPServer, SimpleHTTPRequestHandler
import webbrowser
import threading
import socket
from urllib.parse import urlparse, parse_qs
import duckdb


class ParquetViewer:
    """Create interactive maps from GeoParquet files."""

    def view(self, parquet_path, port=8000, columns=None):
        """
        Start an interactive map viewer for a GeoParquet file using DuckDB backend.

        Args:
            parquet_path: Path to the GeoParquet file
            port: Port for the local server (default: 8000)
            columns: List of column names to display (default: all columns)

        Returns:
            None (starts server and blocks until Ctrl+C)
        """
        parquet_file = Path(parquet_path).resolve()

        # Default to all columns if not specified
        if columns is None:
            columns = []  # Will be populated from schema

        # Get bounds for initial view using DuckDB (fast!)
        print("Reading parquet metadata...")
        conn = duckdb.connect()
        conn.install_extension("spatial")
        conn.load_extension("spatial")

        # If no columns specified, get all non-geometry columns from schema
        if not columns:
            schema_result = conn.execute(f"""
                DESCRIBE SELECT * FROM read_parquet('{parquet_file}')
            """).fetchall()
            # Get all column names except 'geometry'
            columns = [row[0] for row in schema_result if row[0].lower() != 'geometry']
            print(f"Auto-detected columns: {', '.join(columns)}")
        else:
            print(f"Using specified columns: {', '.join(columns)}")

        # Query bounds from parquet
        # GeoParquet already has GEOMETRY type, no need for ST_GeomFromWKB
        result = conn.execute(f"""
            SELECT
                MIN(ST_XMin(geometry)) as minx,
                MIN(ST_YMin(geometry)) as miny,
                MAX(ST_XMax(geometry)) as maxx,
                MAX(ST_YMax(geometry)) as maxy,
                COUNT(*) as total_features
            FROM read_parquet('{parquet_file}')
        """).fetchone()

        minx, miny, maxx, maxy, total_features = result
        center_lon = (minx + maxx) / 2
        center_lat = (miny + maxy) / 2

        # Calculate zoom level based on bounds
        lat_diff = abs(maxy - miny)
        lon_diff = abs(maxx - minx)
        max_diff = max(lat_diff, lon_diff)

        # Rough zoom calculation
        if max_diff > 100:
            zoom = 3
        elif max_diff > 10:
            zoom = 6
        elif max_diff > 1:
            zoom = 9
        elif max_diff > 0.1:
            zoom = 11
        else:
            zoom = 13

        bounds = [minx, miny, maxx, maxy]
        print(f"Found {total_features:,} features")

        conn.close()

        # Start server with DuckDB backend
        self._serve_map_duckdb(parquet_file, center_lon, center_lat, zoom, bounds, total_features, columns, port)

    def _serve_map_duckdb(self, parquet_file, center_lon, center_lat, zoom, bounds, total_features, columns, port):
        """Start a local HTTP server with DuckDB backend for on-demand spatial queries."""

        # Create persistent DuckDB connection (reused across requests)
        persistent_conn = duckdb.connect()
        persistent_conn.install_extension("spatial")
        persistent_conn.load_extension("spatial")

        # Prepare the parquet table for faster queries
        persistent_conn.execute(f"CREATE VIEW geo_data AS SELECT * FROM read_parquet('{parquet_file}')")

        # Store columns for use in query
        selected_columns = columns

        class DuckDBMapHandler(SimpleHTTPRequestHandler):
            def do_GET(self):
                parsed = urlparse(self.path)

                if parsed.path == '/data.geojson':
                    # Parse bbox and zoom from query string
                    query_params = parse_qs(parsed.query)

                    # Get bbox parameters (west, south, east, north)
                    if 'bbox' in query_params:
                        bbox_str = query_params['bbox'][0]
                        west, south, east, north = map(float, bbox_str.split(','))
                    else:
                        # No bbox specified, return all data (initial load)
                        west, south, east, north = bounds

                    # Get zoom level for simplification
                    zoom_level = int(query_params.get('zoom', [10])[0])

                    # Calculate simplification tolerance based on zoom
                    # Higher zoom = less simplification
                    if zoom_level >= 15:
                        tolerance = 0.00001  # Very detailed
                    elif zoom_level >= 12:
                        tolerance = 0.0001
                    elif zoom_level >= 9:
                        tolerance = 0.001
                    elif zoom_level >= 6:
                        tolerance = 0.01
                    else:
                        tolerance = 0.05  # Highly simplified

                    # Query parquet with DuckDB
                    try:
                        # Build column selection clause (exclude geometry column)
                        if selected_columns:
                            # Quote column names to handle special characters and reserved words
                            quoted_columns = [f'"{col}"' for col in selected_columns]
                            column_select = ', '.join(quoted_columns)
                        else:
                            # Select all columns except geometry
                            column_select = '* EXCLUDE (geometry)'

                        # Optimized spatial query with:
                        # 1. Spatial filtering (ST_Intersects)
                        # 2. Geometry simplification based on zoom
                        # 3. Feature limiting (max 10k features)
                        # 4. Only select specific columns for performance
                        result = persistent_conn.execute(f"""
                            SELECT
                                ST_AsGeoJSON(ST_Simplify(geometry, {tolerance})) as geojson_geom,
                                {column_select}
                            FROM geo_data
                            WHERE ST_Intersects(
                                geometry,
                                ST_MakeEnvelope({west}, {south}, {east}, {north})
                            )
                            LIMIT 10000
                        """).fetchall()

                        # Convert to GeoJSON (optimized)
                        features = []
                        if result:
                            columns = [desc[0] for desc in persistent_conn.description]
                            geojson_idx = columns.index('geojson_geom')

                            for row in result:
                                geom = json.loads(row[geojson_idx])
                                properties = {
                                    columns[i]: row[i]
                                    for i in range(1, len(row))
                                    if columns[i] != 'geojson_geom'
                                }
                                features.append({
                                    'type': 'Feature',
                                    'geometry': geom,
                                    'properties': properties
                                })

                        geojson = {
                            'type': 'FeatureCollection',
                            'features': features
                        }

                        # Send response
                        self.send_response(200)
                        self.send_header('Content-type', 'application/json')
                        self.send_header('Access-Control-Allow-Origin', '*')
                        self.end_headers()
                        self.wfile.write(json.dumps(geojson).encode())

                    except Exception as e:
                        # Log error to console for debugging
                        print(f"\n❌ Error processing request: {e}")
                        import traceback
                        traceback.print_exc()

                        self.send_response(500)
                        self.send_header('Content-type', 'application/json')
                        self.end_headers()
                        error = {'error': str(e), 'type': type(e).__name__}
                        self.wfile.write(json.dumps(error).encode())

                elif parsed.path == '/' or parsed.path == '/index.html':
                    # Serve the map HTML
                    self.send_response(200)
                    self.send_header('Content-type', 'text/html')
                    self.end_headers()
                    html = self._generate_duckdb_html(center_lon, center_lat, zoom, bounds, total_features)
                    self.wfile.write(html.encode())
                else:
                    self.send_error(404)

            def _generate_duckdb_html(self, center_lon, center_lat, zoom, bounds, total_features):
                return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset='utf-8'>
    <title>GeoParquet Viewer (DuckDB)</title>
    <meta name='viewport' content='width=device-width, initial-scale=1'>
    <link rel='stylesheet' href='https://unpkg.com/leaflet@1.9.4/dist/leaflet.css' />
    <script src='https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'></script>
    <style>
        body {{ margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }}
        #map {{ width: 100vw; height: 100vh; }}
        #info {{
            position: absolute; top: 10px; right: 10px; background: white;
            padding: 12px 16px; border-radius: 4px; box-shadow: 0 2px 4px rgba(0,0,0,0.3);
            z-index: 1000; max-width: 300px;
        }}
        #info h3 {{ margin: 0 0 8px 0; font-size: 14px; }}
        #info p {{ margin: 4px 0; font-size: 12px; color: #666; }}
        .loading {{ color: #3498db; }}
    </style>
</head>
<body>
    <div id='map'></div>
    <div id='info'>
        <h3>GeoParquet Viewer</h3>
        <p>Total features: {total_features:,}</p>
        <p id='visible-count' class='loading'>Loading visible features...</p>
        <p style='font-size: 11px; color: #999;'>Powered by DuckDB</p>
    </div>

    <script>
        const map = L.map('map').setView([{center_lat}, {center_lon}], {zoom});
        L.tileLayer('https://{{s}}.basemaps.cartocdn.com/light_all/{{z}}/{{x}}/{{y}}{{r}}.png', {{
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
            maxZoom: 19
        }}).addTo(map);

        let dataLayer = null;
        let loadTimeout = null;

        function loadVisibleData() {{
            const bounds = map.getBounds();
            const zoom = map.getZoom();
            const bbox = `${{bounds.getWest()}},${{bounds.getSouth()}},${{bounds.getEast()}},${{bounds.getNorth()}}`;

            document.getElementById('visible-count').className = 'loading';
            document.getElementById('visible-count').textContent = 'Loading...';

            const startTime = performance.now();

            fetch(`/data.geojson?bbox=${{bbox}}&zoom=${{zoom}}`)
                .then(response => response.json())
                .then(data => {{
                    const loadTime = (performance.now() - startTime).toFixed(0);

                    // Remove old layer
                    if (dataLayer) {{
                        map.removeLayer(dataLayer);
                    }}

                    // Add new layer
                    dataLayer = L.geoJSON(data, {{
                        style: {{ color: '#3388ff', weight: 2, opacity: 0.8, fillOpacity: 0.4 }},
                        onEachFeature: (feature, layer) => {{
                            if (feature.properties) {{
                                // Generate popup content from all properties
                                const props = Object.entries(feature.properties)
                                    .map(([key, value]) => `<strong>${{key}}:</strong> ${{value ?? 'N/A'}}`)
                                    .join('<br>');
                                const popup = `<div style="min-width: 150px;">${{props}}</div>`;
                                layer.bindPopup(popup);
                            }}
                        }}
                    }}).addTo(map);

                    const count = data.features?.length || 0;
                    document.getElementById('visible-count').className = '';
                    document.getElementById('visible-count').textContent =
                        `Visible: ${{count.toLocaleString()}} features (${{loadTime}}ms)`;
                }})
                .catch(error => {{
                    document.getElementById('visible-count').textContent = `Error: ${{error.message}}`;
                    document.getElementById('visible-count').style.color = 'red';
                }});
        }}

        // Load data when map moves or zooms (debounced)
        function onMapMove() {{
            clearTimeout(loadTimeout);
            loadTimeout = setTimeout(loadVisibleData, 300);
        }}

        map.on('moveend', onMapMove);
        map.on('zoomend', onMapMove);

        // Initial load
        loadVisibleData();
    </script>
</body>
</html>"""

            def log_message(self, format, *args):
                # Suppress log messages
                pass

        # Find available port
        actual_port = port
        while actual_port < port + 100:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.bind(('', actual_port))
                break
            except OSError:
                actual_port += 1

        # Start server
        server = HTTPServer(('localhost', actual_port), DuckDBMapHandler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()

        url = f'http://localhost:{actual_port}'
        print(f"\n✓ DuckDB-powered server running at {url}")
        print("✓ Opening browser...")
        print("✓ Data loaded on-demand as you pan/zoom")
        print("\nPress Ctrl+C to stop the server\n")

        webbrowser.open(url)

        try:
            server_thread.join()
        except KeyboardInterrupt:
            print("\n\nShutting down server...")
            server.shutdown()
            persistent_conn.close()
