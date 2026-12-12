"""Write schemas/chapter.json from storyletter.models (the shared contract)."""

import json
from pathlib import Path

from storyletter.models import ChapterRequest, GenerationResult, Story

out = Path(__file__).resolve().parents[1] / "schemas" / "chapter.json"
out.write_text(json.dumps({
    "Story": Story.model_json_schema(),
    "ChapterRequest": ChapterRequest.model_json_schema(),
    "GenerationResult": GenerationResult.model_json_schema(),
}, indent=2, ensure_ascii=False))
print(f"Wrote {out}")
