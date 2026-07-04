"""Verify the likely_ai band (>= 0.75) is reachable even in degraded (no-LLM)
mode, using maximally uniform, marker-dense text. Companion to e2e_test.py."""

from scoring import combine_signals
from signals.lexical import lexical_signal
from signals.stylometry import stylometric_signal

TEXT = (
    "It is important to note that artificial intelligence represents a "
    "transformative paradigm shift for stakeholders. It is worth noting that "
    "leveraging robust solutions seamlessly remains crucial for various "
    "sectors. Furthermore, a holistic and comprehensive approach underscores "
    "the multifaceted tapestry of responsible deployment. Moreover, fostering "
    "pivotal innovation requires stakeholders to navigate the complexities "
    "of this landscape. In conclusion, a testament to transformative progress "
    "underscores the crucial importance of comprehensive collaboration."
)

stylo, stylo_detail = stylometric_signal(TEXT)
lex, lex_detail = lexical_signal(TEXT)
scores = {"llm": None, "stylometric": stylo, "lexical": lex}
confidence, attribution, degraded = combine_signals(scores, len(TEXT.split()))
print(f"stylometric={stylo} {stylo_detail}")
print(f"lexical={lex} {lex_detail}")
print(f"combined={confidence} -> {attribution} (degraded={degraded})")
