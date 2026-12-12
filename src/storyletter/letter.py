"""Printable A4 letter (block D, Antoine): HTML from templates/letter.html.j2, with a QR code.

Run:
    uv run python -m storyletter.letter leo 4 --pdf
    uv run python -m storyletter.letter leo 4 --result examples/leo_chapter_4/result.json --pdf

The QR code opens the Streamlit feedback form: <base>/retour?story_id=<id>&chapter=<n>.
Base URL: --base-url, else the RETOUR_BASE_URL env variable (shared with app/qr.py), else http://localhost:8501.
The HTML is self-contained (fonts, images and QR code embedded), so it can be opened,
printed or sent anywhere. The PDF uses WeasyPrint if installed (optional dependency).
"""

from __future__ import annotations

import argparse
import base64
import io
import mimetypes
import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode

import qrcode
import qrcode.image.svg
from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import storage
from .models import ChapterText, GenerationResult, Illustration, Story

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = ROOT / "templates"
FONTS = ROOT / "assets" / "fonts"
DEFAULT_BASE_URL = "http://localhost:8501"


# --- What the template reads ----------------------------------------------------


@dataclass
class Block:
    kind: str  # "parent" | "child" | "image"
    text: str = ""
    speaker: str | None = None
    src: str = ""  # data: URI or http(s) URL
    alt: str = ""
    css: str = ""  # image placement: "" (float right) | "left" | "wide"


@dataclass
class Choice:
    number: int
    label: str


@dataclass
class LetterView:
    hero_name: str
    chapter: int
    title: str
    hook: str
    previously: str
    blocks: list[Block]
    choices: list[Choice]
    closing: str = "À très vite pour la suite de l'aventure !"
    signature: str = "Ton ami le conteur"


# --- Helpers ------------------------------------------------------------------------


def feedback_url(story_id: str, chapter: int, base_url: str | None = None) -> str:
    """Streamlit feedback form: <base>/retour?story_id=<id>&chapter=<n>.
    Same rule and same RETOUR_BASE_URL variable as app/qr.py, so both always agree."""
    base = (base_url or os.environ.get("RETOUR_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
    return f"{base}/retour?{urlencode({'story_id': story_id, 'chapter': chapter})}"


def qr_svg(data: str) -> str:
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    buf = io.BytesIO()
    qr.make_image(image_factory=qrcode.image.svg.SvgPathImage).save(buf)
    svg = buf.getvalue().decode()
    return svg[svg.index("<svg"):]  # drop the XML header to inline it


def _data_uri(path: Path, default_mime: str = "application/octet-stream") -> str:
    mime = mimetypes.guess_type(path.name)[0] or default_mime
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def _image_src(path_str: str, search_dirs: list[Path]) -> str:
    """Illustration path -> embeddable src. Relative paths are tried against each search dir."""
    if path_str.startswith(("http://", "https://", "data:")):
        return path_str
    p = Path(path_str)
    candidates = [p] if p.is_absolute() else [d / p for d in search_dirs]
    for c in candidates:
        if c.is_file():
            return _data_uri(c, "image/png")
    return ""  # missing file: the image is skipped rather than printed broken


_FR_PUNCT = re.compile(r" ([!?:;»])")


def fr_typo(text: str) -> str:
    """Non-breaking spaces before ! ? : ; » and after «, so they never start a line."""
    return _FR_PUNCT.sub("\u00a0\\1", text).replace("« ", "«\u00a0")


def _previously(story: Story, chapter: int) -> str:
    """Summary of the chapter before. If the bible already holds this chapter, take the one before it."""
    summaries = story.bible.chapter_summaries
    if not summaries or chapter <= 1:
        return ""
    if story.current_chapter >= chapter and len(summaries) >= 2:
        return summaries[-2]
    return summaries[-1]


def _interleave(segments: list[Block], images: list[Block]) -> list[Block]:
    """Spread illustrations evenly through the text, never before the first paragraph."""
    if not images:
        return segments
    for i, img in enumerate(images):
        img.css = "left" if i % 2 else ""
    n, k = len(segments), len(images)
    slots = {max(1, round((i + 1) * n / (k + 1))): img for i, img in enumerate(images)}
    out: list[Block] = []
    for i, seg in enumerate(segments, start=1):
        out.append(seg)
        if i in slots:
            out.append(slots[i])
    placed = len(out) - n
    out.extend(images[placed:])  # in case two images landed on the same slot
    return out


def _place(segments: list[Block], images: list[Block], positions: list[int | None]) -> list[Block]:
    """Put each image where the writer placed it, right after the text it shows.
    Without positions (older results), spread them evenly."""
    if not images or any(p is None for p in positions):
        return _interleave(segments, images)
    for i, img in enumerate(images):
        img.css = "left" if i % 2 else ""
    out: list[Block] = []
    for number, segment in enumerate(segments, start=1):
        out.append(segment)
        out += [img for img, p in zip(images, positions) if max(1, min(p, len(segments))) == number]
    return out


def build_view(story: Story, result: GenerationResult, result_path: Path | None = None) -> LetterView:
    it = next(i for i in result.iterations if i.number == result.best_iteration)
    return view_of(story, result.request.chapter_number, it.text, it.illustrations,
                   it.plan.hook, it.plan.next_options, result_path)


def view_of(story: Story, chapter: int, text: ChapterText, illustrations: list[Illustration],
            hook: str = "", options: list[str] | None = None, result_path: Path | None = None) -> LetterView:
    """The letter for a text and its images. `hook` and `options` are used when the text has none."""
    hero = story.hero.first_name
    segments = [
        Block(kind="child" if s.reader == "child" else "parent", text=s.text,
              speaker=s.speaker or (hero if s.reader == "child" else None))
        for s in text.segments
    ]
    search = [ROOT, storage.story_dir(story.id)] + ([result_path.parent] if result_path else [])
    found = [(Block(kind="image", src=src, alt=ill.moment), ill.after_segment)
             for ill in illustrations if (src := _image_src(ill.path, search))]
    return LetterView(
        hero_name=hero,
        chapter=chapter,
        title=text.title,
        hook=text.hook or hook,
        previously=_previously(story, chapter),
        blocks=_place(segments, [image for image, _ in found], [position for _, position in found]),
        choices=[Choice(i, o) for i, o in enumerate(text.next_options or options or [], start=1)],
    )


# --- Rendering ----------------------------------------------------------------------


def render_html(view: LetterView, url: str) -> str:
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "j2"]))
    env.filters["fr"] = fr_typo
    fonts = {
        "andika": _data_uri(FONTS / "Andika-Regular.ttf", "font/ttf"),
        "andika_bold": _data_uri(FONTS / "Andika-Bold.ttf", "font/ttf"),
        "comic": _data_uri(FONTS / "ComicNeue-Bold.ttf", "font/ttf"),
    }
    return env.get_template("letter.html.j2").render(L=view, fonts=fonts, qr_svg=qr_svg(url), qr_url=url)


