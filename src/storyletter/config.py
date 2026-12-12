"""All tunable settings in one place."""

import os

from dotenv import load_dotenv

load_dotenv()

# --- Review loop (block C) ---
# Overridable from .env or the shell, e.g. MAX_ITERATIONS=1 for a cheap test run.
MIN_AVERAGE = float(os.getenv("MIN_AVERAGE", "4.0"))  # weighted average out of 5
MIN_PER_CRITERION = int(os.getenv("MIN_PER_CRITERION", "3"))
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "3"))
CRITERION_WEIGHTS = {
    "envie_de_lire": 2,
    "respect_du_choix": 1,
    "coherence": 2,
    "niveau_de_lecture": 1,
    "adapte_a_l_age": 1,
    "visuel": 1,
}

# --- Models ---
SCENARIST_MODEL = "claude-sonnet-5-5"
WRITER_MODEL = "claude-sonnet-5-5"
LEVEL_ADAPTER_MODEL = "claude-haiku-5-5"
REVIEWER_MODEL = os.getenv("REVIEWER_MODEL", "gpt-5.5")
IMAGE_MODEL = "gemini-3-pro-image-preview"  # TODO block B: confirm the Nano Banana model id

# --- Prices in USD. TO VERIFY on the providers' pricing pages before the demo. ---
PRICES_PER_MTOK = {  # (input, output) per million tokens
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
    "gpt-5.5": (5.0, 30.0),  # third-party trackers, Dec 2026
}
PRICE_PER_IMAGE = {"gemini-3-pro-image-preview": 0.134}
USD_TO_EUR = 0.92  # TO VERIFY

# --- Reading affinity (decision Q21) ---
# affinity 1-5 -> (illustrations per chapter, share of the text read by the child)
AFFINITY_TABLE = {
    1: (4, 0.10),
    2: (3, 0.20),
    3: (3, 0.30),
    4: (2, 0.40),
    5: (2, 0.50),
}
MIN_ILLUSTRATIONS = 2  # never below: the brief wants the same hero in 2+ images
AFFINITY_DELTA = {"trop_dur": -1, "parfait": +1, "trop_facile": +1}


def next_affinity(current: int, feedback: str | None) -> int:
    if feedback is None:
        return current
    return max(1, min(5, current + AFFINITY_DELTA[feedback]))
