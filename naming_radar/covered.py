"""Skip companies already sent to the team (scraping guide, section 3 and 14).

Two sources are read: data/already_covered.txt (hand-kept, seeded from the guide) and the master log the tool
itself appends to after each run (output/master_log.csv: company, industry, date, call, file). A company
counts as covered when any of its name parts matches a covered name on whole words."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .entities import company_key


@dataclass
class Covered:
    names: list[str]       # normalised spellings
    label: str             # shown in the Screened out sheet
    when: str = ""


def _norm(s: str) -> str:
    return " " + company_key(s) + " "


def load(txt_path: str | Path | None, log_path: str | Path | None) -> list[Covered]:
    out: list[Covered] = []
    if txt_path and Path(txt_path).exists():
        for line in Path(txt_path).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split("|")]
            names = [n.strip() for n in parts[0].split(";") if n.strip()]
            when = parts[2] if len(parts) > 2 else ""
            note = parts[3] if len(parts) > 3 else ""
            out.append(Covered([_norm(n) for n in names], f"{names[0]} ({parts[1] if len(parts) > 1 else 'earlier file'}"
                                                           f"{', ' + note if note else ''})", when))
    if log_path and Path(log_path).exists():
        with open(log_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                co = (row.get("company") or "").strip()
                if co:
                    parts = [p for p in re.split(r"\s*(?:\+|/)\s*", co) if p]
                    out.append(Covered([_norm(p) for p in parts], f"{co} ({row.get('industry', '')}, {row.get('call', '')}, {row.get('file', '')})",
                                       row.get("date", "")))
    return out


def match(company: str, covered: list[Covered]) -> Covered | None:
    parts = [p for p in re.split(r"\s*(?:\+|/)\s*", company) if p]
    for part in parts:
        n = _norm(part)
        if len(n.strip()) < 3:
            continue
        for c in covered:
            for cn in c.names:
                if len(cn.strip()) >= 3 and (cn in n or n in cn):
                    return c
    return None


def append_log(path: str | Path, rows: list[dict]) -> None:
    """Add this run's reported companies to the master log (creates the file with a header)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    new = not p.exists()
    with open(p, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["company", "industry", "date", "call", "file"])
        if new:
            w.writeheader()
        for r in rows:
            w.writerow(r)


def today_iso() -> str:
    return date.today().isoformat()
