"""Tests for the building's layout rules."""

import random

import pytest

from models.building_layout import BuildingLayout


def test_every_section_has_13_rooms_2_quads_and_30_residents() -> None:
    assert len(BuildingLayout.SECTIONS) == 4
    for section in BuildingLayout.SECTIONS:
        assert section.room_count == 13
        assert len(section.quad_suffixes) == 2
        assert section.resident_count == 30


def test_every_suffix_is_exactly_one_kind_of_room() -> None:
    """Each floor's 62 rooms: 4 RA rooms + 52 resident rooms + 6 unused."""
    ra, resident, unused = [], [], []
    for suffix in range(1, BuildingLayout.ROOMS_PER_FLOOR + 1):
        room = f"6{suffix:02d}"
        if BuildingLayout.is_ra_room(room):
            ra.append(room)
        elif BuildingLayout.is_resident_room(room):
            resident.append(room)
        else:
            unused.append(room)
    assert ra == ["603", "620", "634", "649"]
    assert len(resident) == 52
    assert unused == ["601", "602", "617", "618", "647", "648"]


@pytest.mark.parametrize(
    ("room", "section_number"),
    [("604", 1), ("613", 1), ("616", 1), ("619", 2), ("632", 2), ("633", 3), ("646", 3),
     ("650", 4), ("662", 4), ("155", 4)],
)
def test_section_of_resident_rooms(room: str, section_number: int) -> None:
    assert BuildingLayout.section_of(room).number == section_number


@pytest.mark.parametrize("room", ["603", "620", "634", "649"])
def test_ra_rooms_are_not_resident_rooms(room: str) -> None:
    assert BuildingLayout.is_ra_room(room)
    assert BuildingLayout.section_of(room) is None
    assert "is an RA room" in BuildingLayout.room_problem(room)


def test_room_13_is_a_resident_room_not_an_ra_room() -> None:
    assert not BuildingLayout.is_ra_room("613")
    assert BuildingLayout.room_problem("613") is None


@pytest.mark.parametrize("room", ["601", "602", "617", "618", "647", "648"])
def test_unused_suffixes_are_rejected(room: str) -> None:
    assert not BuildingLayout.is_resident_room(room)
    assert "not a resident room" in BuildingLayout.room_problem(room)


@pytest.mark.parametrize("room", ["663", "702", "6A5", "600", "001", "65", "6555", ""])
def test_rooms_that_do_not_exist(room: str) -> None:
    assert not BuildingLayout.exists(room)
    assert "not a room number in this building" in BuildingLayout.room_problem(room)


@pytest.mark.parametrize("room", ["609", "610", "625", "626", "639", "640", "655", "656", "355"])
def test_quads(room: str) -> None:
    assert BuildingLayout.room_type(room) == "quad"
    assert BuildingLayout.expected_size(room) == 4


@pytest.mark.parametrize("room", ["604", "613", "619", "633", "650", "662"])
def test_doubles(room: str) -> None:
    assert BuildingLayout.room_type(room) == "double"
    assert BuildingLayout.expected_size(room) == 2


def test_room_number_with_spaces_is_trimmed() -> None:
    assert BuildingLayout.room_problem(" 655 ") is None
    assert BuildingLayout.room_type(" 655 ") == "quad"


def test_wrong_room_options_come_from_the_same_section() -> None:
    rng = random.Random(0)
    section_4 = BuildingLayout.section_rooms(6, BuildingLayout.SECTIONS[3])
    for _ in range(100):
        options = BuildingLayout.wrong_room_options("655", 3, rng)
        assert len(set(options)) == 3
        assert "655" not in options
        assert all(room in section_4 for room in options)


def test_wrong_room_options_use_other_sections_only_when_needed() -> None:
    options = BuildingLayout.wrong_room_options("655", 15, random.Random(0))
    section_4 = BuildingLayout.section_rooms(6, BuildingLayout.SECTIONS[3])
    assert len(set(options)) == 15
    assert set(options[:12]) == set(section_4) - {"655"}  # all 12 other section rooms first
    for room in options[12:]:
        assert BuildingLayout.floor_of(room) == 6
        assert BuildingLayout.is_resident_room(room)  # never an RA room
