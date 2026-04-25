"""
MarketLens ingest module.

Reads a raw sales CSV, cleans and validates it, then writes it to SQLite.
All configuration is read from the config dict passed by run.py.
"""

from pathlib import Path

import pandas as pd
from loguru import logger
from sqlalchemy import create_engine


def _read_csv(source_path: str, encoding: str) -> pd.DataFrame:
    logger.info(f"Reading CSV: {source_path}")
    df = pd.read_csv(source_path, dtype=str, encoding=encoding)
    logger.info(f"Loaded {len(df):,} rows, {len(df.columns)} columns")
    return df


def _clean(df: pd.DataFrame, date_format: str) -> pd.DataFrame:
    # 1. Strip whitespace from all string columns
    str_cols = df.select_dtypes(include="object").columns
    df[str_cols] = df[str_cols].apply(lambda col: col.str.strip())

    # 2. Rename "Unnamed: 22" → "extra_col" BEFORE column-name normalisation
    if "Unnamed: 22" in df.columns:
        df = df.rename(columns={"Unnamed: 22": "extra_col"})

    # 3. Normalise column names: lowercase, spaces/hyphens → underscores
    df.columns = (
        df.columns
        .str.lower()
        .str.replace(r"[\s\-]+", "_", regex=True)
    )

    # 4. Parse date column
    if "date" in df.columns:
        original_count = len(df)
        df["date"] = pd.to_datetime(
            df["date"], format=date_format, errors="coerce"
        )
        nat_count = df["date"].isna().sum()
        if nat_count > 0:
            logger.warning(
                f"Date parsing: {nat_count:,} / {original_count:,} rows "
                f"could not be parsed (kept as NaT)"
            )
    else:
        logger.warning("Column 'date' not found — skipping date parsing")

    # 5. Convert qty to numeric
    if "qty" in df.columns:
        df["qty"] = pd.to_numeric(df["qty"], errors="coerce")

    # 6. Convert amount to numeric (nulls are kept — not dropped here)
    if "amount" in df.columns:
        df["amount"] = pd.to_numeric(df["amount"], errors="coerce")

    return df


def _validate(df: pd.DataFrame) -> pd.DataFrame:
    total_rows = len(df)

    # Missing order_id: null or empty string after strip
    if "order_id" in df.columns:
        missing_order_id = df["order_id"].isna() | (df["order_id"] == "")
        drop_count = missing_order_id.sum()
        if drop_count > 0:
            logger.warning(
                f"Validation: dropping {drop_count:,} rows with missing order_id"
            )
        df = df[~missing_order_id].copy()
    else:
        logger.warning("Column 'order_id' not found — skipping order_id validation")
        drop_count = 0

    # Null amount: log and KEEP
    if "amount" in df.columns:
        null_amount_count = df["amount"].isna().sum()
        if null_amount_count > 0:
            logger.warning(
                f"Validation: {null_amount_count:,} rows have null 'amount' (kept)"
            )

    rows_passed = len(df)
    logger.info(
        f"Validation summary:\n"
        f"  Total rows read:               {total_rows:,}\n"
        f"  Rows dropped (missing order_id): {drop_count:,}\n"
        f"  Rows passed to DB:             {rows_passed:,}"
    )

    return df


def _write_to_db(df: pd.DataFrame, db_path: str, table_name: str) -> None:
    # Ensure the data directory exists
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(f"sqlite:///{db_path}")
    df.to_sql(table_name, con=engine, if_exists="replace", index=False)
    logger.info(f"Wrote {len(df):,} rows to table '{table_name}' in {db_path}")


def _log_post_write_summary(df: pd.DataFrame) -> None:
    logger.info(f"Post-write summary — rows written: {len(df):,}")

    if "date" in df.columns:
        valid_dates = df["date"].dropna()
        if not valid_dates.empty:
            logger.info(
                f"  Date range: {valid_dates.min().date()} → {valid_dates.max().date()}"
            )
        else:
            logger.info("  Date range: all values are NaT — skipping")
        null_date_count = df["date"].isna().sum()
        logger.info(f"  Null 'date' values: {null_date_count:,}")

    if "amount" in df.columns:
        null_amount_count = df["amount"].isna().sum()
        logger.info(f"  Null 'amount' values: {null_amount_count:,}")


def run_ingest(config: dict) -> None:
    """Entry point called by run.py."""
    ingestion_cfg = config["ingestion"]
    db_cfg = config["database"]

    source_path = ingestion_cfg.get("source_path")
    if not source_path:
        logger.error(
            "No source path configured. Pass --source <path> or set "
            "ingestion.source_path in config.yaml"
        )
        return

    df = _read_csv(source_path, encoding=ingestion_cfg["encoding"])
    df = _clean(df, date_format=ingestion_cfg["date_format"])
    df = _validate(df)
    _write_to_db(df, db_path=db_cfg["path"], table_name=db_cfg["raw_table"])
    _log_post_write_summary(df)
