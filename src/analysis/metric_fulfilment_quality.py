"""
Module 4 — Fulfilment quality metrics.

Writes TWO scopes to a single table distinguished by a `scope` column:
  - 'overall'     : aggregated by Fulfilment only
  - 'by_category' : aggregated by Category × Fulfilment, top-N categories

The `delta_pp` column captures Merchant cancel_rate − Amazon cancel_rate
per category, showing how much worse (positive) or better (negative) Merchant
fulfilment is relative to Amazon for that category.

Output table: analysis_fulfilment_quality
Schema: scope, category, fulfilment, orders, cancelled,
        cancel_rate_pct, order_share_pct, delta_pp
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from loguru import logger

from src.analysis._preprocess import load_enriched_df

_TABLE = "analysis_fulfilment_quality"
_COLS  = ["scope", "category", "fulfilment", "orders", "cancelled",
          "cancel_rate_pct", "order_share_pct", "delta_pp"]


def _compute_overall(df: pd.DataFrame) -> pd.DataFrame:
    agg = (
        df.groupby("fulfilment", sort=True)
        .agg(orders=("order_id", "count"), cancelled=("is_cancelled", "sum"))
        .reset_index()
    )
    total = int(agg["orders"].sum())
    agg["cancel_rate_pct"] = (agg["cancelled"] / agg["orders"] * 100).round(2)
    agg["order_share_pct"] = (agg["orders"] / total * 100).round(2)
    agg["scope"]    = "overall"
    agg["category"] = None
    agg["delta_pp"] = None
    return agg[_COLS]


def _compute_by_category(df: pd.DataFrame, config: dict) -> pd.DataFrame:
    ful_cfg  = config.get("analysis", {}).get("fulfilment_quality", {})
    min_ord  = int(ful_cfg.get("min_orders_per_category", 500))
    top_n    = int(ful_cfg.get("top_n_categories", 6))

    # Category totals (across both fulfilment channels)
    cat_totals = df.groupby("category")["order_id"].count()
    valid_cats = cat_totals[cat_totals >= min_ord].index
    top_cats   = cat_totals[valid_cats].nlargest(top_n).index
    logger.info(f"{_TABLE}: by_category scope using {len(top_cats)} categories: {list(top_cats)}")

    sub = df[df["category"].isin(top_cats)]

    agg = (
        sub.groupby(["category", "fulfilment"], sort=True)
        .agg(orders=("order_id", "count"), cancelled=("is_cancelled", "sum"))
        .reset_index()
    )
    total = int(agg["orders"].sum())
    agg["cancel_rate_pct"] = (agg["cancelled"] / agg["orders"] * 100).round(2)
    agg["order_share_pct"] = (agg["orders"] / total * 100).round(2)

    # delta_pp = Merchant_rate − Amazon_rate per category
    pivot = agg.pivot_table(
        index="category", columns="fulfilment",
        values="cancel_rate_pct", fill_value=0.0,
    )
    if "Amazon" not in pivot.columns:
        pivot["Amazon"] = 0.0
    if "Merchant" not in pivot.columns:
        pivot["Merchant"] = 0.0
    pivot["delta_pp"] = (pivot["Merchant"] - pivot["Amazon"]).round(2)

    agg = agg.merge(
        pivot[["delta_pp"]].reset_index(), on="category", how="left"
    )
    agg["scope"] = "by_category"
    return agg[_COLS]


def run(engine, config: dict) -> None:
    try:
        df = load_enriched_df(engine)

        overall     = _compute_overall(df)
        by_category = _compute_by_category(df, config)

        combined = pd.concat([overall, by_category], ignore_index=True)

        combined.to_sql(_TABLE, con=engine, if_exists="replace", index=False)
        logger.info(f"{_TABLE}: wrote {len(combined):,} rows "
                    f"({len(overall)} overall + {len(by_category)} by_category)")

    except Exception as e:
        logger.error(f"{_TABLE} failed: {e}")
