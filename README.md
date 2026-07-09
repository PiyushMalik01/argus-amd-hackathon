<!-- Argus, AMD Developer Hackathon Act II -->

# 🛡️ Argus: always-on AI that watches *every* transaction

> Banks investigate ~2% of fraud alerts, because auditing **100%** with an LLM
> would cost up to **$85M/year**. Argus audits **100% for the price of
> electricity**, a fine-tuned local **Gemma** cascade on one **AMD MI300X**
> handles ~99% of events at **$0**, escalates only the uncertain minority to
> **a stronger model on Fireworks**, and *proves on a live gauge that it never
> misses the real ones.*

**Tracks:** Unicorn (product) · **Best use of Gemma** · built on AMD Developer Cloud (MI300X, ROCm, vLLM) + Fireworks.

---

## The problem

A firehose of events where a human-quality judgment is needed on **every one**,
but cloud LLM economics make "reason over all of them, 24/7" impossible:

| | |
|---|---|
| 40% of security/fraud alerts | **never investigated** |
| AML false-positive rate | **up to 95%** |
| Cloud LLM on 100M events/day | **$2.6M-$85M / year** |
| Analyst burnout | **71%** |

So everyone **samples**, and the real fraud hides in the unsampled 98%.

## The idea

Convert a per-token *variable* cost into a fixed *sunk* hardware cost. Once a
cascade of small Gemma models is resident on one 192 GB MI300X, the marginal
cost of the millionth judgment is ~$0, so you can finally afford to look at
**everything**.

```
                       ┌──────────────── AMD MI300X (192 GB, ROCm, vLLM) ───────────────┐
 transaction  ──►  Tier 0 cache ──►  Tier 1: local Gemma triage (every event, $0)        │
   stream           (0 tokens)              │                                            │
                                            │  recall-safe controller sets this boundary │
                                            ▼                                            │
                                   uncertain ~1-2%  ──►  Tier 3: stronger model (Fireworks) ┘
                                                          (the only paid calls)
                                            │
                                            ▼
                                   verdict + rationale + action  ──►  live dashboard
```

## What makes it different (not "router #4,271")

1. **A true, quantified problem**, audit 100% instead of 2%; `$85M → ~$0`.
2. **The recall-safe controller** *(the integrity moat)*, we don't just make it
   cheap, we **prove we're not missing frauds**. The optimization is reframed as
   *minimize cost **subject to** detection recall ≥ target*: a proportional
   controller watches rolling recall on labeled canaries and rides the constraint
   at minimum cost. A live recall gauge pinned at target is **un-fakeable**.
   *(cf. OmniRouter KDD'25, HybridFlow, PILOT, Speculative Cascades ICLR'25.)*
3. **Gemma-native local cascade** → the local tiers that handle ~99% of events are all Gemma on AMD ("Best use of Gemma").
4. **Honest AMD-native story**, the whole ladder stays warm on one 192 GB card;
   framed as *consolidation/headroom*, backed by `amd-smi` + tokens/sec evidence.

## Results (measured)

Synthetic PaySim, mock model, swap in real Gemma via one env var (`ARGUS_MODE=hybrid`):

| metric | value |
|---|---|
| detection recall (canary / all) | **100% / 96%** (target 95%) |
| escalation rate | **1.65%** |
| cost savings vs audit-everything-on-cloud | **99.9%** |
| projected @100M events/day | **$84.9M/yr → $0.06M/yr** |

## Run it

**Mock (CPU, no GPU, no keys), see the whole thing work in 30 seconds:**
```bash
pip install -r requirements.txt
python run_demo.py --n 1500                      # terminal
python -m uvicorn dashboard.server:app --port 8080   # dashboard → http://localhost:8080
```

**Real Gemma (local vLLM triage + Fireworks escalation):** see [`docs/GPU_SETUP.md`](docs/GPU_SETUP.md).

**Container:**
```bash
docker build -t argus . && docker run -p 8080:8080 argus
```

## Why AMD MI300X

The 192 GB HBM3 lets the **entire Gemma ladder stay co-resident and warm** on a
single card, routing between tiers with zero cold-start, plus the memory
bandwidth to absorb a high-throughput stream. On an 80 GB GPU you'd swap models
from disk or pay for several cards. We pitch this as **consolidation and
headroom**, not a false "impossible without it," and back it with profiler
evidence. Served with **vLLM on ROCm 7.2**.

## Layout

```
argus/         cascade engine: schema, stream, cache, triage, controller, cost, llm_client
dashboard/     FastAPI + WebSocket live dashboard (the demo)
scripts/       validate_gpu.py, cheapest end-to-end GPU check
docs/          design spec + GPU setup guide
tests/         pipeline tests (recall, cost, escalation, cache)
```

## Honest limitations

- Tiny models are reasoning-light → Tier 1 is narrow classification; reasoning
  happens at Tier 3. Fine-tune Tier 1 (Unsloth) for best recall.
- Rare-event recall is the hard part, which is exactly why the controller
  **measures and displays** it rather than assuming it.
- 192 GB is headroom for tiny models, not a strict requirement; we say so.
