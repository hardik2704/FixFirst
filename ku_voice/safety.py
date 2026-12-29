from __future__ import annotations

import re
from pathlib import Path

import yaml

NEGATIONS = ("no ", "nahi", "nahin", "not ", "नहीं", "ना ")


def load_safety(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _negated(text: str, index: int) -> bool:
    window = text[max(0, index - 18):index]
    return any(token in window for token in NEGATIONS)


def _mentioned(text: str, phrase: str) -> int:
    """Return the start index of a hazard phrase, or -1.

    Short words must be whole words, so 'aag' does not match 'aage' or 'daag'.
    """
    phrase = phrase.lower().strip()
    if not phrase:
        return -1
    if re.search(r"[a-z0-9]", phrase):
        found = re.search(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", text)
        return found.start() if found else -1
    return text.find(phrase)


def screen(text: str, safety: dict) -> str | None:
    low = f" {text.lower()} "
    hazards = safety.get("hazards") or {}
    for kind in safety.get("priority") or hazards:
        spec = hazards.get(kind) or {}
        for word in spec.get("words") or []:
            at = _mentioned(low, str(word))
            if at >= 0 and not _negated(low, at):
                return kind
    return None


def hazard_line(safety: dict, kind: str, language: str) -> str:
    spec = (safety.get("hazards") or {}).get(kind) or {}
    say = spec.get("say") or {}
    return str(say.get(language) or say.get("hi") or "")
