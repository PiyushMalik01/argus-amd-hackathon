# Argus — Design Spec

**Date:** 2026-07-09 (revised) · **Deadline: July 11, 15:00 UTC (~48h left)**
**Hackathon:** AMD Developer Hackathon: ACT II (lablab.ai)
**Target:** Track 3 "Unicorn" (main prize) + **$6,000 "Best use of Gemma"** bonus. Optional secondary: Track 1 leaderboard reusing the core router.

### Confirmed resources & hard constraints (as of 2026-07-09)
- **AMD Developer Cloud:** team-1216 (2 members). Env: **ROCm 7.2 + vLLM 0.16.0 + PyTorch 2.9** (Jupyter notebook). Alt image: Unsloth + llama.cpp (fast LoRA).
- **GPU quota: 8 GPU-hours per 24h** (~16h total before deadline). **Discipline: all non-GPU code (stream, controller, dashboard, cost math) is built/tested with GPU OFF; GPU is spun only for Gemma inference/fine-tune sessions.**
- **Fireworks:** $50 credit (escalation tier).
- **Team:** piyushmalik987, arpit13walia.

### Re-scope for 48h (overrides §3/§4/§8/§10 where noted)
- Triage tier = **prompt-based Gemma first** (guaranteed working); Unsloth LoRA fine-tune is an **upgrade only if ahead of schedule**.
- Ladder shortened to **local Gemma (1B + 4B) + Gemma-on-Fireworks**; **drop the 27B tier**.
- Profiling = one throughput number + `amd-smi` co-residency screenshot (full omniperf roofline only if ahead).
- Develop the whole pipeline against a **synthetic PaySim-schema sample** (CPU) so nothing blocks on the Kaggle download; swap in real PaySim for the final run.

---

## One-liner

> **Argus** is an on-prem AI agent that runs a real LLM investigation on **100% of events** in a live transaction stream — economically viable because a fine-tuned local **Gemma** cascade on one **AMD MI300X** handles ~99.9% of events at ~$0 and escalates only the uncertain ones to a bigger local model or **Gemma-on-Fireworks**. No event ignored. No data leaves the box. And we *prove* we don't miss the real ones.

---

## 1. Problem & motivation

A failure mode repeats across security, fraud, compliance, and observability: a **firehose of events where a human-quality judgment is needed on every one**, but cloud LLM economics make "reason over all of them, 24/7" impossible — so 40–95% of events get ignored, sampled, or handled by dumb keyword rules.

Fraud/AML specifics (all cited in research thread):
- Up to **95% of AML alerts are false positives**; **$274B/yr** global compliance spend, much of it processing junk.
- LLM-judging every event on cloud APIs = **$2.6M–$85M/yr at 100M events/day** (validated against live 2026 pricing). A local tier handling 99.9% at ~$0 collapses this **100–1000×**.
- Analysts drown → alert fatigue, burnout, missed real fraud.

**The unlock ("impossible becomes possible"):** audit **100%** of transactions with LLM-grade reasoning instead of a sampled subset — because the marginal cost of the millionth judgment is ~$0.

## 2. Why an LLM (and why now) — the defensibility answer

Argus is **not** a replacement fraud *detector* (XGBoost is fine at scoring). Argus is the **reasoning + triage layer** on top that was previously too expensive to run on every event:
1. **Human-readable rationale + recommended action** per flagged case → kills the false-positive review burden that classic scorers create.
2. **Zero-shot generalization** to novel fraud patterns via the escalation tier's reasoning (no retrain needed).
3. **Domain-agnostic engine** — the same system watches logs or security alerts by config; fraud is the beachhead, not the ceiling.
An existing detector's score can even be ingested as one input feature.

## 3. Scope (hackathon) — what we build, ruthlessly

**In scope:**
- A stream replayer over **PaySim** (public, labeled, time-stepped) that emits events at accelerated real-time.
- A **multi-tier Gemma cascade** (see §4) that judges every event, escalating only the uncertain.
- The **recall-safe constrained controller** (§5) — our core differentiator.
- A **live dashboard** (§6) with the money-shot wow moment.
- Containerized deployment on **AMD Developer Cloud (MI300X) + ROCm + vLLM**.
- **Profiler evidence** (omniperf roofline / rocprof) proving the workload is AMD-native.

**Out of scope (YAGNI):** multi-tenant SaaS, auth, real bank integrations, alerting integrations (PagerDuty etc.), a second domain in the demo, training a fraud detector from scratch, historical analytics beyond the live run.

## 4. Architecture — the escalation ladder

Every event flows top-down; it stops at the first tier that is confident enough. Higher tiers cost more (tokens / latency); most events never reach them.

