"""T1 configuration: local + Fireworks endpoints, the model ladder, thresholds.

Env-driven so the same code runs against mock backends (CPU, no keys) in dev and
real models (local vLLM/llama.cpp + Fireworks) for scoring.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


# Fireworks escalation ladder, cheapest/smallest first. The router tries the
# first entry and only climbs if a task is still uncertain after escalation.
# Because scoring counts token COUNT (not $), we prefer models that answer
# correctly and concisely in one shot — a wrong cheap answer that forces a retry
# costs more tokens than one good call.
DEFAULT_LADDER = [
    "accounts/fireworks/models/gpt-oss-20b",
    "accounts/fireworks/models/gpt-oss-120b",
]


@dataclass
class Settings:
    mode: str = "mock"                     # "mock" | "real"

    # Local model (0 Fireworks tokens): an OpenAI-compatible endpoint.
    local_base_url: str = "http://localhost:8000/v1"
    local_model: str = "google/gemma-3-4b-it"
    local_api_key: str = "EMPTY"

    # Fireworks (the only scored inference).
    fireworks_base_url: str = "https://api.fireworks.ai/inference/v1"
    fireworks_api_key: str = ""
    ladder: list = field(default_factory=lambda: list(DEFAULT_LADDER))

    # Routing / token-minimization knobs.
    conf_samples: int = 4                  # local self-consistency samples (free)
    conf_threshold: float = 0.75           # escalate when local agreement < this
    conf_temperature: float = 0.7
    escalate_max_tokens: int = 96          # tight cap on the Fireworks answer
    second_tier: bool = False              # climb the ladder if still uncertain

    # Accuracy gate the controller targets (from the challenge; tune on dev set).
    accuracy_gate: float = 0.85

    @classmethod
    def from_env(cls) -> "Settings":
        s = cls()
        s.mode = os.getenv("T1_MODE", s.mode)
        s.local_base_url = os.getenv("T1_LOCAL_BASE_URL", s.local_base_url)
        s.local_model = os.getenv("T1_LOCAL_MODEL", s.local_model)
        s.fireworks_base_url = os.getenv("FIREWORKS_BASE_URL", s.fireworks_base_url)
        s.fireworks_api_key = os.getenv("FIREWORKS_API_KEY", s.fireworks_api_key)
        if v := os.getenv("T1_LADDER"):
            s.ladder = [m.strip() for m in v.split(",") if m.strip()]
        if v := os.getenv("T1_CONF_THRESHOLD"):
            s.conf_threshold = float(v)
        if v := os.getenv("T1_ESCALATE_MAX_TOKENS"):
            s.escalate_max_tokens = int(v)
        if v := os.getenv("T1_SECOND_TIER"):
            s.second_tier = v.lower() in ("1", "true", "yes")
        if v := os.getenv("T1_ACCURACY_GATE"):
            s.accuracy_gate = float(v)
        return s
