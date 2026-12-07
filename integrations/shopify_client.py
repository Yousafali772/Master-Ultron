"""Dual-store Shopify Admin API integration: The Panel Craft & Marblous."""

from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy.orm import Session

from integrations.base import awaiting_config
from services.settings_service import get_setting, set_integration_test_result

SHOPIFY_API_VERSION = "2025-01"


def _store_credentials(db: Session, store_key: str) -> tuple[str, str, str]:
    if store_key == "marblous":
        return (
            "Marblous",
            get_setting(db, "SHOPIFY_MARBLOUS_DOMAIN"),
            get_setting(db, "SHOPIFY_MARBLOUS_ACCESS_TOKEN"),
        )
    return (
        "The Panel Craft",
        get_setting(db, "SHOPIFY_PANEL_CRAFT_DOMAIN"),
        get_setting(db, "SHOPIFY_PANEL_CRAFT_ACCESS_TOKEN"),
    )


def _clean_domain(domain: str) -> str:
    d = domain.strip().replace("https://", "").replace("http://", "").rstrip("/")
    return d


async def fetch_shopify_store_summary(db: Session, store_key: str = "panel_craft") -> dict[str, Any]:
    label, raw_domain, token = _store_credentials(db, store_key)
    integ_name = "shopify_marblous" if store_key == "marblous" else "shopify_panel_craft"
    if not raw_domain or not token:
        missing = (
            ["SHOPIFY_MARBLOUS_DOMAIN", "SHOPIFY_MARBLOUS_ACCESS_TOKEN"]
            if store_key == "marblous"
            else ["SHOPIFY_PANEL_CRAFT_DOMAIN", "SHOPIFY_PANEL_CRAFT_ACCESS_TOKEN"]
        )
        return awaiting_config(f"Shopify – {label}", missing)

    domain = _clean_domain(raw_domain)
    base = f"https://{domain}/admin/api/{SHOPIFY_API_VERSION}"
    headers = {"X-Shopify-Access-Token": token, "Content-Type": "application/json"}

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            shop_r = await client.get(f"{base}/shop.json", headers=headers)
            if shop_r.status_code != 200:
                set_integration_test_result(db, integ_name, False, f"HTTP {shop_r.status_code}: {shop_r.text[:200]}")
                return {"ok": False, "store": label, "status": "error", "error": shop_r.text[:300]}

            prod_r = await client.get(f"{base}/products/count.json", headers=headers)
            ord_r = await client.get(f"{base}/orders.json?status=any&limit=20", headers=headers)
            col_r = await client.get(f"{base}/custom_collections.json?limit=20", headers=headers)

        shop_data = shop_r.json().get("shop", {})
        orders = ord_r.json().get("orders", []) if ord_r.status_code == 200 else []
        products_count = prod_r.json().get("count", 0) if prod_r.status_code == 200 else 0
        collections_count = len(col_r.json().get("custom_collections", [])) if col_r.status_code == 200 else 0
        total_revenue = sum(float(o.get("total_price", 0) or 0) for o in orders)
        open_orders = sum(1 for o in orders if o.get("fulfillment_status") in (None, "partial"))

        set_integration_test_result(db, integ_name, True)
        return {
            "ok": True,
            "store_key": store_key,
            "store_name": shop_data.get("name", label),
            "domain": domain,
            "currency": shop_data.get("currency", "PKR"),
            "products_count": products_count,
            "collections_count": collections_count,
            "recent_orders_count": len(orders),
            "unfulfilled_orders": open_orders,
            "recent_orders_revenue": round(total_revenue, 2),
            "recent_orders": [
                {
                    "id": o.get("id"),
                    "name": o.get("name"),
                    "total_price": o.get("total_price"),
                    "financial_status": o.get("financial_status"),
                    "fulfillment_status": o.get("fulfillment_status") or "unfulfilled",
                    "created_at": o.get("created_at"),
                }
                for o in orders[:10]
            ],
        }
    except Exception as exc:
        set_integration_test_result(db, integ_name, False, str(exc))
        return {"ok": False, "store": label, "status": "error", "error": str(exc)}


async def fetch_shopify_products(db: Session, store_key: str = "panel_craft", limit: int = 25) -> dict[str, Any]:
    label, raw_domain, token = _store_credentials(db, store_key)
    if not raw_domain or not token:
        return awaiting_config(f"Shopify – {label}", ["DOMAIN", "ACCESS_TOKEN"])
    domain = _clean_domain(raw_domain)
    url = f"https://{domain}/admin/api/{SHOPIFY_API_VERSION}/products.json?limit={limit}"
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.get(url, headers={"X-Shopify-Access-Token": token})
    if resp.status_code != 200:
        return {"ok": False, "error": resp.text[:300]}
    products = resp.json().get("products", [])
    return {
        "ok": True,
        "store": label,
        "products": [
            {
                "id": p.get("id"),
                "title": p.get("title"),
                "status": p.get("status"),
                "handle": p.get("handle"),
                "variants_count": len(p.get("variants", [])),
                "total_inventory": sum(int(v.get("inventory_quantity", 0) or 0) for v in p.get("variants", [])),
                "price": p.get("variants", [{}])[0].get("price", "0.00"),
                "has_seo_description": bool(p.get("body_html")),
            }
            for p in products
        ],
    }
