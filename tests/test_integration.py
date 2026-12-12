"""Blocks A, B, C and D together, with no API call.

The text is the real chapter 4 that block A produced (data/stories/leo/chapters/04/text_draft.json),
replayed by a fake Claude. The image model, the judge and the reviewer are fakes too.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from letter import agents as block_a_agents
from letter import llm
from letter import schemas as ls
from letter import text as block_a_text
from storyletter import config, pipeline, storage
from storyletter.agents import block_a, illustrator, reviewer
from storyletter.costs import CostTracker
from storyletter.errors import AgentUnavailable
from storyletter.letter import build_view
from storyletter.models import ChapterRequest, ChildChoice, CriterionScore, Illustration
from storyletter.visual import bible as vb
from storyletter.visual.__main__ import illustrate_chapter
from storyletter.visual.casting import BestCandidate, EntityList
from storyletter.visual.scene import CharacterCheck, Verdict
from storyletter.visual.shots import ShotPlan

REPO = Path(__file__).resolve().parents[1]
CHAPTER = ls.Chapter.model_validate_json(
    (REPO / "data/stories/leo/chapters/04/text_draft.json").read_text(encoding="utf-8"))
PLACES = ["La trappe", "Le couloir noir", "La salle secrète"]


class Claude:
    """Stands for letter.llm.ask: replays block A's chapter and records the prompts."""

    def __init__(self):
        self.calls = []
        self.adapt = lambda draft, call: draft

    def __call__(self, *, agent, model, system, user, output, effort="medium", max_tokens=16000):
        self.calls.append((agent, user))
        if output is ls.ScenePlan:
            answer = CHAPTER.plan
        elif output is ls.StoryBible:
            bible = ls.StoryBible.model_validate_json(user.split("<bible>\n")[1].split("\n</bible>")[0])
            number = json.loads(user.split("<chapitre>\n")[1].split("\n</chapitre>")[0])["chapter_number"]
            bible.chapters.append(ls.ChapterSummary(number=number, title="Le noir sous la tour",
                                                    summary="Léo descend et trouve une plume bleue."))
            bible.open_threads.append(ls.OpenThread(id="steps", description="À qui sont les petits pas ?",
                                                    opened_in=number))
            answer = bible
        else:
            draft = block_a_text.to_draft(CHAPTER)
            if agent == "level_adapter":
                draft = self.adapt(draft, sum(a == "level_adapter" for a, _ in self.calls))
            answer = draft
        entry = ls.CostEntry(agent=agent, model=model, input_tokens=1000, output_tokens=500, duration_s=0.1)
        return answer, entry


class Studio:
    """Stands for the fal client: draws files, describes entities, plans and judges shots."""

    def __init__(self, scene_score=lambda name, prompt: 0.95):
        self.images, self.checks, self.questions, self.scene_score = [], [], [], scene_score

    def image(self, prompt, out, costs, refs=(), aspect_ratio="4:3", scene=False):
        assert all(path.exists() for _, path in refs)
        path = out.with_suffix(".png")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"\x89PNG fake")
        costs.add_images("illustrator", config.FAL_SCENE_MODEL if scene else config.FAL_IMAGE_MODEL, 1, 0.1)
        self.images.append(SimpleNamespace(name=path.stem, path=path, prompt=prompt, scene=scene,
                                           refs=[c for c, _ in refs], files=[p for _, p in refs]))
        return path

    def ask(self, prompt, schema, costs, refs=()):
        self.questions.append((schema.__name__, prompt))
        if schema is EntityList:
            names = prompt.split("Design exactly these entities: ")[1].split(".\n")[0].split(", ")
            kind = lambda n: ("place" if n.lower().startswith(("le château", "la trappe", "la salle", "la tour"))
                              else "object" if n.lower().startswith(("la couronne", "l'épée", "la corde"))
                              else "character")
            return EntityList(entities=[vb.EntitySpec(name=n, kind=kind(n), description=f"look of {n}",
                                                      marker="m") for n in names])
        if schema is BestCandidate:
            return BestCandidate(best_index=1)
        if schema is ShotPlan:
            count = int(re.search(r"Return exactly (\d+) shots", prompt).group(1))
            return ShotPlan(
                shots=[vb.Shot(action=f"shot {i + 1}", place=PLACES[i % 3], characters=["Léo"],
                               must_show=["a red cushion"], must_not_show=["the golden crown"])
                       for i in range(count)],
                new_entities=[vb.EntitySpec(name=n, kind="place", description="dark stone") for n in PLACES[1:]],
            )
        image = refs[-1][1]
        self.checks.append(SimpleNamespace(name=image.stem, prompt=prompt))
        expected = prompt.split("Expected characters: ")[1].split(". For each")[0].split(", ")
        score = self.scene_score(image.stem, prompt)
        return Verdict(characters=[CharacterCheck(name=n, score=0.95) for n in expected], style_score=0.95,
                       scene_score=score, staging_score=0.95, setting_score=0.95, contradictions="" if score > 0.8 else "the cushion is missing")

    def drawn(self):
        return [i for i in self.images if i.scene]


