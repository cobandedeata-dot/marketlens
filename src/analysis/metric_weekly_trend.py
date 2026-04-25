"""
Module 2 — Weekly order trend by status group.

Aggregates order counts per (week, status_group) and computes
weekly cancellation rates. Partial weeks (first and last) are flagged.

Output table: analysis_weekly_trend
"""

from __future__ import annotations

import pandas as pd
from loguru import logger

from src.analysis._preprocess import load_enriched_df

_TABLE = "analysis_weekly_trend"
_STATUS_COLS = ["Cancelled", "Shipped", "Pending", "Other"]


def run(engine, config: dict) -> None:
    try:
        df = load_enriched_df(engine)

        # Drop rows where we cannot assign a week (NaT date)
        n_before = len(df)
        df = df.dropna(subset=["week"])
        dropped = n_before - len(df)
        if dropped:
            logger.warning(f"{_TABLE}: dropped {dropped:,} rows with NaT week")

        # Pivot: rows=week, columns=status_group, values=count
        weekly = (
            df.groupby(["week", "status_group"])
            .size()
            .unstack(fill_value=0)
        )

        # Ensure all four status columns exist
        for col in _STATUS_COLS:
            if col not in weekly.columns:
                weekly[col] = 0
        weekly = weekly[_STATUS_COLS]

        weekly["total"] = weekly[_STATUS_COLS].sum(axis=1)
        weekly["cancellation_rate_pct"] = (
            weekly["Cancelled"] / weekly["total"].replace(0, pd.NA) * 100
        ).round(2)

        # Mark partial weeks (first and last in the series)
        weeks_sorted = sorted(weekly.index)
        partial_set = {weeks_sorted[0], weeks_sorted[-1]}
        weekly["is_partial_week"] = weekly.index.isin(partial_set)

        weekly = weekly.reset_index()

        # Convert Timestamp to ISO string for SQLite storage
        weekly["week"] = weekly["week"].dt.strftime("%Y-%m-%d")

        # Sort chronologically
        weekly = weekly.sort_values("week").reset_index(drop=True)

        weekly.to_sql(_TABLE, con=engine, if_exists="replace", index=False)
        logger.info(f"{_TABLE}: wrote {len(weekly):,} rows "
                    f"({weekly['is_partial_week'].sum()} partial weeks flagged)")

    except Exception as e:
        logger.error(f"{_TABLE} failed: {e}")
