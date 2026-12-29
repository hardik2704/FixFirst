"""Plug-and-play playbooks. Every YAML file in knowledge/playbooks is loaded."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml


class PlaybookError(ValueError):
    pass


@dataclass
class Outcome:
    name: str
    label: str
    next: str | None = None
    hazard: str | None = None


@dataclass
class Node:
    id: str
    say_hi: str
    say_en: str
    kind: str
    outcomes: dict[str, Outcome] = field(default_factory=dict)
    likely_cause: str = ""
    technician_note: str = ""
    resolution: str = ""


@dataclass
class Playbook:
    id: str
    appliance: str
    title_hi: str
    title_en: str
    match: list[str]
    entry: str
    nodes: dict[str, Node]
    path: str


DEFAULT_MATCH = {
    "ac": ["ac", "एसी", "air conditioner", "split", "hawa kam", "low air", "cooling kam", "garam hawa", "bahar wala unit", "outdoor unit"],
    "fridge": ["fridge", "फ्रिज", "refrigerator", "baraf", "freezer"],
    "washer": ["washing", "washer", "वाशिंग", "kapde saaf", "washing machine"],
    "microwave": ["microwave", "माइक्रोवेव"],
    "water_purifier": ["purifier", "ro", "aquaguard", "प्यूरीफायर", "tds"],
    "furniture": ["sofa", "bed", "table", "chair", "सोफा", "बेड", "furniture"],
}


def _say(node: dict, lang: str) -> str:
    say = node.get("say") or {}
    return str(say.get(lang) or "").strip()


def load_playbook(path: Path) -> Playbook:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise PlaybookError(f"{path.name}: playbook must be a mapping")
    pid = str(raw.get("id") or "").strip()
    appliance = str(raw.get("appliance") or "").strip()
    nodes_raw = raw.get("nodes") or {}
    entry = str(raw.get("entry") or raw.get("triage_node") or "").strip()
    if not pid or not appliance or not entry or not isinstance(nodes_raw, dict):
        raise PlaybookError(f"{path.name}: id, appliance, entry and nodes are required")
    title = raw.get("title") or {}
    match = [str(x).lower() for x in (raw.get("match") or DEFAULT_MATCH.get(appliance) or [appliance])]
    nodes: dict[str, Node] = {}
    for nid, node in nodes_raw.items():
        if not isinstance(node, dict):
            raise PlaybookError(f"{path.name}: node {nid} must be a mapping")
        outcomes = {}
        for name, outcome in (node.get("outcomes") or {}).items():
            if not isinstance(outcome, dict):
                raise PlaybookError(f"{path.name}: outcome {nid}.{name} must be a mapping")
            outcomes[str(name)] = Outcome(
                name=str(name),
                label=str(outcome.get("label") or name),
                next=outcome.get("next"),
                hazard=outcome.get("hazard"),
            )
        nodes[str(nid)] = Node(
            id=str(nid),
            say_hi=_say(node, "hi"),
            say_en=_say(node, "en"),
            kind=str(node.get("kind") or ("ask" if outcomes else "end")),
            outcomes=outcomes,
            likely_cause=str(node.get("likely_cause") or ""),
            technician_note=str(node.get("technician_note") or ""),
            resolution=str(node.get("resolution") or ""),
        )
    book = Playbook(
        id=pid,
        appliance=appliance,
        title_hi=str(title.get("hi") or pid),
        title_en=str(title.get("en") or pid),
        match=match,
        entry=entry,
        nodes=nodes,
        path=path.name,
    )
    errors = validate(book)
    if errors:
        raise PlaybookError(f"{path.name}: " + "; ".join(errors))
    return book


def validate(book: Playbook) -> list[str]:
    errors: list[str] = []
    if book.entry not in book.nodes:
        errors.append(f"entry {book.entry} is missing")
    for node in book.nodes.values():
        if node.kind == "ask" and (not node.say_hi or not node.say_en):
            errors.append(f"{node.id} is missing a spoken line")
        for outcome in node.outcomes.values():
            if outcome.hazard:
                continue
            if not outcome.next or outcome.next not in book.nodes:
                errors.append(f"{node.id}.{outcome.name} leads nowhere")
    # Reachability from entry.
    seen = set()
    stack = [book.entry]
    while stack:
        nid = stack.pop()
        if nid in seen or nid not in book.nodes:
            continue
        seen.add(nid)
        for outcome in book.nodes[nid].outcomes.values():
            if outcome.next:
                stack.append(outcome.next)
    missing = sorted(set(book.nodes) - seen)
    if missing:
        errors.append("unreachable: " + ", ".join(missing))
    return errors


def load_library(folder: Path) -> dict[str, Playbook]:
    books: dict[str, Playbook] = {}
    for path in sorted(folder.glob("*.yaml")):
        book = load_playbook(path)
        if book.id in books:
            raise PlaybookError(f"duplicate playbook id {book.id}")
        books[book.id] = book
    if not books:
        raise PlaybookError(f"no playbooks in {folder}")
    return books


def _mentions(text: str, token: str) -> bool:
    """Short words must be whole words. 'ro' must not match inside 'problems'."""
    token = token.lower().strip()
    if not token:
        return False
    if re.search(r"[a-z0-9]", token) and len(token) <= 4:
        return re.search(rf"(?<![a-z0-9]){re.escape(token)}(?![a-z0-9])", text) is not None
    return token in text


def find_playbook(books: dict[str, Playbook], text: str) -> Playbook | None:
    low = text.lower()
    scored: list[tuple[int, Playbook]] = []
    for book in books.values():
        matched = [token for token in book.match if _mentions(low, token)]
        if matched:
            scored.append((max(len(token) for token in matched), book))
    if not scored:
        return None
    # Two named products must be clarified. Do not silently pick one.
    if len(scored) > 1:
        return None
    return scored[0][1]
