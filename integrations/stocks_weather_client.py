"""Configurable Stock Market & Weather integrations (never fabricated)."""

from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy.orm import Session

from integrations.base import awaiting_config
from services.settings_service import get_setting, set_integration_test_result


async def fetch_stock_quote(db: Session, symbol: str = "AAPL") -> dict[str, Any]:
    api_key = get_setting(db, "STOCKS_API_KEY")
    base_url = get_setting(db, "STOCKS_API_BASE_URL", "https://www.alphavantage.co/query")
    if not api_key:
        return awaiting_config("Stock Market API", ["STOCKS_API_KEY"])

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                base_url,
                params={"function": "GLOBAL_QUOTE", "symbol": symbol.upper(), "apikey": api_key},
            )
        data = resp.json()
        quote = data.get("Global Quote", {})
        if not quote:
            set_integration_test_result(db, "stocks", False, data.get("Note") or data.get("Information") or "No quote returned")
            return {"ok": False, "symbol": symbol, "error": data.get("Note") or data.get("Information") or "No quote data available"}
        set_integration_test_result(db, "stocks", True)
        return {
            "ok": True,
            "symbol": quote.get("01. symbol", symbol),
            "price": quote.get("05. price"),
            "change": quote.get("09. change"),
            "change_percent": quote.get("10. change percent"),
            "latest_trading_day": quote.get("07. latest trading day"),
        }
    except Exception as exc:
        set_integration_test_result(db, "stocks", False, str(exc))
        return {"ok": False, "error": str(exc)}


async def fetch_weather(db: Session, city: str | None = None) -> dict[str, Any]:
    api_key = get_setting(db, "WEATHER_API_KEY")
    target_city = city or get_setting(db, "WEATHER_DEFAULT_CITY", "Lahore")
    if not api_key:
        return awaiting_config("Weather API", ["WEATHER_API_KEY"])

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params={"q": target_city, "appid": api_key, "units": "metric"},
            )
        data = resp.json()
        if resp.status_code != 200:
            set_integration_test_result(db, "weather", False, data.get("message", resp.text))
            return {"ok": False, "error": data.get("message", resp.text)}
        set_integration_test_result(db, "weather", True)
        return {
            "ok": True,
            "city": data.get("name", target_city),
            "temp_c": data.get("main", {}).get("temp"),
            "feels_like_c": data.get("main", {}).get("feels_like"),
            "humidity": data.get("main", {}).get("humidity"),
            "condition": (data.get("weather") or [{}])[0].get("description", ""),
        }
    except Exception as exc:
        set_integration_test_result(db, "weather", False, str(exc))
        return {"ok": False, "error": str(exc)}
