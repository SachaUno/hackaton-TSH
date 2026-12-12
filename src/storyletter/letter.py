"""Printable A4 letter (block D, Antoine): HTML from templates/letter.html.j2, with a QR code."""

from pathlib import Path

from .models import GenerationResult, Story


def render_letter(story: Story, result: GenerationResult, feedback_url: str) -> Path:
    """Render the best iteration to data/stories/<id>/letters/<n>.html.
    The QR code encodes feedback_url (Streamlit form with story id and chapter number)."""
    raise NotImplementedError("Block D")
