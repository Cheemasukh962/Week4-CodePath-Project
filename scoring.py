"""Confidence scoring: combine the three signals into one calibrated score.

`confidence` is the estimated probability that the text is AI-generated
(directional score): 0.95 = strong evidence of AI, 0.05 = strong evidence of
human, 0.5 = signals uninformative or in conflict.

Weights (see planning.md):  LLM 0.50 | stylometrics 0.30 | lexical 0.20.
Unavailable signals have their weight redistributed proportionally.

Short-text penalty: under 60 words every signal is unreliable, so the combined
score is pulled 30% of the way toward 0.5.

Thresholds are asymmetric by design -- a false positive (flagging a human as AI)
is worse than a false negative on a writing platform, so "likely_ai" demands
more evidence (>= 0.75) than "likely_human" (<= 0.35).
"""

WEIGHTS = {"llm": 0.50, "stylometric": 0.30, "lexical": 0.20}

LIKELY_AI_THRESHOLD = 0.75
LIKELY_HUMAN_THRESHOLD = 0.35

SHORT_TEXT_WORDS = 60
SHORT_TEXT_PULL = 0.30


def combine_signals(signal_scores: dict, word_count: int):
    """Combine per-signal scores (values in [0,1] or None) into (confidence, attribution, degraded).

    degraded is True when at least one signal was unavailable.
    """
    available = {k: v for k, v in signal_scores.items() if v is not None}
    if not available:
        return 0.5, "uncertain", True

    total_weight = sum(WEIGHTS[k] for k in available)
    combined = sum(WEIGHTS[k] * v for k, v in available.items()) / total_weight

    if word_count < SHORT_TEXT_WORDS:
        combined = combined + (0.5 - combined) * SHORT_TEXT_PULL

    combined = round(combined, 3)

    if combined >= LIKELY_AI_THRESHOLD:
        attribution = "likely_ai"
    elif combined <= LIKELY_HUMAN_THRESHOLD:
        attribution = "likely_human"
    else:
        attribution = "uncertain"

    degraded = len(available) < len(signal_scores)
    return combined, attribution, degraded
