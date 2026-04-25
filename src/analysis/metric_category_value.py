"""
Module 1 — Category Value metrics.

Aggregates per-category order volume, revenue, cancellation rate, AOV,
share metrics, and a revenue index.

Output table: analysis_category_value
"""

from __future__ import annotations

import pandas as pd
from loguru import logger

from src.analysis._preprocess import load_enriched_df

_TABLE = "analysis_category_value"


def run(engine, config: dict) -> None:
    try:
        df = load_enriched_df(engine)

        excluded = config.get("analysis", {}).get("excluded_categories", [])
        if excluded:
            before = len(df)
            df = df[~df["category"].isin(excluded)]
            logger.info(f"{_TABLE}: excluded {before - len(df):,} rows for categories {excluded}")

        total_orders = len(df)
        total_revenue = float(df["revenue"].sum())

        result = (
            df.groupby("category", sort=False)
            .agg(
                orders=("order_id", "count"),
                revenue=("revenue", "sum"),
                cancelled=("is_cancelled", "sum"),
                aov=("amount", "mean"),        # pandas mean() skips NaN
            )
            .reset_index()
        )

        result["order_share_pct"]       = result["orders"]  / total_orders  * 100
        result["revenue_share_pct"]     = result["revenue"] / total_revenue * 100
        result["cancellation_rate_pct"] = result["cancelled"] / result["orders"] * 100
        result["revenue_index"]         = (
            result["revenue_share_pct"] / result["order_share_pct"]
        )

        # Round floats
        float_cols = ["revenue", "aov", "order_share_pct", "revenue_share_pct",
                      "cancellation_rate_pct", "revenue_index"]
        result[float_cols] = result[float_cols].round(4)

        result = result.sort_values("revenue", ascending=False).reset_index(drop=True)

        result.to_sql(_TABLE, con=engine, if_exists="replace", index=False)
        logger.info(f"{_TABLE}: wrote {len(result):,} rows")

    except Exception as e:
        logger.error(f"{_TABLE} failed: {e}")
