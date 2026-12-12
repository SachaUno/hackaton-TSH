"""Turn the illustrations of a chapter into shots that name the exact assets to show.

The written text is the source of truth: each shot is what the child has just read where the
image sits, with the characters the writer listed.
"""

import hashlib
import json

from pydantic import BaseModel

from .. import config
from ..costs import CostTracker
from ..models import ChapterPlan, Story
from . import bible as vb


# Part of the cache key: change it when the question below changes what a shot must say.
PLANNER_VERSION = "staging-1"


class Scene(BaseModel):
    """One illustration as the writer asked for it."""

    scene: str
    characters: list[str] = []
    passage: str = ""
    after_segment: int | None = None


class ShotPlan(BaseModel):
    shots: list[vb.Shot]
    new_entities: list[vb.EntitySpec] = []


def plan_shots(story: Story, plan: ChapterPlan, scenes: list[Scene], chapter_text: str,
               bible: vb.VisualBible, client, costs: CostTracker) -> list[vb.Shot]:
    cache = json.dumps([PLANNER_VERSION, plan.beats, chapter_text, [[s.scene, s.characters, s.passage] for s in scenes]],
                       ensure_ascii=False)
    key = hashlib.sha1(cache.encode()).hexdigest()[:12]
    if key in bible.shots:
        return bible.shots[key]

    known = "\n".join(f"- {a.name} ({a.kind}): {a.description}" for a in bible.assets)
    memory = story.bible
    facts = [f"{name}: {text}" for group in (memory.characters, memory.places, memory.objects)
             for name, text in group.items()]
    facts += [f"Still unsolved: {thread}" for thread in memory.open_threads]
    images = "\n".join(
        f"IMAGE {i}\n  Writer's description: {s.scene}\n"
        + (f"  Text read just before the image:\n  {s.passage}\n" if s.passage else "")
        + (f"  Characters in the image: {', '.join(s.characters)}\n" if s.characters else "")
        for i, s in enumerate(scenes, start=1)
    )
    question = (
        "Storyboard the illustrations of an illustrated children's chapter. The chapter text is the only "
        "truth: a child compares each picture with the words next to it.\n"
        f"Known cast, places and objects:\n{known}\n\n"
        "Story so far (French):\n" + "\n".join(facts) + "\n\n"
        f"Chapter events (French): {' / '.join(plan.beats)}\n\n"
        + (f"Chapter text (French):\n{chapter_text}\n\n" if chapter_text else "")
        + images
        + f"\nReturn exactly {len(scenes)} shots, one per image, same order. `action`: what we see at that "
        "point of the text, in English, under 50 words, with who holds what and how they feel, without "
        "re-describing anyone's appearance. Never show something that happens later in the text. `framing`: "
        "camera distance and angle, vary it between shots, and keep every point of contact visible. "
        "`staging`: the blocking of the picture, under 80 words. For each character: where they are (left, "
        "centre or right, foreground or middle ground), their posture and the surface of the place that "
        "carries them, what each hand or paw holds or touches, and what they look at (the thing they act on "
        "or each other, never the viewer). Give their sizes relative to each other (a cat is knee-high to a "
        "child). Put whatever is acted on within reach of whoever acts on it, on the floor when the text says "
        "floor. One simple action per character, only what a single still picture can show. "
        "`must_show`: up to 5 concrete visible things the text requires. `must_not_show`: things the story says are absent, lost, hidden or not yet revealed "
        "(a stolen object, a character not met yet). `characters`, `place`, `objects`: names copied exactly "
        f"from the list; at most {config.MAX_CHARACTERS_PER_IMAGE} characters; the hero "
        f"{story.hero.first_name} appears in every shot. Plan all shots together: the same place keeps the "
        "same name, layout and lighting, and a character keeps the objects they carry until the text says "
        "otherwise. If a shot needs a recurring character, place or object that is not in the list, add it "
        "to `new_entities` with a full English visual description and use its name. Never add crowds or "
        "extras as entities."
    )
    for _ in range(2):
        answer = client.ask(question, ShotPlan, costs)
        if len(answer.shots) == len(scenes):
            break
    else:
        raise ValueError(f"Shot planner returned {len(answer.shots)} shots for {len(scenes)} images.")
    for spec in answer.new_entities:
        bible.register(spec)
    shots = [_resolve(shot, scene, story.hero.first_name, bible) for shot, scene in zip(answer.shots, scenes)]
    bible.shots[key] = shots
    return shots


def _resolve(shot: vb.Shot, scene: Scene, hero: str, bible: vb.VisualBible) -> vb.Shot:
    """Replace names by canonical asset names, drop unknown ones, put the hero first.
    The writer's list of characters wins over the planner's."""

    def canonical(names: list[str], kind: str) -> list[str]:
        found = [bible.find(n) for n in names]
        return list(dict.fromkeys(a.name for a in found if a and a.kind == kind))

    listed = canonical(scene.characters, "character")
    characters = canonical([hero, *(listed or shot.characters)], "character")
    place = canonical([shot.place] if shot.place else [], "place")
    return shot.model_copy(update={
        "characters": characters[: config.MAX_CHARACTERS_PER_IMAGE],
        "place": place[0] if place else None,
        "objects": canonical(shot.objects, "object"),
    })
