"""Command-line interface for the KDP blurb A/B tester."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, replace
from pathlib import Path

from . import __version__
from .analysis import analyze_variant
from .models import RewriteMetadata, VariantAnalysis
from .report import render_json, render_markdown
from .rewrite import RewriteClient, RewriteError

DEFAULT_ENDPOINT = "http://localhost:11434/v1"
DEFAULT_MODEL = "llama3.2"

EXAMPLES = """\
examples:
  kdp-blurb-ab examples/blurb-a.txt examples/blurb-b.txt
  kdp-blurb-ab --variant "A=Your first blurb" --variant "B=Your second blurb"
  kdp-blurb-ab a.txt b.txt --format json --output comparison.json
  kdp-blurb-ab a.txt b.txt --format both --output reports/
  kdp-blurb-ab a.txt b.txt --suggest --model llama3.2
"""


class UserError(RuntimeError):
    """A friendly, user-correctable input or output error."""


@dataclass(frozen=True)
class LoadedVariant:
    name: str
    text: str
    source: str


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kdp-blurb-ab",
        description=(
            "Compare KDP book blurb variants for hook length, readability, "
            "cliché density, and CTA clarity. Local-first and key-free."
        ),
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "files",
        nargs="*",
        metavar="FILE",
        help="UTF-8 blurb text files. Labels come from the file stem; use '-' for stdin.",
    )
    parser.add_argument(
        "--variant",
        action="append",
        default=[],
        metavar="NAME=TEXT",
        help="Inline blurb variant. Repeat for each variant.",
    )
    parser.add_argument(
        "--variant-file",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="Named blurb file. Repeat for each variant; use NAME=- for stdin.",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=("markdown", "json", "both"),
        default="markdown",
        help="Report format (default: markdown). 'both' requires --output DIR.",
    )
    parser.add_argument(
        "-o",
        "--output",
        metavar="PATH",
        help="Write to a file instead of stdout. For 'both', PATH is a directory.",
    )
    parser.add_argument(
        "-s",
        "--suggest",
        action="store_true",
        help="Request rewrite suggestions from a local OpenAI-compatible endpoint.",
    )
    parser.add_argument(
        "--endpoint",
        default=DEFAULT_ENDPOINT,
        metavar="URL",
        help=f"Local OpenAI-compatible base URL (default: {DEFAULT_ENDPOINT}).",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        metavar="NAME",
        help=f"Model name for rewrite suggestions (default: {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=60.0,
        metavar="SECONDS",
        help="Timeout for each local rewrite request (default: 60).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _validate_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise UserError("variant names must not be empty")
    if len(cleaned) > 80:
        raise UserError("variant names must be 80 characters or fewer")
    if any(character in cleaned for character in "\r\n\t"):
        raise UserError("variant names must not contain tabs or newlines")
    return cleaned


def _split_assignment(raw: str, flag: str) -> tuple[str, str]:
    if "=" not in raw:
        raise UserError(f"{flag} expects NAME=VALUE, got {raw!r}")
    name, value = raw.split("=", 1)
    return _validate_name(name), value


def _read_path(path_text: str) -> str:
    if path_text == "-":
        return sys.stdin.read()
    if not path_text.strip():
        raise UserError("path must not be empty")
    path = Path(path_text)
    if not path.exists():
        raise UserError(f"file not found: {path}")
    if path.is_dir():
        raise UserError(f"expected a file, got a directory: {path}")
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UserError(f"file is not valid UTF-8: {path}") from exc
    except OSError as exc:
        raise UserError(f"could not read {path}: {exc}") from exc


def load_variants(args: argparse.Namespace) -> list[LoadedVariant]:
    loaded: list[LoadedVariant] = []
    seen: set[str] = set()
    stdin_used = False

    def add(name: str, text: str, source: str) -> None:
        nonlocal stdin_used
        key = name.casefold()
        if key in seen:
            raise UserError(f"duplicate variant name: {name!r}")
        if source == "stdin":
            if stdin_used:
                raise UserError("stdin can only be used once")
            stdin_used = True
        if not text.strip():
            raise UserError(f"variant {name!r} is empty")
        seen.add(key)
        loaded.append(LoadedVariant(name=name, text=text, source=source))

    for file_name in args.files:
        text = _read_path(file_name)
        if file_name == "-":
            name = "stdin"
            source = "stdin"
        else:
            path = Path(file_name)
            name = path.stem or path.name
            source = str(path)
        add(name, text, source)

    for assignment in args.variant_file:
        name, path_text = _split_assignment(assignment, "--variant-file")
        text = _read_path(path_text)
        add(name, text, "stdin" if path_text == "-" else path_text)

    for assignment in args.variant:
        name, text = _split_assignment(assignment, "--variant")
        add(name, text, "inline")

    if len(loaded) < 2:
        raise UserError(
            "provide at least two variants: use two files, --variant-file, "
            "or --variant (repeatable)"
        )
    return loaded


def analyze_loaded(loaded: list[LoadedVariant]) -> list[VariantAnalysis]:
    analyses: list[VariantAnalysis] = []
    for item in loaded:
        try:
            analyses.append(analyze_variant(item.name, item.text, item.source))
        except ValueError as exc:
            raise UserError(f"could not analyze {item.name!r}: {exc}") from exc
    return analyses


def add_suggestions(
    variants: list[VariantAnalysis],
    endpoint: str,
    model: str,
    timeout: float,
) -> tuple[list[VariantAnalysis], RewriteMetadata]:
    try:
        client = RewriteClient(endpoint=endpoint, model=model, timeout=timeout)
    except RewriteError as exc:
        raise UserError(f"invalid rewrite settings: {exc}") from exc

    updated: list[VariantAnalysis] = []
    for variant in variants:
        try:
            suggestion = client.suggest(variant)
            updated.append(replace(variant, rewrite_suggestion=suggestion, rewrite_error=None))
        except RewriteError as exc:
            print(
                f"warning: rewrite suggestion for {variant.name!r} failed: {exc}",
                file=sys.stderr,
            )
            updated.append(replace(variant, rewrite_suggestion=None, rewrite_error=str(exc)))
    metadata = RewriteMetadata(endpoint=client.url, model=client.model, requested=True)
    return updated, metadata


def _validate_output(format_name: str, output: str | None) -> None:
    if format_name == "both":
        if not output or output == "-":
            raise UserError("--format both requires --output DIR")
        path = Path(output)
        if path.exists() and not path.is_dir():
            raise UserError(f"--format both expects a directory, but {path} is a file")
    elif output and output != "-":
        path = Path(output)
        if path.exists() and path.is_dir():
            raise UserError(f"--output expects a file, but {path} is a directory")


def write_outputs(
    format_name: str,
    output: str | None,
    markdown: str,
    json_text: str,
) -> None:
    try:
        if format_name == "both":
            assert output is not None
            directory = Path(output)
            directory.mkdir(parents=True, exist_ok=True)
            markdown_path = directory / "comparison.md"
            json_path = directory / "comparison.json"
            markdown_path.write_text(markdown, encoding="utf-8")
            json_path.write_text(json_text, encoding="utf-8")
            print(f"Wrote {markdown_path}", file=sys.stderr)
            print(f"Wrote {json_path}", file=sys.stderr)
            return

        content = markdown if format_name == "markdown" else json_text
        if output and output != "-":
            path = Path(output)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            print(f"Wrote {path}", file=sys.stderr)
        else:
            sys.stdout.write(content)
    except OSError as exc:
        raise UserError(f"could not write report: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_intermixed_args(argv)

    try:
        _validate_output(args.format, args.output)
        loaded = load_variants(args)
        variants = analyze_loaded(loaded)

        rewrite: RewriteMetadata | None = None
        if args.suggest:
            variants, rewrite = add_suggestions(
                variants,
                endpoint=args.endpoint,
                model=args.model,
                timeout=args.timeout,
            )

        markdown = render_markdown(variants, rewrite=rewrite)
        json_text = render_json(variants, rewrite=rewrite)
        write_outputs(args.format, args.output, markdown, json_text)
        return 0
    except UserError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
