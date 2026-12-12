"""Reading-level metrics computed by code, not by the LLM (block A, Cédric).

Planned: spaCy fr_core_news_sm for sentences and lemmas, pyphen for syllables,
Manulex (scripts/download_manulex.sh) for rare words per grade.
"""

from .models import ChapterText


def measure(text: ChapterText, school_class: str) -> dict[str, float]:
    """Return words_per_sentence, syllables_per_word, rare_word_pct, child_share."""
    raise NotImplementedError("Block A")
