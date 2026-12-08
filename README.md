# Flock Log

A local-first Python CLI for backyard chicken keepers who track eggs, feed,
molt, hen ages, predator events, and care notes in a paper notebook.

Flock Log turns those notes into useful answers:

- Feed cost per egg, calculated from real feed purchases and daily feed use.
- A declining-production flag that compares the last week with the prior three
  weeks and mentions molt, predators, and hen age as context.
- CSV and Markdown exports for backups, spreadsheets, or sharing with a
  veterinarian.
- Optional plain-English trend summaries through a local Ollama model or any
  OpenAI-compatible endpoint. No account or API key is required by default.

Everything lives in one readable JSON file. No cloud, no telemetry, no
subscription, no secrets.

## Why this exists

A keeper with six hens writes "4 eggs, 2 scoops layer pellets" in a spiral
notebook. By fall she cannot tell whether feed cost per egg has quietly climbed
or whether a drop to two eggs a day is molt, an aging hen, or a predator. Feed
receipts live in a different drawer. Flock Log keeps the daily record, the
purchase price, and the hen ages together, then does the arithmetic and flags a
real decline instead of making her page back by hand.

## Install

Requires Python 3.9 or newer. No runtime dependencies.

From this project folder:

```bash
cd backyard-chicken-flock-log-cli
python -m pip install -e .
flocklog --help
```

Or run it without installing:

```bash
cd backyard-chicken-flock-log-cli
python -m flocklog --help
```

## Usage

All commands below are copy-paste ready. The log defaults to `./flock.json`.
Set `FLOCKLOG_FILE` or pass `--file PATH` before the subcommand to use another
location.

### 1. Create a log and add your hens

```bash
python -m flocklog init
python -m flocklog hen add Nugget --hatch 2024-04-01
python -m flocklog hen add Pepper --hatch 2025-05-10
python -m flocklog hen list
```

### 2. Record a feed purchase

Feed cost per egg is based on the most recent purchase on or before each day.

```bash
python -m flocklog feed add 2026-06-01 --kg 20 --cost 36
```

### 3. Record daily eggs, feed, molt, predators, and care

```bash
python -m flocklog log 2026-06-01 --eggs 4 --feed-kg 0.45 --note "evening check"
python -m flocklog log 2026-06-02 --eggs 3 --feed-kg 0.45
python -m flocklog log 2026-06-03 --eggs 2 --molt --treatment "Extra oyster shell"
python -m flocklog log 2026-06-04 --predator --note "hawk on fence line"
```

Running `log` again for the same date merges the new fields instead of creating
a duplicate day.

### 4. See production, cost, hen ages, and the trend flag

```bash
python -m flocklog stats
python -m flocklog stats --window 60
```

Example output:

```text
Eggs collected : 54
Eggs per day   : 3.18 (recorded days only)
Feed used      : 7.65 kg
Feed price     : $1.80/kg
Feed spend     : $13.77
Feed cost/egg  : $0.26
Molt days      : 1

Production DECLINING: Eggs per recorded day fell from 4.00 to 2.00 (50% drop).
```

The decline check compares the most recent 7 recorded days with the previous 21
days. It only fires when both windows have at least 4 recorded days, the drop is
at least 20%, and the absolute drop is at least 0.5 eggs per day. This keeps
small, noisy notebooks from producing false alarms.

### 5. Export CSV or Markdown

```bash
python -m flocklog export --format csv --out exports/flock.csv
python -m flocklog export --format markdown --out exports/flock.md
```

Omit `--out` to print to the terminal:

```bash
python -m flocklog export --format markdown
```

### 6. Optional local-AI trend summary

The default endpoint is a local Ollama server at `http://localhost:11434/v1`
using the model `llama3.2`. Start Ollama first, then run:

```bash
python -m flocklog summarize
python -m flocklog summarize --model llama3.1 --window 60
```

Use any OpenAI-compatible server with `--url` or environment variables:

```bash
export FLOCKLOG_LLM_URL="http://localhost:11434/v1"
export FLOCKLOG_LLM_MODEL="llama3.2"
python -m flocklog summarize
```

If your server needs a bearer token, provide it through the environment only.
It is never written to the log file:

```bash
export FLOCKLOG_LLM_API_KEY="your-token-here"
```

The summary is educational record-keeping commentary, not veterinary advice.

## Command reference

| Command | Purpose |
| --- | --- |
| `flocklog init [--force]` | Create an empty log. |
| `flocklog hen add NAME --hatch YYYY-MM-DD [--status active\|retired\|lost]` | Add a hen and hatch date. |
| `flocklog hen list` | Show hens and computed ages. |
| `flocklog feed add DATE --kg N --cost N` | Record a feed purchase. |
| `flocklog log DATE [--eggs N] [--feed-kg N] [--molt] [--predator] [--note TEXT] [--treatment TEXT]` | Record or merge a day. |
| `flocklog stats [--window DAYS]` | Summarize production, cost, ages, and trend. |
| `flocklog export --format csv\|markdown [--out PATH]` | Export records and summary. |
| `flocklog summarize [--window DAYS] [--url URL] [--model NAME]` | Optional OpenAI-compatible summary. |

Global option: `--file PATH` before the subcommand, or the `FLOCKLOG_FILE`
environment variable.

## Data format

The log is a single JSON object with `hens`, `entries`, and `feed_purchases`
arrays. It is plain text, easy to back up, and safe to edit by hand. A purchase
of 20 kg for $36 sets the price at $1.80/kg for later days until a newer
purchase replaces it. Feed cost per egg is feed cost divided by eggs over the
chosen window, using the price in effect on each recorded day.

## Privacy and safety

- No network calls except the optional `summarize` command you invoke yourself.
- No accounts, analytics, or telemetry.
- No API keys or personal data are stored in the log. Read optional credentials
  from the environment only.
- The JSON log is yours. Keep backups with any file-sync tool you trust.

## Development and tests

The test suite runs fully offline with pytest and does not contact any model
server.

```bash
python -m pip install -e ".[test]"
python -m pytest -q
```

## Education only

Flock Log is an educational record-keeping tool. It does not diagnose illness
and is not veterinary advice. For flock health concerns, consult a licensed
veterinarian.

## License

MIT. See [LICENSE](LICENSE).

Built and maintained by Asdale Dynamics, LLC.
