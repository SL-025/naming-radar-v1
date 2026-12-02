"""Read the human-reviewed workbook back. The sheet is the source of truth: whatever you typed
in Company, Product, Person, Role, Email or the six score cells is what the drafts use."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import load_workbook

from . import config
from .model import Opportunity
from .serialize import from_dict

PERSONAL_MAIL = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com", "aol.com", "proton.me",
                 "protonmail.com", "live.com", "msn.com", "gmx.com", "yandex.com"}
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+$")


@dataclass
class Approved:
    opp: Opportunity
    over_hold: bool = False
    notes: str = ""
    warnings: list[str] = field(default_factory=list)


def _s(v) -> str:
    return "" if v is None else str(v).strip()


def _colmap(ws) -> dict[str, int]:
    """Map header text to 0-based column index, so inserting a column in Excel does not break stage 2."""
    m = {}
    for i, c in enumerate(ws[4]):
        if c.value:
            m[re.sub(r"\s+", " ", str(c.value)).strip().lower()] = i
    return m


def _find(m: dict[str, int], start: str, default: int) -> int:
    for k, v in m.items():
        if k.startswith(start):
            return v
    return default


def read_approved(path: str | Path) -> tuple[list[Approved], dict, list[str]]:
    wb = load_workbook(path, data_only=False)
    data = {}
    for r in wb["_data"].iter_rows(min_row=2, values_only=True):
        if r[0] and r[1]:
            data[str(r[0])] = json.loads(r[1])
    meta = {}
    try:
        meta = json.loads(_s(wb["_data"].cell(row=1, column=5).value) or "{}")
    except json.JSONDecodeError:
        pass
    ws = wb["Opportunities"]
    cm = _colmap(ws)
    c_id, c_app = _find(cm, "#", 0), _find(cm, "approve", 1)
    c_co, c_prod = _find(cm, "company", 5), _find(cm, "what needs a name", 6)
    c_name, c_role, c_mail = _find(cm, "person to reach", 12), _find(cm, "role", 13), _find(cm, "business email", 14)
    c_notes = _find(cm, "your notes", 31)
    c_scores = [_find(cm, nm.lower(), 22 + k) for k, nm in enumerate(config.CRITERIA)]
    out: list[Approved] = []
    problems: list[str] = []
    for row in ws.iter_rows(min_row=5):
        oid = _s(row[c_id].value)
        if not oid or oid not in data:
            continue
        approve = _s(row[c_app].value).lower()
        if approve not in ("yes", "y"):
            continue
        o = from_dict(data[oid])
        warns: list[str] = []
        # human edits win
        o.company = _s(row[c_co].value) or o.company
        prod = _s(row[c_prod].value)
        o.product = "" if prod.startswith("(not named") else (prod or o.product)
        name, role, email = _s(row[c_name].value), _s(row[c_role].value), _s(row[c_mail].value)
        if name:
            o.contact.name = name
            if o.contact.kind == "none":
                o.contact.kind = "named_in_source"  # a person typed it in after checking
        o.contact.role = role or o.contact.role
        if email:
            dom = email.split("@")[-1].lower()
            if not EMAIL_RE.match(email):
                warns.append(f"Email '{email}' is not a valid address: left out of the draft header.")
                email = ""
            elif dom in PERSONAL_MAIL:
                warns.append(f"Email '{email}' is a personal mailbox. Rule: business contact details only: left out.")
                email = ""
        o.contact.email = email
        new_scores = {}
        for k, nm in enumerate(config.CRITERIA):
            v = row[c_scores[k]].value
            try:
                iv = int(v)
                if not 1 <= iv <= 5:
                    raise ValueError
            except (TypeError, ValueError):
                warns.append(f"Score for '{nm}' is not a whole number 1 to 5: used the original.")
                iv = o.scores[nm][0]
            new_scores[nm] = (iv, o.scores[nm][1] + ("" if iv == o.scores[nm][0] else " (edited by you)"))
        o.scores = new_scores
        o.total = sum(v[0] for v in new_scores.values())
        held = o.call.startswith("Hold") or o.call in ("Research only", "TEST DATA") or o.total < config.PURSUE_AT
        if held:
            warns.append(f"Approved over a hold or low score ({o.call}, {o.total}/30). Reason: {o.why_hold or 'score below 20'}.")
        if not o.contact.name:
            warns.append("No named person: the draft greeting says [NAME TO CONFIRM].")
        out.append(Approved(opp=o, over_hold=held, notes=_s(row[c_notes].value), warnings=warns))
    if not out:
        problems.append("No rows have Approve = Yes. Nothing to draft.")
    return out, meta, problems
