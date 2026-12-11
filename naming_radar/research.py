"""Company research for outreach: a small bank of VERIFIED facts about one company, each a verbatim sentence with
its outlet, date and link. Emails may only be built from this bank (outreach rules, section 6 and 9).

Where facts come from:
  1. the signals already verified in stage 1 (the quotes in the workbook), and
  2. a fresh public-news search on the send day: "<company> brand OR name OR launch", "<company> announces",
     "<company> new name OR rebrand". Pages are opened (robots.txt obeyed) and sentences about the company are kept.
Several outlets repeating one announcement count as ONE fact. A search snippet is never a fact on its own:
a sentence is kept only if it was read in a title, summary or opened page."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

from . import config, extract, namecheck
from .model import Opportunity
from .sources import Article, rss

EVENT_VERBS = re.compile(
    r"\b(?:announc\w+|launch\w*|unveil\w*|acquir\w+|acquisition|merg\w+|complet\w+|appoint\w+|names?|named|expan\w+|"
    r"plans?|will|set to|invest\w*|brand\w*|rename\w*|rebrand\w*|new name|spin[- ]?off|carve[- ]?out|joint venture|"
    r"enter\w*|introduc\w+|reveal\w*|sign\w*|agree\w*|fiscal|investor day|capital markets day)\b", re.I)
DASH = re.compile(r"\s*[—–]\s*")


@dataclass
class Fact:
    id: int
    text: str                       # verbatim sentence (dashes softened to commas: the outreach rules allow none)
    publisher: str
    published: datetime | None
    url: str
    tier: str
    origin: str = "signal"          # signal | research
    kind: str = ""                  # signal kind or ""

    @property
    def statement(self) -> bool:
        """A company wire or a filing speaks for the company; news outlets report."""
        return self.tier in ("wire", "primary")

    def when(self) -> str:
        return self.published.date().isoformat() if self.published else "date not shown"


@dataclass
class Brief:
    company: str
    facts: list[Fact] = field(default_factory=list)
    searched: list[str] = field(default_factory=list)
    name: namecheck.NameCheck | None = None
    notes: list[str] = field(default_factory=list)

    def corpus(self) -> str:
        return " ".join(f.text for f in self.facts)


def soften(text: str) -> str:
    return DASH.sub(", ", text).strip()


def base_company(name: str) -> str:
    first = re.split(r"\s*(?:\+|/)\s*", name)[0]
    return re.sub(r"\s*\([^)]*\)", "", first).strip()


def _words(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{4,}", s.lower()))


def same_story(a: str, b: str) -> bool:
    wa, wb = _words(a), _words(b)
    return bool(wa and wb) and len(wa & wb) / min(len(wa), len(wb)) >= 0.6


def from_signals(o: Opportunity) -> list[Fact]:
    out: list[Fact] = []
    for s in o.signals:
        if any(same_story(s.quote, f.text) for f in out):
            continue
        out.append(Fact(len(out) + 1, soften(s.quote), s.publisher or "", s.published, s.url, s.tier, "signal", s.kind))
    return out


TIER_PTS = {"primary": 3, "wire": 3, "trade": 2, "news": 1, "aggregator": 0}


def rank(facts: list[Fact], today: date) -> list[Fact]:
    """Best hook first: a company statement over a report, fresh over old, a naming-moment signal over background."""
    def score(f: Fact) -> float:
        age = (today - f.published.date()).days if f.published else 999
        fresh = 3 if age <= 14 else 2 if age <= 45 else 1 if age <= 90 else 0
        return TIER_PTS.get(f.tier, 1) + fresh + (2 if f.origin == "signal" else 0) + (1 if f.kind in ("announcement", "naming_cue") else 0)
    return sorted(facts, key=lambda f: (-score(f), len(f.text)))


def _search(query: str, days: int) -> list[Article]:
    out: list[Article] = []
    a, _ = rss.google_news([query], days=days)
    b, _ = rss.bing_news([query], days=days)
    return out + b + a


def gather(o: Opportunity, today: date, *, days: int = 90, searcher=None, fetch: bool = True, max_pages: int = 4,
           max_facts: int = 8) -> Brief:
    """Verified facts for one company: the stage-1 signals plus fresh public news. Never raises."""
    co = base_company(o.company)
    brief = Brief(company=co, facts=from_signals(o))
    words = namecheck.phrase(o.company)
    rel = config.RELEVANCE.get(o.domain)
    # a one-word or guessed name ("Angel") matches bourbon and football clubs, so its researched facts must also be about the domain
    ambiguous = len(words) <= 1 or o.company_conf != "high"
    rel_rx = re.compile(rf"(?<![A-Za-z])(?:{rel})", re.I) if (rel and ambiguous) else None
    queries = [f'"{co}" brand OR name OR launch', f'"{co}" announces', f'"{co}" "new name" OR rebrand']
    arts: list[Article] = []
    ok = False
    for q in queries:
        try:
            arts += (searcher or _search)(q, days)
            ok = True
        except Exception as e:  # noqa: BLE001
            brief.notes.append(f"search failed: {type(e).__name__}")
    brief.searched = queries
    if not ok:
        brief.notes.append("Fresh news search could not run: only the stage-1 facts are used.")
    # name status: the very same check (same searches, same rule) that ran when the Excel was made, so the two stages cannot disagree
    brief.name = namecheck.check(o.company, days=max(days, 90), searcher=searcher)
    seen_urls = {f.url for f in brief.facts}
    cutoff = datetime.combine(today, datetime.min.time()).replace(tzinfo=None)
    cands = []
    for a in arts:
        if a.url in seen_urls or not namecheck.mentions(f"{a.title} {a.summary}", words):
            continue
        if a.published and (cutoff - a.published).days > days:
            continue
        cands.append(a)
    tier_rank = {"primary": 0, "wire": 1, "trade": 2, "news": 3, "aggregator": 4}
    cands.sort(key=lambda a: (tier_rank.get(a.tier, 5), -(a.published.timestamp() if a.published else 0)))
    # one announcement repeated by several outlets is one story: keep the best copy of each
    uniq: list[Article] = []
    for a in cands:
        if not any(same_story(a.title, u.title) for u in uniq):
            uniq.append(a)
    if fetch:
        for a in [x for x in uniq if x.tier != "aggregator"][:max_pages]:
            extract.fetch_text(a)
    for a in uniq:
        units = [a.title] + extract.sentences(a.summary or "") + (extract.sentences(a.text)[:60] if a.text else [])
        kept = 0
        for u in units:
            u = u.strip()
            if not (25 <= len(u) <= 320) or not EVENT_VERBS.search(u):
                continue
            if u is not a.title and not namecheck.mentions(u, words):
                continue
            if rel_rx is not None and not rel_rx.search(f"{u} {a.title}"):
                continue
            if any(same_story(u, f.text) for f in brief.facts):
                continue
            brief.facts.append(Fact(len(brief.facts) + 1, soften(u), a.publisher, a.published, a.url, a.tier, "research"))
            kept += 1
            if kept >= 2:
                break
        if len(brief.facts) >= max_facts + len(from_signals(o)):
            break
    # renumber after ranking so the model sees F1 = best
    ranked = rank(brief.facts, today)[:max_facts]
    for i, f in enumerate(ranked, 1):
        f.id = i
    brief.facts = ranked
    return brief


# ----------------------------------------------------------------------------- deterministic hook (no LLM needed)
def short_quote(text: str, limit: int = 38) -> str:
    """The sentence as written if it is short enough; otherwise None-like empty (the caller then uses another fact)."""
    return text if len(text.split()) <= limit else ""


def hook_from_fact(f: Fact) -> str:
    """One sentence about THEM, from a verified source, attributed correctly (a report is a report)."""
    q = short_quote(f.text)
    if not q:
        return ""
    month = f.published.strftime("%B") if f.published else ""
    if f.statement:
        lead = f"A {month} press release said" if month else "A press release said"
        if f.tier == "primary":
            lead = f"A {month} filing said" if month else "A filing said"
    else:
        lead = f"In {month}, {f.publisher or 'a news outlet'} reported" if month else f"{f.publisher or 'A news outlet'} reported"
    return f"{lead}: “{q}”" if q.endswith((".", "!", "?")) else f"{lead}: “{q}.”"


def observation_from_fact(f: Fact) -> str:
    """The same fact worded for the Day 12 note ('One thing I noticed: ...'): an observation, not a second opener."""
    q = short_quote(f.text)
    if not q:
        return ""
    month = f.published.strftime("%B") if f.published else ""
    q = q if q.endswith((".", "!", "?")) else q + "."
    if f.statement:
        return f"a {month} press release also said: “{q}”" if month else f"a press release also said: “{q}”"
    who = f.publisher or "a news outlet"
    return f"{who} also reported in {month}: “{q}”" if month else f"{who} also reported: “{q}”"
