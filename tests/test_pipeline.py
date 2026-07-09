"""Smoke + behavior tests for the CPU pipeline (mock model, synthetic data)."""
from argus.cache import FeatureCache
from argus.cascade import Cascade
from argus.controller import RecallSafeController
from argus.cost import CostTracker
from argus.datagen import generate
from argus.llm_client import MockClient
from argus.stream import with_canaries


def run(n=2000, recall_target=0.95, cache=True):
    mock = MockClient()
    ctrl = RecallSafeController(recall_target=recall_target, window=30)
    cost = CostTracker(baseline_model="claude-sonnet-4.5")
    casc = Cascade(mock, mock, ctrl, cost, FeatureCache(enabled=cache))
    caught = total = 0
    for ev in with_canaries(generate(n, fraud_rate=0.01), every=30):
        v = casc.process(ev)
        if ev.is_fraud:
            total += 1
            caught += v.label == "fraud"
    return ctrl, cost, (caught / total if total else 1.0)


def test_pipeline_runs_and_accounts_cost():
    ctrl, cost, recall = run()
    assert cost.n_events > 2000
    # Baseline (audit everything on cloud) must exceed Argus's actual spend.
    assert cost.baseline_cost > cost.actual_cost
    assert cost.savings_pct > 50.0


def test_controller_holds_recall_near_target():
    ctrl, cost, recall = run(recall_target=0.9)
    # With canary feedback the controller should keep overall fraud recall high.
    assert recall >= 0.75, f"recall too low: {recall}"


def test_escalation_is_a_minority():
    ctrl, cost, recall = run()
    # The whole thesis: only a small fraction of events hit the paid tier.
    assert cost.escalation_rate < 0.25, cost.escalation_rate


def test_cache_produces_hits():
    ctrl, cost, recall = run(cache=True)
    assert cost.cache_hit_rate > 0.0
