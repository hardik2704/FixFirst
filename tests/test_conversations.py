"""Realistic RentBasket calls. Each case is a customer conversation, not a unit stub."""

from ku_voice.brain import Brain
from ku_voice.config import ROOT
from ku_voice.playbooks import load_library
from ku_voice.safety import load_safety
from ku_voice.summary import build_summary


def agent() -> Brain:
    return Brain(load_library(ROOT / "knowledge" / "playbooks"), load_safety(ROOT / "knowledge" / "safety.yaml"))


def run(lines, name="Asha"):
    brain = agent()
    call, replies = brain.start("t", phone="9800000001", name=name)
    spoken = [replies]
    for line in lines:
        spoken.append(brain.turn(call, line))
    return call, spoken


def test_vague_ac_complaint_asks_what_the_ac_is_doing():
    call, spoken = run(["My AC is creating problems"])
    assert call.product == "ac"
    assert not call.closed
    assert "AC" in spoken[-1]
    assert "Which item" not in spoken[-1]


def test_ac_not_cooling_hinglish_and_english():
    for line in ["AC thanda nahi kar raha", "AC not cooling", "cooling kam hai, garam hawa"]:
        call, _ = run([line])
        assert call.product == "ac", line
        assert call.outcome == "ticket", line
        assert call.issue.startswith("AC-01"), line


def test_ac_outdoor_unit_and_power_and_airflow():
    call, _ = run(["AC", "bahar wala unit band hai"])
    assert call.issue.startswith("AC-02")
    call, spoken = run(["AC on nahi ho raha"])
    assert not call.closed
    assert call.node_id == "ac03_socket"


def test_ac_power_no_no_raises_ac03_not_a_hazard():
    call, spoken = run(["AC not turning on", "no", "no"])
    assert call.hazard is None
    assert call.outcome == "ticket"
    assert "AC-03" in call.issue
    assert "1906" not in spoken[-1]


def test_ac_burnt_socket_is_urgent():
    call, spoken = run(["AC not turning on", "yes burnt"])
    assert call.outcome == "urgent"
    assert call.hazard == "electrical"


def test_ac_filter_self_fix_happy_path():
    call, spoken = run([
        "AC se hawa kam aa rahi hai",
        "haan",
        "ho gaya",
        "done",
        "done",
        "haan theek hai",
    ])
    assert call.outcome == "fixed_on_call", (call.outcome, call.node_id, spoken)
    assert call.product == "ac"


def test_ac_filter_not_near_goes_to_whatsapp_steps():
    call, _ = run(["AC low air", "not now, later"])
    assert call.outcome == "self_fix_whatsapp"


def test_ac_filter_partial_and_failed_fix_become_tickets():
    call, _ = run(["AC low air", "yes", "done", "done", "done", "better but not normal"])
    assert call.outcome == "ticket"
    assert "AC-04" in call.issue
    call, _ = run(["AC low air", "yes", "done", "done", "done", "no still weak"])
    assert call.outcome == "ticket"


def test_fridge_front_leak_is_not_treated_as_fire():
    call, spoken = run(["fridge ke aage se paani aa raha hai"])
    assert call.hazard != "fire"
    assert call.product == "fridge"
    assert not call.closed
    assert call.node_id == "fr04_plug"
    assert "112" not in spoken[-1]


def test_fridge_front_leak_away_from_plug_sends_steps():
    call, _ = run(["fridge ke aage se paani aa raha hai", "nahi"])
    assert call.outcome == "self_fix_whatsapp"
    assert call.hazard is None


def test_fridge_water_near_plug_is_urgent():
    call, _ = run(["fridge water from the front", "yes near the plug"])
    assert call.outcome == "urgent"
    assert call.hazard == "water_electric"


def test_fridge_other_issues_are_tickets():
    cases = {
        "fridge not cooling": "FR-01",
        "fridge, baraf nahi jam rahi": "FR-02",
        "fridge bulb not working": "FR-03",
        "fridge peeche se paani aa raha hai": "FR-05",
    }
    for line, code in cases.items():
        call, _ = run([line])
        assert call.outcome == "ticket", line
        assert call.issue.startswith(code), (line, call.issue)


