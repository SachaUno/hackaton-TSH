"""Cost tracking for every AI call (block C)."""

import time
from contextlib import contextmanager

from . import config
from .models import CostEntry


class CostTracker:
    def __init__(self) -> None:
        self.entries: list[CostEntry] = []

    def add_text(self, agent: str, model: str, input_tokens: int, output_tokens: int, duration_s: float) -> CostEntry:
        price_in, price_out = config.PRICES_PER_MTOK.get(model, (0.0, 0.0))
        cost = input_tokens / 1e6 * price_in + output_tokens / 1e6 * price_out
        entry = CostEntry(agent=agent, model=model, input_tokens=input_tokens,
                          output_tokens=output_tokens, cost_usd=cost, duration_s=duration_s)
        self.entries.append(entry)
        return entry

    def add_images(self, agent: str, model: str, images: int, duration_s: float) -> CostEntry:
        cost = images * config.PRICE_PER_IMAGE.get(model, 0.0)
        entry = CostEntry(agent=agent, model=model, images=images, cost_usd=cost, duration_s=duration_s)
        self.entries.append(entry)
        return entry

    @property
    def total_usd(self) -> float:
        return sum(e.cost_usd for e in self.entries)


@contextmanager
def timer():
    """with timer() as t: ...; then t() gives elapsed seconds."""
    start = time.perf_counter()
    end: list[float] = []
    yield lambda: (end[0] if end else time.perf_counter()) - start
    end.append(time.perf_counter())
