"""Probe a Fireworks model on the sample tasks: real accuracy + real token count.

    FIREWORKS_API_KEY=... python scripts/fw_probe.py [model_id]

Measures what accuracy a Fireworks model reaches on general tasks and how many
tokens a concise answer actually costs — the inputs to our routing strategy.
"""
from __future__ import annotations

import os
import sys
import time

from openai import OpenAI

from t1.confidence import normalize
from t1.eval import SAMPLE
from t1.harness import load_tasks

MODEL = sys.argv[1] if len(sys.argv) > 1 else "accounts/fireworks/models/gpt-oss-120b"
SYS = ("Output ONLY the final answer as a single short value — no units, no extra "
       "words, no punctuation, no explanation. Example: for 'What is 2+2?' output '4'.")


def lenient(ans: str, gold: str) -> bool:
    a, g = normalize(ans), normalize(gold)
    return a == g or (g and g in a) or (a and a in g)

client = OpenAI(base_url="https://api.fireworks.ai/inference/v1",
                api_key=os.environ["FIREWORKS_API_KEY"])
tasks = load_tasks(SAMPLE)

strict = lenient_ok = tokens = 0
t0 = time.time()
for t in tasks:
    kw = dict(model=MODEL, temperature=0, max_tokens=200,
              messages=[{"role": "system", "content": SYS},
                        {"role": "user", "content": t.prompt}])
    try:
        r = client.chat.completions.create(extra_body={"reasoning_effort": "low"}, **kw)
    except Exception:
        r = client.chat.completions.create(**kw)
    ans = (r.choices[0].message.content or "").strip()
    u = r.usage
    tt = (u.prompt_tokens + u.completion_tokens) if u else 0
    s = normalize(ans) == normalize(t.answer)
    l = lenient(ans, t.answer)
    strict += s
    lenient_ok += l
    tokens += tt
    mark = "OK" if s else ("~ " if l else "XX")
    line = (f"[{mark}] {t.id:>2} tok={tt:4d} out={getattr(u,'completion_tokens',0):4d} "
            f"ans={ans[:34]!r} gold={t.answer!r}")
    print(line.encode("ascii", "replace").decode())

n = len(tasks)
print(f"\nMODEL {MODEL}")
print(f"strict  accuracy {strict}/{n} = {strict/n*100:.1f}%")
print(f"lenient accuracy {lenient_ok}/{n} = {lenient_ok/n*100:.1f}%")
print(f"total_tokens={tokens}   avg={tokens/n:.0f}/task   {time.time()-t0:.0f}s")
