# Status

## What was built

`flocklog`, a local-first Python CLI for backyard chicken keepers. It stores
hens, daily eggs and feed, feed purchases, molt, predator events, and treatment
notes in one readable JSON file.

Features:

- Hen registry with hatch dates and computed ages.
- Daily log with merge-on-same-date behavior.
- Feed purchases that set the price per kg used for daily feed cost.
- Feed cost per egg over a configurable window.
- Declining-production flag comparing the latest 7 recorded days with the prior
  21 days, with molt, predator, and hen-age context.
- CSV and Markdown export, including a summary and care-note sections.
- Optional OpenAI-compatible trend summary, defaulting to local Ollama at
  `http://localhost:11434/v1` with model `llama3.2`. Credentials are read from
  the environment only.
- No runtime dependencies; standard library only.

Files: `flocklog/` package (`store.py`, `analysis.py`, `export.py`,
`summarizer.py`, `cli.py`), `tests/` pytest suite, `README.md`, `LICENSE`,
`pyproject.toml`, `idea.md`.

## How to run it

From this folder:

```bash
python -m flocklog init
python -m flocklog hen add Nugget --hatch 2024-04-01
python -m flocklog feed add 2026-06-01 --kg 20 --cost 36
python -m flocklog log 2026-06-01 --eggs 4 --feed-kg 0.45 --note "evening check"
python -m flocklog stats
python -m flocklog export --format csv --out exports/flock.csv
```

Optional editable install:

```bash
python -m pip install -e ".[test]"
flocklog --help
```

Optional local summary:

```bash
python -m flocklog summarize
```

## Verification results

- `python -m pytest -q` -> **38 passed** offline, no network calls.
- `python -m compileall -q flocklog` -> clean.
- Manual smoke run with two hens, a 20 kg purchase, 17 daily entries, molt and
  treatment notes: `stats` reported 54 eggs, $1.80/kg feed, $0.26 feed cost per
  egg, and a correct DECLINING flag (4.00 to 2.00 eggs/day). Markdown and CSV
  exports were written and inspected successfully.
- README Usage commands were exercised during the smoke run.
- LICENSE copyright line is exactly `Copyright (c) 2026 Asdale Dynamics, LLC`.

## Known gaps

- Eggs are recorded for the flock, not attributed to individual hens.
- Feed cost uses the latest purchase price on or before each day, not a weighted
  average across overlapping purchases.
- Hen ages use whole years and approximate 30-day months for display.
- The optional summary requires the user to run Ollama or another compatible
  server; the core tool never needs it.
- No shell completions, TUI, or graphical interface.
- No import path from existing spreadsheet or notebook formats.
- Educational record keeping only; no diagnosis or veterinary advice.
