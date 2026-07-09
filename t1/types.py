"""Shared data types for the T1 agent."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class Task:
    id: str
    prompt: str
    answer: Optional[str] = None      # reference answer (eval only; never seen by the agent)
    difficulty: str = "med"           # easy | med | hard (eval/simulation only)
    category: str = ""


@dataclass
class Generation:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass
class Result:
    id: str
    answer: str
    tier: str                         # "local" | "fireworks"
    fireworks_tokens: int
    confidence: float
    model: str = ""