class OpenAIFake:
    """Passes on the last call of `verdicts`: each item is (target agent, remark) or None."""

    verdicts: list = []
    contents: list = []

    def __init__(self):
        self.responses = SimpleNamespace(parse=self.parse)

    def parse(self, model, input, text_format):
        OpenAIFake.contents.append(input[0]["content"])
        complaint = OpenAIFake.verdicts.pop(0) if OpenAIFake.verdicts else None
        scores = [dict(criterion=c, score=5, remark="ok", target_agent=None) for c in reviewer.CRITERIA]
        if complaint:
            agent, remark = complaint
            for s in scores:
                if s["criterion"] in ("visuel", "niveau_de_lecture"):
                    wanted = "visuel" if agent == "illustrator" else "niveau_de_lecture"
                    if s["criterion"] == wanted:
                        s.update(score=2, remark=remark, target_agent=agent)
        return SimpleNamespace(usage=SimpleNamespace(input_tokens=100, output_tokens=50),
                               output_parsed=text_format(scores=scores, summary="s"))


@pytest.fixture
def world(tmp_path, monkeypatch):
    shutil.copytree(REPO / "data/stories/leo", tmp_path / "leo",
                    ignore=shutil.ignore_patterns("visual", "illustrations", "chapter.json", "*.json.tmp"))
    for extra in (tmp_path / "leo" / "chapters").glob("*.json"):
        extra.unlink()
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    claude, studio = Claude(), Studio()
    monkeypatch.setattr(llm, "ask", claude)
    monkeypatch.setattr(illustrator, "default_client", lambda: studio)
    monkeypatch.setattr(reviewer, "OpenAI", OpenAIFake)
    OpenAIFake.verdicts, OpenAIFake.contents = [], []
    return SimpleNamespace(claude=claude, studio=studio, path=tmp_path / "leo")


def request(chapter=4, option=1):
    return ChapterRequest(story_id="leo", chapter_number=chapter, choice=ChildChoice(option_index=option))


def test_block_a_text_drives_the_images_and_the_letter(world):
    result = pipeline.generate(request())
    it = result.iterations[0]

    # The text is block A's, with the child's choice given to it in words.
    assert "Descendre par la trappe" in world.claude.calls[0][1]
    assert [s.text for s in it.text.segments][:2] == [b.text for b in CHAPTER.blocks[:2]]
    assert it.text.segments[-1].text == CHAPTER.cliffhanger
    written = [b for b in CHAPTER.blocks if b.type == "illustration"]
    assert [i.moment for i in it.illustrations] == [b.scene for b in written]

    # Each image is planned, drawn and checked from the text read just before it.
    for image, block in zip(it.illustrations, written):
        assert set(image.characters) == set(block.characters)
        before = it.text.segments[image.after_segment - 1].text
        assert before in image.passage
        assert any(before in check.prompt for check in world.studio.checks)
        assert "Must not appear anywhere: the golden crown" in image.prompt
    storyboard = next(p for name, p in world.studio.questions if name == "ShotPlan")
    assert "[IMAGE 3]" in storyboard and "Il fait noir !" in storyboard

    # The reviewer sees each image with its passage; the letter puts it right after that passage.
    seen = [c["text"] for c in OpenAIFake.contents[0] if c["type"] == "input_text"]
    assert sum("Passage qu'elle accompagne" in t for t in seen) == 3
    view = build_view(block_a.load_story("leo"), result)
    kinds = [b.kind for b in view.blocks]
    assert kinds.count("image") == 3
    for image in it.illustrations:
        position = next(n for n, b in enumerate(view.blocks) if b.kind == "image" and b.alt == image.moment)
        words = sum(1 for b in view.blocks[:position] if b.kind != "image")
        assert words == image.after_segment

    agents_paid = {c.agent for c in it.costs}
    assert agents_paid == {"scenarist", "writer", "level_adapter", "illustrator", "reviewer"}
    assert result.total_cost_usd > 0 and it.text.readability["child_share"] > 0


