"""
Chart 1 — Category Value Concentration.

Grouped horizontal bar: Order Share % (muted) and Revenue Share % (saturated)
per category, sorted by revenue desc, with Revenue Index annotations.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from src.report.style import base_layout, fmt_inr, fmt_pct, fmt_int, load_style, get_color


def build(df: pd.DataFrame, config: dict) -> tuple[go.Figure, str, list[str]]:
    style = load_style(config)
    color_rev  = get_color(style, "color_revenue",  "#1f4e79")
    color_ord  = get_color(style, "color_orders",   "#9cb3c9")
    color_canc = get_color(style, "color_cancelled", "#c0392b")

    # Defensive: drop Dupatta if somehow present
    df = df[df["category"].str.lower() != "dupatta"].copy()

    # Sort revenue desc; reverse for horizontal bar (bottom = first)
    df = df.sort_values("revenue", ascending=True)

    cats = df["category"].tolist()

    # Tooltip text per category
    customdata = list(zip(
        df["orders"].tolist(),
        df["revenue"].tolist(),
        df["aov"].tolist(),
        df["cancellation_rate_pct"].tolist(),
        df["revenue_index"].tolist(),
    ))

    hovertemplate = (
        "<b>%{y}</b><br>"
        "Orders: %{customdata[0]:,}<br>"
        "Revenue: %{customdata[1]:,.0f}<br>"
        "AOV: %{customdata[2]:,.0f}<br>"
        "Cancellation: %{customdata[3]:.1f}%<br>"
        "Revenue Index: %{customdata[4]:.2f}×"
        "<extra></extra>"
    )

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name="Order Share %",
        y=cats,
        x=df["order_share_pct"].tolist(),
        orientation="h",
        marker_color=color_ord,
        customdata=customdata,
        hovertemplate=hovertemplate,
    ))

    fig.add_trace(go.Bar(
        name="Revenue Share %",
        y=cats,
        x=df["revenue_share_pct"].tolist(),
        orientation="h",
        marker_color=color_rev,
        customdata=customdata,
        hovertemplate=hovertemplate,
    ))

    # Revenue Index annotations at end of the Revenue Share bar
    for _, row in df.iterrows():
        fig.add_annotation(
            x=row["revenue_share_pct"] + 0.8,
            y=row["category"],
            text=f"{row['revenue_index']:.2f}×",
            showarrow=False,
            font=dict(size=11, color=color_rev if row["revenue_index"] >= 1 else color_canc),
            xanchor="left",
        )

    layout = base_layout(style)
    layout.update(
        title=dict(text="Category Value Concentration", font_size=16),
        barmode="group",
        xaxis=dict(title="Share %", gridcolor="#e2e8f0"),
        yaxis=dict(title="", gridcolor="#e2e8f0"),
    )
    fig.update_layout(**layout)

    # ── Headline insight ──────────────────────────────────────────────────────
    top = df.loc[df["revenue_index"].idxmax()]
    share_gap = abs(float(top["revenue_share_pct"]) - float(top["order_share_pct"]))
    headline = (
        f"<b>{top['category']}</b> drives {fmt_pct(top['revenue_share_pct'])} of revenue "
        f"from {fmt_pct(top['order_share_pct'])} of orders "
        f"(revenue index {top['revenue_index']:.2f}×, +{share_gap:.1f}pp share premium)."
    )

    bullets = [
        f"Set and kurta together account for "
        f"{fmt_pct(df[df['category'].isin(['Set','kurta'])]['revenue_share_pct'].sum())} "
        f"of revenue on "
        f"{fmt_pct(df[df['category'].isin(['Set','kurta'])]['order_share_pct'].sum())} "
        f"of orders.",
        f"Categories with Revenue Index > 1 (above-average revenue per order): "
        + ", ".join(df[df["revenue_index"] > 1]["category"].tolist()) + ".",
        f"Highest cancellation rate: "
        + df.loc[df["cancellation_rate_pct"].idxmax(), "category"]
        + f" ({fmt_pct(df['cancellation_rate_pct'].max())}).",
    ]

    return fig, headline, bullets
