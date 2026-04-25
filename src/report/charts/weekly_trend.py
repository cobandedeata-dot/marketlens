"""
Chart 3 — Weekly Order Trend.

Dual-axis combo chart:
  - Primary y:   stacked area — Shipped (bottom) + Cancelled (top)
  - Secondary y: line — cancellation_rate_pct
Partial weeks rendered at opacity 0.4 with annotation.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.report.style import base_layout, fmt_pct, fmt_int, load_style, get_color


def build(df: pd.DataFrame, config: dict) -> tuple[go.Figure, str, list[str]]:
    style   = load_style(config)
    c_ship  = get_color(style, "color_revenue",   "#1f4e79")
    c_canc  = get_color(style, "color_cancelled", "#c0392b")
    c_rate  = "#e67e22"

    df = df.copy()
    df["is_partial"] = df["is_partial_week"].astype(bool)
    df = df.sort_values("week").reset_index(drop=True)

    # Format x labels as "DD MMM"
    df["week_label"] = pd.to_datetime(df["week"]).dt.strftime("%-d %b")
    x_labels = df["week_label"].tolist()

    # Opacity per week
    opacities = [0.35 if p else 1.0 for p in df["is_partial"].tolist()]

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    # ── Stacked area: Shipped (bottom) ──────────────────────────────────────
    fig.add_trace(
        go.Scatter(
            name="Shipped",
            x=x_labels,
            y=df["Shipped"].tolist(),
            mode="lines",
            stackgroup="one",
            line=dict(color=c_ship, width=0),
            fillcolor=c_ship,
            opacity=0.85,
            hovertemplate=(
                "<b>Week of %{x}</b><br>"
                "Shipped: %{y:,}<br>"
                "<extra></extra>"
            ),
        ),
        secondary_y=False,
    )

    # ── Stacked area: Cancelled (top) ────────────────────────────────────────
    fig.add_trace(
        go.Scatter(
            name="Cancelled",
            x=x_labels,
            y=df["Cancelled"].tolist(),
            mode="lines",
            stackgroup="one",
            line=dict(color=c_canc, width=0),
            fillcolor=c_canc,
            opacity=0.85,
            hovertemplate=(
                "Cancelled: %{y:,}<br>"
                "<extra></extra>"
            ),
        ),
        secondary_y=False,
    )

    # ── Line: cancellation_rate_pct ──────────────────────────────────────────
    fig.add_trace(
        go.Scatter(
            name="Cancel rate %",
            x=x_labels,
            y=df["cancellation_rate_pct"].tolist(),
            mode="lines+markers",
            line=dict(color=c_rate, width=2.5, dash="solid"),
            marker=dict(size=6, color=c_rate),
            hovertemplate=(
                "Cancel rate: %{y:.1f}%<br>"
                "<extra></extra>"
            ),
        ),
        secondary_y=True,
    )

    # ── Partial-week vertical shading + annotation ────────────────────────────
    partial_indices = df[df["is_partial"]].index.tolist()
    for idx in partial_indices:
        label = x_labels[idx]
        fig.add_vrect(
            x0=label, x1=label,
            fillcolor="#94a3b8", opacity=0.15,
            layer="below", line_width=0,
        )
        fig.add_annotation(
            x=label,
            y=1.07, yref="paper",
            text="Partial week",
            showarrow=False,
            font=dict(size=9, color="#94a3b8"),
            textangle=-30,
        )

    # ── Axis labels ──────────────────────────────────────────────────────────
    layout = base_layout(style)
    layout.update(
        title=dict(text="Weekly Order Volume & Cancellation Rate", font_size=16),
        xaxis=dict(title="Week", gridcolor="#e2e8f0"),
        yaxis=dict(title="Orders", gridcolor="#e2e8f0"),
    )
    fig.update_layout(**layout)
    fig.update_yaxes(title_text="Cancel Rate (%)", secondary_y=True, showgrid=False)

    # ── Headline: trend direction from linear fit on full weeks ───────────────
    full = df[~df["is_partial"]].reset_index(drop=True)
    x_num = np.arange(len(full))
    slope = float(np.polyfit(x_num, full["total"].tolist(), 1)[0])
    if slope > 200:
        direction = "growing"
    elif slope < -200:
        direction = "declining"
    else:
        direction = "broadly flat"
    headline = (
        f"Weekly order volume is <b>{direction}</b> across the period "
        f"(linear fit on {len(full)} full weeks: "
        f"{'↑' if slope > 0 else '↓'}{abs(slope):.0f} orders/week)."
    )

    max_week = df.loc[df["total"].idxmax(), "week_label"]
    min_cancel_week = full.loc[full["cancellation_rate_pct"].idxmin(), "week_label"]
    bullets = [
        f"Peak order week: {max_week} ({fmt_int(df['total'].max())} orders).",
        f"Lowest cancel rate in a full week: {min_cancel_week} "
        f"({fmt_pct(full['cancellation_rate_pct'].min())}).",
        "First and last weeks are partial ISO weeks — do not compare volume directly.",
    ]

    return fig, headline, bullets
