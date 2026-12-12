"""Loading, cleaning and validating housing datasets from CSV files."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import IO

import pandas as pd

from house_price.config import DATA_PATH, FEATURES, TARGET
from house_price.exceptions import DataLoadError, ValidationError
from house_price.validation import PropertyValidator

REQUIRED_COLUMNS = FEATURES + [TARGET]


@dataclass
class CleaningReport:
    """Summary of what happened while cleaning a dataset."""

    rows_read: int = 0
    rows_kept: int = 0
    duplicates_removed: int = 0
    invalid_rows: list[tuple[int, str]] = field(default_factory=list)

    @property
    def rows_dropped(self) -> int:
        return self.rows_read - self.rows_kept

    def summary(self) -> str:
        return (
            f"Read {self.rows_read} rows, kept {self.rows_kept}, "
            f"removed {self.duplicates_removed} duplicates and "
            f"{len(self.invalid_rows)} invalid rows."
        )


def read_csv(source: str | Path | IO) -> pd.DataFrame:
    """Read a CSV into a DataFrame, raising :class:`DataLoadError` on failure."""
    try:
        df = pd.read_csv(source)
    except FileNotFoundError as exc:
        raise DataLoadError(f"Dataset not found: {source}") from exc
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
        raise DataLoadError(f"Could not read CSV: {exc}") from exc
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    return df


def clean_dataset(
    df: pd.DataFrame, require_price: bool = True
) -> tuple[pd.DataFrame, CleaningReport]:
    """Validate every row and drop duplicates and invalid rows.

    Each row goes through the same :class:`PropertyValidator` used by the web
    forms, so the training data obeys the same rules as user input.
    """
    required = REQUIRED_COLUMNS if require_price else FEATURES
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise DataLoadError(f"Missing required columns: {', '.join(missing)}")

    report = CleaningReport(rows_read=len(df))
    before = len(df)
    df = df.drop_duplicates()
    report.duplicates_removed = before - len(df)

    validator = PropertyValidator()
    clean_rows = []
    for idx, row in df.iterrows():
        record = row.to_dict()
        try:
            clean = validator.validate_features(record)
            if require_price:
                clean[TARGET] = validator.validate_listing(
                    {"title": "row", "price": record.get(TARGET)}
                )["price"]
            clean_rows.append(clean)
        except ValidationError as exc:
            report.invalid_rows.append((int(idx) + 2, str(exc)))  # +2: header + 1-based

    columns = required
    cleaned = pd.DataFrame(clean_rows, columns=columns)
    report.rows_kept = len(cleaned)
    return cleaned, report


def load_dataset(path: str | Path = DATA_PATH) -> tuple[pd.DataFrame, CleaningReport]:
    """Read and clean the training dataset."""
    df, report = clean_dataset(read_csv(path))
    if df.empty:
        raise DataLoadError("Dataset contains no valid rows")
    return df, report
