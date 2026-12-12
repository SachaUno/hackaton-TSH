"""Casting: describe each character, place and object once, then draw its reference sheet.

Order matters for consistency:
1. a style plate fixes linework and palette before anybody is drawn;
2. each character gets an anchor portrait (best of several candidates);
3. the multi-view sheet is derived from that anchor, never from text again.
"""

import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel

from .. import config
from ..costs import CostTracker
from ..models import Story
from . import bible as vb
from . import styles
from .gemini import Ref

STYLE_REF = "art style reference only: copy its linework, colouring and palette, not its content."


class SameAs(BaseModel):
    name: str  # a requested name
    existing: str  # the already designed entity it refers to


class EntityList(BaseModel):
    entities: list[vb.EntitySpec]
    same_as: list[SameAs] = []


class BestCandidate(BaseModel):
    best_index: int  # 1-based


def open_bible(story: Story) -> vb.VisualBible:
    existing = vb.load(story.id)
    if existing:
        return existing
    return vb.VisualBible(
        style_block=styles.style_block(story.hero.art_style),
        universe_block=styles.universe_block(story.hero.universe),
    )


def describe_cast(story: Story, bible: vb.VisualBible, client, costs: CostTracker,
                  names: list[str] = [], context: str = "") -> None:
    """Freeze the visual description of everything the story knows, plus `names`:
    characters the chapter text brings in, described from `context`."""
    hero = story.hero
    wanted = [hero.first_name, *(r.name for r in hero.relatives), *story.bible.characters,
              *story.bible.places, *story.bible.objects, *names]
    missing = [name for name in {vb.key(n): n for n in wanted if n.strip()}.values() if not bible.find(name)]
    if not missing:
        return

    facts = [f"HERO {hero.first_name}: {hero.age} years old, {hero.appearance}. {hero.personality}"]
    facts += [f"RELATIVE {r.name}: {r.role}. {r.description}" for r in hero.relatives]
    for label, entries in (("CHARACTER", story.bible.characters), ("PLACE", story.bible.places),
                           ("OBJECT", story.bible.objects)):
        facts += [f"{label} {name}: {text}" for name, text in entries.items()]
    known = [f"{a.name}: {a.description}" for a in bible.assets]
    if context:
        facts.append(f"CHAPTER BEING ILLUSTRATED:\n{context}")

    answer = client.ask(
        "You are the character designer of an illustrated children's serial. All people are fictional.\n"
        f"Universe: {bible.universe_block}\n\nStory facts (in French):\n" + "\n".join(facts)
        + ("\n\nAlready designed, do not redesign:\n" + "\n".join(known) if known else "")
        + f"\n\nDesign exactly these entities: {', '.join(missing)}.\n"
        "For each, write `description` in English, 25-45 words, concrete and drawable: for a person, "
        "apparent age, body size, skin, hair colour and cut, eyes, and ONE fixed outfit with exact colours; "
        "for an animal, fur colours and markings; for a place or object, shapes, materials and colours. "
        "Keep every trait given in the facts. Give each character a different dominant colour and silhouette "
        "so they are never confused. `marker` is the single most recognisable detail. "
        "If a requested name is the same being, place or thing as one already designed (another wording, "
        "a title, a nickname), do not design it: return it in `same_as`. "
        "If two names are the same being (a teacher who is a queen in the story), return one entity and put "
        "the other name in `aliases`. Keep `name` exactly as written.",
        EntityList, costs,
    )
    for pair in answer.same_as:
        asset = bible.find(pair.existing)
        if asset and not bible.find(pair.name):
            asset.aliases.append(pair.name)
    for spec in answer.entities:
        if vb.key(spec.name) == vb.key(hero.first_name):
            spec.marker = spec.marker or hero.appearance
        bible.register(spec)
    if not bible.find(hero.first_name):  # everything else depends on the hero
        raise RuntimeError(f"The designer did not return the hero «{hero.first_name}»; run again.")


