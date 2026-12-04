"""Collect the saved SIE replies a demo visitor can trigger, into data/sie_cache/ (shipped with the repo).

With DEMO_MODE=1 the app answers these from disk, so a public demo costs no SIE credits.
Runs every demo message from a fresh ledger, then the full approve-in-order flow, then both answers to
M-02's question.

    python scripts/build_demo_cache.py
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from hisaab import ledger, pipeline, sie  # noqa: E402
from hisaab.config import CACHE  # noqa: E402


def run(state: dict, message_id: str, overrides: dict | None = None, approve: bool = True) -> dict:
    message = next(m for m in state["messages"] if m["id"] == message_id)
    case = pipeline.process(state, message, overrides)
    case["id"] = f"C-{message_id}"
    if approve and case["decision"]["status"] == "ready":
        pipeline.apply(state, case)
    print(f"  {message_id} {overrides or ''} → {case['decision']['status']}")
    return case


fresh = ledger.seed_state()
ids = [m["id"] for m in fresh["messages"]]
print("each message on a fresh ledger:")
for mid in ids:
    run(ledger.seed_state(), mid, approve=False)
print("approve in order:")
state = ledger.seed_state()
for mid in ids:
    run(state, mid)
for farmer in ("F-101", "F-104"):
    run(state, "M-02", {"farmer_id": farmer})
    run(ledger.seed_state(), "M-02", {"farmer_id": farmer}, approve=False)

target = sie.SEED_CACHE
if target.exists():
    shutil.rmtree(target)
target.mkdir(parents=True)
copied = 0
for key in sorted(sie.USED):
    source = CACHE / "sie" / f"{key}.json"
    if source.exists():
        shutil.copy2(source, target / source.name)
        copied += 1
size = sum(p.stat().st_size for p in target.iterdir())
print(f"\n{copied} saved replies ({size / 1024:.0f} KB) → {target}")
