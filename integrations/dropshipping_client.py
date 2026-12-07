"""Pakistan Dropshipping integration: HHC & AR supplier feeds, CSV import, and margin math."""

from __future__ import annotations

import csv
import io
from typing import Any

import httpx
from sqlalchemy.orm import Session

from database.db import DropshipProduct
from integrations.base import awaiting_config
from integrations.meta_client import build_fb_ads_library_url
from services.settings_service import get_setting, set_integration_test_result


def calculate_profit_metrics(
    cost_price: float,
    selling_price: float,
    shipping_cost: float = 0.0,
    ad_cost_estimate: float = 0.0,
) -> dict[str, float]:
    total_cost = float(cost_price) + float(shipping_cost) + float(ad_cost_estimate)
    net_profit = float(selling_price) - total_cost
    margin_percent = (net_profit / selling_price * 100.0) if selling_price > 0 else 0.0
    roi_percent = (net_profit / total_cost * 100.0) if total_cost > 0 else 0.0
    return {
        "total_cost": round(total_cost, 2),
        "net_profit": round(net_profit, 2),
        "margin_percent": round(margin_percent, 2),
        "roi_percent": round(roi_percent, 2),
    }


async def sync_supplier_feed(db: Session, supplier: str = "HHC") -> dict[str, Any]:
    sup = supplier.upper()
    api_url = get_setting(db, "AR_API_URL" if sup == "AR" else "HHC_API_URL")
    api_key = get_setting(db, "AR_API_KEY" if sup == "AR" else "HHC_API_KEY")
    if not api_url:
        return awaiting_config(
            f"{sup} Dropshipping",
            [f"{sup}_API_URL", f"{sup}_API_KEY"],
            note=f"{sup} API URL not set. You can import an authorized CSV product feed or add products manually.",
        )

    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(api_url, headers=headers)
        if resp.status_code != 200:
            set_integration_test_result(db, "dropshipping", False, f"{sup} HTTP {resp.status_code}")
            return {"ok": False, "error": resp.text[:300]}
        payload = resp.json()
        items = payload if isinstance(payload, list) else payload.get("products", payload.get("data", []))
        imported = 0
        for item in items[:50]:
            title = str(item.get("title") or item.get("name") or "").strip()
            if not title:
                continue
            cost = float(item.get("cost_price") or item.get("price") or 0)
            sell = float(item.get("selling_price") or round(cost * 1.8, 2))
            metrics = calculate_profit_metrics(cost, sell)
            db.add(
                DropshipProduct(
                    supplier=sup,
                    title=title,
                    category=str(item.get("category", "General")),
                    cost_price=cost,
                    selling_price=sell,
                    margin_percent=metrics["margin_percent"],
                    supplier_url=str(item.get("url", "")),
                    stock_status=str(item.get("stock_status", "in_stock")),
                )
            )
            imported += 1
        db.commit()
        set_integration_test_result(db, "dropshipping", True)
        return {"ok": True, "supplier": sup, "imported_count": imported}
    except Exception as exc:
        set_integration_test_result(db, "dropshipping", False, str(exc))
        return {"ok": False, "error": str(exc)}


def import_dropship_csv(db: Session, csv_text: str, supplier: str = "HHC") -> dict[str, Any]:
    reader = csv.DictReader(io.StringIO(csv_text))
    added = 0
    for row in reader:
        title = (row.get("title") or row.get("name") or row.get("Product") or "").strip()
        if not title:
            continue
        cost = float(row.get("cost_price") or row.get("cost") or 0)
        sell = float(row.get("selling_price") or row.get("price") or 0)
        shipping = float(row.get("shipping_cost") or 0)
        ad_cost = float(row.get("ad_cost_estimate") or 0)
        metrics = calculate_profit_metrics(cost, sell, shipping, ad_cost)
        db.add(
            DropshipProduct(
                supplier=row.get("supplier") or supplier,
                title=title,
                category=(row.get("category") or "Kitchen gadgets").strip(),
                cost_price=cost,
                selling_price=sell,
                shipping_cost=shipping,
                ad_cost_estimate=ad_cost,
                margin_percent=metrics["margin_percent"],
                supplier_url=(row.get("url") or "").strip(),
                stock_status=(row.get("stock_status") or "in_stock").strip(),
                notes=(row.get("notes") or "").strip(),
            )
        )
        added += 1
    db.commit()
    return {"ok": True, "imported_count": added}


def research_product_links(keyword: str) -> dict[str, str]:
    return {
        "facebook_ads_library_pk": build_fb_ads_library_url(keyword, "PK"),
        "facebook_ads_library_global": build_fb_ads_library_url(keyword, "ALL"),
    }
