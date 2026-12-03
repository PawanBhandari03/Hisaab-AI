"""The agent's rules, in plain Python: every rupee is computed here, never by a model."""

from __future__ import annotations

from typing import Any

from .config import rules
from .prices import reference_price
from .textutil import inr


def check(rule: str, passed: bool, detail: str, *, hold: bool | None = None) -> dict[str, Any]:
    return {"rule": rule, "passed": passed, "detail": detail, "hold": (not passed) if hold is None else hold}


def patti(state: dict[str, Any], lot: dict[str, Any]) -> dict[str, Any]:
    """The farmer's payout slip for a sold lot."""
    cfg = rules()["deductions"]
    farmer = state["farmers"][lot["farmer_id"]]
    quintals = lot["net_kg"] / 100
    gross = round(quintals * lot["rate_per_quintal"])
    commission = round(gross * cfg["commission_pct"] / 100)
    hamali = lot["bags"] * cfg["hamali_per_bag"]
    weighing = lot["bags"] * cfg["weighing_per_bag"]
    before_advance = gross - commission - hamali - weighing
    cap = round(before_advance * cfg["advance_recovery_cap_pct"] / 100)
    advance = min(round(farmer["advance_outstanding"]), cap)
    net = before_advance - advance
    lines = [
        {"label": f"Sale: {quintals:.2f} q × ₹{inr(lot['rate_per_quintal'])}/q", "amount": gross},
        {"label": f"Commission {cfg['commission_pct']:g}%", "amount": -commission},
        {"label": f"Hamali (labour) {lot['bags']} bags × ₹{cfg['hamali_per_bag']}", "amount": -hamali},
        {"label": f"Weighing {lot['bags']} bags × ₹{cfg['weighing_per_bag']}", "amount": -weighing},
    ]
    if advance:
        lines.append({"label": f"Advance recovered (of ₹{inr(farmer['advance_outstanding'])} outstanding)",
                      "amount": -advance})
    return {"lot_id": lot["lot_id"], "farmer_id": farmer["farmer_id"], "commodity": lot["commodity"],
            "bags": lot["bags"], "net_kg": lot["net_kg"], "rate": lot["rate_per_quintal"], "gross": gross,
            "commission": commission, "hamali": hamali, "weighing": weighing, "advance_recovered": advance,
            "net_payable": net, "lines": lines,
            "advance_left": round(farmer["advance_outstanding"] - advance)}


def price_check(state: dict[str, Any], commodity_code: str, rate: float) -> tuple[dict[str, Any], dict[str, Any]]:
    cfg = rules()["price_check"]
    name = state["commodities"][commodity_code]["agmarknet_name"]
    ref = reference_price(name)
    if not ref.get("available"):
        return check("Market price check", False, f"No Agmarknet price for {name} today ({ref['source']}); "
                     "a person should confirm the rate.", hold=True), ref
    pct = rate / ref["median_modal"] * 100
    where = f"median modal ₹{inr(ref['median_modal'])}/q across {len(ref['markets'])} markets on {ref['date']} (Agmarknet)"
    if pct < cfg["hold_below_pct"]:
        return check("Market price check", False, f"Rate ₹{inr(rate)}/q is {100 - pct:.0f}% below the {where}. "
                     "Hold: confirm the grade or the rate with the buyer before settling."), ref
    if pct > cfg["hold_above_pct"]:
        return check("Market price check", False, f"Rate ₹{inr(rate)}/q is {pct - 100:.0f}% above the {where}. "
                     "Hold: likely a typo."), ref
    return check("Market price check", True, f"Rate ₹{inr(rate)}/q is {pct:.0f}% of the {where}."), ref


def slip_check(gross: float | None, tare: float | None, net: float | None) -> dict[str, Any]:
    tol = rules()["weight_check"]["slip_tolerance_kg"]
    if None in (gross, tare, net):
        return check("Weighbridge arithmetic", False, "The slip is missing gross, tare or net weight.")
    diff = gross - tare - net
    if abs(diff) > tol:
        return check("Weighbridge arithmetic", False,
                     f"Gross {inr(gross)} − tare {inr(tare)} = {inr(gross - tare)} kg, but the slip says net {inr(net)} kg.")
    return check("Weighbridge arithmetic", True, f"Gross {inr(gross)} − tare {inr(tare)} = net {inr(net)} kg.")


def bag_weight_check(state: dict[str, Any], commodity_code: str, net_kg: float, bags: int) -> dict[str, Any]:
    c = state["commodities"][commodity_code]
    per_bag = net_kg / bags
    ok = c["kg_per_bag_min"] <= per_bag <= c["kg_per_bag_max"]
    detail = (f"{inr(net_kg)} kg / {bags} bags = {per_bag:.1f} kg per bag "
              f"(expected {c['kg_per_bag_min']:g}–{c['kg_per_bag_max']:g} kg for {c['name'].lower()})")
    return check("Weight per bag", ok, detail + ("" if ok else ". Hold: recount the bags or re-weigh."))


def credit_check(buyer: dict[str, Any], amount: float) -> dict[str, Any]:
    after = buyer["outstanding"] + amount
    detail = (f"{buyer['name']} owes ₹{inr(buyer['outstanding'])}; this sale adds ₹{inr(amount)} → ₹{inr(after)} "
              f"against a credit limit of ₹{inr(buyer['credit_limit'])}")
    ok = after <= buyer["credit_limit"]
    return check("Buyer credit limit", ok, detail + ("." if ok else ". Hold: collect payment before this sale."))
