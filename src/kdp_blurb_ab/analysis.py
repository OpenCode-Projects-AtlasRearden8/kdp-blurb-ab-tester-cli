"""Heuristic, explainable analysis for book blurbs.

The goal is not to replace reader testing. It is to catch the four things that
most often make a KDP blurb harder to act on: a buried hook, dense prose, tired
phrasing, and a missing call to action.
"""

from __future__ import annotations

import html
import re
import unicodedata
from collections import Counter

from .models import (
    CLICHE_PENALTY_PER_100,
    HOOK_IDEAL_WORDS,
    READABILITY_IDEAL_EASE,
    READABILITY_IDEAL_GRADE,
    SCORE_WEIGHTS,
    ClicheHit,
    ClicheResult,
    CTAResult,
    HookResult,
    ReadabilityResult,
    VariantAnalysis,
)

_WORD_RE = re.compile(r"[^\W_]+(?:['\u2019\-\u2010-\u2015][^\W_]+)*", re.UNICODE)
_SENTENCE_SENTINEL = "\u0001"
_SENTENCE_ABBREVIATION_RE = re.compile(
    r"\b(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|vs|etc|Inc|Ltd|Co|Corp|Vol|Fig|approx|"
    r"e\.g|i\.e|a\.m|p\.m|U\.S|U\.K)\.",
    re.IGNORECASE,
)
_SINGLE_INITIAL_RE = re.compile(r"\b([A-Z])\.(?=\s+[A-Z])")


