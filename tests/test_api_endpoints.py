"""FastAPI end-to-end API route smoke tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app import app


def test_api_routes_smoke():
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ONLINE"

        ov = client.get("/api/dashboard/overview")
        assert ov.status_code == 200
        assert "tasks" in ov.json()
        assert "integrations" in ov.json()

        # Wake word test
        wake = client.post("/api/chat", json={"message": "Hey Ultron", "session_id": "test"})
        assert wake.status_code == 200
        assert "Haan boss, boliye?" in wake.json()["reply"]

        # Memory command test
        mem = client.post("/api/chat", json={"message": "Yaad rakhna test client budget 50k", "session_id": "test"})
        assert mem.status_code == 200
        assert "yaad rakh liya" in mem.json()["reply"].lower()

        # Clean up test memory & chat history so workspace stays clean
        mems = client.get("/api/memory?q=test client budget 50k").json()["memories"]
        for m in mems:
            client.delete(f"/api/memory/{m['id']}")
        client.delete("/api/chat/history?session_id=test")

        # Settings masked endpoint
        s = client.get("/api/settings")
        assert s.status_code == 200
        assert len(s.json()["settings"]) > 10

        # Voice config & catalog
        vc = client.get("/api/voice/config")
        assert vc.status_code == 200
        vv = client.get("/api/voice/voices")
        assert vv.status_code == 200
        assert len(vv.json()["prebuilt"]) == 30

        # Business & Approvals
        leads = client.get("/api/business/leads")
        assert leads.status_code == 200
        fin = client.get("/api/business/finance")
        assert fin.status_code == 200
        ap = client.get("/api/approvals")
        assert ap.status_code == 200
