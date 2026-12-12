"""Domain objects: properties and saved predictions.

These classes use encapsulation: attributes are stored privately and exposed
through read-only properties, and every instance is validated when it is
created, so an invalid object can never exist.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from house_price.config import FEATURES
from house_price.validation import PropertyValidator


class PropertyFeatures:
    """The features of a property used to predict its price."""

    _validator = PropertyValidator()

    def __init__(
        self,
        location: str,
        property_type: str,
        bedrooms: int,
        bathrooms: int,
        size_sqm: float,
        year_built: int,
        parking_spaces: int = 0,
        furnished: bool = False,
        has_pool: bool = False,
        has_security: bool = False,
    ) -> None:
        clean = self._validator.validate_features(
            {
                "location": location,
                "property_type": property_type,
                "bedrooms": bedrooms,
                "bathrooms": bathrooms,
                "size_sqm": size_sqm,
                "year_built": year_built,
                "parking_spaces": parking_spaces,
                "furnished": furnished,
                "has_pool": has_pool,
                "has_security": has_security,
            }
        )
        self._data: dict[str, Any] = clean

    # Read-only accessors -------------------------------------------------
    @property
    def location(self) -> str:
        return self._data["location"]

    @property
    def property_type(self) -> str:
        return self._data["property_type"]

    @property
    def bedrooms(self) -> int:
        return self._data["bedrooms"]

    @property
    def bathrooms(self) -> int:
        return self._data["bathrooms"]

    @property
    def size_sqm(self) -> float:
        return self._data["size_sqm"]

    @property
    def year_built(self) -> int:
        return self._data["year_built"]

    @property
    def parking_spaces(self) -> int:
        return self._data["parking_spaces"]

    @property
    def furnished(self) -> bool:
        return bool(self._data["furnished"])

    @property
    def has_pool(self) -> bool:
        return bool(self._data["has_pool"])

    @property
    def has_security(self) -> bool:
        return bool(self._data["has_security"])

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PropertyFeatures":
        """Build an instance from a dict (e.g. a web form or JSON body)."""
        clean = cls._validator.validate_features(data)
        return cls(**clean)

    def to_dict(self) -> dict[str, Any]:
        """Return the features as a plain dict in model column order."""
        return {name: self._data[name] for name in FEATURES}

    def __repr__(self) -> str:
        return (
            f"PropertyFeatures({self.bedrooms}-bed {self.property_type} in "
            f"{self.location}, {self.size_sqm:g} sqm)"
        )


class Property(PropertyFeatures):
    """A property listing stored in the database.

    Inherits all features from :class:`PropertyFeatures` and adds a title,
    an asking price and database metadata.
    """

    def __init__(
        self,
        title: str,
        price: float,
        property_id: int | None = None,
        created_at: str | None = None,
        **features: Any,
    ) -> None:
        clean = self._validator.validate_listing({"title": title, "price": price})
        super().__init__(**features)
        self._title: str = clean["title"]
        self._price: float = clean["price"]
        self._id = property_id
        self._created_at = created_at or datetime.now().isoformat(timespec="seconds")

    @property
    def id(self) -> int | None:
        return self._id

    @property
    def title(self) -> str:
        return self._title

    @property
    def price(self) -> float:
        return self._price

    @property
    def created_at(self) -> str:
        return self._created_at

    @property
    def price_per_sqm(self) -> float:
        """Asking price divided by floor area."""
        return self._price / self.size_sqm

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Property":
        clean = cls._validator.validate_property(data)  # reports all errors at once
        title, price = clean.pop("title"), clean.pop("price")
        features = clean
        return cls(
            title=title,
            price=price,
            property_id=data.get("id"),
            created_at=data.get("created_at"),
            **features,
        )

    def to_dict(self) -> dict[str, Any]:
        data = {"id": self._id, "title": self._title}
        data.update(super().to_dict())
        data.update({"price": self._price, "created_at": self._created_at})
        return data

    def __repr__(self) -> str:
        return f"Property(id={self._id}, title={self._title!r}, price={self._price:,.0f})"
