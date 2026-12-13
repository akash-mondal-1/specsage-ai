"""FastAPI endpoint integration tests."""

from fastapi.testclient import TestClient

from backend.main import create_app


def test_all_api_endpoints():
    app = create_app()
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        caps = client.get("/api/v1/system/capabilities")
        assert caps.status_code == 200
        assert "utilities" in caps.json()
        assert "lscpu" in caps.json()["utilities"]

        # Hardware endpoints in explicit simulated demo mode
        for path in (
            "/api/v1/hardware/overview?demo=true",
            "/api/v1/hardware/cpu?demo=true",
            "/api/v1/hardware/memory?demo=true",
            "/api/v1/hardware/gpu?demo=true",
            "/api/v1/hardware/storage?demo=true",
            "/api/v1/hardware/motherboard?demo=true",
        ):
            r = client.get(path)
            assert r.status_code == 200, f"Failed {path}: {r.text}"
            assert r.json()["collection_status"] == "simulated"
            assert r.json()["simulated"] is True

        # Live mode (demo=false) must never fake simulated data
        live_mem = client.get("/api/v1/hardware/memory?demo=false")
        assert live_mem.status_code == 200
        assert live_mem.json()["simulated"] is False

        # Chat endpoint
        chat = client.post(
            "/api/v1/chat",
            json={
                "message": "Is my SSD NVMe?",
                "mode": "fallback",
                "demo_mode": True,
            },
        )
        assert chat.status_code == 200
        body = chat.json()
        assert body["engine"] == "deterministic_fallback"
        assert "NVMe confirmed" in body["answer"]
        assert body["tools_used"][0]["tool_name"] == "get_storage_info"

        # Validation error on empty message
        bad_chat = client.post("/api/v1/chat", json={"message": ""})
        assert bad_chat.status_code == 422
