"""CLI interface for study-cards-cli (interactive shell + one-shot commands)."""

from __future__ import annotations

import argparse
import shlex
import sys
from pathlib import Path
from typing import Any

import cards as store

HELP_TEXT = """Commands:
  add <subject> "<question>" "<answer>"   Add a new flashcard
  list [subject]                          List all cards (or filter by subject)
  due [subject]                           Show cards due for review today
  review [subject]                        Start a spaced-repetition quiz
  stats                                   Show box distribution and accuracy
  delete <id>                             Delete a card by its ID
  reset                                   Restore sample starter cards
  help                                    Show this help message
  quit                                    Exit the app"""


class FlashcardApp:
    """Stateful command handler shared by the terminal CLI and browser demo."""

    def __init__(self, data_path: Path = store.DEFAULT_DATA_PATH) -> None:
        self.data_path = data_path
        self.cards: list[dict[str, Any]] = store.load_cards(self.data_path)
        self.quiz_queue: list[dict[str, Any]] = []
        self.quiz_index: int = 0
        self.quiz_stage: str | None = None  # None | "question" | "answer"
        self.quiz_right: int = 0
        self.quiz_wrong: int = 0

    def in_quiz(self) -> bool:
        return self.quiz_stage is not None

    def get_prompt(self) -> str:
        if self.quiz_stage == "question":
            return "[Enter to show answer, or 'q' to stop]> "
        if self.quiz_stage == "answer":
            return "[Did you get it? y / n, or 'q' to stop]> "
        return "cards> "

    def save(self) -> None:
        store.save_cards(self.cards, self.data_path)

    def handle_line(self, raw_line: str) -> tuple[str, bool]:
        """Process one line of user input. Returns (output_text, should_quit)."""
        line = raw_line.strip()

        if self.in_quiz():
            return self._handle_quiz_input(line), False

        if not line:
            return "", False

        try:
            parts = shlex.split(line)
        except ValueError as err:
            return f"Could not parse command: {err}", False

        cmd = parts[0].lower()
        args = parts[1:]

        if cmd in ("quit", "exit"):
            return "Bye! Keep revising.", True
        if cmd == "help":
            return HELP_TEXT, False
        if cmd == "add":
            return self._cmd_add(args), False
        if cmd == "list":
            return self._cmd_list(args[0] if args else None), False
        if cmd == "due":
            return self._cmd_due(args[0] if args else None), False
        if cmd == "review":
            return self._cmd_review(args[0] if args else None), False
        if cmd == "stats":
            return self._cmd_stats(), False
        if cmd == "delete":
            return self._cmd_delete(args), False
        if cmd == "reset":
            return self._cmd_reset(), False

        return f"Unknown command '{cmd}'. Type 'help' to see available commands.", False

    def _cmd_add(self, args: list[str]) -> str:
        if len(args) < 3:
            return 'Usage: add <subject> "<question>" "<answer>"'
        subject, question, answer = args[0], args[1], " ".join(args[2:])
        try:
            card = store.add_card(self.cards, subject, question, answer)
        except ValueError as err:
            return f"Error: {err}"
        self.save()
        return f"Added card #{card['id']} [{card['subject']}] (Box 1, due today)."

    def _cmd_list(self, subject: str | None) -> str:
        items = self.cards
        if subject:
            needle = subject.lower()
            items = [c for c in items if c["subject"].lower() == needle]
        if not items:
            return "No cards found."

        today = store.today_str()
        lines = [f"Showing {len(items)} card(s):"]
        for c in items:
            due_date = c["next_review"]
            if due_date < today:
                tag = ", overdue"
            elif due_date == today:
                tag = ", due today"
            else:
                tag = ""
            lines.append(
                f"  #{c['id']} [{c['subject']}] (Box {c['box']}, next: {due_date}{tag}) - {c['question']}"
            )
        return "\n".join(lines)

    def _cmd_due(self, subject: str | None) -> str:
        due = store.get_due_cards(self.cards, subject=subject)
        if not due:
            label = f" for {subject}" if subject else ""
            return f"All caught up! No cards due today{label}."

        lines = [f"{len(due)} card(s) due for review:"]
        for c in due:
            lines.append(f"  #{c['id']} [{c['subject']}] (Box {c['box']}) - {c['question']}")
        lines.append("\nRun 'review' to start quizzing yourself.")
        return "\n".join(lines)

    def _cmd_review(self, subject: str | None) -> str:
        due = store.get_due_cards(self.cards, subject=subject)
        if not due:
            label = f" for {subject}" if subject else ""
            return f"Nothing to review right now{label}."

        self.quiz_queue = due
        self.quiz_index = 0
        self.quiz_right = 0
        self.quiz_wrong = 0
        self.quiz_stage = "question"
        return f"Starting review ({len(due)} card(s)). Press Enter to reveal each answer.\n\n" + self._format_current_question()

    def _format_current_question(self) -> str:
        card = self.quiz_queue[self.quiz_index]
        pos = f"Card {self.quiz_index + 1}/{len(self.quiz_queue)}"
        return f"--- {pos} | {card['subject']} | Box {card['box']} ---\nQ: {card['question']}"

    def _handle_quiz_input(self, text: str) -> str:
        low = text.lower()
        if low in ("q", "quit", "stop"):
            return self._finish_quiz(stopped_early=True)

        if self.quiz_stage == "question":
            card = self.quiz_queue[self.quiz_index]
            self.quiz_stage = "answer"
            return f"A: {card['answer']}"

        if low not in ("y", "yes", "n", "no"):
            return "Please type 'y' (got it), 'n' (missed it), or 'q' (stop)."

        card = self.quiz_queue[self.quiz_index]
        got_it = low in ("y", "yes")
        store.review_card(card, got_it)
        self.save()

        if got_it:
            self.quiz_right += 1
            feedback = f"Nice! Moved card #{card['id']} to Box {card['box']} (next: {card['next_review']})."
        else:
            self.quiz_wrong += 1
            feedback = f"No worries. Reset card #{card['id']} to Box 1 (next: {card['next_review']})."

        self.quiz_index += 1
        if self.quiz_index >= len(self.quiz_queue):
            return feedback + "\n\n" + self._finish_quiz(stopped_early=False)

        self.quiz_stage = "question"
        return feedback + "\n\n" + self._format_current_question()

    def _finish_quiz(self, stopped_early: bool) -> str:
        done = self.quiz_right + self.quiz_wrong
        right, wrong = self.quiz_right, self.quiz_wrong
        self.quiz_queue = []
        self.quiz_index = 0
        self.quiz_stage = None
        self.quiz_right = 0
        self.quiz_wrong = 0
        header = "Review stopped." if stopped_early else "Review complete!"
        return f"{header} Reviewed {done} card(s) - {right} right, {wrong} missed."

    def _cmd_stats(self) -> str:
        stats = store.get_stats(self.cards)
        lines = [
            "Study Stats",
            "-----------",
            f"Total cards : {stats['total']}",
            f"Due today   : {stats['due']}",
            f"Total reps  : {stats['total_reviews']}",
            f"Accuracy    : {stats['accuracy']}%",
            "",
            "Cards by Leitner box:",
        ]
        for box, count in stats["by_box"].items():
            interval = store.BOX_INTERVALS[box]
            bar = "#" * count
            lines.append(f"  Box {box} ({interval:>2}d): {count:>2}  {bar}")

        if stats["by_subject"]:
            lines.append("")
            lines.append("By subject:")
            for subj, info in sorted(stats["by_subject"].items()):
                lines.append(f"  {subj:<12} {info['total']} card(s) ({info['due']} due)")
        return "\n".join(lines)

    def _cmd_delete(self, args: list[str]) -> str:
        if len(args) != 1 or not args[0].isdigit():
            return "Usage: delete <id>"
        card_id = int(args[0])
        if not store.delete_card(self.cards, card_id):
            return f"Card #{card_id} not found."
        self.save()
        return f"Deleted card #{card_id}."

    def _cmd_reset(self) -> str:
        if not store.SAMPLE_DATA_PATH.exists():
            return "Sample file not found."
        self.cards = store.load_sample_cards()
        self.save()
        return f"Reset to {len(self.cards)} sample cards."


