from fastapi.testclient import TestClient


def test_typed_call_ends_with_a_ku_summary(app):
    client = TestClient(app)
    started = client.post("/api/calls", json={"phone": "9800000001", "name": "Asha"}).json()
    assert "Ku" in started["reply"]
    turned = client.post(
        f"/api/calls/{started['call_id']}/text",
        json={"text": "AC compressor nahi chal raha, bahar wala unit band hai"},
    ).json()
    assert turned["closed"] is True
    assert turned["handoff"]["status"] == "queued"
    assert "Ku" in turned["handoff"]["message"]
    assert "FixFirst" not in turned["handoff"]["message"]
    outbox = client.get("/api/outbox").json()["messages"]
    assert outbox[-1]["summary"]["reference"] == turned["reference"]


def test_config_lists_playbooks(app):
    client = TestClient(app)
    data = client.get("/api/config").json()
    assert data["agent"] == "Ku"
    assert len(data["playbooks"]) >= 6
    assert client.get("/").status_code == 200
