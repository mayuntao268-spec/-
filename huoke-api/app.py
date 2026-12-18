import os, time, secrets, hashlib, json, base64
from datetime import datetime, timezone
from urllib.parse import urlencode
import httpx
from fastapi import FastAPI, HTTPException, Request, Header, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, UniqueConstraint
from sqlalchemy.orm import declarative_base, sessionmaker
from cryptography.fernet import Fernet
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

APP_BASE_URL=(os.getenv("APP_BASE_URL") or os.getenv("RENDER_EXTERNAL_URL") or "http://localhost:8000").rstrip("/")
SECRET=os.getenv("APP_SECRET_KEY","").strip()
ENC_KEY=os.getenv("TOKEN_ENCRYPTION_KEY","").strip()
INBOUND=os.getenv("INBOUND_API_KEY","").strip()
if not SECRET or not ENC_KEY or not INBOUND:
    # App can boot for health checks, but protected integrations fail closed.
    pass
if ENC_KEY:
    try:
        fernet = Fernet(ENC_KEY.encode())
    except Exception:
        fernet = Fernet(base64.urlsafe_b64encode(hashlib.sha256(ENC_KEY.encode()).digest()))
else:
    fernet = None
serializer=URLSafeTimedSerializer(SECRET or "development-only-change-me")
DB=(os.getenv("DATABASE_URL") or "sqlite:///./huoke.db").strip()
# Normalize managed PostgreSQL URLs for SQLAlchemy 2.x + psycopg 3.
if DB.startswith("postgres://"):
    DB = "postgresql+psycopg://" + DB[len("postgres://"):]
elif DB.startswith("postgresql://"):
    DB = "postgresql+psycopg://" + DB[len("postgresql://"):]
engine=create_engine(DB,connect_args={"check_same_thread":False} if DB.startswith("sqlite") else {})
Session=sessionmaker(bind=engine,expire_on_commit=False)
Base=declarative_base()

class Token(Base):
    __tablename__="platform_tokens"
    id=Column(Integer,primary_key=True)
    platform=Column(String,unique=True,index=True,nullable=False)
    access=Column(Text,nullable=False)
    refresh=Column(Text)
    expires_at=Column(Integer,default=0)
    refresh_expires_at=Column(Integer,default=0)
    api_domain=Column(String,default="")
    accounts_url=Column(String,default="")
    scopes=Column(Text,default="")
    open_id=Column(String,default="")
    updated_at=Column(DateTime,default=lambda:datetime.now(timezone.utc))

class Lead(Base):
    __tablename__="leads"
    id=Column(Integer,primary_key=True)
    source=Column(String,nullable=False)
    source_id=Column(String,default="")
    name=Column(String,default="")
    phone=Column(String,default="")
    email=Column(String,default="")
    company=Column(String,default="未提供")
    product=Column(String,default="")
    region=Column(String,default="")
    content=Column(Text,default="")
    consent=Column(String,default="unknown")
    zoho_id=Column(String,default="")
    sync_status=Column(String,default="pending")
    created_at=Column(DateTime,default=lambda:datetime.now(timezone.utc))
    __table_args__=(UniqueConstraint("source","source_id",name="uq_source_lead"),)

class SyncLog(Base):
    __tablename__="sync_logs"
    id=Column(Integer,primary_key=True)
    lead_id=Column(Integer)
    status=Column(String)
    detail=Column(Text)
    created_at=Column(DateTime,default=lambda:datetime.now(timezone.utc))

Base.metadata.create_all(engine)
app=FastAPI(title="货客接口服务",version="0.1.0")

def cfg(name,default=""):
    return os.getenv(name,default).strip()
def secret_ready():
    if not fernet or not SECRET or not INBOUND:
        raise HTTPException(503,"服务端密钥未配置，请先完成安全环境变量配置")
def seal(v):
    secret_ready()
    return fernet.encrypt(v.encode()).decode() if v else ""
def unseal(v):
    secret_ready()
    return fernet.decrypt(v.encode()).decode() if v else ""
def save_token(platform,data,accounts_url=""):
    db=Session()
    try:
        row=db.query(Token).filter_by(platform=platform).first()
        if not row: row=Token(platform=platform); db.add(row)
        now=int(time.time())
        access=data.get("access_token") or data.get("accessToken")
        refresh=data.get("refresh_token") or data.get("refreshToken")
        if not access: raise HTTPException(502,f"{platform} 未返回 access_token: {data}")
        row.access=seal(access)
        if refresh: row.refresh=seal(refresh)
        row.expires_at=now+int(data.get("expires_in",data.get("expiresIn",0)) or 0)
        row.refresh_expires_at=now+int(data.get("refresh_token_expires_in",data.get("refreshTokenExpiresIn",0)) or 0)
        row.api_domain=data.get("api_domain",row.api_domain or "")
        if accounts_url: row.accounts_url=accounts_url
        row.scopes=",".join(data.get("scope",data.get("scopes",[])) if isinstance(data.get("scope",data.get("scopes",[])),list) else [str(data.get("scope",""))])
        row.open_id=str(data.get("open_id",data.get("openId","")))
        row.updated_at=datetime.now(timezone.utc)
        db.commit()
    finally: db.close()
def get_token(platform):
    secret_ready(); db=Session()
    try:
        row=db.query(Token).filter_by(platform=platform).first()
        if not row: raise HTTPException(409,f"{platform} 尚未完成授权")
        return row
    finally: db.close()

def state_for(platform):
    return serializer.dumps({"platform":platform,"nonce":secrets.token_urlsafe(16)})
