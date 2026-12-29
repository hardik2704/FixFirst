from __future__ import annotations

import base64

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .brain import Brain
from .config import ROOT, Settings, get_settings
from .ku_handoff import deliver, read_outbox
from .playbooks import load_library
from .rentbasket import product_id_for
from .safety import load_safety
from .sarvam import SarvamError, speak, transcribe
from .store import CallStore
from .summary import build_summary


class StartCall(BaseModel):
    phone: str = ""
    name: str = ""


class TextTurn(BaseModel):
    text: str


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    books = load_library(settings.playbook_dir)
    safety = load_safety(settings.safety_path)
    brain = Brain(books, safety)
    store = CallStore()
    outbox = settings.data_dir / "outbox.json"
    app = FastAPI(title="RentBasket Ku voice")
    app.state.settings = settings
    app.state.brain = brain
    app.state.store = store
    app.state.books = books

    web = ROOT / "web"
    app.mount("/static", StaticFiles(directory=web), name="static")

    @app.get("/")
    def index():
        return FileResponse(web / "index.html")

    @app.get("/api/config")
    def config():
        return {
            "agent": "Ku",
            "company": "RentBasket",
            "voice": bool(settings.sarvam_api_key),
            "playbooks": [
                {"id": b.id, "appliance": b.appliance, "file": b.path}
                for b in books.values()
            ],
        }

    @app.post("/api/calls")
    def start(body: StartCall):
        call, line = brain.start(store.new_id(), phone=body.phone.strip(), name=body.name.strip())
        store.put(call)
        return _payload(call, line, settings)

    @app.post("/api/calls/{call_id}/text")
    def text_turn(call_id: str, body: TextTurn):
        call = _call(store, call_id)
        line = brain.turn(call, body.text)
        handoff = _maybe_handoff(call, settings, outbox)
        return _payload(call, line, settings, handoff)

    @app.post("/api/calls/{call_id}/audio")
    async def audio_turn(call_id: str, file: UploadFile = File(...)):
        call = _call(store, call_id)
        audio = await file.read()
        if not audio:
            raise HTTPException(400, "empty audio")
        try:
            heard = transcribe(settings, audio, file.filename or "turn.webm", file.content_type or "")
        except SarvamError as exc:
            raise HTTPException(503, str(exc)) from exc
        line = brain.turn(call, heard)
        handoff = _maybe_handoff(call, settings, outbox)
        payload = _payload(call, line, settings, handoff)
        payload["heard"] = heard
        return payload

    @app.post("/api/calls/{call_id}/end")
    def end_call(call_id: str, phone: str = Form("")):
        call = _call(store, call_id)
        if phone.strip():
            call.phone = phone.strip()
        if not call.closed:
            call.closed = True
            call.outcome = call.outcome if call.outcome != "in_progress" else "ended"
            if not call.reference:
                brain._seq += 1
                call.reference = f"KU-{brain._seq}"
        handoff = _maybe_handoff(call, settings, outbox, force=True)
        return {"call_id": call.id, "summary": build_summary(call), "handoff": handoff}

    @app.get("/api/calls/{call_id}")
    def get_call(call_id: str):
        call = _call(store, call_id)
        return {
            "call_id": call.id,
            "closed": call.closed,
            "outcome": call.outcome,
            "reference": call.reference,
            "transcript": call.transcript,
        }

    @app.get("/api/outbox")
    def outbox_view():
        return {"messages": read_outbox(outbox)}

    return app


def _call(store: CallStore, call_id: str):
    call = store.get(call_id)
    if not call:
        raise HTTPException(404, "unknown call")
    return call


def _maybe_handoff(call, settings: Settings, outbox, force: bool = False):
    if not call.closed and not force:
        return None
    if getattr(call, "_handed", False) and not force:
        return None
    if not call.product_id:
        call.product_id = product_id_for(settings.rentbasket_api_url, call.phone, call.product)
    summary = build_summary(call)
    record = deliver(
        summary,
        url=settings.ku_summary_url,
        secret=settings.ku_summary_secret,
        outbox_path=outbox,
    )
    call._handed = True
    return {"status": record["status"], "message": summary["message"]}


def _payload(call, line: str, settings: Settings, handoff=None) -> dict:
    audio_b64 = None
    voice_error = None
    if settings.sarvam_api_key and line:
        try:
            audio_b64 = base64.b64encode(speak(settings, line, call.language)).decode("ascii")
        except SarvamError as exc:
            voice_error = str(exc)
    return {
        "call_id": call.id,
        "reply": line,
        "language": call.language,
        "closed": call.closed,
        "outcome": call.outcome,
        "reference": call.reference,
        "audio_wav_base64": audio_b64,
        "voice_error": voice_error,
        "handoff": handoff,
    }
