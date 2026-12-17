import os
import tempfile
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptography.fernet import Fernet

_db_fd, _db_path = tempfile.mkstemp(prefix="huoke-test-", suffix=".db")
os.close(_db_fd)
os.environ["DATABASE_URL"] = "sqlite:///" + _db_path
os.environ["APP_SECRET_KEY"] = "test-secret-key-that-is-long-enough"
os.environ["TOKEN_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
os.environ["INBOUND_API_KEY"] = "test-inbound-key"

from fastapi.testclient import TestClient
from app import app, Session, Lead

client = TestClient(app)
AUTH = {"Authorization": "Bearer test-inbound-key"}


def test_health_is_public():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "huoke-api"


def test_lead_endpoint_rejects_missing_api_key():
    response = client.post("/api/leads", json={"source": "manual"})
    assert response.status_code == 401


def test_generated_source_id_is_persisted():
    response = client.post("/api/leads", headers=AUTH, json={"source": "manual", "name": "甲"})
    assert response.status_code == 200
    lead_id = response.json()["lead_id"]
    db = Session()
    try:
        lead = db.query(Lead).filter_by(id=lead_id).one()
        assert lead.source_id
        assert lead.source == "manual"
    finally:
        db.close()


def test_same_platform_lead_id_updates_existing_record():
    payload = {"source": "douyin", "source_id": "platform-123", "name": "初始名称"}
    first = client.post("/api/leads", headers=AUTH, json=payload)
    second = client.post(
        "/api/leads",
        headers=AUTH,
        json={**payload, "name": "更新名称"},
    )
    assert first.status_code == second.status_code == 200
    assert first.json()["lead_id"] == second.json()["lead_id"]
    db = Session()
    try:
        matches = db.query(Lead).filter_by(source="douyin", source_id="platform-123").all()
        assert len(matches) == 1
        assert matches[0].name == "更新名称"
    finally:
        db.close()
