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
DB=os.getenv("DATABASE_URL","sqlite:///./huoke.db").strip()
# Managed platforms commonly provide postgres:// or postgresql:// URLs.
# Use psycopg 3 explicitly so PostgreSQL works with SQLAlchemy 2.x.
if DB.startswith("postgres://"):
    DB = "postgresql+psycopg://" + DB[len("postgres://"):]
elif DB.startswith("postgresql://"):
    DB = "postgresql+psycopg://" + DB[len("postgresql://"):]
engine=create_engine(DB,connect_args={"check_same_thread":False} if DB.startswith("sqlite") else {})
Session=sessionmaker(bind=engine,expire_on_commit=False)