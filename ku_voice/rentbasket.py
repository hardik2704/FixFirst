"""Look up the rented product id for the item discussed on the call."""

from __future__ import annotations

import re

import httpx

RULES = [
    ("washer", r"washing|washer|semi[\s-]*auto"),
    ("ac", r"\bac\b|air\s*condition"),
    ("fridge", r"fridge|refrigerator"),
    ("microwave", r"microwave"),
    ("water_purifier", r"purifier|\bro\b"),
    ("furniture", r"sofa|bed|table|chair|furniture"),
]


def mobile10(phone: str) -> str | None:
    digits = re.sub(r"\D", "", phone or "")
    return digits[-10:] if len(digits) >= 10 else None


def appliance_for(product_name: str) -> str:
    name = product_name.lower()
    for appliance, pattern in RULES:
        if re.search(pattern, name):
            return appliance
    return "furniture"


def product_id_for(api_url: str, phone: str, appliance: str) -> str:
    mobile = mobile10(phone)
    if not api_url or not mobile or not appliance:
        return ""
    try:
        with httpx.Client(timeout=4.0) as client:
            response = client.get(api_url, params={"mobile_no": mobile}, headers={"Accept": "application/json"})
        body = response.json() if response.status_code == 200 else {}
    except (httpx.HTTPError, ValueError):
        return ""
    data = body.get("data") if isinstance(body, dict) and body.get("status") else None
    if not isinstance(data, dict):
        return ""
    ids = data.get("product_ids") or []
    names = data.get("product_names") or []
    matches = [
        str(pid)
        for pid, name in zip(ids, names)
        if appliance_for(str(name)) == appliance
    ]
    return matches[0] if len(matches) == 1 else ""
