"""Custom exception hierarchy for the House Price Prediction System."""


class HousePriceError(Exception):
    """Base class for every error raised by this application."""


class ValidationError(HousePriceError):
    """Raised when user input fails validation.

    ``errors`` maps each invalid field name to a human-readable message.
    """

    def __init__(self, errors: dict[str, str]):
        self.errors = errors
        message = "; ".join(f"{field}: {msg}" for field, msg in errors.items())
        super().__init__(message or "Invalid input")


class DatabaseError(HousePriceError):
    """Raised when a database operation fails."""


class RecordNotFoundError(DatabaseError):
    """Raised when a requested record does not exist."""


class ModelNotTrainedError(HousePriceError):
    """Raised when a prediction is requested before the model is trained."""


class DataLoadError(HousePriceError):
    """Raised when a dataset file is missing, unreadable or malformed."""
