"""Tests for the service layer, data loading and file handling."""

import io

import pandas as pd
import pytest

from house_price.data_loader import clean_dataset, load_dataset, read_csv
from house_price.exceptions import DataLoadError, ValidationError
from house_price.export import rows_to_csv, rows_to_json, write_export
from house_price.utils import format_naira, percent, timestamped_filename, yes_no


def test_dataset_loads_cleanly():
    df, report = load_dataset()
    assert len(df) == report.rows_kept > 1000
    assert df["price"].min() > 0


def test_clean_dataset_drops_bad_rows_and_duplicates(dataset):
    sample = dataset.head(5).copy()
    bad = sample.iloc[[0]].copy()
    bad["bedrooms"] = 99
    messy = pd.concat([sample, sample.iloc[[1]], bad], ignore_index=True)
    cleaned, report = clean_dataset(messy)
    assert len(cleaned) == 5
    assert report.duplicates_removed == 1
    assert len(report.invalid_rows) == 1
    assert "Read 7 rows" in report.summary()


def test_missing_columns_and_missing_file(tmp_path):
    with pytest.raises(DataLoadError, match="Missing required columns"):
        clean_dataset(pd.DataFrame({"location": ["Lekki"]}))
    with pytest.raises(DataLoadError):
        read_csv(tmp_path / "nope.csv")
    empty = tmp_path / "empty.csv"
    empty.write_text("")
    with pytest.raises(DataLoadError):
        read_csv(empty)


def test_predict_saves_history(service, features):
    row = service.predict(features, note="client A")
    assert row["id"] and row["note"] == "client A"
    assert service.predictions.count() == 1
    unsaved = service.predict(features, save=False)
    assert "id" not in unsaved and service.predictions.count() == 1


def test_predict_rejects_invalid_input(service, features):
    features["location"] = "Nowhere"
    with pytest.raises(ValidationError):
        service.predict(features)


def test_seed_and_price_check(service):
    assert service.seed_if_empty(n=20) == 20
    assert service.seed_if_empty() == 0  # already seeded
    prop = service.properties.all()[0]
    check = service.price_check(prop)
    assert check["verdict"] in {"Below market", "Fair price", "Above market"}


def test_comparable_listings(service, features):
    service.seed_if_empty(n=200)
    comps = service.comparable_listings(features, limit=3)
    assert len(comps) <= 3
    assert all(p.location == features["location"] for p in comps)


def test_import_listings_reports_bad_rows(service, listing):
    good = {**listing, "title": ""}
    bad = {**listing, "price": "lots"}
    csv_text = rows_to_csv([good, good, bad])
    report = service.import_listings(io.StringIO(csv_text))
    assert report.rows_kept == 1
    assert report.duplicates_removed == 1
    assert len(report.invalid_rows) == 1
    assert service.properties.all()[0].title.startswith("4-bed Detached Duplex")


def test_import_requires_columns(service):
    with pytest.raises(DataLoadError):
        service.import_listings(io.StringIO("title,price\nA,1000000\n"))


def test_retrain_uses_listings(service, listing):
    service.seed_if_empty(n=5)
    before = len(service.training_data(include_listings=False))
    assert len(service.training_data(include_listings=True)) >= before


def test_export_helpers(tmp_path):
    rows = [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert rows_to_csv(rows).splitlines()[0] == "a,b"
    assert '"b": "y"' in rows_to_json(rows)
    path = write_export(rows, tmp_path / "out" / "rows.json", fmt="json")
    assert path.exists()
    with pytest.raises(Exception):
        write_export(rows, tmp_path / "rows.xml", fmt="xml")


def test_utils():
    assert format_naira(1_500_000) == "₦1,500,000"
    assert format_naira(1_500_000, compact=True) == "₦1.5M"
    assert format_naira(None) == "—"
    assert percent(0.123) == "12.3%"
    assert yes_no(1) == "Yes" and yes_no(0) == "No"
    name = timestamped_filename("my export!", "csv")
    assert name.startswith("my_export_") and name.endswith(".csv")