| Tier | Mechanism | Model | Cost |
|---|---|---|---|
| **0 — Cache** | Feature-embedding near-duplicate match against recently-judged events → reuse verdict | none | **0 tokens** |
| **1 — Triage** | Fine-tuned tiny Gemma classifies benign vs suspicious + calibrated confidence | **Gemma 1B (LoRA fine-tuned)** | local = **~$0** |
| **2 — Investigate** | Agent pulls context (account history, related txns), reasons, emits verdict + rationale + action | **Gemma 4B / 12B** local | local = **~$0** |
| **3 — Deep reason** | Hardest / most uncertain cases → big-brain reasoning | **Gemma 27B local OR Gemma-on-Fireworks (remote)** | minimized remote tokens |

**Cross-cutting engines:**
- **Recall-safe controller** (§5) sets the escalation threshold between every tier.
- **Calibrated uncertainty** — escalation trigger from logprob entropy + light self-consistency (2-sample) on borderline cases. Cite: semantic entropy (Nature 2024), AutoMix, Speculative Cascades (Google, ICLR 2025).
- **Prompt compression** (LLMLingua-2) on escalated remote prompts to shrink billable input.

**Why MI300X is load-bearing (honest framing):** the whole Gemma ladder (1B+4B+12B+27B ≈ ~110GB fp16 + KV cache) stays **co-resident and warm on one 192GB card** → zero cold-start when routing between tiers, plus high-batch throughput to absorb the stream. We pitch 192GB as **consolidation/headroom** (whole cascade + big escalation model + thousands of concurrent streams on one card), **not** as "impossible without it" for tiny models — overclaiming gets caught by AMD judges.

## 5. The recall-safe constrained controller (core differentiator)

Naive cascades quietly drop real needles: a tiny model can *confidently* misjudge a rare fraud, and cascade recall is capped by the cheapest tier. Most teams hand-wave this. We make it the centerpiece.

**Reframe the optimization:** minimize escalation cost **subject to detection recall ≥ target τ** (not accuracy). Recall is the constraint; cost is the objective.

**Mechanism:**
- Interleave a small **labeled "canary" set** of known frauds into the live stream.
- A **PID / Lagrangian-dual controller** monitors rolling recall on canaries.
- If recall < τ → **lower** the escalation confidence threshold (escalate more → catch more → cost up).
- If recall comfortably > τ → **raise** the threshold (escalate less → save cost).
- Result: the system **rides the recall constraint** at minimum cost, and we **display measured recall live**.

Cite for principled framing: OmniRouter (KDD 2025), HybridFlow (threshold-as-primal-dual), PILOT (bandit under budget).

**This is the integrity moat:** a live **recall gauge pinned at target** next to the collapsing cost counter is something a vibe-coded entry cannot fake.

## 6. Demo script & wow moment (the highest-scoring artifact)

~90-second core, inside a ≤5-min video:
1. **Hook (first 8s, a number):** "Investigating every alert with an LLM costs banks up to **$85M a year**. So they check ~2%. Here's how we check **100%** for the price of electricity."
2. Live stream scrolls; per-event verdicts appear in real time; most are instant **Tier-0/1 benign**.
3. **Money shot:** a **$2,000 account-draining fraud** hidden in the flow → Argus escalates it, a Gemma agent writes the rationale + recommended action → caught in ~40ms for **$0.0004**, while a ghosted "cloud tab" would've cost **$47** and never looked.
4. **Integrity beat:** the **recall gauge holds at 99%** while the **cost counter** stays near zero and the **escalation rate** reads ~0.1%.
5. **AMD beat:** flash the `amd-smi` view — whole Gemma ladder co-resident on one MI300X — and the **omniperf roofline** showing we're bandwidth-bound (genuinely hardware-native).
6. Close on the delta: "$85M → near zero. Audit everything."

De-risk: pre-record the live run as fallback; hardcode nothing that changes the measured numbers, but cache API responses and script the happy path.

## 7. Deliverables (lablab rules — all required)

- Containerized app (Docker) running on AMD Developer Cloud / MI300X.
- Public **GitHub repo**.
- **Demo video** (MP4, ≤5 min) — human voiceover, front-loaded number, one wow moment.
- **Pitch deck** (PDF) mapped explicitly to the four rubric criteria.
- Working **demo URL** (the live dashboard).

## 8. Tech stack

