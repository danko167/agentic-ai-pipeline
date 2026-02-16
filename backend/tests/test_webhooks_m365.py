class DummyQueue:
    def __init__(self):
        self.messages = []

    def enqueue(self, payload):
        self.messages.append(payload)


def test_webhook_validation_get(client):
    resp = client.get("/webhooks/m365", params={"validationToken": "abc"})
    assert resp.status_code == 200
    assert resp.text == "abc"


def test_webhook_notifications_enqueue(client, monkeypatch):
    from app.api.routes import webhooks_m365
    import app.db.session as session_module

    dummy = DummyQueue()
    monkeypatch.setattr(webhooks_m365, "queue", dummy)
    monkeypatch.setattr(webhooks_m365, "SessionLocal", session_module.SessionLocal)

    payload = {
        "value": [
            {
                "id": "notif-1",
                "clientState": "agentic-ai-pipeline-demo",
                "resource": "users/user@example.com/messages/123",
                "subscriptionId": "sub-1",
            }
        ]
    }

    resp = client.post("/webhooks/m365", json=payload)
    assert resp.status_code == 200
    assert resp.json()["enqueued"] == 1
    assert len(dummy.messages) == 1


def test_webhook_notifications_idempotent(client, monkeypatch):
    from app.api.routes import webhooks_m365
    import app.db.session as session_module

    dummy = DummyQueue()
    monkeypatch.setattr(webhooks_m365, "queue", dummy)
    monkeypatch.setattr(webhooks_m365, "SessionLocal", session_module.SessionLocal)

    payload = {
        "value": [
            {
                "id": "notif-1",
                "clientState": "agentic-ai-pipeline-demo",
                "resource": "users/user@example.com/messages/123",
                "subscriptionId": "sub-1",
            }
        ]
    }

    resp = client.post("/webhooks/m365", json=payload)
    assert resp.status_code == 200
    assert resp.json()["enqueued"] == 1

    resp = client.post("/webhooks/m365", json=payload)
    assert resp.status_code == 200
    assert resp.json()["enqueued"] == 0
    assert len(dummy.messages) == 1
