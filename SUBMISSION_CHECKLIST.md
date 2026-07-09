# Argus, submission checklist (one submission, both tracks)

We enter **one** project into **Track 1** (leaderboard) and **Track 3** (Unicorn).
This is everything left to do, in order. Items marked DONE are already complete.

## Status

- [x] Track 1 agent built, tested, and containerized
- [x] Track 1 image pushed PUBLIC: `ghcr.io/piyushmalik01/argus-t1:v1` (anonymous pull verified)
- [x] Track 3 product built: engine, recall-safe controller, live dashboard
- [x] Pitch deck (`presentation/deck.html`) covering both tracks
- [x] Demo video script (`docs/DEMO_SCRIPT.md`)
- [x] GitHub repo public: `github.com/PiyushMalik01/argus-amd-hackathon`
- [ ] Real Track 3 demo run on the MI300X (real Gemma + real PaySim)
- [ ] Record the demo video, export the deck to PDF
- [ ] Fill and submit the lablab form (both tracks)

---

## Step 1, run the REAL Track 3 demo on your MI300X

Do this in the AMD Developer Cloud notebook (one GPU session, ~30-45 min).

```bash
# 1. get the code + data
git clone https://github.com/PiyushMalik01/argus-amd-hackathon argus && cd argus
python scripts/get_paysim.py            # fetches data/paysim.csv (see its output if it needs a Kaggle token)

# 2. one command: serve Gemma + launch the dashboard on real PaySim
FIREWORKS_API_KEY=fw_xxx bash scripts/run_real.sh
```

Then open the forwarded port **8080**. You will see real Gemma judging real
transactions, catching real frauds, with the recall gauge and cost counter live.

Capture for the AMD evidence:
```bash
amd-smi monitor        # screenshot: Gemma resident on the MI300X
```
Save screenshots in `docs/evidence/`.

Full detail and troubleshooting: `docs/GPU_SETUP.md`.

## Step 2, record the video and export the deck

- **Video:** follow `docs/DEMO_SCRIPT.md` (under 3 minutes, hook in the first 8
  seconds, the fraud-caught moment, the AMD `amd-smi` shot). Use your own voice,
  not an AI voice. Export MP4, 1080p+.
- **Deck:** open `presentation/deck.html` in a browser, press **Export PDF**.

## Step 3, fill the lablab submission form

**Basic Information**
- Title: `Argus: Token-Efficient AI Routing Platform`
- Short / Long description: use the text I gave you in chat (product-first).
- Categories: AI Agents, Developer Tools, Fintech / Fraud Detection, Machine Learning
- Event Tracks: **select both** Track 1 (General-Purpose AI Agent) and Track 3 (Unicorn)
- Technologies: AMD MI300X, ROCm, vLLM, Google Gemma, Fireworks AI, Python, Docker, FastAPI, gpt-oss-120b

**Later steps (assets)**
- GitHub repo: `https://github.com/PiyushMalik01/argus-amd-hackathon`
- Track 1 Docker image: `ghcr.io/piyushmalik01/argus-t1:v1`
- Demo video: your recorded MP4
- Pitch deck: the exported PDF
- Demo / cover: a screenshot of the dashboard

## Step 4, submit before the deadline

July 11, 15:00 UTC. Submit with at least a couple of hours to spare.

---

## After the event
- Rotate the Fireworks API key you shared in chat.
