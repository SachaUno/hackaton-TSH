"""Work on the images without waiting for the text agents.

    uv run python -m storyletter.visual cast leo               # all reference sheets, once
    uv run python -m storyletter.visual cast leo --redo Tom    # redraw one you do not like
    uv run python -m storyletter.visual draw leo "Léo ouvre la trappe" "Léo et Tom descendent"
"""

import argparse

from .. import storage
from ..agents import illustrator
from ..costs import CostTracker
from ..models import ChapterPlan
from . import bible as vb
from . import casting
from .fal import default_client


def main() -> None:
    parser = argparse.ArgumentParser(description="Reference sheets and test illustrations.")
    commands = parser.add_subparsers(dest="command", required=True)
    cast = commands.add_parser("cast")
    cast.add_argument("story_id")
    cast.add_argument("--redo", action="append", default=[], help="Asset name to draw again.")
    draw = commands.add_parser("draw")
    draw.add_argument("story_id")
    draw.add_argument("moments", nargs="+")
    args = parser.parse_args()

    story = storage.load_story(args.story_id)
    costs = CostTracker()
    client = default_client()

    if args.command == "cast":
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
    else:
        plan = ChapterPlan(hook="test", beats=args.moments, cliffhanger="test", next_options=["a", "b"],
                           illustration_moments=args.moments)
        out_dir = vb.visual_dir(story.id) / "tests"
        for image in illustrator.illustrate(story, plan, out_dir, costs, client=client):
            print(f"{image.resemblance_score}  {image.path}")

    print(f"Cost: {costs.total_usd:.2f} USD, {len(costs.entries)} AI calls")


if __name__ == "__main__":
    main()
