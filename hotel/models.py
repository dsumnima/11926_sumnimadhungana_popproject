"""Domain classes demonstrating OOP: abstraction, inheritance,
encapsulation and polymorphism."""
from abc import ABC, abstractmethod
from decimal import Decimal, InvalidOperation

from .errors import ValidationError


class Room(ABC):
    """ABSTRACTION: a generic room. Cannot be created directly - only its
    subclasses (SingleRoom, DoubleRoom, Suite) can."""

    TYPE = ""

    def __init__(self, number: str, price, capacity: int):
        self._number = number          # ENCAPSULATION: "private" by convention
        self._capacity = capacity
        self._price = Decimal("0")
        self.price = price             # goes through the validating setter

    # --- encapsulated attributes exposed through properties ---
    @property
    def number(self) -> str:
        return self._number

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def price(self) -> Decimal:
        return self._price

    @price.setter
    def price(self, value) -> None:
        try:
            value = Decimal(str(value))
        except InvalidOperation:
            raise ValidationError("Price must be a number.")
        if not value.is_finite() or not Decimal("1") <= value <= Decimal("10000"):
            raise ValidationError("Price must be between 1 and 10000.")
        self._price = value.quantize(Decimal("0.01"))

    @property
    def room_type(self) -> str:
        return self.TYPE

    @abstractmethod
    def amenities(self) -> tuple:
        """Each subclass MUST provide its own amenity list."""

    def describe(self) -> str:
        return (f"Room {self._number}  {self.TYPE:<7} cap {self._capacity}  "
                f"{self._price}/night  [{', '.join(self.amenities())}]")

    def to_dict(self) -> dict:
        return {"number": self._number, "type": self.TYPE,
                "price": str(self._price), "capacity": self._capacity}

    def __str__(self) -> str:
        return self.describe()


class SingleRoom(Room):                 # INHERITANCE
    TYPE = "single"

    def amenities(self) -> tuple:       # POLYMORPHISM: same method, own behaviour
        return ("1 single bed", "Wi-Fi")


class DoubleRoom(Room):
    TYPE = "double"

    def amenities(self) -> tuple:
        return ("1 double bed", "Wi-Fi", "TV")


class Suite(Room):
    TYPE = "suite"

    def amenities(self) -> tuple:
        return ("King bed", "Wi-Fi", "TV", "Mini-bar", "Living area")

    def describe(self) -> str:          # POLYMORPHISM: overrides parent method
        return super().describe() + "  * premium *"


ROOM_CLASSES = {"single": SingleRoom, "double": DoubleRoom, "suite": Suite}


def room_from_dict(d: dict) -> Room:
    """Factory: pick the right subclass from stored data."""
    return ROOM_CLASSES[d["type"]](d["number"], d["price"], d["capacity"])
