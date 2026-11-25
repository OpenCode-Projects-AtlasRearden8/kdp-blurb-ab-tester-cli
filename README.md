# KDP Blurb A/B Tester

A local-first command-line tool for independent authors who want a clearer
Amazon KDP blurb. Compare two or more variants, see where each one is strong or
weak, and get a Markdown or JSON report you can keep with your launch notes.

Built by **Asdale Dynamics, LLC**.

The tool checks four practical signals:

- **Hook length** — is the opening sentence short enough to pull a reader in?
- **Readability** — Flesch-Kincaid grade, reading ease, sentence length, and syllables.
- **Cliché density** — hits from a curated watchlist of overused blurb phrases.
- **CTA clarity** — is there a direct buy/read action, and does it land at the end?

It is a triage tool, not a sales predictor. Use it to choose what to edit, then
validate the final blurb with real readers or a small ad sample.

## Why it exists

Most blurb advice is either a generic checklist or a paid black box. This tool
shows the scoring rules, runs entirely on your machine, and keeps your drafts
out of someone else's database. No account, no API key, and no telemetry.

## Install

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -e .
```

Verify the command:

```bash
kdp-blurb-ab --version
```

## Quick start

Compare two UTF-8 text files. The file stem becomes the variant label.

```bash
kdp-blurb-ab examples/blurb-a.txt examples/blurb-b.txt
```

Or pass blurbs inline:

```bash
kdp-blurb-ab \
  --variant "A=A missing recipe. A dead chef. A town with too many secrets." \
  --variant "B=In a world where every neighbor has a secret..."
```

Example output excerpt:

```text
## Side-by-side

| Check | blurb-a | blurb-b |
|:------|:--:|:--:|
| **Overall** | **100/100**<br>Ready to test | **70/100**<br>Strong |
| Hook length (30%) | 100/100<br>14 words | 100/100<br>16 words |
| Readability (25%) | 100/100<br>grade 7.6 | 98/100<br>grade 9.1 |
| Cliché density (20%) | 100/100<br>0.0 per 100 words | 0/100<br>16.7 per 100 words |
| CTA clarity (25%) | 100/100<br>strong | 60/100<br>weak |
```

Each variant also gets a details section with the flagged phrases, the detected
CTA, and the original text in a collapsible block.

## Common commands

Write Markdown to a file:

```bash
kdp-blurb-ab a.txt b.txt --output comparison.md
```

Get machine-readable JSON:

```bash
kdp-blurb-ab a.txt b.txt --format json
kdp-blurb-ab a.txt b.txt --format json --output comparison.json
```

Write both report formats at once:

```bash
kdp-blurb-ab a.txt b.txt --format both --output reports/
# reports/comparison.md
# reports/comparison.json
```

Use named files or mix file and inline input:

```bash
kdp-blurb-ab --variant-file "Version A=drafts/a.txt" --variant "Version B=Short copy"
```

Read one variant from stdin:

```bash
cat draft.txt | kdp-blurb-ab - examples/other.txt
```

Run `kdp-blurb-ab --help` for every option.

## Optional local rewrite suggestions

Add `--suggest` to ask a local OpenAI-compatible endpoint for an improved blurb.
The default is Ollama at `http://localhost:11434/v1` with the `llama3.2` model.
No API key is read or sent. No cloud service is contacted.

```bash
ollama serve
ollama pull llama3.2

kdp-blurb-ab a.txt b.txt --suggest
```

Use a different local endpoint or model:

```bash
kdp-blurb-ab a.txt b.txt --suggest \
  --endpoint http://localhost:1234/v1 \
  --model local-model-name
```

The endpoint must be an OpenAI-compatible `chat/completions` service. A base
URL ending in `/v1` is expanded automatically. Credentials in URLs are rejected
by design; the tool has no API-key path.

If the local endpoint is unavailable, the comparison still runs. Each failed
rewrite is marked as unavailable in the report, and a warning goes to stderr.
Review every AI suggestion before using it. The prompt tells the model not to
invent plot details, reviews, awards, or sales claims, but you are still the
editor.

## How the scores work

Each signal is scored 0-100. The overall score is a weighted average.

| Signal | Weight | Method | Ideal |
|:--|--:|:--|:--|
| Hook length | 30% | Words in the first sentence | 6-20 words |
| Readability | 25% | Flesch-Kincaid grade, with sentence and syllable stats shown | Grade 5-9 |
| Cliché density | 20% | Watchlist hits per 100 words, 18-point penalty each | 0 hits |
| CTA clarity | 25% | Strong or weak action phrase and its placement | Strong action in final third |

Bands: **Ready to test** (85+), **Strong** (70-84), **Needs polish** (55-69),
**Needs work** (below 55).

Limits worth knowing:

- Syllables are estimated with a lightweight heuristic, so reading ease and
  grade level are directional.
- The cliché list is curated, not exhaustive. A phrase not on the list is not
  automatically fresh.
- The CTA detector looks for common direct actions, not meaning.
- A high score cannot prove a blurb will sell. It can only help you spot
  fixable friction before you spend money on a test.

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest
ruff check .
mypy
```

The test suite uses no external network and no API keys. Rewrite-client tests
run against a throwaway localhost HTTP server to verify request shape, response
parsing, and error handling.

Project layout:

```text
src/kdp_blurb_ab/
  analysis.py   scoring and text heuristics
  report.py     Markdown and JSON renderers
  rewrite.py    optional OpenAI-compatible local client
  cli.py        argument parsing, input loading, output writing
tests/
examples/
```

## License

MIT. See [LICENSE](LICENSE).

Copyright (c) 2026 Asdale Dynamics, LLC.
