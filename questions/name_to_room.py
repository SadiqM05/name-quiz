"""NameToRoomQuestion: "What room is Jordan Lee in?"."""

import random

from models.building_layout import BuildingLayout
from questions.question import Question


class NameToRoomQuestion(Question):
    """Asks which room a resident lives in. The answer is their 3-digit room number."""

    def prompt(self) -> str:
        return f"What room is {self._resident.full_name()} in?"

    def check_answer(self, answer: str) -> bool:
        return BuildingLayout.normalize_room_number(answer) == self._resident.room_number

    def correct_answer_text(self) -> str:
        return self._resident.room_number

    def wrong_options(self, count: int, rng: random.Random | None = None) -> list[str]:
        """Other resident rooms from the same section; never an RA room or the right room."""
        return BuildingLayout.wrong_room_options(self._resident.room_number, count, rng)
