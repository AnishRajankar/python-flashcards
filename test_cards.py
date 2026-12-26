"""Unit tests for study-cards-cli."""

import datetime as dt
import tempfile
import unittest
from pathlib import Path

import cards as store
from main import FlashcardApp


class TestCardsLogic(unittest.TestCase):
    def setUp(self) -> None:
        self.today = dt.date(2026, 12, 26)
        self.tmp = tempfile.TemporaryDirectory()
        self.data_path = Path(self.tmp.name) / "cards.json"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_add_save_and_reload(self) -> None:
        cards = []
        card = store.add_card(cards, "Python", "What is len()?", "Returns length.", today=self.today)
        store.save_cards(cards, self.data_path)

        reloaded = store.load_cards(self.data_path)
        self.assertEqual(len(reloaded), 1)
        self.assertEqual(reloaded[0]["id"], card["id"])
        self.assertEqual(reloaded[0]["box"], 1)
        self.assertEqual(reloaded[0]["next_review"], "2026-12-26")

    def test_leitner_promotion_and_reset(self) -> None:
        cards = []
        card = store.add_card(cards, "DSA", "Big-O of stack push?", "O(1)", today=self.today)

        store.review_card(card, got_it=True, today=self.today)
        self.assertEqual(card["box"], 2)
        self.assertEqual(card["next_review"], "2026-12-28")

        store.review_card(card, got_it=True, today=self.today)
        self.assertEqual(card["box"], 3)
        self.assertEqual(card["next_review"], "2026-12-30")

        store.review_card(card, got_it=False, today=self.today)
        self.assertEqual(card["box"], 1)
        self.assertEqual(card["next_review"], "2026-12-27")
        self.assertEqual(card["reviews"], 3)
        self.assertEqual(card["correct"], 2)

    def test_box_caps_at_five(self) -> None:
        cards = []
        card = store.add_card(cards, "OS", "RAM stands for?", "Random Access Memory", today=self.today)
        for _ in range(10):
            store.review_card(card, got_it=True, today=self.today)
        self.assertEqual(card["box"], 5)
        self.assertEqual(card["next_review"], "2027-01-09")

    def test_due_filter_and_delete(self) -> None:
        cards = []
        c1 = store.add_card(cards, "DSA", "Q1", "A1", today=self.today)
        c2 = store.add_card(cards, "Web", "Q2", "A2", today=self.today)
        store.review_card(c2, got_it=True, today=self.today)  # pushed to future

        due = store.get_due_cards(cards, today=self.today)
        self.assertEqual([c["id"] for c in due], [c1["id"]])

        self.assertTrue(store.delete_card(cards, c1["id"]))
        self.assertFalse(store.delete_card(cards, 999))
        self.assertEqual(len(cards), 1)

    def test_stats_calculation(self) -> None:
        cards = []
        c1 = store.add_card(cards, "DSA", "Q1", "A1", today=self.today)
        store.add_card(cards, "DSA", "Q2", "A2", today=self.today)
        store.review_card(c1, got_it=True, today=self.today)
        store.review_card(c1, got_it=False, today=self.today)

        stats = store.get_stats(cards, today=self.today)
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["due"], 1)  # c1 moved to tomorrow, c2 still due today
        self.assertEqual(stats["accuracy"], 50.0)

    def test_app_interactive_review_flow(self) -> None:
        store.save_cards([], self.data_path)
        app = FlashcardApp(data_path=self.data_path)
        out, _ = app.handle_line('add Python "What is dict?" "Key-value mapping"')
        self.assertIn("Added card #1", out)

        out, _ = app.handle_line("review")
        self.assertTrue(app.in_quiz())
        self.assertIn("What is dict?", out)

        out, _ = app.handle_line("")  # reveal answer
        self.assertIn("Key-value mapping", out)

        out, _ = app.handle_line("y")
        self.assertFalse(app.in_quiz())
        self.assertIn("1 right, 0 missed", out)

    def test_sample_cards_use_live_dates(self) -> None:
        sample = store.load_sample_cards(today=self.today)
        self.assertEqual(len(sample), 8)
        for card in sample:
            self.assertNotIn("DAY", card["next_review"])
            dt.date.fromisoformat(card["next_review"])
        # 6 due today or earlier, 2 scheduled ahead
        due = store.get_due_cards(sample, today=self.today)
        self.assertEqual(len(due), 6)


if __name__ == "__main__":
    unittest.main()
