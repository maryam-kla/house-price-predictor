"""Tests for the SQLite repositories (CRUD)."""

import pytest

from house_price.database import Database, PredictionRepository, PropertyRepository
from house_price.entities import Property
from house_price.exceptions import RecordNotFoundError, ValidationError


@pytest.fixture
def repo(db):
    return PropertyRepository(db)


def test_create_and_read(repo, listing):
    created = repo.create(Property.from_dict(listing))
    assert created.id is not None
    fetched = repo.get(created.id)
    assert fetched.title == listing["title"]
    assert fetched.price == listing["price"]


def test_update_keeps_created_at(repo, listing):
    created = repo.create(Property.from_dict(listing))
    listing["price"] = 200_000_000
    updated = repo.update(created.id, Property.from_dict(listing))
    assert updated.price == 200_000_000
    assert updated.created_at == created.created_at


def test_delete(repo, listing):
    created = repo.create(Property.from_dict(listing))
    repo.delete(created.id)
    with pytest.raises(RecordNotFoundError):
        repo.get(created.id)


def test_missing_records_raise(repo, listing):
    with pytest.raises(RecordNotFoundError):
        repo.get(999)
    with pytest.raises(RecordNotFoundError):
        repo.delete(999)
    with pytest.raises(RecordNotFoundError):
        repo.update(999, Property.from_dict(listing))


def test_search_filter_sort_paginate(repo, listing):
    for i, loc in enumerate(["Ikoyi", "Lekki", "Lekki", "Yaba"]):
        repo.create(Property.from_dict({**listing, "title": f"House {i}", "location": loc, "price": 100_000_000 + i}))
    items, total = repo.search(location="Lekki")
    assert total == 2 and all(p.location == "Lekki" for p in items)
    items, total = repo.search(sort="price", descending=False, limit=2)
    assert total == 4 and [p.price for p in items] == [100_000_000, 100_000_001]
    items, _ = repo.search(text="House 3")
    assert [p.title for p in items] == ["House 3"]


def test_search_ignores_unknown_sort_column(repo, listing):
    repo.create(Property.from_dict(listing))
    items, _ = repo.search(sort="price; DROP TABLE properties")
    assert len(items) == 1


def test_bulk_create_and_stats(repo, listing):
    props = [Property.from_dict({**listing, "price": p}) for p in (100_000_000, 200_000_000)]
    assert repo.bulk_create(props) == 2
    stats = repo.stats()
    assert stats["n"] == 2
    assert stats["avg_price"] == 150_000_000
    assert stats["by_location"][0]["location"] == "Lekki"


def test_prediction_repository(db, features):
    repo = PredictionRepository(db)
    result = {"predicted_price": 1e8, "lower_bound": 9e7, "upper_bound": 1.1e8, "model_name": "Test"}
    row = repo.create(features, result, note="  first  ")
    assert row["note"] == "first"
    assert repo.update_note(row["id"], "changed")["note"] == "changed"
    with pytest.raises(ValidationError):
        repo.update_note(row["id"], "x" * 201)
    assert len(repo.recent()) == 1
    assert repo.delete_all() == 1


def test_file_database_persists(tmp_path, listing):
    path = tmp_path / "sub" / "app.db"
    PropertyRepository(Database(path)).create(Property.from_dict(listing))
    assert PropertyRepository(Database(path)).count() == 1
