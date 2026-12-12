"""Block A entry points, called by the review loop (block C).

    write_chapter(story_dir, request)          -> Chapter   first version
    revise_chapter(story_dir, chapter, review) -> Chapter   rerun only the targeted agents
    update_bible(story_dir, chapter)           -> StoryBible after the chapter is kept

Command line, for a quick test:
    python -m letter.text data/stories/leo 4
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from letter import agents, llm
from letter.metrics import measure
from letter.schemas import (
    Chapter,
    ChapterRequest,
    Choice,
    CostEntry,
    DialogueBlock,
    HeroSheet,
    IllustrationBlock,
    NarrationBlock,
    Review,
    ScenePlan,
    StoryBible,
)


# --------------------------------------------------------------------------- files


def load_hero(story_dir: Path) -> HeroSheet:
    return HeroSheet.model_validate_json((story_dir / "hero.json").read_text(encoding="utf-8"))


def load_bible(story_dir: Path, hero: HeroSheet) -> StoryBible:
    path = story_dir / "bible.json"
    if path.exists():
        return StoryBible.model_validate_json(path.read_text(encoding="utf-8"))
    return StoryBible(story_id=hero.story_id)  # first chapter: empty bible


def load_request(story_dir: Path, chapter_number: int) -> ChapterRequest:
    path = story_dir / "chapters" / f"{chapter_number:02d}" / "request.json"
    return ChapterRequest.model_validate_json(path.read_text(encoding="utf-8"))


def save_json(path: Path, model) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- conversion


def to_chapter(request: ChapterRequest, plan: ScenePlan, draft: agents.Draft,
               costs: list[CostEntry], iteration: int = 1, grade: str = "CP") -> Chapter:
    blocks = []
    ill = 0
    for b in draft.blocks:
        if b.kind == "narration":
            blocks.append(NarrationBlock(text=b.text))
        elif b.kind == "dialogue":
            blocks.append(DialogueBlock(speaker=b.speaker, is_hero=b.is_hero, text=b.text))
        else:
            ill += 1
            blocks.append(IllustrationBlock(id=f"ill_{ill}", scene=b.text, characters=b.characters))
    chapter = Chapter(
        story_id=request.story_id,
        chapter_number=request.chapter_number,
        iteration=iteration,
        request=request,
        plan=plan,
        title=draft.title,
        hook=draft.hook,
        blocks=blocks,
        cliffhanger=draft.cliffhanger,
        next_choices=[Choice(id=i, text=t) for i, t in enumerate(draft.next_choices[:3], start=1)],
        costs=costs,
    )
    chapter.metrics = measure(chapter, grade)
    return chapter


def to_draft(chapter: Chapter) -> agents.Draft:
    blocks = []
    for b in chapter.blocks:
        if isinstance(b, NarrationBlock):
            blocks.append(agents.DraftBlock(kind="narration", speaker="", is_hero=False, text=b.text, characters=[]))
        elif isinstance(b, DialogueBlock):
            blocks.append(agents.DraftBlock(kind="dialogue", speaker=b.speaker, is_hero=b.is_hero, text=b.text, characters=[]))
        else:
            blocks.append(agents.DraftBlock(kind="illustration", speaker="", is_hero=False, text=b.scene, characters=b.characters))
    return agents.Draft(title=chapter.title, hook=chapter.hook, blocks=blocks,
                        cliffhanger=chapter.cliffhanger, next_choices=[c.text for c in chapter.next_choices])


# --------------------------------------------------------------------------- pipeline


def _run(story_dir: Path, request: ChapterRequest, *, plan: ScenePlan | None = None,
         draft: agents.Draft | None = None, remarks: dict[str, list[str]] | None = None,
         iteration: int = 1) -> Chapter:
    """Run scenarist -> writer -> level adapter, skipping the steps already given."""
    remarks = remarks or {}
    hero = load_hero(story_dir)
    bible = load_bible(story_dir, hero)
    costs: list[CostEntry] = []

    if plan is None:
        plan, cost = agents.scenarist(hero, bible, request, remarks.get("scenarist"))
        costs.append(cost)
    if draft is None:
        draft, cost = agents.writer(hero, bible, request, plan, remarks.get("writer"))
        costs.append(cost)

    before = to_chapter(request, plan, draft, [], iteration, hero.grade)
    adapted, cost = agents.level_adapter(hero, request, draft, before.metrics, remarks.get("level_adapter"))
    costs.append(cost)
    return to_chapter(request, plan, adapted, costs, iteration, hero.grade)


def write_chapter(story_dir: str | Path, request: ChapterRequest) -> Chapter:
    """First version of a chapter. Costs of this iteration are in chapter.costs."""
    return _run(Path(story_dir), request)


def revise_chapter(story_dir: str | Path, chapter: Chapter, review: Review) -> Chapter:
    """New iteration after a review. Only the agents named in target_agents rerun.

    scenarist targeted -> new plan, new text, new adaptation
    writer targeted    -> same plan, new text, new adaptation
    otherwise          -> same text, new adaptation only
    Remarks aimed at the illustrator are ignored here (block B).
    """
    remarks: dict[str, list[str]] = {}
    for score in review.scores:
        for agent in score.target_agents:
            remarks.setdefault(agent, []).append(f"[{score.criterion}, note {score.score}/5] {score.remark}")
    # The level adapter always reruns: give it every text remark.
    remarks.setdefault("level_adapter", [])
    for agent in ("scenarist", "writer"):
        remarks["level_adapter"] += remarks.get(agent, [])

    if "scenarist" in remarks:
        return _run(Path(story_dir), chapter.request, remarks=remarks, iteration=chapter.iteration + 1)
    if "writer" in remarks:
        return _run(Path(story_dir), chapter.request, plan=chapter.plan, remarks=remarks,
                    iteration=chapter.iteration + 1)
    return _run(Path(story_dir), chapter.request, plan=chapter.plan, draft=to_draft(chapter),
                remarks=remarks, iteration=chapter.iteration + 1)


BIBLE_SYSTEM = """Tu tiens la bible d'un feuilleton pour enfants. Tu reçois la bible actuelle et le chapitre qui vient d'être gardé.
Rends la bible complète mise à jour :
- ajoute les nouveaux personnages, lieux et objets, et mets à jour qui détient chaque objet ;
- ferme les fils résolus (closed_in), ouvre les nouveaux fils ;
- ajoute le résumé du chapitre (deux ou trois phrases), le choix qui y a mené et les choix proposés.
Ne supprime rien et ne modifie pas ce qui s'est passé dans les chapitres précédents."""


