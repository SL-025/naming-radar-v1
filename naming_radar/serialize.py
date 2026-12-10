from __future__ import annotations

from datetime import date, datetime

from .model import Contact, Opportunity
from .signals import Signal


def _d(x):
    return x.isoformat() if isinstance(x, (date, datetime)) else x


def to_dict(o: Opportunity) -> dict:
    return {
        "id": o.id, "key": o.key, "company": o.company, "company_conf": o.company_conf, "domain": o.domain,
        "product": o.product, "primary_moment": o.primary_moment, "call": o.call, "why_hold": o.why_hold,
        "total": o.total, "entry_offer": o.entry_offer, "analyst_note": o.analyst_note, "timing_risk": o.timing_risk,
        "same_day_check": o.same_day_check, "lift_condition": o.lift_condition, "not_verified": o.not_verified, "synthetic": o.synthetic, "flags": sorted(o.flags),
        "earliest_outreach": _d(o.earliest_outreach), "example": o.example, "backup_roles": o.backup_roles,
        "scores": {k: list(v) for k, v in o.scores.items()},
        "checks": {k: list(v) for k, v in o.checks.items() if not k.startswith("_")},
        "contact": o.contact.__dict__,
        "signals": [{"moment": s.moment, "kind": s.kind, "quote": s.quote, "url": s.url, "publisher": s.publisher,
                     "tier": s.tier, "published": _d(s.published), "text_level": s.text_level,
                     "company": s.company, "product": s.product, "flags": sorted(s.flags), "where": s.where,
                     "extra": s.extra} for s in o.signals],
    }


def from_dict(d: dict) -> Opportunity:
    o = Opportunity(key=d["key"], company=d["company"], company_conf=d["company_conf"], domain=d["domain"])
    o.id, o.product, o.primary_moment = d["id"], d["product"], d["primary_moment"]
    o.call, o.why_hold, o.total, o.entry_offer = d["call"], d["why_hold"], d["total"], d["entry_offer"]
    o.analyst_note = d.get("analyst_note", "")
    o.timing_risk, o.same_day_check = d.get("timing_risk", ""), d.get("same_day_check", "")
    o.lift_condition, o.not_verified = d.get("lift_condition", ""), d.get("not_verified", "")
    o.synthetic, o.flags = d["synthetic"], set(d["flags"])
    o.earliest_outreach = date.fromisoformat(d["earliest_outreach"]) if d.get("earliest_outreach") else None
    o.example, o.backup_roles = d["example"], d["backup_roles"]
    o.scores = {k: tuple(v) for k, v in d["scores"].items()}
    o.checks = {k: tuple(v) for k, v in d["checks"].items()}
    o.contact = Contact(**d["contact"])
    for s in d["signals"]:
        pub = datetime.fromisoformat(s["published"]) if s["published"] else None
        o.signals.append(Signal(moment=s["moment"], kind=s["kind"], quote=s["quote"], url=s["url"],
                                publisher=s["publisher"], tier=s["tier"], published=pub,
                                text_level=s["text_level"], company=s["company"], company_conf="", product=s["product"],
                                flags=set(s["flags"]), where=s["where"], extra=s.get("extra", {})))
    return o