def verify_state(state,platform):
    try: data=serializer.loads(state,max_age=600)
    except (BadSignature,SignatureExpired): raise HTTPException(400,"OAuth state 无效或已过期")
    if data.get("platform")!=platform: raise HTTPException(400,"OAuth state 平台不匹配")

@app.get("/health")
def health(): return {"ok":True,"service":"huoke-api","version":"0.1.0"}

@app.get("/oauth/{platform}/start")
async def oauth_start(platform:str):
    state=state_for(platform)
    if platform=="douyin":
        client=cfg("DOUYIN_CLIENT_KEY"); scopes=cfg("DOUYIN_SCOPES")
        if not client: raise HTTPException(503,"缺少 DOUYIN_CLIENT_KEY")
        url="https://open.douyin.com/platform/oauth/connect?"+urlencode({"client_key":client,"response_type":"code","scope":scopes,"redirect_uri":APP_BASE_URL+"/oauth/douyin/callback","state":state})
    elif platform=="kuaishou":
        appid=cfg("KUAISHOU_APP_ID"); scopes=cfg("KUAISHOU_SCOPES","user_info")
        if not appid: raise HTTPException(503,"缺少 KUAISHOU_APP_ID")
        url="https://open.kuaishou.com/oauth2/authorize?"+urlencode({"app_id":appid,"scope":scopes,"response_type":"code","ua":"pc","redirect_uri":APP_BASE_URL+"/oauth/kuaishou/callback","state":state})
    elif platform=="zoho":
        client=cfg("ZOHO_CLIENT_ID"); scopes=cfg("ZOHO_SCOPES","ZohoCRM.modules.leads.CREATE,ZohoCRM.modules.leads.UPDATE")
        if not client: raise HTTPException(503,"缺少 ZOHO_CLIENT_ID")
        url=cfg("ZOHO_ACCOUNTS_URL","https://accounts.zoho.com")+"/oauth/v2/auth?"+urlencode({"scope":scopes,"client_id":client,"response_type":"code","access_type":"offline","prompt":"consent","redirect_uri":APP_BASE_URL+"/oauth/zoho/callback","state":state})
    else: raise HTTPException(404,"未知平台")
    return RedirectResponse(url)

def oauth_app_redirect(platform: str, status: str):
    # Only fixed, supported platform names and status values enter the app deep link.
    if platform not in ("douyin", "kuaishou", "zoho"):
        platform = "unknown"
    if status not in ("success", "error"):
        status = "error"
    return RedirectResponse(
        "huoke://oauth?" + urlencode({"platform": platform, "status": status}),
        status_code=302,
    )

@app.get("/oauth/{platform}/callback")
async def oauth_callback(platform:str,code:str="",state:str="",error:str="",accounts_server:str=Query(default="",alias="accounts-server"),location:str=""):
    if platform not in ("douyin", "kuaishou", "zoho"):
        raise HTTPException(404, "未知平台")
    # Provider denial, missing code, or invalid/expired state must return the
    # user to the Android app without persisting any credential.
    if error:
        return oauth_app_redirect(platform, "error")
    try:
        verify_state(state,platform)
    except HTTPException:
        return oauth_app_redirect(platform, "error")
    if not code:
        return oauth_app_redirect(platform, "error")
    try:
        async with httpx.AsyncClient(timeout=25) as c:
            if platform=="douyin":
                data={"client_key":cfg("DOUYIN_CLIENT_KEY"),"client_secret":cfg("DOUYIN_CLIENT_SECRET"),"code":code,"grant_type":"authorization_code"}
                r=await c.post("https://open.douyin.com/oauth/access_token/",data=data)
                payload=r.json()
                if payload.get("data",{}).get("access_token"): payload=payload["data"]
                if payload.get("error_code",0) not in (0,"0",None): raise HTTPException(502,"抖音授权失败")
            elif platform=="kuaishou":
                params={"app_id":cfg("KUAISHOU_APP_ID"),"app_secret":cfg("KUAISHOU_APP_SECRET"),"code":code,"grant_type":"authorization_code"}
                r=await c.get("https://open.kuaishou.com/oauth2/access_token",params=params)
                payload=r.json()
                if payload.get("result")!=1: raise HTTPException(502,"快手授权失败")
            elif platform=="zoho":
                accounts=(accounts_server or cfg("ZOHO_ACCOUNTS_URL","https://accounts.zoho.com")).rstrip("/")
                data={"grant_type":"authorization_code","client_id":cfg("ZOHO_CLIENT_ID"),"client_secret":cfg("ZOHO_CLIENT_SECRET"),"redirect_uri":APP_BASE_URL+"/oauth/zoho/callback","code":code}
                r=await c.post(accounts+"/oauth/v2/token",data=data)
                payload=r.json()
                if "access_token" not in payload: raise HTTPException(502,"Zoho 授权失败")
                if payload.get("api_domain"): payload["api_domain"]=payload["api_domain"].rstrip("/")
            save_token(platform,payload,accounts_server if platform=="zoho" else "")
    except Exception:
        # Never leave the user stranded on a provider error page; do not expose
        # provider payloads or secrets in the browser redirect.
        return oauth_app_redirect(platform, "error")
    # Return to Android only after OAuth state validation and token persistence succeed.
    return oauth_app_redirect(platform, "success")

