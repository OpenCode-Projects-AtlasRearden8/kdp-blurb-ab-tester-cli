from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from typing import Any

from kdp_blurb_ab import __version__
from kdp_blurb_ab.cli import main

GOOD = (
    "One missing recipe, one dead chef, and a small town with too many secrets. "
    "A food writer has three days to find the truth. Buy your copy today."
)
BAD = (
    "In a world where every neighbor has a secret, a gripping and heart-pounding "
    "mystery unfolds. Discover the secrets revealed in this meticulously crafted masterpiece."
)


def _write_pair(tmp_path: Path) -> tuple[Path, Path]:
    first = tmp_path / "variant-a.txt"
    second = tmp_path / "variant-b.txt"
    first.write_text(GOOD, encoding="utf-8")
    second.write_text(BAD, encoding="utf-8")
    return first, second


def test_cli_compares_files_as_markdown(tmp_path: Path, capsys: Any) -> None:
    first, second = _write_pair(tmp_path)
    code = main([str(first), str(second)])
    captured = capsys.readouterr()
    assert code == 0
    assert "# KDP Blurb A/B Comparison" in captured.out
    assert "| Check | variant-a | variant-b |" in captured.out
    assert captured.err == ""


def test_cli_inline_variants_as_json(capsys: Any) -> None:
    code = main(
        [
            "--variant",
            f"A={GOOD}",
            "--variant",
            f"B={BAD}",
            "--format",
            "json",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    data = json.loads(captured.out)
    assert [variant["name"] for variant in data["variants"]] == ["A", "B"]
    assert data["comparison"]["winner"] == "A"


def test_cli_variant_file_input(tmp_path: Path, capsys: Any) -> None:
    first, _ = _write_pair(tmp_path)
    code = main(
        [
            "--variant-file",
            f"Named A={first}",
            "--variant",
            f"B={BAD}",
            "--format",
            "json",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    data = json.loads(captured.out)
    assert data["variants"][0]["name"] == "Named A"
    assert data["variants"][0]["source"] == str(first)


def test_cli_reads_stdin(tmp_path: Path, monkeypatch: Any, capsys: Any) -> None:
    _, second = _write_pair(tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO(GOOD))
    code = main(["-", str(second), "--format", "json"])
    captured = capsys.readouterr()
    assert code == 0
    data = json.loads(captured.out)
    assert data["variants"][0]["name"] == "stdin"
    assert data["variants"][1]["name"] == "variant-b"


def test_cli_rejects_stdin_twice(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    _, second = _write_pair(tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO(GOOD))
    code = main(["-", "--variant-file", "B=-", str(second)])
    captured = capsys.readouterr()
    assert code == 2
    assert "stdin can only be used once" in captured.err


def test_cli_variant_file_can_read_stdin(
    tmp_path: Path, monkeypatch: Any, capsys: Any
) -> None:
    _, second = _write_pair(tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO(GOOD))
    code = main(["--variant-file", "A=-", str(second), "--format", "json"])
    captured = capsys.readouterr()
    assert code == 0
    data = json.loads(captured.out)
    assert data["variants"][0]["name"] == "variant-b"
    assert data["variants"][1]["name"] == "A"
    assert data["variants"][1]["source"] == "stdin"


def test_cli_writes_markdown_file(tmp_path: Path, capsys: Any) -> None:
    first, second = _write_pair(tmp_path)
    output = tmp_path / "reports" / "comparison.md"
    code = main([str(first), str(second), "--output", str(output)])
    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == ""
    assert "Wrote" in captured.err
    assert output.read_text(encoding="utf-8").startswith("# KDP Blurb A/B Comparison")


def test_cli_output_dash_prints_to_stdout(tmp_path: Path, capsys: Any) -> None:
    first, second = _write_pair(tmp_path)
    code = main([str(first), str(second), "--output", "-", "--format", "json"])
    captured = capsys.readouterr()
    assert code == 0
    assert json.loads(captured.out)["comparison"]["winner"] == "variant-a"
    assert captured.err == ""


def test_cli_compares_three_variants(capsys: Any) -> None:
    code = main(
        [
            "--variant",
            f"A={GOOD}",
            "--variant",
            f"B={BAD}",
            "--variant",
            f"C={GOOD} Buy the book.",
            "--format",
            "json",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    data = json.loads(captured.out)
    assert len(data["variants"]) == 3
    assert len(data["comparison"]["ranking"]) == 3


def test_cli_writes_both_formats(tmp_path: Path, capsys: Any) -> None:
    first, second = _write_pair(tmp_path)
    output = tmp_path / "reports"
    code = main([str(first), str(second), "--format", "both", "--output", str(output)])
    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == ""
    assert (output / "comparison.md").is_file()
    assert (output / "comparison.json").is_file()
    data = json.loads((output / "comparison.json").read_text(encoding="utf-8"))
    assert data["comparison"]["winner"] == "variant-a"


def test_cli_requires_two_variants(tmp_path: Path, capsys: Any) -> None:
    first, _ = _write_pair(tmp_path)
    code = main([str(first)])
    captured = capsys.readouterr()
    assert code == 2
    assert "at least two variants" in captured.err


def test_cli_rejects_duplicate_names(capsys: Any) -> None:
    code = main(["--variant", f"A={GOOD}", "--variant", f"a={BAD}"])
    captured = capsys.readouterr()
    assert code == 2
    assert "duplicate variant name" in captured.err


def test_cli_rejects_bad_assignment(capsys: Any) -> None:
    code = main(["--variant", "missing-equals", "--variant", f"B={BAD}"])
    captured = capsys.readouterr()
    assert code == 2
    assert "NAME=VALUE" in captured.err


def test_cli_rejects_empty_variant_file_path(capsys: Any) -> None:
    code = main(["--variant-file", "A=", "--variant", f"B={BAD}"])
    captured = capsys.readouterr()
    assert code == 2
    assert "path must not be empty" in captured.err


def test_cli_rejects_missing_file(tmp_path: Path, capsys: Any) -> None:
    missing = tmp_path / "missing.txt"
    code = main([str(missing), str(missing)])
    captured = capsys.readouterr()
    assert code == 2
    assert "file not found" in captured.err


def test_cli_rejects_empty_variant(tmp_path: Path, capsys: Any) -> None:
    empty = tmp_path / "empty.txt"
    empty.write_text("   \n", encoding="utf-8")
    second = tmp_path / "second.txt"
    second.write_text(GOOD, encoding="utf-8")
    code = main([str(empty), str(second)])
    captured = capsys.readouterr()
    assert code == 2
    assert "is empty" in captured.err


def test_cli_rejects_non_utf8_file(tmp_path: Path, capsys: Any) -> None:
    bad = tmp_path / "bad.txt"
    bad.write_bytes(b"\xff\xfe\x00")
    second = tmp_path / "second.txt"
    second.write_text(GOOD, encoding="utf-8")
    code = main([str(bad), str(second)])
    captured = capsys.readouterr()
    assert code == 2
    assert "not valid UTF-8" in captured.err


def test_cli_both_requires_output_directory(tmp_path: Path, capsys: Any) -> None:
    first, second = _write_pair(tmp_path)
    code = main([str(first), str(second), "--format", "both"])
    captured = capsys.readouterr()
    assert code == 2
    assert "requires --output DIR" in captured.err


def test_cli_rejects_file_where_output_directory_expected(
    tmp_path: Path, capsys: Any
) -> None:
    first, second = _write_pair(tmp_path)
    output = tmp_path / "not-a-dir"
    output.write_text("x", encoding="utf-8")
    code = main([str(first), str(second), "--format", "both", "--output", str(output)])
    captured = capsys.readouterr()
    assert code == 2
    assert "expects a directory" in captured.err


def test_cli_suggestion_success(
    tmp_path: Path, fake_chat_server: Any, capsys: Any
) -> None:
    first, second = _write_pair(tmp_path)
    code = main(
        [
            str(first),
            str(second),
            "--suggest",
            "--endpoint",
            fake_chat_server.base_url,
            "--model",
            "test-model",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "A better blurb." in captured.out
    assert "requested from model `test-model`" in captured.out
    assert len(fake_chat_server.requests) == 2
    for request in fake_chat_server.requests:
        header_names = {name.lower() for name in request["headers"]}
        assert "authorization" not in header_names


def test_cli_suggestion_failure_is_graceful(
    tmp_path: Path, fake_chat_server: Any, capsys: Any
) -> None:
    fake_chat_server.status = 500
    fake_chat_server.response = {"error": "model is not loaded"}
    first, second = _write_pair(tmp_path)
    code = main(
        [
            str(first),
            str(second),
            "--suggest",
            "--endpoint",
            fake_chat_server.base_url,
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "warning: rewrite suggestion" in captured.err
    assert "unavailable" in captured.out
    assert "HTTP 500" in captured.out


def test_cli_rejects_invalid_endpoint(capsys: Any) -> None:
    code = main(
        [
            "--variant",
            f"A={GOOD}",
            "--variant",
            f"B={BAD}",
            "--suggest",
            "--endpoint",
            "http://user@localhost/v1",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "invalid rewrite settings" in captured.err


def test_cli_rejects_non_finite_timeout(capsys: Any) -> None:
    code = main(
        [
            "--variant",
            f"A={GOOD}",
            "--variant",
            f"B={BAD}",
            "--suggest",
            "--timeout",
            "nan",
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "invalid rewrite settings" in captured.err


def test_cli_version(capsys: Any) -> None:
    try:
        main(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    captured = capsys.readouterr()
    assert f"kdp-blurb-ab {__version__}" in captured.out
