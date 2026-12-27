from fastapi.testclient import TestClient

from postfix_queue_rpc.app import create_app
from postfix_queue_rpc.queue import QueueError


class FakeQueue:
    def __init__(self):
        self.entries = [
            {"queue_id": "Q1", "sender": "a@x.test", "queue_name": "active"},
            {"queue_id": "Q2", "sender": "a@x.test", "queue_name": "hold"},
            {"queue_id": "Q3", "sender": "b@x.test", "queue_name": "hold"},
        ]
        self.calls: list[tuple[str, list[str]]] = []
        self.healthy = True

    def list_queue(self, sender=None, queue_name=None):
        out = self.entries
        if sender is not None:
            out = [e for e in out if e["sender"].lower() == sender.lower()]
        if queue_name is not None:
            out = [e for e in out if e["queue_name"] == queue_name]
        return [dict(e) for e in out]

    def hold(self, queue_ids):
        self.calls.append(("hold", list(queue_ids)))
        return len(queue_ids)

    def release(self, queue_ids):
        self.calls.append(("release", list(queue_ids)))
        return len(queue_ids)

    def delete(self, queue_ids):
        self.calls.append(("delete", list(queue_ids)))
        return len(queue_ids)

    def flush(self, queue_ids):
        self.calls.append(("flush", list(queue_ids)))
        return len(queue_ids)

    def ping(self):
        if not self.healthy:
            raise QueueError("smtp unreachable")


def test_list_and_mutate_queue():
    q = FakeQueue()
    client = TestClient(create_app(q))

    resp = client.get("/v1/queue", params={"sender": "A@X.TEST", "queue_name": "hold"})
    assert resp.status_code == 200
    assert [e["queue_id"] for e in resp.json()] == ["Q2"]

    for action in ("hold", "release", "delete", "flush"):
        done = client.post(f"/v1/queue/{action}", json={"queue_ids": ["Q1", "Q2"]})
        assert done.status_code == 200
        assert done.json() == {"changed": True, "count": 2}

    noop = client.post("/v1/queue/hold", json={"queue_ids": []})
    assert noop.status_code == 200
    assert noop.json() == {"changed": False, "count": 0}


def test_invalid_queue_id_returns_422():
    client = TestClient(create_app(FakeQueue()))
    resp = client.post("/v1/queue/hold", json={"queue_ids": ["../bad"]})
    assert resp.status_code == 422


def test_bearer_token_protection_and_health():
    q = FakeQueue()
    client = TestClient(create_app(q, auth_token="top-secret"))

    assert client.get("/health").status_code == 200
    assert client.get("/v1/queue").status_code == 401
    assert client.get("/v1/queue", headers={"Authorization": "Bearer wrong"}).status_code == 401
    ok = client.get("/v1/queue", headers={"Authorization": "Bearer top-secret"})
    assert ok.status_code == 200

    q.healthy = False
    down = client.get("/health")
    assert down.status_code == 503 and down.json()["ok"] is False


def test_queue_error_maps_to_502():
    q = FakeQueue()

    def boom(_ids):
        raise QueueError("docker exec failed")

    q.hold = boom
    client = TestClient(create_app(q))
    resp = client.post("/v1/queue/hold", json={"queue_ids": ["Q1"]})
    assert resp.status_code == 502 and "docker exec failed" in resp.json()["detail"]
