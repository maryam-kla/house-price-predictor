"""Tests for the machine-learning model."""

import pandas as pd
import pytest

from house_price.entities import PropertyFeatures
from house_price.exceptions import HousePriceError, ModelNotTrainedError
from house_price.model import HousePriceModel, regression_metrics


def test_regression_metrics_perfect_prediction():
    m = regression_metrics([1.0, 2.0, 3.0], [1.0, 2.0, 3.0])
    assert m["r2"] == pytest.approx(1.0)
    assert m["mae"] == 0 and m["rmse"] == 0


def test_untrained_model_refuses_to_predict(features):
    model = HousePriceModel()
    assert not model.is_trained
    with pytest.raises(ModelNotTrainedError):
        model.predict(PropertyFeatures.from_dict(features))
    with pytest.raises(ModelNotTrainedError):
        model.save("unused.joblib")


def test_training_needs_enough_rows(dataset):
    with pytest.raises(HousePriceError):
        HousePriceModel().train(dataset.head(10))


def test_saved_model_is_accurate(trained_model_file):
    info = HousePriceModel.load(trained_model_file).info
    assert info["metrics"]["r2"] > 0.9
    assert info["model_name"] in info["comparison"]
    assert len(info["comparison"]) == 3
    assert abs(sum(info["feature_importances"].values()) - 1) < 1e-6


def test_prediction_is_sensible(trained_model_file, features):
    model = HousePriceModel.load(trained_model_file)
    result = model.predict(PropertyFeatures.from_dict(features))
    assert result["lower_bound"] <= result["predicted_price"] <= result["upper_bound"]
    assert 10_000_000 < result["predicted_price"] < 2_000_000_000


def test_bigger_and_better_located_homes_cost_more(trained_model_file, features):
    model = HousePriceModel.load(trained_model_file)
    base = model.predict(PropertyFeatures.from_dict(features))["predicted_price"]
    bigger = model.predict(PropertyFeatures.from_dict({**features, "size_sqm": 600, "bedrooms": 6, "bathrooms": 6}))["predicted_price"]
    ikoyi = model.predict(PropertyFeatures.from_dict({**features, "location": "Ikoyi"}))["predicted_price"]
    ikorodu = model.predict(PropertyFeatures.from_dict({**features, "location": "Ikorodu"}))["predicted_price"]
    assert bigger > base
    assert ikoyi > ikorodu


def test_predict_many_matches_single(trained_model_file, features):
    model = HousePriceModel.load(trained_model_file)
    pf = PropertyFeatures.from_dict(features)
    assert model.predict_many([pf, pf])[0] == model.predict(pf)


def test_load_missing_or_corrupt_file(tmp_path):
    with pytest.raises(ModelNotTrainedError):
        HousePriceModel.load(tmp_path / "missing.joblib")
    bad = tmp_path / "bad.joblib"
    bad.write_bytes(b"not a model")
    with pytest.raises(Exception):
        HousePriceModel.load(bad)


def test_small_training_run(dataset):
    """Train end-to-end on a subset to check the full training path."""
    model = HousePriceModel()
    info = model.train(dataset.sample(300, random_state=1))
    assert model.is_trained
    assert info["n_train"] + info["n_test"] == 300
    assert isinstance(info["test_actual"], list)
