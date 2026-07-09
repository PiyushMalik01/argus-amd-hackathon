"""Configuration: model endpoints, cost tables, and controller defaults.

All runtime wiring is env-driven so the same code runs against a mock model
(CPU, no GPU) during development and against real Gemma (local vLLM + Fireworks)
for the demo.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


# --- Cloud pricing (USD per 1M tokens), validated against 2026 provider pages. ---
# Used for the "what it WOULD cost to send every event to the cloud" baseline
# counter and for pricing our actual escalated calls.
PRICES_PER_1M = {
    # model_name: (input_price, output_price)
    "gemini-2.5-flash": (0.30, 2.50),
    "claude-haiku-4.5": (1.00, 5.00),
    "claude-sonnet-4.5": (3.00, 15.00),
    "fireworks-gemma": (0.20, 0.20),   # flat small-model rate on Fireworks
    "local-gemma": (0.0, 0.0),         # local inference = free (electricity only)
}

# Per-event token estimates for the baseline "audit every event on the cloud"
# projection. Refined from real measured usage once the model is live.
BASELINE_INPUT_TOKENS = 400
BASELINE_OUTPUT_TOKENS = 75


@dataclass
class Settings:
    # Which client to use: "mock" (CPU dev), "local" (vLLM), "fireworks", or
    # "hybrid" (local triage + fireworks escalation — the real Argus).
    mode: str = "mock"

    # Local vLLM (OpenAI-compatible) served inside the AMD notebook.
    local_base_url: str = "http://localhost:8000/v1"
    local_model: str = "google/gemma-3-4b-it"
    local_api_key: str = "EMPTY"

    # Fireworks escalation tier.
    fireworks_base_url: str = "https://api.fireworks.ai/inference/v1"
    fireworks_model: str = "accounts/fireworks/models/gemma-3-27b-it"
    fireworks_api_key: str = ""

    # Baseline model we compare our cost against (the "audit everything on cloud"
    # tab in the demo).
    baseline_model: str = "claude-sonnet-4.5"

    # Recall-safe controller.
    recall_target: float = 0.95
    init_escalate_threshold: float = 0.35
    controller_kp: float = 0.05          # proportional gain
    controller_window: int = 40          # canaries in the rolling recall window

    # Cache (Tier 0).
    cache_enabled: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        s = cls()
        s.mode = os.getenv("ARGUS_MODE", s.mode)
        s.local_base_url = os.getenv("ARGUS_LOCAL_BASE_URL", s.local_base_url)
        s.local_model = os.getenv("ARGUS_LOCAL_MODEL", s.local_model)
        s.fireworks_base_url = os.getenv("FIREWORKS_BASE_URL", s.fireworks_base_url)
        s.fireworks_model = os.getenv("FIREWORKS_MODEL", s.fireworks_model)
        s.fireworks_api_key = os.getenv("FIREWORKS_API_KEY", s.fireworks_api_key)
        s.baseline_model = os.getenv("ARGUS_BASELINE_MODEL", s.baseline_model)
        if v := os.getenv("ARGUS_RECALL_TARGET"):
            s.recall_target = float(v)
        return s
