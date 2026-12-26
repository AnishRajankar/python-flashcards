# study-cards-cli



A lightweight Python CLI flashcard tool that uses JSON for storage and the 5-box Leitner spaced-repetition method to schedule reviews. Includes a browser demo powered by Pyodide (Python compiled to WebAssembly) so it can run directly on GitHub Pages.

## Features

- Add, list, filter by subject, and delete flashcards stored in a readable JSON file (`data/cards.json`)
- Automatic spaced-repetition scheduling using 5 Leitner boxes
- Interactive review session (`review`) that quizzes due cards and updates box levels
- Study statistics (`stats`) showing due count, overall accuracy, box distribution, and per-subject breakdown
- Supports both an interactive shell and one-shot CLI commands
- Zero third-party Python dependencies (standard library only)

## How the Leitner System Works

Every new card starts in **Box 1**. Each box sets how many days later you review the card again:

| Box | Next Review Interval |
| --- | --- |
| 1 | 1 day |
| 2 | 2 days |
| 3 | 4 days |
| 4 | 7 days |
| 5 | 14 days |

- Answer **correctly (`y`)** -> card moves up one box (capped at Box 5).
- Answer **incorrectly (`n`)** -> card drops back to Box 1 so you see it again tomorrow.

## JSON Format

Cards are saved in `data/cards.json` (initialized automatically from `sample_cards.json` on first run):

```json
{
  "id": 1,
  "subject": "DSA",
  "question": "What is the time complexity of binary search on a sorted array?",
  "answer": "O(log n), because each step cuts the remaining search range in half.",
  "box": 1,
  "next_review": "2026-12-26",
  "reviews": 1,
  "correct": 0
}
```

## Project Structure

```text
study-cards-cli/
├── cards.py            # JSON storage, Leitner scheduling, and stats logic
├── main.py             # CLI command handler (interactive shell + argparse)
├── sample_cards.json   # Starter deck loaded automatically on first run
├── test_cards.py       # Unit tests (unittest)
├── index.html          # Browser CLI demo via Pyodide (WebAssembly)
└── README.md
```

## Running Locally

Requires Python 3.10+.

```bash
# Start interactive shell
python main.py

# Or run one-shot commands
python main.py add --subject "Python" --q "What does len() do?" --a "Returns the number of items."
python main.py due
python main.py review
python main.py stats
python main.py list --subject Python
python main.py delete 1
```

Interactive commands:

```text
add <subject> "<question>" "<answer>"
list [subject]
due [subject]
review [subject]
stats
delete <id>
reset
help
quit
```

## Running the Live Browser Demo (GitHub Pages)

`index.html` loads the exact same `cards.py`, `main.py`, and `sample_cards.json` files inside **Pyodide** (CPython compiled to WebAssembly via Emscripten) and persists changes to browser `localStorage`.

- **Test locally:**
  ```bash
  python -m http.server 8000
  ```
  Then open `http://localhost:8000` in your browser.
- **Deploy on GitHub Pages:**
  Push this folder as a GitHub repo -> **Settings -> Pages -> Deploy from a branch** -> select `main` and `/ (root)`.

## Running Tests

```bash
python -m unittest test_cards.py -v
```
