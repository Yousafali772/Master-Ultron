"""Business Management endpoints: WebRyva, Finance, Dropshipping, and WhatsApp links."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.security import require_auth
from database.db import BusinessLead, BusinessProject, DropshipProduct, FinanceRecord, get_db
from integrations.dropshipping_client import (
    calculate_profit_metrics,
    import_dropship_csv,
    research_product_links,
    sync_supplier_feed,
)
from integrations.whatsapp_client import build_wa_me_link
from models.schemas import (
    DropshipProductCreate,
    FinanceCreate,
    LeadCreate,
    ProjectCreate,
    WhatsAppLinkRequest,
)

router = APIRouter(prefix="/api/business", tags=["business"], dependencies=[Depends(require_auth)])


# --- WebRyva Leads ---
@router.get("/leads")
def list_leads(db: Session = Depends(get_db)) -> dict:
    rows = db.query(BusinessLead).order_by(BusinessLead.created_at.desc()).all()
    return {
        "leads": [
            {
                "id": r.id,
                "name": r.name,
                "company": r.company,
                "source": r.source,
                "email": r.email,
                "phone": r.phone,
                "status": r.status,
                "project_scope": r.project_scope,
                "quotation_amount": r.quotation_amount,
                "currency": r.currency,
                "follow_up_date": r.follow_up_date,
                "notes": r.notes,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.post("/leads")
def create_lead(payload: LeadCreate, db: Session = Depends(get_db)) -> dict:
    row = BusinessLead(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"ok": True, "id": row.id}


@router.delete("/leads/{lead_id}")
def delete_lead(lead_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.query(BusinessLead).filter(BusinessLead.id == lead_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")
    db.delete(row)
    db.commit()
    return {"ok": True}


# --- Projects (WebRyva / Shopify / WordPress) ---
@router.get("/projects")
def list_projects(domain: str | None = None, db: Session = Depends(get_db)) -> dict:
    q = db.query(BusinessProject)
    if domain:
        q = q.filter(BusinessProject.domain == domain)
    rows = q.order_by(BusinessProject.created_at.desc()).all()
    return {
        "projects": [
            {
                "id": r.id,
                "domain": r.domain,
                "title": r.title,
                "client_or_store": r.client_or_store,
                "status": r.status,
                "deadline": r.deadline,
                "url": r.url,
                "notes": r.notes,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.post("/projects")
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> dict:
    row = BusinessProject(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"ok": True, "id": row.id}


# --- Finance & Accounts (distinguishes actual vs estimates) ---
@router.get("/finance")
def finance_summary(db: Session = Depends(get_db)) -> dict:
    rows = db.query(FinanceRecord).order_by(FinanceRecord.created_at.desc()).all()
    actual_income = sum(r.amount for r in rows if r.record_type == "income" and not r.is_estimate)
    actual_expense = sum(
        r.amount for r in rows if r.record_type in ("expense", "ad_spend") and not r.is_estimate
    )
    estimated_income = sum(r.amount for r in rows if r.record_type == "income" and r.is_estimate)
    estimated_expense = sum(
        r.amount for r in rows if r.record_type in ("expense", "ad_spend") and r.is_estimate
    )
    pending_invoices = sum(r.amount for r in rows if r.record_type == "invoice" and r.status == "pending")

    return {
        "summary": {
            "actual_income": round(actual_income, 2),
            "actual_expense": round(actual_expense, 2),
            "actual_net_profit": round(actual_income - actual_expense, 2),
            "estimated_income": round(estimated_income, 2),
            "estimated_expense": round(estimated_expense, 2),
            "pending_invoices_total": round(pending_invoices, 2),
        },
        "records": [
            {
                "id": r.id,
                "record_type": r.record_type,
                "category": r.category,
                "business_unit": r.business_unit,
                "title": r.title,
                "amount": r.amount,
                "currency": r.currency,
                "status": r.status,
                "is_estimate": r.is_estimate,
                "due_date": r.due_date,
                "notes": r.notes,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.post("/finance")
def add_finance_record(payload: FinanceCreate, db: Session = Depends(get_db)) -> dict:
    row = FinanceRecord(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"ok": True, "id": row.id}


# --- Pakistan Dropshipping (HHC & AR) ---
@router.get("/dropshipping")
def list_dropship_products(db: Session = Depends(get_db)) -> dict:
    rows = db.query(DropshipProduct).order_by(DropshipProduct.created_at.desc()).all()
    return {
        "products": [
            {
                "id": r.id,
                "supplier": r.supplier,
                "title": r.title,
                "category": r.category,
                "cost_price": r.cost_price,
                "selling_price": r.selling_price,
                "shipping_cost": r.shipping_cost,
                "ad_cost_estimate": r.ad_cost_estimate,
                "margin_percent": r.margin_percent,
                "supplier_url": r.supplier_url,
                "stock_status": r.stock_status,
                "notes": r.notes,
            }
            for r in rows
        ]
    }


@router.post("/dropshipping")
def create_dropship_product(payload: DropshipProductCreate, db: Session = Depends(get_db)) -> dict:
    metrics = calculate_profit_metrics(
        payload.cost_price,
        payload.selling_price,
        payload.shipping_cost,
        payload.ad_cost_estimate,
    )
    row = DropshipProduct(**payload.model_dump(), margin_percent=metrics["margin_percent"])
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"ok": True, "id": row.id, "metrics": metrics}


@router.post("/dropshipping/sync/{supplier}")
async def sync_dropship_supplier(supplier: str, db: Session = Depends(get_db)) -> dict:
    return await sync_supplier_feed(db, supplier=supplier)


@router.post("/dropshipping/import-csv")
async def import_csv(supplier: str = "HHC", file: UploadFile = File(...), db: Session = Depends(get_db)) -> dict:
    raw = await file.read()
    return import_dropship_csv(db, raw.decode("utf-8", errors="ignore"), supplier=supplier)


@router.get("/dropshipping/research")
def dropship_research(keyword: str = "kitchen gadget") -> dict:
    return research_product_links(keyword)


# --- WhatsApp Prefilled Link ---
@router.post("/whatsapp-link")
def whatsapp_link(payload: WhatsAppLinkRequest) -> dict:
    return {"ok": True, "url": build_wa_me_link(payload.phone, payload.message)}
