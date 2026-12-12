"""Frozen style and universe blocks, in English, injected in every image prompt.

The text is copied into the story's visual bible at creation, so editing this file
never changes the look of a season already started.
"""

import unicodedata

STYLES = {
    "bd europeenne": "Franco-Belgian children's comic (ligne claire): clean even black outlines, "
    "flat bright colours, very light cel shading, rounded friendly shapes, readable backgrounds",
    "comic us": "American all-ages comic: bold inked outlines with varied weight, saturated colours, "
    "two-tone cel shading, dynamic but friendly poses",
    "manga": "all-ages manga illustration in colour: thin crisp linework, large expressive eyes, "
    "soft cel shading, clean screentone-like textures",
}

UNIVERSES = {
    "medieval": "storybook Middle Ages: warm grey stone castle, wooden doors, torches, banners, "
    "tunics and capes, no modern objects",
    "espace": "friendly retro-futuristic space: rounded white-and-orange ships, deep blue starry skies, "
    "soft glowing panels, padded space suits",
    "ninja": "traditional Japanese-inspired village: wooden dojo, paper sliding doors, tiled roofs, "
    "lanterns, bamboo, cloth ninja clothes",
    "aventure": "explorer adventure: lush forests, rope bridges, old stone ruins, canvas backpacks, "
    "warm golden light",
    "vie quotidienne": "present-day small French town: home, school, park, everyday clothes",
}

AVOID = (
    "No text, letters, captions, speech bubbles or watermark. One single scene: no panels, no collage, "
    "no character sheet layout. Not photorealistic. Gentle content suitable for children aged 6 to 12."
)


def _key(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c)).strip()


def style_block(art_style: str) -> str:
    return STYLES.get(_key(art_style), f"children's book illustration in {art_style} style, consistent linework")


def universe_block(universe: str) -> str:
    return UNIVERSES.get(_key(universe), f"{universe} universe, consistent architecture, props and palette")
