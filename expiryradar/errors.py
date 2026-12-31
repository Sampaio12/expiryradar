"""Domain errors for ExpiryRadar."""


class ExpiryRadarError(Exception):
    """Base error raised for user-facing failures."""


class ValidationError(ExpiryRadarError):
    """Raised when user input fails validation."""


class NotFoundError(ExpiryRadarError):
    """Raised when an item id does not exist."""


class StorageError(ExpiryRadarError):
    """Raised when the data file cannot be read or written safely."""
