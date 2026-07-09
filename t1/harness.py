"""I/O harness for the Track 1 scoring container.

Contract (from the challenge / reference submissions):
  * read tasks from  /input/tasks.json
  * write answers to /output/results.json
  * env provided by the harness: FIREWORKS_BASE_URL, FIREWORKS_API_KEY, ALLOWED_MODELS

Parsing is intentionally defensive (accepts several common field names and
container shapes) so a small schema difference does not disqualify the run.
Confirm the exact schema against the official sample and tighten if needed.

    # container (scored):
    python -m t1.harness            # uses /input/tasks.json -> /output/results.json
    # dev:
    python -m t1.harness --tasks tasks.jsonl --out answers.json
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .agent import Agent
from .types import Result, Task

DEFAULT_IN = os.getenv("T1_INPUT", "/input/tasks.json")
DEFAULT_OUT = os.getenv("T1_OUTPUT", "/output/results.json")

_ID_KEYS = ("id", "task_id", "taskId", "index", "idx", "i")
_PROMPT_KEYS = ("prompt", "question", "input", "text", "task", "content", "query")
_CATEGORY_KEYS = ("category", "type", "kind", "task_type")
_ANSWER_KEYS = ("answer", "expected", "gold", "label", "solution")


def _first(d: dict, keys, default=None):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return default


def _coerce_tasks(raw) -> list[dict]:
    if isinstance(raw, dict):
        for k in ("tasks", "data", "items", "examples"):
            if isinstance(raw.get(k), list):
                return raw[k]
        return [raw]
    return list(raw)


def load_tasks(path: str) -> list[Task]:
    text = Path(path).read_text(encoding="utf-8").strip()
    # Try a single JSON document; fall back to JSONL.
    try:
        raw = _coerce_tasks(json.loads(text))
    except json.JSONDecodeError:
        raw = [json.loads(line) for line in text.splitlines() if line.strip()]
    tasks = []
    for i, d in enumerate(raw):
        if not isinstance(d, dict):
            d = {"prompt": str(d)}
        tasks.append(Task(
            id=str(_first(d, _ID_KEYS, i)),
            prompt=str(_first(d, _PROMPT_KEYS, "")),
            answer=_first(d, _ANSWER_KEYS),
            difficulty=str(d.get("difficulty", "med")),
            category=str(_first(d, _CATEGORY_KEYS, "")),
        ))
    return tasks


def write_results(path: str, results: list[Result]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    payload = [{"id": r.id, "answer": r.answer} for r in results]
    # Some harnesses expect a wrapper; opt in with T1_OUTPUT_WRAP=results.
    wrap = os.getenv("T1_OUTPUT_WRAP")
    out = {wrap: payload} if wrap else payload
    Path(path).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")


def run(agent: Agent, tasks: list[Task]) -> list[Result]:
    return [agent.answer(t) for t in tasks]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default=DEFAULT_IN)
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()

    tasks = load_tasks(args.tasks)
    agent = Agent(tasks=tasks)          # tasks passed so mock mode can simulate
    results = run(agent, tasks)
    write_results(args.out, results)

    escalated = sum(1 for r in results if r.tier == "fireworks")
    n = max(1, len(tasks))
    print(f"tasks={len(tasks)}  escalated={escalated} ({escalated/n*100:.1f}%)")
    print(f"FIREWORKS TOKENS (score) = {agent.fireworks_tokens}  over {agent.fireworks_calls} calls")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
