"""Tests for QuizSession: building questions, scoring, and the round summary."""

import random
from pathlib import Path

import pytest

from models.roster import Roster
from questions.name_to_room import NameToRoomQuestion
from questions.question import Question
from questions.room_to_name import RoomToNameQuestion
from quiz.session import QuizSession

SAMPLE_ROSTER = Path(__file__).parent.parent / "sample_roster.csv"


@pytest.fixture
def roster() -> Roster:
    return Roster(SAMPLE_ROSTER)


def right_answer(question: Question) -> str:
    if isinstance(question, NameToRoomQuestion):
        return question.resident.room_number
    return question.resident.full_name()


def test_all_correct_answers(roster: Roster) -> None:
    session = QuizSession(roster, "mixed", 10, rng=random.Random(0))
    assert session.total == 10
    while not session.is_finished:
        result = session.submit(right_answer(session.current_question))
        assert result.correct
    assert session.score == 10
    assert session.missed == []
    assert session.current_question is None


def test_wrong_answers_are_scored_and_recorded(roster: Roster) -> None:
    session = QuizSession(roster, "name_to_room", 3, rng=random.Random(0))
    first = session.current_question
    result = session.submit("not a room")
    assert not result.correct
    assert result.correct_answer == first.resident.room_number
    session.submit(right_answer(session.current_question))
    session.submit(right_answer(session.current_question))

    assert session.score == 2
    assert session.answered == 3
    assert session.missed == [first.resident]


def test_round_summary_lists_right_and_wrong_answers(roster: Roster) -> None:
    session = QuizSession(roster, "name_to_room", 3, rng=random.Random(0))
    first = session.current_question
    session.submit("601")
    second = session.current_question
    session.submit(right_answer(second))
    session.submit("?")

    assert [r.question for r in session.correct_results] == [second]
    assert len(session.wrong_results) == 2
    wrong = session.wrong_results[0]
    assert wrong.question is first
    assert wrong.answer == "601"
    assert wrong.correct_answer == first.resident.room_number
    assert len(session.results) == 3


def test_questions_come_in_a_random_order(roster: Roster) -> None:
    orders = set()
    for seed in range(5):
        session = QuizSession(roster, "name_to_room", 30, rng=random.Random(seed))
        order = []
        while not session.is_finished:
            order.append(session.current_question.resident.full_name())
            session.submit("?")
        assert sorted(order) == sorted(r.full_name() for r in roster.residents)  # everyone once
        orders.add(tuple(order))
    assert len(orders) == 5


def test_creating_a_quiz_does_not_change_the_roster(roster: Roster) -> None:
    before = [r.full_name() for r in roster.residents]
    QuizSession(roster, "mixed", 30)
    assert [r.full_name() for r in roster.residents] == before


def question_types_asked(session: QuizSession) -> set[type]:
    """Answer every question (wrongly) and collect the kinds of question that were asked."""
    types = set()
    while not session.is_finished:
        types.add(type(session.current_question))
        session.submit("?")
    return types


def test_mode_picks_the_question_type(roster: Roster) -> None:
    for mode, question_type in [
        ("name_to_room", NameToRoomQuestion),
        ("room_to_name", RoomToNameQuestion),
    ]:
        session = QuizSession(roster, mode, 5)
        assert question_types_asked(session) == {question_type}


def test_mixed_mode_uses_several_question_types(roster: Roster) -> None:
    session = QuizSession(roster, "mixed", 30, rng=random.Random(0))
    assert question_types_asked(session) == {NameToRoomQuestion, RoomToNameQuestion}


def test_question_limits(roster: Roster) -> None:
    assert QuizSession.max_questions(roster, "name_to_room") == 30  # one per resident
    assert QuizSession.max_questions(roster, "room_to_name") == 13  # one per room
    assert QuizSession.max_questions(roster, "mixed") == 30


def rooms_in_room_questions(session: QuizSession) -> list[str]:
    """Answer every question and list the rooms that room questions asked about."""
    rooms = []
    while not session.is_finished:
        if isinstance(session.current_question, RoomToNameQuestion):
            rooms.append(session.current_question.resident.room_number)
        session.submit("?")
    return rooms


@pytest.mark.parametrize("seed", range(10))
def test_no_room_is_asked_about_twice(roster: Roster, seed: int) -> None:
    session = QuizSession(roster, "room_to_name", 13, rng=random.Random(seed))
    assert session.total == 13
    rooms = rooms_in_room_questions(session)
    assert sorted(rooms) == sorted(room.room_number for room in roster.rooms)

    mixed = QuizSession(roster, "mixed", 30, rng=random.Random(seed))
    assert mixed.total == 30
    rooms = rooms_in_room_questions(mixed)
    assert len(rooms) == len(set(rooms))


def test_multiple_choice_options(roster: Roster) -> None:
    session = QuizSession(roster, "mixed", 5, multiple_choice=True)
    while not session.is_finished:
        choices = session.current_choices
        assert len(choices) == 4
        assert session.current_choices == choices  # same options every time you look
        correct = [c for c in choices if session.current_question.check_answer(c)]
        assert len(correct) == 1
        assert session.submit(correct[0]).correct
    assert session.score == 5


def test_multiple_choice_feedback_names_the_option_on_screen(roster: Roster) -> None:
    session = QuizSession(roster, "room_to_name", 1, multiple_choice=True)
    question = session.current_question
    choices_on_screen = session.current_choices
    result = session.submit("nobody")
    assert result.correct_answer == question.resident.full_name()  # just the one option, not the whole room
    assert result.correct_answer in choices_on_screen


def test_typed_answers_have_no_choices(roster: Roster) -> None:
    session = QuizSession(roster, "mixed", 3)
    assert session.current_choices is None


def test_hard_mode_needs_everyone_in_the_room(roster: Roster) -> None:
    session = QuizSession(roster, "room_to_name", 2, hard_mode=True)
    assert session.current_question.hard_mode
    # One name isn't enough (every room has at least 2 people)...
    assert not session.submit(session.current_question.resident.full_name()).correct
    # ...but everyone in the room is.
    room = roster.get_room(session.current_question.resident.room_number)
    assert session.submit(", ".join(p.full_name() for p in room.residents)).correct


def test_submit_after_finishing_is_an_error(roster: Roster) -> None:
    session = QuizSession(roster, "name_to_room", 1)
    session.submit("anything")
    assert session.is_finished
    with pytest.raises(RuntimeError):
        session.submit("again")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"mode": "colors"},
        {"num_questions": 0},
        {"mode": "name_to_room", "num_questions": 31},
        {"mode": "room_to_name", "num_questions": 14},
        {"mode": "fact_to_name"},
        {"multiple_choice": True, "hard_mode": True},
    ],
)
def test_bad_settings_are_rejected(roster: Roster, kwargs: dict) -> None:
    with pytest.raises(ValueError):
        QuizSession(roster, **kwargs)
