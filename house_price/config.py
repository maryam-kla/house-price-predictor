"""Central configuration: paths, feature lists and allowed values."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
INSTANCE_DIR = Path(os.environ.get("HPP_INSTANCE_DIR", BASE_DIR / "instance"))
EXPORT_DIR = INSTANCE_DIR / "exports"

DATA_PATH = DATA_DIR / "housing_data.csv"
DB_PATH = Path(os.environ.get("HPP_DB_PATH", INSTANCE_DIR / "house_prices.db"))
MODEL_PATH = Path(os.environ.get("HPP_MODEL_PATH", INSTANCE_DIR / "model.joblib"))

LOCATIONS: list[str] = [
    "Ikoyi",
    "Victoria Island",
    "Banana Island",
    "Lekki Phase 1",
    "Lekki",
    "Ajah",
    "Ikeja GRA",
    "Ikeja",
    "Magodo",
    "Gbagada",
    "Yaba",
    "Surulere",
    "Festac",
    "Ikorodu",
    "Ojodu",
]

PROPERTY_TYPES: list[str] = [
    "Flat",
    "Terrace",
    "Semi-Detached Duplex",
    "Detached Duplex",
    "Bungalow",
    "Penthouse",
]

CATEGORICAL_FEATURES: list[str] = ["location", "property_type"]
NUMERIC_FEATURES: list[str] = [
    "bedrooms",
    "bathrooms",
    "size_sqm",
    "year_built",
    "parking_spaces",
    "furnished",
    "has_pool",
    "has_security",
]
FEATURES: list[str] = CATEGORICAL_FEATURES + NUMERIC_FEATURES
TARGET = "price"

# Validation limits: (minimum, maximum) for each numeric field.
LIMITS: dict[str, tuple[float, float]] = {
    "bedrooms": (1, 10),
    "bathrooms": (1, 12),
    "size_sqm": (20, 5000),
    "year_built": (1900, date.today().year + 1),  # allow off-plan sales
    "parking_spaces": (0, 20),
    "price": (100_000, 100_000_000_000),
}

BOOLEAN_FIELDS: list[str] = ["furnished", "has_pool", "has_security"]
