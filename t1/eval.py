"""Local eval + threshold calibration (the challenge recommends a local eval step).

Reports accuracy, total Fireworks tokens (the score), and escalation rate, and
can sweep the confidence threshold to find the fewest-tokens setting that still
clears the accuracy gate.

    python -m t1.eval                       # eval on the bundled sample set (mock)
    python -m t1.eval --calibrate           # sweep the threshold
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .agent import Agent
from .config import Settings
from .confidence import normalize
from .harness import load_tasks, run
from .types import Result, Task

SAMPLE = str(Path(__file__).parent / "data" / "sample_tasks.jsonl")


def evaluate(tasks: list[Task], results: list[Result], fw_tokens: int) -> dict:
    graded = [(t, r) for t, r in zip(tasks, results) if t.answer is not None]
    correct = sum(1 for t, r in graded if normalize(r.answer) == normalize(t.answer))
    n = len(graded)
    escalated = sum(1 for r in results if r.tier == "fireworks")
    return {
        "n": n,
        "accuracy": correct / n if n else 0.0,
        "fireworks_tokens": fw_tokens,
        "escalated": escalated,
        "escalation_rate": escalated / len(results) if results else 0.0,
    }


def run_once(settings: Settings, tasks: list[Task]) -> dict:
    agent = Agent(settings=settings, tasks=tasks)
    results = run(agent, tasks)
    return evaluate(tasks, results, agent.fireworks_tokens)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default=SAMPLE)
    ap.add_argument("--calibrate", action="store_true")
    args = ap.parse_args()

    tasks = load_tasks(args.tasks)
    base = Settings.from_env()

    if not args.calibrate:
        m = run_once(base, tasks)
        gate = base.accuracy_gate
        print(f"tasks={m['n']}  accuracy={m['accuracy']*100:.1f}%  gate={gate*100:.0f}%  "
              f"{'PASS' if m['accuracy']>=gate else 'FAIL'}")
        print(f"escalated={m['escalated']} ({m['escalation_rate']*100:.1f}%)  "
              f"FIREWORKS TOKENS={m['fireworks_tokens']}")
        return

    # Sweep: find the highest threshold (fewest escalations/tokens) that still
    # clears the accuracy gate.
    print("threshold  accuracy  escalation  fw_tokens")
    best = None
    for thr in [round(x / 100, 2) for x in range(40, 96, 5)]:
        s = Settings.from_env()
        s.conf_threshold = thr
        m = run_once(s, tasks)
        flag = "  <- gate" if m["accuracy"] >= base.accuracy_gate else ""
        print(f"  {thr:0.2f}     {m['accuracy']*100:5.1f}%    {m['escalation_rate']*100:5.1f}%    "
              f"{m['fireworks_tokens']:6d}{flag}")
        if m["accuracy"] >= base.accuracy_gate and (best is None or m["fireworks_tokens"] < best[1]):
            best = (thr, m["fireworks_tokens"])
    if best:
        print(f"\nBest: threshold={best[0]} clears the gate for {best[1]} Fireworks tokens.")


if __name__ == "__main__":
    main()
