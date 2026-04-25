"""
Shared preprocessing for all MarketLens analysis modules.

Loads raw_orders from SQLite and returns an enriched DataFrame with
derived columns used by every metric module.
"""

from __future__ import annotations

import pandas as pd
from loguru import logger


def load_enriched_df(engine) -> pd.DataFrame:
    """
    Load raw_orders and attach derived columns. Never modifies the source table.

    Added columns
    -------------
    is_cancelled         bool    – status == 'Cancelled'
    revenue              float   – amount when not cancelled and not null, else 0
    status_group         str     – 'Cancelled' | 'Shipped' | 'Pending' | 'Other'
    week                 object  – Monday of the ISO week (Timestamp, NaT if date null)
    ship_state_norm      str     – ship_state uppercased and stripped
    is_low_volume_cat    bool    – True for categories in the Dupatta family (3 rows)
    """
    logger.info("Preprocessing: loading raw_orders...")
    df = pd.read_sql_table("raw_orders", con=engine)
    logger.info(f"Preprocessing: {len(df):,} rows loaded")

    # ── Date ─────────────────────────────────────────────────────────────────
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    n_nat = int(df["date"].isna().sum())
    if n_nat:
        logger.warning(f"Preprocessing: {n_nat:,} rows have unparseable dates (kept, week=NaT)")

    # ── is_cancelled ─────────────────────────────────────────────────────────
    df["is_cancelled"] = df["status"] == "Cancelled"
    logger.info(f"Preprocessing: cancelled orders = {int(df['is_cancelled'].sum()):,}")

    # ── revenue ──────────────────────────────────────────────────────────────
    # Amount only counts when the order was NOT cancelled and Amount is not null
    eligible = ~df["is_cancelled"] & df["amount"].notna()
    df["revenue"] = df["amount"].where(eligible, other=0.0)

    # ── status_group ─────────────────────────────────────────────────────────
    def _group(s: str) -> str:
        if s == "Cancelled":
            return "Cancelled"
        if "Shipped" in s:
            return "Shipped"
        if "Pending" in s:
            return "Pending"
        return "Other"

    df["status_group"] = df["status"].apply(_group)

    # ── week (ISO Monday-start) ───────────────────────────────────────────────
    # W-SUN anchor: period ends Sunday → starts Monday = ISO week
    df["week"] = df["date"].dt.to_period("W-SUN").dt.start_time

    # ── ship_state_norm ───────────────────────────────────────────────────────
    df["ship_state_norm"] = df["ship_state"].str.upper().str.strip()

    # ── is_low_volume_category ────────────────────────────────────────────────
    df["is_low_volume_cat"] = df["category"] == "Dupatta"
    logger.info(f"Preprocessing: low-volume category rows = {int(df['is_low_volume_cat'].sum()):,}")

    logger.info("Preprocessing: complete")
    return df
