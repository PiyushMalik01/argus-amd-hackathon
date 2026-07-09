"""Argus — always-on AI fraud-stream monitoring.

A fine-tuned local Gemma cascade that runs an LLM judgment on 100% of a
transaction stream, escalating only the uncertain events to a bigger local
model or Gemma-on-Fireworks, while a recall-safe controller proves we don't
miss the real frauds.
"""

__version__ = "0.1.0"