def test_washer_paths():
    call, _ = run(["washing machine mein paani nahi aa raha", "haan", "ho gaya", "done", "done", "haan"])
    assert call.outcome == "fixed_on_call", (call.outcome, call.node_id)
    call, _ = run(["washing machine pipe toot gaya"])
    assert call.issue.startswith("WM-02")
    call, _ = run(["washing machine", "kapde saaf nahi ho rahe"])
    assert call.issue.startswith("WM-03")
    call, _ = run(["washing machine beech mein band ho jaati hai"])
    assert call.issue.startswith("WM-04")
    call, _ = run(["washing machine leak kar rahi hai", "nahi"])
    assert call.issue.startswith("WM-05")
    assert call.hazard is None


def test_microwave_paths():
    call, _ = run(["microwave sparking"])
    assert call.outcome == "urgent"
    call, _ = run(["microwave garam nahi kar raha"])
    assert call.issue.startswith("MW-02")
    call, _ = run(["microwave on nahi ho raha"])
    assert call.issue.startswith("MW-03")
    call, spoken = run(["microwave se smell aa rahi hai", "burning"])
    assert call.outcome == "urgent"
    call, _ = run(["microwave bad smell", "old food", "yes", "done", "yes"])
    assert call.outcome == "fixed_on_call", (call.outcome, call.node_id)


def test_purifier_and_furniture_are_tickets_only():
    cases = [
        ("purifier se paani leak", "WP-01"),
        ("RO water taste kharab, TDS high", "WP-02"),
        ("purifier band hai", "WP-03"),
        ("sofa ka pair toot gaya", "SF-01"),
        ("sofa pe daag lag gaya", "SF-02"),
        ("bed hil raha hai", "BD-01"),
        ("bed se awaaz aa rahi hai", "BD-02"),
        ("dining table hil rahi hai", "DT-01"),
    ]
    for line, code in cases:
        call, spoken = run([line])
        assert call.hazard is None, (line, call.hazard, spoken[-1])
        assert call.outcome == "ticket", (line, call.outcome, call.issue)
        assert call.issue.startswith(code), (line, call.issue)


def test_two_products_are_not_silently_merged():
    call, spoken = run(["AC and fridge dono kharab hain"])
    assert call.product == ""
    assert not call.closed
    assert "Which item" in spoken[-1] or "Kaunsi" in spoken[-1]


def test_unknown_rental_does_not_become_furniture():
    call, _ = run(["TV not working"])
    assert call.product != "furniture"
    assert not call.closed


def test_two_unclear_turns_raise_a_ticket_instead_of_looping():
    call, spoken = run(["hello", "what", "still confused"])
    assert call.closed
    assert call.outcome == "ticket"
    assert call.reference.startswith("KU-")


def test_safety_phrases_and_false_alarms():
    urgent = [
        ("AC se smoke aa raha hai", "electrical"),
        ("gas ki smell aa rahi hai", "gas"),
        ("current laga", "injury"),
        ("kitchen mein aag lag gayi", "fire"),
    ]
    for line, hazard in urgent:
        call, spoken = run([line])
        assert call.outcome == "urgent", line
        assert call.hazard == hazard, (line, call.hazard)
        if hazard == "gas":
            assert "1906" in spoken[-1]
            assert "switch on" not in spoken[-1].lower() or "मत" in spoken[-1] or "Do not switch" in spoken[-1]
    safe = [
        "no smoke and no sparks from the AC",
        "AC ki gas khatam ho gayi",
        "fridge ke aage se paani",
        "sofa pe daag lag gaya",
    ]
    for line in safe:
        call, spoken = run([line])
        assert call.hazard is None, (line, call.hazard, spoken[-1])


def test_goodbye_and_summary_stay_customer_facing():
    call, spoken = run(["AC not cooling", "ok bye"], name="Hardy")
    assert "Always happy to serve" in spoken[-1]
    assert "Hardy" in spoken[-1]
    summary = build_summary(call)["message"]
    assert "Product: AC" in summary
    assert "AC-01" in summary
    assert "FixFirst" not in summary
    assert "Always Happy to Serve!" in summary


def test_customer_copy_never_uses_internal_names():
    call, spoken = run(["sofa dirty"])
    blob = " ".join(spoken) + build_summary(call)["message"]
    assert "FixFirst" not in blob
    assert "Post Sales" not in blob
    assert "Ku" in blob