@app.post("/oauth/{platform}/refresh")
async def oauth_refresh(platform:str):
    row=get_token(platform); refresh=unseal(row.refresh)
    if not refresh: raise HTTPException(409,"没有可用 refresh_token，请重新授权")
    async with httpx.AsyncClient(timeout=25) as c:
        if platform=="douyin":
            r=await c.post("https://open.douyin.com/oauth/refresh_token/",data={"client_key":cfg("DOUYIN_CLIENT_KEY"),"grant_type":"refresh_token","refresh_token":refresh})
            payload=r.json().get("data",r.json())
            if payload.get("error_code",0) not in (0,"0",None): raise HTTPException(502,"抖音刷新失败: "+str(payload))
        elif platform=="kuaishou":
            params={"app_id":cfg("KUAISHOU_APP_ID"),"app_secret":cfg("KUAISHOU_APP_SECRET"),"refresh_token":refresh,"grant_type":"refresh_token"}
            r=await c.get("https://open.kuaishou.com/oauth2/refresh_token",params=params); payload=r.json()
            if payload.get("result")!=1: raise HTTPException(502,"快手刷新失败: "+str(payload))
        elif platform=="zoho":
            accounts=(row.accounts_url or cfg("ZOHO_ACCOUNTS_URL","https://accounts.zoho.com")).rstrip("/")
            r=await c.post(accounts+"/oauth/v2/token",data={"grant_type":"refresh_token","client_id":cfg("ZOHO_CLIENT_ID"),"client_secret":cfg("ZOHO_CLIENT_SECRET"),"refresh_token":refresh})
            payload=r.json()
            if "access_token" not in payload: raise HTTPException(502,"Zoho 刷新失败: "+str(payload))
        else: raise HTTPException(404,"未知平台")
    # Providers may rotate refresh tokens; persist the new one atomically.
    save_token(platform,payload,row.accounts_url)
    return {"ok":True,"platform":platform,"expires_in":payload.get("expires_in",payload.get("expiresIn"))}

class LeadIn(BaseModel):
    source:str=Field(min_length=2,max_length=40)
    source_id:str=Field(default="",max_length=200)
    name:str=""
    phone:str=""
    email:str=""
    company:str="未提供"
    product:str=""
    region:str=""
    content:str=""
    consent:str="unknown"

@app.post("/api/leads")
async def receive_lead(item:LeadIn,authorization:str|None=Header(default=None)):
    secret_ready()
    if authorization!=f"Bearer {INBOUND}": raise HTTPException(401,"Unauthorized")
    db=Session()
    try:
        row=None
        source_id=item.source_id or secrets.token_hex(16)
        row=db.query(Lead).filter_by(source=item.source,source_id=source_id).first()
        if not row: row=Lead(source=item.source,source_id=source_id); db.add(row)
        for k,v in item.model_dump().items(): setattr(row,k,v)
        # Keep the generated id when the caller did not supply one.
        row.source_id=source_id
        db.commit(); db.refresh(row)
        return {"ok":True,"lead_id":row.id,"status":row.sync_status}
    finally: db.close()

@app.post("/api/leads/{lead_id}/sync-zoho")
async def sync_zoho(lead_id:int,authorization:str|None=Header(default=None)):
    secret_ready()
    if authorization!=f"Bearer {INBOUND}": raise HTTPException(401,"Unauthorized")
    row_token=get_token("zoho")
    if row_token.expires_at<int(time.time())+90:
        await oauth_refresh("zoho"); row_token=get_token("zoho")
    db=Session()
    try:
        lead=db.query(Lead).filter_by(id=lead_id).first()
        if not lead: raise HTTPException(404,"线索不存在")
        # Zoho requires Last_Name. Do not fabricate contact details; use a neutral placeholder only when absent.
        record={"Last_Name":lead.name.strip() or "未提供","Company":lead.company or "未提供","Lead_Source":"Other","Description":f"来源平台: {lead.source}\n产品: {lead.product}\n地区: {lead.region}\n公开需求: {lead.content}\n联系方式授权状态: {lead.consent}"}
        if lead.phone: record["Phone"]=lead.phone
        if lead.email: record["Email"]=lead.email
        domain=(row_token.api_domain or cfg("ZOHO_API_DOMAIN","https://www.zohoapis.com")).rstrip("/")
        async with httpx.AsyncClient(timeout=25) as c:
            resp=await c.post(domain+"/crm/v8/Leads/upsert",headers={"Authorization":"Zoho-oauthtoken "+unseal(row_token.access)},json={"data":[record],"duplicate_check_fields":["Email","Phone"] if lead.email and lead.phone else (["Email"] if lead.email else (["Phone"] if lead.phone else []))})
        result=resp.json()
        if resp.status_code>=400 or not result.get("data") or result["data"][0].get("status")!="success":
            lead.sync_status="failed"; db.add(SyncLog(lead_id=lead.id,status="failed",detail=json.dumps(result,ensure_ascii=False))); db.commit()
            raise HTTPException(502,"Zoho 同步失败: "+json.dumps(result,ensure_ascii=False))
        lead.zoho_id=str(result["data"][0].get("details",{}).get("id","")); lead.sync_status="synced"
        db.add(SyncLog(lead_id=lead.id,status="success",detail=lead.zoho_id)); db.commit()
        return {"ok":True,"lead_id":lead.id,"zoho_id":lead.zoho_id,"status":"synced"}
    finally: db.close()

@app.get("/api/status")
def status(authorization:str|None=Header(default=None)):
    secret_ready()
    if authorization!=f"Bearer {INBOUND}": raise HTTPException(401,"Unauthorized")
    db=Session()
    try:
        out={}
        for p in ("douyin","kuaishou","zoho"):
            t=db.query(Token).filter_by(platform=p).first()
            out[p]={"authorized":bool(t),"expires_at":t.expires_at if t else None,"scopes":t.scopes if t else ""}
        return out
    finally: db.close()


# --- Social comment intent pipeline (separate from legacy form-lead API) ---
import json as _json
from intent import classify_comment
from social_models import SocialLead
SocialLead.__table__.create(bind=engine, checkfirst=True)

