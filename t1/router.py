"""The routing decision — local-first, escalate only the uncertain, minimize tokens."""
from __future__ import annotations

from .confidence import majority_vote
from .types import Result, Task

# Local model: encourage a clean final answer so self-consistency is measurable.
SOLVE_SYSTEM = (
    "Solve the task. Think briefly if needed, then end with a line "
    "'Answer: <final answer>' containing only the answer."
)
# Fireworks: squeeze tokens and match a strict grader — a single short value.
CONCISE_SYSTEM = (
    "Output ONLY the final answer as a single short value — no units, no extra "
    "words, no punctuation, no explanation. Example: for 'What is 2+2?' output '4'."
)


class Router:
    def __init__(self, local, fireworks, settings):
        self.local = local          # may be None -> escalate everything
        self.fw = fireworks
        self.s = settings

    def route(self, task: Task) -> Result:
        max_tokens = self.s.max_tokens_for(task.category)
        agreement = 0.0

        # 1) Local self-consistency (free) — only if a local model is available.
        if self.local is not None:
            samples = self.local.generate(
                task.prompt, system=SOLVE_SYSTEM,
                n=self.s.conf_samples, temperature=self.s.conf_temperature,
            )
            _, agreement, rep = majority_vote(samples)
            if agreement >= self.s.conf_threshold:
                return Result(id=task.id, answer=rep, tier="local",
                              fireworks_tokens=0, confidence=agreement, model="local")

        # 2) Escalate: one concise Fireworks call with a category-tuned output cap.
        model = self.s.ladder[0]
        g = self.fw.generate(task.prompt, system=CONCISE_SYSTEM, max_tokens=max_tokens,
                             model=model, reasoning_effort=self.s.reasoning_effort)
        answer, tokens = g.text, g.total_tokens

        # 3) Optional second tier if the first returns nothing (off by default).
        if self.s.second_tier and len(self.s.ladder) > 1 and not answer.strip():
            model = self.s.ladder[1]
            g2 = self.fw.generate(task.prompt, system=CONCISE_SYSTEM, max_tokens=max_tokens,
                                  model=model, reasoning_effort=self.s.reasoning_effort)
            answer, tokens = g2.text, tokens + g2.total_tokens

        return Result(id=task.id, answer=answer, tier="fireworks",
                      fireworks_tokens=tokens, confidence=agreement, model=model)
