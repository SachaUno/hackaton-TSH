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
# Without this, scene models paste the characters in front of the background.
PHYSICS = (
    "Physically coherent staging: the characters and the setting share one eye level and perspective; "
    "every character rests their weight on a surface of the setting, with a contact shadow; hands grip what "
    "they hold and touch what they act on, and nothing floats or passes through anything else; characters "
    "look at what they are doing or at each other, not at the viewer; keep real relative sizes, also in the "
    "foreground (a cat is knee-high to a child). Redraw the setting as seen from this camera: its reference "
    "gives the design, not the viewpoint. No frame, border or margin around the picture."
)


class CharacterCheck(BaseModel):
    name: str
    score: float  # 0-1
    problems: str = ""


class Verdict(BaseModel):
    characters: list[CharacterCheck]
    style_score: float  # 0-1
    scene_score: float  # 0-1: shows the moment of the text, contradicts nothing
    contradictions: str = ""
    staging_score: float  # 0-1: characters really stand in the place and touch what they act on
    staging_problems: str = ""
    setting_score: float  # 0-1: place and objects as on their references
    unwanted: bool = False  # extra character, duplicate, text or split panels
    fix: str = ""

    def overall(self, expected: list[str]) -> float:
        """The weakest point decides: one wrong face, or a picture that says something else
        than the text, makes the whole image wrong."""
        seen = {vb.key(c.name): c.score for c in self.characters}  # the judge may drop an accent
        score = min([seen.get(vb.key(name), 0.0) for name in expected]
                    + [self.style_score, self.scene_score, self.staging_score, self.setting_score])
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
        f"Blocking, follow it precisely: {shot.staging}" if shot.staging else "",
        f"Exactly these characters, each once, and nobody else: {', '.join(shot.characters)}.",
        f"Clearly visible: {'; '.join(shot.must_show)}." if shot.must_show else "",
        f"Must not appear anywhere: {'; '.join(shot.must_not_show)}." if shot.must_not_show else "",
        "The reference sheets are models only: never reproduce their layout or their plain background.",
        "Paint one full scene: the characters stand inside the setting and do the action, the background "
        "reaches every edge, and each character appears once, seen from a single angle.",
        PHYSICS,
        styles.AVOID,
        f"Fix from the previous attempt: {correction}" if correction else "",
    ]
    return " ".join(p for p in parts if p)


def check(bible: vb.VisualBible, shot: vb.Shot, image: Path, client, costs: CostTracker,
          passage: str = "") -> Verdict | None:
    """Vision comparison with the sheets and with the text. Never blocks a generation:
    returns None on failure."""
    wanted = f"The picture must show: {shot.action} "
    if shot.staging:
        wanted += f"Intended blocking: {shot.staging} "
    if shot.must_show:
        wanted += f"Visible: {'; '.join(shot.must_show)}. "
    if shot.must_not_show:
        wanted += f"Absent: {'; '.join(shot.must_not_show)}. "
    if passage:
        wanted += f"It sits next to this French text, which it must match: «{passage}» "
    sheets = [(f"reference sheet of {n}.", vb.absolute(bible.find(n).sheet)) for n in shot.characters]
    for name in ([shot.place] if shot.place else []) + shot.objects:
        asset = bible.find(name)
        sheets.append((f"reference of the {asset.kind} «{asset.name}».", vb.absolute(asset.sheet)))
    try:
        return client.ask(
            "The last image is a new illustration; the others are references. Compare strictly, as a child who "
            f"knows these characters would. Expected characters: {', '.join(shot.characters)}. For each, give "
            "`name` exactly as written and `score` 0-1 (1 = same face, hair, outfit, colours and signature "
            "detail; 0 = absent) with `problems`. `style_score` 0-1 against this style: "
            f"{bible.style_block}. {wanted}`scene_score` 0-1: 1 = shows that moment, with the required things "
            "and nothing that contradicts it; list what is wrong in `contradictions`. `staging_score` 0-1, judged "
            "severely: 1 = placement and interactions make physical sense, with feet and paws on a surface, "
            "hands really holding or touching what the action uses, eyes on the right thing, consistent sizes and "
            "perspective, nothing floating, pasted on or passing through; list every fault in "
            "`staging_problems`. `setting_score` 0-1: the "
            "place and objects keep the architecture, materials, shapes and colours of their references; another "
            "viewpoint or a partial view is fine; 1 if no such reference is given. `unwanted` = true for an "
            "extra or duplicated character, any written text, split panels, a reference-sheet layout (several "
            "views or a line-up) or a plain empty background instead of a setting. `fix`: one short English "
            "instruction that would repair the image.",
            Verdict, costs, [*sheets, ("style reference.", vb.absolute(bible.style_plate)),
                             ("the new illustration to check.", image)],
        )
    except Exception as error:  # the judge is a guard, not a dependency
        print(f"[illustrator] visual check skipped: {error}")
        return None


def draw_shot(bible: vb.VisualBible, shot: vb.Shot, out: Path, client, costs: CostTracker,
              previous: Path | None = None, correction: str = "",
              passage: str = "") -> tuple[Path, str, float | None]:
    """Return (best image, its prompt, its consistency score). Retries start again from the
    sheets, never from the failed image, so errors do not pile up."""
    refs = references(bible, shot, previous)
    best: tuple[Path, str, float | None] | None = None
    hint = correction
    for attempt in range(1, config.MAX_IMAGE_ATTEMPTS + 1):
        prompt = prompt_for(bible, shot, hint)
        image = client.image(prompt, out.with_name(f"{out.name}_try{attempt}"), costs, refs, scene=True)
        verdict = check(bible, shot, image, client, costs, passage)
        if verdict is None:
            return best or (image, prompt, None)
        score = verdict.overall(shot.characters)
        if best is None or score > best[2]:
            best = (image, prompt, score)
        if score >= config.CONSISTENCY_THRESHOLD:
            break
        problems = "; ".join(f"{c.name}: {c.problems}" for c in verdict.characters if c.problems)
        hint = " ".join(filter(None, [correction, verdict.fix, problems, verdict.staging_problems, verdict.contradictions]))
    return best
