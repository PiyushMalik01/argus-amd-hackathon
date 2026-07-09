"""Local, free confidence via self-consistency.

We sample the local model several times and measure how often it agrees with
itself. High agreement -> confident -> answer locally (0 Fireworks tokens).
Low agreement -> escalate. All of this runs on the local model, so it costs no
scored tokens.
"""
from __future__ import annotations

import re
from collections import Counter

from .types import Generation

_ANSWER_RE = re.compile(r"(?:final answer|answer)\s*[:\-]\s*(.+)", re.IGNORECASE)


def normalize(text: str) -> str:
    """Canonicalize an answer for agreement/accuracy comparison."""
    if not text:
        return ""
    # Prefer an explicit "Answer: X" tail if the model produced one.
    m = None
    for m in _ANSWER_RE.finditer(text):
        pass
    if m:
        text = m.group(1)
    text = text.strip().lower()
    text = re.sub(r"[\s]+", " ", text)
    text = text.strip(" .,:;!?\"'()[]")
    return text


def majority_vote(samples: list[Generation]) -> tuple[str, float, str]:
    """Return (normalized_majority, agreement_fraction, representative_raw_text)."""
    if not samples:
        return "", 0.0, ""
    norms = [normalize(s.text) for s in samples]
    counts = Counter(norms)
    top_norm, top_n = counts.most_common(1)[0]
    agreement = top_n / len(samples)
    # Representative raw text: the first sample matching the majority.
    rep = next((s.text for s, nz in zip(samples, norms) if nz == top_norm), samples[0].text)
    return top_norm, agreement, rep
