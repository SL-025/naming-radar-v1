"""Rule-based signal detection. A signal is one verbatim sentence from one source that matches a
Playbook naming moment. No LLM: patterns live in config.MOMENTS.

If you switch on the optional LLM helper it may only *suggest* signals; every suggestion must pass
the same verbatim-quote check in verify.py or it is dropped."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

from . import config
from .entities import guess_company, guess_product
from .extract import norm, sentences
from .sources import Article

_COMPILED = {k: [re.compile(p, re.I) for p in m["patterns"]] for k, m in config.MOMENTS.items()}
_LEADER = [re.compile(p, re.I) for p in config.NEW_LEADER_PATTERNS]
_CUES = [re.compile(p, re.I) for p in config.NAMING_CUE_PATTERNS]
_DISPUTE = [re.compile(p, re.I) for p in config.DISPUTE_PATTERNS]
_DECIDED = [re.compile(p) for p in config.NAME_DECIDED_PATTERNS]   # case-sensitive: the new name starts with a capital


@dataclass
class Signal:
    moment: str            # key of config.MOMENTS ("leadership" and "naming_cue" ride on a moment)
    kind: str              # key of config.KINDS
    quote: str             # verbatim sentence
    url: str
    publisher: str
    tier: str
    published: datetime | None
    text_level: str        # full | summary | none  (where the quote was found)
    company: str
    company_conf: str
    product: str = ""
    flags: set = field(default_factory=set)   # new_leader, dispute, synthetic
    where: str = "title"   # title | summary | body
    extra: dict = field(default_factory=dict)


def _first_match(sent: str, regs) -> bool:
    return any(r.search(sent) for r in regs)


def detect(article: Article, max_per_article: int = 4) -> list[Signal]:
    """Return signals found in one article."""
    units: list[tuple[str, str]] = [("title", article.title)]
    if article.summary:
        units += [("summary", s) for s in sentences(article.summary)]
    if article.text:
        units += [("body", s) for s in sentences(article.text)]
    company, role, conf = guess_company(article.title, units[1][1] if len(units) > 1 else "")
    if article.extra.get("sponsor"):  # structured sources know the company
        company, conf = article.extra["sponsor"], "high"
    elif article.extra.get("company"):
        company, conf = article.extra["company"], "high"
    comp_tokens = [t.lower() for t in re.findall(r"[A-Za-z0-9]{3,}", company)][:2]

    out: list[Signal] = []
    seen: set[tuple[str, str]] = set()

    def add(moment, kind, where, sent, flags=()):
        key = (moment, kind)
        if key in seen:
            # same moment seen again: keep the first quote, but do not lose a flag found in a later sentence
            if "name_decided" in flags:
                for sg in out:
                    if (sg.moment, sg.kind) == key:
                        sg.flags.add("name_decided")
            return
        seen.add(key)
        q = sent.strip()
        if len(q) > 420:
            q = q[:417].rsplit(" ", 1)[0] + "…"
        product = article.extra.get("drug") or guess_product(sent) or guess_product(article.title)
        out.append(Signal(moment=moment, kind=kind, quote=q, url=article.url, publisher=article.publisher,
                          tier=article.tier, published=article.published, text_level=article.text_level,
                          company=company, company_conf=conf, product=product, flags=set(flags), where=where,
                          extra={"synthetic": bool(article.extra.get("synthetic")),
                                 "nct": article.extra.get("nct", ""),
                                 "primary_completion": article.extra.get("primary_completion", "")}))

    body_idx = 0
    for where, sent in units:
        # Body sentences must be about the company, otherwise a passing mention creates noise.
        # The first few body sentences are accepted without the name ("The combined company will...").
        if where == "body":
            body_idx += 1
            if comp_tokens and body_idx > 6 and not any(t in sent.lower() for t in comp_tokens):
                continue
        for mkey, regs in _COMPILED.items():
            if _first_match(sent, regs):
                fl = []
                if _first_match(sent, _DISPUTE) or mkey == "forced_rename":
                    fl.append("dispute")
                if _first_match(sent, _DECIDED):
                    fl.append("name_decided")
                add(mkey, config.MOMENTS[mkey]["kind"], where, sent, fl)
        if _first_match(sent, _LEADER):
            add("rebrand", "leadership", where, sent, ["new_leader"])
        if _first_match(sent, _DECIDED) and not any(k[1] == "naming_cue" for k in seen):
            main = next((s.moment for s in out if s.kind not in ("leadership", "naming_cue")), "rebrand")
            add(main, "naming_cue", where, sent, ["name_decided"])
        if _first_match(sent, _CUES):
            # a naming cue supports whichever moment the article is already about
            main = next((s.moment for s in out if s.kind not in ("leadership", "naming_cue")), "rebrand")
            add(main, "naming_cue", where, sent)
        if len(out) >= max_per_article:
            break
    return out
