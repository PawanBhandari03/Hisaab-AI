"""The agent's books: farmers, buyers, lots, commodities, cases and an audit log, kept in one JSON file."""

from __future__ import annotations

import contextvars
import csv
import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import DATA, RUNTIME

STATE_PATH = RUNTIME / "state.json"
_lock = threading.RLock()
# In demo mode every visitor gets their own copy of the books, keyed by a session cookie (see app.py).
SESSION: contextvars.ContextVar[str | None] = contextvars.ContextVar("session", default=None)


def state_path() -> Path:
    session = SESSION.get()
    return RUNTIME / "sessions" / f"{session}.json" if session else STATE_PATH


def _csv(name: str) -> list[dict[str, str]]:
    with (DATA / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _num(value: str) -> float | None:
    return float(value) if value not in ("", None) else None


def seed_state() -> dict[str, Any]:
    farmers = {}
    for row in _csv("farmers.csv"):
        row["nicknames"] = [n for n in row["nicknames"].split("|") if n]
        row["advance_outstanding"] = float(row["advance_outstanding"] or 0)
        farmers[row["farmer_id"]] = row
    buyers = {}
    for row in _csv("buyers.csv"):
        row["aliases"] = [a for a in row["aliases"].split("|") if a]
        row["credit_limit"] = float(row["credit_limit"])
        row["outstanding"] = float(row["outstanding"])
        buyers[row["buyer_id"]] = row
    commodities = {}
    for row in _csv("commodities.csv"):
        row["aliases"] = [a for a in row["aliases"].split("|") if a]
        row["kg_per_bag_min"], row["kg_per_bag_max"] = float(row["kg_per_bag_min"]), float(row["kg_per_bag_max"])
        commodities[row["code"]] = row
    lots = {}
    for row in _csv("lots.csv"):
        row["bags"] = int(row["bags"])
        row["net_kg"] = _num(row["net_kg"])
        row["rate_per_quintal"] = _num(row["rate_per_quintal"])
        row["buyer_id"] = row["buyer_id"] or None
        lots[row["lot_id"]] = row
    inbox_path = DATA / "inbox" / "inbox.json"
    messages = json.loads(inbox_path.read_text(encoding="utf-8")) if inbox_path.exists() else []
    return {"farmers": farmers, "buyers": buyers, "commodities": commodities, "lots": lots, "messages": messages,
            "cases": {}, "outbox": [], "audit": [], "seeded_at": now()}


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load() -> dict[str, Any]:
    with _lock:
        path = state_path()
        if not path.exists():
            save(seed_state())
        return json.loads(path.read_text(encoding="utf-8"))


def save(state: dict[str, Any]) -> None:
    with _lock:
        path = state_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(path)


def reset() -> dict[str, Any]:
    state = seed_state()
    save(state)
    return state


def audit(state: dict[str, Any], actor: str, action: str, detail: str, case_id: str | None = None) -> None:
    state["audit"].append({"at": now(), "actor": actor, "action": action, "detail": detail, "case": case_id})


def next_lot_id(state: dict[str, Any]) -> str:
    numbers = [int(lot_id.split("-")[1]) for lot_id in state["lots"]]
    return f"LOT-{max(numbers, default=400) + 1:04d}"
