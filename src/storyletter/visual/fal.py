"""fal.ai, with the same two methods as GeminiClient: image() and ask().

Mixed setup: standard Nano Banana draws the reference sheets, Seedream 4.5 draws the scenes from them.

default_client() picks fal when FAL_KEY is set, else Gemini.
"""

import json
import os
import time
import urllib.request
from pathlib import Path
from threading import Lock

from .. import config
from ..costs import CostTracker
from ..errors import AgentUnavailable
from .gemini import ATTEMPTS, MAX_REF_BYTES, GeminiClient, Ref, Schema, _mime, light


def default_client():
    if os.getenv("FAL_KEY"):
        return FalClient()
    if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
        return GeminiClient()
    raise AgentUnavailable("Ni FAL_KEY ni GEMINI_API_KEY dans .env : pas d'illustrations (bloc B).")


def _numbered(prompt: str, refs: list[Ref], label: str = "Image") -> str:
    """fal takes a bare list of images, so the captions bind them by number in the prompt."""
    captions = [f"{label} {n}: {caption}" for n, (caption, _) in enumerate(refs, start=1)]
    return "\n".join([*captions, prompt])


class FalClient:
    def __init__(self) -> None:
        import fal_client  # imported here so tests run without it being configured

        self._client = fal_client.SyncClient()  # reads FAL_KEY
        self._urls: dict[tuple[Path, int, bool], str] = {}
        self._lock = Lock()

    def _upload(self, path: Path, lighten: bool = False) -> str:
        """Each sheet is uploaded once per run, again only if the file changed.
        `lighten` sends a smaller copy of a heavy image (for the judge)."""
        stat = path.stat()
        lighten = lighten and stat.st_size > MAX_REF_BYTES
        key = (path, stat.st_mtime_ns, lighten)
        only = {"repository": "fal_v3", "fallback_repository": []}
        with self._lock:
            if key not in self._urls:
                try:  # one repository: the SDK's fallback hides the real reason of a refusal
                    self._urls[key] = self._retry(
                        lambda: self._client.upload(*light(path), **only) if lighten
                        else self._client.upload_file(path, **only))
                except Exception as error:
                    raise AgentUnavailable("Envoi refusé par fal.ai. Vérifiez le solde du compte : "
                                       "https://fal.ai/dashboard/billing") from error
            return self._urls[key]

    def _retry(self, call):
        for attempt in range(ATTEMPTS):
            try:
                return call()
            except Exception as error:
                if "exhausted balance" in str(error).lower():  # no point in trying again
                    raise AgentUnavailable("Solde fal.ai épuisé : https://fal.ai/dashboard/billing") from error
                if attempt == ATTEMPTS - 1:
                    raise
                time.sleep(2**attempt)

    def image(self, prompt: str, out: Path, costs: CostTracker, refs: list[Ref] = [],
              aspect_ratio: str = "4:3", scene: bool = False) -> Path:
        if scene:  # Seedream binds references by "Figure N" and takes a size in pixels
            model = endpoint = config.FAL_SCENE_MODEL
            arguments = {"prompt": _numbered(prompt, refs, "Figure"), "num_images": 1,
                         "image_size": config.FAL_SCENE_SIZES[aspect_ratio]}
        else:
            model = config.FAL_IMAGE_MODEL
            endpoint = model + "/edit" if refs else model
            arguments = {"prompt": _numbered(prompt, refs), "aspect_ratio": aspect_ratio,
                         "output_format": "png", "num_images": 1}
            if config.IMAGE_SIZE:  # Pro models only
                arguments["resolution"] = config.IMAGE_SIZE
        if refs:
            arguments["image_urls"] = [self._upload(path) for _, path in refs]

        def call() -> bytes:
            start = time.perf_counter()
            url = self._client.subscribe(endpoint, arguments=arguments)["images"][0]["url"]
            costs.add_images("illustrator", model, 1, time.perf_counter() - start)
            with urllib.request.urlopen(url, timeout=120) as response:
                return response.read()

        data = self._retry(call)
        out = out.with_suffix(".png" if _mime(data) == "image/png" else ".jpg")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        return out

    def ask(self, prompt: str, schema: type[Schema], costs: CostTracker, refs: list[Ref] = []) -> Schema:
        """The router has no schema option: ask for JSON and validate it here."""
        arguments = {
            "model": config.FAL_VISION_MODEL,
            "temperature": 0.2,
            "reasoning": True,  # mandatory for this model on fal
            "prompt": _numbered(prompt, refs),
            "system_prompt": "Answer with one JSON object only, no markdown, matching this JSON schema: "
            + json.dumps(schema.model_json_schema()),
        }
        if refs:
            arguments["image_urls"] = [self._upload(path, lighten=True) for _, path in refs]
        endpoint = "openrouter/router/vision" if refs else "openrouter/router"

        def call() -> Schema:
            start = time.perf_counter()
            result = self._client.subscribe(endpoint, arguments=arguments)
            usage = result.get("usage") or {}
            entry = costs.add_text("illustrator", config.FAL_VISION_MODEL, usage.get("prompt_tokens", 0),
                                   usage.get("completion_tokens", 0), time.perf_counter() - start)
            entry.cost_usd = usage.get("cost", entry.cost_usd)
            text = result["output"]
            return schema.model_validate_json(text[text.find("{"): text.rfind("}") + 1])

        return self._retry(call)