class SocialCommentIn(BaseModel):
    platform: str = Field(pattern="^(douyin|kuaishou)$")
    content_type: str = Field(default="comment", pattern="^(comment|dm)$")
    platform_content_id: str = Field(min_length=1, max_length=200)
    content_text: str = Field(min_length=1, max_length=10000)
    author_platform_id: str = ""
    author_nickname: str = ""
    author_profile_url: str = ""
    post_id: str = ""
    post_title: str = ""
    post_url: str = ""

@app.post("/api/social-comments")
async def receive_social_comment(item: SocialCommentIn, authorization: str | None = Header(default=None)):
    secret_ready()
    if authorization != f"Bearer {INBOUND}":
        raise HTTPException(401, "Unauthorized")
    parsed = classify_comment(item.content_text)
    if parsed.get("intent_type") not in ("high_intent", "medium_intent") or parsed.get("intent_score", 0) < 70:
        return {"ok": True, "accepted": False, "reason": parsed.get("intent_reason", "非目标客户"), "intent": parsed}
    db = Session()
    try:
        row = db.query(SocialLead).filter_by(platform=item.platform, platform_content_id=item.platform_content_id).first()
        if row is None:
            row = SocialLead(platform=item.platform, platform_content_id=item.platform_content_id)
            db.add(row)
        for key, value in item.model_dump().items():
            setattr(row, key, value)
        row.product_terms = _json.dumps(parsed["product_terms"], ensure_ascii=False)
        row.quantity = parsed["quantity"] or ""
        row.unit = parsed["unit"] or ""
        row.price_mentioned = parsed["price_mentioned"] or ""
        row.intent_type = parsed["intent_type"]
        row.intent_score = parsed["intent_score"]
        row.intent_reason = parsed["intent_reason"]
        db.commit()
        db.refresh(row)
        return {"ok": True, "social_lead_id": row.id, "intent": parsed, "status": row.status}
    finally:
        db.close()

@app.get("/api/social-leads")
def list_social_leads(min_score: int = 70, platform: str = "", authorization: str | None = Header(default=None)):
    secret_ready()
    if authorization != f"Bearer {INBOUND}":
        raise HTTPException(401, "Unauthorized")
    db = Session()
    try:
        q = db.query(SocialLead).filter(SocialLead.intent_score >= max(70, min_score), SocialLead.intent_type.in_(["high_intent", "medium_intent"]))
        if platform:
            if platform not in ("douyin", "kuaishou"):
                raise HTTPException(400, "platform 仅支持 douyin/kuaishou")
            q = q.filter_by(platform=platform)
        rows = q.order_by(SocialLead.intent_score.desc(), SocialLead.captured_at.desc()).limit(200).all()
        return [{"id":r.id,"platform":r.platform,"content_type":r.content_type,"content_text":r.content_text,
                 "author_nickname":r.author_nickname,"post_url":r.post_url,"product_terms":_json.loads(r.product_terms or "[]"),
                 "quantity":r.quantity,"unit":r.unit,"price_mentioned":r.price_mentioned,"intent_type":r.intent_type,
                 "intent_score":r.intent_score,"intent_reason":r.intent_reason,"status":r.status,"zoho_synced":bool(r.zoho_id)} for r in rows]
    finally:
        db.close()

@app.post("/api/social-leads/{lead_id}/sync-zoho")
async def sync_social_lead_to_zoho(lead_id: int, authorization: str | None = Header(default=None)):
    secret_ready()
    if authorization != f"Bearer {INBOUND}":
        raise HTTPException(401, "Unauthorized")
    token = get_token("zoho")
    if token.expires_at < int(time.time()) + 90:
        await oauth_refresh("zoho")
        token = get_token("zoho")
    db = Session()
    try:
        lead = db.query(SocialLead).filter_by(id=lead_id).first()
        if not lead:
            raise HTTPException(404, "社交线索不存在")
        if lead.intent_type not in ("high_intent", "medium_intent") or lead.intent_score < 70:
            raise HTTPException(422, "仅允许同步高意向/中意向黄金白银客户")
        if lead.zoho_id or lead.status == "synced":
            return {"ok": True, "social_lead_id": lead.id, "zoho_id": lead.zoho_id, "status": "already_synced"}
        # Claim the row atomically before calling Zoho. This prevents concurrent
        # retries from creating duplicate CRM records for the same platform comment.
        claimed = db.query(SocialLead).filter(
            SocialLead.id == lead.id,
            SocialLead.zoho_id == "",
            SocialLead.status != "syncing",
            SocialLead.status != "synced",
        ).update({SocialLead.status: "syncing"}, synchronize_session=False)
        db.commit()
        db.refresh(lead)
        if not claimed:
            if lead.zoho_id or lead.status == "synced":
                return {"ok": True, "social_lead_id": lead.id, "zoho_id": lead.zoho_id, "status": "already_synced"}
            return {"ok": True, "social_lead_id": lead.id, "status": "sync_in_progress"}
        description = (
            f"平台：{lead.platform}\\n内容类型：{lead.content_type}\\n评论原文：{lead.content_text}\\n"
            f"商品：{lead.product_terms}\\n数量：{lead.quantity}{lead.unit}\\n提及价格：{lead.price_mentioned}\\n"
            f"意向类型：{lead.intent_type}\\n意向分：{lead.intent_score}\\n判断依据：{lead.intent_reason}\\n"
            f"作品链接：{lead.post_url}\\n评论用户公开昵称：{lead.author_nickname}"
        )
        record = {"Last_Name": lead.author_nickname.strip() or "平台用户",
                  "Company": "社交平台客户", "Lead_Source": "Other", "Description": description}
        domain = (token.api_domain or cfg("ZOHO_API_DOMAIN", "https://www.zohoapis.com")).rstrip("/")
        # Optional crash-safe deduplication: configure a Zoho Leads single-line field
        # marked both Unique and External ID. Never assume a custom field exists.
        external_id_field = cfg("ZOHO_SOCIAL_EXTERNAL_ID_FIELD")
        if external_id_field:
            record[external_id_field] = f"{lead.platform}:{lead.platform_content_id}"
            zoho_endpoint = "/crm/v8/Leads/upsert"
            zoho_payload = {"data": [record], "duplicate_check_fields": [external_id_field]}
        else:
            zoho_endpoint = "/crm/v8/Leads"
            zoho_payload = {"data": [record]}
        try:
            async with httpx.AsyncClient(timeout=25) as c:
                resp = await c.post(domain + zoho_endpoint, headers={"Authorization":"Zoho-oauthtoken " + unseal(token.access)}, json=zoho_payload)
            result = resp.json()
            if resp.status_code >= 400 or not result.get("data") or result["data"][0].get("status") != "success":
                raise HTTPException(502, "Zoho 同步失败: " + _json.dumps(result, ensure_ascii=False))
            lead.zoho_id = str(result["data"][0].get("details", {}).get("id", ""))
            if not lead.zoho_id:
                raise HTTPException(502, "Zoho 返回成功但没有线索 ID，暂不标记同步完成")
            lead.status = "synced"
            db.commit()
            return {"ok": True, "social_lead_id": lead.id, "zoho_id": lead.zoho_id, "status": "synced"}
        except Exception as exc:
            lead.status = "new"
            db.commit()
            if isinstance(exc, HTTPException):
                raise
            raise HTTPException(502, "Zoho 请求异常，已释放同步锁，可安全重试: " + str(exc))
    finally:
        db.close()


