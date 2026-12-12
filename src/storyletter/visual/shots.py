"""Turn the scenarist's moments into shots that name the exact assets to show."""

import hashlib

from pydantic import BaseModel

from .. import config
from ..costs import CostTracker
from ..models import ChapterPlan, Story
from . import bible as vb


class ShotPlan(BaseModel):
    shots: list[vb.Shot]
    new_entities: list[vb.EntitySpec] = []


def plan_shots(story: Story, plan: ChapterPlan, bible: vb.VisualBible, client,
               costs: CostTracker) -> list[vb.Shot]:
    moments = plan.illustration_moments
    key = hashlib.sha1("\n".join(moments).encode()).hexdigest()[:12]
    if key in bible.shots:
        return bible.shots[key]

    known = "\n".join(f"- {a.name} ({a.kind}): {a.description}" for a in bible.assets)
    question = (
        "Storyboard an illustrated children's chapter.\n"
        f"Known cast, places and objects:\n{known}\n\n"
        f"Chapter events (French): {' / '.join(plan.beats)}\n"
        "Moments to illustrate, in order:\n"
        + "\n".join(f"{i}. {m}" for i, m in enumerate(moments, start=1))
        + f"\n\nReturn exactly {len(moments)} shots, same order. `action`: what we see, in English, under 40 "
        "words, without re-describing anyone's appearance. `framing`: camera distance and angle, vary it between "
        f"shots. `characters`, `place`, `objects`: names copied exactly from the list; at most "
        f"{config.MAX_CHARACTERS_PER_IMAGE} characters; the hero {story.hero.first_name} appears in every shot. "
        "If a moment needs a recurring character, place or object that is not in the list, add it to "
        "`new_entities` with a full English visual description and use its name. Never add crowds or extras "
        "as entities."
    )
    for _ in range(2):
        answer = client.ask(question, ShotPlan, costs)
        if len(answer.shots) == len(moments):
            break
    else:
        raise ValueError(f"Shot planner returned {len(answer.shots)} shots for {len(moments)} moments.")
    for spec in answer.new_entities:
        bible.register(spec)
    shots = [_resolve(shot, story.hero.first_name, bible) for shot in answer.shots]
    bible.shots[key] = shots
    return shots


def _resolve(shot: vb.Shot, hero: str, bible: vb.VisualBible) -> vb.Shot:
    """Replace names by canonical asset names, drop unknown ones, put the hero first."""

    def canonical(names: list[str], kind: str) -> list[str]:
        found = [bible.find(n) for n in names]
        return list(dict.fromkeys(a.name for a in found if a and a.kind == kind))

    characters = canonical([hero, *shot.characters], "character")[: config.MAX_CHARACTERS_PER_IMAGE]
    place = canonical([shot.place] if shot.place else [], "place")
    return shot.model_copy(update={
        "characters": characters,
        "place": place[0] if place else None,
        "objects": canonical(shot.objects, "object"),
    })
