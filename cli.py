"""Command-line version of the RA Name Quiz.

Run it with:  python cli.py sample_roster.csv
This file only handles the screen and keyboard. All quiz logic lives in the classes.
"""

import argparse
import string
import sys

from models.roster import Roster
from quiz.session import QuizSession

MODE_MENU = [
    ("name_to_room", "Name -> Room  (What room is Jordan Lee in?)"),
    ("room_to_name", "Room -> Name  (Who lives in room 655?)"),
    ("mixed", "Mixed         (a bit of both)"),
]
HOME_MENU = ["Start a quiz", "Quit"]
EXIT_WORD = "exit"
DEFAULT_QUESTIONS = 10


class BackToHome(Exception):
    """Raised when the user types "exit" to leave what they're doing and go back home."""


# ----- Small input helpers ---------------------------------------------------


def read(prompt: str) -> str:
    """Read one line from the user. Typing "exit" goes back to the home screen."""
    text = input(prompt).strip()
    if text.lower() == EXIT_WORD:
        raise BackToHome
    return text


def ask_menu(title: str, options: list[str]) -> int:
    """Show numbered options and return the index the user picks."""
    print(f"\n{title}")
    for number, option in enumerate(options, start=1):
        print(f"  {number}) {option}")
    while True:
        answer = read("Choose a number: ")
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return int(answer) - 1
        print(f"  Please type a number from 1 to {len(options)}.")


def ask_number(prompt: str, default: int, maximum: int) -> int:
    """Ask for a whole number from 1 to maximum; pressing Enter uses the default."""
    while True:
        answer = read(f"{prompt} (1-{maximum}) [{default}]: ")
        if answer == "":
            return default
        if answer.isdigit() and 1 <= int(answer) <= maximum:
            return int(answer)
        print(f"  Please type a number from 1 to {maximum}.")


def ask_yes_no(prompt: str) -> bool:
    while True:
        answer = read(f"{prompt} (y/n): ").lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("  Please type y or n.")


def ask_answer(choices: list[str] | None) -> str:
    """Get one answer: a letter for multiple choice, or typed text. Empty answers are asked again."""
    if choices is None:
        while True:
            answer = read("Your answer: ")
            if answer:
                return answer
            print("  Please type an answer.")

    letters = string.ascii_uppercase[: len(choices)]
    for letter, choice in zip(letters, choices):
        print(f"  {letter}) {choice}")
    while True:
        answer = read("Your answer: ").upper()
        if len(answer) == 1 and answer in letters:
            return choices[letters.index(answer)]
        print(f"  Please type one of: {', '.join(letters)}.")


# ----- Screens ---------------------------------------------------------------


def load_roster(path: str) -> Roster:
    try:
        roster = Roster(path)
    except FileNotFoundError:
        sys.exit(f"Couldn't find the roster file: {path}")
    except ValueError as error:
        sys.exit(f"Couldn't read the roster: {error}")

    # Any problem stops the program, so the quiz only ever runs on a correct roster.
    # The roster collects every problem first, so the RA can fix them all in one go.
    if roster.warnings:
        print("The roster has problems that need fixing before you can start:")
        for warning in roster.warnings:
            print(f"  - {warning}")
        sys.exit(f"\nFix {path} and run the program again.")
    return roster


def set_up_session(roster: Roster) -> QuizSession:
    """Ask the user how they want to practice and build the session."""
    mode = MODE_MENU[ask_menu("What do you want to practice?", [label for _, label in MODE_MENU])][0]

    maximum = QuizSession.max_questions(roster, mode)
    num_questions = ask_number("\nHow many questions?", min(DEFAULT_QUESTIONS, maximum), maximum)

    answer_formats = ["Type the answer", "Multiple choice (A/B/C/D)"]
    multiple_choice = ask_menu("How do you want to answer?", answer_formats) == 1

    hard_mode = False
    if not multiple_choice and mode in ("room_to_name", "mixed"):
        hard_mode = ask_yes_no("\nHard mode: name everyone in the room for room questions?")

    return QuizSession(roster, mode, num_questions, multiple_choice, hard_mode)


def run_quiz(session: QuizSession) -> None:
    print(f'\n(Type "{EXIT_WORD}" at any time to go back to the home screen.)')
    while not session.is_finished:
        print(f"\nQuestion {session.question_number} of {session.total}")
        print(session.current_question.prompt())
        result = session.submit(ask_answer(session.current_choices))
        if result.correct:
            print("Correct!")
        else:
            print(f"Not quite, it was {result.correct_answer}.")


def show_results(session: QuizSession) -> None:
    """Summarize this round: the score, what was right, and what was wrong."""
    percent = round(100 * session.score / session.answered) if session.answered else 0
    print("\n" + "=" * 50)
    print(f"Score: {session.score} / {session.answered} ({percent}%)")

    if session.correct_results:
        print("\nRight:")
        for result in session.correct_results:
            print(f"  + {result.question.prompt()}  {result.answer}")

    if session.wrong_results:
        print("\nWrong:")
        for result in session.wrong_results:
            print(f"  - {result.question.prompt()}")
            print(f"      you said: {result.answer}   answer: {result.correct_answer}")
    print("=" * 50)


def play_one_quiz(roster: Roster) -> None:
    """Set up and run one quiz. Typing "exit" at any point goes back to the home screen."""
    try:
        session = set_up_session(roster)
    except BackToHome:
        return

    try:
        run_quiz(session)
    except BackToHome:
        print("\nQuiz stopped. Going back to the home screen.")

    if session.answered:
        show_results(session)


def main() -> None:
    parser = argparse.ArgumentParser(description="Practice your residents' names.")
    parser.add_argument("roster", nargs="?", default="sample_roster.csv", help="roster CSV file")
    args = parser.parse_args()

    roster = load_roster(args.roster)
    print(f"Loaded {len(roster.residents)} residents (floor {roster.floor}, section {roster.section.number}).")

    try:
        while True:
            print("\n----- RA Name Quiz: home -----")
            print(f'(Type "{EXIT_WORD}" at any time to come back here.)')
            try:
                choice = ask_menu("What would you like to do?", HOME_MENU)
            except BackToHome:
                break  # "exit" on the home screen quits
            if choice == 0:
                play_one_quiz(roster)
            else:
                break
    except (KeyboardInterrupt, EOFError):
        pass  # Ctrl+C quits quietly
    print("\nGoodbye!")


if __name__ == "__main__":
    main()
