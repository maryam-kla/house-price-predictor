"""Input validation for property features and listings.

Every value that enters the system (web forms, JSON API, CSV imports) passes
through :class:`PropertyValidator`, which converts values to the right type
and collects every problem into a single :class:`ValidationError`.
"""

from __future__ import annotations

from typing import Any

from house_price.config import (
    BOOLEAN_FIELDS,
    LIMITS,
    LOCATIONS,
    PROPERTY_TYPES,
)
from house_price.exceptions import ValidationError

TRUE_VALUES = {"1", "true", "yes", "on", "y"}
FALSE_VALUES = {"0", "false", "no", "off", "n", ""}

INTEGER_FIELDS = ["bedrooms", "bathrooms", "year_built", "parking_spaces"]
FLOAT_FIELDS = ["size_sqm"]


def to_bool(value: Any) -> bool:
    """Convert common truthy/falsy representations to ``bool``.

    Raises ``ValueError`` for anything that is not clearly true or false.
    """
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    text = str(value).strip().lower()
    if text in TRUE_VALUES:
        return True
    if text in FALSE_VALUES:
        return False
    raise ValueError(f"cannot interpret {value!r} as yes/no")


def to_number(value: Any, integer: bool = False) -> float | int:
    """Convert ``value`` to a number, accepting strings with commas.

    Raises ``ValueError`` if the value is empty or not numeric.
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError("is required")
    if isinstance(value, bool):
        raise ValueError("must be a number")
    try:
        number = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        raise ValueError("must be a number") from None
    if number != number or number in (float("inf"), float("-inf")):  # NaN / inf
        raise ValueError("must be a finite number")
    if integer:
        if not number.is_integer():
            raise ValueError("must be a whole number")
        return int(number)
    return number


def check_range(field: str, value: float) -> None:
    """Raise ``ValueError`` if ``value`` is outside the configured limits."""
    low, high = LIMITS[field]
    if not low <= value <= high:
        raise ValueError(f"must be between {low:,g} and {high:,g}")


def match_choice(value: Any, choices: list[str]) -> str:
    """Return the choice matching ``value`` case-insensitively."""
    text = str(value or "").strip()
    if not text:
        raise ValueError("is required")
    for choice in choices:
        if choice.lower() == text.lower():
            return choice
    raise ValueError(f"must be one of: {', '.join(choices)}")


class PropertyValidator:
    """Validates and cleans property data.

    Methods return a new dict with converted values, or raise
    :class:`ValidationError` listing every invalid field.
    """

    def validate_features(self, data: dict[str, Any]) -> dict[str, Any]:
        """Validate the model input features of a property."""
        errors: dict[str, str] = {}
        clean: dict[str, Any] = {}

        for field, choices in (("location", LOCATIONS), ("property_type", PROPERTY_TYPES)):
            try:
                clean[field] = match_choice(data.get(field), choices)
            except ValueError as exc:
                errors[field] = str(exc)

        for field in INTEGER_FIELDS + FLOAT_FIELDS:
            raw = data.get(field)
            if field == "parking_spaces" and (raw is None or raw == ""):
                raw = 0
            try:
                number = to_number(raw, integer=field in INTEGER_FIELDS)
                check_range(field, number)
                clean[field] = number
            except ValueError as exc:
                errors[field] = str(exc)

        for field in BOOLEAN_FIELDS:
            try:
                clean[field] = int(to_bool(data.get(field)))
            except ValueError as exc:
                errors[field] = str(exc)

        if "bedrooms" in clean and "bathrooms" in clean:
            if clean["bathrooms"] > clean["bedrooms"] + 3:
                errors["bathrooms"] = "cannot exceed bedrooms by more than 3"
        if "bedrooms" in clean and "size_sqm" in clean:
            if clean["size_sqm"] / clean["bedrooms"] < 10:
                errors["size_sqm"] = "is too small for that many bedrooms (min 10 sqm per bedroom)"

        if errors:
            raise ValidationError(errors)
        return clean

    def validate_listing(self, data: dict[str, Any]) -> dict[str, Any]:
        """Validate the listing-only fields: title and asking price."""
        errors: dict[str, str] = {}
        clean: dict[str, Any] = {}

        title = str(data.get("title") or "").strip()
        if not title:
            errors["title"] = "is required"
        elif len(title) > 120:
            errors["title"] = "must be 120 characters or fewer"
        else:
            clean["title"] = title

        try:
            price = to_number(data.get("price"))
            check_range("price", price)
            clean["price"] = price
        except ValueError as exc:
            errors["price"] = str(exc)

        if errors:
            raise ValidationError(errors)
        return clean

    def validate_property(self, data: dict[str, Any]) -> dict[str, Any]:
        """Validate a full property listing (features plus listing fields)."""
        errors: dict[str, str] = {}
        clean: dict[str, Any] = {}
        for method in (self.validate_features, self.validate_listing):
            try:
                clean.update(method(data))
            except ValidationError as exc:
                errors.update(exc.errors)
        if errors:
            raise ValidationError(errors)
        return clean
