"""Hisaab AI web app: inbox → cases → approvals, over the pipeline. Run: python -m hisaab.app"""

from __future__ import annotations

import threading
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import ingest, ledger, pipeline, sie
from .config import INBOX, ROOT, RUNTIME, model
from .prices import reference_price

WEB = ROOT / "web"
UPLOADS = RUNTIME / "uploads"
MAX_UPLOAD = 20 * 1024 * 1024
_work = threading.Lock()  # one case at a time keeps the books consistent

app = FastAPI(title="Hisaab AI")
app.mount("/static", StaticFiles(directory=WEB), name="static")


PAGES = {"/": "index.html", "/app": "app.html", "/approvals": "approvals.html", "/ledger": "ledger.html",
         "/prices": "prices.html", "/activity": "activity.html"}


def _page(name: str):
    return lambda: FileResponse(WEB / name)


for _route, _name in PAGES.items():
    app.add_api_route(_route, _page(_name), methods=["GET"], include_in_schema=False)


@app.get("/media/{name}")
def media(name: str) -> FileResponse:
    for folder in (INBOX, UPLOADS):
        path = (folder / name).resolve()
        if path.parent == folder.resolve() and path.is_file():
            return FileResponse(path)
    raise HTTPException(404, "no such file")


def _summary(state: dict[str, Any]) -> dict[str, Any]:
    cases = state["cases"]
    messages = []
    for msg in state["messages"]:
        case = cases.get(f"C-{msg['id']}")
        status = case["decision"]["status"] if case else "new"
        if case and case["approval"]["state"] != "pending":
            status = case["approval"]["state"]
        messages.append(msg | {"case_status": status, "case_id": case["id"] if case else None,
                               "summary": case["decision"]["summary"] if case else ""})
    pending = [c for c in cases.values() if c["approval"]["state"] == "pending" and c["decision"]["status"] == "ready"]
    return {"messages": messages, "lots": state["lots"], "farmers": state["farmers"], "buyers": state["buyers"],
            "commodities": state["commodities"],
            "outbox": state["outbox"][::-1], "audit": state["audit"][::-1][:200],
            "queue": [{"id": c["id"], "summary": c["decision"]["summary"], "action": c["decision"]["action"],
                       "money": bool(c.get("reply") and c["reply"].get("money")) or c["decision"]["action"] in
                       ("payout", "record_sale", "apply_payments")} for c in pending],
            "agent": __import__("hisaab.config", fromlist=["rules"]).rules()["agent"]}


@app.get("/api/state")
def get_state() -> dict[str, Any]:
    return _summary(ledger.load())


@app.get("/api/cases/{case_id}")
def get_case(case_id: str) -> dict[str, Any]:
    case = ledger.load()["cases"].get(case_id)
    if not case:
        raise HTTPException(404, "no such case")
    return case


