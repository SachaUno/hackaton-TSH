"""Génère le QR code du formulaire de retour pour une lettre.

Usage : python app/qr.py leo 4 [sortie.png]
L'adresse de base vient de RETOUR_BASE_URL (défaut http://localhost:8501).
"""

from __future__ import annotations

import os
import sys
from urllib.parse import urlencode

import qrcode


def url_retour(story_id: str, chapter: int) -> str:
    base = os.environ.get("RETOUR_BASE_URL", "http://localhost:8501").rstrip("/")
    return f"{base}/retour?{urlencode({'story_id': story_id, 'chapter': chapter})}"


def qr_png(story_id: str, chapter: int, sortie: str) -> str:
    qrcode.make(url_retour(story_id, chapter)).save(sortie)
    return sortie


if __name__ == "__main__":
    sid, ch = sys.argv[1], int(sys.argv[2])
    out = sys.argv[3] if len(sys.argv) > 3 else f"qr-{sid}-{ch}.png"
    print(url_retour(sid, ch), "->", qr_png(sid, ch, out))
