"""Match messy names and references to the ledger: farmers, buyers, lots and commodities, with confidence."""

from __future__ import annotations

import math
import re
from difflib import SequenceMatcher
from typing import Any

from . import sie
from .config import model, rules
from .textutil import sound as _sound, squash

FARMER_INSTRUCTION = ("Given how a farmer named himself in a message (name, nickname, village, maybe in Marathi or "
                      "Hindi script), score whether this ledger entry is the same farmer.")
SPELLING_MIN, SPELLING_GAP = 0.75, 0.10  # tie-break only on a clear spelling lead
BUYER_INSTRUCTION ="Given a payer or buyer name from a bank narration or note, score whether it is this trading company."


def farmer_doc(f: dict[str, Any]) -> str:
    nick = f", also called {', '.join(f['nicknames'])}" if f["nicknames"] else ""
    return (f"{f['name']} ({f['name_local']}), son/daughter of {f['father_name']} ({f['father_local']}), "
            f"village {f['village']} ({f['village_local']}){nick}")


def _mentions(text: str, *names: str) -> bool:
    hay = f" {squash(text)} "
    return any(n and f" {squash(n)} " in hay for n in names)


def _first_names(f: dict[str, Any]) -> set[str]:
    names = [f["name"], f["name_local"], *f["nicknames"]]
    return {squash(n).split()[0] for n in names if squash(n)}


HONORIFICS = {"bhau", "bhai", "ji", "jee", "saheb", "sahab", "seth", "sheth", "shet", "rao", "dada", "anna", "tai",
              "bai", "kaka", "mama", "भाऊ", "भाई", "जी", "साहेब", "साहब", "शेठ", "सेठ", "राव", "दादा", "अण्णा", "ताई",
              "बाई", "काका", "मामा"}


def _bare(name: str) -> str:
    """The name without words of respect: 'Mahesh bhau' → 'mahesh'."""
    return " ".join(w for w in squash(name).split() if w not in HONORIFICS)


def _spelling(name: str, f: dict[str, Any]) -> float:
    """How closely the name as written is spelled like this farmer's name (Latin, local script or nickname)."""
    q = _bare(name)
    return max(SequenceMatcher(None, q, _bare(v)).ratio() for v in (f["name"], f["name_local"], *f["nicknames"]) if v)


def _village_fits(written: str, f: dict[str, Any]) -> bool:
    """Does the village as written (maybe misheard: 'शीरु रहुन' for 'शिरूरहून') name this farmer's village?"""
    w = _sound(written)
    words = w.split()
    pieces = words + [a + b for a, b in zip(words, words[1:])]
    for name in (f["village"], f["village_local"]):
        n = _sound(name)
        if not n:
            continue
        if n in w.replace(" ", "") or (len(w) >= 3 and len(w) >= 0.6 * len(n) and w in n):
            return True
        if any(SequenceMatcher(None, p, n).ratio() >= 0.8 for p in pieces):
            return True
    return False


def _contains(text: str, *names: str) -> bool:
    hay = squash(text)
    return any(n and squash(n) in hay for n in names)


def match_farmer(state: dict[str, Any], *, name: str | None, father: str | None, village: str | None,
                 text: str, sender_phone: str | None = None, lot_hint: dict[str, Any] | None = None,
                 commodity: str | None = None) -> dict[str, Any]:
    """Best farmer, or a question. Evidence is shown for every candidate."""
    farmers = list(state["farmers"].values())
    if lot_hint:
        f = state["farmers"][lot_hint["farmer_id"]]
        return {"status": "matched", "farmer_id": f["farmer_id"], "confidence": 1.0, "method":
                f"lot {lot_hint['lot_id']} (vehicle/lot number) belongs to this farmer", "candidates": []}
    by_phone = [f for f in farmers if sender_phone and f["phone"].replace(" ", "") == sender_phone.replace(" ", "")]
    if by_phone and not name:
        f = by_phone[0]
        return {"status": "matched", "farmer_id": f["farmer_id"], "confidence": 1.0,
                "method": "sender's phone number is registered to this farmer", "candidates": []}
    if not name:
        return {"status": "question", "farmer_id": None, "confidence": 0.0, "candidates": [],
                "method": "no farmer name in the message and the phone number is not registered"}
    if father and not village and any(_village_fits(father, f) for f in farmers):
        village, father = father, None  # a place read as a father's name: 'इरफान शेख, राहूरी'
    query = " ".join(x for x in (name, father, village) if x)
    scores = sie.score(model("rerank"), "match the farmer to the ledger", query, [farmer_doc(f) for f in farmers],
                       instruction=FARMER_INSTRUCTION)
    cfg = rules()["matching"]
    given = squash(name).split()[0] if squash(name) else ""
    first_name_hits = {f["farmer_id"] for f in farmers if given and given in _first_names(f)}
    candidates = []
    for f, s in sorted(zip(farmers, scores), key=lambda p: -p[1]):
        if s < cfg["min_score"]:
            continue
        if first_name_hits and f["farmer_id"] not in first_name_hits:
            continue  # "Ramesh" is never "Suresh", however close the reranker scores them
        evidence = [f"reranker {s:.3f}"]
        if village:
            # Substring, not whole word: Marathi adds suffixes (शिरूरहून = from Shirur).
            if not _village_fits(village, f):
                continue  # a named village rules a farmer out
            evidence.append("village matches")
        if father:
            if not _contains(text, f["father_name"], f["father_local"]):
                continue
            evidence.append("father's name matches")
        if sender_phone and f["phone"].replace(" ", "") == sender_phone.replace(" ", ""):
            evidence.append("sender's phone matches")
        candidates.append({"farmer_id": f["farmer_id"], "label": farmer_doc(f), "score": round(s, 4),
                           "evidence": evidence})
    if commodity and len(candidates) > 1:
        open_lots = {lot["farmer_id"] for lot in state["lots"].values()
                     if lot["commodity"] == commodity and lot["status"] != "paid"}
        with_lot = [c for c in candidates if c["farmer_id"] in open_lots]
        if len(with_lot) == 1:
            with_lot[0]["evidence"].append(f"only candidate with an open {commodity.lower()} lot")
            candidates = with_lot + [c for c in candidates if c not in with_lot]
            return {"status": "matched", "farmer_id": with_lot[0]["farmer_id"], "confidence": with_lot[0]["score"],
                    "method": "name + village, then the open lot for this crop", "candidates": candidates}
    if not candidates:
        return {"status": "no_match", "farmer_id": None, "confidence": 0.0, "candidates": [],
                "method": f"no ledger entry fits '{query}'"}
    top = candidates[0]
    tied = [c for c in candidates[1:] if top["score"] - c["score"] < cfg["margin"]]
    phone_pick = [c for c in candidates if "sender's phone matches" in c["evidence"]]
    if tied and len(phone_pick) == 1:
        top = phone_pick[0]
        tied = []
    if tied:
        # The reranker scores every "Anil … from Yeola" near 1.0. Break the tie on spelling only when one
        # name is clearly closer to what was written; identical names (two Ramesh Patils) still ask.
        by_id = state["farmers"]
        close = sorted(([_spelling(name, by_id[c["farmer_id"]]), c] for c in [top, *tied]), key=lambda p: -p[0])
        if close[0][0] >= SPELLING_MIN and close[0][0] - close[1][0] >= SPELLING_GAP:
            top = close[0][1]
            top["evidence"].append(f"name spelled closest ({close[0][0]:.2f} vs {close[1][0]:.2f})")
            tied = []
    if tied:
        return {"status": "question", "farmer_id": None, "confidence": top["score"], "candidates": candidates,
                "method": f"{len(tied) + 1} ledger entries fit '{query}' equally well"}
    return {"status": "matched", "farmer_id": top["farmer_id"], "confidence": top["score"],
            "method": "reranker + village/father checks", "candidates": candidates}


