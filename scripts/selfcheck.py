"""Self-check: run every demo message through the real agent and assert the result.

It works on a fresh in-memory copy of the books, so it never touches the web app's state.
Cases are processed in inbox order and every READY case is approved, as an agent would.
Exit code 0 means every check passed.

    python scripts/selfcheck.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from hisaab import ledger, match, pipeline  # noqa: E402

results: list[tuple[str, str, bool, str]] = []


def check(case_id: str, what: str, ok: bool, got: object = "") -> None:
    results.append((case_id, what, bool(ok), "" if ok else f"got {got!r}"))


def farmer_of(case: dict) -> str | None:
    return (case["matches"].get("farmer") or {}).get("farmer_id")


def changes(case: dict, op: str) -> list[dict]:
    return [c for c in case["changes"] if c["op"] == op]


def run(state: dict, message_id: str, overrides: dict | None = None) -> dict:
    message = next(m for m in state["messages"] if m["id"] == message_id)
    case = pipeline.process(state, message, overrides)
    case["id"] = f"C-{message_id}"
    if case["decision"]["status"] == "ready":
        case["approval"] = {"state": "approved", "done": pipeline.apply(state, case)}
    state["cases"][case["id"]] = case
    return case


def main() -> int:
    started = time.time()
    state = ledger.seed_state()

    c = run(state, "M-01")  # Hinglish nickname + village, unknown phone → payout
    check("M-01", "status is READY", c["decision"]["status"] == "ready", c["decision"]["status"])
    check("M-01", "nickname 'Sanju bhau, Junnar' matched to Sanjay Kale (F-102)", farmer_of(c) == "F-102", farmer_of(c))
    check("M-01", "patti net payable is ₹72,845", c["patti"] and c["patti"]["net_payable"] == 72845,
          c["patti"] and c["patti"]["net_payable"])
    check("M-01", "advance recovery ₹10,000", c["patti"] and c["patti"]["advance_recovered"] == 10000,
          c["patti"] and c["patti"]["advance_recovered"])
    check("M-01", "reply in Hindi, guard passed", c["reply"] and c["reply"]["language"] == "hi"
          and c["reply"]["guard"]["passed"], c["reply"] and (c["reply"]["language"], c["reply"]["guard"]))

    c = run(state, "M-02")  # real Marathi voice note: two Ramesh Patils in Shirur, only one has onion in the yard
    cands = {x["farmer_id"] for x in (c["matches"].get("farmer") or {}).get("candidates", [])}
    check("M-02", "voice note heard; misheard village 'शीरु' still fits Shirur", cands == {"F-101", "F-104"}, cands)
    check("M-02", "read as a payment question", c["intent"]["label"] == "payout_query", c["intent"]["label"])
    check("M-02", "onion lot singles out F-101 (shown with F-104)", farmer_of(c) == "F-101"
          and "open onion lot" in str(c["matches"]["farmer"]["candidates"]), farmer_of(c))
    check("M-02", "reply only, no ledger change, in Marathi", not c["changes"] and c["reply"]
          and c["reply"]["language"] == "mr", (c["changes"], c["reply"] and c["reply"]["language"]))
    asked = match.match_farmer(state, name="रमेश पाठील", father=None, village="शीरु", text="रमेश पाठील शीरु")
    check("M-02", "without the crop, the same names make it ask (no guess)", asked["status"] == "question",
          asked["status"])

    c = run(state, "M-03")  # photo of a printed weighbridge slip
    w = changes(c, "record_weight")
    check("M-03", "status is READY", c["decision"]["status"] == "ready", c["decision"]["status"])
    check("M-03", "vehicle number resolved to LOT-0412, net 2,050 kg", w and w[0]["lot_id"] == "LOT-0412"
          and w[0]["net_kg"] == 2050, w)
    check("M-03", "every slip check passed", c["checks"] and all(k["passed"] for k in c["checks"]),
          [k["rule"] for k in c["checks"] if not k["passed"]])

    c = run(state, "M-04")  # handwritten sale note, far below market, buyer over credit limit
    failed = {k["rule"] for k in c["checks"] if not k["passed"]}
    check("M-04", "status is HOLD", c["decision"]["status"] == "hold", c["decision"]["status"])
    check("M-04", "held by the live market price check", any("price" in r.lower() for r in failed), failed)
    check("M-04", "held by the buyer credit limit", any("credit" in r.lower() for r in failed), failed)

    c = run(state, "M-05")  # bank CSV
    matched = [p for p in c["payments"] or [] if p["status"] == "matched"]
    check("M-05", "3 bank credits matched to buyers", len(matched) == 3, len(matched))
    check("M-05", "₹1,59,550 applied", sum(x["amount"] for x in changes(c, "apply_payment")) == 159550,
          sum(x["amount"] for x in changes(c, "apply_payment")))
    check("M-05", "unknown payer flagged, not guessed", len(c["payments"] or []) - len(matched) == 1,
          len(c["payments"] or []) - len(matched))

    c = run(state, "M-06")  # Marathi price question
    check("M-06", "status is READY (reply only)", c["decision"]["status"] == "ready"
          and c["decision"]["action"] == "reply_only", (c["decision"]["status"], c["decision"]["action"]))
    check("M-06", "matched to Lakshmi Jadhav (F-105)", farmer_of(c) == "F-105", farmer_of(c))
    check("M-06", "reply in Marathi, guard passed", c["reply"] and c["reply"]["language"] == "mr"
          and c["reply"]["guard"]["passed"], c["reply"] and c["reply"]["language"])

    c = run(state, "M-02", {"farmer_id": "F-104"})  # the person overrides the agent's pick
    check("M-02", "a person's pick (F-104) overrides the agent", farmer_of(c) == "F-104", farmer_of(c))

    c = run(state, "M-07")  # real Hindi voice note: arriving with 35 bags of onion
    arrival = changes(c, "register_arrival")
    check("M-07", "Irfan Shaikh (F-106) by name, village and phone", farmer_of(c) == "F-106", farmer_of(c))
    check("M-07", "new lot registered: 35 bags onion, MH17AB2290", len(arrival) == 1 and arrival[0]["bags"] == 35
          and arrival[0]["commodity"] == "ONION" and arrival[0]["vehicle"] == "MH17AB2290", arrival)
    check("M-07", "reply in Hindi, guard passed", c["reply"] and c["reply"]["language"] == "hi"
          and c["reply"]["guard"]["passed"], c["reply"] and c["reply"]["language"])

    lots, farmers, buyers = state["lots"], state["farmers"], state["buyers"]
    check("books", "LOT-0413 marked paid", lots["LOT-0413"]["status"] == "paid", lots["LOT-0413"]["status"])
    check("books", "Sanjay Kale's advance recovered to ₹0", farmers["F-102"]["advance_outstanding"] == 0,
          farmers["F-102"]["advance_outstanding"])
    check("books", "LOT-0412 weighed at 2,050 kg", lots["LOT-0412"]["net_kg"] == 2050, lots["LOT-0412"]["net_kg"])
    check("books", "held sale NOT recorded (LOT-0412 has no buyer)", not lots["LOT-0412"]["buyer_id"],
          lots["LOT-0412"]["buyer_id"])
    check("books", "buyer balances reduced by the payments", sum(b["outstanding"] for k, b in buyers.items() if k in ("B-201", "B-202", "B-203"))
          == 294550 - 159550, sum(b["outstanding"] for k, b in buyers.items() if k in ("B-201", "B-202", "B-203")))

    width = max(len(w) for _, w, _, _ in results)
    for case_id, what, ok, note in results:
        print(f"{'PASS' if ok else 'FAIL'}  {case_id:<6} {what:<{width}}  {note}")
    passed = sum(ok for *_, ok, _ in results)
    print(f"\n{passed}/{len(results)} checks passed in {time.time() - started:.1f}s")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
