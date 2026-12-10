"""Command-line interface for Smart File Organizer."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from .core import find_duplicates, format_bytes, organize_directory, undo_last_organize


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="smart-file-organizer",
        description="Organize messy directories by file type or date, detect duplicates, and undo changes safely.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    org = subparsers.add_parser("organize", help="Sort files in a directory.")
    org.add_argument("directory", type=Path, help="Target directory to organize.")
    org.add_argument("--mode", choices=("type", "date"), default="type", help="Grouping strategy (default: type).")
    org.add_argument("--dry-run", action="store_true", help="Preview changes without moving any files.")
    org.add_argument("--recursive", action="store_true", help="Include files inside subdirectories.")

    undo = subparsers.add_parser("undo", help="Revert the last organize operation.")
    undo.add_argument("directory", type=Path, help="Directory where organize was previously executed.")

    dups = subparsers.add_parser("duplicates", help="Find exact duplicate files using SHA-256.")
    dups.add_argument("directory", type=Path, help="Directory to scan for duplicates.")
    dups.add_argument("--no-recursive", action="store_true", help="Only inspect top-level files.")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "organize":
            report = organize_directory(
                args.directory,
                mode=args.mode,
                dry_run=args.dry_run,
                recursive=args.recursive,
            )
            prefix = "[DRY RUN] " if report.dry_run else ""
            print(f"{prefix}Organized: {report.target_dir}")
            print(f"Mode: {report.mode} | Moved: {report.moved_count} | Skipped: {report.skipped_count} | Size: {format_bytes(report.total_bytes)}")
            if report.category_counts:
                print("\nBreakdown:")
                for category, count in report.category_counts.items():
                    print(f"  - {category}: {count} file(s)")
            if report.dry_run and report.moves:
                print("\nPlanned moves:")
                for move in report.moves:
                    print(f"  {Path(move.source).name} -> {move.category}/{Path(move.destination).name}")
            return 0

        if args.command == "undo":
            restored = undo_last_organize(args.directory)
            print(f"Restored {restored} file(s) in {args.directory.resolve()}.")
            return 0

        if args.command == "duplicates":
            dups = find_duplicates(args.directory, recursive=not args.no_recursive)
            if not dups:
                print("No duplicate files found.")
                return 0
            total_wasted = 0
            print(f"Found {len(dups)} duplicate group(s):\n")
            for digest, paths in dups.items():
                file_size = paths[0].stat().st_size
                total_wasted += file_size * (len(paths) - 1)
                print(f"SHA-256 {digest[:12]}... ({format_bytes(file_size)} each):")
                for p in paths:
                    print(f"  - {p}")
            print(f"\nPotential space reclaimable: {format_bytes(total_wasted)}")
            return 0

    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
