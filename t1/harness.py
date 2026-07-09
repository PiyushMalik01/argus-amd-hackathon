"""I/O harness: read a task set, run the agent, write answers + a score report.

Task file is JSONL, one object per line: {"id","prompt", optional "answer",
optional "difficulty","category"}. Adjust `load_tasks` to match the exact
scoring harness once its format is known.

    T1_MODE=real FIREWORKS_API_KEY=... python -m t1.harness --tasks tasks.jsonl --out answers.jsonl
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .agent import Agent
from .types import Result, Task


def load_tasks(path: str) -> list[Task]:
    tasks = []
    for i, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines()):
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        tasks.append(Task(
            id=str(d.get("id", i)),
            prompt=d["prompt"],
            answer=d.get("answer"),
            difficulty=d.get("difficulty", "med"),
            category=d.get("category", ""),
        ))
    return tasks


def write_answers(path: str, results: list[Result]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps({"id": r.id, "answer": r.answer,
                                "tier": r.tier, "fireworks_tokens": r.fireworks_tokens}) + "\n")


def run(agent: Agent, tasks: list[Task]) -> list[Result]:
    return [agent.answer(t) for t in tasks]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--out", default="answers.jsonl")
    args = ap.parse_args()

    tasks = load_tasks(args.tasks)
    agent = Agent(tasks=tasks)          # tasks passed so mock mode can simulate
    results = run(agent, tasks)
    write_answers(args.out, results)

    escalated = sum(1 for r in results if r.tier == "fireworks")
    print(f"tasks={len(tasks)}  escalated={escalated} ({escalated/len(tasks)*100:.1f}%)")
    print(f"FIREWORKS TOKENS (score) = {agent.fireworks_tokens}  over {agent.fireworks_calls} calls")


if __name__ == "__main__":
    main()
