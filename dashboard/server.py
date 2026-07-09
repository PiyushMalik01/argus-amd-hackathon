"""Argus live dashboard — FastAPI + WebSocket.

Runs the cascade over a paced stream in a background thread and pushes one
message per event to the browser. Works in mock mode (CPU, no GPU) and in
hybrid mode (local Gemma + Fireworks) with no code change.

    python -m uvicorn dashboard.server:app --host 0.0.0.0 --port 8080
    # then open http://localhost:8080
"""
from __future__ import annotations

import asyncio
import json
import os
import queue
import threading
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

from argus.cache import FeatureCache
from argus.cascade import Cascade
from argus.config import Settings
from argus.controller import RecallSafeController
from argus.cost import CostTracker
from argus.datagen import generate
from argus.llm_client import build_clients
from argus.schema import CASH_OUT, Event
from argus.stream import load_paysim_csv, with_canaries

app = FastAPI(title="Argus")
_HTML = (Path(__file__).parent / "index.html").read_text(encoding="utf-8")

# Demo tunables (env-overridable).
N = int(os.getenv("ARGUS_DEMO_N", "1500"))
EPS = float(os.getenv("ARGUS_DEMO_EPS", "25"))       # events/sec for a watchable feed
HERO_AT = int(os.getenv("ARGUS_DEMO_HERO_AT", "600"))  # inject the money-shot here
PAYSIM = os.getenv("ARGUS_PAYSIM", "")


def _hero_event(event_id: int) -> Event:
    """The scripted money-shot: a $2,000 account-drain into a mule."""
    return Event(
        event_id=event_id, step=1, type=CASH_OUT, amount=2000.00,
        name_orig="C1900366749", oldbalance_orig=2000.00, newbalance_orig=0.0,
        name_dest="C2050550915", oldbalance_dest=0.0, newbalance_dest=0.0,
        is_fraud=True,
    )


def _base_stream():
    if PAYSIM and Path(PAYSIM).exists():
        return load_paysim_csv(PAYSIM, limit=N)
    return generate(N, fraud_rate=0.008)


def _run(q: "queue.Queue", stop: threading.Event):
    settings = Settings.from_env()
    triage_client, escalate_client = build_clients(settings)
    controller = RecallSafeController(
        recall_target=settings.recall_target,
        init_threshold=settings.init_escalate_threshold,
        kp=settings.controller_kp,
        window=settings.controller_window,
    )
    cost = CostTracker(baseline_model=settings.baseline_model)
    cache = FeatureCache(enabled=settings.cache_enabled)
    cascade = Cascade(triage_client, escalate_client, controller, cost, cache)

    import time
    caught = total_fraud = 0
    hero_shown = False
    delay = 1.0 / EPS if EPS > 0 else 0.0
    # Real data has genuine labeled frauds, so the money-shot is a REAL caught
    # fraud, not an injected one. Only the synthetic demo injects a scripted event.
    use_synthetic = not (PAYSIM and Path(PAYSIM).exists())

    for i, ev in enumerate(with_canaries(_base_stream(), every=40)):
        if stop.is_set():
            break
        if use_synthetic and i == HERO_AT and not hero_shown:
            hero = _hero_event(event_id=999_000 + i)
            v = cascade.process(hero)
            hero_shown = True
            q.put(_msg(hero, v, cost, controller, caught + (v.label == "fraud"),
                       total_fraud + 1, hero=True))
        v = cascade.process(ev)
        is_hero = False
        if ev.is_fraud:
            total_fraud += 1
            if v.label == "fraud":
                caught += 1
                if not use_synthetic and not hero_shown:   # first real caught fraud
                    is_hero = hero_shown = True
        q.put(_msg(ev, v, cost, controller, caught, total_fraud, hero=is_hero))
        if delay:
            time.sleep(delay)
    q.put({"type": "done"})


def _msg(ev, v, cost: CostTracker, ctrl: RecallSafeController,
         caught, total_fraud, hero=False) -> dict:
    c = cost.snapshot()
    s = ctrl.snapshot()
    ann = cost.project_annual(events_per_day=100_000_000)
    return {
        "type": "event",
        "hero": hero,
        "event": {
            "id": ev.event_id, "type": ev.type, "amount": ev.amount,
            "is_fraud": ev.is_fraud, "is_canary": ev.is_canary,
        },
        "verdict": {
            "label": v.label, "tier": v.tier, "escalated": v.escalated,
            "p_fraud": round(v.p_fraud, 3), "from_cache": v.from_cache,
            "action": v.recommended_action, "rationale": v.rationale,
        },
        "metrics": {
            "n_events": c["n_events"],
            "escalation_rate": c["escalation_rate"],
            "cache_hit_rate": c["cache_hit_rate"],
            "baseline_cost": c["baseline_cost"],
            "actual_cost": c["actual_cost"],
            "savings_pct": c["savings_pct"],
            "recall": s["measured_recall"],
            "recall_target": s["recall_target"],
            "threshold": s["threshold"],
            "annual_baseline": ann["baseline"],
            "annual_actual": ann["actual"],
            "caught": caught, "total_fraud": total_fraud,
        },
    }


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return _HTML


@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    q: "queue.Queue" = queue.Queue()
    stop = threading.Event()
    threading.Thread(target=_run, args=(q, stop), daemon=True).start()
    try:
        while True:
            try:
                msg = q.get_nowait()
            except queue.Empty:
                await asyncio.sleep(0.02)
                continue
            await sock.send_text(json.dumps(msg))
            if msg.get("type") == "done":
                break
    except WebSocketDisconnect:
        pass
    finally:
        stop.set()
