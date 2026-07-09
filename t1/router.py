"""The routing decision — local-first, escalate only the uncertain, minimize tokens."""
from __future__ import annotations

from .confidence import majority_vote
from .types import Result, Task

# Local model: encourage a clean final answer so self-consistency is measurable.
SOLVE_SYSTEM = (
    "Solve the task. Think briefly if needed, then end with a line "
    "'Answer: <final answer>' containing only the answer."
)
# Fireworks: squeeze tokens — only the final answer, no reasoning.
CONCISE_SYSTEM = "Give only the final answer. No explanation, no preamble."


class Router:
    def __init__(self, local, fireworks, settings):
        self.local = local
        self.fw = fireworks
        self.s = settings

    def route(self, task: Task) -> Result:
        # 1) Local self-consistency (free).
        samples = self.local.generate(
            task.prompt, system=SOLVE_SYSTEM,
            n=self.s.conf_samples, temperature=self.s.conf_temperature,
        )
        _, agreement, rep = majority_vote(samples)

        # 2) Confident enough -> answer locally, 0 Fireworks tokens.
        if agreement >= self.s.conf_threshold:
            return Result(id=task.id, answer=rep, tier="local",
                          fireworks_tokens=0, confidence=agreement, model="local")

        # 3) Escalate: one concise Fireworks call with a tight output cap.
        model = self.s.ladder[0]
        g = self.fw.generate(task.prompt, system=CONCISE_SYSTEM,
                             max_tokens=self.s.escalate_max_tokens, model=model)
        answer, tokens = g.text, g.total_tokens

        # 4) Optional second tier for the hardest tasks (off by default — costs tokens).
        if self.s.second_tier and len(self.s.ladder) > 1 and not answer.strip():
            model = self.s.ladder[1]
            g2 = self.fw.generate(task.prompt, system=CONCISE_SYSTEM,
                                  max_tokens=self.s.escalate_max_tokens, model=model)
            answer, tokens = g2.text, tokens + g2.total_tokens

        return Result(id=task.id, answer=answer, tier="fireworks",
                      fireworks_tokens=tokens, confidence=agreement, model=model)
