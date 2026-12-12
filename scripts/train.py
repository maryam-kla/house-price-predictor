"""Train the house price model from the command line.

Usage:
    python -m scripts.train                 # train on data/housing_data.csv
    python -m scripts.train --charts        # also regenerate report charts
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from house_price.config import BASE_DIR, DATA_PATH, MODEL_PATH
from house_price.data_loader import load_dataset
from house_price.exceptions import HousePriceError
from house_price.model import HousePriceModel
from house_price.utils import format_naira


def main() -> int:
    parser = argparse.ArgumentParser(description="Train the house price model")
    parser.add_argument("--data", type=Path, default=DATA_PATH)
    parser.add_argument("--out", type=Path, default=MODEL_PATH)
    parser.add_argument("--charts", action="store_true", help="save PNG charts to docs/images")
    args = parser.parse_args()

    try:
        df, report = load_dataset(args.data)
        print(report.summary())
        model = HousePriceModel()
        info = model.train(df)
        model.save(args.out)
    except HousePriceError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print("\nModel comparison (test set):")
    print(f"  {'Model':<20}{'R²':>8}{'MAE':>18}{'MAPE':>9}")
    for name, m in info["comparison"].items():
        print(f"  {name:<20}{m['r2']:>8.3f}{format_naira(m['mae']):>18}{m['mape'] * 100:>8.1f}%")
    print(f"\nSelected: {info['model_name']}  (5-fold CV R² = {info['cv_r2_mean']:.3f} ± {info['cv_r2_std']:.3f})")
    print(f"Saved to {args.out}")

    if args.charts:
        from house_price.visualization import generate_all

        paths = generate_all(df, info, BASE_DIR / "docs" / "images")
        print(f"Saved {len(paths)} charts to docs/images/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
