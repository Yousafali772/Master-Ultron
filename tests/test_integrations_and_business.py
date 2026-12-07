"""Tests for dropshipping margin calculator, CSV import, WhatsApp links, and approvals."""

from __future__ import annotations

import asyncio
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.db import Base, DropshipProduct
from integrations.dropshipping_client import calculate_profit_metrics, import_dropship_csv
from integrations.whatsapp_client import build_wa_me_link
from services.approval_service import create_approval_request, decide_approval, list_approvals


def test_dropshipping_math_and_csv():
    metrics = calculate_profit_metrics(cost_price=600, selling_price=1500, shipping_cost=200, ad_cost_estimate=300)
    assert metrics["total_cost"] == 1100.0
    assert metrics["net_profit"] == 400.0
    assert metrics["margin_percent"] == 26.67

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    csv_data = "title,category,cost_price,selling_price,shipping_cost\nMini Chopper,Kitchen gadgets,750,1850,200\n"
    res = import_dropship_csv(db, csv_data, supplier="HHC")
    assert res["imported_count"] == 1
    row = db.query(DropshipProduct).first()
    assert row.title == "Mini Chopper"
    assert row.supplier == "HHC"
    db.close()


def test_whatsapp_link_and_approval_queue():
    url = build_wa_me_link("+92 300-1234567", "Assalam-o-Alaikum Boss")
    assert url.startswith("https://wa.me/923001234567?text=")

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    req = create_approval_request(
        db,
        action_type="publish_social_post",
        title="Publish WebRyva post",
        summary="Post launch update to Facebook Page",
        payload={"message": "Hello World"},
    )
    assert req["status"] == "pending"
    assert len(list_approvals(db, status_filter="pending")) == 1

    rejected = asyncio.run(decide_approval(db, req["id"], "reject", note="Wait for tomorrow"))
    assert rejected["status"] == "rejected"
    db.close()
