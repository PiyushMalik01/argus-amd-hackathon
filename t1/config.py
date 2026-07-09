"""T1 configuration: local + Fireworks endpoints, model ladder, thresholds.

Env-driven so the same code runs against mock backends (CPU, no keys) in dev and
real models for scoring. The scoring harness provides FIREWORKS_BASE_URL,
FIREWORKS_API_KEY, and ALLOWED_MODELS at runtime.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

# Only this account's available capable model; overridden by ALLOWED_MODELS at
# runtime. Kept as a safe fallback.
DEFAULT_LADDER = ["accounts/fireworks/models/gpt-oss-120b"]

# Output-token CEILINGS by category. gpt-oss is a reasoning model: it emits
# reasoning tokens before the answer, so a too-small cap truncates to an empty
# answer (a correctness bug). These are safety ceilings — the model stops early
# when done, so a generous cap does NOT inflate tokens on easy tasks; it only
# prevents truncation. Code/summaries get the most room.
CATEGORY_MAX_TOKENS = {
    "code_generation": 512,
    "code_debugging": 512,
    "summarization": 384,
    "logic": 320,
    "math": 256,
    "ner": 192,
    "factual_qa": 160,
    "sentiment": 160,
}
DEFAULT_MAX_TOKENS = 256


@dataclass
class Settings:
    mode: str = "mock"                     # "mock" | "real"
    # In real mode: is a local model (0 scored tokens) available?
    #   "none"     -> escalate every task to Fireworks (guaranteed to qualify)
    #   "endpoint" -> local OpenAI-compatible server handles the easy ones for free
    local_mode: str = "none"

    local_base_url: str = "http://localhost:8000/v1"
    local_model: str = "google/gemma-3-4b-it"
    local_api_key: str = "EMPTY"

    fireworks_base_url: str = "https://api.fireworks.ai/inference/v1"
    fireworks_api_key: str = ""
    ladder: list = field(default_factory=lambda: list(DEFAULT_LADDER))

    conf_samples: int = 4
    conf_threshold: float = 0.75
    conf_temperature: float = 0.7
    default_max_tokens: int = DEFAULT_MAX_TOKENS
    reasoning_effort: str = "low"          # for gpt-oss reasoning models
    second_tier: bool = False
    accuracy_gate: float = 0.85

    @staticmethod
    def _parse_models(raw: str) -> list:
        raw = raw.strip()
        if not raw:
            return []
        try:                                # ALLOWED_MODELS may be a JSON array
            v = json.loads(raw)
            if isinstance(v, list):
                return [str(x) for x in v]
        except json.JSONDecodeError:
            pass
        return [m.strip() for m in raw.replace("\n", ",").split(",") if m.strip()]

    def max_tokens_for(self, category: str) -> int:
        return CATEGORY_MAX_TOKENS.get((category or "").lower(), self.default_max_tokens)

    @classmethod
    def from_env(cls) -> "Settings":
        s = cls()
        s.mode = os.getenv("T1_MODE", s.mode)
        s.local_mode = os.getenv("T1_LOCAL_MODE", s.local_mode)
        s.local_base_url = os.getenv("T1_LOCAL_BASE_URL", s.local_base_url)
        s.local_model = os.getenv("T1_LOCAL_MODEL", s.local_model)
        s.fireworks_base_url = os.getenv("FIREWORKS_BASE_URL", s.fireworks_base_url)
        s.fireworks_api_key = os.getenv("FIREWORKS_API_KEY", s.fireworks_api_key)
        # Prefer the harness-provided ALLOWED_MODELS; else T1_LADDER; else default.
        allowed = cls._parse_models(os.getenv("ALLOWED_MODELS", "")) or \
                  cls._parse_models(os.getenv("T1_LADDER", ""))
        if allowed:
            s.ladder = allowed
        if v := os.getenv("T1_CONF_THRESHOLD"):
            s.conf_threshold = float(v)
        if v := os.getenv("T1_SECOND_TIER"):
            s.second_tier = v.lower() in ("1", "true", "yes")
        if v := os.getenv("T1_ACCURACY_GATE"):
            s.accuracy_gate = float(v)
        return s
