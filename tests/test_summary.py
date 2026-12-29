from ku_voice.brain import Brain, Call
from ku_voice.config import ROOT
from ku_voice.ku_handoff import deliver, read_outbox
from ku_voice.playbooks import load_library
from ku_voice.safety import load_safety
from ku_voice.summary import build_summary


def test_summary_is_from_ku_and_hides_internal_names(tmp_path):
    agent = Brain(load_library(ROOT / "knowledge" / "playbooks"), load_safety(ROOT / "knowledge" / "safety.yaml"))
    call, _ = agent.start("c1", phone="9800000001", name="Asha")
    agent.turn(call, "fridge thanda nahi kar raha")
    summary = build_summary(call)
    assert "I am Ku from Rentbasket" in summary["message"]
    assert "Product ID :" in summary["message"]
    assert "Always Happy to Serve!" in summary["message"]
    assert "Ku" in summary["message"]
    assert "FixFirst" not in summary["message"]
    assert "Post Sales" not in summary["message"]
    assert summary["reference"].startswith("KU-")
    record = deliver(summary, url="", secret="", outbox_path=tmp_path / "outbox.json")
    assert record["status"] == "queued"
    assert read_outbox(tmp_path / "outbox.json")[0]["summary"]["phone"] == "9800000001"


def test_summary_without_a_phone_is_held(tmp_path):
    call = Call(id="x", customer_name="Asha", product="ac", issue="not cooling", reference="KU-1", outcome="ticket", closed=True)
    summary = build_summary(call)
    record = deliver(summary, url="", secret="", outbox_path=tmp_path / "outbox.json")
    assert record["status"] == "held_no_phone"
