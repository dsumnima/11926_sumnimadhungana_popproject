"""Input validation. Every value typed by a user passes through here
(allow-list approach: accept only what is known to be valid)."""
import re
from datetime import date, datetime

from .errors import ValidationError

NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'\-]{1,49}$")
PHONE_RE = re.compile(r"^\+?\d{7,15}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
USER_RE = re.compile(r"^[a-z0-9_]{3,20}$")
ROOM_NO_RE = re.compile(r"^[0-9]{3,4}$")
ROOM_TYPES = ("single", "double", "suite")
MAX_GUESTS = 6
MAX_STAY_NIGHTS = 30


def parse_date(text: str) -> date:
    """Parse YYYY-MM-DD strictly."""
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d").date()
    except (ValueError, AttributeError):
        raise ValidationError("Date must be in YYYY-MM-DD format (e.g. 2027-01-20).")


def validate_stay(check_in: date, check_out: date, today: date) -> None:
    if check_in < today:
        raise ValidationError("Check-in date cannot be in the past.")
    if check_out <= check_in:
        raise ValidationError("Check-out must be after check-in.")
    if (check_out - check_in).days > MAX_STAY_NIGHTS:
        raise ValidationError(f"Maximum stay is {MAX_STAY_NIGHTS} nights.")


def validate_name(text: str) -> str:
    text = text.strip()
    if not NAME_RE.match(text):
        raise ValidationError("Name must be 2-50 letters (spaces, . ' - allowed).")
    return text


def validate_phone(text: str) -> str:
    text = text.strip().replace(" ", "")
    if not PHONE_RE.match(text):
        raise ValidationError("Phone must be 7-15 digits, optional leading +.")
    return text


def validate_email(text: str) -> str:
    text = text.strip()
    if len(text) > 100 or not EMAIL_RE.match(text):
        raise ValidationError("Invalid email address.")
    return text


def validate_guests(value) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValidationError("Number of guests must be a whole number.")
    if not 1 <= n <= MAX_GUESTS:
        raise ValidationError(f"Guests must be between 1 and {MAX_GUESTS}.")
    return n


def validate_room_type(text: str) -> str:
    text = text.strip().lower()
    if text not in ROOM_TYPES:
        raise ValidationError(f"Room type must be one of: {', '.join(ROOM_TYPES)}.")
    return text


def validate_room_number(text: str) -> str:
    text = text.strip()
    if not ROOM_NO_RE.match(text):
        raise ValidationError("Room number must be 3-4 digits.")
    return text


def validate_username(text: str) -> str:
    text = text.strip().lower()
    if not USER_RE.match(text):
        raise ValidationError("Username: 3-20 chars, a-z, 0-9 and _ only.")
    return text


def validate_password_strength(pw: str) -> None:
    if (len(pw) < 8 or not re.search(r"[a-z]", pw)
            or not re.search(r"[A-Z]", pw) or not re.search(r"\d", pw)):
        raise ValidationError(
            "Password needs 8+ chars with upper-case, lower-case and a digit.")
