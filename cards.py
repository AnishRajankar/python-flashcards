"""Core flashcard storage and Leitner spaced-repetition logic."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

# Leitner boxes 1..5 -> days until the next review
BOX_INTERVALS = {
    1: 1,
    2: 2,
    3: 4,
    4: 7,
    5: 14,
}

DEFAULT_DATA_PATH = Path(__file__).parent / "data" / "cards.json"
SAMPLE_DATA_PATH = Path(__file__).parent / "sample_cards.json"


def today_str(today: dt.date | None = None) -> str:
    return (today or dt.date.today()).isoformat()


def _resolve_sample_dates(
    entries: list[dict[str, Any]],
    today: dt.date | None = None,
) -> list[dict[str, Any]]:
    """Turn relative markers like DAY-2 or DAY+5 into real YYYY-MM-DD dates."""
    base = today or dt.date.today()
    resolved = []
    for item in entries:
        copy = dict(item)
        val = str(copy.get("next_review", ""))
        if val.startswith("DAY-"):
            days_ago = int(val.split("-", 1)[1])
            copy["next_review"] = (base - dt.timedelta(days=days_ago)).isoformat()
        elif val.startswith("DAY+"):
            days_ahead = int(val.split("+", 1)[1])
            copy["next_review"] = (base + dt.timedelta(days=days_ahead)).isoformat()
        resolved.append(copy)
    return resolved


def load_sample_cards(today: dt.date | None = None) -> list[dict[str, Any]]:
    """Load starter cards with dates computed relative to today."""
    if not SAMPLE_DATA_PATH.exists():
        return []
    raw = json.loads(SAMPLE_DATA_PATH.read_text(encoding="utf-8"))
    return _resolve_sample_dates(raw, today=today)


def load_cards(path: Path = DEFAULT_DATA_PATH) -> list[dict[str, Any]]:
    """Load flashcards from JSON. Creates the file from sample_cards.json if missing."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        if path == DEFAULT_DATA_PATH and SAMPLE_DATA_PATH.exists():
            sample = load_sample_cards()
            save_cards(sample, path)
            return sample
        save_cards([], path)
        return []

    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return []
    return json.loads(raw)


def save_cards(cards: list[dict[str, Any]], path: Path = DEFAULT_DATA_PATH) -> None:
    """Write flashcards to a readable JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cards, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def next_id(cards: list[dict[str, Any]]) -> int:
    return max((c["id"] for c in cards), default=0) + 1


def add_card(
    cards: list[dict[str, Any]],
    subject: str,
    question: str,
    answer: str,
    today: dt.date | None = None,
) -> dict[str, Any]:
    subject = subject.strip()
    question = question.strip()
    answer = answer.strip()
    if not subject or not question or not answer:
        raise ValueError("Subject, question, and answer cannot be empty.")

    card = {
        "id": next_id(cards),
        "subject": subject,
        "question": question,
        "answer": answer,
        "box": 1,
        "next_review": today_str(today),
        "reviews": 0,
        "correct": 0,
    }
    cards.append(card)
    return card


def find_card(cards: list[dict[str, Any]], card_id: int) -> dict[str, Any] | None:
    for card in cards:
        if card["id"] == card_id:
            return card
    return None


def delete_card(cards: list[dict[str, Any]], card_id: int) -> bool:
    for idx, card in enumerate(cards):
        if card["id"] == card_id:
            cards.pop(idx)
            return True
    return False


def get_due_cards(
    cards: list[dict[str, Any]],
    subject: str | None = None,
    today: dt.date | None = None,
) -> list[dict[str, Any]]:
    """Return cards whose next_review date is today or earlier."""
    cutoff = today_str(today)
    due = [c for c in cards if c.get("next_review", cutoff) <= cutoff]
    if subject:
        needle = subject.strip().lower()
        due = [c for c in due if c["subject"].lower() == needle]
    # Show weaker boxes first so harder cards appear early
    due.sort(key=lambda c: (c["box"], c["next_review"], c["id"]))
    return due


def review_card(
    card: dict[str, Any],
    got_it: bool,
    today: dt.date | None = None,
) -> dict[str, Any]:
    """Update a card using the 5-box Leitner spaced-repetition rule."""
    current_date = today or dt.date.today()
    card["reviews"] = card.get("reviews", 0) + 1

    if got_it:
        card["correct"] = card.get("correct", 0) + 1
        card["box"] = min(card.get("box", 1) + 1, 5)
    else:
        card["box"] = 1

    days_wait = BOX_INTERVALS[card["box"]]
    card["next_review"] = (current_date + dt.timedelta(days=days_wait)).isoformat()
    return card


def get_stats(
    cards: list[dict[str, Any]],
    today: dt.date | None = None,
) -> dict[str, Any]:
    due_count = len(get_due_cards(cards, today=today))
    total_reviews = sum(c.get("reviews", 0) for c in cards)
    total_correct = sum(c.get("correct", 0) for c in cards)
    accuracy = (total_correct / total_reviews * 100) if total_reviews else 0.0

    by_box = {box: 0 for box in BOX_INTERVALS}
    by_subject: dict[str, dict[str, int]] = {}
    cutoff = today_str(today)

    for card in cards:
        box = card.get("box", 1)
        by_box[box] = by_box.get(box, 0) + 1

        subj = card["subject"]
        info = by_subject.setdefault(subj, {"total": 0, "due": 0})
        info["total"] += 1
        if card.get("next_review", cutoff) <= cutoff:
            info["due"] += 1

    return {
        "total": len(cards),
        "due": due_count,
        "total_reviews": total_reviews,
        "total_correct": total_correct,
        "accuracy": round(accuracy, 1),
        "by_box": by_box,
        "by_subject": by_subject,
    }