def run_interactive(app: FlashcardApp) -> None:
    print("study-cards-cli - Spaced Repetition Flashcards (JSON)")
    print("Type 'help' for commands, 'review' to start studying, or 'quit' to exit.\n")
    while True:
        try:
            line = input(app.get_prompt())
        except (EOFError, KeyboardInterrupt):
            print("\nBye! Keep revising.")
            break
        output, should_quit = app.handle_line(line)
        if output:
            print(output)
        if should_quit:
            break


def run_oneshot(app: FlashcardApp, argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Simple JSON spaced-repetition flashcard CLI.")
    sub = parser.add_subparsers(dest="command")

    p_add = sub.add_parser("add", help="Add a new flashcard")
    p_add.add_argument("--subject", required=True)
    p_add.add_argument("--q", "--question", dest="question", required=True)
    p_add.add_argument("--a", "--answer", dest="answer", required=True)

    p_list = sub.add_parser("list", help="List all flashcards")
    p_list.add_argument("--subject", default=None)

    p_due = sub.add_parser("due", help="Show due flashcards")
    p_due.add_argument("--subject", default=None)

    p_rev = sub.add_parser("review", help="Start an interactive review session")
    p_rev.add_argument("--subject", default=None)

    sub.add_parser("stats", help="Show study statistics")

    p_del = sub.add_parser("delete", help="Delete a card by ID")
    p_del.add_argument("id", type=int)

    sub.add_parser("reset", help="Restore sample starter cards")

    ns = parser.parse_args(argv)
    if ns.command == "add":
        out, _ = app.handle_line(
            f"add {shlex.quote(ns.subject)} {shlex.quote(ns.question)} {shlex.quote(ns.answer)}"
        )
        print(out)
    elif ns.command == "list":
        print(app._cmd_list(ns.subject))
    elif ns.command == "due":
        print(app._cmd_due(ns.subject))
    elif ns.command == "stats":
        print(app._cmd_stats())
    elif ns.command == "delete":
        print(app._cmd_delete([str(ns.id)]))
    elif ns.command == "reset":
        print(app._cmd_reset())
    elif ns.command == "review":
        out = app._cmd_review(ns.subject)
        print(out)
        while app.in_quiz():
            try:
                resp = input(app.get_prompt())
            except (EOFError, KeyboardInterrupt):
                print("\n" + app._finish_quiz(stopped_early=True))
                break
            out, _ = app.handle_line(resp)
            if out:
                print(out)
    else:
        parser.print_help()
        return 1
    return 0


def main() -> None:
    app = FlashcardApp()
    if len(sys.argv) > 1:
        raise SystemExit(run_oneshot(app, sys.argv[1:]))
    run_interactive(app)


if __name__ == "__main__":
    main()