# --- Kuaishou official live-comment webhook ---
import hmac as _hmac
import hashlib as _hashlib

def _kuaishou_webhook_signature(raw: bytes, secret: str) -> str:
    """Verify Webhook signatures using the algorithm referenced by Kuaishou's Webhook guide (Appendix 1)."""
    envelope = _json.loads(raw.decode("utf-8"))
    if not isinstance(envelope, dict):
        raise ValueError("Webhook body must be a JSON object")
    pairs = []
    for key, value in envelope.items():
        if key in ("sign", "access_token") or value is None or value == "" or value == [] or value == {}:
            continue
        if isinstance(value, (dict, list)):
            rendered = _json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        elif isinstance(value, bool):
            rendered = "true" if value else "false"
        else:
            rendered = str(value)
        pairs.append((str(key), rendered))
    pairs.sort(key=lambda item: item[0])
    canonical = "&".join(f"{key}={value}" for key, value in pairs) + secret
    return _hashlib.md5(canonical.encode("utf-8")).hexdigest()


@app.post("/webhooks/kuaishou/live-comments")
async def kuaishou_live_comment_webhook(request: Request):
    raw = await request.body()
    # The Webhook access guide explicitly points to Appendix 1 request-signing rules.
    # This is NOT Appendix 2's raw-body + app_secret payment-callback signature.
    secret = cfg("KUAISHOU_APP_SECRET") or cfg("KUAISHOU_WEBHOOK_SECRET")
    expected_app = cfg("KUAISHOU_APP_ID")
    signature = request.headers.get("kwaisign", "")
    if not secret:
        raise HTTPException(503, "缺少 KUAISHOU_APP_SECRET")
    try:
        expected = _kuaishou_webhook_signature(raw, secret)
        envelope = _json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise HTTPException(400, "快手 Webhook JSON 格式错误")
    if not signature or not _hmac.compare_digest(expected.lower(), signature.lower()):
        raise HTTPException(401, "快手 Webhook 签名校验失败")
    if expected_app and str(envelope.get("app_id", "")) != expected_app:
        raise HTTPException(403, "快手 Webhook app_id 不匹配")

    data = envelope.get("data", {})
    payload = data if isinstance(data, list) else data.get("payload", data.get("comments", [])) if isinstance(data, dict) else []
    if not isinstance(payload, list):
        payload = []
    message_id = str(envelope.get("message_id", "") or "")
    accepted, discarded = 0, 0
    db = Session()
    try:
        for index, comment in enumerate(payload):
            if not isinstance(comment, dict):
                continue
            content = str(comment.get("content", "") or "").strip()
            if not content:
                continue
            parsed = classify_comment(content)
            if parsed.get("intent_type") not in ("high_intent", "medium_intent") or parsed.get("intent_score", 0) < 70:
                discarded += 1
                continue
            user = comment.get("userInfo", {}) or {}
            business_id = str(comment.get("uniqueNo") or comment.get("comment_id") or f"{message_id}:{index}")
            row = db.query(SocialLead).filter_by(platform="kuaishou", platform_content_id=business_id).first()
            if row is None:
                row = SocialLead(platform="kuaishou", platform_content_id=business_id)
                db.add(row)
            row.content_type = "comment"
            row.content_text = content
            row.author_platform_id = str(user.get("userId", "") or "")
            row.author_nickname = str(user.get("userName", "") or "")
            row.product_terms = _json.dumps(parsed["product_terms"], ensure_ascii=False)
            row.quantity = parsed["quantity"] or ""
            row.unit = parsed["unit"] or ""
            row.price_mentioned = parsed["price_mentioned"] or ""
            row.intent_type = parsed["intent_type"]
            row.intent_score = parsed["intent_score"]
            row.intent_reason = parsed["intent_reason"]
            accepted += 1
        db.commit()
    finally:
        db.close()
    return {"result": 1, "message_id": message_id, "accepted": accepted, "discarded": discarded}

