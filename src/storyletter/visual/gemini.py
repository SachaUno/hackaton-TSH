"""The only module that talks to Gemini. Every call records its cost.

Tests replace it with a fake that has the same two methods: image() and ask().
"""

import io
import time
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from .. import config
from ..costs import CostTracker

Schema = TypeVar("Schema", bound=BaseModel)
# A reference image and the caption that tells the model what to take from it.
Ref = tuple[str, Path]

ATTEMPTS = 3  # API errors and empty answers only; quality retries live in the illustrator.


def _mime(data: bytes) -> str:
    return "image/png" if data.startswith(b"\x89PNG") else "image/jpeg"


MAX_REF_BYTES = 1_500_000


def light(path: Path) -> tuple[bytes, str]:
    """A reference small enough to be sent together with several others: a 2K sheet weighs
    4-6 MB, and a request over the provider's limit would silently skip the visual check."""
    data = path.read_bytes()
    if len(data) <= MAX_REF_BYTES:
        return data, _mime(data)
    from PIL import Image

    with Image.open(io.BytesIO(data)) as image:
        image.thumbnail((1536, 1536))
        out = io.BytesIO()
        image.convert("RGB").save(out, "JPEG", quality=90)
    return out.getvalue(), "image/jpeg"


class GeminiClient:
    def __init__(self) -> None:
        from google import genai  # imported here so tests run without a key

        self._client = genai.Client()  # reads GEMINI_API_KEY

    def _contents(self, prompt: str, refs: list[Ref]) -> list:
        from google.genai import types

        parts: list = []
        for number, (caption, path) in enumerate(refs, start=1):
            data, mime = light(path)
            parts += [f"Image {number}: {caption}", types.Part.from_bytes(data=data, mime_type=mime)]
        return [*parts, prompt]

    def _retry(self, call):
        for attempt in range(ATTEMPTS):
            try:
                return call()
            except Exception:
                if attempt == ATTEMPTS - 1:
                    raise
                time.sleep(2**attempt)

    def image(self, prompt: str, out: Path, costs: CostTracker, refs: list[Ref] = [],
              aspect_ratio: str = "4:3", scene: bool = False) -> Path:
        """Generate one image and write it to `out` (suffix set from the returned format).
        `scene` marks a chapter illustration; Gemini uses the same model for both."""
        from google.genai import types

        def call() -> bytes:
            start = time.perf_counter()
            response = self._client.models.generate_content(
                model=config.IMAGE_MODEL,
                contents=self._contents(prompt, refs),
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                    image_config=types.ImageConfig(aspect_ratio=aspect_ratio, image_size=config.IMAGE_SIZE),
                ),
            )
            content = response.candidates[0].content if response.candidates else None
            images = [p.inline_data.data for p in (content and content.parts) or []
                      if p.inline_data and not p.thought]
            if not images:
                raise RuntimeError("Gemini returned no image (blocked or empty answer).")
            costs.add_images("illustrator", config.IMAGE_MODEL, 1, time.perf_counter() - start)
            return images[-1]

        data = self._retry(call)
        out = out.with_suffix(".png" if _mime(data) == "image/png" else ".jpg")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        return out

    def ask(self, prompt: str, schema: type[Schema], costs: CostTracker, refs: list[Ref] = []) -> Schema:
        """Text or vision question with a structured answer."""
        from google.genai import types

        def call() -> Schema:
            start = time.perf_counter()
            response = self._client.models.generate_content(
                model=config.VISION_MODEL,
                contents=self._contents(prompt, refs),
                config=types.GenerateContentConfig(
                    response_mime_type="application/json", response_json_schema=schema.model_json_schema()
                ),
            )
            usage = response.usage_metadata
            costs.add_text(
                "illustrator", config.VISION_MODEL, usage.prompt_token_count or 0,
                (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0),
                time.perf_counter() - start,
            )
            return schema.model_validate_json(response.text)

        return self._retry(call)
