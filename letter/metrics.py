"""Reading-level measures, computed by code (no AI).

Rare words use the Manulex lexicon if it was downloaded (scripts/download_manulex.py).
Without it, rare_word_ratio stays None.
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from letter.schemas import Chapter, DialogueBlock, NarrationBlock, ReadingMetrics

WORD_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿœŒæÆ]+(?:['’-][A-Za-zÀ-ÖØ-öø-ÿœŒæÆ]+)*")
SENTENCE_RE = re.compile(r"[^.!?…]+[.!?…]+|[^.!?…]+$")
VOWEL_GROUP_RE = re.compile(r"[aeiouyàâäéèêëîïôöùûüÿœæ]+", re.IGNORECASE)

MANULEX_PATH = Path(os.getenv("MANULEX_PATH", Path.home() / ".cache" / "historia" / "manulex.tsv"))
# A word is rare below this frequency (per million) in the CP-CE1 list.
RARE_FREQ_PER_MILLION = float(os.getenv("RARE_FREQ_PER_MILLION", "10"))


def words(text: str) -> list[str]:
    return WORD_RE.findall(text)


def sentences(text: str) -> list[str]:
    return [s for s in (m.strip() for m in SENTENCE_RE.findall(text)) if words(s)]


def syllables(word: str) -> int:
    """Rough French syllable count: vowel groups, minus a silent final -e/-es/-ent."""
    w = word.lower()
    count = len(VOWEL_GROUP_RE.findall(w))
    if count > 1 and re.search(r"[^aeiouy](e|es|ent)$", w):
        count -= 1
    return max(count, 1)


@lru_cache(maxsize=1)
def manulex() -> dict[str, float] | None:
    """word -> frequency per million, or None if the file is missing."""
    if not MANULEX_PATH.exists():
        return None
    freqs: dict[str, float] = {}
    with MANULEX_PATH.open(encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2:
                try:
                    freqs[parts[0].lower()] = max(freqs.get(parts[0].lower(), 0.0), float(parts[1]))
                except ValueError:
                    continue
    return freqs


def measure(chapter: Chapter) -> ReadingMetrics:
    texts: list[str] = [chapter.hook]
    hero_lines: list[str] = []
    for block in chapter.blocks:
        if isinstance(block, NarrationBlock):
            texts.append(block.text)
        elif isinstance(block, DialogueBlock):
            texts.append(block.text)
            if block.is_hero:
                hero_lines.append(block.text)
    texts.append(chapter.cliffhanger)

    all_words = [w for t in texts for w in words(t)]
    all_sentences = [s for t in texts for s in sentences(t)]
    hero_words = [w for t in hero_lines for w in words(t)]
    n = max(len(all_words), 1)

    lexicon = manulex()
    rare = None
    if lexicon is not None:
        rare_count = sum(1 for w in all_words if lexicon.get(w.lower(), 0.0) < RARE_FREQ_PER_MILLION)
        rare = round(rare_count / n, 3)

    return ReadingMetrics(
        words=len(all_words),
        sentences=len(all_sentences),
        words_per_sentence=round(len(all_words) / max(len(all_sentences), 1), 2),
        syllables_per_word=round(sum(syllables(w) for w in all_words) / n, 2),
        rare_word_ratio=rare,
        child_word_ratio=round(len(hero_words) / n, 3),
        child_words_per_line=round(len(hero_words) / max(len(hero_lines), 1), 2),
    )
