"""Run the planned searches in parallel across the free news sources and keep a log of every one.

Per-site politeness still applies: http.py gives each host its own time slots, so six workers can search
Google News, Bing News and GDELT at the same time without any one site being hit faster than allowed."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from .queries import Query
from .sources import Article, SourceReport, rss


@dataclass
class SearchRow:
    source: str
    angle: str
    query: str
    found: int
    ok: bool
    note: str = ""


def run(plan: list[Query], *, days: int, use_google: bool = True, use_bing: bool = True, use_gdelt: bool = True,
        gdelt_max: int = 4, workers: int = 6) -> tuple[list[Article], list[SearchRow], list[SourceReport]]:
    tasks: list[tuple[str, Query]] = []
    for q in plan:
        if use_google:
            tasks.append(("google_news", q))
        if use_bing:
            tasks.append(("bing_news", q))
    if use_gdelt:
        # GDELT allows one request per five seconds and rejects an OR outside parentheses, so it gets a few short event queries only
        short = [q for q in plan if len(q.text) < 90 and q.angle != "profile" and (" OR " not in q.text or "(" in q.text)][:gdelt_max]
        tasks += [("gdelt", q) for q in short]

    def one(task: tuple[str, Query]):
        src, q = task
        try:
            if src == "google_news":
                arts, rep = rss.google_news([q.text], days=days)
            elif src == "bing_news":
                arts, rep = rss.bing_news([q.text], days=days)
            else:
                arts, rep = rss.gdelt([q.text], days=days)
        except Exception as e:  # noqa: BLE001 - one failed search must never stop the run
            return task, [], SourceReport(src, False, 0, f"{type(e).__name__}: {str(e)[:60]}")
        return task, arts, rep

    arts_all: list[Article] = []
    rows: list[SearchRow] = []
    totals: dict[str, SourceReport] = {}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for (src, q), arts, rep in ex.map(one, tasks):
            arts_all += arts
            rows.append(SearchRow(src, q.angle, q.text, len(arts), rep.ok, rep.note))
            t = totals.setdefault(src, SourceReport(src, True, 0, ""))
            t.count += len(arts)
            t.ok = t.ok and rep.ok if not arts else t.ok
            if rep.note and rep.note not in t.note:
                t.note = (t.note + "; " + rep.note).strip("; ")[:200]
    for t in totals.values():
        t.ok = t.count > 0 or not t.note
    return arts_all, rows, list(totals.values())
