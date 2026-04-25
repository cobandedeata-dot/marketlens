"""
Standalone data validation script for the Amount column.

Compares CSV-level Amount statistics against the ingested raw_orders table
in SQLite to verify that Phase 1 cleaning behaved as expected.

Run from the project root:
    python scripts/validate_amount.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# ── make project root importable ─────────────────────────────────────────────
_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import duckdb
import yaml
from loguru import logger


# ── config ────────────────────────────────────────────────────────────────────

def _load_config() -> dict:
    config_path = _PROJECT_ROOT / "config" / "config.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


# ── CSV stats via DuckDB ──────────────────────────────────────────────────────

def _query_csv(csv_path: str) -> dict:
    con = duckdb.connect()
    row = con.execute(f"""
        SELECT
            COUNT(*)                                      AS total_rows,
            COUNT(*) FILTER (WHERE "Amount" IS NULL)      AS null_count,
            COUNT(*) FILTER (WHERE TRY_CAST("Amount" AS DOUBLE) < 0)
                                                          AS negative_count,
            COUNT(*) FILTER (WHERE TRY_CAST("Amount" AS DOUBLE) = 0)
                                                          AS zero_count,
            SUM(TRY_CAST("Amount" AS DOUBLE))             AS raw_total,
            SUM(TRY_CAST("Amount" AS DOUBLE))
                FILTER (WHERE TRY_CAST("Amount" AS DOUBLE) > 0)
                                                          AS positive_only_total
        FROM read_csv_auto('{csv_path}', all_varchar=true)
    """).fetchone()
    con.close()
    return {
        "total_rows":          int(row[0]),
        "null_count":          int(row[1]),
        "negative_count":      int(row[2]),
        "zero_count":          int(row[3]),
        "raw_total":           float(row[4]) if row[4] is not None else 0.0,
        "positive_only_total": float(row[5]) if row[5] is not None else 0.0,
    }


# ── DB stats via DuckDB ATTACH ────────────────────────────────────────────────

def _query_db(db_path: str, raw_table: str) -> dict:
    con = duckdb.connect()
    con.execute(f"ATTACH '{db_path}' AS sqlite_db (TYPE sqlite, READ_ONLY true)")
    row = con.execute(f"""
        SELECT
            COUNT(*)         AS row_count,
            SUM(amount)      AS total
        FROM sqlite_db.{raw_table}
    """).fetchone()
    con.close()
    return {
        "row_count": int(row[0]),
        "total":     float(row[1]) if row[1] is not None else 0.0,
    }


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    config   = _load_config()
    db_path  = config["database"]["path"]
    raw_table = config["database"]["raw_table"]
    csv_path = config["ingestion"]["source_path"]

    # ── CSV audit ────────────────────────────────────────────────────────────
    csv = _query_csv(str(_PROJECT_ROOT / csv_path))
    logger.info(
        f"total_rows={csv['total_rows']:,}  "
        f"nulls={csv['null_count']:,}  "
        f"negatives={csv['negative_count']:,}  "
        f"zeros={csv['zero_count']:,}"
    )
    logger.info(
        f"raw_total={csv['raw_total']:,.2f}  "
        f"positive_only_total={csv['positive_only_total']:,.2f}"
    )

    # ── DB audit ─────────────────────────────────────────────────────────────
    db = _query_db(str(_PROJECT_ROOT / db_path), raw_table)
    logger.info(
        f"db_row_count={db['row_count']:,}  "
        f"db_total={db['total']:,.2f}"
    )

    # ── verdict ──────────────────────────────────────────────────────────────
    tol = 0.01
    matches_positive = abs(db["total"] - csv["positive_only_total"]) <= tol
    matches_raw      = abs(db["total"] - csv["raw_total"])           <= tol

    if matches_positive:
        logger.info(
            "PASS — DB total matches cleaned CSV total (positive-only). "
            "Validation worked correctly."
        )
        sys.exit(0)
    elif matches_raw:
        logger.warning(
            "WARN — DB total matches the raw (uncleaned) CSV total. "
            "Negative/zero amounts were NOT filtered during ingestion."
        )
        sys.exit(1)
    else:
        logger.info(
            f"INFO — Custom filtering detected. "
            f"db_total={db['total']:,.2f}  "
            f"raw_total={csv['raw_total']:,.2f}  "
            f"positive_only_total={csv['positive_only_total']:,.2f}"
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
