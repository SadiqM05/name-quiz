"""The Room class: one room in the building and the residents who live in it."""

from models.building_layout import BuildingLayout
from models.resident import Resident


class Room:
    """One resident room and the people who live in it.

    The building layout decides from the room number whether it is a double or a quad,
    and the room can then check whether the right number of people live there.
    """

    def __init__(self, room_number: str) -> None:
        room_number = BuildingLayout.normalize_room_number(room_number)
        problem = BuildingLayout.room_problem(room_number)
        if problem is not None:
            raise ValueError(problem)
        self._room_number = room_number
        self._residents: list[Resident] = []

    @property
    def room_number(self) -> str:
        return self._room_number

    @property
    def residents(self) -> list[Resident]:
        """A copy of the residents list, so callers can't change the room by accident."""
        return list(self._residents)

    @property
    def room_type(self) -> str:
        """Return "quad" or "double", worked out from the room number."""
        return BuildingLayout.room_type(self._room_number)

    @property
    def expected_size(self) -> int:
        """How many residents should live here: 4 for a quad, 2 for a double."""
        return BuildingLayout.expected_size(self._room_number)

    def has_correct_size(self) -> bool:
        """True if the number of residents matches the room type."""
        return len(self._residents) == self.expected_size

    def add_resident(self, resident: Resident) -> None:
        """Move a resident into this room."""
        self._residents.append(resident)

    def __len__(self) -> int:
        return len(self._residents)

    def __repr__(self) -> str:
        return f"Room({self._room_number!r}, {self.room_type}, {len(self)} residents)"
