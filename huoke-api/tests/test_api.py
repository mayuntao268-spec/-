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


def test_douyin_comment_endpoint_rejects_missing_api_key():
    response = client.get("/api/douyin/comments?video_id=video-1")
    assert response.status_code == 401


def test_douyin_comment_endpoint_validates_source_and_pagination():
    bad_source = client.get(
        "/api/douyin/comments?video_id=video-1&source=unknown",
        headers=AUTH,
    )
    bad_cursor = client.get(
        "/api/douyin/comments?video_id=video-1&cursor=-1",
        headers=AUTH,
    )
    assert bad_source.status_code == 422
    assert bad_cursor.status_code == 422


def test_douyin_my_video_comments_are_normalized(monkeypatch):
    import app as app_module

    app_module.save_token(
        "douyin",
        {
            "access_token": "test-douyin-token",
            "expires_in": 3600,
            "scope": ["item.comment"],
            "open_id": "test-open-id",
        },
    )

    class FakeResponse:
        status_code = 200

        @staticmethod
        def json():
            return {
                "data": {
                    "error_code": 0,
                    "cursor": 20,
                    "has_more": True,
                    "list": [{
                        "comment_id": "comment-1",
                        "content": "请问怎么购买？",
                        "create_time": 1760000000,
                        "comment_user_id": "user-1",
                        "nickname": "买家甲",
                        "digg_count": 3,
                        "reply_comment_total": 1,
                    }],
                }
            }

    class FakeAsyncClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, headers=None):
            assert url == "https://open.douyin.com/item/comment/list/"
            assert params["item_id"] == "video-1"
            assert params["open_id"] == "test-open-id"
            assert headers["access-token"] == "test-douyin-token"
            return FakeResponse()

    monkeypatch.setattr(app_module.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())

    response = client.get(
        "/api/douyin/comments?video_id=video-1&source=my_video&count=20",
        headers=AUTH,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["has_more"] is True
    assert body["cursor"] == 20
    assert body["comments"][0]["content"] == "请问怎么购买？"
    assert body["comments"][0]["nickname"] == "买家甲"
