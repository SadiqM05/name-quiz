"""The Resident class: one person living on the floor."""


class Resident:
    """One resident on the floor: their name and room number.

    The details are stored privately and can be read but not changed,
    so the rest of the program can't accidentally alter someone's info.
    """

    def __init__(self, first_name: str, last_name: str, room_number: str) -> None:
        self._first_name = first_name.strip()
        self._last_name = last_name.strip()
        self._room_number = room_number.strip()

    @property
    def first_name(self) -> str:
        return self._first_name

    @property
    def last_name(self) -> str:
        return self._last_name

    @property
    def room_number(self) -> str:
        return self._room_number

    def full_name(self) -> str:
        """Return the resident's first and last name, e.g. "Jordan Lee"."""
        return f"{self._first_name} {self._last_name}"

    def __repr__(self) -> str:
        return f"Resident({self.full_name()!r}, room {self._room_number})"
