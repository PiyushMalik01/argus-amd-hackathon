"""Core data types: transaction Events (PaySim schema) and Argus Verdicts."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

# PaySim transaction types
CASH_IN = "CASH_IN"
CASH_OUT = "CASH_OUT"
DEBIT = "DEBIT"
PAYMENT = "PAYMENT"
TRANSFER = "TRANSFER"
TX_TYPES = (CASH_IN, CASH_OUT, DEBIT, PAYMENT, TRANSFER)


@dataclass
class Event:
    """A single transaction, matching the PaySim schema.

    `is_fraud` is ground truth. Argus never reads it during judgment; it is used
    only for offline evaluation and for the recall-safe controller's canary set.
    """

    event_id: int
    step: int                 # hour of simulation (PaySim time unit)
    type: str
    amount: float
    name_orig: str
    oldbalance_orig: float
    newbalance_orig: float
    name_dest: str
    oldbalance_dest: float
    newbalance_dest: float
    is_fraud: bool = False
    is_canary: bool = False   # labeled fraud deliberately interleaved for the controller

    @classmethod
    def from_paysim_row(cls, row: dict, event_id: int) -> "Event":
        def num(v) -> float:
            try:
                return float(v)
            except (TypeError, ValueError):
                return 0.0

        return cls(
            event_id=event_id,
            step=int(num(row.get("step", 0))),
            type=str(row.get("type", PAYMENT)).strip(),
            amount=num(row.get("amount")),
            name_orig=str(row.get("nameOrig", "")),
            oldbalance_orig=num(row.get("oldbalanceOrg")),
            newbalance_orig=num(row.get("newbalanceOrig")),
            name_dest=str(row.get("nameDest", "")),
            oldbalance_dest=num(row.get("oldbalanceDest")),
            newbalance_dest=num(row.get("newbalanceDest")),
            is_fraud=bool(int(num(row.get("isFraud", 0)))),
        )

    # --- derived signals (cheap, deterministic; help the model and the cache) ---
    @property
    def orig_balance_delta(self) -> float:
        return self.newbalance_orig - self.oldbalance_orig

    @property
    def drains_origin(self) -> bool:
        """Origin account emptied by this transaction (classic fraud signature)."""
        return self.oldbalance_orig > 0 and self.newbalance_orig == 0

    @property
    def dest_unchanged(self) -> bool:
        """Destination balance did not move despite the transfer (mule signature)."""
        return self.oldbalance_dest == self.newbalance_dest and self.amount > 0

    def to_prompt_features(self) -> str:
        """Human-readable serialization used in the LLM prompt."""
        return (
            f"type={self.type} amount={self.amount:.2f} "
            f"orig_old={self.oldbalance_orig:.2f} orig_new={self.newbalance_orig:.2f} "
            f"dest_old={self.oldbalance_dest:.2f} dest_new={self.newbalance_dest:.2f} "
            f"drains_origin={self.drains_origin} dest_unchanged={self.dest_unchanged}"
        )

    def cache_key(self) -> str:
        """Coarse key for near-duplicate detection (Tier 0).

        Buckets amount by order of magnitude and captures the structural
        signatures, so structurally-identical benign traffic reuses a verdict.
        """
        import math

        mag = 0 if self.amount <= 0 else int(math.log10(self.amount))
        return f"{self.type}|m{mag}|drain{int(self.drains_origin)}|du{int(self.dest_unchanged)}"


@dataclass
class Verdict:
    """Argus's judgment for one event."""

    event_id: int
    label: str                 # "benign" | "fraud"
    p_fraud: float             # triage suspicion score in [0, 1]
    tier: int                  # 0 cache, 1 local triage, 2 local investigate, 3 remote
    escalated: bool = False
    rationale: str = ""
    recommended_action: str = ""
    remote_input_tokens: int = 0
    remote_output_tokens: int = 0
    latency_ms: float = 0.0
    from_cache: bool = False

    @property
    def remote_tokens(self) -> int:
        return self.remote_input_tokens + self.remote_output_tokens