# --- Official Douyin comment-read adapters ---
from urllib.parse import quote as _quote

_douyin_client_token = {"value": "", "expires_at": 0}

def _require_scope(token_row, required):
    granted = {x.strip() for x in (token_row.scopes or "").replace(" ", "").split(",") if x.strip()}
    if required not in granted:
        raise HTTPException(403, f"抖音应用未获批 {required} 权限；请先在开放平台申请并让账号重新授权")

async def _douyin_app_token():
    now = int(time.time())
    if _douyin_client_token["value"] and _douyin_client_token["expires_at"] > now + 60:
        return _douyin_client_token["value"]
    client_key, client_secret = cfg("DOUYIN_CLIENT_KEY"), cfg("DOUYIN_CLIENT_SECRET")
    if not client_key or not client_secret:
        raise HTTPException(503, "缺少 DOUYIN_CLIENT_KEY / DOUYIN_CLIENT_SECRET")
    async with httpx.AsyncClient(timeout=25) as client:
        resp = await client.post("https://open.douyin.com/oauth/client_token/",
            data={"client_key":client_key,"client_secret":client_secret,"grant_type":"client_credential"})
    payload = resp.json()
    data = payload.get("data", payload)
    if resp.status_code >= 400 or data.get("error_code", 0) not in (0, "0", None) or not data.get("access_token"):
        raise HTTPException(502, "抖音 client_token 获取失败: " + json.dumps(payload, ensure_ascii=False))
    _douyin_client_token["value"] = data["access_token"]
    _douyin_client_token["expires_at"] = now + int(data.get("expires_in", 7200))
    return _douyin_client_token["value"]

@app.get("/api/douyin/comments")
async def read_douyin_comments(
    video_id: str = Query(min_length=1, max_length=2048),
    source: str = Query(default="my_video", pattern="^(my_video|keyword_video)$"),
    cursor: int = Query(default=0, ge=0),
    count: int = Query(default=20, ge=1, le=50),
    authorization: str | None = Header(default=None)
):
    """Read one page of comments for an authorized user's video or an approved keyword-search video."""
    secret_ready()
    if authorization != f"Bearer {INBOUND}":
        raise HTTPException(401, "Unauthorized")
    params = {"cursor": cursor, "count": min(count, 20 if source == "my_video" else 50)}
    if source == "my_video":
        token = get_token("douyin")
        _require_scope(token, "item.comment")
        if not token.open_id:
            raise HTTPException(409, "抖音授权未返回 open_id，请重新完成账号授权")
        params.update({"open_id": token.open_id, "item_id": video_id, "sort_type": "time"})
        access = unseal(token.access)
        endpoint = "https://open.douyin.com/item/comment/list/"
    else:
        # sec_item_id must be the encrypted ID returned by /video/search/.
        access = await _douyin_app_token()
        params["sec_item_id"] = video_id
        endpoint = "https://open.douyin.com/video/search/comment/list/"
    async with httpx.AsyncClient(timeout=25) as client:
        resp = await client.get(endpoint, params=params, headers={"access-token": access, "Content-Type":"application/json"})
    try:
        payload = resp.json()
    except ValueError:
        raise HTTPException(502, "抖音评论接口返回非 JSON 响应")
    data = payload.get("data", {})
    code = data.get("error_code", payload.get("error_code", 0))
    if resp.status_code >= 400 or code not in (0, "0", None):
        raise HTTPException(502, "抖音评论读取失败: " + json.dumps(payload, ensure_ascii=False))
    comments = data.get("list", [])
    return {
        "ok": True, "platform": "douyin", "source": source,
        "video_id": video_id, "cursor": data.get("cursor", cursor),
        "has_more": bool(data.get("has_more", False)),
        "comments": [{
            "comment_id": str(x.get("comment_id", "")),
            "content": x.get("content", ""),
            "create_time": x.get("create_time"),
            "comment_user_id": str(x.get("comment_user_id", x.get("user_id", ""))),
            "nickname": x.get("nickname", x.get("user_nickname", "")),
            "digg_count": x.get("digg_count", 0),
            "reply_comment_total": x.get("reply_comment_total", 0)
        } for x in comments]
    }


