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


def test_douyin_keyword_search_filters_gold_silver_recent_comments(monkeypatch):
    import time
    import app as app_module

    app_module.save_token(
        "douyin",
        {"access_token":"user-token","expires_in":3600,"scope":["video.search","video.search.comment"],"open_id":"open-1"},
    )
    monkeypatch.setattr(app_module, "_douyin_app_token", lambda: _async_value("app-token"))
    now = int(time.time())

    class FakeResponse:
        status_code = 200
        def __init__(self, payload):
            self.payload = payload
        def json(self):
            return self.payload

    class FakeAsyncClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, url, params=None, headers=None):
            if url.endswith("/video/search/"):
                assert params["keyword"] == "金条"
                assert params["open_id"] == "open-1"
                assert headers["access-token"] == "user-token"
                return FakeResponse({"data":{"error_code":0,"cursor":10,"has_more":False,"list":[
                    {"sec_item_id":"sec-1","title":"金条报价","share_url":"https://v.example/1"}
                ]}})
            assert url.endswith("/video/search/comment/list/")
            assert params["sec_item_id"] == "sec-1"
            assert headers["access-token"] == "app-token"
            return FakeResponse({"data":{"error_code":0,"list":[
                {"comment_id":"c1","content":"金条多少钱一克？我要买","create_time":now-120,"comment_user_id":"u1"},
                {"comment_id":"c2","content":"木头多少钱？我要买","create_time":now-60,"comment_user_id":"u2"},
                {"comment_id":"c3","content":"银条报价，想买一公斤","create_time":now-7200,"comment_user_id":"u3"},
            ]}})

    async def _async_value(value):
        return value

    monkeypatch.setattr(app_module.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())
    response = client.get("/api/douyin/keyword-comments?keyword=金条", headers=AUTH)
    assert response.status_code == 200
    body = response.json()
    assert body["checked_videos"] == 1
    assert body["returned_comments"] == 1
    assert body["comments"][0]["comment_id"] == "c1"
    assert body["comments"][0]["product_terms"] == ["金条"]
    assert body["comments"][0]["post_url"] == "https://v.example/1"


def test_douyin_keyword_search_requires_approved_scope():
    import app as app_module
    app_module.save_token(
        "douyin",
        {"access_token":"user-token","expires_in":3600,"scope":["item.comment"],"open_id":"open-1"},
    )
    response = client.get("/api/douyin/keyword-comments?keyword=银条", headers=AUTH)
    assert response.status_code == 403


def test_intent_classifier_keeps_only_gold_silver_buyers():
    from intent import classify_comment

    assert classify_comment("我要买100克金条")["intent_type"] == "high_intent"
    assert classify_comment("银条多少钱一公斤？")["intent_type"] == "medium_intent"
    assert classify_comment("金条报价，批量买有优惠吗")["intent_type"] == "high_intent"


def test_intent_classifier_excludes_sell_market_and_unrelated_comments():
    from intent import classify_comment

    assert classify_comment("黄金回收多少钱一克？")["intent_type"] == "sell_or_recycle"
    assert classify_comment("白银最近行情怎么样？")["intent_type"] == "irrelevant"
    assert classify_comment("木材多少钱？我要买")["intent_type"] == "irrelevant"
    assert classify_comment("黄金是什么？科普一下")["intent_type"] == "irrelevant"


def test_keyword_comment_scope_is_not_mistaken_for_user_oauth_scope(monkeypatch):
    import app as app_module
    app_module.save_token(
        "douyin",
        {"access_token":"user-token","expires_in":3600,"scope":["video.search"],"open_id":"open-1"},
    )
    async def fake_app_token():
        return "app-token"
    monkeypatch.setattr(app_module, "_douyin_app_token", fake_app_token)

    class FakeResponse:
        status_code = 200
        @staticmethod
        def json():
            return {"data":{"error_code":0,"cursor":0,"has_more":False,"list":[]}}

    class FakeAsyncClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, url, params=None, headers=None):
            assert url.endswith("/video/search/")
            assert headers["access-token"] == "user-token"
            return FakeResponse()

    monkeypatch.setattr(app_module.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())
    response = client.get("/api/douyin/keyword-comments?keyword=金条", headers=AUTH)
    assert response.status_code == 200
    assert response.json()["checked_videos"] == 0

