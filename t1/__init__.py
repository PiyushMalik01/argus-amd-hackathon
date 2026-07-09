"""Argus-T1 — Hybrid Token-Efficient Routing Agent (AMD Hackathon Track 1).

Completes a fixed set of tasks using the fewest Fireworks tokens possible while
staying above the accuracy gate. Strategy:

  * A local model answers every task and, using FREE local self-consistency,
    decides whether it is confident.
  * Confident tasks are returned from the local answer  -> 0 Fireworks tokens.
  * Only uncertain tasks escalate to Fireworks, in a single concise call with a
    tight output cap  -> minimal Fireworks tokens.

Because only inference through FIREWORKS_BASE_URL is scored, all reasoning,
sampling, and verification happen locally where they are free.
"""

__version__ = "0.1.0"
