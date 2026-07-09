"""Tests for the T1 routing agent (mock backends, bundled sample tasks)."""
from t1.agent import Agent
from t1.config import Settings
from t1.confidence import normalize, majority_vote
from t1.eval import evaluate, run_once, SAMPLE
from t1.harness import load_tasks, run
from t1.types import Generation

TASKS = load_tasks(SAMPLE)


def _settings(**kw):
    s = Settings()
    s.mode = "mock"
    for k, v in kw.items():
        setattr(s, k, v)
    return s


def test_agent_clears_gate():
    s = _settings(conf_threshold=0.75)
    m = run_once(s, TASKS)
    assert m["n"] == len(TASKS)
    assert m["accuracy"] >= s.accuracy_gate, m


def test_lower_threshold_escalates_less():
    low = run_once(_settings(conf_threshold=0.5), TASKS)
    high = run_once(_settings(conf_threshold=0.9), TASKS)
    # A stricter confidence bar sends more tasks to Fireworks (more tokens).
    assert high["fireworks_tokens"] >= low["fireworks_tokens"]
    assert high["escalation_rate"] >= low["escalation_rate"]


def test_only_fireworks_tokens_counted():
    s = _settings(conf_threshold=0.5)   # mostly local
    agent = Agent(settings=s, tasks=TASKS)
    results = run(agent, TASKS)
    local_tokens = sum(r.fireworks_tokens for r in results if r.tier == "local")
    assert local_tokens == 0, "local answers must cost zero scored tokens"
    assert agent.fireworks_tokens == sum(r.fireworks_tokens for r in results)


def test_normalize_and_vote():
    assert normalize("The answer is  Paris.") == "the answer is paris"
    assert normalize("Answer: 56") == "56"
    g = [Generation(text="56"), Generation(text="56"), Generation(text="fifty")]
    top, agree, rep = majority_vote(g)
    assert top == "56" and abs(agree - 2 / 3) < 1e-9
