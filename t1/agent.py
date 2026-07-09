"""Agent facade: answer(task) -> Result, tracking total Fireworks tokens."""
from __future__ import annotations

from typing import Optional

from .backends import build_backends
from .config import Settings
from .router import Router
from .types import Result, Task


class Agent:
    def __init__(self, settings: Optional[Settings] = None, tasks: Optional[list[Task]] = None):
        self.settings = settings or Settings.from_env()
        local, fw = build_backends(self.settings, tasks or [])
        self._fw = fw
        self.router = Router(local, fw, self.settings)

    def answer(self, task: Task) -> Result:
        return self.router.route(task)

    @property
    def fireworks_tokens(self) -> int:
        return getattr(self._fw, "total_tokens", 0)

    @property
    def fireworks_calls(self) -> int:
        return getattr(self._fw, "n_calls", 0)