def ensure_style_plate(story: Story, bible: vb.VisualBible, client, costs: CostTracker) -> Path:
    if bible.style_plate and vb.absolute(bible.style_plate).exists():
        return vb.absolute(bible.style_plate)
    path = client.image(
        f"Art style: {bible.style_block}. An empty establishing landscape of this universe: "
        f"{bible.universe_block}. No people, no animals. {styles.AVOID}",
        vb.visual_dir(story.id) / "style_plate", costs,
    )
    bible.style_plate = vb.relative(path)
    return path


def draw_asset(story: Story, bible: vb.VisualBible, asset: vb.Asset, client, costs: CostTracker,
               out_dir: Path | None = None) -> None:
    """Draw the reference image(s) of one asset. Does nothing if they already exist."""
    if asset.sheet and vb.absolute(asset.sheet).exists():
        return
    out_dir = out_dir or vb.visual_dir(story.id)
    # ASCII only: fal.ai sends the file name in an HTTP header, and "léo" breaks the upload
    ascii_name = unicodedata.normalize("NFKD", asset.name.casefold()).encode("ascii", "ignore").decode()
    slug = "".join(c if c.isalnum() else "_" for c in ascii_name)
    style_ref: Ref = (STYLE_REF, vb.absolute(bible.style_plate))
    look = f"{asset.description} Signature detail, always visible: {asset.marker}."

    if asset.kind == "place":
        prompt = (f"Art style: {bible.style_block}. Establishing view of the place «{asset.name}»: {look} "
                  f"Universe: {bible.universe_block}. No people, no animals. {styles.AVOID}")
        asset.sheet = vb.relative(client.image(prompt, out_dir / f"place_{slug}", costs, [style_ref]))
        return
    if asset.kind == "object":
        prompt = (f"Art style: {bible.style_block}. The object «{asset.name}» alone, centred on a plain white "
                  f"background: {look} {styles.AVOID}")
        asset.sheet = vb.relative(client.image(prompt, out_dir / f"object_{slug}", costs, [style_ref], "1:1"))
        return

    is_hero = asset.name.casefold() == story.hero.first_name.casefold()
    prompt = (f"Art style: {bible.style_block}. Full-body character design of {asset.name}: {look} "
              "Front view, standing, neutral relaxed expression, even light, plain white background, "
              f"one single character, entire body visible. {styles.AVOID}")
    candidates = [
        client.image(prompt, out_dir / f"{slug}_candidate{i + 1}", costs, [style_ref], "3:4")
        for i in range(config.CASTING_CANDIDATES if is_hero else 1)
    ]
    anchor = candidates[0]
    if len(candidates) > 1:
        choice = client.ask(
            f"Pick the portrait that best matches this description and reads best for a child: {look} "
            "Answer with the image number.",
            BestCandidate, costs, [("candidate", p) for p in candidates],
        )
        anchor = candidates[min(max(choice.best_index, 1), len(candidates)) - 1]
    asset.anchor = vb.relative(anchor)

    sheet = client.image(
        "Character turnaround sheet of the exact same character as Image 1: front view, three-quarter view, "
        "side profile and a face close-up with a smile, side by side on a plain white background. Identical face, "
        f"hair, outfit, colours and proportions in every view. {look} Art style: {bible.style_block}. "
        "No text or labels.",
        out_dir / f"{slug}_sheet", costs,
        [("the character to reproduce exactly.", anchor)], "16:9",
    )
    asset.sheet = vb.relative(sheet)


def draw_assets(story: Story, bible: vb.VisualBible, assets: list[vb.Asset], client,
                costs: CostTracker) -> None:
    """Draw the missing sheets in parallel, saving what succeeded even if one fails."""
    ensure_style_plate(story, bible, client, costs)
    try:
        with ThreadPoolExecutor(max_workers=config.IMAGE_CONCURRENCY) as pool:
            list(pool.map(lambda a: draw_asset(story, bible, a, client, costs), assets))
    finally:
        vb.save(story.id, bible)
