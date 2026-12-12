"""Shared pytest fixtures.

Training the model takes several seconds, so it is trained once per test
session and the saved file is reused by every test that needs it.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from house_price.config import DATA_PATH
from house_price.data_loader import load_dataset
from house_price.database import Database
from house_price.model import HousePriceModel
from house_price.services import HousePriceService

VALID_FEATURES = {
    "location": "Lekki",
    "property_type": "Detached Duplex",
    "bedrooms": 4,
    "bathrooms": 5,
    "size_sqm": 350,
    "year_built": 2018,
    "parking_spaces": 2,
    "furnished": 0,
    "has_pool": 0,
    "has_security": 1,
}

VALID_LISTING = {"title": "4-bed duplex with BQ", "price": 180_000_000, **VALID_FEATURES}


@pytest.fixture
def features() -> dict:
    return dict(VALID_FEATURES)


@pytest.fixture
def listing() -> dict:
    return dict(VALID_LISTING)


@pytest.fixture(scope="session")
def dataset():
    df, _ = load_dataset(DATA_PATH)
    return df


@pytest.fixture(scope="session")
def trained_model_file(tmp_path_factory, dataset) -> Path:
    """Train the model once and save it to a temporary file."""
    path = tmp_path_factory.mktemp("model") / "model.joblib"
    model = HousePriceModel()
    model.train(dataset)
    model.save(path)
    return path


@pytest.fixture
def model_path(tmp_path, trained_model_file) -> Path:
    """A private copy of the trained model for one test."""
    path = tmp_path / "model.joblib"
    shutil.copy(trained_model_file, path)
    return path


@pytest.fixture
def db() -> Database:
    return Database(":memory:")


@pytest.fixture
def service(db, model_path) -> HousePriceService:
    return HousePriceService(db, model_path=model_path, data_path=DATA_PATH)


@pytest.fixture
def app(tmp_path, model_path):
    from webapp import create_app

    return create_app(
        {
            "TESTING": True,
            "DB_PATH": str(tmp_path / "test.db"),
            "MODEL_PATH": str(model_path),
            "SEED_DATA": True,
            "SECRET_KEY": "test",
        }
    )


@pytest.fixture
def client(app):
    return app.test_client()


def csrf_from(client, url: str = "/") -> str:
    """Fetch a page and return the CSRF token embedded in its forms."""
    html = client.get(url).get_data(as_text=True)
    match = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match, f"no CSRF token on {url}"
    return match.group(1)
