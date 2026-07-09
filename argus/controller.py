"""The recall-safe constrained controller — Argus's integrity moat.

Reframes the optimization as: minimize escalation cost SUBJECT TO detection
recall >= target. Recall is the constraint; cost is the objective.

Mechanism: a small labeled canary set of known frauds flows through the live
stream. A proportional controller watches rolling recall on those canaries and
nudges the escalation threshold:
  * recall below target  -> LOWER threshold  (escalate more -> catch more -> cost up)
  * recall above target  -> RAISE threshold  (escalate less -> save cost)
So the system rides the recall constraint at minimum cost, and we can display
measured recall live. A vibe-coded cascade cannot show this.

Cite for the principled framing: OmniRouter (KDD 2025), HybridFlow
(threshold as primal-dual update), PILOT (bandit routing under budget).
"""
from __future__ import annotations

from collections import deque


class RecallSafeController:
    def __init__(
        self,
        recall_target: float = 0.95,
        init_threshold: float = 0.35,
        kp: float = 0.05,
        window: int = 40,
        min_threshold: float = 0.02,
        max_threshold: float = 0.90,
    ):
        self.recall_target = recall_target
        self.threshold = init_threshold
        self.kp = kp
        self.min_threshold = min_threshold
        self.max_threshold = max_threshold
        # Rolling record over canary frauds only: 1 if caught, 0 if missed.
        self._window: deque[int] = deque(maxlen=window)

    def should_escalate(self, p_fraud: float) -> bool:
        return p_fraud >= self.threshold

    def observe_canary(self, caught: bool) -> None:
        """Feed a labeled-fraud outcome and adjust the threshold."""
        self._window.append(1 if caught else 0)
        error = self.recall_target - self.measured_recall
        # error > 0  -> recall too low  -> lower threshold (escalate more).
        self.threshold -= self.kp * error
        self.threshold = max(self.min_threshold, min(self.max_threshold, self.threshold))

    @property
    def measured_recall(self) -> float:
        if not self._window:
            return 1.0
        return sum(self._window) / len(self._window)

    @property
    def n_canaries(self) -> int:
        return len(self._window)

    def snapshot(self) -> dict:
        return {
            "threshold": self.threshold,
            "recall_target": self.recall_target,
            "measured_recall": self.measured_recall,
            "n_canaries": self.n_canaries,
            "meeting_target": self.measured_recall >= self.recall_target,
        }
