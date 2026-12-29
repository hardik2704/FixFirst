from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    sarvam_api_key: str
    stt_model: str
    stt_mode: str
    tts_model: str
    tts_speaker: str
    ku_summary_url: str
    ku_summary_secret: str
    rentbasket_api_url: str
    port: int
    playbook_dir: Path
    safety_path: Path
    data_dir: Path


def get_settings() -> Settings:
    return Settings(
        sarvam_api_key=os.getenv("SARVAM_API_KEY", "").strip(),
        stt_model=os.getenv("SARVAM_STT_MODEL", "saaras:v4"),
        stt_mode=os.getenv("SARVAM_STT_MODE", "codemix"),
        tts_model=os.getenv("SARVAM_TTS_MODEL", "bulbul:v3"),
        tts_speaker=os.getenv("SARVAM_TTS_SPEAKER", "priya"),
        ku_summary_url=os.getenv("KU_SUMMARY_URL", "").strip(),
        ku_summary_secret=os.getenv("KU_SUMMARY_SECRET", "").strip(),
        rentbasket_api_url=os.getenv("RENTBASKET_API_URL", "").strip(),
        port=int(os.getenv("PORT", "7860")),
        playbook_dir=ROOT / "knowledge" / "playbooks",
        safety_path=ROOT / "knowledge" / "safety.yaml",
        data_dir=ROOT / "data",
    )
