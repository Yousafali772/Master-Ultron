"""Database engine, session management, and ORM models for SQLite & PostgreSQL."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import get_env


def _normalize_db_url(raw_url: str) -> str:
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql://", 1)
    return raw_url


DATABASE_URL = _normalize_db_url(get_env("DATABASE_URL", "sqlite:///./ultron.db"))

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class ConfigSetting(Base):
    __tablename__ = "config_settings"

    key = Column(String(128), primary_key=True)
    encrypted_value = Column(Text, nullable=False, default="")
    is_secret = Column(Boolean, nullable=False, default=False)
    category = Column(String(64), nullable=False, default="general")
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)


class IntegrationStatus(Base):
    __tablename__ = "integration_statuses"

    name = Column(String(64), primary_key=True)
    display_name = Column(String(128), nullable=False)
    status = Column(String(32), nullable=False, default="awaiting_config")
    last_sync = Column(DateTime, nullable=True)
    last_error = Column(Text, nullable=True)
    config_meta_json = Column(Text, nullable=False, default="{}")


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), nullable=False, default="default", index=True)
    role = Column(String(32), nullable=False)
    content = Column(Text, nullable=False)
    interaction_id = Column(String(128), nullable=True)
    language = Column(String(32), nullable=True, default="hinglish")
    created_at = Column(DateTime, default=utc_now, index=True)


class MemoryEntry(Base):
    __tablename__ = "memory_entries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    content = Column(Text, nullable=False)
    category = Column(String(64), nullable=False, default="general")
    source = Column(String(64), nullable=False, default="manual")
    is_sensitive = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)


class BusinessLead(Base):
    __tablename__ = "business_leads"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(160), nullable=False)
    company = Column(String(160), nullable=True, default="")
    source = Column(String(64), nullable=False, default="WebRyva")
    email = Column(String(160), nullable=True, default="")
    phone = Column(String(64), nullable=True, default="")
    status = Column(String(32), nullable=False, default="new")
    project_scope = Column(Text, nullable=True, default="")
    quotation_amount = Column(Float, nullable=True, default=0.0)
    currency = Column(String(16), nullable=False, default="PKR")
    follow_up_date = Column(String(32), nullable=True, default="")
    notes = Column(Text, nullable=True, default="")
    created_at = Column(DateTime, default=utc_now)


class BusinessProject(Base):
    __tablename__ = "business_projects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    domain = Column(String(64), nullable=False, default="WebRyva")
    title = Column(String(200), nullable=False)
    client_or_store = Column(String(160), nullable=True, default="")
    status = Column(String(32), nullable=False, default="active")
    deadline = Column(String(32), nullable=True, default="")
    url = Column(String(256), nullable=True, default="")
    notes = Column(Text, nullable=True, default="")
    created_at = Column(DateTime, default=utc_now)


class FinanceRecord(Base):
    __tablename__ = "finance_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    record_type = Column(String(32), nullable=False)  # income | expense | invoice | ad_spend
    category = Column(String(64), nullable=False, default="general")
    business_unit = Column(String(64), nullable=False, default="WebRyva")
    title = Column(String(200), nullable=False)
    amount = Column(Float, nullable=False, default=0.0)
    currency = Column(String(16), nullable=False, default="PKR")
    status = Column(String(32), nullable=False, default="paid")  # paid | pending | estimated
    is_estimate = Column(Boolean, nullable=False, default=False)
    due_date = Column(String(32), nullable=True, default="")
    notes = Column(Text, nullable=True, default="")
    created_at = Column(DateTime, default=utc_now)


class DropshipProduct(Base):
    __tablename__ = "dropship_products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    supplier = Column(String(64), nullable=False, default="HHC")
    title = Column(String(200), nullable=False)
    category = Column(String(64), nullable=False, default="Kitchen gadgets")
    cost_price = Column(Float, nullable=False, default=0.0)
    selling_price = Column(Float, nullable=False, default=0.0)
    shipping_cost = Column(Float, nullable=False, default=0.0)
    ad_cost_estimate = Column(Float, nullable=False, default=0.0)
    margin_percent = Column(Float, nullable=False, default=0.0)
    supplier_url = Column(String(256), nullable=True, default="")
    stock_status = Column(String(32), nullable=False, default="unknown")
    notes = Column(Text, nullable=True, default="")
    created_at = Column(DateTime, default=utc_now)


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id = Column(Integer, primary_key=True, autoincrement=True)
    action_type = Column(String(64), nullable=False)
    title = Column(String(200), nullable=False)
    summary = Column(Text, nullable=False)
    payload_json = Column(Text, nullable=False, default="{}")
    status = Column(String(32), nullable=False, default="pending")  # pending | approved | rejected | executed | failed
    requested_by = Column(String(64), nullable=False, default="ultron")
    decision_note = Column(Text, nullable=True, default="")
    execution_result = Column(Text, nullable=True, default="")
    created_at = Column(DateTime, default=utc_now)
    decided_at = Column(DateTime, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    actor = Column(String(64), nullable=False, default="boss")
    action = Column(String(128), nullable=False)
    resource = Column(String(128), nullable=False)
    status = Column(String(32), nullable=False, default="success")
    details_json = Column(Text, nullable=False, default="{}")
    ip_address = Column(String(64), nullable=True, default="local")
    created_at = Column(DateTime, default=utc_now, index=True)


class MonitorTarget(Base):
    __tablename__ = "monitor_targets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(160), nullable=False)
    url = Column(String(300), nullable=False)
    target_type = Column(String(32), nullable=False, default="website")  # website | shopify | seo | ssl
    interval_minutes = Column(Integer, nullable=False, default=15)
    enabled = Column(Boolean, nullable=False, default=True)
    last_checked_at = Column(DateTime, nullable=True)
    last_status = Column(String(32), nullable=False, default="pending")
    last_http_code = Column(Integer, nullable=True)
    last_latency_ms = Column(Float, nullable=True)
    last_error = Column(Text, nullable=True)


class MonitorAlert(Base):
    __tablename__ = "monitor_alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    target_id = Column(Integer, ForeignKey("monitor_targets.id", ondelete="SET NULL"), nullable=True)
    severity = Column(String(32), nullable=False, default="warning")
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    resolved = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=utc_now, index=True)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