def test_a_level_remark_keeps_the_images_that_still_match(world):
    OpenAIFake.verdicts = [("level_adapter", "phrases trop longues")]

    def shorten(draft, call):
        if call == 2:  # rewrite one line that sits before the second image
            next(b for b in draft.blocks if b.text == "Regarde, une lumière !").text = "Une lumière !"
        return draft

    world.claude.adapt = shorten
    result = pipeline.generate(request())
    first, second = result.iterations

    assert [a for a, _ in world.claude.calls].count("writer") == 1  # not rewritten from scratch
    assert [i.path for i in second.illustrations] == [i.path for i in first.illustrations]
    assert "Une lumière !" in second.illustrations[1].passage
    assert len(world.studio.drawn()) == 3 and len(world.studio.checks) == 4  # one image checked again


def test_an_image_that_no_longer_matches_the_text_is_redrawn_alone(world):
    OpenAIFake.verdicts = [("level_adapter", "simplifie")]

    def change(draft, call):
        if call == 2:
            next(b for b in draft.blocks if b.text == "Regarde, une lumière !").text = "Regarde, une porte !"
        return draft

    world.claude.adapt = change
    # The image already drawn does not show a door: it fails the check against the new text.
    checked_old = []

    def score(name, prompt):
        if "une porte" in prompt and name == "image2_try1" and not checked_old:
            checked_old.append(name)
            return 0.3
        return 0.95

    world.studio.scene_score = score
    result = pipeline.generate(request())
    first, second = result.iterations

    assert [a.path == b.path for a, b in zip(first.illustrations, second.illustrations)] == [True, False, True]
    assert len(world.studio.drawn()) == 4
    assert "the cushion is missing" in second.illustrations[1].prompt  # the correction is passed on


def test_next_chapter_remembers_the_previous_one(world):
    pipeline.generate(request())
    place_view = next(d.path for d in vb.load("leo").gallery if d.place == "La trappe")
    world.claude.calls.clear()
    world.studio.images.clear()

    result = pipeline.generate(request(chapter=5, option=2))

    story = storage.load_story("leo")
    assert story.current_chapter == 4 and story.last_options[1] == "Voir la lumière bleue de près"
    assert any("plume bleue" in s for s in story.bible.chapter_summaries)
    bible = ls.StoryBible.model_validate_json((world.path / "bible.json").read_text(encoding="utf-8"))
    assert [c.number for c in bible.chapters] == [1, 2, 3, 4]
    # The writer of chapter 5 gets the new memory and the choice taken at the end of chapter 4.
    scenarist = next(user for agent, user in world.claude.calls if agent == "scenarist")
    assert "Voir la lumière bleue de près" in scenarist and "petits pas" in scenarist
    assert result.iterations[0].costs[0].agent == "bible"
    # Same characters, same sheets; the same place starts from its view in chapter 4.
    assert not [i for i in world.studio.images if not i.scene]  # nothing redesigned
    first = next(i for i in world.studio.drawn() if i.name == "image1_try1")
    assert first.files[-1] == vb.absolute(place_view)

    pipeline.generate(request(chapter=5, option=2))  # regenerating does not record it twice
    bible = ls.StoryBible.model_validate_json((world.path / "bible.json").read_text(encoding="utf-8"))
    assert [c.number for c in bible.chapters] == [1, 2, 3, 4]


def test_stand_in_chapters_are_never_remembered(world):
    pipeline.generate(request(), stub_mode="offline")
    block_a.commit_previous("leo", 5, CostTracker())
    assert storage.load_story("leo").current_chapter == 3


def test_a_chapter_file_of_block_a_gets_its_images(world):
    out = world.path / "chapters" / "04" / "chapter.json"
    illustrate_chapter("leo", world.path / "chapters" / "04" / "text_draft.json", out, CostTracker(),
                       world.studio)

    chapter = ls.Chapter.model_validate_json(out.read_text(encoding="utf-8"))
    paths = [b.image_path for b in chapter.blocks if b.type == "illustration"]
    assert len(paths) == 3 and all(vb.absolute(p).exists() for p in paths)
    assert chapter.costs[-1].agent == "illustrator" and chapter.costs[-1].cost_eur > 0
    hero = ls.HeroSheet.model_validate_json((world.path / "hero.json").read_text(encoding="utf-8"))
    assert hero.reference_images == [vb.load("leo").find("Léo").sheet]
    # And the letter to print shows each image after the passage it illustrates.
    printed = (world.path / "letters" / "4.html").read_text(encoding="utf-8")
    assert printed.count("data:image/png;base64") == 3


