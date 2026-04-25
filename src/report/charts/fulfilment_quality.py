"""
Chart 2 — Fulfilment Operational Quality.

Grouped bar (Amazon vs Merchant cancel rate) per category,
reference line at overall weighted-average cancel rate,
delta_pp annotations per category pair.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from src.report.style import base_layout, fmt_pct, load_style, get_color


def build(df: pd.DataFrame, config: dict) -> tuple[go.Figure, str, list[str]]:
    style   = load_style(config)
    c_amz   = get_color(style, "color_amazon",    "#2c3e50")
    c_mer   = get_color(style, "color_merchant",  "#e67e22")

    # Overall reference rate (weighted average across both fulfilment types)
    overall  = df[df["scope"] == "overall"].copy()
    total_orders    = float(overall["orders"].sum())
    total_cancelled = float(overall["cancelled"].sum())
    overall_rate    = (total_cancelled / total_orders * 100) if total_orders > 0 else 0.0

    # By-category data
    bycat = df[df["scope"] == "by_category"].copy()

    # Sort categories by total volume desc
    cat_order = (
        bycat.groupby("category")["orders"]
        .sum()
        .sort_values(ascending=False)
        .index.tolist()
    )
    bycat["category"] = pd.Categorical(bycat["category"], categories=cat_order, ordered=True)
    bycat = bycat.sort_values(["category", "fulfilment"])

    amazon   = bycat[bycat["fulfilment"] == "Amazon"]
    merchant = bycat[bycat["fulfilment"] == "Merchant"]

    def ht(label):
        return (
            f"<b>%{{x}}</b> — {label}<br>"
            "Cancel rate: %{y:.1f}%<br>"
            "Orders: %{customdata[0]:,}<br>"
            "Delta pp vs Amazon: %{customdata[1]:+.2f}pp"
            "<extra></extra>"
        )

    fig = go.Figure()

    fig.add_trace(go.Bar(
        name="Amazon",
        x=amazon["category"].tolist(),
        y=amazon["cancel_rate_pct"].tolist(),
        marker_color=c_amz,
        customdata=list(zip(
            amazon["orders"].tolist(),
            [0.0] * len(amazon),           # Amazon is the baseline
        )),
        hovertemplate=ht("Amazon"),
    ))

    fig.add_trace(go.Bar(
        name="Merchant",
        x=merchant["category"].tolist(),
        y=merchant["cancel_rate_pct"].tolist(),
        marker_color=c_mer,
        customdata=list(zip(
            merchant["orders"].tolist(),
            merchant["delta_pp"].tolist(),
        )),
        hovertemplate=ht("Merchant"),
    ))

    # Reference line at overall weighted-average cancel rate
    fig.add_shape(
        type="line",
        x0=-0.5, x1=len(cat_order) - 0.5,
        y0=overall_rate, y1=overall_rate,
        line=dict(color="#718096", width=1.5, dash="dash"),
    )
    fig.add_annotation(
        x=len(cat_order) - 0.5, y=overall_rate,
        text=f"Overall avg {overall_rate:.1f}%",
        showarrow=False,
        xanchor="right",
        yanchor="bottom",
        font=dict(size=10, color="#718096"),
    )

    # Delta pp annotation above each category pair (midpoint between bars)
    cat_deltas = bycat.groupby("category")["delta_pp"].first().reindex(cat_order)
    for i, cat in enumerate(cat_order):
        delta = cat_deltas.get(cat, None)
        if delta is not None and not pd.isna(delta):
            sign = "+" if float(delta) >= 0 else ""
            fig.add_annotation(
                x=cat, y=float(merchant[merchant["category"] == cat]["cancel_rate_pct"].iloc[0]) + 0.4,
                text=f"{sign}{delta:.1f}pp",
                showarrow=False,
                font=dict(size=10, color=c_mer if float(delta) > 0 else "#2d7d46"),
                yanchor="bottom",
            )

    layout = base_layout(style)
    layout.update(
        title=dict(text="Fulfilment Operational Quality — Cancellation Rate by Channel", font_size=16),
        barmode="group",
        xaxis=dict(title="Category", gridcolor="#e2e8f0"),
        yaxis=dict(title="Cancellation Rate (%)", gridcolor="#e2e8f0"),
    )
    fig.update_layout(**layout)

    # ── Headline ──────────────────────────────────────────────────────────────
    avg_delta = float(cat_deltas.mean())
    if abs(avg_delta) >= 3:
        headline = (
            f"FBA (Amazon fulfilment) reduces cancellations by "
            f"{abs(avg_delta):.1f} pp on average vs Merchant-fulfilled orders."
        )
    else:
        headline = (
            f"Fulfilment choice is volume-neutral on quality "
            f"(avg Merchant–Amazon delta: {avg_delta:+.1f} pp)."
        )

    bullets = [
        f"Overall portfolio cancel rate: {fmt_pct(overall_rate)} "
        f"(Amazon {fmt_pct(overall['cancel_rate_pct'].iloc[0] if len(overall) else 0)}, "
        f"Merchant {fmt_pct(overall[overall['fulfilment']=='Merchant']['cancel_rate_pct'].iloc[0] if len(overall[overall['fulfilment']=='Merchant']) else 0)}).",
        f"Largest Merchant penalty: "
        + str(cat_deltas.idxmax())
        + f" (+{cat_deltas.max():.1f} pp).",
        f"Dashed reference line = weighted portfolio average ({overall_rate:.1f}%).",
    ]

    return fig, headline, bullets
