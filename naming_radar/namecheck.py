"""Step 4 of the scraping guide: check that the name is NOT already chosen.

For each surviving candidate we search the news for "<company> new name" and "<company> rebrand" and read the
newest headlines and summaries. A headline that names the new name ("renamed X", "rebrands as X", "now known as X",
"unveils new name X") means the company is screened out. Wording that says the name is still open ("will be
announced", "not yet") never counts as a chosen name. Result is one of:
  chosen   a name is announced or launched: screen the company out
  clear    searched, nothing found that names a new name (this is a check, not a proof; the send-day check repeats it)
  unknown  the searches failed, so nothing is claimed"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime

from .entities import clean_org
from .sources import Article, rss

NAME_TOKEN = r"[\"“']?[A-Z][\w&\-]+(?:\s[A-Z][\w&\-]+){0,2}"
CHOSEN = [re.compile(p) for p in (
    rf"\b(?:renamed|rebranded|rebrands|renames)\b[^.]{{0,50}}\b(?:as|to|into)\s+{NAME_TOKEN}",
    rf"\bnow (?:known|called|operating|trading) as\s+{NAME_TOKEN}",
    rf"\b(?:unveils?|reveals?|announces?|introduces?|launches?|debuts?)\b[^.]{{0,40}}\bnew (?:corporate |company |brand )?(?:name|identity|brand)\b[:,]?\s*{NAME_TOKEN}",
    rf"\bwill (?:be called|be named|operate (?:as|under the name)|change its name to)\s+{NAME_TOKEN}",
    rf"\bofficially (?:renamed|rebranded|launched as|named)\b",
    rf"\bhas been (?:renamed|rebranded)\b",
    rf"\bnew name[:,]?\s+{NAME_TOKEN}",
)]
STILL_OPEN = re.compile(r"\b(?:will be (?:announced|revealed|determined)|to be (?:announced|revealed|determined)|"
                        r"not (?:yet )?(?:been )?(?:announced|decided|disclosed|revealed)|has not (?:yet )?(?:been )?(?:chosen|named)|"
                        r"yet to be (?:named|announced)|later this year|early 20\d\d)\b", re.I)


@dataclass
class NameCheck:
    status: str = "unknown"            # chosen | clear | unknown
    evidence: str = ""                 # the headline that shows a name
    url: str = ""
    published: datetime | None = None
    searched: list[str] = field(default_factory=list)
    seen: int = 0                      # results read
    newest: datetime | None = None     # newest result read (any)

    def detail(self) -> str:
        if self.status == "chosen":
            d = self.published.date().isoformat() if self.published else "no date"
            return f"A name looks announced: “{self.evidence}” ({d}) {self.url}"
        if self.status == "clear":
            nd = self.newest.date().isoformat() if self.newest else "no dated result"
            return f"No announced name in {self.seen} result(s), newest {nd}. Searched: " + " | ".join(self.searched)
        return "Name check could not run (searches failed). Check the company news page by hand. " + " | ".join(self.searched)


def _tokens(company: str) -> list[str]:
    first = re.split(r"\s*(?:\+|/)\s*", company)[0]
    first = re.sub(r"\([^)]*\)", "", first)
    return [t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", clean_org(first))][:2]


def read(company: str, arts: list[Article]) -> NameCheck:
    """Decide from already-fetched search results. Pure function, so it is easy to test."""
    toks = _tokens(company)
    nc = NameCheck()
    for a in sorted(arts, key=lambda x: x.published or datetime.min, reverse=True):
        text = f"{a.title}. {a.summary}"
        if toks and not any(t in text.lower() for t in toks):
            continue
        nc.seen += 1
        if a.published and (nc.newest is None or a.published > nc.newest):
            nc.newest = a.published
        for sent in re.split(r"(?<=[.!?])\s+", text):
            if STILL_OPEN.search(sent):
                continue
            if any(rx.search(sent) for rx in CHOSEN):
                nc.status, nc.evidence, nc.url, nc.published = "chosen", sent.strip()[:240], a.url, a.published
                return nc
    nc.status = "clear"
    return nc


def check(company: str, *, days: int = 90, searcher=None) -> NameCheck:
    """Search and read. `searcher(query, days)` returns a list of Articles (injectable for tests)."""
    base = re.sub(r"\([^)]*\)", "", re.split(r"\s*(?:\+|/)\s*", company)[0]).strip()
    queries = [f'"{base}" "new name"', f'"{base}" rebrand OR renamed']
    arts: list[Article] = []
    ok = False
    for q in queries:
        try:
            got = (searcher or _default_search)(q, days)
            ok = True
            arts += got
        except Exception:  # noqa: BLE001
            continue
    nc = read(company, arts)
    nc.searched = queries
    if not ok:
        nc.status = "unknown"
    return nc


def _default_search(query: str, days: int) -> list[Article]:
    out: list[Article] = []
    a, rep = rss.google_news([query], days=days)
    out += a
    b, rep2 = rss.bing_news([query], days=days)
    out += b
    if not rep.ok and not rep2.ok:
        raise RuntimeError("both searches failed")
    return out


def check_many(companies: list[str], *, days: int = 90, workers: int = 4, searcher=None) -> dict[str, NameCheck]:
    with ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(lambda c: check(c, days=days, searcher=searcher), companies))
    return dict(zip(companies, res))
