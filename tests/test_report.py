from __future__ import annotations

import json
from dataclasses import replace

import pytest

from kdp_blurb_ab.analysis import analyze_variant
from kdp_blurb_ab.models import RewriteMetadata
from kdp_blurb_ab.report import rank_variants, render_json, render_markdown, top_variants

GOOD = (
    "One missing recipe, one dead chef, and a small town with too many secrets. "
    "A food writer has three days to find the truth before the diner is sold. "
    "Buy your copy today."
)
BAD = (
    "In a world where every neighbor has a secret, a gripping and heart-pounding "
    "cozy mystery unfolds. This unforgettable page-turner will keep you on the edge "
    "of your seat. Discover the secrets revealed in this meticulously crafted masterpiece."
)


def _variants() -> list[object]:
    return [
        analyze_variant("A", GOOD, "examples/a.txt"),
        analyze_variant("B", BAD, "examples/b.txt"),
    ]


def test_rank_and_top_variants() -> None:
    variants = _variants()
    ranked = rank_variants(variants)  # type: ignore[arg-type]
    winners = top_variants(variants)  # type: ignore[arg-type]
    assert ranked[0].name == "A"
    assert [variant.name for variant in winners] == ["A"]


def test_render_markdown_has_side_by_side_and_details() -> None:
    variants = _variants()
    markdown = render_markdown(variants, generated_at="2026-01-02T03:04:05Z")  # type: ignore[arg-type]

    assert "# KDP Blurb A/B Comparison" in markdown
    assert "| Check | A | B |" in markdown
    assert "|:------|:--:|:--:|" in markdown
    assert "ease" in markdown
    assert "**Top score:** **A**" in markdown
    assert "## Variant details" in markdown
    assert "### A" in markdown
    assert "### B" in markdown
    assert "Buy your copy today." in markdown
    assert "in a world" in markdown
    assert "<summary>Original blurb</summary>" in markdown
    assert "## How scoring works" in markdown
    assert "2026-01-02T03:04:05Z" in markdown
    assert "Asdale" not in markdown


def test_render_markdown_handles_tied_scores() -> None:
    variants = _variants()
    tied = [
        replace(variants[0], overall_score=80),  # type: ignore[arg-type]
        replace(variants[1], overall_score=80),  # type: ignore[arg-type]
    ]
    markdown = render_markdown(tied, generated_at="2026-01-02T03:04:05Z")  # type: ignore[arg-type]
    assert "tied at **80/100**" in markdown


def test_render_markdown_escapes_table_pipes_in_names() -> None:
    variant = analyze_variant("A|B", GOOD, "inline")
    markdown = render_markdown([variant], generated_at="2026-01-02T03:04:05Z")
    assert r"| Check | A\|B |" in markdown


def test_render_markdown_includes_rewrite_metadata() -> None:
    variants = _variants()
    markdown = render_markdown(
        variants,  # type: ignore[arg-type]
        generated_at="2026-01-02T03:04:05Z",
        rewrite=RewriteMetadata(
            endpoint="http://localhost:11434/v1/chat/completions",
            model="llama3.2",
        ),
    )
    assert "requested from model `llama3.2`" in markdown
    assert "localhost:11434" in markdown


def test_render_json_structure() -> None:
    variants = _variants()
    data = json.loads(render_json(variants, generated_at="2026-01-02T03:04:05Z"))  # type: ignore[arg-type]

    assert data["schema_version"] == 1
    assert data["tool"]["name"] == "kdp-blurb-ab"
    assert data["generated_at"] == "2026-01-02T03:04:05Z"
    assert data["rewrite"] is None
    assert data["comparison"]["winner"] == "A"
    assert data["comparison"]["winners"] == ["A"]
    assert data["comparison"]["ranking"] == ["A", "B"]
    assert [variant["name"] for variant in data["variants"]] == ["A", "B"]
    assert data["variants"][0]["scores"]["overall"] == data["variants"][0]["overall_score"]
    assert data["variants"][1]["cliches"]["count"] > 0
    assert data["variants"][0]["rewrite_suggestion"] is None
    assert data["settings"]["score_weights"]["hook"] == 0.30
    assert data["settings"]["readability_ideal_ease"] == [60.0, 90.0]


def test_render_rejects_empty_variant_list() -> None:
    with pytest.raises(ValueError, match="at least one variant"):
        render_markdown([])
    with pytest.raises(ValueError, match="at least one variant"):
        render_json([])


def test_render_json_includes_rewrite_metadata() -> None:
    variants = _variants()
    data = json.loads(
        render_json(
            variants,  # type: ignore[arg-type]
            generated_at="2026-01-02T03:04:05Z",
            rewrite=RewriteMetadata(
                endpoint="http://localhost:11434/v1/chat/completions",
                model="llama3.2",
            ),
        )
    )
    assert data["rewrite"] == {
        "requested": True,
        "endpoint": "http://localhost:11434/v1/chat/completions",
        "model": "llama3.2",
    }
