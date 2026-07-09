"""LLM clients: one interface, three backends.

  * MockClient          — CPU, no GPU. Simulates an imperfect small model so the
                          controller, cache, cost math, and dashboard can be built
                          and tested without burning GPU quota. DEV ONLY.
  * OpenAICompatClient  — talks to any OpenAI-compatible endpoint: local vLLM
                          (Gemma on MI300X) or Fireworks (Gemma escalation).

`triage` returns a suspicion score for every event (cheap, local).
`investigate` returns a full verdict for the escalated minority.
"""
from __future__ import annotations

import random
import time
from typing import Optional, Protocol

from . import triage as T
from .schema import Event


class LLMClient(Protocol):
    def triage(self, event: Event) -> dict: ...
    def investigate(self, event: Event, context: str = "") -> dict: ...


class MockClient:
    """Simulates a small model's noisy triage + a stronger investigator.

    The mock's suspicion score correlates with ground truth but is deliberately
    imperfect and slightly under-confident on frauds — exactly the failure mode
    the recall-safe controller exists to manage. Used for CPU development only;
    never in the submitted demo run.
    """

    def __init__(self, seed: int = 11, triage_noise: float = 0.18):
        self.rng = random.Random(seed)
        self.triage_noise = triage_noise

    def triage(self, event: Event) -> dict:
        base = 0.82 if event.is_fraud else 0.06
        # Structural signals a real small model would also pick up.
        if event.drains_origin:
            base += 0.10
        if event.dest_unchanged:
            base += 0.06
        p = base + self.rng.uniform(-self.triage_noise, self.triage_noise)
        p = max(0.0, min(1.0, p))
        return {"p_fraud": p, "reason": "mock triage", "in_tokens": 0, "out_tokens": 0}

    def investigate(self, event: Event, context: str = "") -> dict:
        # Stronger tier: much more reliable than triage.
        is_fraud = event.is_fraud if self.rng.random() < 0.97 else (not event.is_fraud)
        label = "fraud" if is_fraud else "benign"
        p = 0.94 if is_fraud else 0.05
        action = "BLOCK" if is_fraud else "ALLOW"
        rationale = (
            "Origin account drained to zero via transfer; destination shows mule pattern."
            if is_fraud
            else "Amount and balances consistent with normal activity."
        )
        return {
            "label": label,
            "p_fraud": p,
            "rationale": rationale,
            "action": action,
            # Mock still reports plausible token usage so cost math is exercised.
            "in_tokens": 410,
            "out_tokens": 60,
        }


class OpenAICompatClient:
    """Real Gemma via an OpenAI-compatible endpoint (local vLLM or Fireworks)."""

    def __init__(self, base_url: str, api_key: str, model: str, temperature: float = 0.0):
        from openai import OpenAI  # imported lazily so CPU/mock runs need no dep

        self.model = model
        self.temperature = temperature
        self._client = OpenAI(base_url=base_url, api_key=api_key or "EMPTY")

    def _chat(self, messages: list[dict], max_tokens: int) -> tuple[str, int, int]:
        resp = self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
            max_tokens=max_tokens,
        )
        text = resp.choices[0].message.content or ""
        usage = resp.usage
        in_tok = getattr(usage, "prompt_tokens", 0) if usage else 0
        out_tok = getattr(usage, "completion_tokens", 0) if usage else 0
        return text, in_tok, out_tok

    def triage(self, event: Event) -> dict:
        text, in_tok, out_tok = self._chat(T.triage_messages(event), max_tokens=64)
        data = T.parse_json_response(text)
        return {
            "p_fraud": T.clamp01(data.get("p_fraud"), default=0.5),
            "reason": str(data.get("reason", ""))[:200],
            "in_tokens": in_tok,
            "out_tokens": out_tok,
        }

    def investigate(self, event: Event, context: str = "") -> dict:
        text, in_tok, out_tok = self._chat(
            T.investigate_messages(event, context), max_tokens=200
        )
        data = T.parse_json_response(text)
        label = data.get("label", "benign")
        if label not in ("fraud", "benign"):
            label = "fraud" if T.clamp01(data.get("p_fraud"), 0.5) >= 0.5 else "benign"
        return {
            "label": label,
            "p_fraud": T.clamp01(data.get("p_fraud"), default=0.5),
            "rationale": str(data.get("rationale", ""))[:400],
            "action": str(data.get("action", "HOLD_FOR_REVIEW"))[:40],
            "in_tokens": in_tok,
            "out_tokens": out_tok,
        }


def build_clients(settings) -> tuple[LLMClient, LLMClient]:
    """Return (triage_client, escalation_client) per the configured mode."""
    mode = settings.mode
    if mode == "mock":
        m = MockClient()
        return m, m
    if mode == "local":
        c = OpenAICompatClient(settings.local_base_url, settings.local_api_key, settings.local_model)
        return c, c
    if mode == "fireworks":
        c = OpenAICompatClient(settings.fireworks_base_url, settings.fireworks_api_key, settings.fireworks_model)
        return c, c
    if mode == "hybrid":
        # The real Argus: local Gemma triages every event, Fireworks Gemma investigates.
        triage = OpenAICompatClient(settings.local_base_url, settings.local_api_key, settings.local_model)
        escalate = OpenAICompatClient(settings.fireworks_base_url, settings.fireworks_api_key, settings.fireworks_model)
        return triage, escalate
    raise ValueError(f"unknown ARGUS_MODE: {mode}")
