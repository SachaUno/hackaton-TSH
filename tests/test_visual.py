"""Block B without any API call: a fake Gemini that records what it is asked."""

import shutil
from pathlib import Path
from threading import Lock

import pytest
from PIL import Image

from storyletter import storage
from storyletter.agents import illustrator
from storyletter.costs import CostTracker
from storyletter.models import ChapterPlan, CriterionScore
from storyletter.visual import bible as vb
from storyletter.visual import fal
from storyletter.visual.casting import BestCandidate, EntityList
from storyletter.visual.gemini import light
from storyletter.visual.scene import CharacterCheck, Verdict, prompt_for
from storyletter.visual.shots import ShotPlan

PNG = b"\x89PNG fake"
MOMENTS = ["Léo ouvre la trappe", "Léo et Tom descendent", "Léo salue la reine"]
SHOTS = [
    vb.Shot(action="Leo opens the trapdoor", characters=["Léo", "Moustache"], place="La trappe"),
    vb.Shot(action="Leo and Tom climb down", characters=["Tom"], place="La trappe"),
    vb.Shot(action="Leo bows", characters=["Léo", "Mme Dupuis"], place="Le château", objects=["inconnu"]),
]


class Fake:
    def __init__(self, scores=None):
        self.images, self.scores = [], scores or {}

    def image(self, prompt, out, costs, refs=(), aspect_ratio="4:3", scene=False):
        assert scene == out.name.startswith("image")  # scenes only: sheets keep the better model
        assert all(path.exists() for _, path in refs)
        path = out.with_suffix(".png")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(PNG)
        self.images.append((path.stem, prompt, [caption for caption, _ in refs], [p for _, p in refs]))
        return path

    def ask(self, prompt, schema, costs, refs=()):
        if schema is EntityList:
            entity = lambda n, k, a=(): vb.EntitySpec(name=n, kind=k, description=f"look of {n}",
                                                      marker="m", aliases=list(a))
            return EntityList(entities=[
                entity("Léo", "character"), entity("Tom", "character"), entity("Moustache", "character"),
                entity("Reine Dupuis", "character", ["Mme Dupuis"]), entity("Le château", "place"),
                entity("La trappe", "place"), entity("La couronne", "object"),
            ])
        if schema is BestCandidate:
            return BestCandidate(best_index=2)
        if schema is ShotPlan:
            return ShotPlan(shots=SHOTS)
        name = Path(refs[-1][1]).stem  # image being checked
        score = self.scores.get(name, 0.95)
        expected = prompt.split("Expected characters: ")[1].split(". For each")[0].split(", ")
        return Verdict(characters=[CharacterCheck(name=n, score=score) for n in expected],
                       style_score=0.95, scene_score=0.95, staging_score=0.95, setting_score=0.95, fix="wrong glasses")


@pytest.fixture
def story(tmp_path, monkeypatch):
    shutil.copytree(storage.DATA_DIR / "leo", tmp_path / "leo", ignore=shutil.ignore_patterns("visual"))
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    return storage.load_story("leo")


def plan():
    return ChapterPlan(hook="h", beats=MOMENTS, cliffhanger="c", next_options=["a", "b"],
                       illustration_moments=MOMENTS)


def draw(story, fake, out, **kwargs):
    return illustrator.illustrate(story, plan(), out, CostTracker(), client=fake, **kwargs)


def test_sheets_are_bound_to_each_image_and_reused(story, tmp_path):
    fake = Fake()
    images = draw(story, fake, tmp_path / "ch4" / "it1")
    assert [i.resemblance_score for i in images] == [0.95] * 3
    bible = vb.load("leo")
    assert bible.find("Mme Dupuis").name == "Reine Dupuis"
    # hero added to the shot that omitted him, alias resolved, unknown object dropped
    assert [s.characters for s in next(iter(bible.shots.values()))][1:] == [["Léo", "Tom"], ["Léo", "Reine Dupuis"]]
    assert bible.find("La couronne").sheet is None  # never shown, never paid for
    assert story.hero.reference_image == bible.find("Léo").sheet
    assert bible.find("Léo").anchor.endswith("_candidate2.png")
    scenes = {name: (caps, paths) for name, _, caps, paths in fake.images if name.startswith("image")}
    assert "reference sheet of Léo" in scenes["image1_try1"][0][0]
    # second image of the same place follows the first one
    assert scenes["image2_try1"][1][-1].name == "image1_try1.png"

    again = Fake()
    draw(story, again, tmp_path / "ch4" / "it2")
    assert all(name.startswith("image") for name, *_ in again.images)  # nothing recast


