"""Argus terminal demo — runs the full cascade over a paced event stream.

CPU/mock (no GPU, no keys):
    python run_demo.py --n 1000

Real Gemma (local vLLM triage + Fireworks escalation):
    ARGUS_MODE=hybrid FIREWORKS_API_KEY=... python run_demo.py --paysim data/paysim.csv

This is the engine behind the web dashboard; it also stands alone as a proof the
whole pipeline works end-to-end.
"""
from __future__ import annotations

import argparse

from rich.console import Console
from rich.live import Live
from rich.table import Table

from argus.cache import FeatureCache
from argus.cascade import Cascade
from argus.config import Settings
from argus.controller import RecallSafeController
from argus.cost import CostTracker
from argus.datagen import generate
from argus.llm_client import build_clients
from argus.stream import load_paysim_csv, pace, with_canaries

console = Console()


def build_stream(args):
    if args.paysim:
        base = load_paysim_csv(args.paysim, limit=args.n)
    else:
        base = generate(args.n, fraud_rate=args.fraud_rate)
    return pace(with_canaries(base, every=args.canary_every), eps=args.eps)


def metrics_table(cost: CostTracker, ctrl: RecallSafeController, caught, total_fraud) -> Table:
    t = Table(title="Argus — live", expand=True)
    t.add_column("metric"); t.add_column("value", justify="right")
    c = cost.snapshot(); s = ctrl.snapshot()
    recall_live = (caught / total_fraud) if total_fraud else 1.0
    t.add_row("events judged", str(c["n_events"]))
    t.add_row("escalated", f"{c['n_escalated']} ({c['escalation_rate']*100:.2f}%)")
    t.add_row("cache hit rate", f"{c['cache_hit_rate']*100:.1f}%")
    t.add_row("recall (canary)", f"{s['measured_recall']*100:.1f}%  target {s['recall_target']*100:.0f}%")
    t.add_row("recall (all fraud)", f"{recall_live*100:.1f}%")
    t.add_row("escalate threshold", f"{s['threshold']:.3f}")
    t.add_row("[bold]baseline cost[/]", f"${c['baseline_cost']:.4f}")
    t.add_row("[bold green]argus cost[/]", f"${c['actual_cost']:.6f}")
    t.add_row("[bold green]savings[/]", f"${c['savings']:.4f}  ({c['savings_pct']:.2f}%)")
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--paysim", type=str, default=None, help="path to PaySim CSV")
    ap.add_argument("--fraud-rate", type=float, default=0.008)
    ap.add_argument("--canary-every", type=int, default=40)
    ap.add_argument("--eps", type=float, default=0.0, help="events/sec (0 = max speed)")
    args = ap.parse_args()

    settings = Settings.from_env()
    console.print(f"[bold]Argus[/] mode=[cyan]{settings.mode}[/] baseline=[cyan]{settings.baseline_model}[/]")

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

    caught = total_fraud = 0
    with Live(console=console, refresh_per_second=8) as live:
        for ev in build_stream(args):
            v = cascade.process(ev)
            if ev.is_fraud:
                total_fraud += 1
                if v.label == "fraud":
                    caught += 1
                    if not ev.is_canary:
                        console.log(
                            f"[bold red]FRAUD CAUGHT[/] #{ev.event_id} "
                            f"${ev.amount:,.2f} -> {v.recommended_action} (tier {v.tier})"
                        )
            live.update(metrics_table(cost, controller, caught, total_fraud))

    console.print(metrics_table(cost, controller, caught, total_fraud))
    ann = cost.project_annual(events_per_day=100_000_000)
    console.print(
        f"\n[bold]At 100M events/day:[/] cloud-audit-everything = "
        f"[red]${ann['baseline']/1e6:,.1f}M/yr[/]  ->  Argus = "
        f"[green]${ann['actual']/1e6:,.2f}M/yr[/]"
    )


if __name__ == "__main__":
    main()
