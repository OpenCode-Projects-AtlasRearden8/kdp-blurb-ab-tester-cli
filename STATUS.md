# STATUS

_Last updated: 2026-11-25_

## What was built

`kdp-blurb-ab` is a local-first Python CLI that compares two or more Amazon KDP
book blurb variants. It is packaged as `kdp-blurb-ab-tester`, supports Python
3.10+, and has no runtime dependencies.

Implemented:

- Hook-length scoring for the opening sentence, with word and character counts.
- Readability scoring with Flesch Reading Ease, Flesch-Kincaid grade, average
  sentence length, and an accent-aware syllable estimate. The score is a 60/40
  blend of grade and reading ease, with both shown in reports.
- Unicode-aware word tokenization, including accented words, contractions, and
  hyphenated compounds.
- Cliché density scoring against a curated watchlist, with per-phrase hit counts.
- CTA clarity scoring for strong and weak action phrases plus placement in the
  blurb.
- Weighted overall score, readiness bands, ranking, and tie handling.
- Side-by-side Markdown reports with per-variant details, original text,
  methodology, and optional rewrite suggestions.
- Machine-readable JSON reports with schema version, settings, ranking,
  diagnostics, and rewrite metadata.
- UTF-8 file input, named variant files, inline variants, and stdin. Named files
  can use `NAME=-` for stdin, and duplicate stdin is rejected clearly.
- Flexible argument order through `parse_intermixed_args`, so options can appear
  between file arguments.
- Markdown, JSON, or both output formats; single-file and directory output.
- Optional rewrite suggestions through an OpenAI-compatible local endpoint.
  Defaults to Ollama at `http://localhost:11434/v1` with `llama3.2`.
- Rewrite prompts use separate system and user messages, mark the blurb as
  untrusted data, and instruct the model not to invent facts, reviews, or claims.
- No API-key handling, no credential storage, no telemetry, and proxy environment
  variables are ignored for local endpoint requests.
- Friendly validation and graceful behavior when the local rewrite endpoint is
  unavailable.
- Dynamic package version from `kdp_blurb_ab.__version__`.
- MIT license and Asdale Dynamics, LLC attribution in the README.
- No `.github/workflows` files, no remote repositories, and no publishing steps.

The README now covers the workflow, scoring targets, report formats, privacy,
troubleshooting, exit codes, development commands, and limits in plain English.

## How to run

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -e .
kdp-blurb-ab examples/blurb-a.txt examples/blurb-b.txt
```

JSON report:

```bash
kdp-blurb-ab examples/blurb-a.txt examples/blurb-b.txt --format json
```

Both formats:

```bash
kdp-blurb-ab examples/blurb-a.txt examples/blurb-b.txt \
  --format both --output reports/
```

Optional local rewrite suggestions:

```bash
ollama serve
ollama pull llama3.2
kdp-blurb-ab examples/blurb-a.txt examples/blurb-b.txt --suggest
```

Use `kdp-blurb-ab --help` for all options.

## Verification results

Verified in this workspace on 2026-11-25:

- `python3 -m pytest -q` — **87 passed**.
- `ruff check .` — **All checks passed**.
- `mypy` — **Success: no issues found in 7 source files**.
- `.venv/bin/python -m build --no-isolation` — built both the wheel and sdist
  successfully with dynamic version metadata.
- Wheel smoke test in a clean virtual environment — `kdp-blurb-ab --version`
  returned `0.1.0`; a sample JSON comparison returned the expected winner,
  readability score, and reading-ease settings.
- CLI smoke tests covered Markdown, JSON, `--format both`, `--output -`, inline
  variants, named files, three variants, stdin, named stdin, and input validation.
- Rewrite-client tests used a throwaway localhost OpenAI-compatible server and
  verified system/user message roles, request shape, no `Authorization` header,
  response parsing, proxy bypass, timeout validation, and error handling.
- A live default Ollama endpoint was reachable in the environment but did not
  have the `llama3.2` model loaded; the CLI handled the HTTP 404 gracefully,
  kept the comparison output, and exited successfully with warnings.

## Known gaps

- Scores are heuristics, not sales predictions. Reader or ad testing is still
  required.
- The syllable counter is approximate, especially for unusual names and words
  with multiple adjacent vowels, so readability values are directional.
- The cliché watchlist is curated and finite; unflagged phrasing is not
  automatically fresh.
- CTA detection is pattern-based. It can miss unusual calls to action or flag a
  non-imperative use of words such as "buy".
- The hook score measures length only; a short hook can still be weak.
- The optional rewrite feature requires a user-managed local endpoint and model.
  It does not retry, stream, or manage models automatically.
- Rewrite failures are non-fatal by design; the report records the error and the
  CLI exits 0 after printing a warning.
- `--format both` requires `--output DIR`; it does not guess a location.
- No automated KDP integration, cover analysis, keyword research, or live A/B
  ad testing is included.

## License

MIT. Copyright (c) 2026 Asdale Dynamics, LLC.