def render_pdf(html_path: Path) -> Path:
    """HTML -> PDF next to it. Needs `weasyprint` (uv pip install weasyprint)."""
    from weasyprint import HTML

    pdf_path = html_path.with_suffix(".pdf")
    HTML(filename=str(html_path)).write_pdf(pdf_path)
    return pdf_path


def render_letter(story: Story, result: GenerationResult, feedback_url: str,
                  out_dir: Path | None = None, result_path: Path | None = None) -> Path:
    """Render the best iteration to data/stories/<id>/letters/<n>.html.
    The QR code encodes feedback_url (Streamlit form with story id and chapter number)."""
    view = build_view(story, result, result_path)
    return write_letter(view, story.id, feedback_url, out_dir)


def write_letter(view: LetterView, story_id: str, url: str, out_dir: Path | None = None) -> Path:
    out = out_dir or storage.story_dir(story_id) / "letters"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{view.chapter}.html"
    path.write_text(render_html(view, url), encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Render the printable A4 letter of a chapter.")
    parser.add_argument("story_id")
    parser.add_argument("chapter", type=int)
    parser.add_argument("--result", help="GenerationResult JSON (default: data/stories/<id>/chapters/<n>.json)")
    parser.add_argument("--base-url", help="Streamlit address (default: $RETOUR_BASE_URL or http://localhost:8501)")
    parser.add_argument("--out", help="output folder (default: data/stories/<id>/letters/)")
    parser.add_argument("--pdf", action="store_true", help="also write a PDF (needs weasyprint)")
    args = parser.parse_args()

    story = storage.load_story(args.story_id)
    if args.result:
        result_path = Path(args.result)
        result = GenerationResult.model_validate_json(result_path.read_text(encoding="utf-8"))
    else:
        result_path = storage.story_dir(args.story_id) / "chapters" / f"{args.chapter}.json"
        result = storage.load_result(args.story_id, args.chapter)
    url = feedback_url(args.story_id, args.chapter, args.base_url)
    html_path = render_letter(story, result, url, Path(args.out) if args.out else None, result_path)
    print(f"HTML: {html_path}")
    if args.pdf:
        print(f"PDF:  {render_pdf(html_path)}")
    print(f"QR:   {url}")


if __name__ == "__main__":
    main()