def match_buyer(state: dict[str, Any], text: str) -> dict[str, Any]:
    buyers = list(state["buyers"].values())
    for b in buyers:
        if _mentions(text, b["name"], *b["aliases"]):
            return {"status": "matched", "buyer_id": b["buyer_id"], "confidence": 1.0, "method": "name/alias in text"}
    scores = sie.score(model("rerank"), "match the buyer", text[:300],
                       [f"{b['name']} ({', '.join(b['aliases'])}), {b['city']}" for b in buyers],
                       instruction=BUYER_INSTRUCTION)
    best = max(range(len(buyers)), key=lambda i: scores[i])
    if scores[best] >= rules()["matching"]["min_score"]:
        return {"status": "matched", "buyer_id": buyers[best]["buyer_id"], "confidence": round(scores[best], 4),
                "method": "reranker"}
    return {"status": "no_match", "buyer_id": None, "confidence": round(scores[best], 4),
            "method": "no buyer fits the text"}


def norm_vehicle(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def match_lot(state: dict[str, Any], text: str, *, lot_ref: str | None, vehicle: str | None) -> dict[str, Any] | None:
    lots = state["lots"]
    for candidate in filter(None, (lot_ref, text)):
        found = re.search(r"\blot\s*(?:no\.?|number|#|-)?\s*0*(\d{2,4})\b", candidate, re.I)
        if found:
            lot_id = f"LOT-{int(found.group(1)):04d}"
            if lot_id in lots:
                return {"lot": lots[lot_id], "method": f"lot number {found.group(0).strip()}"}
        if candidate is lot_ref and re.fullmatch(r"0*\d{2,4}", candidate.strip()):
            lot_id = f"LOT-{int(candidate):04d}"
            if lot_id in lots:
                return {"lot": lots[lot_id], "method": f"lot number {candidate}"}
    plate = norm_vehicle(vehicle or "")
    whole = norm_vehicle(text)
    for lot in lots.values():
        v = norm_vehicle(lot["vehicle"])
        if v and (v == plate or v in whole):
            return {"lot": lot, "method": f"vehicle {lot['vehicle']}"}
    return None


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1.0)


def match_commodity(state: dict[str, Any], term: str | None, text: str) -> dict[str, Any]:
    """Exact alias in the text first (कांदा, pyaaz, kanda → ONION); otherwise bge-m3 similarity to the aliases."""
    commodities = list(state["commodities"].values())
    for c in commodities:
        if any(_mentions(term or "", a) or _mentions(text, a) for a in c["aliases"]):
            alias = next(a for a in c["aliases"] if _mentions(term or "", a) or _mentions(text, a))
            return {"status": "matched", "code": c["code"], "confidence": 1.0, "method": f"alias '{alias}'"}
    if not term:
        return {"status": "no_match", "code": None, "confidence": 0.0, "method": "no crop named"}
    labels = [(c["code"], a) for c in commodities for a in c["aliases"]]
    vectors = sie.encode(model("embed"), "match the crop name", [term] + [a for _, a in labels])
    sims = [_cosine(vectors[0], v) for v in vectors[1:]]
    best = max(range(len(labels)), key=lambda i: sims[i])
    if sims[best] >= 0.75:
        return {"status": "matched", "code": labels[best][0], "confidence": round(sims[best], 4),
                "method": f"bge-m3 nearest alias '{labels[best][1]}'"}
    return {"status": "no_match", "code": None, "confidence": round(sims[best], 4),
            "method": f"'{term}' is not close to any crop in the list"}
