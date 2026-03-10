import argparse
import sys
from in2parquet.clients.esri import EsriClient
from in2parquet.parquet_writer import ParquetWriter
from in2parquet.viewer import ParquetViewer
from in2parquet.doctor import ParquetDoctor


def parse_args(args):
    """Parse command line arguments for in2parquet tool."""

    # If no arguments, show help
    if not args:
        args = ["--help"]

    parser = argparse.ArgumentParser(
        description="Query API endpoints and convert to Parquet, or view existing GeoParquet files"
    )

    # Create subparsers for different commands
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Convert subcommand
    convert_parser = subparsers.add_parser(
        "convert", help="Convert API endpoint to GeoParquet"
    )
    convert_parser.add_argument("url", help="API endpoint URL to query")
    convert_parser.add_argument(
        "--output", "-o", default="output.parquet", help="Output parquet file path"
    )
    convert_parser.add_argument(
        "--type",
        "-t",
        dest="service_type",
        default="auto",
        choices=["auto", "esri", "stac"],
        help="Service type",
    )
    convert_parser.add_argument(
        "--where", "-w", default="1=1", help="SQL WHERE clause for filtering"
    )
    convert_parser.add_argument(
        "--timeout", type=int, default=300, help="Request timeout in seconds"
    )

    # View subcommand
    view_parser = subparsers.add_parser("view", help="View GeoParquet file on a map")
    view_parser.add_argument("file", help="Path to GeoParquet file")
    view_parser.add_argument("--port", "-p", type=int, default=8000, help="Server port (default: 8000)")
    view_parser.add_argument(
        "--columns", "-c",
        nargs="+",
        help="Columns to display (default: all columns). Example: --columns GENUSE LGLACRES YRBUILT"
    )

    # Doctor subcommand
    doctor_parser = subparsers.add_parser(
        "doctor", help="Diagnose GeoParquet file for issues"
    )
    doctor_parser.add_argument("file", help="Path to GeoParquet file")

    # Handle backward compatibility: if first arg isn't a subcommand, assume convert
    if args and args[0] not in ["view", "convert", "doctor", "-h", "--help"]:
        args = ["convert"] + args

    parsed = parser.parse_args(args)

    return parsed


def main():
    """Main CLI entry point."""
    args = parse_args(sys.argv[1:])

    if args.command == "view":
        print(f"Starting map viewer for: {args.file}")
        viewer = ParquetViewer()
        viewer.view(args.file, port=args.port, columns=args.columns)
        # view() blocks until user presses Ctrl+C

    elif args.command == "doctor":
        doctor = ParquetDoctor()
        report = doctor.diagnose(args.file)
        doctor.print_report(report)

    elif args.command == "convert" or args.url:
        print(f"Fetching data from: {args.url}")
        print(f"Service type: {args.service_type}")
        print(f"WHERE clause: {args.where}")
        print(f"Output file: {args.output}")

        # Fetch features with custom timeout
        client = EsriClient(args.url, timeout=args.timeout)
        features, crs = client.fetch_all(where=args.where)
        print(f"\nFetched {len(features)} features")

        # Write to GeoParquet
        writer = ParquetWriter()
        writer.write(features, args.output, crs=crs)
        print(f"\n✅ Saved to {args.output}")

    else:
        print("Error: Please provide a URL to convert or use 'view' subcommand")
        sys.exit(1)


if __name__ == "__main__":
    main()