@app.get("/api/douyin/keyword-comments")
async def search_douyin_keyword_comments(
    keyword: str = Query(min_length=1, max_length=30),
    cursor: int = Query(default=0, ge=0),
    count: int = Query(default=10, ge=1, le=20),
    within_seconds: int = Query(default=3600, ge=60, le=86400),
    video_pages: int = Query(default=3, ge=1, le=5),
    comment_pages: int = Query(default=3, ge=1, le=5),
    authorization: str | None = Header(default=None),
):
    """Search approved business keywords and scan bounded pages for recent buyer comments."""
    secret_ready()
    if authorization != f"Bearer {INBOUND}":
        raise HTTPException(401, "Unauthorized")
    token = get_token("douyin")
    _require_scope(token, "video.search")
    if not token.open_id:
        raise HTTPException(409, "抖音授权未返回 open_id，请重新完成账号授权")

    access = unseal(token.access)
    user_headers = {"access-token": access, "Content-Type": "application/json"}
    app_access = await _douyin_app_token()
    app_headers = {"access-token": app_access, "Content-Type": "application/json"}
    now = int(time.time())
    results, seen_comments, seen_videos = [], set(), set()
    checked_videos = 0
    video_cursor = cursor
    has_more_videos = False

    async with httpx.AsyncClient(timeout=30) as client:
        for _ in range(video_pages):
            search_resp = await client.get(
                "https://open.douyin.com/video/search/",
                params={"open_id": token.open_id, "cursor": video_cursor, "count": count, "keyword": keyword},
                headers=user_headers,
            )
            try:
                search_payload = search_resp.json()
            except ValueError:
                raise HTTPException(502, "抖音关键词视频搜索返回非 JSON")
            search_data = search_payload.get("data", {})
            search_code = search_data.get("error_code", search_payload.get("error_code", 0))
            if search_resp.status_code >= 400 or search_code not in (0, "0", None):
                raise HTTPException(502, "抖音关键词视频搜索失败: " + json.dumps(search_payload, ensure_ascii=False))

            videos = search_data.get("list", search_data.get("video_list", [])) or []
            next_video_cursor = search_data.get("cursor", video_cursor)
            has_more_videos = bool(search_data.get("has_more", False))
            if has_more_videos and next_video_cursor == video_cursor:
                raise HTTPException(502, "抖音视频搜索分页游标未前进，已停止扫描以防重复请求")
            video_cursor = next_video_cursor

            for video in videos:
                sec_item_id = str(video.get("sec_item_id", "") or "")
                if not sec_item_id or sec_item_id in seen_videos:
                    continue
                seen_videos.add(sec_item_id)
                checked_videos += 1
                comment_cursor = 0
                for _ in range(comment_pages):
                    comment_resp = await client.get(
                        "https://open.douyin.com/video/search/comment/list/",
                        params={"sec_item_id": sec_item_id, "cursor": comment_cursor, "count": 50},
                        headers=app_headers,
                    )
                    try:
                        comment_payload = comment_resp.json()
                    except ValueError:
                        raise HTTPException(502, "抖音评论分页返回非 JSON，已停止本次扫描，避免把不完整结果当成完整结果")
                    comment_data = comment_payload.get("data", {})
                    comment_code = comment_data.get("error_code", comment_payload.get("error_code", 0))
                    if comment_resp.status_code >= 400 or comment_code not in (0, "0", None):
                        raise HTTPException(502, "抖音评论分页读取失败: " + json.dumps(comment_payload, ensure_ascii=False))

                    for comment in (comment_data.get("list", []) or []):
                        comment_id = str(comment.get("comment_id", "") or "")
                        created = comment.get("create_time")
                        try:
                            created = int(created)
                        except (TypeError, ValueError):
                            continue
                        age = now - created
                        if age < 0 or age > within_seconds:
                            continue
                        content = str(comment.get("content", "") or "")
                        parsed = classify_comment(content)
                        terms = parsed.get("product_terms", [])
                        if not any(term in ("金条", "黄金", "银条", "白银", "金币", "银币", "金砖") for term in terms):
                            continue
                        if parsed.get("intent_type") not in ("high_intent", "medium_intent") or parsed.get("intent_score", 0) < 70:
                            continue
                        dedupe_key = comment_id or f"{sec_item_id}:{created}:{content}"
                        if dedupe_key in seen_comments:
                            continue
                        seen_comments.add(dedupe_key)
                        results.append({
                            "platform": "douyin", "keyword": keyword,
                            "comment_id": comment_id, "content": content,
                            "create_time": created, "age_seconds": age,
                            "comment_user_id": str(comment.get("comment_user_id", comment.get("user_id", ""))),
                            "nickname": comment.get("nickname", comment.get("user_nickname", "")),
                            "intent_type": parsed["intent_type"], "intent_score": parsed["intent_score"],
                            "product_terms": terms, "quantity": parsed.get("quantity") or "",
                            "unit": parsed.get("unit") or "", "price_mentioned": parsed.get("price_mentioned") or "",
                            "post_id": sec_item_id,
                            "post_title": str(video.get("title", video.get("desc", "")) or ""),
                            "post_url": str(video.get("share_url", "") or ""),
                        })
                    next_comment_cursor = comment_data.get("cursor", comment_cursor)
                    if not comment_data.get("has_more", False):
                        break
                    if next_comment_cursor == comment_cursor:
                        raise HTTPException(502, "抖音评论分页游标未前进，已停止扫描以防重复请求")
                    comment_cursor = next_comment_cursor

            if not has_more_videos:
                break

    search_data = {"cursor": video_cursor, "has_more": has_more_videos}

    # Persist every qualified buyer comment into the same lead table used by the UI.
    # The unique (platform, platform_content_id) key makes repeated scans idempotent.
    stored_leads = 0
    db = Session()
    try:
        for item in results:
            source_id = item["comment_id"] or f'{item["post_id"]}:{item["create_time"]}:{hashlib.sha256(item["content"].encode("utf-8")).hexdigest()[:16]}'
            row = db.query(SocialLead).filter_by(
                platform="douyin", platform_content_id=source_id
            ).first()
            if row is None:
                row = SocialLead(platform="douyin", platform_content_id=source_id)
                db.add(row)
            row.content_type = "comment"
            row.content_text = item["content"]
            row.author_platform_id = item["comment_user_id"]
            row.author_nickname = item["nickname"]
            row.post_id = item["post_id"]
            row.post_title = item["post_title"]
            row.post_url = item["post_url"]
            row.product_terms = _json.dumps(item["product_terms"], ensure_ascii=False)
            row.quantity = item["quantity"]
            row.unit = item["unit"]
            row.price_mentioned = item["price_mentioned"]
            row.intent_type = item["intent_type"]
            row.intent_score = item["intent_score"]
            row.intent_reason = "抖音关键词视频评论自动采集；" + item["intent_type"]
            stored_leads += 1
        db.commit()
    finally:
        db.close()

    results.sort(key=lambda x: x["create_time"], reverse=True)
    return {
        "ok": True, "platform": "douyin", "keyword": keyword,
        "within_seconds": within_seconds, "checked_videos": checked_videos,
        "returned_comments": len(results), "stored_leads": stored_leads, "videos_cursor": search_data.get("cursor", cursor),
        "has_more_videos": bool(search_data.get("has_more", False)),
        "comments": results,
        "note": "仅搜索平台审核通过的关键词及近一天公开视频；评论昵称/作品链接以官方接口实际返回字段为准。",
    }