def test_social_comment_intake_discards_non_buyer_comments():
    response = client.post(
        "/api/social-comments",
        headers=AUTH,
        json={
            "platform": "douyin",
            "platform_content_id": "irrelevant-1",
            "content_text": "白银最近行情怎么样？",
        },
    )
    assert response.status_code == 200
    assert response.json()["accepted"] is False


def test_douyin_keyword_search_reads_multiple_comment_pages(monkeypatch):
    import time
    import app as app_module

    app_module.save_token(
        "douyin",
        {"access_token":"user-token","expires_in":3600,
         "scope":["video.search","video.search.comment"],"open_id":"open-pages"},
    )
    async def fake_app_token():
        return "app-token"
    monkeypatch.setattr(app_module, "_douyin_app_token", fake_app_token)
    now = int(time.time())

    class FakeResponse:
        status_code = 200
        def __init__(self, payload):
            self.payload = payload
        def json(self):
            return self.payload

    class FakeAsyncClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, url, params=None, headers=None):
            if url.endswith("/video/search/"):
                return FakeResponse({"data":{"error_code":0,"cursor":10,"has_more":False,
                    "list":[{"sec_item_id":"sec-pages","title":"金条报价","share_url":"https://v.example/pages"}]}})
            if params["cursor"] == 0:
                return FakeResponse({"data":{"error_code":0,"cursor":50,"has_more":True,
                    "list":[{"comment_id":"page-1","content":"我要买金条","create_time":now-60}]}})
            return FakeResponse({"data":{"error_code":0,"cursor":100,"has_more":False,
                "list":[{"comment_id":"page-2","content":"银条多少钱一公斤？","create_time":now-30}]}})

    monkeypatch.setattr(app_module.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())
    response = client.get(
        "/api/douyin/keyword-comments?keyword=金条&video_pages=1&comment_pages=2",
        headers=AUTH,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["returned_comments"] == 2
    assert {x["comment_id"] for x in body["comments"]} == {"page-1", "page-2"}



def test_social_zoho_sync_uses_configured_external_id_upsert(monkeypatch):
    import app as app_module
    from social_models import SocialLead

    monkeypatch.setenv("ZOHO_SOCIAL_EXTERNAL_ID_FIELD", "Huoke_Source_ID")
    app_module.save_token("zoho", {"access_token":"zoho-test-token","expires_in":3600})
    db = Session()
    try:
        lead = SocialLead(
            platform="douyin", platform_content_id="comment-external-1",
            content_text="我要买金条", intent_type="high_intent", intent_score=100,
            intent_reason="明确表达购买意向", product_terms='["金条"]',
        )
        db.add(lead)
        db.commit()
        lead_id = lead.id
    finally:
        db.close()

    calls = []
    class FakeResponse:
        status_code = 200
        def json(self):
            return {"data":[{"status":"success","details":{"id":"zoho-123"}}]}
    class FakeAsyncClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def post(self, url, headers=None, json=None):
            calls.append((url, json))
            return FakeResponse()

    monkeypatch.setattr(app_module.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())
    response = client.post(f"/api/social-leads/{lead_id}/sync-zoho", headers=AUTH)
    assert response.status_code == 200
    assert calls[0][0].endswith("/crm/v8/Leads/upsert")
    assert calls[0][1]["data"][0]["Huoke_Source_ID"] == "douyin:comment-external-1"
    assert calls[0][1]["duplicate_check_fields"] == ["Huoke_Source_ID"]

def test_kuaishou_live_comment_webhook_accepts_signed_qualified_leads(monkeypatch):
    import hashlib
    import json
    import app as app_module
    from social_models import SocialLead

    secret = "kuaishou-webhook-test-secret"
    monkeypatch.setenv("KUAISHOU_WEBHOOK_SECRET", secret)
    monkeypatch.setenv("KUAISHOU_APP_ID", "ks-test-app")
    payload = {
        "app_id": "ks-test-app",
        "event": "liveComment",
        "message_id": "msg-100",
        "timestamp": 1760000000000,
        "data": [
            {"comment_id":"ks-comment-1","content":"我要买100克金条",
             "userInfo":{"userId":"ks-user-1","userName":"买家"}},
            {"comment_id":"ks-comment-2","content":"白银最近行情怎么样？",
             "userInfo":{"userId":"ks-user-2","userName":"路人"}},
        ],
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    signature = app_module._kuaishou_webhook_signature(raw, secret)
    response = client.post(
        "/webhooks/kuaishou/live-comments",
        content=raw,
        headers={"Content-Type":"application/json","kwaisign":signature},
    )
    assert response.status_code == 200
    assert response.json()["accepted"] == 1
    assert response.json()["discarded"] == 1
    db = Session()
    try:
        row = db.query(SocialLead).filter_by(platform="kuaishou", platform_content_id="ks-comment-1").one()
        assert row.intent_type == "high_intent"
        assert row.author_nickname == "买家"
        assert db.query(SocialLead).filter_by(platform_content_id="ks-comment-2").count() == 0
    finally:
        db.close()



def test_kuaishou_webhook_signature_uses_appendix_one_parameter_canonicalization():
    import hashlib
    import json
    import app as app_module

    payload = {"z": "last", "access_token": "ignored", "empty": "", "a": 7, "sign": "ignored"}
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    expected = hashlib.md5(b"a=7&z=lastsecret").hexdigest()
    assert app_module._kuaishou_webhook_signature(raw, "secret") == expected

def test_kuaishou_live_comment_webhook_rejects_bad_signature(monkeypatch):
    monkeypatch.setenv("KUAISHOU_WEBHOOK_SECRET", "test-secret")
    response = client.post(
        "/webhooks/kuaishou/live-comments",
        content=b'{"app_id":"ks-test","data":[]}',
        headers={"kwaisign":"invalid"},
    )
    assert response.status_code == 401


def test_douyin_comment_page_api_error_is_not_silently_returned(monkeypatch):
    import app as app_module
    app_module.save_token(
        "douyin",
        {"access_token":"user-token","expires_in":3600,
         "scope":["video.search","video.search.comment"],"open_id":"open-error"},
    )
    async def fake_app_token():
        return "app-token"
    monkeypatch.setattr(app_module, "_douyin_app_token", fake_app_token)

    class FakeResponse:
        status_code = 200
        def __init__(self, payload): self.payload = payload
        def json(self): return self.payload

    class FakeAsyncClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, params=None, headers=None):
            if url.endswith("/video/search/"):
                return FakeResponse({"data":{"error_code":0,"cursor":1,"has_more":False,
                    "list":[{"sec_item_id":"sec-error","title":"金条"}]}})
            return FakeResponse({"data":{"error_code":1001,"description":"permission denied"}})

    monkeypatch.setattr(app_module.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())
    response = client.get(
        "/api/douyin/keyword-comments?keyword=金条&video_pages=1&comment_pages=2",
        headers=AUTH,
    )
    assert response.status_code == 502
    assert "评论分页读取失败" in response.text


def test_douyin_comment_pagination_rejects_stalled_cursor(monkeypatch):
    import time
    import app as app_module
    app_module.save_token(
        "douyin",
        {"access_token":"user-token","expires_in":3600,
         "scope":["video.search","video.search.comment"],"open_id":"open-stall"},
    )
    async def fake_app_token(): return "app-token"
    monkeypatch.setattr(app_module, "_douyin_app_token", fake_app_token)
    now = int(time.time())

    class FakeResponse:
        status_code = 200
        def __init__(self, payload): self.payload = payload
        def json(self): return self.payload

    class FakeAsyncClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False
        async def get(self, url, params=None, headers=None):
            if url.endswith("/video/search/"):
                return FakeResponse({"data":{"error_code":0,"cursor":1,"has_more":False,
                    "list":[{"sec_item_id":"sec-stall","title":"金条"}]}})
            return FakeResponse({"data":{"error_code":0,"cursor":0,"has_more":True,
                "list":[{"comment_id":"c-stall","content":"我要买金条","create_time":now}]}})

    monkeypatch.setattr(app_module.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())
    response = client.get(
        "/api/douyin/keyword-comments?keyword=金条&video_pages=1&comment_pages=2",
        headers=AUTH,
    )
    assert response.status_code == 502
    assert "游标未前进" in response.text


def test_public_search_requires_internal_auth():
    response = client.get("/api/public-search/buyer-comments?platform=douyin&keyword=金条")
    assert response.status_code == 401


def test_public_search_requires_provider_key(monkeypatch):
    import app as app_module
    monkeypatch.setattr(app_module, "cfg", lambda name, default="": "" if name == "ANYDATA_API_KEY" else default)
    response = client.get(
        "/api/public-search/buyer-comments?platform=kuaishou&keyword=银条",
        headers=AUTH,
    )
    assert response.status_code == 503
    assert "ANYDATA_API_KEY" in response.text


def test_anydata_timestamp_parser_handles_utc():
    import app as app_module
    parsed = app_module._anydata_time("2026-12-18T07:00:00Z")
    assert parsed is not None
    assert parsed.tzinfo is not None
    assert parsed.isoformat() == "2026-12-18T07:00:00+00:00"



def test_public_search_saves_only_recent_high_intent_and_reports_cache(monkeypatch):
    from datetime import datetime, timezone
    import app as app_module

    monkeypatch.setenv("ANYDATA_API_KEY", "ad-test-key")
    published = datetime.now(timezone.utc).isoformat()

    class FakeResponse:
        status_code = 200
        def __init__(self, payload):
            self.payload = payload
        def json(self):
            return self.payload

    class FakeAsyncClient:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, url, params=None, headers=None):
            assert headers["Authorization"] == "Bearer ad-test-key"
            if url.endswith("/douyin/videos/search"):
                assert params["query"] == "金条"
                return FakeResponse({
                    "code": "ok",
                    "data": {"items": [{
                        "id": "video-1", "url": "https://www.douyin.com/video/video-1",
                        "title": "金条购买", "text": "金条购买",
                    }]},
                    "page": {"has_more": False, "next_cursor": None},
                    "meta": {"billing": {"amount": "0.02"}, "cached": False,
                             "fetched_at": published},
                })
            assert url.endswith("/douyin/videos/comments/list")
            assert params["id"] == "video-1"
            return FakeResponse({
                "code": "ok",
                "data": {"items": [{
                    "id": "comment-1", "text": "我要买100克金条",
                    "published_at": published,
                    "author": {"id": "buyer-1", "name": "买家"},
                }]},
                "page": {"has_more": False, "next_cursor": None},
                "meta": {"billing": {"amount": "0.002"}, "cached": True,
                         "fetched_at": published},
            })

    monkeypatch.setattr(app_module.httpx, "AsyncClient", lambda **kwargs: FakeAsyncClient())
    response = client.get(
        "/api/public-search/buyer-comments?platform=douyin&keyword=金条",
        headers=AUTH,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["qualified_leads"] == 1
    assert data["comments"][0]["comment_id"] == "comment-1"
    assert data["provider_cost_usd"] == "0.022000"
    assert data["provider_cached_calls"] == 1
    assert data["provider_fetched_at_latest"] == published
