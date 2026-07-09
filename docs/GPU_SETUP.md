# GPU bring-up — serve Gemma on the AMD MI300X notebook

**Goal:** turn on real Gemma with the fewest GPU-minutes. Everything here is
copy-paste. Do it in ONE focused session; the app + dashboard already work, so
this is only about pointing them at real models.

> ⏱️ **Quota discipline (8h/24h):** don't start the GPU box until you're ready to
> run these steps top-to-bottom. Target: **< 45 min** for validation.

---

## 0. What we're wiring

- **Tier 1 (triage, every event):** small **local Gemma** served by vLLM on the MI300X → 0 remote tokens.
- **Tier 3 (escalate, the uncertain ~1–2%):** **Gemma on Fireworks** → the only paid calls.

This is `ARGUS_MODE=hybrid`.

---

## 1. Serve local Gemma with vLLM (terminal in Jupyter)

Open a terminal in the notebook and run:

```bash
vllm serve google/gemma-3-4b-it \
  --host 0.0.0.0 --port 8000 \
  --gpu-memory-utilization 0.9 \
  --max-model-len 4096 \
  --dtype auto
```

Wait for `Application startup complete` / `Uvicorn running on ...:8000`.

- **Even-cheaper story (optional):** swap `gemma-3-4b-it` → `gemma-3-1b-it`. Smaller,
  faster, stronger "tiny local model" narrative — but validate recall (§4) before trusting it.
- **AMD-native perf flags (optional, only if ahead):**
  `VLLM_ROCM_USE_AITER=1 VLLM_USE_TRITON_FLASH_ATTN=0` before `vllm serve` to force the
  AITER + CK FlashAttention paths; capture tokens/sec before/after for the deck.

## 2. Get the code + deps (second terminal)

```bash
git clone <your-repo-url> argus && cd argus
pip install -r requirements.txt
export ARGUS_MODE=hybrid
export ARGUS_LOCAL_BASE_URL=http://localhost:8000/v1
export ARGUS_LOCAL_MODEL=google/gemma-3-4b-it
export FIREWORKS_API_KEY=<your-key>
export FIREWORKS_MODEL=accounts/fireworks/models/gemma-3-27b-it
```

## 3. Validate both endpoints (cheap — 2 calls)

```bash
python scripts/validate_gpu.py
```

Expect: a triage score for a benign event, and a `fraud / BLOCK` verdict with a
rationale + real token counts for a fraud event. If this prints clean JSON, the
whole pipeline is live.

## 4. Measure recall + tune on real data

```bash
python run_demo.py --paysim data/paysim.csv --n 5000
```

Watch **recall (canary)** and **recall (all fraud)**. If recall sits below target,
the controller will lower the threshold automatically; if escalation climbs too
high, raise `ARGUS_RECALL_TARGET` trade-off or improve the triage prompt.
Record the final numbers — they go straight into the deck.

## 5. Run the dashboard for the demo

```bash
ARGUS_PAYSIM=data/paysim.csv python -m uvicorn dashboard.server:app --host 0.0.0.0 --port 8080
```

Open the forwarded port. This is what you screen-record for the video.

## 6. Capture the AMD-native evidence (2 min)

```bash
amd-smi monitor           # screenshot: Gemma resident on the MI300X
amd-smi static | head -40 # 192 GB HBM, MI300X confirmed
```

Drop these screenshots in `docs/evidence/`. One clean `amd-smi` shot + the
tokens/sec number from §1 is enough for the "we actually used the hardware" story.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| vLLM OOM | lower `--gpu-memory-utilization` to 0.8 or `--max-model-len 2048` |
| Gemma model not found | check exact HF id; you may need `huggingface-cli login` for gated Gemma |
| Fireworks 404 | verify `FIREWORKS_MODEL` exists in your account's model list |
| Triage returns 0.5 always | model isn't emitting JSON — shorten prompt / lower temperature (already 0) |
| Empty rationale | raise escalate `max_tokens` (in `llm_client.OpenAICompatClient.investigate`) |
