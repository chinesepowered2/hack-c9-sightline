"""Command-line interface for the Sightline data pipeline."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import cast

from sightline.ingest import run_ingest
from sightline.meta import Scope, resolve_data_dir
from sightline.validate import format_validation_table, run_validation

DEFAULT_DB_PATH = Path("var/sightline.duckdb")


def _configure_logging() -> None:
    logging.basicConfig(
        stream=sys.stderr,
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sightline",
        description="Sightline VALORANT tactical scouting data pipeline.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest_parser = subparsers.add_parser(
        "ingest",
        help="Stream GRID VALORANT feeds into local DuckDB derived tables.",
    )
    ingest_parser.add_argument(
        "--scope",
        choices=("seed", "all"),
        default="seed",
        help="Series selection scope: seed (Cloud9, Cloud9 GC, and opponents) or all.",
    )
    ingest_parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of selected series to consider.",
    )
    ingest_parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Number of worker processes for parallel feed replay.",
    )
    ingest_parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Path to the GRID starter data repository (overrides STL_DATA_DIR).",
    )
    ingest_parser.add_argument(
        "--series-id",
        action="append",
        default=None,
        help="Restrict ingest to specific series ID(s) (repeatable).",
    )
    ingest_parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Path to the local DuckDB file.",
    )

    validate_parser = subparsers.add_parser(
        "validate",
        help="Validate landing estimates against ability damage events in DuckDB.",
    )
    validate_group = validate_parser.add_mutually_exclusive_group()
    validate_group.add_argument(
        "--ability",
        type=str,
        default=None,
        help="Validate a single ability ID.",
    )
    validate_group.add_argument(
        "--all",
        action="store_true",
        help="Validate all trap-like and observed arc abilities.",
    )
    validate_parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Path to the local DuckDB file.",
    )

    subparsers.add_parser("build", help="Build derived tactical aggregates (not implemented yet).")
    subparsers.add_parser(
        "export",
        help="Export aggregate JSON files for web (not implemented yet).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the sightline CLI."""
    _configure_logging()
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command in ("build", "export"):
        print("not implemented yet", file=sys.stderr)
        return 2

    if args.command == "ingest":
        data_dir = resolve_data_dir(args.data_dir)
        scope = cast(Scope, args.scope)
        run_ingest(
            data_dir=data_dir,
            db_path=args.db,
            scope=scope,
            limit=args.limit,
            workers=args.workers,
            series_ids=args.series_id,
        )
        return 0

    if args.command == "validate":
        target_ability: str | None = None if args.all else args.ability
        stats = run_validation(db_path=args.db, ability=target_ability)
        print(format_validation_table(stats))
        return 0

    parser.print_help(sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
