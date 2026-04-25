"""
MarketLens shared visual language.

All colours and fonts are read from config["report"]["style"].
Formatting helpers are pure functions with no config dependency.
"""

from __future__ import annotations


def load_style(config: dict) -> dict:
    """Return the style sub-dict from config, with safe defaults."""
    return config.get("report", {}).get("style", {})


def get_color(style: dict, key: str, default: str) -> str:
    return style.get(key, default)


# ── Formatters ────────────────────────────────────────────────────────────────

def fmt_inr(x) -> str:
    """Format a number as an Indian-Rupee abbreviated string.
    e.g. 35_700_000 → '₹35.7M', 1_280_000 → '₹1.28M', 722 → '₹722'
    """
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "₹–"
    if v >= 1_000_000:
        return f"₹{v/1_000_000:.1f}M"
    if v >= 1_000:
        return f"₹{v/1_000:.1f}K"
    return f"₹{v:.0f}"


def fmt_pct(x, decimals: int = 1) -> str:
    """Format as percentage string. e.g. 51.12 → '51.1%'"""
    try:
        return f"{float(x):.{decimals}f}%"
    except (TypeError, ValueError):
        return "–%"


def fmt_int(x) -> str:
    """Format integer with comma thousands separator. e.g. 19294 → '19,294'"""
    try:
        return f"{int(x):,}"
    except (TypeError, ValueError):
        return "–"


# ── Common layout defaults ────────────────────────────────────────────────────

def base_layout(style: dict) -> dict:
    """Return shared go.Layout kwargs applied to every figure."""
    font_family = style.get("font_family", "Inter, system-ui, sans-serif")
    return dict(
        font=dict(family=font_family, size=12, color="#2d3748"),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#f8fafc",
        margin=dict(l=50, r=50, t=70, b=50),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            bgcolor="rgba(255,255,255,0.8)",
        ),
        hoverlabel=dict(
            bgcolor="white",
            font_size=12,
            font_family=font_family,
        ),
    )
