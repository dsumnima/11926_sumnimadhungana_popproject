"""Business logic: rooms, availability, bookings, cancellation, billing."""
import logging
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from .errors import BookingError, ValidationError
from . import validation as v

log = logging.getLogger("hotel")

VAT_RATE = Decimal("0.13")            # Nepal VAT
LONG_STAY_NIGHTS = 5
LONG_STAY_DISCOUNT = Decimal("0.10")  # 10% off for 5+ nights
LATE_CANCEL_DAYS = 2                  # cancel < 2 days before = 1 night fee

ACTIVE = ("confirmed", "checked_in")  # statuses that block a room

DEFAULT_ROOMS = [
    ("101", "single", "50.00", 1), ("102", "single", "50.00", 1),
    ("201", "double", "80.00", 2), ("202", "double", "80.00", 2),
    ("203", "double", "85.00", 3), ("301", "suite", "150.00", 4),
    ("302", "suite", "180.00", 6),
]


def money(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_bill(price: Decimal, nights: int) -> dict:
    subtotal = money(price * nights)
    discount = money(subtotal * LONG_STAY_DISCOUNT) if nights >= LONG_STAY_NIGHTS else Decimal("0.00")
    taxable = subtotal - discount
    vat = money(taxable * VAT_RATE)
    return {"subtotal": subtotal, "discount": discount, "vat": vat,
            "total": money(taxable + vat)}


class HotelService:
    def __init__(self, data: dict, store):
        self.data = data
        self.store = store
        if not self.data["rooms"]:
            for no, typ, price, cap in DEFAULT_ROOMS:
                self.data["rooms"].append(
                    {"number": no, "type": typ, "price": price, "capacity": cap})
            self.save()

    def save(self):
        self.store.save(self.data)

    # ---------- rooms ----------
    def get_room(self, number: str) -> dict:
        for r in self.data["rooms"]:
            if r["number"] == number:
                return r
        raise BookingError(f"Room {number} does not exist.")

    def add_room(self, number, rtype, price, capacity) -> dict:
        number = v.validate_room_number(number)
        rtype = v.validate_room_type(rtype)
        try:
            price = Decimal(str(price))
        except Exception:
            raise ValidationError("Price must be a number.")
        if not price.is_finite() or not Decimal("1") <= price <= Decimal("10000"):
            raise ValidationError("Price must be between 1 and 10000.")
        capacity = v.validate_guests(capacity)
        if any(r["number"] == number for r in self.data["rooms"]):
            raise BookingError(f"Room {number} already exists.")
        room = {"number": number, "type": rtype,
                "price": str(money(price)), "capacity": capacity}
        self.data["rooms"].append(room)
        self.save()
        log.info("Room added: %s", number)
        return room

    # ---------- availability ----------
    @staticmethod
    def stay_dates(res: dict) -> tuple:
        """Return a (check_in, check_out) TUPLE of date objects."""
        return date.fromisoformat(res["check_in"]), date.fromisoformat(res["check_out"])

    def booked_rooms(self, ci: date, co: date) -> set:
        """Return the SET of room numbers already taken in [ci, co)."""
        taken = set()
        for res in self.data["reservations"]:
            if res["status"] in ACTIVE:
                r_in, r_out = self.stay_dates(res)
                if ci < r_out and co > r_in:     # date ranges overlap
                    taken.add(res["room"])
        return taken

    def is_available(self, room_no: str, ci: date, co: date, ignore_id=None) -> bool:
        for res in self.data["reservations"]:
            if res["room"] != room_no or res["status"] not in ACTIVE:
                continue
            if ignore_id is not None and res["id"] == ignore_id:
                continue
            r_in, r_out = self.stay_dates(res)
            if ci < r_out and co > r_in:     # date ranges overlap
                return False
        return True

    def rooms_by_type(self) -> dict:
        """Return a DICTIONARY: room type -> LIST of room numbers."""
        groups = {}
        for room in self.data["rooms"]:
            groups.setdefault(room["type"], []).append(room["number"])
        return groups

    def search_available(self, ci: date, co: date, guests: int, rtype: str = None) -> list:
        results = []
        taken = self.booked_rooms(ci, co)            # set -> fast membership test
        for room in self.data["rooms"]:
            if room["capacity"] < guests:
                continue
            if rtype and room["type"] != rtype:
                continue
            if room["number"] not in taken:
                results.append(room)
        return sorted(results, key=lambda r: Decimal(r["price"]))

    # ---------- reservations ----------
    def book(self, name, phone, email, room_no, ci: date, co: date,
             guests, today: date = None) -> dict:
        today = today or date.today()
        name, phone, email = v.validate_name(name), v.validate_phone(phone), v.validate_email(email)
        guests = v.validate_guests(guests)
        v.validate_stay(ci, co, today)
        room = self.get_room(room_no)
        if guests > room["capacity"]:
            raise BookingError(f"Room {room_no} holds at most {room['capacity']} guests.")
        if not self.is_available(room_no, ci, co):
            raise BookingError(f"Room {room_no} is not available for those dates.")
        nights = (co - ci).days
        bill = calculate_bill(Decimal(room["price"]), nights)
        res = {"id": self.data["next_id"], "guest": name, "phone": phone,
               "email": email, "room": room_no, "check_in": ci.isoformat(),
               "check_out": co.isoformat(), "guests": guests,
               "status": "confirmed", "total": str(bill["total"])}
        self.data["next_id"] += 1
        self.data["reservations"].append(res)
        self.save()
        log.info("Booking %s created for room %s", res["id"], room_no)
        return res

    def get_reservation(self, rid) -> dict:
        try:
            rid = int(rid)
        except (TypeError, ValueError):
            raise ValidationError("Reservation ID must be a number.")
        for res in self.data["reservations"]:
            if res["id"] == rid:
                return res
        raise BookingError(f"Reservation {rid} not found.")

    def find_by_guest(self, text: str) -> list:
        text = text.strip().lower()
        return [r for r in self.data["reservations"] if text in r["guest"].lower()]

    def cancel(self, rid, today: date = None) -> Decimal:
        """Cancel a confirmed booking. Returns the cancellation fee."""
        today = today or date.today()
        res = self.get_reservation(rid)
        if res["status"] != "confirmed":
            raise BookingError(f"Only confirmed bookings can be cancelled (status: {res['status']}).")
        days_left = (date.fromisoformat(res["check_in"]) - today).days
        fee = Decimal("0.00")
        if days_left < LATE_CANCEL_DAYS:
            fee = money(Decimal(self.get_room(res["room"])["price"]))   # 1 night
        res["status"] = "cancelled"
        self.save()
        log.info("Booking %s cancelled, fee %s", res["id"], fee)
        return fee

    def check_in(self, rid, today: date = None) -> dict:
        today = today or date.today()
        res = self.get_reservation(rid)
        if res["status"] != "confirmed":
            raise BookingError(f"Cannot check in a '{res['status']}' booking.")
        r_in, r_out = date.fromisoformat(res["check_in"]), date.fromisoformat(res["check_out"])
        if not r_in <= today < r_out:
            raise BookingError("Check-in is only possible during the booked dates.")
        res["status"] = "checked_in"
        self.save()
        log.info("Booking %s checked in", res["id"])
        return res

    def check_out(self, rid) -> dict:
        res = self.get_reservation(rid)
        if res["status"] != "checked_in":
            raise BookingError(f"Cannot check out a '{res['status']}' booking.")
        res["status"] = "checked_out"
        self.save()
        log.info("Booking %s checked out", res["id"])
        return res

    def bill_for(self, rid) -> dict:
        res = self.get_reservation(rid)
        nights = (date.fromisoformat(res["check_out"]) - date.fromisoformat(res["check_in"])).days
        return calculate_bill(Decimal(self.get_room(res["room"])["price"]), nights)

    def occupancy_report(self, on: date) -> dict:
        occupied = [r["room"] for r in self.data["reservations"]
                    if r["status"] in ACTIVE
                    and date.fromisoformat(r["check_in"]) <= on < date.fromisoformat(r["check_out"])]
        total = len(self.data["rooms"])
        pct = (len(set(occupied)) / total * 100) if total else 0.0
        return {"date": on.isoformat(), "occupied": sorted(set(occupied)),
                "total_rooms": total, "percent": round(pct, 1)}
