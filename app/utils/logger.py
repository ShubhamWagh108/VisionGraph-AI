"""
app.utils.logger
================
Structured logging setup for the Knowledge Intelligence Platform.

Usage:
    from app.utils.logger import get_logger
    log = get_logger(__name__)
    log.info("Entity extraction started", extra={"doc": "report.pdf"})
"""

from __future__ import annotations

import logging
import sys
from typing import Optional


_FMT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FMT = "%Y-%m-%d %H:%M:%S"


def get_logger(name: str, level: Optional[int] = None) -> logging.Logger:
    """Return a consistently formatted logger for *name*.

    Handlers are only added once; calling this multiple times for the same
    name is idempotent.

    Args:
        name:  Logger name — pass ``__name__`` from the calling module.
        level: Override log level (default: INFO).

    Returns:
        Configured :class:`logging.Logger`.
    """
    logger = logging.getLogger(name)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter(_FMT, datefmt=_DATE_FMT))
        logger.addHandler(handler)
        logger.propagate = False

    logger.setLevel(level if level is not None else logging.INFO)
    return logger
