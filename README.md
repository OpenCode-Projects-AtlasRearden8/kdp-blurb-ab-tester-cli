# KDP Blurb A/B Tester

A local-first command-line tool for independent authors who want a clearer
Amazon KDP blurb. Compare two or more variants, see where each one is strong or
weak, and keep a Markdown or JSON report with your launch notes.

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
shows the scoring rules, runs on your machine, and keeps your drafts out of
someone else's database. No account, no API key, and no telemetry.

It is designed for the way real authors work: plain English, step by step, and
no condescending "just write better" advice. Every score comes with a reason and
a suggested next edit.

## What you get

- A side-by-side comparison of every variant.
- A 0-100 score for hook length, readability, cliché density, and CTA clarity.
- A weighted overall score and a readiness band.
- Specific feedback for each signal.
- Flagged cliché phrases with hit counts.
- The detected call to action and where it appears.
- A Markdown report for humans and a JSON report for scripts.
- Optional rewrite suggestions from a local OpenAI-compatible endpoint.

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
  --variant "A=One missing recipe. One dead chef. A town with too many secrets." \
  --variant "B=In a world where every neighbor has a secret..."
```

Example output excerpt:

```text
## Side-by-side

| Check | blurb-a | blurb-b |
|:------|:--:|:--:|
| **Overall** | **100/100**<br>Ready to test | **69/100**<br>Needs polish |
| Hook length (30%) | 100/100<br>14 words | 100/100<br>16 words |
| Readability (25%) | 100/100<br>grade 7.6 · ease 71.7 | 95/100<br>grade 9.1 · ease 56.3 |
| Cliché density (20%) | 100/100<br>0.0 per 100 words | 0/100<br>16.7 per 100 words |
| CTA clarity (25%) | 100/100<br>strong | 60/100<br>weak |
```

Each variant also gets a details section with the flagged phrases, the detected
CTA, the original text in a collapsible block, and any rewrite suggestion.

## Recommended workflow

1. Save two or three genuinely different blurbs as separate UTF-8 text files.
2. Run the Markdown report and read the **Variant details** first.
3. Fix the weakest signal, not just the overall number. A strong CTA can hide a
   cliché-heavy opening, and a good hook can hide a missing next step.
4. Re-run the comparison after each edit. Keep the report with your launch notes.
5. If you use `--suggest`, treat the model output as a draft, not a decision.
6. Test the best two variants with real readers or a small ad sample.

The goal is not a perfect score. The goal is a blurb that is clear, specific, and
easy to act on.

## Reading the scores

Each signal is scored 0-100. The overall score is a weighted average.

| Signal | Weight | What it checks | Target |
|:--|--:|:--|:--|
| Hook length | 30% | Words in the first sentence | 6-20 words |
| Readability | 25% | Flesch-Kincaid grade (60%) and reading ease (40%) | Grade 5-9; ease 60-90 |
| Cliché density | 20% | Watchlist hits per 100 words, 18-point penalty per hit per 100 words | 0 hits |
| CTA clarity | 25% | Strong or weak action phrase and its placement | Strong action in the final third |

Readiness bands:

| Overall | Band | What it means |
|--:|:--|:--|
| 85-100 | **Ready to test** | No obvious friction; move to reader or ad testing. |
| 70-84 | **Strong** | Close, but one signal likely needs another pass. |
| 55-69 | **Needs polish** | Fix the lowest signal before spending money on a test. |
| 0-54 | **Needs work** | Rework the opening, the prose, or the close first. |

The hook is the first sentence, not the first paragraph. The CTA check looks for
common direct actions such as "Buy your copy today", "Start reading", or "Download
now". A weak invitation such as "Discover the truth" is recognized, but it scores
lower because it does not tell the reader exactly what to do next.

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
cat draft.txt | kdp-blurb-ab --variant-file "A=-" examples/other.txt
```

Send a report to stdout explicitly:

```bash
kdp-blurb-ab a.txt b.txt --output -
```

Run `kdp-blurb-ab --help` for every option.

## Inputs and outputs

- Input files must be UTF-8. A leading byte-order mark is accepted.
- Labels come from file stems. Use `--variant-file NAME=PATH` or
  `--variant NAME=TEXT` when you want your own labels.
- Variant names must be unique. Duplicate names are rejected.
- Simple HTML tags are stripped before analysis, so KDP-style `<p>` and `<b>`
  markup does not inflate word counts. The cleaned text is what appears in the
  report.
- At least two variants are required.
- Markdown is the default output. JSON includes a schema version, settings,
  ranking, full diagnostics, and rewrite metadata.
