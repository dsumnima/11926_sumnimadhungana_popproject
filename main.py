"""Hotel Reservation System - command line interface.
Run:  python main.py
"""
import getpass
import logging
import os
import sys
from datetime import date

from hotel.errors import HotelError
from hotel.models import room_from_dict
from hotel.security import AuthManager
from hotel.service import HotelService
from hotel.storage import JsonStore
from hotel import validation as v

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE, "data", "hotel_data.json")
LOG_FILE = os.path.join(BASE, "data", "hotel.log")


def ask(prompt: str) -> str:
    return input(prompt).strip()


def ask_password(prompt: str) -> str:
    """Hide the password in a real terminal; some IDE consoles cannot do
    that and appear frozen, so fall back to normal (visible) input there."""
    if sys.stdin is None or not sys.stdin.isatty():
        print("(Warning: this console cannot hide typing; password will be visible.)")
        return input(prompt)
    print("(Typing is hidden: nothing will appear. Type it and press Enter.)")
    return getpass.getpass(prompt)


def show_reservation(r: dict) -> None:
    print(f"  #{r['id']:<4} {r['guest']:<20} room {r['room']}  "
          f"{r['check_in']} -> {r['check_out']}  {r['status']:<11} total {r['total']}")


def show_bill(bill: dict) -> None:
    print(f"  Subtotal: {bill['subtotal']}\n  Discount: -{bill['discount']}\n"
          f"  VAT 13%:  {bill['vat']}\n  TOTAL:    {bill['total']}")


# ---------------- menu actions ----------------
def do_search(svc):
    ci = v.parse_date(ask("Check-in (YYYY-MM-DD): "))
    co = v.parse_date(ask("Check-out (YYYY-MM-DD): "))
    v.validate_stay(ci, co, date.today())
    guests = v.validate_guests(ask("Guests: "))
    t = ask("Room type (single/double/suite, blank = any): ")
    rooms = svc.search_available(ci, co, guests, v.validate_room_type(t) if t else None)
    if not rooms:
        print("No rooms available for those criteria.")
    for r in rooms:
        print(" ", room_from_dict(r).describe())


def do_book(svc):
    name = ask("Guest name: ")
    phone = ask("Phone: ")
    email = ask("Email: ")
    ci = v.parse_date(ask("Check-in (YYYY-MM-DD): "))
    co = v.parse_date(ask("Check-out (YYYY-MM-DD): "))
    guests = ask("Guests: ")
    room = ask("Room number: ")
    res = svc.book(name, phone, email, room, ci, co, guests)
    print(f"Booking confirmed! Reservation ID: {res['id']}, total {res['total']}")


def do_cancel(svc):
    fee = svc.cancel(ask("Reservation ID: "))
    print(f"Cancelled. Cancellation fee: {fee}")


def do_checkin(svc):
    svc.check_in(ask("Reservation ID: "))
    print("Guest checked in.")


def do_checkout(svc):
    rid = ask("Reservation ID: ")
    svc.check_out(rid)
    print("Guest checked out. Final bill:")
    show_bill(svc.bill_for(rid))


def do_find(svc):
    found = svc.find_by_guest(ask("Guest name contains: "))
    print("No matches." if not found else "")
    for r in found:
        show_reservation(r)


def do_list(svc):
    for r in svc.data["reservations"]:
        show_reservation(r)
    if not svc.data["reservations"]:
        print("No reservations yet.")


def do_rooms(svc):
    for r in svc.data["rooms"]:
        print(" ", room_from_dict(r).describe())


def do_add_room(svc):
    svc.add_room(ask("Room number: "), ask("Type: "), ask("Price: "), ask("Capacity: "))
    print("Room added.")


def do_occupancy(svc):
    d = v.parse_date(ask("Date (YYYY-MM-DD): "))
    rep = svc.occupancy_report(d)
    print(f"  {rep['date']}: {len(rep['occupied'])}/{rep['total_rooms']} rooms "
          f"occupied ({rep['percent']}%) {rep['occupied']}")


def do_add_staff(svc):
    AuthManager(svc.data).create_user(ask("New staff username: "),
                                      ask_password("New staff password: "), "staff")
    svc.save()
    print("Staff account created.")


MENU = [
    ("Search available rooms", do_search), ("Make a reservation", do_book),
    ("Cancel a reservation", do_cancel), ("Check in a guest", do_checkin),
    ("Check out a guest (bill)", do_checkout), ("Find reservation by guest", do_find),
    ("List all reservations", do_list), ("View rooms", do_rooms),
    ("Add a room (admin)", do_add_room), ("Occupancy report", do_occupancy),
    ("Add a staff user (admin)", do_add_staff),
]


def login_flow(auth: AuthManager, svc) -> dict:
    if not auth.has_users():
        print("First run: create the administrator account.")
        while True:
            try:
                auth.create_user(ask("Admin username: "),
                                 ask_password("Admin password: "), "admin")
                svc.save()
                break
            except HotelError as e:
                print("Error:", e)
    for _ in range(5):
        try:
            return auth.login(ask("Username: "), ask_password("Password: "))
        except HotelError as e:
            print("Error:", e)
    sys.exit("Too many failed attempts.")


def main():
    logging.basicConfig(filename=LOG_FILE if os.path.isdir(os.path.dirname(LOG_FILE)) else None,
                        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        store = JsonStore(DATA_FILE)
        data = store.load()
        svc = HotelService(data, store)
        auth = AuthManager(data)
    except HotelError as e:
        sys.exit(f"Startup error: {e}")

    print("=== Hotel Reservation System ===")
    try:
        user = login_flow(auth, svc)
    except (EOFError, KeyboardInterrupt):   # Ctrl+D / Ctrl+C while logging in
        print("\nGoodbye.")
        return
    print(f"Welcome, {user['username']} ({user['role']})")

    while True:
        print("\n--- Menu ---")
        for i, (label, _) in enumerate(MENU, 1):
            print(f" {i}. {label}")
        print(" 0. Exit")
        try:
            choice = ask("Choice: ")
        except (EOFError, KeyboardInterrupt):   # Ctrl+D / Ctrl+C at the menu
            print("\nGoodbye.")
            return
        if choice == "0":
            print("Goodbye.")
            return
        if choice not in [str(n) for n in range(1, len(MENU) + 1)]:
            print("Please enter a number from the menu.")
            continue
        label, action = MENU[int(choice) - 1]
        if label.endswith("(admin)") and user["role"] != "admin":
            print("Permission denied: admin only.")
            continue
        try:
            action(svc)
        except HotelError as e:
            print("Error:", e)
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.")


if __name__ == "__main__":
    main()
