"""Signal 3 (ensemble stretch): lexical AI-marker density.

Counts words and phrases statistically overrepresented in LLM output. Cheap,
transparent, and fully auditable -- the output includes exactly which markers
matched. Weakest signal (trivially evadable, false-positives on formal human
writing), so it carries the smallest ensemble weight.

Output: marker hits per 100 words squashed to [0, 1]:
  0 hits -> 0.0; ~4+ hits per 100 words -> 1.0.
"""

import re

_MARKER_PHRASES = [
    "delve",
    "delves",
    "delving",
    "furthermore",
    "moreover",
    "it is important to note",
    "it is worth noting",
    "it is equally essential",
    "in today's fast-paced world",
    "in the ever-evolving landscape",
    "tapestry",
    "transformative",
    "paradigm shift",
    "stakeholders",
    "in conclusion",
    "as previously mentioned",
    "a testament to",
    "underscores",
    "leverage",
    "seamlessly",
    "holistic",
    "multifaceted",
    "navigate the complexities",
    "foster",
    "robust",
    "crucial",
    "pivotal",
    "comprehensive",
    "various sectors",
    "responsible deployment",
]

_EM_DASH = "\u2014"


def lexical_signal(text: str):
    """Return (score, detail_dict). score is a float in [0,1], 1.0 = AI-like."""
    lowered = text.lower()
    words = max(1, len(text.split()))

    matched = {}
    hits = 0
    for phrase in _MARKER_PHRASES:
        count = len(re.findall(r"\b" + re.escape(phrase) + r"\b", lowered))
        if count:
            matched[phrase] = count
            hits += count

    # Em-dash and semicolon overuse: LLM tells when denser than ~1 per 50 words.
    punct_extras = 0
    for char, name in ((_EM_DASH, "em_dash"), (";", "semicolon")):
        count = text.count(char)
        excess = count - words / 50
        if excess > 0:
            punct_extras += excess
            matched[name] = count
    hits += punct_extras

    hits_per_100 = hits / words * 100
    score = min(1.0, hits_per_100 / 4.0)
    return round(score, 3), {
        "matched_markers": matched,
        "hits_per_100_words": round(hits_per_100, 2),
    }
