"""One message in, one case out: read → understand → match → decide → reply. Nothing changes the books until a
person approves the case."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from . import ingest, ledger, sie
from . import match as m
from . import rules as r
from . import understand as u
from .config import INBOX, ROOT
from .reply import draft
from .textutil import DEVANAGARI, detect_language, inr

FARMER_INTENTS = ("payout_query", "price_query")


def attachment_path(message: dict[str, Any]) -> Path | None:
    name = message.get("file")
    if not name:
        return None
    path = Path(name)
    return path if path.is_absolute() else (INBOX / path if (INBOX / path).exists() else ROOT / path)


def _farmer_values(state: dict[str, Any], farmer: dict[str, Any], code: str | None) -> dict[str, Any]:
    c = state["commodities"].get(code or "", {})
    return {"name": farmer["name"], "name_local": farmer["name_local"], "crop_en": c.get("name", "produce").lower(),
            "crop_hi": c.get("name_hi", "माल"), "crop_mr": c.get("name_mr", "माल")}


def _lang_for(state: dict[str, Any], farmer_id: str | None, detected: str) -> str:
    if farmer_id:
        return state["farmers"][farmer_id]["language"]
    return "hi" if detected == "hinglish" else detected


class Case:
    def __init__(self, state: dict[str, Any], message: dict[str, Any]):
        self.state = state
        self.message = message
        self.checks: list[dict[str, Any]] = []
        self.matches: dict[str, Any] = {}
        self.changes: list[dict[str, Any]] = []
        self.patti: dict[str, Any] | None = None
        self.reply: dict[str, Any] | None = None
        self.status = "info"
        self.action = "none"
        self.summary = ""
        self.reasons: list[str] = []
        self.extra: dict[str, Any] = {}

    def hold(self, summary: str) -> None:
        self.status, self.summary = "hold", summary
        self.reasons = [c["detail"] for c in self.checks if c["hold"]]

    def question(self, summary: str) -> None:
        self.status, self.summary = "question", summary


def _payout_or_status(case: Case, found: dict[str, Any], language: str, sender: str, overrides: dict[str, Any]) -> None:
    state, text = case.state, case.extra["text"]
    commodity = m.match_commodity(state, u.value(found, "commodity"), text)
    case.matches["commodity"] = commodity
    if overrides.get("farmer_id"):
        fm = {"status": "matched", "farmer_id": overrides["farmer_id"], "confidence": 1.0,
              "method": "chosen by the agent", "candidates": []}
    else:
        fm = m.match_farmer(state, name=u.value(found, "farmer_name"), father=u.value(found, "father_name"),
                            village=u.value(found, "village"), text=text, sender_phone=case.message.get("from_phone"),
                            commodity=commodity.get("code"))
    case.matches["farmer"] = fm
    if fm["status"] == "question":
        cands = [state["farmers"][c["farmer_id"]] for c in fm["candidates"]]
        f0 = cands[0]
        values = {"name": f0["name"], "name_local": f0["name_local"], "village": f0["village"],
                  "village_local": f0["village_local"],
                  "options_en": " or ".join(f["father_name"] for f in cands),
                  "options_local": (" की " if language == "mr" else " या ").join(f["father_local"] for f in cands),
                  "options_src": " or ".join(f["father_local"] for f in cands),
                  "protected": [f["father_local"] for f in cands]}
        case.reply = draft(state, "ask_identity", language, values, numbers=[], crop_code=None, to=sender, money=False)
        case.question(f"{len(cands)} farmers named {f0['name']} in {f0['village']}: asking the sender which one "
                      "instead of guessing.")
        case.action = "ask_sender"
        return
    if fm["status"] == "no_match":
        case.reply = draft(state, "not_found", language, {}, numbers=[], crop_code=None, to=sender, money=False)
        case.question("No farmer in the ledger fits this message: asking for name, father's name and village.")
        case.action = "ask_sender"
        return
    farmer = state["farmers"][fm["farmer_id"]]
    language = _lang_for(state, farmer["farmer_id"], language)
    lots = [lot for lot in state["lots"].values() if lot["farmer_id"] == farmer["farmer_id"] and lot["status"] != "paid"]
    sold = [lot for lot in lots if lot["status"] == "sold"]
    if sold and case.extra["intent"] == "payout_query":
        lot = sorted(sold, key=lambda x: x["arrival_date"])[-1]
        price, ref = r.price_check(state, lot["commodity"], lot["rate_per_quintal"])
        case.checks += [price, r.bag_weight_check(state, lot["commodity"], lot["net_kg"], lot["bags"])]
        case.extra["price_reference"] = ref
        case.patti = r.patti(state, lot)
        if any(c["hold"] for c in case.checks):
            case.hold(f"Payout for {lot['lot_id']} held by a rule.")
            return
        p = case.patti
        values = _farmer_values(state, farmer, lot["commodity"]) | {
            "lot": lot["lot_id"], "bags": lot["bags"], "kg": inr(lot["net_kg"]), "rate": inr(lot["rate_per_quintal"]),
            "net": inr(p["net_payable"]), "advance": inr(p["advance_recovered"]) if p["advance_recovered"] else ""}
        numbers = [str(lot["bags"]), str(int(lot["net_kg"])), str(int(lot["rate_per_quintal"])), str(p["net_payable"])]
        case.reply = draft(state, "payout_ready", language, values, numbers=numbers, crop_code=lot["commodity"],
                           to=sender, money=True)
        case.changes.append({"op": "pay_farmer", "lot_id": lot["lot_id"], "farmer_id": farmer["farmer_id"],
                             "amount": p["net_payable"], "advance_recovered": p["advance_recovered"]})
        case.status, case.action = "ready", "payout"
        case.summary = (f"Pay {farmer['name']} ₹{inr(p['net_payable'])} for {lot['lot_id']} "
                        f"({lot['bags']} bags {lot['commodity'].lower()}), after approval.")
        return
    if lots:
        lot = sorted(lots, key=lambda x: x["arrival_date"])[-1]
        name = state["commodities"][lot["commodity"]]["agmarknet_name"]
        from .prices import reference_price
        ref = reference_price(name)
        case.extra["price_reference"] = ref
        if not ref.get("available"):
            case.question(f"{lot['lot_id']} is not sold yet and no market price is available today.")
            return
        low, high = ref["p10_modal"], ref["p90_modal"]
        values = _farmer_values(state, farmer, lot["commodity"]) | {
            "lot": lot["lot_id"], "bags": lot["bags"], "low": inr(low), "high": inr(high),
            "median": inr(ref["median_modal"])}
        numbers = [str(lot["bags"]), str(int(low)), str(int(high)), str(int(ref["median_modal"]))]
        case.reply = draft(state, "lot_status", language, values, numbers=numbers, crop_code=lot["commodity"],
                           to=sender, money=False)
        case.status, case.action = "ready", "reply_only"
        case.summary = (f"{lot['lot_id']} is not sold yet ({lot['status']}); replying with today's live "
                        f"{name.lower()} prices.")
        return
    case.question(f"{farmer['name']} has no open lots. Agent to check.")


def _arrival(case: Case, found: dict[str, Any], language: str, sender: str) -> None:
    state, text = case.state, case.extra["text"]
    commodity = m.match_commodity(state, u.value(found, "commodity"), text)
    case.matches["commodity"] = commodity
    fm = m.match_farmer(state, name=u.value(found, "farmer_name"), father=u.value(found, "father_name"),
                        village=u.value(found, "village"), text=text, sender_phone=case.message.get("from_phone"))
    case.matches["farmer"] = fm
    bags = u.number(found, "bags")
    if fm["status"] != "matched" or commodity["status"] != "matched" or not bags:
        missing = [w for w, ok in (("farmer", fm["status"] == "matched"), ("crop", commodity["status"] == "matched"),
                                   ("number of bags", bool(bags))) if not ok]
        case.question(f"Arrival notice, but the {', '.join(missing)} is unclear. Agent to confirm.")
        return
    farmer = state["farmers"][fm["farmer_id"]]
    lot_id = ledger.next_lot_id(state)
    vehicle = u.value(found, "vehicle") or ""
    case.changes.append({"op": "register_arrival", "lot_id": lot_id, "farmer_id": farmer["farmer_id"],
                         "commodity": commodity["code"], "bags": int(bags), "vehicle": vehicle})
    values = _farmer_values(state, farmer, commodity["code"]) | {"lot": lot_id, "bags": int(bags)}
    case.reply = draft(state, "arrival_registered", _lang_for(state, farmer["farmer_id"], language), values,
                       numbers=[str(int(bags))], crop_code=commodity["code"], to=sender, money=False)
    case.status, case.action = "ready", "register_arrival"
    case.summary = f"Register {lot_id}: {int(bags)} bags of {commodity['code'].lower()} from {farmer['name']}."


def _weighbridge(case: Case, found: dict[str, Any], language: str) -> None:
    state, text = case.state, case.extra["text"]
    hit = m.match_lot(state, text, lot_ref=u.value(found, "lot_ref"), vehicle=u.value(found, "vehicle"))
    gross, tare, net = u.number(found, "gross_kg"), u.number(found, "tare_kg"), u.number(found, "net_kg")
    case.checks.append(r.slip_check(gross, tare, net))
    if not hit:
        fm = m.match_farmer(state, name=u.value(found, "farmer_name"), father=None, village=u.value(found, "village"),
                            text=text)
        case.matches["farmer"] = fm
        case.question("Weighbridge slip doesn't match any lot by vehicle or lot number. Agent to link it.")
        return
    lot = hit["lot"]
    case.matches["lot"] = {"lot_id": lot["lot_id"], "method": hit["method"]}
    name_on_slip = u.value(found, "farmer_name")
    fm = m.match_farmer(state, name=name_on_slip, father=None, village=None, text=text, lot_hint=lot)
    if name_on_slip:
        by_name = m.match_farmer(state, name=name_on_slip, father=None, village=u.value(found, "village"), text=text)
        if by_name["status"] == "question":
            fm["method"] += (f"; the name '{name_on_slip}' alone fits {len(by_name['candidates'])} farmers, "
                             "the vehicle number settles it")
            fm["candidates"] = by_name["candidates"]
    case.matches["farmer"] = fm
    farmer = state["farmers"][lot["farmer_id"]]
    bags = u.number(found, "bags")
    if bags is not None:
        case.checks.append(r.check("Bags match the lot", int(bags) == lot["bags"],
                                   f"Slip says {int(bags)} bags; {lot['lot_id']} was registered with {lot['bags']}."))
    if net:
        case.checks.append(r.bag_weight_check(state, lot["commodity"], net, lot["bags"]))
    if any(c["hold"] for c in case.checks):
        case.hold(f"Weighbridge slip for {lot['lot_id']} held: the numbers don't add up.")
        return
    case.changes.append({"op": "record_weight", "lot_id": lot["lot_id"], "net_kg": net,
                         "slip_no": u.value(found, "slip_no")})
    values = _farmer_values(state, farmer, lot["commodity"]) | {"lot": lot["lot_id"], "bags": lot["bags"],
                                                                 "kg": inr(net)}
    case.reply = draft(state, "weight_recorded", farmer["language"], values,
                       numbers=[str(lot["bags"]), str(int(net))], crop_code=lot["commodity"],
                       to=f"{farmer['name']} ({farmer['phone']})", money=False)
    case.status, case.action = "ready", "record_weight"
    case.summary = f"Record net weight {inr(net)} kg on {lot['lot_id']} ({farmer['name']}) and tell the farmer."


def _sale(case: Case, found: dict[str, Any]) -> None:
    state, text = case.state, case.extra["text"]
    hit = m.match_lot(state, text, lot_ref=u.value(found, "lot_ref"), vehicle=u.value(found, "vehicle"))
    buyer_text = u.value(found, "buyer_name") or text
    bm = m.match_buyer(state, buyer_text)
    case.matches["buyer"] = bm
    rate = u.number(found, "rate")
    if not hit:
        case.question("Sale note doesn't name a lot I can find. Agent to link it.")
        return
    lot = hit["lot"]
    case.matches["lot"] = {"lot_id": lot["lot_id"], "method": hit["method"]}
    case.matches["farmer"] = {"status": "matched", "farmer_id": lot["farmer_id"], "confidence": 1.0,
                              "method": f"owner of {lot['lot_id']}", "candidates": []}
    if bm["status"] != "matched" or rate is None:
        case.question("Sale note is missing the buyer or the rate. Agent to confirm.")
        return
    if not lot.get("net_kg"):
        case.question(f"{lot['lot_id']} has no weighbridge weight yet, so the sale can't be valued. "
                      "Waiting for the slip.")
        return
    buyer = state["buyers"][bm["buyer_id"]]
    amount = round(lot["net_kg"] / 100 * rate)
    price, ref = r.price_check(state, lot["commodity"], rate)
    case.extra["price_reference"] = ref
    case.checks += [price, r.credit_check(buyer, amount)]
    bags = u.number(found, "bags")
    if bags is not None:
        case.checks.append(r.check("Bags match the lot", int(bags) == lot["bags"],
                                   f"Note says {int(bags)} bags; {lot['lot_id']} has {lot['bags']}."))
    preview = dict(lot, rate_per_quintal=rate, buyer_id=buyer["buyer_id"])
    case.patti = r.patti(state, preview)
    if any(c["hold"] for c in case.checks):
        case.hold(f"Sale of {lot['lot_id']} to {buyer['name']} at ₹{inr(rate)}/q held by a rule.")
        return
    case.changes.append({"op": "record_sale", "lot_id": lot["lot_id"], "buyer_id": buyer["buyer_id"], "rate": rate,
                         "amount": amount})
    case.status, case.action = "ready", "record_sale"
    case.summary = f"Record sale of {lot['lot_id']} to {buyer['name']} at ₹{inr(rate)}/q = ₹{inr(amount)}."


def _payments(case: Case, rows: list[dict[str, Any]]) -> None:
    state = case.state
    results = []
    for row in rows:
        bm = m.match_buyer(state, row["narration"])
        hit = m.match_lot(state, row["narration"], lot_ref=None, vehicle=None)
        entry = {"row": row, "buyer": bm}
        if bm["status"] != "matched":
            entry |= {"status": "question", "detail": "Payer not in the buyer list. Who sent this?"}
        else:
            buyer = state["buyers"][bm["buyer_id"]]
            if hit and hit["lot"].get("buyer_id") == buyer["buyer_id"] and hit["lot"].get("rate_per_quintal"):
                lot = hit["lot"]
                bill = round(lot["net_kg"] / 100 * lot["rate_per_quintal"])
                full = abs(bill - row["amount"]) < 1
                entry |= {"status": "matched", "lot_id": lot["lot_id"],
                          "detail": f"{'Pays in full' if full else 'Part-pays'} the ₹{inr(bill)} bill for {lot['lot_id']}"}
            else:
                entry |= {"status": "matched", "lot_id": None,
                          "detail": f"On account: reduces {buyer['name']}'s ₹{inr(buyer['outstanding'])} outstanding"}
            case.changes.append({"op": "apply_payment", "buyer_id": buyer["buyer_id"], "amount": row["amount"],
                                 "lot_id": entry.get("lot_id"), "reference": row["reference"]})
        results.append(entry)
    case.extra["payments"] = results
    unknown = [e for e in results if e["status"] == "question"]
    matched = [e for e in results if e["status"] == "matched"]
    case.status, case.action = ("ready" if matched else "question"), "apply_payments"
    total = sum(e["row"]["amount"] for e in matched)
    case.summary = f"Apply {len(matched)} buyer payments (₹{inr(total)})."
    if unknown:
        case.summary += f" {len(unknown)} credit(s) from an unknown payer need the agent."
        case.reasons = [f"₹{inr(e['row']['amount'])} '{e['row']['narration']}': payer unknown" for e in unknown]


def process(state: dict[str, Any], message: dict[str, Any], overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    overrides = overrides or {}
    trace = sie.start_trace()
    started = time.time()
    case = Case(state, message)
    try:
        read = ingest.read(message, attachment_path(message))
        text = "\n".join(x for x in (read["text"], read.get("caption", "")) if x)
        language = detect_language(read["text"] if message["channel"] in ("text", "voice") else text)
        intent = u.classify(text, message["channel"])
        found = {"fields": {}, "dropped": [], "llm_intent": None}
        if message["channel"] != "csv":
            found = u.extract_fields(text, message["channel"], intent["label"])
            llm_intent = found.get("llm_intent")
            # GLiNER2.5-Decide is strongest on Latin script; for Devanagari the LLM reader's reading wins a tie-break.
            disagree_devanagari = bool(DEVANAGARI.search(text)) and llm_intent != intent["label"]
            if llm_intent in u.INTENTS and (not intent.get("confident") or disagree_devanagari):
                why = "low confidence" if not intent.get("confident") else f"said {intent['label']}, Devanagari text"
                intent["label"], intent["by"] = llm_intent, f"{intent['by']} ({why}) → {found['llm_by']}"
        case.extra.update(text=text, intent=intent["label"])
        sender = message.get("from_name") or message.get("from_phone") or "sender"
        label = intent["label"]
        if label in FARMER_INTENTS:
            _payout_or_status(case, found, language, sender, overrides)
        elif label == "arrival":
            _arrival(case, found, language, sender)
        elif label == "weighbridge_slip":
            _weighbridge(case, found, language)
        elif label == "sale_note":
            _sale(case, found)
        elif label == "payment_export":
            _payments(case, read.get("rows", []))
        else:
            case.question("I can't tell what this message needs. Agent to read it.")
        if case.reply and case.reply["blocked"]:
            case.status = "hold"
            case.reasons.append(f"Guard model blocked the reply ({case.reply['guard']['verdict']}).")
    except Exception as error:  # one bad message must not stop the inbox; the agent sees why
        case.status, case.summary = "error", f"{type(error).__name__}: {str(error)[:300]}"
        read, language, intent, found = locals().get("read", {}), locals().get("language", "en"), \
            locals().get("intent", {}), locals().get("found", {"fields": {}, "dropped": []})
    return {
        "message_id": message["id"], "channel": message["channel"], "created_at": ledger.now(),
        "language": language, "read": {k: v for k, v in (read or {}).items() if k != "rows"},
        "intent": intent, "fields": found.get("fields", {}), "dropped": found.get("dropped", []),
        "matches": case.matches, "checks": case.checks, "patti": case.patti,
        "decision": {"status": case.status, "action": case.action, "summary": case.summary, "reasons": case.reasons},
        "changes": case.changes, "reply": case.reply, "payments": case.extra.get("payments"),
        "price_reference": case.extra.get("price_reference"), "overrides": overrides,
        "trace": trace, "secs": round(time.time() - started, 1), "approval": {"state": "pending"},
    }


def apply(state: dict[str, Any], case: dict[str, Any]) -> list[str]:
    """Apply an approved case's ledger changes and send its reply. Returns what was done."""
    done = []
    for change in case["changes"]:
        op = change["op"]
        if op == "pay_farmer":
            lot = state["lots"][change["lot_id"]]
            lot["status"] = "paid"
            state["farmers"][change["farmer_id"]]["advance_outstanding"] -= change["advance_recovered"]
            done.append(f"Paid ₹{inr(change['amount'])} to {change['farmer_id']} for {change['lot_id']}")
        elif op == "record_weight":
            lot = state["lots"][change["lot_id"]]
            lot["net_kg"], lot["status"] = change["net_kg"], "weighed"
            done.append(f"{change['lot_id']} net weight {inr(change['net_kg'])} kg")
        elif op == "record_sale":
            lot = state["lots"][change["lot_id"]]
            lot.update(buyer_id=change["buyer_id"], rate_per_quintal=change["rate"], status="sold")
            state["buyers"][change["buyer_id"]]["outstanding"] += change["amount"]
            done.append(f"{change['lot_id']} sold to {change['buyer_id']} for ₹{inr(change['amount'])}")
        elif op == "register_arrival":
            state["lots"][change["lot_id"]] = {
                "lot_id": change["lot_id"], "farmer_id": change["farmer_id"], "commodity": change["commodity"],
                "bags": change["bags"], "vehicle": change["vehicle"], "arrival_date": ledger.now()[:10],
                "net_kg": None, "buyer_id": None, "rate_per_quintal": None, "status": "arrived"}
            done.append(f"Registered {change['lot_id']}")
        elif op == "apply_payment":
            buyer = state["buyers"][change["buyer_id"]]
            buyer["outstanding"] = max(0.0, buyer["outstanding"] - change["amount"])
            done.append(f"₹{inr(change['amount'])} received from {buyer['name']}")
    reply = case.get("reply")
    if reply and not reply["blocked"]:
        state["outbox"].append({"at": ledger.now(), "case": case["id"], "to": reply["to"], "language": reply["language"],
                                "text": reply["text"]})
        done.append(f"Reply sent to {reply['to']} in {reply['language_name']}")
    return done
