"""Custom exceptions so the UI can show friendly messages."""


class HotelError(Exception):
    """Base class for all expected application errors."""


class ValidationError(HotelError):
    """User input failed validation."""


class BookingError(HotelError):
    """A booking rule was broken (room taken, wrong status, ...)."""


class AuthError(HotelError):
    """Login / permission problem."""


class StorageError(HotelError):
    """Data file could not be read or written."""
