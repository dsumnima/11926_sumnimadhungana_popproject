"""JSON file persistence with atomic writes (no pickle/eval -> safe to load)."""
import json
import os
import tempfile
from abc import ABC, abstractmethod

from .errors import StorageError

DEFAULT_DATA = {"next_id": 1, "rooms": [], "reservations": [], "users": {}}


class DataStore(ABC):
    """ABSTRACTION: any storage back-end must offer load() and save().
    (A SQLite store could replace JsonStore without changing the service.)"""

    @abstractmethod
    def load(self) -> dict: ...

    @abstractmethod
    def save(self, data: dict) -> None: ...


class JsonStore(DataStore):             # INHERITANCE
    def __init__(self, path: str):
        self.path = path

    def load(self) -> dict:
        if not os.path.exists(self.path):
            return json.loads(json.dumps(DEFAULT_DATA))  # deep copy
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (json.JSONDecodeError, OSError) as exc:
            raise StorageError(f"Cannot read data file '{self.path}': {exc}")
        if not isinstance(data, dict):
            raise StorageError("Data file has the wrong structure - possibly corrupt.")
        for key in DEFAULT_DATA:
            if key not in data:
                raise StorageError(f"Data file is missing '{key}' - possibly corrupt.")
        return data

    def save(self, data: dict) -> None:
        """Write to a temp file then rename, so a crash never half-writes data."""
        folder = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(folder, exist_ok=True)
        try:
            fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2)
            os.replace(tmp, self.path)
        except OSError as exc:
            raise StorageError(f"Cannot save data: {exc}")