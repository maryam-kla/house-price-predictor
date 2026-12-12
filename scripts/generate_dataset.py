"""Generate the synthetic Lagos housing dataset used to train the model.

The dataset is synthetic but follows realistic patterns: prices depend on
location, size, bedrooms, bathrooms, property type, age, parking, furnishing
and amenities, with random noise added. A fixed random seed makes the output
reproducible.

Usage:
    python -m scripts.generate_dataset            # writes data/housing_data.csv
    python -m scripts.generate_dataset --rows 5000
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from house_price.config import (
    DATA_PATH,
    LOCATIONS,
    PROPERTY_TYPES,
)

# Approximate base price per square metre (Naira) for each location.
LOCATION_PRICE_PER_SQM: dict[str, float] = {
    "Ikoyi": 1_150_000,
    "Victoria Island": 980_000,
    "Banana Island": 1_600_000,
    "Lekki Phase 1": 720_000,
    "Lekki": 520_000,
    "Ajah": 300_000,
    "Ikeja GRA": 640_000,
    "Ikeja": 420_000,
    "Magodo": 460_000,
    "Gbagada": 380_000,
    "Yaba": 410_000,
    "Surulere": 340_000,
    "Festac": 260_000,
    "Ikorodu": 150_000,
    "Ojodu": 280_000,
}

# Multiplier applied for each property type.
TYPE_MULTIPLIER: dict[str, float] = {
    "Flat": 0.95,
    "Terrace": 1.00,
    "Semi-Detached Duplex": 1.10,
    "Detached Duplex": 1.25,
    "Bungalow": 0.90,
    "Penthouse": 1.40,
}

# Typical size range (square metres) for each property type.
TYPE_SIZE_RANGE: dict[str, tuple[int, int]] = {
    "Flat": (60, 220),
    "Terrace": (150, 350),
    "Semi-Detached Duplex": (200, 420),
    "Detached Duplex": (280, 750),
    "Bungalow": (120, 400),
    "Penthouse": (180, 500),
}


def generate(rows: int = 2000, seed: int = 42) -> pd.DataFrame:
    """Return a DataFrame of ``rows`` synthetic property listings."""
    rng = np.random.default_rng(seed)
    assert set(LOCATION_PRICE_PER_SQM) == set(LOCATIONS)
    assert set(TYPE_MULTIPLIER) == set(PROPERTY_TYPES)

    records = []
    for _ in range(rows):
        location = rng.choice(LOCATIONS)
        ptype = rng.choice(PROPERTY_TYPES, p=[0.30, 0.18, 0.16, 0.16, 0.12, 0.08])
        lo, hi = TYPE_SIZE_RANGE[ptype]
        size = int(rng.uniform(lo, hi))

        bedrooms = int(np.clip(round(size / 70 + rng.normal(0, 0.7)), 1, 8))
        bathrooms = int(np.clip(bedrooms + rng.integers(-1, 2), 1, 9))
        year_built = int(rng.integers(1980, 2026))
        parking = int(np.clip(round(bedrooms / 2 + rng.normal(0, 0.8)), 0, 6))
        furnished = int(rng.random() < 0.35)
        has_pool = int(rng.random() < (0.30 if ptype in ("Detached Duplex", "Penthouse") else 0.05))
        has_security = int(rng.random() < 0.6)

        age = 2026 - year_built
        price = size * LOCATION_PRICE_PER_SQM[location] * TYPE_MULTIPLIER[ptype]
        price *= 1 + 0.04 * (bedrooms - 3) + 0.03 * (bathrooms - bedrooms)
        price *= max(0.6, 1 - 0.008 * age)          # older homes lose value
        price *= 1 + 0.02 * parking
        price *= 1.12 if furnished else 1.0
        price *= 1.10 if has_pool else 1.0
        price *= 1.06 if has_security else 1.0
        price *= rng.normal(1.0, 0.08)               # market noise
        price = int(round(max(price, 5_000_000), -4))

        records.append(
            {
                "location": location,
                "property_type": ptype,
                "bedrooms": bedrooms,
                "bathrooms": bathrooms,
                "size_sqm": size,
                "year_built": year_built,
                "parking_spaces": parking,
                "furnished": furnished,
                "has_pool": has_pool,
                "has_security": has_security,
                "price": price,
            }
        )
    return pd.DataFrame.from_records(records)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=DATA_PATH)
    args = parser.parse_args()

    df = generate(args.rows, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"Wrote {len(df)} rows to {args.out}")


if __name__ == "__main__":
    main()
