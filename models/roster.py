"""The Roster class: loads one RA's section from a CSV file and checks the data."""

import csv
from collections import Counter
from pathlib import Path

from models.building_layout import BuildingLayout, Section
from models.resident import Resident
from models.room import Room

REQUIRED_COLUMNS = ("first_name", "last_name", "room_number")


class Roster:
    """One RA's section of residents, loaded from a CSV file and organized into rooms.

    While loading, the roster checks the data against the building's layout and collects
    plain-English warnings (rooms that aren't resident rooms, wrong room sizes, residents
    from another section, missing rooms or details) instead of crashing, so the RA can
    see exactly what to fix.
    """

    def __init__(self, csv_path: str | Path) -> None:
        self._residents: list[Resident] = []
        self._rooms: dict[str, Room] = {}
        self._warnings: list[str] = []
        self._load(Path(csv_path))
        self._floor, self._section = self._find_home_section()
        self._validate()

    # ----- Public helpers -------------------------------------------------

    @property
    def residents(self) -> list[Resident]:
        """All residents, in the order they appear in the CSV."""
        return list(self._residents)

    @property
    def rooms(self) -> list[Room]:
        """All rooms, sorted by room number."""
        return [self._rooms[number] for number in sorted(self._rooms)]

    @property
    def floor(self) -> int | None:
        """The floor this section is on (where most residents live), or None if the roster is empty."""
        return self._floor

    @property
    def section(self) -> Section | None:
        """The RA section this roster covers (where most residents live), or None if empty."""
        return self._section

    @property
    def warnings(self) -> list[str]:
        """Problems found in the CSV. An empty list means the data looks good."""
        return list(self._warnings)

    def get_room(self, room_number: str) -> Room | None:
        """Return the room with this number, or None if there is no such room."""
        return self._rooms.get(BuildingLayout.normalize_room_number(room_number))

    def roommates_of(self, resident: Resident) -> list[Resident]:
        """Return everyone who shares a room with this resident (not the resident themself)."""
        room = self.get_room(resident.room_number)
        if room is None:
            return []
        return [person for person in room.residents if person is not resident]

    # ----- Loading (internal) ---------------------------------------------

    def _load(self, csv_path: Path) -> None:
        """Read the CSV and build Resident and Room objects."""
        # "utf-8-sig" also handles CSVs saved from Excel, which add a hidden marker at the start.
        with csv_path.open(newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            self._check_columns(reader.fieldnames)
            # Row 1 is the header, so data starts on line 2.
            for line_number, row in enumerate(reader, start=2):
                self._add_row(row, line_number)

    def _check_columns(self, fieldnames: list[str] | None) -> None:
        """Stop with a clear error if the header row is missing a required column."""
        found = [name.strip() for name in (fieldnames or [])]
        missing = [column for column in REQUIRED_COLUMNS if column not in found]
        if missing:
            raise ValueError(
                f"The CSV is missing these columns: {', '.join(missing)}. "
                f"The header row must be: {','.join(REQUIRED_COLUMNS)}"
            )

    def _add_row(self, row: dict[str, str | None], line_number: int) -> None:
        """Turn one CSV row into a Resident and put them in the right Room.

        Rows with missing details or a room residents can't live in are skipped with a warning.
        """
        values = {column: (row.get(column) or "").strip() for column in REQUIRED_COLUMNS}

        empty = [column for column, value in values.items() if not value]
        if len(empty) == len(REQUIRED_COLUMNS):
            return  # A completely blank line; skip it quietly.
        if empty:
            self._skip_row(line_number, f"missing {', '.join(empty)}")
            return

        problem = BuildingLayout.room_problem(values["room_number"])
        if problem is not None:
            self._skip_row(line_number, problem)
            return

        resident = Resident(**values)
        self._residents.append(resident)
        self._room_for(resident.room_number).add_resident(resident)

    def _skip_row(self, line_number: int, reason: str) -> None:
        self._warnings.append(f"Line {line_number}: {reason}.")

    def _room_for(self, room_number: str) -> Room:
        """Return the existing Room with this number, creating it the first time it is seen."""
        if room_number not in self._rooms:
            self._rooms[room_number] = Room(room_number)
        return self._rooms[room_number]

    def _find_home_section(self) -> tuple[int | None, Section | None]:
        """Work out which floor and section this roster is for: the one most residents live in."""
        if not self._residents:
            return None, None
        homes = Counter(
            (BuildingLayout.floor_of(r.room_number), BuildingLayout.section_of(r.room_number))
            for r in self._residents
        )
        (floor, section), _ = homes.most_common(1)[0]
        return floor, section

    # ----- Validation (internal) ------------------------------------------

    def _validate(self) -> None:
        """Check the section as a whole, recording a warning for each problem."""
        self._check_room_sizes()
        if self._section is None:
            self._warnings.append("The roster has no usable residents.")
            return
        self._check_one_section()
        self._check_missing_rooms()
        self._check_resident_count()

    def _check_room_sizes(self) -> None:
        for room in self.rooms:
            if not room.has_correct_size():
                self._warnings.append(
                    f"Room {room.room_number} is a {room.room_type} and should have "
                    f"{room.expected_size} residents, but has {len(room)}."
                )

    def _check_one_section(self) -> None:
        """Every room should be in the same floor and section as the rest of the roster."""
        home_rooms = BuildingLayout.section_rooms(self._floor, self._section)
        outside = [room.room_number for room in self.rooms if room.room_number not in home_rooms]
        if outside:
            rooms_are = f"Room {outside[0]} is" if len(outside) == 1 else f"Rooms {', '.join(outside)} are"
            self._warnings.append(
                f"{rooms_are} not in floor {self._floor}, section "
                f"{self._section.number} (where most of this roster lives). "
                f"One roster should be one RA's section."
            )

    def _check_missing_rooms(self) -> None:
        """Every room in the section should appear in the roster."""
        home_rooms = BuildingLayout.section_rooms(self._floor, self._section)
        missing = [room for room in home_rooms if room not in self._rooms]
        if missing:
            self._warnings.append(
                f"Floor {self._floor}, section {self._section.number} has "
                f"{self._section.room_count} rooms, but these are missing from the roster: "
                f"{', '.join(missing)}."
            )

    def _check_resident_count(self) -> None:
        expected = self._section.resident_count
        if len(self._residents) != expected:
            self._warnings.append(
                f"The roster has {len(self._residents)} residents; a full section has {expected}."
            )
