"""Run the planned searches in parallel across the free news sources and keep a log of every one.

Per-site politeness still applies: http.py gives each host its own time slots, so six workers can search
Google News, Bing News and GDELT at the same time without any one site being hit faster than allowed.

A time budget keeps a run inside a hosting limit (Vercel stops a request after 300 seconds). Searches are queued in
priority order, so when the budget runs out the rest are skipped, not half-done, and the Run log says how many ran."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from . import regions as rg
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
    region: str = "us"
    lang: str = "en"
    channel: str = "news"


def run(plan: list[Query], *, days: int, use_google: bool = True, use_bing: bool = True, use_gdelt: bool = True,
        gdelt_max: int = 4, workers: int = 6, budget_seconds: float | None = None, progress=None
        ) -> tuple[list[Article], list[SearchRow], list[SourceReport]]:
    tasks: list[tuple[str, Query]] = []
    for q in plan:
        if use_google:
            tasks.append(("google_news", q))
        if use_bing:
            tasks.append(("bing_news", q))
    if use_gdelt:
        # GDELT allows one request per five seconds and rejects an OR outside parentheses, so it gets a few short event queries only
        short = [q for q in plan if q.lang == "en" and q.region == "us" and q.channel == "news" and len(q.text) < 90
                 and q.angle != "profile" and (" OR " not in q.text or "(" in q.text)][:gdelt_max]
        tasks += [("gdelt", q) for q in short]
    started = time.monotonic()
    skipped = {"n": 0}

    def one(task: tuple[str, Query]):
        src, q = task
        if budget_seconds is not None and time.monotonic() - started > budget_seconds:
            skipped["n"] += 1
            return task, [], SourceReport(src, True, 0, "not run: time budget used up")
        try:
            if src == "google_news":
                if q.lang != "en":
                    lg = rg.LANGUAGES[q.lang]
                    hl, gl, ceid = lg.google
                else:
                    hl, gl, ceid = rg.google_edition(q.region)
                arts, rep = rss.google_news([q.text], days=days, lang=hl, country=gl, ceid=ceid)
            elif src == "bing_news":
                market = rg.LANGUAGES[q.lang].bing if q.lang != "en" else rg.bing_market(q.region)
                arts, rep = rss.bing_news([q.text], days=days, market=market)
            else:
                arts, rep = rss.gdelt([q.text], days=days)
        except Exception as e:  # noqa: BLE001 - one failed search must never stop the run
            return task, [], SourceReport(src, False, 0, f"{type(e).__name__}: {str(e)[:60]}")
        for a in arts:      # remember where and in which language each item was searched for
            a.extra.update({"region": q.region, "lang": q.lang, "channel": q.channel, "angle": q.angle})
        return task, arts, rep

    arts_all: list[Article] = []
    rows: list[SearchRow] = []
    totals: dict[str, SourceReport] = {}
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for n, ((src, q), arts, rep) in enumerate(ex.map(one, tasks), 1):
            if progress:
                try:
                    progress("Searching the news", n, len(tasks))
                except Exception:  # noqa: BLE001 - reporting progress must never stop a search
                    pass
            arts_all += arts
            rows.append(SearchRow(src, q.angle, q.text, len(arts), rep.ok, rep.note, q.region, q.lang, q.channel))
            t = totals.setdefault(src, SourceReport(src, True, 0, ""))
            t.count += len(arts)
            t.ok = t.ok and rep.ok if not arts else t.ok
            if rep.note and rep.note not in t.note and not rep.note.startswith("not run"):
                t.note = (t.note + "; " + rep.note).strip("; ")[:200]
    for t in totals.values():
        t.ok = t.count > 0 or not t.note
    if skipped["n"]:
        totals["time_budget"] = SourceReport("time_budget", True, 0,
                                             f"{skipped['n']} of {len(tasks)} searches were not run because the {int(budget_seconds)}-second budget ran out "
                                             "(the most valuable searches are queued first)")
    return arts_all, rows, list(totals.values())
