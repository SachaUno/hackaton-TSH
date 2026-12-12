"""Draw one shot: bound references, prompt, visual check, targeted retry."""

from pathlib import Path

from pydantic import BaseModel

from .. import config
from ..costs import CostTracker
from . import bible as vb
from . import styles
from .casting import STYLE_REF
from .gemini import Ref

MAX_REFS = 10  # Gemini's limit for images kept with high fidelity


class CharacterCheck(BaseModel):
    name: str
    score: float  # 0-1
    problems: str = ""


class Verdict(BaseModel):
    characters: list[CharacterCheck]
    style_score: float  # 0-1
    unwanted: bool = False  # extra character, duplicate, text or split panels
    fix: str = ""

    def overall(self, expected: list[str]) -> float:
        """The weakest point decides: one wrong face makes the whole image wrong."""
        seen = {c.name.casefold(): c.score for c in self.characters}
        score = min([seen.get(name.casefold(), 0.0) for name in expected] + [self.style_score])
        return max(0.0, min(score, 0.5 if self.unwanted else 1.0))


def references(bible: vb.VisualBible, shot: vb.Shot, previous: Path | None) -> list[Ref]:
    """Identity first (one sheet per character), then place, objects, style, continuity."""
    refs: list[Ref] = []
    for name in shot.characters:
        asset = bible.find(name)
        refs.append((
            f"reference sheet of {asset.name}. {asset.description} Copy face, hair, outfit, colours and "
            f"proportions exactly; always show: {asset.marker}.",
            vb.absolute(asset.sheet),
        ))
    for name in ([shot.place] if shot.place else []) + shot.objects:
        asset = bible.find(name)
        refs.append((f"the {asset.kind} «{asset.name}», keep the same design. {asset.description}",
                     vb.absolute(asset.sheet)))
    refs = refs[: MAX_REFS - 2]
    refs.append((STYLE_REF, vb.absolute(bible.style_plate)))
    if previous:
        refs.append((
            "an earlier illustration in the same place: keep the same setting and lighting. Take nobody's "
            "appearance from it, the reference sheets above are the only truth.",
            previous,
        ))
    return refs


def prompt_for(bible: vb.VisualBible, shot: vb.Shot, correction: str = "") -> str:
    parts = [
        f"Art style for the whole image: {bible.style_block}.",
        f"Universe: {bible.universe_block}.",
        f"Draw one new illustration. Scene: {shot.action}",
        f"Framing: {shot.framing}." if shot.framing else "",
        f"Exactly these characters, each once, and nobody else: {', '.join(shot.characters)}.",
        "The sheets show several views of one character: draw that character once.",
        styles.AVOID,
        f"Fix from the previous attempt: {correction}" if correction else "",
    ]
    return " ".join(p for p in parts if p)


def check(bible: vb.VisualBible, shot: vb.Shot, image: Path, client, costs: CostTracker) -> Verdict | None:
    """Vision comparison with the sheets. Never blocks a generation: returns None on failure."""
    sheets = [(f"reference sheet of {n}.", vb.absolute(bible.find(n).sheet)) for n in shot.characters]
    try:
        return client.ask(
            "The last image is a new illustration; the others are references. Compare strictly, as a child who "
            f"knows these characters would. Expected characters: {', '.join(shot.characters)}. For each, give "
            "`name` exactly as written and `score` 0-1 (1 = same face, hair, outfit, colours and signature "
            "detail; 0 = absent) with `problems`. `style_score` 0-1 against this style: "
            f"{bible.style_block}. `unwanted` = true for an extra or duplicated character, any written text, or "
            "split panels. `fix`: one short English instruction that would repair the image.",
            Verdict, costs, [*sheets, ("style reference.", vb.absolute(bible.style_plate)),
                             ("the new illustration to check.", image)],
        )
    except Exception as error:  # the judge is a guard, not a dependency
        print(f"[illustrator] visual check skipped: {error}")
        return None


def draw_shot(bible: vb.VisualBible, shot: vb.Shot, out: Path, client, costs: CostTracker,
              previous: Path | None = None, correction: str = "") -> tuple[Path, str, float | None]:
    """Return (best image, its prompt, its consistency score). Retries start again from the
    sheets, never from the failed image, so errors do not pile up."""
    refs = references(bible, shot, previous)
    best: tuple[Path, str, float | None] | None = None
    hint = correction
    for attempt in range(1, config.MAX_IMAGE_ATTEMPTS + 1):
        prompt = prompt_for(bible, shot, hint)
        image = client.image(prompt, out.with_name(f"{out.name}_try{attempt}"), costs, refs, scene=True)
        verdict = check(bible, shot, image, client, costs)
        if verdict is None:
            return best or (image, prompt, None)
        score = verdict.overall(shot.characters)
        if best is None or score > best[2]:
            best = (image, prompt, score)
        if score >= config.CONSISTENCY_THRESHOLD:
            break
        problems = "; ".join(f"{c.name}: {c.problems}" for c in verdict.characters if c.problems)
        hint = " ".join(filter(None, [correction, verdict.fix, problems]))
    return best
