"""The cascade orchestrator — routes each event through the escalation ladder.

    Tier 0  cache        -> reuse a stored benign verdict (0 tokens)
    Tier 1  triage       -> local Gemma suspicion score on every event (0 remote tokens)
    Tier 3  escalate     -> Fireworks/large Gemma investigates the uncertain minority

The recall-safe controller decides the Tier 1 -> Tier 3 boundary and is fed by the
labeled canaries flowing through the stream.
"""
from __future__ import annotations

import time

from .cache import FeatureCache
from .controller import RecallSafeController
from .cost import CostTracker
from .llm_client import LLMClient
from .schema import Event, Verdict


class Cascade:
    def __init__(
        self,
        triage_client: LLMClient,
        escalate_client: LLMClient,
        controller: RecallSafeController,
        cost: CostTracker,
        cache: FeatureCache,
    ):
        self.triage_client = triage_client
        self.escalate_client = escalate_client
        self.controller = controller
        self.cost = cost
        self.cache = cache

    def process(self, event: Event) -> Verdict:
        t0 = time.perf_counter()

        # Tier 0 — cache.
        cached = self.cache.get(event)
        if cached is not None:
            cached.latency_ms = (time.perf_counter() - t0) * 1000.0
            self._finalize(event, cached)
            return cached

        # Tier 1 — local triage (free).
        tri = self.triage_client.triage(event)
        p_fraud = tri["p_fraud"]

        if self.controller.should_escalate(p_fraud):
            # Tier 3 — escalate to the investigator (paid remote tokens).
            inv = self.escalate_client.investigate(event)
            verdict = Verdict(
                event_id=event.event_id,
                label=inv["label"],
                p_fraud=inv.get("p_fraud", p_fraud),
                tier=3,
                escalated=True,
                rationale=inv.get("rationale", ""),
                recommended_action=inv.get("action", ""),
                remote_input_tokens=inv.get("in_tokens", 0),
                remote_output_tokens=inv.get("out_tokens", 0),
            )
        else:
            # Tier 1 resolves it as benign.
            verdict = Verdict(
                event_id=event.event_id,
                label="benign",
                p_fraud=p_fraud,
                tier=1,
                escalated=False,
                rationale=tri.get("reason", ""),
                recommended_action="ALLOW",
            )

        verdict.latency_ms = (time.perf_counter() - t0) * 1000.0
        self.cache.put(event, verdict)
        self._finalize(event, verdict)
        return verdict

    def _finalize(self, event: Event, verdict: Verdict) -> None:
        self.cost.add(verdict)
        # Feed the controller with ground truth from canaries only.
        if event.is_canary:
            caught = verdict.label == "fraud"
            self.controller.observe_canary(caught)
