"""Tests for the question types: prompts, answer checking, and multiple-choice options."""

import csv
import random
from pathlib import Path

import pytest

from models.building_layout import BuildingLayout
from models.roster import Roster
from questions.name_to_room import NameToRoomQuestion
from questions.question import Question
from questions.room_to_name import RoomToNameQuestion

SAMPLE_ROSTER = Path(__file__).parent.parent / "sample_roster.csv"


@pytest.fixture
def roster() -> Roster:
    return Roster(SAMPLE_ROSTER)


def resident(roster: Roster, full_name: str):
    return next(r for r in roster.residents if r.full_name() == full_name)


# ----- The template ------------------------------------------------------------


def test_question_is_abstract(roster: Roster) -> None:
    with pytest.raises(TypeError):
        Question(roster.residents[0], roster)


# ----- Name -> Room ------------------------------------------------------------


def test_name_to_room(roster: Roster) -> None:
    question = NameToRoomQuestion(resident(roster, "Jordan Lee"), roster)
    assert question.prompt() == "What room is Jordan Lee in?"
    assert question.check_answer("650")
    assert question.check_answer("  650 ")
    assert not question.check_answer("651")
    assert not question.check_answer("")
    assert question.correct_answer_text() == "650"


# ----- Name matching (Priya Nair and Hannah Cole share room 651) ---------------


@pytest.mark.parametrize("answer", ["Priya Nair", "priya nair", "  PRIYA   NAIR  ", "Priya", " priya "])
def test_name_matching_ignores_case_and_spaces(roster: Roster, answer: str) -> None:
    question = RoomToNameQuestion(resident(roster, "Priya Nair"), roster)
    assert question.check_answer(answer)


@pytest.mark.parametrize("answer", ["Nair", "Priya Nai", "Jordan Lee", ""])
def test_name_matching_rejects_wrong_names(roster: Roster, answer: str) -> None:
    question = RoomToNameQuestion(resident(roster, "Priya Nair"), roster)
    assert not question.check_answer(answer)


def test_first_name_only_needs_to_be_unique(tmp_path: Path) -> None:
    rows = list(csv.reader(SAMPLE_ROSTER.open(encoding="utf-8")))
    for row in rows:
        if row[0] == "Marcus":
            row[0] = "Jordan"  # now two Jordans: Jordan Lee and Jordan Bell
    path = tmp_path / "roster.csv"
    with path.open("w", newline="", encoding="utf-8") as file:
        csv.writer(file).writerows(rows)
    roster = Roster(path)

    question = RoomToNameQuestion(resident(roster, "Jordan Lee"), roster)  # room 650
    assert not question.check_answer("Jordan")  # ambiguous
    assert question.check_answer("Jordan Lee")


# ----- Room -> Name ------------------------------------------------------------

QUAD_655 = ["Jamal Carter", "Ben Howard", "Luis Morales", "Sam Fischer"]


def test_any_roommate_is_correct(roster: Roster) -> None:
    question = RoomToNameQuestion(resident(roster, "Jamal Carter"), roster)
    assert question.prompt() == "Who lives in room 655?"
    for name in QUAD_655:
        assert question.check_answer(name)
    assert question.check_answer("ben")  # unique first name
    assert not question.check_answer("Jordan Lee")  # lives in 650


def test_room_to_name_correct_answer_lists_everyone(roster: Roster) -> None:
    question = RoomToNameQuestion(resident(roster, "Jordan Lee"), roster)
    assert question.correct_answer_text() == "Jordan Lee or Marcus Bell"
    hard = RoomToNameQuestion(resident(roster, "Jordan Lee"), roster, hard_mode=True)
    assert hard.correct_answer_text() == "Jordan Lee and Marcus Bell"


@pytest.mark.parametrize(
    "answer",
    [
        "Jamal Carter, Ben Howard, Luis Morales, Sam Fischer",
        "sam fischer, luis morales, ben howard and jamal carter",
        "Ben & Jamal & Luis & Sam",
    ],
)
def test_hard_mode_accepts_everyone_in_any_order(roster: Roster, answer: str) -> None:
    question = RoomToNameQuestion(resident(roster, "Jamal Carter"), roster, hard_mode=True)
    assert question.prompt() == "Name everyone who lives in room 655."
    assert question.check_answer(answer)


@pytest.mark.parametrize(
    "answer",
    [
        "Jamal Carter",
        "Jamal Carter, Ben Howard, Luis Morales",  # one missing
        "Jamal Carter, Jamal Carter, Ben Howard, Luis Morales",  # repeated name
        "Jamal Carter, Ben Howard, Luis Morales, Jordan Lee",  # someone from another room
        "Jamal Carter, Ben Howard, Luis Morales, Sam Fischer, Jordan Lee",  # one extra
    ],
)
def test_hard_mode_rejects_incomplete_answers(roster: Roster, answer: str) -> None:
    question = RoomToNameQuestion(resident(roster, "Jamal Carter"), roster, hard_mode=True)
    assert not question.check_answer(answer)


# ----- Multiple choice ---------------------------------------------------------


def all_questions(roster: Roster) -> list[Question]:
    questions: list[Question] = []
    for person in roster.residents:
        questions.append(NameToRoomQuestion(person, roster))
        questions.append(RoomToNameQuestion(person, roster))
    return questions


def test_wrong_options_never_contain_a_valid_answer(roster: Roster) -> None:
    rng = random.Random(0)
    for question in all_questions(roster):
        for _ in range(10):
            for option in question.wrong_options(3, rng):
                assert not question.check_answer(option), (question.prompt(), option)


def test_room_to_name_wrong_options_never_include_a_roommate(roster: Roster) -> None:
    question = RoomToNameQuestion(resident(roster, "Jamal Carter"), roster)
    for _ in range(50):
        assert not set(question.wrong_options(3)) & set(QUAD_655)


def test_name_to_room_wrong_options_are_same_section_rooms(roster: Roster) -> None:
    question = NameToRoomQuestion(resident(roster, "Jordan Lee"), roster)
    section_rooms = BuildingLayout.section_rooms(6, roster.section)
    for _ in range(50):
        for room in question.wrong_options(3):
            assert room in section_rooms
            assert room != "650"
            assert not BuildingLayout.is_ra_room(room)


def test_choices_have_four_options_and_exactly_one_is_correct(roster: Roster) -> None:
    rng = random.Random(1)
    for question in all_questions(roster):
        options = question.choices(4, rng)
        assert len(options) == len(set(options)) == 4
        assert sum(question.check_answer(option) for option in options) == 1
