"""Typed result objects shared by the analyzers and report renderers."""

from __future__ import annotations

from dataclasses import dataclass, field

SCHEMA_VERSION = 1

SCORE_WEIGHTS: dict[str, float] = {
    "hook": 0.30,
    "readability": 0.25,
    "cliches": 0.20,
    "cta": 0.25,
}

HOOK_IDEAL_WORDS = (6, 20)
READABILITY_IDEAL_GRADE = (5.0, 9.0)
READABILITY_IDEAL_EASE = (60.0, 90.0)
CLICHE_PENALTY_PER_100 = 18


@dataclass(frozen=True)
class HookResult:
    text: str
    word_count: int
    character_count: int
    score: int
    ideal_min_words: int = HOOK_IDEAL_WORDS[0]
    ideal_max_words: int = HOOK_IDEAL_WORDS[1]
    feedback: str = ""


@dataclass(frozen=True)
class ReadabilityResult:
    reading_ease: float
    grade_level: float
    average_sentence_words: float
    average_syllables_per_word: float
    score: int
    feedback: str = ""


@dataclass(frozen=True)
class ClicheHit:
    phrase: str
    count: int


@dataclass(frozen=True)
class ClicheResult:
    count: int
    density_per_100_words: float
    hits: tuple[ClicheHit, ...] = field(default_factory=tuple)
    score: int = 100
    feedback: str = ""


@dataclass(frozen=True)
class CTAResult:
    detected: bool
    strength: str
    text: str | None
    match: str | None
    position: float | None
    score: int
    feedback: str = ""


@dataclass(frozen=True)
class VariantAnalysis:
    name: str
    source: str
    text: str
    word_count: int
    sentence_count: int
    overall_score: int
    band: str
    hook: HookResult
    readability: ReadabilityResult
    cliches: ClicheResult
    cta: CTAResult
    rewrite_suggestion: str | None = None
    rewrite_error: str | None = None

    @property
    def scores(self) -> dict[str, int]:
        return {
            "overall": self.overall_score,
            "hook": self.hook.score,
            "readability": self.readability.score,
            "cliches": self.cliches.score,
            "cta": self.cta.score,
        }


@dataclass(frozen=True)
class RewriteMetadata:
    endpoint: str
    model: str
    requested: bool = True
