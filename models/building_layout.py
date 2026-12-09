"""The building's layout: its floors, the 4 RA sections on each floor, and their rooms.

This is the only file that knows room numbers. Everything else asks BuildingLayout.
"""

import random
from dataclasses import dataclass

DOUBLE_SIZE = 2
QUAD_SIZE = 4


def suffix_range(first: int, last: int) -> tuple[str, ...]:
    """Two-digit room suffixes from first to last, e.g. suffix_range(4, 6) -> ("04", "05", "06")."""
    return tuple(f"{room:02d}" for room in range(first, last + 1))


@dataclass(frozen=True)
class Section:
    """One RA's section of a floor: the RA's own room and the resident rooms they look after.

    The same section layout repeats on every floor, so rooms are described by their
    two-digit suffix ("55"), not the full room number ("655").
    """

    number: int
    ra_suffix: str
    resident_suffixes: tuple[str, ...]
    quad_suffixes: frozenset[str]

    def has_room(self, suffix: str) -> bool:
        """True if residents of this section live in this room."""
        return suffix in self.resident_suffixes

    def room_type(self, suffix: str) -> str:
        """Return "quad" for this section's quad rooms, otherwise "double"."""
        if suffix in self.quad_suffixes:
            return "quad"
        return "double"

    def expected_size(self, suffix: str) -> int:
        """How many residents should live in this room: 4 in a quad, 2 in a double."""
        if self.room_type(suffix) == "quad":
            return QUAD_SIZE
        return DOUBLE_SIZE

    @property
    def room_count(self) -> int:
        """How many resident rooms the section has (13)."""
        return len(self.resident_suffixes)

    @property
    def resident_count(self) -> int:
        """How many residents a full section has (30)."""
        return sum(self.expected_size(suffix) for suffix in self.resident_suffixes)


class BuildingLayout:
    """The rules of the building: which room numbers exist, who lives where, and which rooms are quads.

    Room numbers are 3-digit text: the floor digit followed by a 2-digit suffix,
    e.g. "655" is floor 6, room 55. Every floor has the same 4 sections.
    If the building ever changes, only this class needs to be updated.
    """

    FLOORS = range(1, 7)  # floors 1 to 6
    ROOMS_PER_FLOOR = 62  # suffixes 01 to 62 exist on each floor
    SECTIONS = (
        Section(1, ra_suffix="03", resident_suffixes=suffix_range(4, 16),
                quad_suffixes=frozenset({"09", "10"})),
        Section(2, ra_suffix="20", resident_suffixes=("19",) + suffix_range(21, 32),
                quad_suffixes=frozenset({"25", "26"})),
        Section(3, ra_suffix="34", resident_suffixes=("33",) + suffix_range(35, 46),
                quad_suffixes=frozenset({"39", "40"})),
        Section(4, ra_suffix="49", resident_suffixes=suffix_range(50, 62),
                quad_suffixes=frozenset({"55", "56"})),
    )

    # ----- Reading room numbers ------------------------------------------

    @staticmethod
    def normalize_room_number(text: str) -> str:
        """Clean up a typed room number (trim surrounding spaces) so it can be compared."""
        return text.strip()

    @classmethod
    def floor_of(cls, room_number: str) -> int:
        """The floor a room is on, e.g. 6 for "655"."""
        return int(cls.normalize_room_number(room_number)[0])

    @classmethod
    def suffix_of(cls, room_number: str) -> str:
        """The last two digits of a room number, e.g. "55" for "655"."""
        return cls.normalize_room_number(room_number)[1:]

    @classmethod
    def room_number(cls, floor: int, suffix: str) -> str:
        """Build a room number from its parts, e.g. (6, "55") -> "655"."""
        return f"{floor}{suffix}"

    # ----- Checking room numbers -----------------------------------------

    @classmethod
    def exists(cls, room_number: str) -> bool:
        """True if the building has a room with this number: floor 1-6, suffix 01-62."""
        room_number = cls.normalize_room_number(room_number)
        if len(room_number) != 3 or not room_number.isdigit():
            return False
        suffix = int(cls.suffix_of(room_number))
        return cls.floor_of(room_number) in cls.FLOORS and 1 <= suffix <= cls.ROOMS_PER_FLOOR

    @classmethod
    def is_ra_room(cls, room_number: str) -> bool:
        """True if an RA lives in this room (x03, x20, x34, x49)."""
        if not cls.exists(room_number):
            return False
        suffix = cls.suffix_of(room_number)
        return any(section.ra_suffix == suffix for section in cls.SECTIONS)

    @classmethod
    def section_of(cls, room_number: str) -> Section | None:
        """The section a resident room belongs to, or None if residents don't live there."""
        if not cls.exists(room_number):
            return None
        suffix = cls.suffix_of(room_number)
        for section in cls.SECTIONS:
            if section.has_room(suffix):
                return section
        return None

    @classmethod
    def is_resident_room(cls, room_number: str) -> bool:
        """True if residents live in this room."""
        return cls.section_of(room_number) is not None

    @classmethod
    def room_problem(cls, room_number: str) -> str | None:
        """Explain in plain English why residents can't live in this room, or None if they can."""
        room_number = cls.normalize_room_number(room_number)
        if not cls.exists(room_number):
            return (
                f'"{room_number}" is not a room number in this building '
                f"(floors {cls.FLOORS[0]}-{cls.FLOORS[-1]}, rooms 01-{cls.ROOMS_PER_FLOOR})"
            )
        if cls.is_ra_room(room_number):
            return f"room {room_number} is an RA room, not a resident room"
        if not cls.is_resident_room(room_number):
            return f"room {room_number} is not a resident room (it isn't part of any RA section)"
        return None

    # ----- Room facts ----------------------------------------------------

    @classmethod
    def room_type(cls, room_number: str) -> str:
        """Return "quad" or "double" for a resident room."""
        return cls._section_for(room_number).room_type(cls.suffix_of(room_number))

    @classmethod
    def expected_size(cls, room_number: str) -> int:
        """How many residents should live in this room: 4 in a quad, 2 in a double."""
        return cls._section_for(room_number).expected_size(cls.suffix_of(room_number))

    @classmethod
    def section_rooms(cls, floor: int, section: Section) -> list[str]:
        """Every resident room in one section of one floor, e.g. "650" to "662"."""
        return [cls.room_number(floor, suffix) for suffix in section.resident_suffixes]

    # ----- Quiz helpers --------------------------------------------------

    @classmethod
    def wrong_room_options(
        cls, correct_room: str, count: int, rng: random.Random | None = None
    ) -> list[str]:
        """Pick believable wrong answers for a room question.

        Uses other rooms from the same section first, then other sections on the
        same floor if more are needed. Never an RA room, never the correct room.
        """
        rng = rng or random.Random()
        correct_room = cls.normalize_room_number(correct_room)
        floor = cls.floor_of(correct_room)
        own_section = cls._section_for(correct_room)

        same_section = [room for room in cls.section_rooms(floor, own_section) if room != correct_room]
        other_sections = [
            room
            for section in cls.SECTIONS if section is not own_section
            for room in cls.section_rooms(floor, section)
        ]
        rng.shuffle(same_section)
        rng.shuffle(other_sections)
        return (same_section + other_sections)[:count]

    @classmethod
    def _section_for(cls, room_number: str) -> Section:
        """The section of a resident room; raises a clear error for any other room."""
        section = cls.section_of(room_number)
        if section is None:
            raise ValueError(cls.room_problem(room_number))
        return section
