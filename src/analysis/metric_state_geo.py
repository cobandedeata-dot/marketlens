"""
Module 3 — State-level geographic revenue metrics.

Filters to non-cancelled, non-null-amount orders, then aggregates
per normalised ship_state: order count, total revenue, AOV, revenue share.

Output table: analysis_state_geo
"""

from __future__ import annotations

import pandas as pd
from loguru import logger

from src.analysis._preprocess import load_enriched_df

_TABLE = "analysis_state_geo"


def run(engine, config: dict) -> None:
    try:
        df = load_enriched_df(engine)

        # Apply filter: non-cancelled orders with a known Amount
        df = df[~df["is_cancelled"] & df["amount"].notna()].copy()
        logger.info(f"{_TABLE}: {len(df):,} rows after non-cancelled + non-null-amount filter")

        geo_cfg = config.get("analysis", {}).get("state_geo", {})
        min_orders = int(geo_cfg.get("min_orders_per_state", 100))
        top_n = int(geo_cfg.get("top_n_states", 20))

        result = (
            df.groupby("ship_state_norm", sort=False)
            .agg(
                order_count=("order_id", "count"),
                total_revenue=("amount", "sum"),
                aov=("amount", "mean"),
            )
            .reset_index()
        )

        total_rev = float(result["total_revenue"].sum())
        result["revenue_share_pct"] = (result["total_revenue"] / total_rev * 100).round(4)

        # Threshold filter
        result = result[result["order_count"] >= min_orders]

        # Top N by order count
        result = (
            result.nlargest(top_n, "order_count")
            .reset_index(drop=True)
        )

        result["aov"] = result["aov"].round(2)
        result["total_revenue"] = result["total_revenue"].round(2)

        result.to_sql(_TABLE, con=engine, if_exists="replace", index=False)
        logger.info(f"{_TABLE}: wrote {len(result):,} rows "
                    f"(min_orders={min_orders}, top_n={top_n})")

    except Exception as e:
        logger.error(f"{_TABLE} failed: {e}")