def clean_text(text: str) -> str:
    """Normalize whitespace and strip simple HTML while keeping the words."""
    text = text.lstrip("\ufeff")
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</(?:p|div|li|h[1-6]|blockquote)>", "\n\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")

    lines = [re.sub(r"[ \t\f\v]+", " ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_sentences(text: str) -> list[str]:
    """Split text into sentences with light handling of common abbreviations."""
    flat = re.sub(r"\s+", " ", text).strip()
    if not flat:
        return []

    protected = _SENTENCE_ABBREVIATION_RE.sub(
        lambda match: match.group(0)[:-1] + _SENTENCE_SENTINEL, flat
    )
    protected = _SINGLE_INITIAL_RE.sub(
        lambda match: match.group(1) + _SENTENCE_SENTINEL, protected
    )

    parts = re.split(r"(?<=[.!?])\s+|(?<=[.!?][\"\u201d\u2019'])\s+", protected)
    sentences = [
        part.replace(_SENTENCE_SENTINEL, ".").strip()
        for part in parts
        if part.replace(_SENTENCE_SENTINEL, ".").strip()
    ]
    return sentences or [flat]


def tokenize_words(text: str) -> list[str]:
    return _WORD_RE.findall(text)


def count_words(text: str) -> int:
    return len(tokenize_words(text))


_SYLLABLE_EXCEPTIONS = {
    "business": 2,
    "every": 2,
    "people": 2,
    "poem": 2,
    "poet": 2,
    "quiet": 2,
    "science": 2,
    "create": 2,
    "created": 3,
    "creates": 2,
    "area": 3,
    "idea": 3,
    "cafe": 2,
    "naive": 2,
}


def count_syllables(word: str) -> int:
    """Estimate syllables using vowel groups and a few common English rules."""
    raw = word.lower().replace("\u2019", "'")
    if not raw:
        return 0
    raw_last = raw[-1]
    accented_final = raw_last in "àáâãäåèéêëìíîïòóôõöùúûüýÿ"
    accented_plural = len(raw) >= 2 and raw[-2] in "èéêë"

    normalized = unicodedata.normalize("NFKD", raw)
    cleaned = normalized.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-z]", "", cleaned)
    if not cleaned:
        return 0
    if cleaned in _SYLLABLE_EXCEPTIONS:
        return _SYLLABLE_EXCEPTIONS[cleaned]
    if len(cleaned) <= 3:
        return 1

    working = cleaned
    if (
        working.endswith("es")
        and not working.endswith(("shes", "ches", "xes", "zes"))
        and not accented_plural
    ):
        working = working[:-2]
    elif working.endswith("ed") and len(working) > 3 and working[-3] not in "td":
        working = working[:-2]

    if (
        working.endswith("e")
        and not working.endswith(("le", "ee", "ye", "oe", "ue"))
        and not accented_final
    ):
        working = working[:-1]

    groups = re.findall(r"[aeiouy]+", working)
    return max(1, len(groups))


def _hook_score(word_count: int) -> int:
    ideal_min, ideal_max = HOOK_IDEAL_WORDS
    if ideal_min <= word_count <= ideal_max:
        return 100
    if word_count < ideal_min:
        return max(0, 100 - (ideal_min - word_count) * 12)
    return max(0, 100 - (word_count - ideal_max) * 5)


def _readability_score(grade_level: float, reading_ease: float) -> int:
    grade_min, grade_max = READABILITY_IDEAL_GRADE
    if grade_min <= grade_level <= grade_max:
        grade_score = 100
    elif grade_level < grade_min:
        grade_score = max(0, 100 - round((grade_min - grade_level) * 5))
    else:
        grade_score = max(0, 100 - round((grade_level - grade_max) * 12))

    ease_min, ease_max = READABILITY_IDEAL_EASE
    if ease_min <= reading_ease <= ease_max:
        ease_score = 100
    elif reading_ease < ease_min:
        ease_score = max(0, 100 - round((ease_min - reading_ease) * 2.5))
    else:
        ease_score = max(0, 100 - round((reading_ease - ease_max) * 2))

    return round((grade_score * 0.6) + (ease_score * 0.4))


def analyze_hook(sentences: list[str]) -> HookResult:
    hook = sentences[0] if sentences else ""
    words = count_words(hook)
    score = _hook_score(words)
    if score == 100:
        feedback = "The opening sentence is in the readable 6-20 word range."
    elif words < HOOK_IDEAL_WORDS[0]:
        feedback = "The opening sentence is very short; make sure it carries enough detail."
    else:
        feedback = "The opening sentence is long; move secondary detail into the next sentence."
    return HookResult(
        text=hook,
        word_count=words,
        character_count=len(hook),
        score=score,
        feedback=feedback,
    )


def analyze_readability(text: str, sentences: list[str]) -> ReadabilityResult:
    words = tokenize_words(text)
    word_count = len(words)
    sentence_count = max(1, len(sentences))
    syllable_count = sum(count_syllables(word) for word in words)
    average_sentence_words = word_count / sentence_count
    average_syllables = syllable_count / max(1, word_count)
    reading_ease = 206.835 - (1.015 * average_sentence_words) - (84.6 * average_syllables)
    grade_level = (0.39 * average_sentence_words) + (11.8 * average_syllables) - 15.59
    score = _readability_score(grade_level, reading_ease)

    grade_ok = READABILITY_IDEAL_GRADE[0] <= grade_level <= READABILITY_IDEAL_GRADE[1]
    ease_ok = READABILITY_IDEAL_EASE[0] <= reading_ease <= READABILITY_IDEAL_EASE[1]
    if grade_ok and ease_ok:
        feedback = "Sentence length and word choice land in the plain-English target."
    elif grade_level > READABILITY_IDEAL_GRADE[1] or reading_ease < READABILITY_IDEAL_EASE[0]:
        feedback = (
            "The prose reads above the target band; shorten sentences or simplify wording."
        )
    else:
        feedback = "The prose is very easy; check that it still sounds natural and specific."
    return ReadabilityResult(
        reading_ease=round(reading_ease, 1),
        grade_level=round(grade_level, 1),
        average_sentence_words=round(average_sentence_words, 1),
        average_syllables_per_word=round(average_syllables, 2),
        score=score,
        feedback=feedback,
    )


_CLICHE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (
        label,
        re.compile(rf"(?<![a-z0-9]){pattern}(?![a-z0-9])", re.IGNORECASE),
    )
    for label, pattern in (
        ("in a world", r"in a world"),
        ("heart-pounding", r"heart pounding"),
        ("heart-stopping", r"heart stopping"),
        ("page-turner", r"page turn(?:er|ing)s?"),
        ("unputdownable", r"unputdownable"),
        ("gripping", r"gripping"),
        ("must-read", r"must reads?"),
        ("spellbinding", r"spell binding"),
        ("breathtaking", r"breath taking"),
        ("mesmerizing", r"mesmeri[sz]ing"),
        ("edge of your seat", r"edge of (?:your|the) seats?"),
        ("rollercoaster", r"roller coasters?"),
        ("journey", r"journeys?"),
        ("delve", r"delv(?:e|es|ed|ing)"),
        ("tapestry", r"tapestr(?:y|ies)"),
        ("testament", r"testaments?"),
        ("realm", r"realms?"),
        ("embark", r"embark(?:s|ed|ing)?"),
        ("whisk", r"whisk(?:s|ed|ing)?"),
        ("intricate", r"intricate(?:ly)?"),
        ("meticulously", r"meticulous(?:ly)?"),
        ("seamlessly", r"seamless(?:ly)?"),
        ("game-changing", r"game chang(?:er|ing)"),
        ("revolutionary", r"revolutionary"),
        ("cutting-edge", r"cutting edge"),
        ("unlock the secrets", r"unlock(?:ing|s|ed)? the (?:secrets?|mystery|truth)"),
        ("little did", r"little did"),
        ("nothing could prepare", r"nothing (?:could|can) prepare"),
        ("award-winning", r"award winning"),
        ("critically acclaimed", r"critically acclaimed"),
        ("bestselling", r"best ?sell(?:ing|er|ers)?"),
        ("New York Times", r"new york times"),
        ("tour de force", r"tour de force"),
        ("masterpiece", r"masterpieces?"),
        ("will keep you", r"will keep you"),
        ("you won't be able to put", r"you (?:won't|will not|wont) be able to put"),
        ("prepare to", r"prepare (?:to|for)"),
        ("get ready to", r"get ready to"),
        ("dive into", r"dive into"),
        ("thought-provoking", r"thought provoking"),
        ("once and for all", r"once and for all"),
        ("the ultimate", r"the ultimate"),
        ("secrets revealed", r"secrets? (?:revealed|unveiled)"),
        ("changed everything", r"changed everything"),
        ("life will never be the same", r"life will never be the same"),
        ("a story of", r"a story of"),
        ("perfect for fans of", r"perfect for fans of"),
        ("white-knuckle", r"white knuckle"),
        ("nail-biting", r"nail biting"),
        ("unforgettable", r"unforgettable"),
        ("richly drawn", r"richly drawn"),
    )
)


