# in2parquet

CLI tool to convert datasets into GeoParquet with utilities to debug and view the generated datasets.

## Installation

```bash
# Install dependencies
uv sync

# Install the tool
uv pip install -e .
```

## Usage

### Convert API Data to GeoParquet

Convert data from API endpoints (like ArcGIS REST) to GeoParquet format:

```bash
# Convert from URL
in2parquet convert https://api.example.com/data

# Custom output location
in2parquet convert https://api.example.com/data --output data/parcels.parquet

# Adjust timeout for slow APIs
in2parquet convert https://api.example.com/data --timeout 600
```


### View GeoParquet Files

View GeoParquet files on an interactive map using DuckDB-powered on-demand loading:

```bash
# View a GeoParquet file with all columns (opens browser at http://localhost:8000)
in2parquet view data/parcels.parquet

# View with specific columns only
in2parquet view data/parcels.parquet --columns GENUSE LGLACRES YRBUILT

# Short form with custom port
in2parquet view data/parcels.parquet -c GENUSE LGLACRES -p 9000
```

**How it works:**
- Starts a local HTTP server with DuckDB backend
- Opens your browser automatically
- Data is loaded on-demand based on your map viewport
- Only loads visible features for optimal performance
- Geometries are simplified based on zoom level
- Press `Ctrl+C` to stop the server

**Features:**
- 🚀 Fast: Only queries what you can see
- 💾 Memory efficient: No loading entire dataset into RAM
- 🎯 Smart: Simplifies geometries at lower zoom levels
- 📊 Flexible: Choose which columns to display (default: all columns)
- 🔍 Optimized: Fewer columns = faster queries and less network transfer

### Diagnose GeoParquet Files

Check GeoParquet files for potential issues:

```bash
in2parquet doctor data/parcels.parquet
```

## Examples

```bash
# Full workflow: fetch data and view it
in2parquet convert https://services.arcgis.com/endpoint --output parcels.parquet
in2parquet view parcels.parquet

# View existing GeoParquet with all columns
in2parquet view data/buildings.parquet

# View with specific columns for better performance
in2parquet view data/buildings.parquet --columns GENUSE LGLACRES YRBUILT

# View on custom port (useful if 8000 is busy)
in2parquet view data/buildings.parquet -p 8080

# Combine options: specific columns and custom port
in2parquet view data/buildings.parquet -c NAME TYPE YEAR -p 9000
```

## Development

Run tests:
```bash
uv run pytest
```

Run specific test file:
```bash
uv run pytest tests/test_view.py -v
```

## Architecture

- **Convert**: Uses `httpx` and `geopandas` to fetch and convert API data
- **View**: Uses `duckdb` with spatial extension for efficient on-demand querying
- **Frontend**: Leaflet.js for interactive mapping
- **Storage**: PyArrow for GeoParquet read/write

## Requirements

- Python 3.12+
- Dependencies managed via `uv`
