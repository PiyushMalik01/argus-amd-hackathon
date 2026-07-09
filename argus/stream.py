"""Stream replayer — turns a dataset into a paced live event stream.

Supports optional real-time pacing (for the demo) and interleaving of labeled
canary frauds (for the recall-safe controller).
"""
from __future__ import annotations

import csv
import random
import time
from typing import Iterable, Iterator, Optional

from .schema import Event


def load_paysim_csv(path: str, limit: Optional[int] = None) -> Iterator[Event]:
    """Stream real PaySim rows from CSV as Events."""
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if limit is not None and i >= limit:
                break
            yield Event.from_paysim_row(row, event_id=i)


def with_canaries(
    events: Iterable[Event],
    every: int = 50,
    seed: int = 3,
) -> Iterator[Event]:
    """Interleave labeled-fraud canaries so the controller has ground truth.

    Every `every` events, promote an actual fraud (or synthesize one) tagged as a
    canary. Canaries are what the controller measures recall on.
    """
    rng = random.Random(seed)
    buffer_fraud: list[Event] = []
    count = 0
    for ev in events:
        if ev.is_fraud:
            buffer_fraud.append(ev)
        yield ev
        count += 1
        if count % every == 0 and buffer_fraud:
            canary = buffer_fraud.pop(rng.randrange(len(buffer_fraud)))
            canary.is_canary = True
            canary.event_id = -abs(canary.event_id) - 1  # mark distinctly
            yield canary


def pace(events: Iterable[Event], eps: float = 0.0) -> Iterator[Event]:
    """Yield events at up to `eps` events/second (0 = as fast as possible)."""
    delay = (1.0 / eps) if eps and eps > 0 else 0.0
    for ev in events:
        if delay:
            time.sleep(delay)
        yield ev
