"""The QuizSession class: runs one round of the quiz."""

import random
from dataclasses import dataclass

from models.resident import Resident
from models.roster import Roster
from questions.name_to_room import NameToRoomQuestion
from questions.question import Question
from questions.room_to_name import RoomToNameQuestion

QUESTION_TYPES: dict[str, type[Question]] = {
    "name_to_room": NameToRoomQuestion,
    "room_to_name": RoomToNameQuestion,
}
MIXED = "mixed"
MODES = (*QUESTION_TYPES, MIXED)
CHOICES_PER_QUESTION = 4


@dataclass(frozen=True)
class AnswerResult:
    """One answered question: what was asked, what was answered, and whether it was right."""

    question: Question
    answer: str
    correct: bool
    correct_answer: str


class QuizSession:
    """One round of the quiz: picks the questions, takes answers one at a time, and keeps score.

    Questions come in a random order. Each resident comes up at most once, and each
    room is asked about at most once. Results last only for this round; nothing is saved.

    The session never shows anything on screen. A screen (the command line or the
    Streamlit app) reads current_question, calls submit(), and shows the result.
    """

    @staticmethod
    def max_questions(roster: Roster, mode: str) -> int:
        """The most questions a round can have: one per room for room questions, else one per resident."""
        if mode == "room_to_name":
            return len(roster.rooms)
        return len(roster.residents)

    def __init__(
        self,
        roster: Roster,
        mode: str = MIXED,
        num_questions: int = 10,
        multiple_choice: bool = False,
        hard_mode: bool = False,
        rng: random.Random | None = None,
    ) -> None:
        if mode not in MODES:
            raise ValueError(f"Unknown mode {mode!r}. Choose one of: {', '.join(MODES)}.")
        if not roster.residents:
            raise ValueError("The roster has no residents to quiz on.")
        limit = self.max_questions(roster, mode)
        if not 1 <= num_questions <= limit:
            raise ValueError(f"Choose between 1 and {limit} questions.")
        if hard_mode and multiple_choice:
            raise ValueError("Hard mode needs typed answers, so it can't be used with multiple choice.")

        self._roster = roster
        self._mode = mode
        self._multiple_choice = multiple_choice
        self._hard_mode = hard_mode
        self._rng = rng or random.Random()

        self._questions = self._build_questions(num_questions)
        self._index = 0
        self._results: list[AnswerResult] = []
        self._choices: list[str] | None = None

    # ----- What a screen reads -------------------------------------------

    @property
    def current_question(self) -> Question | None:
        """The question being asked now, or None when the quiz is over."""
        if self.is_finished:
            return None
        return self._questions[self._index]

    @property
    def current_choices(self) -> list[str] | None:
        """The multiple-choice options for the current question, or None for typed answers."""
        if not self._multiple_choice or self.is_finished:
            return None
        if self._choices is None:  # build once per question, so options don't reshuffle
            self._choices = self.current_question.choices(CHOICES_PER_QUESTION, self._rng)
        return self._choices

    @property
    def question_number(self) -> int:
        """Which question we're on, counting from 1."""
        return min(self._index + 1, self.total)

    @property
    def is_finished(self) -> bool:
        return self._index >= len(self._questions)

    @property
    def total(self) -> int:
        """How many questions this round has."""
        return len(self._questions)

    @property
    def answered(self) -> int:
        return len(self._results)

    @property
    def score(self) -> int:
        """How many answers were correct so far."""
        return len(self.correct_results)

    @property
    def results(self) -> list[AnswerResult]:
        """Every answer so far, in order."""
        return list(self._results)

    @property
    def correct_results(self) -> list[AnswerResult]:
        return [result for result in self._results if result.correct]

    @property
    def wrong_results(self) -> list[AnswerResult]:
        return [result for result in self._results if not result.correct]

    @property
    def missed(self) -> list[Resident]:
        """Residents answered wrong in this round, each listed once."""
        missed: list[Resident] = []
        for result in self.wrong_results:
            if result.question.resident not in missed:
                missed.append(result.question.resident)
        return missed

    # ----- What a screen calls -------------------------------------------

    def submit(self, answer: str) -> AnswerResult:
        """Check an answer to the current question, remember the result, and move on."""
        question = self.current_question
        if question is None:
            raise RuntimeError("The quiz is already finished.")

        # In multiple choice, show the option that was on screen; otherwise the full answer.
        if self._multiple_choice:
            correct_answer = question.correct_option()
        else:
            correct_answer = question.correct_answer_text()

        result = AnswerResult(question, answer, question.check_answer(answer), correct_answer)
        self._results.append(result)
        self._index += 1
        self._choices = None
        return result

    # ----- Building questions (internal) ---------------------------------

    def _build_questions(self, num_questions: int) -> list[Question]:
        """Create the round's questions in a random order, never asking about the same room twice."""
        residents = self._roster.residents  # a copy, so shuffling doesn't change the roster
        self._rng.shuffle(residents)

        questions: list[Question] = []
        rooms_asked: set[str] = set()
        for resident in residents:
            if len(questions) == num_questions:
                break
            question_type = self._choose_question_type()
            if question_type is RoomToNameQuestion:
                if resident.room_number in rooms_asked:
                    if self._mode != MIXED:
                        continue  # this room was already asked about; skip this resident
                    question_type = NameToRoomQuestion  # in mixed mode, ask their room instead
                else:
                    rooms_asked.add(resident.room_number)
            questions.append(self._make_question(question_type, resident))
        return questions

    def _choose_question_type(self) -> type[Question]:
        """The chosen kind of question, or a random kind in mixed mode."""
        if self._mode == MIXED:
            return self._rng.choice(list(QUESTION_TYPES.values()))
        return QUESTION_TYPES[self._mode]

    def _make_question(self, question_type: type[Question], resident: Resident) -> Question:
        if question_type is RoomToNameQuestion:
            return RoomToNameQuestion(resident, self._roster, hard_mode=self._hard_mode)
        return question_type(resident, self._roster)
