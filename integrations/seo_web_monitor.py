"""Website Health, SSL, Technical SEO, and Broken Link Analyzer."""

from __future__ import annotations

import socket
import ssl
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup


def _check_ssl_expiry(hostname: str, port: int = 443) -> dict[str, Any]:
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((hostname, port), timeout=6) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
        not_after = cert.get("notAfter")
        if not not_after:
            return {"valid": True, "days_remaining": None}
        expiry = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
        days = (expiry - datetime.now(timezone.utc)).days
        return {"valid": days > 0, "expires_at": expiry.isoformat(), "days_remaining": days}
    except Exception as exc:
        return {"valid": False, "error": str(exc)}


async def inspect_website(url: str, check_links: bool = False) -> dict[str, Any]:
    normalized = url.strip()
    if not normalized.startswith(("http://", "https://")):
        normalized = f"https://{normalized}"
    parsed = urlparse(normalized)
    start = time.perf_counter()

    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            resp = await client.get(normalized, headers={"User-Agent": "ULTRON-Monitor/1.0"})
            latency_ms = round((time.perf_counter() - start) * 1000, 1)

            soup = BeautifulSoup(resp.text, "html.parser")
            title = (soup.title.string or "").strip() if soup.title else ""
            meta_desc_tag = soup.find("meta", attrs={"name": "description"})
            meta_desc = (meta_desc_tag.get("content") or "").strip() if meta_desc_tag else ""
            viewport = bool(soup.find("meta", attrs={"name": "viewport"}))
            h1_count = len(soup.find_all("h1"))
            canonical_tag = soup.find("link", attrs={"rel": "canonical"})
            canonical = canonical_tag.get("href") if canonical_tag else None
            imgs_without_alt = sum(1 for img in soup.find_all("img") if not (img.get("alt") or "").strip())

            broken_links: list[dict[str, Any]] = []
            checked_links = 0
            if check_links:
                seen: set[str] = set()
                for a in soup.find_all("a", href=True):
                    href = a["href"].strip()
                    if href.startswith(("#", "mailto:", "tel:", "javascript:")):
                        continue
                    abs_url = urljoin(normalized, href)
                    if abs_url in seen:
                        continue
                    seen.add(abs_url)
                    if len(seen) > 15:
                        break
                    checked_links += 1
                    try:
                        lr = await client.head(abs_url, timeout=6)
                        if lr.status_code >= 400:
                            broken_links.append({"url": abs_url, "status_code": lr.status_code})
                    except Exception as link_exc:
                        broken_links.append({"url": abs_url, "error": str(link_exc)})

        ssl_info = _check_ssl_expiry(parsed.hostname or "") if parsed.scheme == "https" else {"valid": False, "note": "HTTP only"}

        issues: list[str] = []
        if resp.status_code >= 400:
            issues.append(f"HTTP status {resp.status_code}")
        if not title:
            issues.append("Missing <title> tag")
        if not meta_desc:
            issues.append("Missing meta description")
        if not viewport:
            issues.append("Missing mobile viewport meta tag")
        if h1_count == 0:
            issues.append("No <h1> heading found")
        if imgs_without_alt > 0:
            issues.append(f"{imgs_without_alt} image(s) missing alt attribute")
        if broken_links:
            issues.append(f"{len(broken_links)} broken link(s) detected")

        return {
            "ok": resp.status_code < 400,
            "url": str(resp.url),
            "status_code": resp.status_code,
            "latency_ms": latency_ms,
            "ssl": ssl_info,
            "seo": {
                "title": title,
                "title_length": len(title),
                "meta_description": meta_desc,
                "meta_description_length": len(meta_desc),
                "h1_count": h1_count,
                "has_viewport": viewport,
                "canonical": canonical,
                "images_without_alt": imgs_without_alt,
                "checked_links": checked_links,
                "broken_links": broken_links,
            },
            "issues": issues,
        }
    except Exception as exc:
        return {
            "ok": False,
            "url": normalized,
            "status_code": None,
            "latency_ms": round((time.perf_counter() - start) * 1000, 1),
            "error": str(exc),
            "issues": [f"Site unreachable: {exc}"],
        }
