"""The Question class: the template every kind of quiz question follows."""

import random
from abc import ABC, abstractmethod

from models.resident import Resident
from models.roster import Roster


class Question(ABC):
    """The template every quiz question follows: ask, check an answer, and show the right answer.

    Each question is about one resident, so the results can show who was missed.
    A question is answered by typing, unless the quiz asks for multiple choice;
    then choices() gives one correct option and some believable wrong ones.
    """

    def __init__(self, resident: Resident, roster: Roster) -> None:
        self._resident = resident
        self._roster = roster

    @property
    def resident(self) -> Resident:
        """The resident this question is about."""
        return self._resident

    # ----- What every question type must provide -------------------------

    @abstractmethod
    def prompt(self) -> str:
        """The question text, e.g. "What room is Jordan Lee in?"."""

    @abstractmethod
    def check_answer(self, answer: str) -> bool:
        """True if the answer is correct (capitals and extra spaces don't matter)."""

    @abstractmethod
    def correct_answer_text(self) -> str:
        """The right answer, written out to show after a wrong guess."""

    @abstractmethod
    def wrong_options(self, count: int, rng: random.Random | None = None) -> list[str]:
        """Believable wrong answers for multiple choice. Never includes a correct answer."""

    # ----- Shared behavior every question type inherits ------------------

    def correct_option(self) -> str:
        """The correct answer as it appears among multiple-choice options."""
        return self.correct_answer_text()

    def choices(self, count: int = 4, rng: random.Random | None = None) -> list[str]:
        """Multiple-choice options: one correct answer plus count - 1 wrong ones, shuffled."""
        rng = rng or random.Random()
        options = [self.correct_option()] + self.wrong_options(count - 1, rng)
        rng.shuffle(options)
        return options

    @staticmethod
    def normalize(text: str) -> str:
        """Make an answer easy to compare: lowercase, no extra spaces ("  Jordan  LEE " -> "jordan lee")."""
        return " ".join(text.split()).lower()

    def matches_name(self, answer: str, person: Resident) -> bool:
        """True if the answer names this person.

        The full name always counts. The first name alone also counts,
        as long as nobody else in the roster has the same first name.
        """
        answer = self.normalize(answer)
        if answer == self.normalize(person.full_name()):
            return True
        if answer == self.normalize(person.first_name):
            return self._first_name_is_unique(person)
        return False

    def _first_name_is_unique(self, person: Resident) -> bool:
        first_name = self.normalize(person.first_name)
        same_first_name = [
            r for r in self._roster.residents if self.normalize(r.first_name) == first_name
        ]
        return len(same_first_name) == 1

    def _pick_names(
        self, people: list[Resident], count: int, rng: random.Random | None
    ) -> list[str]:
        """Pick up to count different full names from people, in random order."""
        rng = rng or random.Random()
        names = sorted({person.full_name() for person in people})
        return rng.sample(names, min(count, len(names)))