# --- Automatic social comment collection ---
# The worker only polls platform APIs that are already implemented and authorized.
# Kuaishou comments continue to arrive through its signed live-comment webhook;
# no undocumented all-platform short-video search endpoint is fabricated.
import asyncio as _asyncio
import logging as _logging

_collect_logger = _logging.getLogger("huoke.collector")
_collect_task = None
_collect_stop = None

def _auto_collect_keywords():
    raw = cfg("AUTO_COLLECT_KEYWORDS", "黄金求购,购买黄金,买金条,金条求购,白银求购,购买白银,买银条,银条求购")
    return list(dict.fromkeys(x.strip() for x in raw.split(",") if x.strip()))[:20]

async def _auto_collect_worker():
    interval = max(300, int(cfg("AUTO_COLLECT_INTERVAL_SECONDS", "3600") or "3600"))
    keywords = _auto_collect_keywords()
    if not keywords:
        _collect_logger.warning("自动采集未启动：没有配置关键词")
        return
    _collect_logger.info("抖音自动评论采集已启动；关键词数=%s；间隔=%s秒", len(keywords), interval)
    while not _collect_stop.is_set():
        if cfg("AUTO_COLLECT_ENABLED", "true").lower() not in ("0", "false", "no", "off"):
            if SECRET and ENC_KEY and INBOUND:
                for keyword in keywords:
                    if _collect_stop.is_set():
                        break
                    try:
                        result = await search_douyin_keyword_comments(
                            keyword=keyword, cursor=0, count=10, within_seconds=3600,
                            video_pages=2, comment_pages=2,
                            authorization=f"Bearer {INBOUND}",
                        )
                        _collect_logger.info(
                            "抖音扫描完成 keyword=%s videos=%s comments=%s stored=%s",
                            keyword, result.get("checked_videos", 0),
                            result.get("returned_comments", 0), result.get("stored_leads", 0),
                        )
                    except Exception as exc:
                        # Never turn a failed platform request into a successful scan.
                        _collect_logger.warning("抖音扫描失败 keyword=%s error=%s", keyword, str(exc)[:500])
            else:
                _collect_logger.warning("自动采集等待服务端密钥配置")
        try:
            await _asyncio.wait_for(_collect_stop.wait(), timeout=interval)
        except _asyncio.TimeoutError:
            pass

@app.on_event("startup")
async def start_auto_comment_collection():
    global _collect_task, _collect_stop
    if _collect_task and not _collect_task.done():
        return
    _collect_stop = _asyncio.Event()
    _collect_task = _asyncio.create_task(_auto_collect_worker())

@app.on_event("shutdown")
async def stop_auto_comment_collection():
    global _collect_task, _collect_stop
    if _collect_stop:
        _collect_stop.set()
    if _collect_task:
        _collect_task.cancel()
        try:
            await _collect_task
        except _asyncio.CancelledError:
            pass
    _collect_task = None
    _collect_stop = None


# --- Mobile app collection controls ---
class CollectRequest(BaseModel):
    keywords: list[str] = Field(default_factory=list, max_length=20)

def _check_inbound(authorization):
    secret_ready()
    if authorization != f"Bearer {INBOUND}":
        raise HTTPException(401, "Unauthorized")

@app.post("/api/collect/douyin")
async def collect_douyin_now(item: CollectRequest, authorization: str | None = Header(default=None)):
    """Run a real, bounded Douyin keyword -> video -> comment scan on demand."""
    _check_inbound(authorization)
    token = get_token("douyin")
    _require_scope(token, "video.search")
    keywords = list(dict.fromkeys(x.strip() for x in item.keywords if x and x.strip()))[:20]
    if not keywords:
        keywords = _auto_collect_keywords()
    reports = []
    for keyword in keywords:
        result = await search_douyin_keyword_comments(
            keyword=keyword, cursor=0, count=10, within_seconds=86400,
            video_pages=2, comment_pages=2, authorization=f"Bearer {INBOUND}",
        )
        reports.append({
            "keyword": keyword,
            "videos": result.get("checked_videos", 0),
            "comments": result.get("returned_comments", 0),
            "stored": result.get("stored_leads", 0),
        })
    return {
        "ok": True, "platform": "douyin", "keywords_scanned": len(reports),
        "videos_checked": sum(x["videos"] for x in reports),
        "comments_matched": sum(x["comments"] for x in reports),
        "leads_saved": sum(x["stored"] for x in reports),
        "details": reports,
    }

@app.post("/api/collect/kuaishou")
async def test_kuaishou_collection(authorization: str | None = Header(default=None)):
    """Report actual Kuaishou account state and the currently wired comment ingestion path."""
    _check_inbound(authorization)
    token = get_token("kuaishou")
    scopes = [x.strip() for x in (token.scopes or "").split(",") if x.strip()]
    return {
        "ok": False,
        "platform": "kuaishou",
        "authorized": True,
        "scopes": scopes,
        "message": "快手账号授权已保存；当前接通的是签名直播评论接收入口。官方普通 OAuth 接口未提供全站关键词视频搜索及他人短视频评论列表接口，因此不能把账号登录伪装成全站评论采集。",
        "comment_ingest": "/webhooks/kuaishou/live-comments",
        "next_test": "需要先收到快手真实直播评论推送，系统才会筛选并保存买家评论。",
    }
