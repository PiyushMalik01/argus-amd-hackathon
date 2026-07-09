"""Cheapest possible end-to-end check that real Gemma is wired correctly.

Sends ONE triage call (benign event) and ONE investigate call (fraud event) and
prints the parsed results + token usage. Run this first on the GPU box before any
long run — it confirms both the local vLLM endpoint and Fireworks work.

    ARGUS_MODE=hybrid FIREWORKS_API_KEY=... python scripts/validate_gpu.py
"""
from __future__ import annotations

from argus.config import Settings
from argus.llm_client import build_clients
from argus.schema import CASH_OUT, PAYMENT, Event


def main():
    s = Settings.from_env()
    print(f"mode={s.mode} local={s.local_model} @ {s.local_base_url}")
    print(f"escalation={s.fireworks_model}")
    triage_client, escalate_client = build_clients(s)

    benign = Event(
        event_id=1, step=1, type=PAYMENT, amount=42.50,
        name_orig="C1", oldbalance_orig=5000, newbalance_orig=4957.5,
        name_dest="M9", oldbalance_dest=0, newbalance_dest=0, is_fraud=False,
    )
    fraud = Event(
        event_id=2, step=1, type=CASH_OUT, amount=8000.0,
        name_orig="C2", oldbalance_orig=8000, newbalance_orig=0,
        name_dest="C7", oldbalance_dest=0, newbalance_dest=0, is_fraud=True,
    )

    print("\n[1] TRIAGE (benign, local Gemma):")
    print("   ", triage_client.triage(benign))

    print("\n[2] TRIAGE (fraud, local Gemma):")
    tf = triage_client.triage(fraud)
    print("   ", tf)

    print("\n[3] INVESTIGATE (fraud, escalation Gemma):")
    print("   ", escalate_client.investigate(fraud))

    ok = tf.get("p_fraud", 0) >= 0.3
    print(f"\n{'OK — triage flags the fraud' if ok else 'WARN — triage under-scored the fraud; tune prompt/model'}")


if __name__ == "__main__":
    main()
