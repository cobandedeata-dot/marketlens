"""
MarketLens report builder — orchestrator.

Reads the four analysis tables from SQLite, builds charts,
renders the Jinja2 template, and writes two output files:
  reports/report_YYYYMMDD_HHMM.html   (timestamped archive)
  reports/report_latest.html          (overwritten on every run)
"""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd
from jinja2 import Environment, FileSystemLoader
from loguru import logger

from src.report.style import load_style, fmt_int  # noqa: F401 — used for template context
from src.report.charts import category_value, fulfilment_quality, weekly_trend, state_geo


_TEMPLATES_DIR = Path(__file__).parent / "templates"
_TEMPLATE_FILE = "report.html.j2"


# ── Load tables ──────────────────────────────────────────────────────────────

def _load_table(engine, table_name: str) -> pd.DataFrame:
    df = pd.read_sql_table(table_name, con=engine)
    if df.empty:
        raise RuntimeError(
            f"Table '{table_name}' is empty. Run the analysis stage first."
        )
    logger.info(f"Report: loaded {len(df):,} rows from '{table_name}'")
    return df


# ── Template render ──────────────────────────────────────────────────────────

def _render(context: dict) -> str:
    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        autoescape=False,
    )
    template = env.get_template(_TEMPLATE_FILE)
    return template.render(**context)


# ── Public entry point ───────────────────────────────────────────────────────

def build_report(engine, config: dict) -> Path:
    """
    Build the HTML report from the four analysis tables.

    Returns the path to report_latest.html.
    """
    # 1. Load analysis tables ────────────────────────────────────────────────
    df_cat   = _load_table(engine, "analysis_category_value")
    df_ful   = _load_table(engine, "analysis_fulfilment_quality")
    df_week  = _load_table(engine, "analysis_weekly_trend")
    df_state = _load_table(engine, "analysis_state_geo")

    style = load_style(config)
    font_family = style.get("font_family", "Inter, system-ui, sans-serif")

    # 2. Build charts (each returns figure, headline, bullets) ───────────────
    fig1, h1, b1 = category_value.build(df_cat,   config)
    fig4, h4, b4 = fulfilment_quality.build(df_ful, config)
    fig2, h2, b2 = weekly_trend.build(df_week,    config)
    fig3, h3, b3 = state_geo.build(df_state,      config)

    # 3. Header metadata from weekly_trend ───────────────────────────────────
    weeks_sorted = sorted(pd.to_datetime(df_week["week"]).dt.strftime("%Y-%m-%d").tolist())
    date_range   = f"{weeks_sorted[0]} to {weeks_sorted[-1]}" if weeks_sorted else "N/A"
    total_weeks  = len(weeks_sorted)
    total_orders = fmt_int(int(df_week["total"].sum()))

    # 4. Render charts to inline HTML ────────────────────────────────────────
    chart_kwargs = dict(full_html=False, include_plotlyjs="inline")
    # plotlyjs inline only on first chart; subsequent ones reuse the already-loaded lib
    c1_html = fig1.to_html(**chart_kwargs)
    # For subsequent charts we suppress the JS bundle to keep file size manageable
    chart_kwargs_nojs = dict(full_html=False, include_plotlyjs=False)
    c4_html = fig4.to_html(**chart_kwargs_nojs)
    c2_html = fig2.to_html(**chart_kwargs_nojs)
    c3_html = fig3.to_html(**chart_kwargs_nojs)

    # 5. Assemble template context ────────────────────────────────────────────
    context = dict(
        font_family=font_family,
        date_range=date_range,
        total_weeks=total_weeks,
        total_orders=total_orders,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        exec_insights=[h1, h4, h2, h3],
        chart_category_value=c1_html,
        m1_headline=h1, m1_bullets=b1,
        chart_fulfilment_quality=c4_html,
        m4_headline=h4, m4_bullets=b4,
        chart_weekly_trend=c2_html,
        m2_headline=h2, m2_bullets=b2,
        chart_state_geo=c3_html,
        m3_headline=h3, m3_bullets=b3,
    )

    html = _render(context)

    # 6. Write output files ──────────────────────────────────────────────────
    output_dir = Path(config["report"]["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    timestamped = output_dir / f"report_{timestamp}.html"
    latest      = output_dir / "report_latest.html"

    timestamped.write_text(html, encoding="utf-8")
    shutil.copy2(timestamped, latest)

    size_kb = latest.stat().st_size / 1024
    logger.info(f"Report saved to: {latest.resolve()} ({size_kb:,.0f} KB)")
    logger.info(f"Timestamped copy: {timestamped.name}")

    print(f"Output: {latest.resolve()}")
    print(f"Size:   {size_kb:,.0f} KB")

    return latest
