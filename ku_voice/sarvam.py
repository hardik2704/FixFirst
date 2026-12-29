"""Sarvam speech. The API key stays on the server."""

from __future__ import annotations

import base64

import httpx

from .config import Settings


class SarvamError(RuntimeError):
    pass


def transcribe(settings: Settings, audio: bytes, filename: str, content_type: str) -> str:
    if not settings.sarvam_api_key:
        raise SarvamError("SARVAM_API_KEY is not set")
    files = {"file": (filename or "turn.webm", audio, content_type or "application/octet-stream")}
    data = {
        "model": settings.stt_model,
        "mode": settings.stt_mode,
        "language_code": "unknown",
    }
    headers = {"api-subscription-key": settings.sarvam_api_key}
    with httpx.Client(timeout=30.0) as client:
        response = client.post("https://api.sarvam.ai/speech-to-text", headers=headers, data=data, files=files)
    if response.status_code >= 300:
        raise SarvamError(f"speech-to-text failed ({response.status_code})")
    text = (response.json() or {}).get("transcript") or ""
    return text.strip()


def speak(settings: Settings, text: str, language: str) -> bytes:
    if not settings.sarvam_api_key:
        raise SarvamError("SARVAM_API_KEY is not set")
    payload = {
        "text": text[:2400],
        "language_code": "en-IN" if language == "en" else "hi-IN",
        "model": settings.tts_model,
        "speaker": settings.tts_speaker,
        "speech_sample_rate": 22050,
        "output_audio_codec": "wav",
    }
    headers = {"api-subscription-key": settings.sarvam_api_key, "Content-Type": "application/json"}
    with httpx.Client(timeout=30.0) as client:
        response = client.post("https://api.sarvam.ai/text-to-speech", headers=headers, json=payload)
    if response.status_code >= 300:
        raise SarvamError(f"text-to-speech failed ({response.status_code})")
    audios = (response.json() or {}).get("audios") or []
    if not audios:
        raise SarvamError("text-to-speech returned no audio")
    return base64.b64decode(audios[0])
