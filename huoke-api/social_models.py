"""Independent social-intent lead storage; no phone-number requirement."""
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, UniqueConstraint
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class SocialLead(Base):
    __tablename__ = "social_intent_leads"
    id = Column(Integer, primary_key=True)
    platform = Column(String(20), nullable=False)
    content_type = Column(String(20), nullable=False, default="comment")
    platform_content_id = Column(String(200), nullable=False)
    author_platform_id = Column(String(200), default="")
    author_nickname = Column(String(200), default="")
    author_profile_url = Column(Text, default="")
    post_id = Column(String(200), default="")
    post_title = Column(Text, default="")
    post_url = Column(Text, default="")
    content_text = Column(Text, nullable=False)
    product_terms = Column(Text, default="[]")
    quantity = Column(String(80), default="")
    unit = Column(String(40), default="")
    price_mentioned = Column(String(80), default="")
    intent_type = Column(String(40), default="uncertain")
    intent_score = Column(Integer, default=0)
    intent_reason = Column(Text, default="")
    status = Column(String(30), default="new")
    zoho_id = Column(String(100), default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    captured_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    __table_args__ = (UniqueConstraint("platform", "platform_content_id", name="uq_social_platform_content"),)
