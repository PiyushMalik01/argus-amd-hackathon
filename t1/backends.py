"""Model backends: local (free) and Fireworks (scored), plus mocks for CPU dev.

  * LocalBackend      — OpenAI-compatible local endpoint (vLLM/llama.cpp/Ollama).
                        Its tokens do NOT count toward the score.
  * FireworksBackend  — the only scored inference; accumulates Fireworks tokens.
  * Mock* backends    — simulate an imperfect local model and a stronger remote
                        one so the router/eval run on CPU with no keys.
"""
from __future__ import annotations

import hashlib
import random
from typing import Optional

from .types import Generation, Task


def _seed(text: str, salt: int = 0) -> int:
    h = hashlib.md5(f"{salt}:{text}".encode()).hexdigest()
    return int(h[:8], 16)


def _est_tokens(text: str) -> int:
    # ~4 chars per token, minimum 1.
    return max(1, len(text) // 4)


# --------------------------------------------------------------------------- #
# Real backends (OpenAI-compatible)
# --------------------------------------------------------------------------- #
class LocalBackend:
    """Local model via an OpenAI-compatible endpoint. Tokens are not scored."""

    def __init__(self, base_url: str, api_key: str, model: str):
        from openai import OpenAI
        self.model = model
        self._client = OpenAI(base_url=base_url, api_key=api_key or "EMPTY")

    def generate(self, prompt: str, system: Optional[str] = None,
                 max_tokens: int = 256, temperature: float = 0.0, n: int = 1) -> list[Generation]:
        messages = ([{"role": "system", "content": system}] if system else []) + \
                   [{"role": "user", "content": prompt}]
        resp = self._client.chat.completions.create(
            model=self.model, messages=messages, max_tokens=max_tokens,
            temperature=temperature, n=n,
        )
        out = []
        for ch in resp.choices:
            out.append(Generation(text=(ch.message.content or "").strip()))
        return out


class FireworksBackend:
    """Fireworks inference — the only tokens that count. Accumulates usage."""

    def __init__(self, base_url: str, api_key: str, ladder: list[str]):
        from openai import OpenAI
        self.ladder = ladder
        self._client = OpenAI(base_url=base_url, api_key=api_key)
        self.total_tokens = 0
        self.n_calls = 0

    def generate(self, prompt: str, system: Optional[str] = None,
                 max_tokens: int = 96, temperature: float = 0.0,
                 model: Optional[str] = None, reasoning_effort: Optional[str] = None) -> Generation:
        model = model or self.ladder[0]
        messages = ([{"role": "system", "content": system}] if system else []) + \
                   [{"role": "user", "content": prompt}]
        kw = dict(model=model, messages=messages, max_tokens=max_tokens, temperature=temperature)
        try:
            # gpt-oss reasoning models: keep reasoning minimal to save tokens.
            resp = self._client.chat.completions.create(
                extra_body={"reasoning_effort": reasoning_effort} if reasoning_effort else {}, **kw)
        except Exception:
            resp = self._client.chat.completions.create(**kw)
        u = resp.usage
        g = Generation(
            text=(resp.choices[0].message.content or "").strip(),
            prompt_tokens=getattr(u, "prompt_tokens", 0) if u else 0,
            completion_tokens=getattr(u, "completion_tokens", 0) if u else 0,
        )
        self.total_tokens += g.total_tokens
        self.n_calls += 1
        return g


# --------------------------------------------------------------------------- #
# Mock backends (CPU dev / tests)
# --------------------------------------------------------------------------- #
_P_LOCAL_CORRECT = {"easy": 0.93, "med": 0.68, "hard": 0.30}
_P_FW_CORRECT = {"easy": 0.99, "med": 0.95, "hard": 0.86}


class MockLocalBackend:
    """Simulates a small local model whose reliability drops with difficulty."""

    def __init__(self, tasks: list[Task]):
        self._by_prompt = {t.prompt: t for t in tasks}

    def _answer(self, task: Task, salt: int) -> str:
        rng = random.Random(_seed(task.prompt, salt))
        p = _P_LOCAL_CORRECT.get(task.difficulty, 0.6)
        if rng.random() < p:
            return task.answer or "unknown"
        return f"wrong-{rng.randint(1, 4)}"

    def generate(self, prompt: str, system=None, max_tokens=256, temperature=0.0, n=1) -> list[Generation]:
        task = self._by_prompt.get(prompt)
        if task is None:
            return [Generation(text="unknown") for _ in range(n)]
        # temperature 0 -> deterministic greedy; >0 -> varied samples.
        salts = [0] * n if temperature == 0 else list(range(n))
        return [Generation(text=self._answer(task, s)) for s in salts]


class MockFireworksBackend:
    """Simulates a stronger remote model and counts realistic tokens."""

    def __init__(self, tasks: list[Task], ladder: list[str]):
        self._by_prompt = {t.prompt: t for t in tasks}
        self.ladder = ladder
        self.total_tokens = 0
        self.n_calls = 0

    def generate(self, prompt: str, system=None, max_tokens=96, temperature=0.0,
                 model=None, reasoning_effort=None) -> Generation:
        model = model or self.ladder[0]
        task = self._by_prompt.get(prompt)
        rng = random.Random(_seed(prompt, 99))
        if task is not None and rng.random() < _P_FW_CORRECT.get(task.difficulty, 0.9):
            text = task.answer or "unknown"
        else:
            text = f"wrong-{rng.randint(1, 4)}"
        g = Generation(
            text=text,
            prompt_tokens=_est_tokens((system or "") + prompt),
            completion_tokens=min(max_tokens, _est_tokens(text) + 4),
        )
        self.total_tokens += g.total_tokens
        self.n_calls += 1
        return g


def build_backends(settings, tasks: Optional[list[Task]] = None):
    """Return (local_backend_or_None, fireworks_backend) per the configured mode."""
    if settings.mode == "mock":
        tasks = tasks or []
        return MockLocalBackend(tasks), MockFireworksBackend(tasks, settings.ladder)
    fw = FireworksBackend(settings.fireworks_base_url, settings.fireworks_api_key, settings.ladder)
    # local_mode "none" -> escalate everything to Fireworks (guaranteed to run).
    local = None
    if settings.local_mode == "endpoint":
        local = LocalBackend(settings.local_base_url, settings.local_api_key, settings.local_model)
    return local, fw
