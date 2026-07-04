"""Signal 2: stylometric heuristics (pure Python, no external libraries).

Captures the statistical *structure* of the text, independent of meaning.
Three metrics, each normalized to [0, 1] where 1.0 = "more AI-like":

  1. Sentence-length uniformity  -- AI text has uniform sentence lengths
  2. Vocabulary narrowness (TTR) -- AI text recycles a narrow working vocabulary
  3. Typographic cleanliness     -- AI output is immaculate; humans are messy

The signal score is the mean of the three metrics. Metrics that are meaningless
for the input (e.g. variance with < 3 sentences) return the neutral value 0.5.
"""

import re
import statistics


def _split_sentences(text: str):
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _sentence_uniformity(sentences):
    """Low coefficient of variation in sentence length -> AI-like (1.0)."""
    if len(sentences) < 3:
        return 0.5
    lengths = [len(s.split()) for s in sentences]
    mean = statistics.mean(lengths)
    if mean == 0:
        return 0.5
    cv = statistics.pstdev(lengths) / mean
    # Human writing typically cv >= 0.5; highly uniform AI prose cv <= 0.3.
    return max(0.0, min(1.0, 1.0 - cv / 0.9))


def _vocabulary_narrowness(text: str):
    """Low type-token ratio (on a capped window) -> AI-like (1.0)."""
    words = re.findall(r"[a-zA-Z']+", text.lower())[:120]
    if len(words) < 20:
        return 0.5
    ttr = len(set(words)) / len(words)
    # TTR naturally falls as texts get longer, so compare against a
    # length-adjusted expectation instead of a fixed cutoff.
    expected_ttr = max(0.60, 0.95 - len(words) * 0.002)
    return max(0.0, min(1.0, (expected_ttr - ttr) / 0.25))


_INFORMALITY_PATTERNS = [
    r"!{1,}",                # exclamations
    r"\?!|!\?",              # interrobang-style
    r"\.\.\.",               # ellipses
    r"\b[A-Z]{3,}\b",        # ALL CAPS words (shouting; 3+ chars to skip acronyms like "AI")
    r"\b(lol|omg|tbh|idk|ngl|btw|imo)\b",
]


def _typographic_cleanliness(text: str, sentences):
    """Absence of informal punctuation/casing -> AI-like (1.0)."""
    words = max(1, len(text.split()))
    hits = 0
    for pattern in _INFORMALITY_PATTERNS:
        hits += len(re.findall(pattern, text))
    # Lowercase sentence starts and missing terminal punctuation are human tells.
    for s in sentences:
        if s and s[0].isalpha() and s[0].islower():
            hits += 1
    if sentences and sentences[-1] and sentences[-1][-1] not in ".!?\"'":
        hits += 1
    messiness_per_100 = hits / words * 100
    # ~3+ informality markers per 100 words reads clearly human.
    return max(0.0, min(1.0, 1.0 - messiness_per_100 / 3.0))


def stylometric_signal(text: str):
    """Return (score, detail_dict). score is a float in [0,1], 1.0 = AI-like."""
    sentences = _split_sentences(text)
    metrics = {
        "sentence_uniformity": round(_sentence_uniformity(sentences), 3),
        "vocabulary_narrowness": round(_vocabulary_narrowness(text), 3),
        "typographic_cleanliness": round(_typographic_cleanliness(text, sentences), 3),
    }
    score = sum(metrics.values()) / len(metrics)
    return round(score, 3), metrics
