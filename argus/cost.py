"""Cost accounting: the numbers behind the demo's money-shot.

Tracks two running figures:
  * baseline  — what it WOULD cost to send every event to a cloud model
  * actual    — what Argus actually spent (only escalated events hit a paid API)
The gap between them is the pitch.
"""
from __future__ import annotations

from dataclasses import dataclass

from .config import (
    BASELINE_INPUT_TOKENS,
    BASELINE_OUTPUT_TOKENS,
    PRICES_PER_1M,
)
from .schema import Verdict


def _price(model: str, in_tokens: int, out_tokens: int) -> float:
    pin, pout = PRICES_PER_1M.get(model, (0.0, 0.0))
    return (in_tokens * pin + out_tokens * pout) / 1_000_000.0


@dataclass
class CostTracker:
    baseline_model: str = "claude-sonnet-4.5"
    escalation_model: str = "fireworks-gemma"

    n_events: int = 0
    n_escalated: int = 0
    n_cache_hits: int = 0
    baseline_cost: float = 0.0     # cost if every event went to the cloud
    actual_cost: float = 0.0       # cost Argus actually incurred
    remote_tokens: int = 0

    def add(self, verdict: Verdict) -> None:
        self.n_events += 1
        # Baseline: every single event judged by the cloud model.
        self.baseline_cost += _price(
            self.baseline_model, BASELINE_INPUT_TOKENS, BASELINE_OUTPUT_TOKENS
        )
        if verdict.from_cache:
            self.n_cache_hits += 1
        if verdict.escalated and verdict.remote_tokens > 0:
            self.n_escalated += 1
            self.remote_tokens += verdict.remote_tokens
            self.actual_cost += _price(
                self.escalation_model,
                verdict.remote_input_tokens,
                verdict.remote_output_tokens,
            )

    # --- derived metrics for the dashboard ---
    @property
    def savings(self) -> float:
        return self.baseline_cost - self.actual_cost

    @property
    def savings_pct(self) -> float:
        if self.baseline_cost <= 0:
            return 0.0
        return 100.0 * self.savings / self.baseline_cost

    @property
    def escalation_rate(self) -> float:
        return self.n_escalated / self.n_events if self.n_events else 0.0

    @property
    def cache_hit_rate(self) -> float:
        return self.n_cache_hits / self.n_events if self.n_events else 0.0

    def project_annual(self, events_per_day: int) -> dict:
        """Extrapolate the per-event economics to an annual bill."""
        if self.n_events == 0:
            return {"baseline": 0.0, "actual": 0.0, "savings": 0.0}
        scale = events_per_day * 365 / self.n_events
        return {
            "baseline": self.baseline_cost * scale,
            "actual": self.actual_cost * scale,
            "savings": self.savings * scale,
        }

    def snapshot(self) -> dict:
        return {
            "n_events": self.n_events,
            "n_escalated": self.n_escalated,
            "escalation_rate": self.escalation_rate,
            "cache_hit_rate": self.cache_hit_rate,
            "baseline_cost": self.baseline_cost,
            "actual_cost": self.actual_cost,
            "savings": self.savings,
            "savings_pct": self.savings_pct,
            "remote_tokens": self.remote_tokens,
        }
