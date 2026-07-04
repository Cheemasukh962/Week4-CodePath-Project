"""Milestone 4 calibration check: run all signals on the four spec-provided
inputs and print per-signal + combined scores.

Expected: clearly-AI >= 0.75, clearly-human <= 0.35, both borderlines in the
uncertain band (0.35-0.75). Run with --no-llm to skip the Groq call.
"""

import sys

from scoring import combine_signals
from signals.lexical import lexical_signal
from signals.stylometry import stylometric_signal

USE_LLM = "--no-llm" not in sys.argv

INPUTS = {
    "clearly AI-generated": (
        "Artificial intelligence represents a transformative paradigm shift in "
        "modern society. It is important to note that while the benefits of AI "
        "are numerous, it is equally essential to consider the ethical "
        "implications. Furthermore, stakeholders across various sectors must "
        "collaborate to ensure responsible deployment."
    ),
    "clearly human-written": (
        "ok so i finally tried that new ramen place downtown and honestly? "
        "underwhelming. the broth was fine but they put WAY too much sodium in "
        "it and i was thirsty for like three hours after. my friend got the "
        "spicy version and said it was better. probably won't go back unless "
        "someone drags me there"
    ),
    "borderline: formal human": (
        "The relationship between monetary policy and asset price inflation has "
        "been extensively studied in the literature. Central banks face a "
        "fundamental tension between their mandate for price stability and the "
        "unintended consequences of prolonged low interest rates on equity and "
        "real estate valuations."
    ),
    "borderline: edited AI": (
        "I've been thinking a lot about remote work lately. There are genuine "
        "tradeoffs \u2014 flexibility and no commute on one side, isolation and "
        "blurred work-life boundaries on the other. Studies show productivity "
        "varies widely by individual and role type."
    ),
}


def main():
    if USE_LLM:
        from signals.llm_signal import llm_signal

    for name, text in INPUTS.items():
        stylo, stylo_detail = stylometric_signal(text)
        lex, lex_detail = lexical_signal(text)
        if USE_LLM:
            llm, llm_reasoning = llm_signal(text)
        else:
            llm, llm_reasoning = None, "(skipped)"

        scores = {"llm": llm, "stylometric": stylo, "lexical": lex}
        confidence, attribution, degraded = combine_signals(scores, len(text.split()))

        print(f"=== {name} ===")
        print(f"  llm         : {llm}  ({llm_reasoning})")
        print(f"  stylometric : {stylo}  {stylo_detail}")
        print(f"  lexical     : {lex}  {lex_detail}")
        print(f"  combined    : {confidence}  ->  {attribution}"
              + ("  [degraded]" if degraded else ""))
        print()


if __name__ == "__main__":
    main()
