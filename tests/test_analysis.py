from __future__ import annotations

import pytest

from kdp_blurb_ab.analysis import (
    analyze_cliches,
    analyze_cta,
    analyze_hook,
    analyze_readability,
    analyze_variant,
    clean_text,
    count_syllables,
    split_sentences,
    tokenize_words,
)
from kdp_blurb_ab.models import SCORE_WEIGHTS


def test_clean_text_strips_html_and_normalizes_space() -> None:
    raw = "\ufeff<b>Hello</b>&nbsp; world\r\n\r\n\r\n<p>Next</p>"
    assert clean_text(raw) == "Hello world\n\nNext"


def test_clean_text_keeps_meaningful_line_breaks() -> None:
    assert clean_text("One line.\n\nAnother line.") == "One line.\n\nAnother line."


def test_split_sentences_handles_abbreviations_and_initials() -> None:
    text = "Dr. Voss waited. J. K. Rowling wrote it. The door opened."
    assert split_sentences(text) == [
        "Dr. Voss waited.",
        "J. K. Rowling wrote it.",
        "The door opened.",
    ]


def test_split_sentences_handles_ellipsis() -> None:
    assert split_sentences("Wait... What happened?") == ["Wait...", "What happened?"]


def test_split_sentences_handles_closing_dialogue_quote() -> None:
    assert split_sentences('“Gone.” She left. Dr. Voss waited.') == [
        "“Gone.”",
        "She left.",
        "Dr. Voss waited.",
    ]


def test_split_sentences_does_not_treat_no_as_an_abbreviation() -> None:
    assert split_sentences("No. That is final.") == ["No.", "That is final."]


def test_tokenize_words_counts_contractions_and_hyphenated_words_once() -> None:
    assert tokenize_words("A don't-care, well-known 3.5 star book.") == [
        "A",
        "don't-care",
        "well-known",
        "3",
        "5",
        "star",
        "book",
    ]


def test_tokenize_words_supports_accented_words() -> None:
    assert tokenize_words("A café déjà-vu and state-of-the-art plan.") == [
        "A",
        "café",
        "déjà-vu",
        "and",
        "state-of-the-art",
        "plan",
    ]


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("cat", 1),
        ("table", 2),
        ("walked", 1),
        ("boxes", 2),
        ("happy", 2),
        ("people", 2),
        ("science", 2),
        ("created", 3),
        ("café", 2),
        ("cafés", 2),
        ("résumé", 3),
        ("naïve", 2),
    ],
)
def test_count_syllables(word: str, expected: int) -> None:
    assert count_syllables(word) == expected


def test_hook_score_is_highest_in_ideal_range() -> None:
    ideal = analyze_hook(["A missing recipe, a dead chef, and a town full of secrets."])
    short = analyze_hook(["Gone."])
    long = analyze_hook(["word " * 30])
    assert ideal.score == 100
    assert 6 <= ideal.word_count <= 20
    assert short.score < 100
    assert long.score < 100


def test_readability_fields_and_plain_text_score() -> None:
    text = "This is a short, clear sentence. It gives readers a simple next step."
    result = analyze_readability(text, split_sentences(text))
    assert result.average_sentence_words == 6.5
    assert result.grade_level < 9
    assert result.score >= 80
    assert result.reading_ease > 60


def test_readability_score_uses_reading_ease_as_well_as_grade() -> None:
    simple = analyze_readability(
        "This is a short, clear sentence. It gives readers a simple next step.",
        split_sentences(
            "This is a short, clear sentence. It gives readers a simple next step."
        ),
    )
    dense = analyze_readability(
        "Notwithstanding the aforementioned complications, the protagonist's "
        "extraordinary circumstances necessitate considerable deliberation.",
        split_sentences(
            "Notwithstanding the aforementioned complications, the protagonist's "
            "extraordinary circumstances necessitate considerable deliberation."
        ),
    )
    assert simple.score > dense.score
    assert simple.score <= 100
    assert dense.score < 80


def test_readability_penalizes_dense_prose() -> None:
    text = (
        "Notwithstanding the aforementioned complications, the protagonist's "
        "extraordinary circumstances necessitate considerable deliberation."
    )
    result = analyze_readability(text, split_sentences(text))
    assert result.grade_level > 9
    assert result.score < 100


def test_cliche_detection_counts_phrases_and_density() -> None:
    text = "In a world of danger, this heart-pounding journey is a must-read."
    word_count = len(tokenize_words(text))
    result = analyze_cliches(text, word_count)
    assert result.count == 4
    assert result.density_per_100_words > 0
    assert result.score == 0
    assert {hit.phrase for hit in result.hits} == {
        "in a world",
        "heart-pounding",
        "journey",
        "must-read",
    }


def test_cliche_detection_handles_bestseller_spelling() -> None:
    text = "A bestselling author returns with a new story."
    result = analyze_cliches(text, len(tokenize_words(text)))
    assert [hit.phrase for hit in result.hits] == ["bestselling"]


def test_cliche_detection_is_clean_for_neutral_copy() -> None:
    text = "A quiet story about a lighthouse keeper and one difficult winter."
    result = analyze_cliches(text, len(tokenize_words(text)))
    assert result.count == 0
    assert result.density_per_100_words == 0
    assert result.score == 100
    assert result.hits == ()


def test_cta_scores_strong_closing_action_highest() -> None:
    result = analyze_cta(["The town is quiet.", "Buy your copy today."])
    assert result.detected
    assert result.strength == "strong"
    assert result.score == 100
    assert result.position == 1.0


def test_cta_penalizes_early_placement() -> None:
    result = analyze_cta(["Buy now.", "The town is quiet.", "The end."])
    assert result.strength == "strong"
    assert result.score == 55
    assert result.position is not None and result.position < 0.4


def test_cta_recognizes_weak_invitation() -> None:
    result = analyze_cta(["One last clue.", "Discover the truth."])
    assert result.detected
    assert result.strength == "weak"
    assert result.score == 60


def test_cta_absent_scores_zero() -> None:
    result = analyze_cta(["The town is quiet.", "The end."])
    assert not result.detected
    assert result.score == 0
    assert result.text is None


def test_analyze_variant_combines_weighted_scores() -> None:
    text = (
        "One missing recipe, one dead chef, and a small town with too many secrets. "
        "A food writer has three days to find the truth. "
        "Buy your copy today."
    )
    variant = analyze_variant("A", text, "test.txt")
    expected = round(
        variant.hook.score * SCORE_WEIGHTS["hook"]
        + variant.readability.score * SCORE_WEIGHTS["readability"]
        + variant.cliches.score * SCORE_WEIGHTS["cliches"]
        + variant.cta.score * SCORE_WEIGHTS["cta"]
    )
    assert variant.overall_score == expected
    assert variant.scores["overall"] == expected
    assert variant.sentence_count == 3
    assert 0 <= variant.overall_score <= 100


def test_analyze_variant_rejects_empty_text() -> None:
    with pytest.raises(ValueError, match="no readable words"):
        analyze_variant("Empty", "<p> </p>")
