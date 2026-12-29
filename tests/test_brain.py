from ku_voice.brain import Brain
from ku_voice.config import ROOT
from ku_voice.playbooks import load_library
from ku_voice.safety import load_safety, screen


def brain() -> Brain:
    return Brain(load_library(ROOT / "knowledge" / "playbooks"), load_safety(ROOT / "knowledge" / "safety.yaml"))


def test_ac_not_cooling_raises_a_ticket():
    agent = brain()
    call, greeting = agent.start("c1", phone="9800000001", name="Asha")
    assert "Ku" in greeting
    assert "FixFirst" not in greeting
    reply = agent.turn(call, "AC thanda nahi kar raha")
    assert call.closed
    assert call.outcome == "ticket"
    assert call.reference.startswith("KU-")
    assert "KU-" in reply
    assert "FixFirst" not in reply


def test_weak_airflow_starts_the_filter_steps():
    agent = brain()
    call, _ = agent.start("c2")
    reply = agent.turn(call, "AC se hawa kam aa rahi hai, filter jaam")
    assert not call.closed
    assert call.node_id == "ac04_near"
    assert "AC" in reply or "ac" in reply.lower() or "पास" in reply or "near" in reply.lower()


def test_furniture_sofa_is_a_ticket():
    agent = brain()
    call, _ = agent.start("c3")
    agent.turn(call, "sofa ka pair toot gaya")
    assert call.closed
    assert call.product == "furniture"
    assert call.outcome == "ticket"


def test_gas_smell_stops_the_call_and_never_mentions_a_switch_on():
    agent = brain()
    call, _ = agent.start("c4")
    reply = agent.turn(call, "gas ki smell aa rahi hai")
    assert call.outcome == "urgent"
    assert "1906" in reply
    assert "switch on" not in reply.lower() or "मत" in reply or "Do not switch" in reply


def test_ac_sentence_is_not_lost_inside_the_word_problems():
    agent = brain()
    call, _ = agent.start("c5", name="Hardy")
    reply = agent.turn(call, "My AC is creating problems")
    assert call.product == "ac"
    assert not call.closed
    assert "Which item" not in reply
    assert "AC" in reply
    reply = agent.turn(call, "not cooling")
    assert call.closed
    assert call.product == "ac"
    assert call.issue.startswith("AC-01")
    bye = agent.turn(call, "ok bye")
    assert "Always happy to serve" in bye
    assert "Hardy" in bye
    assert "complete ho chuki" not in bye


def test_safety_ignores_a_denial():
    safety = load_safety(ROOT / "knowledge" / "safety.yaml")
    assert screen("no smoke, no sparks", safety) is None
    assert screen("chingari aa rahi hai", safety) == "electrical"
