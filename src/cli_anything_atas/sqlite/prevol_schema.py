"""Documented tables we expect inside ATAS's ``prevol.db``.

This file does not define the schema (ATAS owns it). It only enumerates the
table names we commonly observe, so ``cliatas sqlite-inspect`` can flag
unknown tables and agents know which ones are safe to query.
"""

from __future__ import annotations

KNOWN_TABLES: dict[str, str] = {
    "pre_volume": "Pre-computed volume profile rows (instrument, period, bucket, volume).",
    "pre_volume_meta": "Run metadata for pre_volume aggregations.",
    "sessions": "Cached session ranges (start, end, high, low, poc).",
}
