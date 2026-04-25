"""
MarketLens analysis package.

Exposes run_all(engine, config) which calls all four metric modules in sequence.
Each module catches its own exceptions — a failing module does not block the others.
"""

from __future__ import annotations

from loguru import logger
from sqlalchemy.engine import Engine

from src.analysis import (
    metric_category_value,
    metric_weekly_trend,
    metric_state_geo,
    metric_fulfilment_quality,
)

_MODULES = [
    ("metric_category_value",    metric_category_value),
    ("metric_weekly_trend",      metric_weekly_trend),
    ("metric_state_geo",         metric_state_geo),
    ("metric_fulfilment_quality", metric_fulfilment_quality),
]


def run_all(engine: Engine, config: dict) -> None:
    """Run every analysis module. Logs errors per module; never raises."""
    logger.info(f"Analysis: running {len(_MODULES)} modules")
    for name, module in _MODULES:
        logger.info(f"Analysis: starting {name}")
        try:
            module.run(engine, config)
        except Exception as e:
            # Individual modules are expected to catch their own errors,
            # but this outer guard prevents one module from killing the run.
            logger.error(f"Analysis: unhandled exception in {name}: {e}")
    logger.info("Analysis: all modules complete")
