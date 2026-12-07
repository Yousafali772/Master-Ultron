"""Pydantic schemas for ULTRON API request/response validation."""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    password: str = ""


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=12000)
    session_id: str = "default"
    speak: bool = False


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)
    style: Optional[str] = "calm, witty, confident, and helpful"
    voice_name: Optional[str] = None
    voice_id: Optional[str] = None


class TaskCreate(BaseModel):
    category: str = "Personal Productivity"
    title: str = Field(..., min_length=1, max_length=500)
    priority: str = Field(default="medium", pattern="^(high|medium|low)$")
    due_date: Optional[str] = ""


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[str] = Field(default=None, pattern="^(high|medium|low)$")
    due_date: Optional[str] = None
    completed: Optional[bool] = None


class MemoryCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)
    category: str = "general"
    source: str = "manual"
    is_sensitive: bool = False


class MemoryUpdate(BaseModel):
    content: Optional[str] = None
    category: Optional[str] = None
    is_sensitive: Optional[bool] = None


class SettingBatchUpdate(BaseModel):
    settings: dict[str, str]


class LeadCreate(BaseModel):
    name: str = Field(..., min_length=1)
    company: str = ""
    source: str = "WebRyva"
    email: str = ""
    phone: str = ""
    status: str = "new"
    project_scope: str = ""
    quotation_amount: float = 0.0
    currency: str = "PKR"
    follow_up_date: str = ""
    notes: str = ""


class ProjectCreate(BaseModel):
    domain: str = "WebRyva"
    title: str = Field(..., min_length=1)
    client_or_store: str = ""
    status: str = "active"
    deadline: str = ""
    url: str = ""
    notes: str = ""


class FinanceCreate(BaseModel):
    record_type: str = Field(..., pattern="^(income|expense|invoice|ad_spend)$")
    category: str = "general"
    business_unit: str = "WebRyva"
    title: str = Field(..., min_length=1)
    amount: float
    currency: str = "PKR"
    status: str = Field(default="paid", pattern="^(paid|pending|estimated)$")
    is_estimate: bool = False
    due_date: str = ""
    notes: str = ""


class DropshipProductCreate(BaseModel):
    supplier: str = "HHC"
    title: str = Field(..., min_length=1)
    category: str = "Kitchen gadgets"
    cost_price: float = 0.0
    selling_price: float = 0.0
    shipping_cost: float = 0.0
    ad_cost_estimate: float = 0.0
    supplier_url: str = ""
    stock_status: str = "in_stock"
    notes: str = ""


class MonitorTargetCreate(BaseModel):
    name: str = Field(..., min_length=1)
    url: str = Field(..., min_length=4)
    target_type: str = "website"
    interval_minutes: int = Field(default=15, ge=1, le=1440)


class ApprovalCreate(BaseModel):
    action_type: str
    title: str
    summary: str
    payload: dict[str, Any] = Field(default_factory=dict)


class ApprovalDecision(BaseModel):
    decision: str = Field(..., pattern="^(approve|reject)$")
    note: str = ""


class WhatsAppLinkRequest(BaseModel):
    phone: str
    message: str


class CodingAssistRequest(BaseModel):
    platform: str = "HTML/CSS/JS"
    prompt: str = Field(..., min_length=1)
    existing_code: str = ""
