"""Where the storage bucket is, said truthfully at startup."""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def warn_if_bucket_outside_eu(bucket) -> None:
    """Log a warning when the storage bucket's real location is outside the EU.

    The location is read from the bucket itself; the bucket's name says
    nothing about where it is.
    """
    try:
        bucket.reload()
        location = str(bucket.location or '').upper()
    except Exception as error:  # noqa: BLE001 - only a startup check
        logger.warning("Storage bucket location could not be read (%s)", type(error).__name__)
        return
    if location != 'EU' and not location.startswith('EUROPE-'):
        logger.warning("GDPR: the storage bucket is outside the EU (location %s)", location or 'unknown')
