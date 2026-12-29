from pathlib import Path

import pytest

from ku_voice.config import ROOT
from ku_voice.playbooks import PlaybookError, find_playbook, load_library, load_playbook


def test_every_shipped_playbook_loads():
    books = load_library(ROOT / "knowledge" / "playbooks")
    assert set(books) >= {
        "ac_not_cooling",
        "fridge_not_cooling",
        "washer_problem",
        "microwave_problem",
        "water_purifier_problem",
        "furniture_problem",
    }


def test_a_new_yaml_file_is_picked_up(tmp_path: Path):
    (tmp_path / "lamp.yaml").write_text(
        """
id: lamp_problem
appliance: lamp
match: [lamp, batti]
entry: triage
title: {en: Lamp, hi: Lamp}
nodes:
  triage:
    say: {en: "What is wrong with the lamp?", hi: "Lamp mein kya problem hai?"}
    outcomes:
      dead: {next: ticket, label: lamp not working}
  ticket:
    kind: escalate
    likely_cause: lamp
""",
        encoding="utf-8",
    )
    books = load_library(tmp_path)
    assert "lamp_problem" in books
    assert find_playbook(books, "meri lamp band hai").id == "lamp_problem"


def test_problems_does_not_count_as_the_purifier_word_ro():
    books = load_library(ROOT / "knowledge" / "playbooks")
    book = find_playbook(books, "My AC is creating problems")
    assert book is not None
    assert book.appliance == "ac"


def test_broken_outcome_is_rejected(tmp_path: Path):
    path = tmp_path / "bad.yaml"
    path.write_text(
        """
id: bad
appliance: lamp
entry: triage
nodes:
  triage:
    say: {en: Hello there friend, hi: Namaste ji}
    outcomes:
      dead: {next: missing, label: dead}
""",
        encoding="utf-8",
    )
    with pytest.raises(PlaybookError):
        load_playbook(path)