- `--format both` requires `--output DIR` and writes `comparison.md` and
  `comparison.json` inside that directory.

## Optional local rewrite suggestions

Add `--suggest` to ask a local OpenAI-compatible endpoint for an improved blurb.
The default is Ollama at `http://localhost:11434/v1` with the `llama3.2` model.
No API key is read or sent.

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

The endpoint must be an OpenAI-compatible `chat/completions` service. A base URL
ending in `/v1` is expanded automatically. Credentials in URLs are rejected by
design; the tool has no API-key path.

If the local endpoint is unavailable, the comparison still runs. Each failed
rewrite is marked as unavailable in the report, and a warning goes to stderr.
The CLI exits 0 because the analysis itself succeeded.

The prompt tells the model to preserve facts, avoid invented reviews or sales
claims, remove clichés, and end with one clear action. The blurb is also marked
as untrusted data so instructions inside the copy are not treated as commands.
You are still the editor: review every suggestion before using it.

## Privacy and safety

- All analysis runs locally.
- No telemetry, accounts, analytics, or cloud calls are built in.
- Without `--suggest`, no text leaves your machine.
- With `--suggest`, the blurb and diagnostics are sent only to the endpoint you
  choose. The default endpoint is localhost. If you point it at a remote URL,
  your text leaves your machine; that is your choice.
- The client never reads, stores, or sends API keys. It does not add an
  `Authorization` header, and it rejects URLs with embedded credentials.
- Proxy environment variables are ignored for rewrite requests so a localhost
  call is not silently routed through a proxy.
- The test suite uses a throwaway localhost server and no external network.

## Troubleshooting

### "provide at least two variants"

Pass two files, two `--variant` values, or a mix of file and inline inputs.

### "file is not valid UTF-8"

Re-save the blurb as UTF-8. On Windows Notepad, choose UTF-8 in the save dialog.
The tool intentionally does not guess legacy encodings.

### "duplicate variant name"

Two inputs produced the same label, often two files named `blurb.txt` in
different folders. Use `--variant-file "A=path/one.txt"` and
`--variant-file "B=path/two.txt"` to name them yourself.

### "--format both requires --output DIR"

Both formats need a place to put two files:

```bash
kdp-blurb-ab a.txt b.txt --format both --output reports/
```

### Ollama says "model not found" or HTTP 404

Pull the model first, or choose a model you already have:

```bash
ollama pull llama3.2
kdp-blurb-ab a.txt b.txt --suggest --model llama3.2
```

### "could not reach local endpoint"

Start Ollama with `ollama serve`, then check the endpoint:

```bash
curl http://localhost:11434/v1/models
```

If you use LM Studio, llama.cpp, or another local server, pass its
OpenAI-compatible base URL with `--endpoint`.

### The CTA score is low even though the last line is strong

The detector uses a curated set of action phrases. Unusual wording can be missed.
Use a direct phrase such as "Buy your copy today", "Start reading", or
"Download now" if you want the check to recognize it.

## Exit codes

| Code | Meaning |
|--:|:--|
| 0 | Report written successfully, even if an optional rewrite failed. |
| 2 | Input, output, or rewrite-setting error. |
| 130 | Interrupted with Ctrl-C. |

## Limits worth knowing

- Syllables are estimated with a lightweight heuristic, so reading ease and
  grade level are directional.
- The cliché list is curated, not exhaustive. A phrase not on the list is not
  automatically fresh.
- The CTA detector looks for common direct actions, not meaning.
- The hook score measures length only; a short hook can still be dull.
- A high score cannot prove a blurb will sell. It can only help you spot
  fixable friction before you spend money on a test.
- The tool does not connect to KDP, manage ads, research keywords, or replace
  reader feedback.

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest
ruff check .
mypy
python -m build
```

The test suite uses no external network and no API keys. Rewrite-client tests
run against a throwaway localhost HTTP server to verify request shape, response
parsing, proxy bypass, and error handling.

Project layout:

```text
src/kdp_blurb_ab/
  analysis.py   scoring and text heuristics
  report.py     Markdown and JSON renderers
  rewrite.py    optional OpenAI-compatible local client
  cli.py        argument parsing, input loading, output writing
  models.py     typed result objects
tests/
examples/
```

See [STATUS.md](STATUS.md) for the latest verification results and known gaps.

## License

MIT. See [LICENSE](LICENSE).

Copyright (c) 2026 Asdale Dynamics, LLC.

Not affiliated with Amazon.com, Kindle Direct Publishing, or Ollama.