def test_drifting_image_is_retried_alone_and_best_is_kept(story, tmp_path):
    fake = Fake(scores={"image3_try1": 0.3, "image3_try2": 0.6, "image3_try3": 0.4})
    images = draw(story, fake, tmp_path / "it1")
    names = [n for n, *_ in fake.images if n.startswith("image")]
    assert sorted(names) == ["image1_try1", "image2_try1", "image3_try1", "image3_try2", "image3_try3"]
    assert images[2].path.endswith("image3_try2.png") and images[2].resemblance_score == 0.6
    assert "wrong glasses" in images[2].prompt


def test_reviewer_remarks_redraw_only_the_named_image(story, tmp_path):
    first = draw(story, Fake(), tmp_path / "it1")
    fake = Fake()
    remark = CriterionScore(criterion="visuel", score=2, remark="Image 2 : lunettes absentes",
                            target_agent="illustrator")
    second = draw(story, fake, tmp_path / "it2", previous=first, remarks=[remark])
    assert [n for n, *_ in fake.images] == ["image2_try1"]
    assert (second[0], second[2]) == (first[0], first[2]) and second[1].path != first[1].path
    assert "lunettes absentes" in second[1].prompt


def test_next_chapter_reuses_the_place_and_its_last_view(story, tmp_path):
    draw(story, Fake(), tmp_path / "ch4")
    story.current_chapter += 1
    fake = Fake()
    draw(story, fake, tmp_path / "ch5")
    assert fake.images[0][3][-1].parent.name == "ch4"


def test_fal_draws_sheets_with_nano_banana_and_scenes_with_seedream(tmp_path, monkeypatch):
    calls = []

    class Sdk:
        def subscribe(self, endpoint, arguments):
            calls.append((endpoint, arguments))
            return {"images": [{"url": "data:image/png;base64,iVBORw0KGgo="}]}

        def upload_file(self, path, **kwargs):
            return f"https://files/{path.name}"

    client = fal.FalClient.__new__(fal.FalClient)
    client._client, client._urls, client._lock = Sdk(), {}, Lock()
    sheet = tmp_path / "leo.png"
    sheet.write_bytes(PNG)
    costs = CostTracker()
    client.image("p", tmp_path / "sheet", costs, [("Leo", sheet)], "16:9")
    client.image("p", tmp_path / "image1", costs, [("Leo", sheet)], scene=True)

    (banana, banana_args), (seedream, seedream_args) = calls
    assert banana == "fal-ai/nano-banana/edit" and banana_args["prompt"].startswith("Image 1: Leo")
    assert "resolution" not in banana_args  # the standard model has a single size
    assert seedream == "fal-ai/bytedance/seedream/v4.5/edit" and seedream_args["prompt"].startswith("Figure 1: Leo")
    assert seedream_args["image_size"]["width"] * seedream_args["image_size"]["height"] >= 2560 * 1440
    assert round(costs.total_usd, 2) == 0.08


def test_heavy_references_are_lightened_for_the_judge_only(tmp_path):
    heavy = tmp_path / "sheet.png"
    Image.effect_noise((2400, 1350), 90).convert("RGB").save(heavy)
    assert heavy.stat().st_size > 1_500_000
    data, mime = light(heavy)
    assert mime == "image/jpeg" and len(data) < 1_500_000

    sent = []

    class Sdk:
        def upload(self, data, content_type, **kwargs):
            sent.append(("light", len(data)))
            return "https://files/light"

        def upload_file(self, path, **kwargs):
            sent.append(("full", path.stat().st_size))
            return "https://files/full"

    client = fal.FalClient.__new__(fal.FalClient)
    client._client, client._urls, client._lock = Sdk(), {}, Lock()
    assert client._upload(heavy, lighten=True) == "https://files/light"
    assert client._upload(heavy) == "https://files/full"  # generation keeps the full sheet
    assert [kind for kind, _ in sent] == ["light", "full"]


def test_judge_names_match_without_accents():
    verdict = Verdict(characters=[CharacterCheck(name="leo", score=0.9)], style_score=1, scene_score=1,
                      staging_score=1, setting_score=1)
    assert verdict.overall(["Léo"]) == 0.9


def test_bad_staging_fails_an_image_with_perfect_faces():
    verdict = Verdict(characters=[CharacterCheck(name="Léo", score=1)], style_score=1, scene_score=1,
                      staging_score=0.3, setting_score=1)
    assert verdict.overall(["Léo"]) == 0.3


def test_scene_prompt_carries_the_blocking():
    shot = vb.Shot(action="Leo ties the rope", staging="Leo kneels on the floor, left", characters=["Léo"])
    bible = vb.VisualBible(style_block="s", universe_block="u", style_plate="p.png")
    prompt = prompt_for(bible, shot)
    assert "Leo kneels on the floor, left" in prompt and "contact shadow" in prompt
