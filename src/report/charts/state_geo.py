"""
Chart 4 — Geographic Opportunity Map.

Bubble scatter:
  - X-axis: order_count (log scale)
  - Y-axis: aov (linear, tight range)
  - Bubble size: total_revenue (normalised)
  - Labels: top 10 states by total_revenue
  - Quadrant guides at median x and median y
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from src.report.style import base_layout, fmt_inr, fmt_int, fmt_pct, load_style, get_color


def build(df: pd.DataFrame, config: dict) -> tuple[go.Figure, str, list[str]]:
    style = load_style(config)
    c_rev = get_color(style, "color_revenue", "#1f4e79")

    df = df.copy().reset_index(drop=True)

    # Normalise bubble sizes to [10, 55]
    r_min, r_max = df["total_revenue"].min(), df["total_revenue"].max()
    df["bubble_size"] = 10 + (df["total_revenue"] - r_min) / (r_max - r_min + 1e-9) * 45

    # Top 10 by total_revenue get visible labels
    top10_idx = df.nlargest(10, "total_revenue").index
    df["label"] = df.apply(
        lambda r: r["ship_state_norm"].title() if r.name in top10_idx else "", axis=1
    )

    # Quadrant medians
    median_orders = float(df["order_count"].median())
    median_aov    = float(df["aov"].median())

    # Y-axis tight range
    aov_min = float(df["aov"].min())
    aov_max = float(df["aov"].max())
    pad = (aov_max - aov_min) * 0.08
    y_lo = max(0, aov_min - pad)
    y_hi = aov_max + pad

    customdata = list(zip(
        df["ship_state_norm"].tolist(),
        df["order_count"].tolist(),
        df["total_revenue"].tolist(),
        df["aov"].tolist(),
        df["revenue_share_pct"].tolist(),
    ))

    fig = go.Figure(go.Scatter(
        x=df["order_count"].tolist(),
        y=df["aov"].tolist(),
        mode="markers+text",
        text=df["label"].tolist(),
        textposition="top center",
        textfont=dict(size=10),
        marker=dict(
            size=df["bubble_size"].tolist(),
            color=df["total_revenue"].tolist(),
            colorscale=[[0, "#c6d9ed"], [1, c_rev]],
            showscale=True,
            colorbar=dict(title="Revenue", tickformat=","),
            line=dict(width=0.5, color="white"),
        ),
        customdata=customdata,
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "Orders: %{customdata[1]:,}<br>"
            "Revenue: %{customdata[2]:,.0f}<br>"
            "AOV: ₹%{customdata[3]:,.0f}<br>"
            "Rev share: %{customdata[4]:.2f}%"
            "<extra></extra>"
        ),
    ))

    # Quadrant guide lines
    for val, axis, label in [
        (median_orders, "x", f"Median orders ({fmt_int(median_orders)})"),
        (median_aov, "y", f"Median AOV (₹{median_aov:,.0f})"),
    ]:
        fig.add_shape(
            type="line",
            **({
                "x0": val, "x1": val, "y0": y_lo, "y1": y_hi,
                "xref": "x", "yref": "y",
            } if axis == "x" else {
                "x0": 0, "x1": 1, "y0": val, "y1": val,
                "xref": "paper", "yref": "y",
            }),
            line=dict(color="#cbd5e0", width=1, dash="dot"),
        )
        fig.add_annotation(
            text=label,
            font=dict(size=9, color="#a0aec0"),
            showarrow=False,
            **({"x": val, "y": y_hi, "xanchor": "left", "yanchor": "top"}
               if axis == "x"
               else {"x": 1, "y": val, "xref": "paper", "xanchor": "right", "yanchor": "bottom"}),
        )

    layout = base_layout(style)
    layout.update(
        title=dict(text="State Geographic Opportunity Map", font_size=16),
        xaxis=dict(
            title="Order Count (log scale)",
            type="log",
            gridcolor="#e2e8f0",
        ),
        yaxis=dict(
            title="Average Order Value (₹)",
            range=[y_lo, y_hi],
            gridcolor="#e2e8f0",
        ),
    )
    fig.update_layout(**layout)

    # ── Headline ──────────────────────────────────────────────────────────────
    top_aov_state   = df.loc[df["aov"].idxmax(), "ship_state_norm"].title()
    top_rev_state   = df.loc[df["total_revenue"].idxmax(), "ship_state_norm"].title()
    high_ord = df[df["order_count"] > median_orders]
    high_aov_q = len(high_ord[high_ord["aov"] > median_aov])
    headline = (
        f"<b>{top_rev_state}</b> leads on revenue; "
        f"<b>{top_aov_state}</b> has the highest AOV. "
        f"{high_aov_q} state(s) are in the high-volume / high-AOV quadrant "
        f"(upper-right, above both medians)."
    )

    bullets = [
        f"Maharashtra dominates by volume ({fmt_int(df.loc[df['order_count'].idxmax(),'order_count'])} orders) "
        f"but not by AOV — log scale keeps all states readable.",
        f"AOV range across top-20 states: "
        f"₹{df['aov'].min():,.0f} – ₹{df['aov'].max():,.0f} (tight spread, "
        f"suggesting consistent national pricing).",
        f"Top-10 labelled states account for "
        f"{fmt_pct(df.nlargest(10,'total_revenue')['revenue_share_pct'].sum())} of revenue.",
    ]

    return fig, headline, bullets
