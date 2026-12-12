"""Exporting records to CSV, JSON and Excel-friendly files."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any, Iterable

from house_price.exceptions import HousePriceError


def rows_to_csv(rows: Iterable[dict[str, Any]], columns: list[str] | None = None) -> str:
    """Convert dict rows to CSV text. Column order follows ``columns`` or the first row."""
    rows = list(rows)
    if columns is None:
        columns = list(rows[0].keys()) if rows else []
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def rows_to_json(rows: Iterable[dict[str, Any]]) -> str:
    """Convert dict rows to pretty-printed JSON text."""
    return json.dumps(list(rows), indent=2, default=str)


def write_export(rows: Iterable[dict[str, Any]], path: str | Path, fmt: str = "csv") -> Path:
    """Write rows to ``path`` as CSV or JSON and return the path."""
    path = Path(path)
    fmt = fmt.lower()
    if fmt not in {"csv", "json"}:
        raise HousePriceError(f"Unsupported export format: {fmt}")
    content = rows_to_csv(rows) if fmt == "csv" else rows_to_json(rows)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    except OSError as exc:
        raise HousePriceError(f"Could not write export file: {exc}") from exc
    return path
