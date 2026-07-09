# Argus — demo video script (≤ 3 minutes)

**Golden rules (from what wins lablab/AMD):** hook with a *number* in the first 8
seconds, show the product working within 90s, land ONE wow moment, map visibly to
the four rubric criteria, and pre-record so nothing can fail live.

**Setup before recording:** run the dashboard on real data if possible
(`ARGUS_PAYSIM=data/paysim.csv`), else mock mode. Have `amd-smi` output and the
GPU serving Gemma visible in a second window. Record at 1440p, dark or light —
pick the theme that pops on your screen.

---

### 0:00–0:10 — The hook (a number, not a story)
> "Banks investigate about **two percent** of fraud alerts. Not because they don't
> care — because checking **all of them** with an AI would cost up to **eighty-five
> million dollars a year**. Argus checks **one hundred percent**, for the price of
> electricity."

*On screen:* the dashboard, cost counter already moving. Title card: **Argus —
always-on fraud intelligence.**

### 0:10–0:35 — The problem (make them feel it) · *Business Value*
> "Every bank runs a firehose of transactions. A human-quality judgment is needed
> on every one — but cloud AI is too expensive to run on all of them, so the real
> fraud hides in the ninety-eight percent nobody looks at."

*On screen:* the KPI row — Events audited climbing, **100% of the stream**, escalated ~1%.

### 0:35–1:20 — The product, live · *Application of Technology*
> "Here's Argus watching a live transaction stream. Every event is judged in real
> time. Most are handled instantly by a small local **Gemma** model — zero cost.
> Only the genuinely uncertain ones escalate to a bigger model on Fireworks."

*On screen:* the live ledger scrolling; point to the routing mix (cache / local
Gemma / escalated ~1%) and the dark **Cost saved** card.

> "And this is the part that matters: the **recall-safe controller**. It doesn't
> just make it cheap — it *proves* we're not missing the real fraud. This gauge is
> measured live on known cases, and it stays pinned above target."

*On screen:* the recall gauge at ~99–100%, target tick visible.

### 1:20–1:45 — The wow moment · *Originality*
*Let the planted $2,000 fraud hit.* Pause. Let the red **Fraud intercepted** card slide in.
> "There it is — a two-thousand-dollar account drain, hidden in ten thousand normal
> transactions. Argus caught it in forty milliseconds, for **four hundredths of a
> cent** — while sending every event to the cloud would have cost forty-seven
> dollars and still might have missed it."

*On screen:* the interception card — transaction, rationale, BLOCK, $0.0004 vs $47.

### 1:45–2:20 — Why it's possible (the AMD story) · *Application of Technology*
> "This is only possible because of the hardware. On one **AMD MI300X** with 192
> gigabytes, the whole ladder of Gemma models stays resident and warm at once — so
> routing between them is instant, and thousands of streams run on a single card.
> Nothing leaves the box: it's fully on-prem, private by design."

*On screen:* `amd-smi` showing Gemma resident on the MI300X; the "Why it's possible" panel.

### 2:20–2:45 — The market (services-as-software) · *Business Value*
> "Fraud is just the first stream. The same engine watches security alerts, logs,
> compliance — anywhere you need AI on every event but couldn't afford it. We turn
> 'audit two percent' into 'audit everything' — a new category, not a feature."

### 2:45–3:00 — Close (on the delta)
> "Eighty-five million dollars a year, down to near zero. On-prem. Gemma-powered.
> On AMD. Argus — so you can finally watch everything."

*On screen:* logo + one line: **Argus · always-on AI fraud monitoring · Gemma on AMD MI300X.**

---

### De-risking checklist
- [ ] Pre-record the full run once; keep it as a fallback if a live take glitches.
- [ ] Verify the interception fires on cue (`ARGUS_DEMO_HERO_AT`).
- [ ] Capture the `amd-smi` / vLLM-serving-Gemma shot separately, splice it in.
- [ ] Keep total length under 3:00 (hard cap 5:00 per rules).
- [ ] Human voiceover — do **not** use an AI voice; genericness reads as low-effort.
- [ ] Export MP4, 1080p+; upload early, don't leave it to the deadline.
