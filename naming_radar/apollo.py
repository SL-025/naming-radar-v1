"""OPTIONAL Apollo add-in for finding business contacts. Off unless APOLLO_API_KEY is set.

UNTESTED in this build (no key, no network). From Apollo's public docs:
  * People API Search: POST https://api.apollo.io/api/v1/mixed_people/api_search  (uses no credits,
    needs a master API key, returns NO emails or phone numbers)
  * People Enrichment: POST https://api.apollo.io/api/v1/people/match (uses credits)
  * auth header: x-api-key
Check docs.apollo.io for the current parameter names before relying on this.
Rules still apply: business emails only, and a human approves each contact before any email goes out."""
from __future__ import annotations

import os

import requests

from .model import Contact

BASE = "https://api.apollo.io/api/v1"


def enabled() -> bool:
    return bool(os.environ.get("APOLLO_API_KEY"))


def find_contacts(company: str, titles: list[str], *, enrich: bool = False, limit: int = 3) -> list[Contact]:
    if not enabled():
        return []
    h = {"x-api-key": os.environ["APOLLO_API_KEY"], "Content-Type": "application/json", "Cache-Control": "no-cache"}
    body = {"person_titles": titles, "q_organization_name": company, "per_page": limit}
    r = requests.post(f"{BASE}/mixed_people/api_search", json=body, headers=h, timeout=30)
    r.raise_for_status()
    out = []
    for p in (r.json().get("people") or [])[:limit]:
        c = Contact(name=(p.get("first_name", "") + " " + p.get("last_name", p.get("last_name_obfuscated", ""))).strip(),
                    role=p.get("title", ""), kind="apollo", note="From Apollo. Verify the person and email before sending.")
        if enrich and p.get("id"):
            er = requests.post(f"{BASE}/people/match", json={"id": p["id"]}, headers=h, timeout=30)
            if er.ok:
                c.email = (er.json().get("person") or {}).get("email") or ""
                c.email_source = "Apollo (credits used)"
        out.append(c)
    return out
