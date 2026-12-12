"""Work on the images without running the whole loop.

    uv run python -m storyletter.visual cast leo               # all reference sheets, once
    uv run python -m storyletter.visual cast leo --redo Tom    # redraw one you do not like
    uv run python -m storyletter.visual chapter leo 4          # illustrate the text of block A
    uv run python -m storyletter.visual draw leo "Léo ouvre la trappe" "Léo et Tom descendent"
"""

import argparse
from pathlib import Path

from letter import schemas as ls
from letter import text as block_a_text

from .. import config, storage
from .. import letter as page
from ..agents import block_a, illustrator
from ..costs import CostTracker
from ..models import ChapterPlan
from . import bible as vb
from . import casting
from .fal import default_client


def illustrate_chapter(story_id: str, source: Path, out: Path, costs: CostTracker, client) -> ls.Chapter:
    """Draw the illustration blocks of a chapter written by block A and fill their image_path."""
    chapter = ls.Chapter.model_validate_json(source.read_text(encoding="utf-8"))
    story = block_a.load_story(story_id)
    story.current_chapter = chapter.chapter_number - 1
    options = [c.text for c in chapter.next_choices]
    text = block_a.draft_to_text(block_a_text.to_draft(chapter), options)
    if not text.illustrations:
        raise ValueError(f"{source} has no illustration block.")
    plan = ChapterPlan(
        hook=chapter.hook, beats=chapter.plan.beats if chapter.plan else [chapter.title],
        cliffhanger=chapter.cliffhanger, next_options=options,
        illustration_moments=[s.scene for s in text.illustrations],
    )
    start = len(costs.entries)
    images = illustrator.illustrate(
        story, plan, storage.story_dir(story_id) / "illustrations" / f"ch{chapter.chapter_number}" / "text",
        costs, client=client, text=text,
    )
    blocks = [b for b in chapter.blocks if isinstance(b, ls.IllustrationBlock) and b.scene.strip()]
    for block, image in zip(blocks, images):
        block.image_path = image.path
    spent = costs.entries[start:]
    chapter.costs.append(ls.CostEntry(
        agent="illustrator", model=config.FAL_SCENE_MODEL, calls=len(spent),
        images=sum(e.images for e in spent), duration_s=round(sum(e.duration_s for e in spent), 2),
        cost_eur=round(sum(e.cost_usd for e in spent) * config.USD_TO_EUR, 4),
    ))
    block_a_text.save_json(out, chapter)
    for block, image in zip(blocks, images):
        print(f"{block.id}  {image.resemblance_score}  {image.path}")
    view = page.view_of(story, chapter.chapter_number, text, images)
    printed = page.write_letter(view, story_id, page.feedback_url(story_id, chapter.chapter_number))
    print(f"Letter to print: {printed}")
    return chapter


def main() -> None:
    parser = argparse.ArgumentParser(description="Reference sheets and test illustrations.")
    commands = parser.add_subparsers(dest="command", required=True)
    cast = commands.add_parser("cast")
    cast.add_argument("story_id")
    cast.add_argument("--redo", action="append", default=[], help="Asset name to draw again.")
    chapter = commands.add_parser("chapter")
    chapter.add_argument("story_id")
    chapter.add_argument("number", type=int)
    chapter.add_argument("--file", type=Path, help="Chapter JSON (default: chapters/NN/text_draft.json)")
    draw = commands.add_parser("draw")
    draw.add_argument("story_id")
    draw.add_argument("moments", nargs="+")
    args = parser.parse_args()

    costs = CostTracker()
    client = default_client()

    if args.command == "cast":
        story = block_a.load_story(args.story_id)
        bible = casting.open_bible(story)
        casting.describe_cast(story, bible, client, costs)
        for name in args.redo:
            asset = bible.find(name)
            if not asset:
                parser.error(f"Unknown asset «{name}». Known: {', '.join(a.name for a in bible.assets)}")
            asset.anchor = asset.sheet = None
        casting.draw_assets(story, bible, bible.assets, client, costs)
        illustrator.make_reference_sheet(story, vb.visual_dir(story.id), costs, client=client)
        for asset in bible.assets:
            print(f"{asset.kind:9} {asset.name:20} {asset.sheet}")
    elif args.command == "chapter":
        folder = storage.story_dir(args.story_id) / "chapters" / f"{args.number:02d}"
        source = args.file or folder / "text_draft.json"
        illustrate_chapter(args.story_id, source, folder / "chapter.json", costs, client)
        print(f"Chapter with images: {folder / 'chapter.json'}")
    else:
        story = block_a.load_story(args.story_id)
        plan = ChapterPlan(hook="test", beats=args.moments, cliffhanger="test", next_options=["a", "b"],
                           illustration_moments=args.moments)
        out_dir = vb.visual_dir(story.id) / "tests"
        for image in illustrator.illustrate(story, plan, out_dir, costs, client=client):
            print(f"{image.resemblance_score}  {image.path}")

    print(f"Cost: {costs.total_usd:.2f} USD, {len(costs.entries)} AI calls")


if __name__ == "__main__":
    main()
