"""Reading-level metrics computed by code, not by the LLM (block A, Cédric).

The real code is letter/metrics.py (syllable count, Manulex for rare words when
scripts/download_manulex.sh was run). This wraps it for ChapterText.
"""

from .models import ChapterText


def measure(text: ChapterText, school_class: str) -> dict[str, float]:
    """Return words_per_sentence, syllables_per_word, rare_word_pct (if Manulex), child_share,
    plus words, sentences and child_words_per_line."""
    from .agents import block_a

    return block_a.measure_text(text, school_class)
