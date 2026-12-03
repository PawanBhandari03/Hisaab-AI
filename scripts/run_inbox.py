"""Process the demo inbox from the command line, approving each ready case in order, and print what happened."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from hisaab import ledger, pipeline  # noqa: E402

state = ledger.reset()
only = set(sys.argv[1:])
for message in state["messages"]:
    if only and message["id"] not in only:
        continue
    case = pipeline.process(state, message)
    case["id"] = f"C-{message['id']}"
    d = case["decision"]
    print(f"\n=== {message['id']} [{message['channel']}] → {case['intent'].get('label')} | {d['status'].upper()} "
          f"({case['secs']}s)\n  {d['summary']}")
    for reason in d["reasons"]:
        print("   - reason:", reason)
    print("  read:", case["read"].get("text", "")[:160].replace("\n", " / "))
    print("  fields:", {k: v["value"] for k, v in case["fields"].items()})
    for dropped in case["dropped"]:
        print("  dropped:", dropped)
    for name, hit in case["matches"].items():
        print(f"  match {name}:", {k: v for k, v in hit.items() if k != "candidates"},
              [(c["farmer_id"], c["score"]) for c in hit.get("candidates", [])])
    for c in case["checks"]:
        print(f"  check {'PASS' if c['passed'] else 'FAIL'}: {c['rule']}: {c['detail']}")
    if case["patti"]:
        print("  patti net:", case["patti"]["net_payable"])
    if case["reply"]:
        rp = case["reply"]
        print(f"  reply [{rp['language']}] via {rp['method']} guard={rp['guard']['verdict']}:\n    {rp['text']}")
        for a in rp["attempts"]:
            print(f"    attempt {a['model']}: {'OK' if a['accepted'] else a['problems']} {a['text'][:120]}")
    if case.get("payments"):
        for p in case["payments"]:
            print("  payment:", p["row"]["amount"], p["status"], p["detail"])
    print("  models:", [(t["model"].split("/")[-1], t["secs"], "cached" if t["cached"] else "") for t in case["trace"]])
    if d["status"] == "ready":
        print("  APPROVED →", pipeline.apply(state, case))
    state["cases"][case["id"]] = case
ledger.save(state)
