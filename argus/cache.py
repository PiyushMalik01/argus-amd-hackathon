"""Tier 0 — near-duplicate cache.

Structurally-identical benign traffic returns a stored verdict for zero tokens.
This is a feature-hash cache; a production upgrade would embed the event and do
vector similarity (GPTCache-style). We keep the interface identical so the swap
is a one-liner.
"""
from __future__ import annotations

from collections import OrderedDict
from typing import Optional

from .schema import Event, Verdict


class FeatureCache:
    def __init__(self, capacity: int = 5000, enabled: bool = True):
        self.capacity = capacity
        self.enabled = enabled
        self._store: "OrderedDict[str, Verdict]" = OrderedDict()
        self.hits = 0
        self.misses = 0

    @staticmethod
    def _cacheable(event: Event) -> bool:
        """A fast-path verdict is only safe for 'obviously normal' traffic.

        Any event carrying a known fraud signature must always be judged — the
        cache is forbidden from ever masking it. This is what keeps recall honest.
        """
        return not (event.drains_origin or event.dest_unchanged)

    def get(self, event: Event) -> Optional[Verdict]:
        if not self.enabled or not self._cacheable(event):
            return None
        key = event.cache_key()
        v = self._store.get(key)
        if v is None:
            self.misses += 1
            return None
        self.hits += 1
        self._store.move_to_end(key)
        # Return a cache-flavored copy bound to this event.
        return Verdict(
            event_id=event.event_id,
            label=v.label,
            p_fraud=v.p_fraud,
            tier=0,
            escalated=False,
            rationale=v.rationale,
            recommended_action=v.recommended_action,
            remote_input_tokens=0,
            remote_output_tokens=0,
            latency_ms=0.0,
            from_cache=True,
        )

    def put(self, event: Event, verdict: Verdict) -> None:
        if not self.enabled or not self._cacheable(event):
            return
        # Only cache confident-benign verdicts; never mask a possible fraud.
        if verdict.label != "benign" or verdict.p_fraud > 0.15:
            return
        key = event.cache_key()
        self._store[key] = verdict
        self._store.move_to_end(key)
        if len(self._store) > self.capacity:
            self._store.popitem(last=False)
