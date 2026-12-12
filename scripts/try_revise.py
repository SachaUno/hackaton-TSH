"""Try revise_chapter with a fake review (no reviewer needed).

    python scripts/try_revise.py [output.json]

Reads data/stories/leo/chapters/04/text_draft.json, sends a review that targets
the writer and the level adapter, and prints the new iteration.
"""
import sys, json
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pathlib import Path
from letter.schemas import Chapter, Review, CriterionScore
from letter.text import revise_chapter, render

story = Path("data/stories/leo")
ch = Chapter.model_validate_json((story / "chapters/04/text_draft.json").read_text())
review = Review(
    reviewer_model="fake-test",
    scores=[
        CriterionScore(criterion="desire_to_read", score=3, weight=2,
                       remark="Le suspense final est faible : on sait déjà qu'il y a des petits pas. Il faut une révélation surprenante à la fin.",
                       target_agents=["writer"]),
        CriterionScore(criterion="choice_respected", score=5, weight=1, remark="OK", target_agents=[]),
        CriterionScore(criterion="story_coherence", score=4, weight=2, remark="Répétition « tête » au début.", target_agents=["writer"]),
        CriterionScore(criterion="reading_level", score=3, weight=1,
                       remark="Deux répliques de Léo se suivent sans réponse ; « Oh là là » est difficile à déchiffrer.",
                       target_agents=["level_adapter"]),
        CriterionScore(criterion="age_appropriate", score=5, weight=1, remark="OK", target_agents=[]),
        CriterionScore(criterion="hero_and_style", score=5, weight=1, remark="OK", target_agents=[]),
    ],
    weighted_average=3.88, passed=False,
)
new = revise_chapter(story, ch, review)
print(render(new))
print("\n---")
print("iteration:", new.iteration, "| plan identique:", new.plan == ch.plan)
print("agents relancés:", [c.agent for c in new.costs])
print(json.dumps(new.metrics.model_dump(), ensure_ascii=False))
print(f"coût: {sum(c.cost_eur for c in new.costs):.4f} €")
out = Path(sys.argv[1]) if len(sys.argv) > 1 else story / "chapters/04/revised_draft.json"
out.write_text(new.model_dump_json(indent=2) + "\n")
print("→", out)