- **Serving:** vLLM on ROCm (MI300X), Gemma 1B/4B/12B/27B; AITER / CK FlashAttention / FP8 KV cache for the AMD-native perf story.
- **Fine-tune:** LoRA on Gemma-1B over PaySim labels (reasoning-light triage classifier).
- **Escalation cloud tier:** Gemma via **Fireworks API**.
- **Cache:** embedding-based near-duplicate store (FAISS).
- **Compression:** LLMLingua-2 on remote prompts.
- **Controller:** small PID/Lagrangian loop (~50–100 lines).
- **Dashboard:** lightweight web UI (streaming updates) — deliberately **not** the default purple-gradient AI look.
- **Profiling:** rocprof / omniperf roofline.
- **Data:** PaySim (Kaggle `ealaxi/paysim1`); ULB (`mlg-ulb/creditcardfraud`) only for the headline imbalance stat.

## 9. Risks & honest mitigations

| Risk | Mitigation |
|---|---|
| Tiny Gemma can't reason | Keep Tier-1 job = narrow classification; **fine-tune** it; reasoning happens at Tier 2/3. |
| Rare-event recall (false negatives) | The recall-safe controller + **measured recall on canaries** shown live. Escalate-when-unsure policy. |
| Cost inversion (protecting recall raises escalation) | Show the tradeoff explicitly; tune τ to a defensible operating point; report both recall and cost. |
| "Why LLM not XGBoost" | Position as reasoning/triage layer producing rationale + action + novel-pattern generalization (§2). |
| 192GB overclaim | Frame as consolidation/headroom, not necessity (§4). |
| ROCm/MI300X setup friction | Use AMD's published Gemma-3-on-vLLM guide; validate serving Day 1. |
| Live demo failure | Pre-recorded fallback; scripted happy path. |

## 10. 48-hour battle plan (revised 2026-07-09)

**GPU-hour budget (~16h total):** ~2h serving bring-up · ~1h throughput/`amd-smi` capture · ~3–4h optional LoRA · rest reserved for the final demo run + buffer. Everything else is CPU/off-GPU.

**Parallelization (2 people):**
- **Piyush** — GPU/model track: bring up vLLM+Gemma in the notebook, wire the LLM client, Fireworks escalation, capture the AMD-native evidence, run the final demo.
- **Arpit** — app/product track: run the CPU pieces (stream, controller, dashboard), pitch deck, demo video.
- **Claude** — writes the code for both tracks; hands each person exact commands.

**Day 1 (July 9 → 10):**
1. *(CPU, no GPU)* Repo skeleton, config, event schema, **synthetic PaySim generator**, **stream replayer**, **cost model**, **LLM-client abstraction** (local vLLM ↔ Fireworks), **cascade orchestrator**, **recall-safe controller**. Unit-testable on CPU with a mock model.
2. *(GPU session ~2h)* Serve **Gemma via vLLM** on MI300X (OpenAI-compatible); confirm the client hits it; validate Fireworks Gemma call. Capture throughput + `amd-smi` co-residency.
3. *(CPU)* **Dashboard** (streaming UI: verdict feed, cost counter, recall gauge, escalation rate) against the mock, then the real endpoint.

**Day 2 (July 10 → 11 AM):**
4. Swap in **real PaySim**; tune triage prompts + escalation threshold; verify **measured recall** on held-out frauds; script the **money-shot** injection.
5. *(optional, if ahead)* Unsloth **LoRA** fine-tune of Gemma-1B triage; AITER/FP8 before/after.
6. **Containerize**; finalize **repo README** ("Why MI300X" + real numbers); **record ≤5-min video**; build **pitch deck** mapped to the 4 rubric criteria.
7. Submit on lablab **before July 11 15:00 UTC** (buffer ≥2h).

**Cut line (if behind):** ship #1–4 + dashboard + video/deck. Drop LoRA, AITER/FP8, roofline, Track-1 secondary.

**(Optional) Track 1:** adapt the router core to Track 1's harness — only post-submission-safe.

## 11. Success criteria

- Argus judges a live PaySim stream end-to-end, escalating ~0.1–1% of events.
- **Measured recall ≥ target** on held-out labeled frauds, shown live.
- Demonstrated **cost delta** vs all-cloud baseline (real numbers, not hand-waved).
- AMD-native evidence (roofline + co-resident cascade) in the submission.
- All five lablab deliverables complete before July 11, 15:00 UTC.
- Gemma used across ≥3 tiers → credible "Best use of Gemma."

---

## Appendix: prize coverage

- **Track 3 Unicorn** — judged on Application of Tech / Business Value / Originality / Presentation. Argus fits all four.
- **$6K Gemma bonus** — Gemma at every tier (fine-tuned local ladder + Gemma-on-Fireworks).
- **Track 1 (optional)** — the router core is exactly Track 1's ask; reuse if time permits.
