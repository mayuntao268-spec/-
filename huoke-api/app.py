import os, time, secrets, hashlib, json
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

APP_BASE_URL=os.getenv("APP_BASE_URL","http://localhost:8000").rstrip("/")
SECRET=os.getenv("APP_SECRET_KEY","").strip()
ENC_KEY=os.getenv("TOKEN_ENCRYPTION_KEY","").strip()
INBOUND=os.getenv("INBOUND_API_KEY","").strip()
if not SECRET or not ENC_KEY or not INBOUND:
    # App can boot for health checks, but protected integrations fail closed.
    pass
fernet=Fernet(ENC_KEY.encode()) if ENC_KEY else None
serializer=URLSafeTimedSerializer(SECRET or "development-only-change-me")
DB=os.getenv("DATABASE_URL","sqlite:///./huoke.db")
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

@app.get("/oauth/{platform}/callback")
async def oauth_callback(platform:str,code:str="",state:str="",error:str="",accounts_server:str=Query(default="",alias="accounts-server"),location:str=""):
    if error: raise HTTPException(400,"用户拒绝授权: "+error)
    verify_state(state,platform)
    if not code: raise HTTPException(400,"授权回调缺少 code")
    async with httpx.AsyncClient(timeout=25) as c:
        if platform=="douyin":
            data={"client_key":cfg("DOUYIN_CLIENT_KEY"),"client_secret":cfg("DOUYIN_CLIENT_SECRET"),"code":code,"grant_type":"authorization_code"}
            r=await c.post("https://open.douyin.com/oauth/access_token/",data=data)
            payload=r.json()
            if payload.get("data",{}).get("access_token"): payload=payload["data"]
            if payload.get("error_code",0) not in (0,"0",None): raise HTTPException(502,"抖音授权失败: "+str(payload))
        elif platform=="kuaishou":
            params={"app_id":cfg("KUAISHOU_APP_ID"),"app_secret":cfg("KUAISHOU_APP_SECRET"),"code":code,"grant_type":"authorization_code"}
            r=await c.get("https://open.kuaishou.com/oauth2/access_token",params=params)
            payload=r.json()
            if payload.get("result")!=1: raise HTTPException(502,"快手授权失败: "+str(payload))
        elif platform=="zoho":
            accounts=(accounts_server or cfg("ZOHO_ACCOUNTS_URL","https://accounts.zoho.com")).rstrip("/")
            data={"grant_type":"authorization_code","client_id":cfg("ZOHO_CLIENT_ID"),"client_secret":cfg("ZOHO_CLIENT_SECRET"),"redirect_uri":APP_BASE_URL+"/oauth/zoho/callback","code":code}
            r=await c.post(accounts+"/oauth/v2/token",data=data)
            payload=r.json()
            if "access_token" not in payload: raise HTTPException(502,"Zoho 授权失败: "+str(payload))
            if payload.get("api_domain"): payload["api_domain"]=payload["api_domain"].rstrip("/")
        else: raise HTTPException(404,"未知平台")
    save_token(platform,payload,accounts_server if platform=="zoho" else "")
    return {"ok":True,"platform":platform,"message":"授权凭证已加密保存","scopes":payload.get("scopes",payload.get("scope",[]))}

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