def _normalize_for_matching(text: str) -> str:
    normalized = text.casefold().replace("\u2019", "'").replace("\u2018", "'")
    normalized = re.sub(r"[\-\u2010\u2011\u2012\u2013\u2014]+", " ", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def analyze_cliches(text: str, word_count: int) -> ClicheResult:
    normalized = _normalize_for_matching(text)
    counts: Counter[str] = Counter()
    for label, pattern in _CLICHE_PATTERNS:
        matches = pattern.findall(normalized)
        if matches:
            counts[label] += len(matches)

    total = sum(counts.values())
    density = (total / max(1, word_count)) * 100
    score = max(0, min(100, round(100 - (CLICHE_PENALTY_PER_100 * density))))
    hits = tuple(
        ClicheHit(phrase=phrase, count=count)
        for phrase, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    )
    if total == 0:
        feedback = "No phrases from the cliché watchlist were found."
    elif density < 1.5:
        feedback = (
            "A few familiar phrases are present; replace them with concrete, book-specific detail."
        )
    else:
        feedback = "Cliché density is high; cut or replace the flagged phrases before testing."
    return ClicheResult(
        count=total,
        density_per_100_words=round(density, 1),
        hits=hits,
        score=score,
        feedback=feedback,
    )


_STRONG_CTA_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bbuy\b",
        r"\border (?:your|this|the|a|it|now|today)\b",
        r"\bpurchase (?:your|this|the|a|it|now|today)\b",
        r"\bpre-?order\b",
        r"\bdownload\b",
        r"\bget (?:your|the|this) (?:copy|book|ebook|kindle|edition)\b",
        r"\bgrab (?:your|the|this) (?:copy|book|ebook|kindle|edition)\b",
        r"\bget it now\b",
        r"\bgrab it now\b",
        r"\bstart (?:reading|your journey|the adventure)\b",
        r"\bread (?:it )?(?:now|today)\b",
        r"\badd (?:it )?to (?:your )?(?:cart|basket|library)\b",
        r"\b(?:click|tap|hit) (?:the )?(?:buy|order|download|link|button)\b",
        r"\bscroll (?:up|down)\b",
    )
)

