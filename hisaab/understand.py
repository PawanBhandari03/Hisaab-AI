"""What the message is about (intent) and its typed fields, each value checked against the source text."""

from __future__ import annotations

import re
from typing import Any

from . import llm, sie
from .config import model
from .textutil import DEVANAGARI, numbers_in, sound, squash

INTENTS = {
    "payout_query": ("a farmer asks when he will be paid, how much, or about his money (paisa, paise, पैसे, hisaab), "
                     "even if he also says his produce came or was delivered earlier"),
    "price_query": "a farmer asks about today's rate or when his produce will be sold",
    "arrival": ("a farmer announces he is bringing or sending produce (bags) to the market now or today, "
                "and is not asking about money"),
    "weighbridge_slip": "a weighbridge (kanta) slip with gross, tare and net weight",
    "sale_note": "a buyer's or auction note that a lot was sold at a rate per quintal",
    "other": "anything else",
}

FIELDS = {
    "farmer_name": "name of the farmer or seller (not the buyer)",
    "father_name": "father's name of the farmer",
    "village": "village or town the farmer is from",
    "commodity": "crop or produce, e.g. onion, kanda, pyaaz, potato, batata",
    "bags": "number of bags or sacks (bori, goni, katta)",
    "rate": "price in rupees per quintal",
    "lot_ref": "lot number",
    "vehicle": "vehicle registration number like MH12 AB 1234",
    "buyer_name": "name of the buyer or trading company",
    "slip_no": "weighbridge slip number",
    "gross_kg": "gross weight in kg",
    "tare_kg": "tare or empty weight in kg",
    "net_kg": "net weight in kg",
}
NUMERIC = {"bags", "rate", "gross_kg", "tare_kg", "net_kg"}
IMAGE_INTENTS = ("weighbridge_slip", "sale_note", "other")
TEXT_INTENTS = ("payout_query", "price_query", "arrival", "sale_note", "other")
MIN_INTENT_PROB = 0.40


def classify(text: str, channel: str) -> dict[str, Any]:
    if channel == "csv":
        return {"label": "payment_export", "by": "file type (bank CSV)", "probabilities": {"payment_export": 1.0}}
    labels = IMAGE_INTENTS if channel == "photo" else TEXT_INTENTS
    schema = {"intent": {"type": "choice", "instructions": "What is this message to a mandi commission agent about?",
                         "criteria": {k: INTENTS[k] for k in labels}}}
    try:
        reply = sie.extract(model("intent"), "classify the intent", text=text[:2000], output_schema=schema)
        answer = (reply.get("data") or {}).get("intent") or {}
        probabilities = {k: round(float(v), 4) for k, v in (answer.get("probabilities") or {}).items()}
        label = max(probabilities, key=probabilities.get) if probabilities else "other"
        ranked = sorted(probabilities.values(), reverse=True)
        clear = len(ranked) < 2 or ranked[0] - ranked[1] >= 0.10  # a near tie is not a decision: the LLM reader breaks it
        return {"label": label, "by": model("intent"), "probabilities": probabilities,
                "confident": probabilities.get(label, 0) >= MIN_INTENT_PROB and clear}
    except Exception as error:  # the LLM reader below also proposes an intent
        return {"label": "other", "by": model("intent"), "probabilities": {}, "confident": False,
                "error": f"{type(error).__name__}: {str(error)[:160]}"}


def _in_source(name: str, value: str, text: str) -> bool:
    if name in NUMERIC:
        digits = value.replace(",", "")
        return bool(re.fullmatch(r"\d+(\.\d+)?", digits)) and digits in numbers_in(text)
    # Sound-alike spelling counts: the reader writes इरफान where whisper wrote इर्फान.
    return bool(squash(value)) and (squash(value) in squash(text) or sound(value) in sound(text))


def _clean(name: str, value: Any) -> str | None:
    if value is None:
        return None
    value = str(value).strip().strip(",.;:")
    if not value or value.casefold() in ("null", "none", "n/a"):
        return None
    if name in NUMERIC:
        found = numbers_in(value)
        return found[0] if found else None
    return value


def _gliner(text: str) -> dict[str, str]:
    schema = {"type": "object", "properties": {k: {"type": "string", "description": d} for k, d in FIELDS.items()}}
    try:
        reply = sie.extract(model("fields"), "extract typed fields", text=text[:3000], output_schema=schema)
    except Exception as error:
        if "conserved billing settlement" in str(error):  # SIE Serverless's reply when nothing is found
            return {}
        raise
    return {k: v for k, v in (reply.get("data") or {}).items() if isinstance(v, str)}


def _llm_reader(text: str, channel: str) -> tuple[dict[str, Any], str]:
    keys = ", ".join(FIELDS)
    options = IMAGE_INTENTS if channel == "photo" else TEXT_INTENTS
    meanings = "".join(f"- {k}: {INTENTS[k]}\n" for k in options)
    prompt = (
        "You read messages sent to a farm-produce commission agent (arhtiya) in Maharashtra, India. They may be in "
        "Marathi, Hindi, Hinglish or English, from voice notes, photos of slips or chat.\n"
        f"Return one JSON object with these keys: {keys}, intent.\n"
        "Rules: copy each value exactly as it is written in the text, in its original script and spelling. "
        "Do not translate, convert units or compute anything. Use null when a value is not in the text. "
        f"intent is one of: {', '.join(options)}. Meanings:\n{meanings}\nTEXT:\n{text[:3000]}"
    )
    return llm.read_json("read fields from the original script", prompt)


def extract_fields(text: str, channel: str, intent: str) -> dict[str, Any]:
    """Fields with provenance. gliner2 first; the LLM reader fills what is missing for Devanagari text, documents
    and anything gliner2 left out. A value not found in the source text is dropped, whoever proposed it."""
    fields: dict[str, dict[str, Any]] = {}
    dropped: list[str] = []

    def take(name: str, raw: Any, by: str) -> None:
        if name not in FIELDS or name in fields:
            return
        value = _clean(name, raw)
        if value is None:
            return
        if _in_source(name, value, text):
            fields[name] = {"value": value, "by": by}
        else:
            dropped.append(f"{name}='{value}' from {by}: not in the message")

    try:
        for name, value in _gliner(text).items():
            take(name, value, model("fields"))
    except Exception as error:  # the LLM reader below still runs
        dropped.append(f"{model('fields')} failed: {type(error).__name__}: {str(error)[:120]}")

    llm_intent = None
    wanted = {"weighbridge_slip": {"net_kg", "gross_kg", "tare_kg", "vehicle"}, "sale_note": {"rate", "buyer_name"},
              "arrival": {"bags", "commodity"}}.get(intent, set()) | {"farmer_name"}
    needs_llm = bool(DEVANAGARI.search(text)) or channel == "photo" or intent == "other" or not wanted <= set(fields)
    llm_by = None
    if needs_llm:
        try:
            data, llm_by = _llm_reader(text, channel)
            llm_intent = data.get("intent")
            for name in FIELDS:
                take(name, data.get(name), llm_by)
        except Exception as error:
            dropped.append(f"LLM reader unavailable: {str(error)[:160]}")
    return {"fields": fields, "dropped": dropped, "llm_intent": llm_intent, "llm_by": llm_by}


def value(found: dict[str, Any], name: str) -> str | None:
    entry = found["fields"].get(name)
    return entry["value"] if entry else None


def number(found: dict[str, Any], name: str) -> float | None:
    raw = value(found, name)
    return float(raw) if raw is not None else None
