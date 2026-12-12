"""Tests for input validation and type conversion."""

import pytest

from house_price.exceptions import ValidationError
from house_price.validation import PropertyValidator, check_range, match_choice, to_bool, to_number


@pytest.mark.parametrize("value, expected", [(True, True), ("yes", True), ("1", True), ("on", True), (0, False), ("no", False), ("", False), (None, False)])
def test_to_bool_accepts_common_values(value, expected):
    assert to_bool(value) is expected


def test_to_bool_rejects_unclear_values():
    with pytest.raises(ValueError):
        to_bool("maybe")


def test_to_number_handles_commas_and_integers():
    assert to_number("1,250,000") == 1_250_000
    assert to_number("4", integer=True) == 4
    assert isinstance(to_number("4", integer=True), int)


@pytest.mark.parametrize("bad", ["", None, "abc", "nan", "inf", True])
def test_to_number_rejects_bad_values(bad):
    with pytest.raises(ValueError):
        to_number(bad)


def test_to_number_rejects_fractional_integer():
    with pytest.raises(ValueError, match="whole number"):
        to_number("2.5", integer=True)


def test_check_range():
    check_range("bedrooms", 5)
    with pytest.raises(ValueError, match="between"):
        check_range("bedrooms", 50)


def test_match_choice_is_case_insensitive():
    assert match_choice("  lekki ", ["Ikoyi", "Lekki"]) == "Lekki"
    with pytest.raises(ValueError):
        match_choice("Abuja", ["Ikoyi", "Lekki"])


def test_validate_features_cleans_values(features):
    features.update(bedrooms="4", size_sqm="350.5", furnished="yes", location="LEKKI")
    clean = PropertyValidator().validate_features(features)
    assert clean["bedrooms"] == 4
    assert clean["size_sqm"] == 350.5
    assert clean["furnished"] == 1
    assert clean["location"] == "Lekki"


def test_parking_defaults_to_zero(features):
    features.pop("parking_spaces")
    assert PropertyValidator().validate_features(features)["parking_spaces"] == 0


def test_validate_features_collects_every_error(features):
    features.update(location="Atlantis", bedrooms=0, size_sqm="big")
    with pytest.raises(ValidationError) as info:
        PropertyValidator().validate_features(features)
    assert set(info.value.errors) >= {"location", "bedrooms", "size_sqm"}


def test_cross_field_rules(features):
    features.update(bedrooms=2, bathrooms=8)
    with pytest.raises(ValidationError) as info:
        PropertyValidator().validate_features(features)
    assert "bathrooms" in info.value.errors

    features.update(bedrooms=6, bathrooms=6, size_sqm=40)
    with pytest.raises(ValidationError) as info:
        PropertyValidator().validate_features(features)
    assert "size_sqm" in info.value.errors


def test_validate_listing(listing):
    assert PropertyValidator().validate_listing(listing)["price"] == 180_000_000
    with pytest.raises(ValidationError) as info:
        PropertyValidator().validate_listing({"title": " ", "price": -5})
    assert set(info.value.errors) == {"title", "price"}


def test_title_length_limit(listing):
    listing["title"] = "x" * 121
    with pytest.raises(ValidationError):
        PropertyValidator().validate_listing(listing)
