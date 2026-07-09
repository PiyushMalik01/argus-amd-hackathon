"""Prompt construction and response parsing for the Gemma tiers.

Tier 1 (triage): fast, reasoning-light suspicion score on every event.
Tier 3 (investigate/escalate): full reasoning + rationale + recommended action
on the uncertain minority.
"""
from __future__ import annotations

import json
import re
from typing import Any

from .schema import Event

TRIAGE_SYSTEM = (
    "You are a fraud-triage classifier for mobile-money transactions. "
    "Given one transaction's features, estimate the probability it is fraudulent. "
    "Fraud signatures: a TRANSFER or CASH_OUT that drains the origin account to zero; "
    "a destination whose balance does not change despite receiving funds (a mule); "
    "unusually large amounts relative to balances. "
    'Reply with STRICT JSON only: {"p_fraud": <float 0..1>, "reason": "<short>"}'
)

INVESTIGATE_SYSTEM = (
    "You are a senior fraud investigator. A transaction was escalated because a fast "
    "classifier was uncertain. Decide if it is fraud, explain why in one or two "
    "sentences, and recommend a concrete action (e.g. BLOCK, HOLD_FOR_REVIEW, ALLOW). "
    'Reply with STRICT JSON only: '
    '{"label": "fraud"|"benign", "p_fraud": <float 0..1>, '
    '"rationale": "<1-2 sentences>", "action": "<BLOCK|HOLD_FOR_REVIEW|ALLOW>"}'
)


def triage_messages(event: Event) -> list[dict]:
    return [
        {"role": "system", "content": TRIAGE_SYSTEM},
        {"role": "user", "content": f"Transaction: {event.to_prompt_features()}"},
    ]


def investigate_messages(event: Event, context: str = "") -> list[dict]:
    user = f"Transaction: {event.to_prompt_features()}"
    if context:
        user += f"\nAccount context: {context}"
    return [
        {"role": "system", "content": INVESTIGATE_SYSTEM},
        {"role": "user", "content": user},
    ]


def parse_json_response(text: str) -> dict[str, Any]:
    """Tolerant JSON extraction — models sometimes wrap JSON in prose/markdown."""
    if not text:
        return {}
    # Strip code fences.
    text = re.sub(r"```(?:json)?", "", text).strip()
    # Grab the first {...} block.
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


def clamp01(x: Any, default: float = 0.5) -> float:
    try:
        return max(0.0, min(1.0, float(x)))
    except (TypeError, ValueError):
        return default