_WEAK_CTA_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bdiscover\b",
        r"\bexplore\b",
        r"\bjoin (?:me|us)\b",
        r"\bstep into\b",
        r"\blearn more\b",
        r"\bfind out\b",
        r"\buncover\b",
        r"\bavailable (?:now|today)\b",
    )
)


def analyze_cta(sentences: list[str]) -> CTAResult:
    if not sentences:
        return CTAResult(
            detected=False,
            strength="none",
            text=None,
            match=None,
            position=None,
            score=0,
            feedback="No call to action was found. End with one clear next step.",
        )

    candidates: list[tuple[str, float, str, str]] = []
    sentence_count = len(sentences)
    for index, sentence in enumerate(sentences):
        position = (index + 1) / sentence_count
        for pattern in _STRONG_CTA_PATTERNS:
            match_obj = pattern.search(sentence)
            if match_obj:
                candidates.append(("strong", position, match_obj.group(0), sentence))
                break
        for pattern in _WEAK_CTA_PATTERNS:
            match_obj = pattern.search(sentence)
            if match_obj:
                candidates.append(("weak", position, match_obj.group(0), sentence))
                break

    if not candidates:
        return CTAResult(
            detected=False,
            strength="none",
            text=None,
            match=None,
            position=None,
            score=0,
            feedback="No call to action was found. End with one clear next step.",
        )

    strength_rank = {"strong": 2, "weak": 1}
    strength, position, matched_text, sentence = max(
        candidates, key=lambda item: (strength_rank[item[0]], item[1])
    )

    if strength == "strong":
        if position >= 0.65:
            score = 100
            feedback = "A strong action phrase appears near the end of the blurb."
        elif position >= 0.4:
            score = 75
            feedback = "The action phrase is present but would land harder as the final line."
        else:
            score = 55
            feedback = "The action phrase appears too early; repeat the next step at the end."
    else:
        if position >= 0.65:
            score = 60
            feedback = (
                "The ending invites exploration, but a direct buy/read action would be clearer."
            )
        elif position >= 0.4:
            score = 40
            feedback = "The action is vague and not at the end; make the next step explicit."
        else:
            score = 25
            feedback = (
                "Only a weak action phrase appears early; add a direct closing call to action."
            )

    return CTAResult(
        detected=True,
        strength=strength,
        text=sentence,
        match=matched_text,
        position=round(position, 2),
        score=score,
        feedback=feedback,
    )


def score_band(score: int) -> str:
    if score >= 85:
        return "Ready to test"
    if score >= 70:
        return "Strong"
    if score >= 55:
        return "Needs polish"
    return "Needs work"


def analyze_variant(name: str, text: str, source: str = "inline") -> VariantAnalysis:
    cleaned = clean_text(text)
    words = tokenize_words(cleaned)
    if not words:
        raise ValueError("blurb contains no readable words")

    sentences = split_sentences(cleaned)
    hook = analyze_hook(sentences)
    readability = analyze_readability(cleaned, sentences)
    cliches = analyze_cliches(cleaned, len(words))
    cta = analyze_cta(sentences)

    overall = round(
        hook.score * SCORE_WEIGHTS["hook"]
        + readability.score * SCORE_WEIGHTS["readability"]
        + cliches.score * SCORE_WEIGHTS["cliches"]
        + cta.score * SCORE_WEIGHTS["cta"]
    )
    return VariantAnalysis(
        name=name,
        source=source,
        text=cleaned,
        word_count=len(words),
        sentence_count=max(1, len(sentences)),
        overall_score=overall,
        band=score_band(overall),
        hook=hook,
        readability=readability,
        cliches=cliches,
        cta=cta,
    )
