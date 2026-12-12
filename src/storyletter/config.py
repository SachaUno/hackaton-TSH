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
# Standard Nano Banana, used with a Gemini key only. Google retires this model on 2027-03-15.
IMAGE_MODEL = "gemini-2.5-flash-image"
VISION_MODEL = "gemini-3.8-flash"  # describes the cast, plans shots, checks resemblance
# Used instead when FAL_KEY is set:
FAL_IMAGE_MODEL = "fal-ai/nano-banana"  # standard Nano Banana: sheets of characters, places and objects
FAL_SCENE_MODEL = "fal-ai/bytedance/seedream/v4.5/edit"  # chapter illustrations
FAL_SCENE_SIZES = {"4:3": {"width": 2304, "height": 1728}}  # Seedream needs 3.7 MP or more
FAL_VISION_MODEL = "google/gemini-3.8-flash"

# --- Visual consistency (block B) ---
IMAGE_SIZE = None  # standard Nano Banana has a single size; "2K" only with a Pro model
CONSISTENCY_THRESHOLD = 0.82  # below this an image is redrawn
MAX_IMAGE_ATTEMPTS = 3
CASTING_CANDIDATES = 2  # hero portraits to choose from
MAX_CHARACTERS_PER_IMAGE = 4
IMAGE_CONCURRENCY = 3

# --- Prices in USD. TO VERIFY on the providers' pricing pages before the demo. ---
PRICES_PER_MTOK = {  # (input, output) per million tokens
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
    "gemini-3.8-flash": (0.75, 3.75),  # until 2026-12-31
    "google/gemini-3.8-flash": (0.75, 3.75),  # fallback, fal reports the real cost
    "gpt-5.5": (5.0, 30.0),  # third-party trackers, Dec 2026
}
PRICE_PER_IMAGE = {
    "gemini-2.5-flash-image": 0.039,
    "fal-ai/nano-banana": 0.0398,
    "gemini-3-pro-image": 0.134,
    "gemini-nano-banana-3": 0.0504,
    "fal-ai/nano-banana-pro": 0.15,
    "fal-ai/bytedance/seedream/v4.5/edit": 0.04,
}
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