def _process(message_id: str, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    with _work:
        state = ledger.load()
        message = next((m for m in state["messages"] if m["id"] == message_id), None)
        if not message:
            raise HTTPException(404, "no such message")
        old = state["cases"].get(f"C-{message_id}")
        if old and old["approval"]["state"] == "approved":
            raise HTTPException(409, "this case is already approved")
        case = pipeline.process(state, message, overrides)
        case["id"] = f"C-{message_id}"
        state["cases"][case["id"]] = case
        ledger.audit(state, "agent", "processed", f"{message_id} → {case['decision']['status']}: "
                     f"{case['decision']['summary']}", case["id"])
        ledger.save(state)
        return case


@app.post("/api/messages/{message_id}/process")
def process_message(message_id: str) -> dict[str, Any]:
    return _process(message_id)


@app.post("/api/cases/{case_id}/resolve")
def resolve(case_id: str, farmer_id: str = Form(...)) -> dict[str, Any]:
    state = ledger.load()
    if farmer_id not in state["farmers"]:
        raise HTTPException(400, "unknown farmer")
    ledger.audit(state, "person", "chose farmer", f"{case_id}: {farmer_id}", case_id)
    ledger.save(state)
    return _process(case_id.removeprefix("C-"), {"farmer_id": farmer_id})


@app.post("/api/cases/{case_id}/approve")
def approve(case_id: str, by: str = Form("agent")) -> dict[str, Any]:
    with _work:
        state = ledger.load()
        case = state["cases"].get(case_id)
        if not case:
            raise HTTPException(404, "no such case")
        if case["approval"]["state"] != "pending":
            raise HTTPException(409, f"case is already {case['approval']['state']}")
        if case["decision"]["status"] not in ("ready", "question") or (case["decision"]["status"] == "question"
                                                                        and case["changes"]):
            raise HTTPException(409, f"a {case['decision']['status']} case can't be approved")
        done = pipeline.apply(state, case)
        case["approval"] = {"state": "approved", "by": by, "at": ledger.now(), "done": done}
        ledger.audit(state, by, "approved", "; ".join(done) or "reply sent", case_id)
        ledger.save(state)
        return case


@app.post("/api/cases/{case_id}/reject")
def reject(case_id: str, note: str = Form(""), by: str = Form("agent")) -> dict[str, Any]:
    with _work:
        state = ledger.load()
        case = state["cases"].get(case_id)
        if not case or case["approval"]["state"] != "pending":
            raise HTTPException(409, "nothing to reject")
        case["approval"] = {"state": "rejected", "by": by, "at": ledger.now(), "note": note}
        ledger.audit(state, by, "rejected", note or "rejected", case_id)
        ledger.save(state)
        return case


@app.post("/api/messages")
async def new_message(text: str = Form(""), from_name: str = Form("Unknown sender"), from_phone: str = Form(""),
                      file: UploadFile | None = File(None)) -> dict[str, Any]:
    name = None
    if file and file.filename:
        suffix = Path(file.filename).suffix.lower()
        try:
            ingest.channel_for(Path(file.filename), text)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        data = await file.read()
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "file too large (20 MB max)")
        UPLOADS.mkdir(parents=True, exist_ok=True)
        name = f"{uuid.uuid4().hex[:12]}{suffix}"
        (UPLOADS / name).write_bytes(data)
    if not name and not text.strip():
        raise HTTPException(400, "send some text or a file")
    with _work:
        state = ledger.load()
        message = {"id": f"M-{len(state['messages']) + 1:02d}", "from_name": from_name.strip() or "Unknown sender",
                   "from_phone": from_phone.strip(), "sent_at": ledger.now(), "text": text.strip(),
                   "channel": ingest.channel_for(Path(name) if name else None, text),
                   **({"file": str(UPLOADS / name)} if name else {})}
        state["messages"].append(message)
        ledger.audit(state, "whatsapp", "received", f"{message['id']} from {message['from_name']}")
        ledger.save(state)
        return message


@app.post("/api/reset")
def reset() -> dict[str, Any]:
    with _work:
        return _summary(ledger.reset())


@app.get("/api/prices/{commodity}")
def prices(commodity: str) -> dict[str, Any]:
    return reference_price(commodity)


_warm: dict[str, Any] = {"running": False, "done": []}


@app.post("/api/warmup")
def warmup() -> dict[str, Any]:
    """Cold SIE models can take a minute to start; touch each one before a demo."""
    if _warm["running"]:
        return _warm

    def run() -> None:
        _warm.update(running=True, done=[])
        jobs = [("translate_fast", lambda: sie.client().generate(model("translate_fast"), "<2mr> warm up",
                                                                  max_new_tokens=8)),
                ("translate_good", lambda: sie.client().chat_completions(model("translate_good"), [
                    {"role": "user", "content": "Translate into Marathi: hello"}], max_completion_tokens=16)),
                ("llm", lambda: sie.client().chat_completions(model("llm"), [{"role": "user", "content": "hi"}],
                                                              max_completion_tokens=4)),
                ("guard", lambda: sie.client().chat_completions(model("guard"), [{"role": "user", "content": "hi"}],
                                                                max_completion_tokens=8))]
        for role, job in jobs:
            try:
                job()
                _warm["done"].append(model(role))
            except Exception as error:  # report and keep warming the others
                _warm["done"].append(f"{model(role)} failed: {str(error)[:80]}")
        _warm["running"] = False

    threading.Thread(target=run, daemon=True).start()
    return {"running": True, "done": []}


@app.get("/api/warmup")
def warmup_status() -> dict[str, Any]:
    return _warm


@app.exception_handler(Exception)
def on_error(_, error: Exception) -> JSONResponse:
    return JSONResponse({"detail": f"{type(error).__name__}: {str(error)[:300]}"}, status_code=500)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
