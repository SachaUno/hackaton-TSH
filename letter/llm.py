"""Thin wrapper around the Anthropic SDK: one structured call, one CostEntry."""

from __future__ import annotations

import os
import time
from typing import TypeVar

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

from letter.schemas import CostEntry

load_dotenv()

SONNET = os.getenv("TEXT_MODEL", "claude-sonnet-5-5")
HAIKU = os.getenv("LEVEL_MODEL", "claude-haiku-5-5")

# USD per million tokens (input, output). Source: Anthropic price list, Nov. 2026.
PRICES_USD = {
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5": (2.00, 10.00),
}
USD_TO_EUR = float(os.getenv("USD_TO_EUR", "0.86"))

# Server-side refusal fallback, only on the models that accept it.
FALLBACK_MODELS = {"claude-sonnet-5-5"}

T = TypeVar("T", bound=BaseModel)

_client: anthropic.Anthropic | None = None


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


class RefusalError(RuntimeError):
    pass


def cost_eur(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICES_USD.get(model, (0.0, 0.0))
    usd = input_tokens / 1e6 * price_in + output_tokens / 1e6 * price_out
    return round(usd * USD_TO_EUR, 6)


def ask(
    *,
    agent: str,
    model: str,
    system: str,
    user: str,
    output: type[T],
    effort: str = "medium",
    max_tokens: int = 16000,
) -> tuple[T, CostEntry]:
    """Call Claude and return a validated Pydantic object plus its cost line."""
    kwargs = dict(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_format=output,
        output_config={"effort": effort},
    )
    start = time.monotonic()
    if model in FALLBACK_MODELS:
        response = client().beta.messages.parse(
            betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs
        )
    else:
        response = client().messages.parse(**kwargs)
    duration = time.monotonic() - start

    if response.stop_reason == "refusal":
        raise RefusalError(f"{agent}: refus du modèle ({response.stop_details})")
    if response.stop_reason == "max_tokens":
        raise RuntimeError(f"{agent}: réponse coupée, augmenter max_tokens")

    usage = response.usage
    entry = CostEntry(
        agent=agent,
        model=response.model,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        duration_s=round(duration, 2),
        cost_eur=cost_eur(model, usage.input_tokens, usage.output_tokens),
    )
    return response.parsed_output, entry
