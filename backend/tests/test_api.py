import os
import tempfile
import uuid

TEST_DB_DIR = tempfile.mkdtemp(prefix="agent-api-test-")
os.environ["AGENT_DB_PATH"] = os.path.join(TEST_DB_DIR, "app.db")

from fastapi.testclient import TestClient

from app.database import init_db
from app.main import app

init_db()
client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_logistics_query():
    response = client.post("/api/chat", json={
        "session_id": f"test-logistics-{uuid.uuid4().hex[:8]}",
        "message": "我的订单 OD202412001 到哪了？",
    })
    assert response.status_code == 200
    data = response.json()
    assert "OD202412001" in data["reply"]
    assert data["context"]["order"]["order_no"] == "OD202412001"
    assert any(item["tool"] == "query_logistics" for item in data["tool_trace"])


def test_refund_confirmation_flow():
    session_id = f"test-refund-{uuid.uuid4().hex[:8]}"
    first = client.post("/api/chat", json={
        "session_id": session_id,
        "message": "订单 OD202412001 想退款",
    })
    assert first.status_code == 200
    data = first.json()
    assert data["state"] == "AWAIT_USER_CONFIRM"
    assert data["proposal"] is not None
    assert any(item["tool"] == "check_refund_eligibility" for item in data["tool_trace"])

    confirm = client.post("/api/refunds/confirm", json={
        "session_id": session_id,
        "proposal_id": data["proposal"]["id"],
        "idempotency_key": str(uuid.uuid4()),
        "confirmed": True,
    })
    assert confirm.status_code == 200
    result = confirm.json()
    assert result["state"] == "REFUND_CREATED"
    assert result["context"]["refund"]["status"] == "APPROVED"