def update_bible(story_dir: str | Path, chapter: Chapter) -> tuple[StoryBible, CostEntry]:
    """Update bible.json with the kept chapter. Call once, after the loop."""
    story_dir = Path(story_dir)
    hero = load_hero(story_dir)
    bible = load_bible(story_dir, hero)
    user = (
        f"<bible>\n{bible.model_dump_json(indent=2)}\n</bible>\n\n"
        f"<chapitre>\n{chapter.model_dump_json(indent=2, exclude={'metrics', 'review', 'costs', 'plan'})}\n</chapitre>"
    )
    new_bible, cost = llm.ask(agent="bible", model=llm.SONNET, system=BIBLE_SYSTEM, user=user,
                              output=StoryBible, effort="low")
    new_bible.story_id = bible.story_id
    save_json(story_dir / "bible.json", new_bible)
    return new_bible, cost


# --------------------------------------------------------------------------- CLI


def render(chapter: Chapter) -> str:
    lines = [f"# {chapter.title}", "", f"**{chapter.hook}**", ""]
    for b in chapter.blocks:
        if isinstance(b, NarrationBlock):
            lines.append(b.text)
        elif isinstance(b, DialogueBlock):
            mark = "🧒 " if b.is_hero else ""
            lines.append(f"{mark}{b.speaker} : « {b.text} »")
        else:
            lines.append(f"[Illustration {b.id} : {b.scene}]")
        lines.append("")
    lines += [f"*{chapter.cliffhanger}*", ""] + [f"{c.id}. {c.text}" for c in chapter.next_choices]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Génère le texte d'un chapitre (bloc A).")
    parser.add_argument("story_dir", type=Path)
    parser.add_argument("chapter", type=int)
    parser.add_argument("--choice", type=int, help="Remplace le choix de request.json (1, 2 ou 3)")
    parser.add_argument("--out", type=Path, help="Fichier de sortie (défaut : chapters/NN/text_draft.json)")
    args = parser.parse_args(argv)

    request = load_request(args.story_dir, args.chapter)
    if args.choice:
        bible = load_bible(args.story_dir, load_hero(args.story_dir))
        previous = next((c for c in bible.chapters if c.number == args.chapter - 1), None)
        request.choice_id = args.choice
        if previous and len(previous.next_choices) >= args.choice:
            request.choice_text = previous.next_choices[args.choice - 1]

    chapter = write_chapter(args.story_dir, request)
    out = args.out or args.story_dir / "chapters" / f"{args.chapter:02d}" / "text_draft.json"
    save_json(out, chapter)

    print(render(chapter))
    print("\n---")
    print(json.dumps(chapter.metrics.model_dump(), ensure_ascii=False))
    total = sum(c.cost_eur for c in chapter.costs)
    for c in chapter.costs:
        print(f"{c.agent:14} {c.model:20} in={c.input_tokens:6} out={c.output_tokens:6} {c.duration_s:6.1f}s {c.cost_eur:.4f} €")
    print(f"Total : {total:.4f} €  →  {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