def test_without_keys_the_loop_uses_stand_ins_and_says_so(world, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    events = []
    pipeline.generate(request(), stub_mode="fallback", on_event=lambda step, data: events.append((step, data)))
    assert ("stub", {"agent": "writer"}) in events
    with pytest.raises(AgentUnavailable, match="ANTHROPIC_API_KEY"):
        pipeline.generate(request(), stub_mode="real")


def test_one_name_one_design():
    bible = vb.VisualBible(style_block="s", universe_block="u")
    bible.register(vb.EntitySpec(name="Reine Dupuis", kind="character", description="d",
                                 aliases=["Mme Dupuis"]))
    assert bible.find("La Reine Dupuis").name == "Reine Dupuis"
    assert bible.find("la reine dupuis ").name == "Reine Dupuis"
    assert bible.find("La tour") is None


def test_conversion_keeps_block_a_text_and_image_places():
    draft = block_a_text.to_draft(CHAPTER)
    text = block_a.draft_to_text(draft, ["a", "b"])
    again = block_a.draft_to_text(block_a.text_to_draft(text), ["a", "b"])
    assert again == text
    assert [(b.kind, b.text) for b in block_a.text_to_draft(text).blocks] == [(b.kind, b.text) for b in draft.blocks]


def test_block_a_gets_the_loop_illustration_count():
    hero = block_a_text.load_hero(REPO / "data/stories/leo")
    asked = block_a_agents.describe_target(hero, None, illustrations=4, child_share=0.3)
    assert "exactement 4" in asked and "30 à 40 %" in asked
    assert "exactement 3" in block_a_agents.describe_target(hero, None)  # block A alone is unchanged


def test_the_memory_never_forgets(world, monkeypatch):
    pipeline.generate(request())
    monkeypatch.setattr(block_a_text, "update_bible", lambda directory, chapter: (
        ls.StoryBible(story_id="leo"), ls.CostEntry(agent="bible", model="claude-sonnet-5-5")))
    before = ls.StoryBible.model_validate_json((world.path / "bible.json").read_text(encoding="utf-8"))

    block_a.commit_previous("leo", 5, CostTracker())  # the model answered with an empty bible

    after = ls.StoryBible.model_validate_json((world.path / "bible.json").read_text(encoding="utf-8"))
    assert [c.name for c in after.characters] == [c.name for c in before.characters]
    assert [c.number for c in after.chapters] == [1, 2, 3, 4]
    assert after.open_threads == before.open_threads and after.places == before.places


def test_the_judge_compares_places_and_objects_too(world):
    pipeline.generate(request())
    check = world.studio.checks[0]
    assert "setting_score" in check.prompt
    verdict = Verdict(characters=[CharacterCheck(name="Léo", score=1)], style_score=1, scene_score=1,
                      staging_score=1, setting_score=0.4)
    assert verdict.overall(["Léo"]) == 0.4


@pytest.mark.parametrize("remark, expected", [
    ("Image 2 : lunettes absentes", {1}), ("images 1 et 3 sans Tom", {0, 2}),
    ("illustrations 2, 3", {1, 2}),
])
def test_images_named_by_the_reviewer(remark, expected):
    images = [Illustration(path="p", moment="m", prompt="", resemblance_score=0.9) for _ in range(3)]
    remarks = [CriterionScore(criterion="visuel", score=2, remark=remark, target_agent="illustrator")]
    assert illustrator._to_redraw(images, remarks) == expected


def test_a_story_without_block_a_files_gets_them(world):
    """A story created by the form only has story.json."""
    (world.path / "hero.json").unlink()
    (world.path / "bible.json").unlink()
    pipeline.generate(request())
    pipeline.generate(request(chapter=5, option=1))
    bible = ls.StoryBible.model_validate_json((world.path / "bible.json").read_text(encoding="utf-8"))
    assert bible.chapters[-1].number == 4 and {c.name for c in bible.characters} >= {"Tom", "Moustache"}
    assert storage.load_story("leo").current_chapter == 4


def test_without_an_openai_key_the_reviewer_is_unavailable(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(AgentUnavailable):
        reviewer.review(None, None, None, [], CostTracker())


def test_the_printed_letter_is_not_hidden_by_block_a():
    """Both are called `letter`: in a fresh interpreter, the package must give ours."""
    code = "from storyletter import letter; print(letter.view_of.__module__)"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "storyletter.letter"


def test_scenes_are_asked_and_judged_as_characters_inside_a_setting(world):
    """A reference sheet is a model for the drawer, never what the child receives."""
    pipeline.generate(request())
    assert all("never reproduce their layout" in image.prompt for image in world.studio.drawn())
    assert all("plain empty background" in check.prompt for check in world.studio.checks)
