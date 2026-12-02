"""Offline fixtures: JSON files shaped like the live sources. Used by `demo` and the tests.
EVERYTHING produced from fixtures is marked SYNTHETIC in the output so it is never mistaken for
real research."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from . import Article, SourceReport
from .rss import tier_for


def load(path: str | Path) -> tuple[list[Article], SourceReport]:
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))
    real = data.get("_origin") == "web_research"   # real articles collected by hand-run web research, not invented
    arts = []
    for d in data["articles"]:
        pub = datetime.fromisoformat(d["published"]) if d.get("published") else None
        a = Article(title=d["title"], url=d["url"], published=pub, publisher=d.get("publisher", ""),
                    summary=d.get("summary", ""), text=d.get("text", ""),
                    text_level=d.get("text_level") or ("full" if d.get("text") else ("summary" if d.get("summary") else "none")),
                    source="web_research" if real else "offline_fixture",
                    tier=d.get("tier") or tier_for(d["url"], d.get("publisher", "")),
                    extra={"synthetic": not real, **d.get("extra", {})})
        arts.append(a)
    if real:
        return arts, SourceReport("web_research", ok=True, count=len(arts),
                                  note=data.get("_note", f"Real articles collected from {p.name}"))
    return arts, SourceReport("offline_fixture", ok=True, count=len(arts), note=f"SYNTHETIC data from {p.name}")
