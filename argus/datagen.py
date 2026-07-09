"""Synthetic PaySim-schema generator.

Lets us build and test the entire pipeline on CPU without waiting on the Kaggle
download. Fraud is injected with PaySim's real signature: TRANSFER/CASH_OUT that
drains the origin account, often into a mule whose balance doesn't move.

The synthetic data is for DEVELOPMENT ONLY. The demo and all reported numbers run
on real PaySim (argus.stream.load_paysim_csv).
"""
from __future__ import annotations

import random
from typing import Iterator

from .schema import CASH_OUT, PAYMENT, TRANSFER, CASH_IN, DEBIT, Event

_BENIGN_TYPES = [PAYMENT, PAYMENT, PAYMENT, CASH_IN, CASH_OUT, DEBIT]


def generate(n: int, fraud_rate: float = 0.008, seed: int = 7) -> Iterator[Event]:
    rng = random.Random(seed)
    for i in range(n):
        is_fraud = rng.random() < fraud_rate
        step = 1 + i // 100
        name_orig = f"C{rng.randint(10**8, 10**9)}"
        name_dest = f"{'C' if rng.random() < 0.5 else 'M'}{rng.randint(10**8, 10**9)}"

        if is_fraud:
            # Fraud signature: drain the whole account via TRANSFER/CASH_OUT.
            balance = rng.uniform(2_000, 50_000)
            amount = balance
            yield Event(
                event_id=i,
                step=step,
                type=rng.choice([TRANSFER, CASH_OUT]),
                amount=round(amount, 2),
                name_orig=name_orig,
                oldbalance_orig=round(balance, 2),
                newbalance_orig=0.0,
                name_dest=name_dest,
                oldbalance_dest=0.0,
                # Mule: destination balance often does not move.
                newbalance_dest=0.0 if rng.random() < 0.7 else round(amount, 2),
                is_fraud=True,
            )
        else:
            balance = rng.uniform(0, 80_000)
            amount = rng.uniform(1, min(balance + 1, 5_000))
            new_orig = max(0.0, balance - amount)
            yield Event(
                event_id=i,
                step=step,
                type=rng.choice(_BENIGN_TYPES),
                amount=round(amount, 2),
                name_orig=name_orig,
                oldbalance_orig=round(balance, 2),
                newbalance_orig=round(new_orig, 2),
                name_dest=name_dest,
                oldbalance_dest=round(rng.uniform(0, 50_000), 2),
                newbalance_dest=round(rng.uniform(0, 50_000), 2),
                is_fraud=False,
            )
