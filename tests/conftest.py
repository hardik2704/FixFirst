from pathlib import Path

import pytest

from ku_voice.config import ROOT, Settings
from ku_voice.server import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        sarvam_api_key="",
        stt_model="saaras:v4",
        stt_mode="codemix",
        tts_model="bulbul:v3",
        tts_speaker="priya",
        ku_summary_url="",
        ku_summary_secret="",
        rentbasket_api_url="",
        port=7860,
        playbook_dir=ROOT / "knowledge" / "playbooks",
        safety_path=ROOT / "knowledge" / "safety.yaml",
        data_dir=tmp_path,
    )


@pytest.fixture
def app(settings: Settings):
    return create_app(settings)
