"""Tests for the domain classes (encapsulation and inheritance)."""

import pytest

from house_price.entities import Property, PropertyFeatures
from house_price.exceptions import ValidationError


def test_property_features_round_trip(features):
    pf = PropertyFeatures.from_dict(features)
    assert pf.location == "Lekki"
    assert pf.has_security is True
    assert pf.to_dict()["size_sqm"] == 350


def test_attributes_are_read_only(features):
    pf = PropertyFeatures.from_dict(features)
    with pytest.raises(AttributeError):
        pf.bedrooms = 10


def test_invalid_object_cannot_be_created(features):
    features["bedrooms"] = -1
    with pytest.raises(ValidationError):
        PropertyFeatures(**features)


def test_property_inherits_features(listing):
    prop = Property.from_dict(listing)
    assert isinstance(prop, PropertyFeatures)
    assert prop.title == "4-bed duplex with BQ"
    assert prop.price_per_sqm == pytest.approx(180_000_000 / 350)
    data = prop.to_dict()
    assert data["price"] == 180_000_000 and data["location"] == "Lekki"
    assert "Property(" in repr(prop)


def test_property_reports_listing_and_feature_errors_together(listing):
    listing.update(title="", bedrooms="abc")
    with pytest.raises(ValidationError) as info:
        Property.from_dict(listing)
    assert {"title", "bedrooms"} <= set(info.value.errors)
