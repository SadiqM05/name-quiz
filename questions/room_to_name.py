"""RoomToNameQuestion: "Who lives in room 655?"."""

import random
import re

from models.resident import Resident
from models.roster import Roster
from questions.question import Question

# Names in a hard-mode answer can be separated by commas, "&", or the word "and".
NAME_SEPARATORS = re.compile(r",|&|\band\b", re.IGNORECASE)


class RoomToNameQuestion(Question):
    """Asks who lives in a room. Rooms are shared, so naming any one resident is correct.

    In hard mode you must name everyone in the room, in any order.
    """

    def __init__(self, resident: Resident, roster: Roster, hard_mode: bool = False) -> None:
        super().__init__(resident, roster)
        self._hard_mode = hard_mode

    @property
    def hard_mode(self) -> bool:
        return self._hard_mode

    def prompt(self) -> str:
        room_number = self._resident.room_number
        if self._hard_mode:
            return f"Name everyone who lives in room {room_number}."
        return f"Who lives in room {room_number}?"

    def check_answer(self, answer: str) -> bool:
        if self._hard_mode:
            return self._names_everyone(answer)
        return any(self.matches_name(answer, person) for person in self._room_residents())

    def correct_answer_text(self) -> str:
        """Everyone in the room, e.g. "Jordan Lee or Marcus Bell" ("and" in hard mode)."""
        names = [person.full_name() for person in self._room_residents()]
        joiner = "and" if self._hard_mode else "or"
        if len(names) == 1:
            return names[0]
        return f"{', '.join(names[:-1])} {joiner} {names[-1]}"

    def correct_option(self) -> str:
        """In multiple choice, the correct option is the resident this question is about."""
        return self._resident.full_name()

    def wrong_options(self, count: int, rng: random.Random | None = None) -> list[str]:
        """Residents of other rooms; never anyone who lives in this room."""
        room_number = self._resident.room_number
        others = [p for p in self._roster.residents if p.room_number != room_number]
        return self._pick_names(others, count, rng)

    def _room_residents(self) -> list[Resident]:
        room = self._roster.get_room(self._resident.room_number)
        return room.residents if room else [self._resident]

    def _names_everyone(self, answer: str) -> bool:
        """True if the answer names every resident of the room exactly once."""
        parts = [part for part in NAME_SEPARATORS.split(answer) if part.strip()]
        room_residents = self._room_residents()
        if len(parts) != len(room_residents):
            return False
        named = set()
        for part in parts:
            for person in room_residents:
                if self.matches_name(part, person):
                    named.add(person.full_name())
        return len(named) == len(room_residents)
