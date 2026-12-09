"""Tests for loading and validating the roster CSV."""

import csv
from pathlib import Path

import pytest

from models.building_layout import BuildingLayout
from models.roster import Roster

SAMPLE_ROSTER = Path(__file__).parent.parent / "sample_roster.csv"
HEADER = ["first_name", "last_name", "room_number"]

Row = list[str]


def section_rows(floor: int, section_number: int) -> list[Row]:
    """Made-up residents filling every room of one section: 30 residents in 13 rooms."""
    section = BuildingLayout.SECTIONS[section_number - 1]
    rows = []
    for room in BuildingLayout.section_rooms(floor, section):
        for bed in range(1, BuildingLayout.expected_size(room) + 1):
            rows.append([f"First{room}{bed}", f"Last{room}{bed}", room])
    return rows


def move_room(rows: list[Row], old_room: str, new_room: str) -> list[Row]:
    """Move everyone in old_room to new_room."""
    for row in rows:
        if row[2] == old_room:
            row[2] = new_room
    return rows


def load(tmp_path: Path, rows: list[Row]) -> Roster:
    """Write the rows to a CSV file and load it as a Roster."""
    path = tmp_path / "roster.csv"
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(HEADER)
        writer.writerows(rows)
    return Roster(path)


def has_warning(roster: Roster, text: str) -> bool:
    return any(text in warning for warning in roster.warnings)


# ----- Valid sections ------------------------------------------------------


def test_sample_roster_is_a_valid_section_4() -> None:
    roster = Roster(SAMPLE_ROSTER)
    assert roster.warnings == []
    assert len(roster.residents) == 30
    assert roster.floor == 6
    assert roster.section.number == 4


def test_sample_roster_has_2_quads_and_11_doubles() -> None:
    roster = Roster(SAMPLE_ROSTER)
    quads = [room.room_number for room in roster.rooms if room.room_type == "quad"]
    doubles = [room for room in roster.rooms if room.room_type == "double"]
    assert quads == ["655", "656"]
    assert len(doubles) == 11


def test_valid_section_2_roster_passes(tmp_path: Path) -> None:
    roster = load(tmp_path, section_rows(floor=6, section_number=2))
    assert roster.warnings == []
    assert roster.section.number == 2
    assert roster.get_room("619") is not None  # 19 is in section 2
    assert roster.get_room("620") is None  # 20 is the RA's room


def test_room_numbers_are_stored_as_text() -> None:
    roster = Roster(SAMPLE_ROSTER)
    assert all(isinstance(r.room_number, str) for r in roster.residents)
    assert roster.get_room(" 655 ") is roster.get_room("655")


def test_get_room_and_roommates() -> None:
    roster = Roster(SAMPLE_ROSTER)
    jordan = roster.get_room("650").residents[0]
    assert jordan.full_name() == "Jordan Lee"
    assert [p.full_name() for p in roster.roommates_of(jordan)] == ["Marcus Bell"]


# ----- Rooms residents can't live in ---------------------------------------


def test_ra_room_is_rejected(tmp_path: Path) -> None:
    rows = section_rows(6, 2)
    rows[0][2] = "620"
    roster = load(tmp_path, rows)
    assert has_warning(roster, "Line 2: room 620 is an RA room, not a resident room")
    assert roster.get_room("620") is None


def test_unused_suffix_is_rejected(tmp_path: Path) -> None:
    rows = section_rows(6, 2)
    rows[0][2] = "617"
    roster = load(tmp_path, rows)
    assert has_warning(roster, "Line 2: room 617 is not a resident room")


@pytest.mark.parametrize("bad_room", ["663", "702", "6A5"])
def test_invalid_room_number_is_rejected(tmp_path: Path, bad_room: str) -> None:
    rows = section_rows(6, 4)
    rows[0][2] = bad_room
    roster = load(tmp_path, rows)
    assert has_warning(roster, f'Line 2: "{bad_room}" is not a room number in this building')
    assert len(roster.residents) == 29


# ----- Room sizes ----------------------------------------------------------


def test_quad_with_two_people_is_flagged(tmp_path: Path) -> None:
    rows = [row for row in section_rows(6, 4) if row[0] not in ("First6553", "First6554")]
    roster = load(tmp_path, rows)
    assert has_warning(roster, "Room 655 is a quad and should have 4 residents, but has 2.")
    assert has_warning(roster, "The roster has 28 residents; a full section has 30.")


def test_double_with_four_people_is_flagged(tmp_path: Path) -> None:
    rows = move_room(section_rows(6, 4), "651", "650")
    roster = load(tmp_path, rows)
    assert has_warning(roster, "Room 650 is a double and should have 2 residents, but has 4.")
    assert has_warning(roster, "these are missing from the roster: 651.")


# ----- One section per roster ----------------------------------------------


def test_residents_from_two_sections_are_flagged(tmp_path: Path) -> None:
    rows = move_room(section_rows(6, 4), "650", "621")  # 621 is in section 2
    roster = load(tmp_path, rows)
    assert roster.section.number == 4  # where most residents live
    assert has_warning(roster, "Room 621 is not in floor 6, section 4")
    assert has_warning(roster, "these are missing from the roster: 650.")


def test_residents_from_two_floors_are_flagged(tmp_path: Path) -> None:
    rows = move_room(section_rows(6, 4), "650", "550")  # same section, floor 5
    roster = load(tmp_path, rows)
    assert roster.floor == 6
    assert has_warning(roster, "Room 550 is not in floor 6, section 4")


def test_missing_room_is_flagged(tmp_path: Path) -> None:
    rows = [row for row in section_rows(6, 4) if row[2] != "662"]
    roster = load(tmp_path, rows)
    assert has_warning(roster, "has 13 rooms, but these are missing from the roster: 662.")
    assert has_warning(roster, "The roster has 28 residents")


# ----- Missing data ----------------------------------------------------------


def test_row_with_missing_field_is_skipped(tmp_path: Path) -> None:
    rows = section_rows(6, 4)
    rows[2][1] = ""
    roster = load(tmp_path, rows)
    assert has_warning(roster, "Line 4: missing last_name.")
    assert len(roster.residents) == 29


def test_roster_with_no_usable_rows_does_not_crash(tmp_path: Path) -> None:
    roster = load(tmp_path, [["Ann", "Ames", "620"]])
    assert roster.floor is None and roster.section is None
    assert has_warning(roster, "no usable residents")


def test_old_roster_with_extra_fun_fact_column_still_loads(tmp_path: Path) -> None:
    path = tmp_path / "roster.csv"
    lines = ["first_name,last_name,room_number,fun_fact"]
    lines += [",".join(row) + ",Some fact" for row in section_rows(6, 4)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    roster = Roster(path)
    assert roster.warnings == []
    assert len(roster.residents) == 30


def test_missing_column_raises_clear_error(tmp_path: Path) -> None:
    path = tmp_path / "roster.csv"
    path.write_text("first_name,last_name\nAnn,Ames\n", encoding="utf-8")
    with pytest.raises(ValueError, match="room_number"):
        Roster(path)
