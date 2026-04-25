"""
MarketLens pipeline entry point.

Usage:
    # Full pipeline
    python run.py --source data/Amazon_Sale_Report.csv

    # Individual stages
    python run.py --source data/Amazon_Sale_Report.csv --ingest
    python run.py --analyze
    python run.py --report
"""

import argparse
import sys

import yaml
from loguru import logger
from sqlalchemy import create_engine

from src.ingest.ingest import run_ingest
from src.analysis import run_all as run_analysis
from src.report.builder import build_report


def load_config(config_path: str = "config/config.yaml") -> dict:
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="MarketLens: e-commerce analytics pipeline"
    )
    parser.add_argument(
        "--source",
        type=str,
        default=None,
        help="Path to the source CSV file (required when --ingest runs)",
    )
    parser.add_argument("--ingest",  action="store_true", help="Run ingest stage only")
    parser.add_argument("--analyze", action="store_true", help="Run all analysis modules only")
    parser.add_argument("--report",  action="store_true", help="Run report generation only")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_config()

    # Determine which stages to run
    run_all_stages = not any([args.ingest, args.analyze, args.report])
    do_ingest  = run_all_stages or args.ingest
    do_analyze = run_all_stages or args.analyze
    do_report  = run_all_stages or args.report

    # --source is required whenever ingest will run
    if do_ingest and not args.source:
        logger.error("--source PATH is required when running the ingest stage.")
        sys.exit(1)

    # Apply --source override in-memory (does not touch config.yaml)
    if args.source:
        config["ingestion"]["source_path"] = args.source

    logger.info("MarketLens pipeline started")

    # ── Ingest ───────────────────────────────────────────────────────────────
    if do_ingest:
        try:
            run_ingest(config)
        except Exception as e:
            logger.error(f"Ingest stage failed: {e}")
            sys.exit(1)

    # ── Analyze ──────────────────────────────────────────────────────────────
    if do_analyze:
        try:
            engine = create_engine(f"sqlite:///{config['database']['path']}")
            run_analysis(engine, config)
            engine.dispose()
        except Exception as e:
            logger.error(f"Analysis stage failed: {e}")
            sys.exit(1)

    # ── Report ───────────────────────────────────────────────────────────────
    if do_report:
        try:
            engine = create_engine(f"sqlite:///{config['database']['path']}")
            build_report(engine, config)
            engine.dispose()
        except Exception as e:
            logger.error(f"Report stage failed: {e}")
            sys.exit(1)

    logger.info("Done.")


if __name__ == "__main__":
    main()
