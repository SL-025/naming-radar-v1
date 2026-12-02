"""Find the person to reach: ONLY from names printed in the sources we opened.

Rules: public information only; business contact details only; never scrape LinkedIn or
people-search sites; never guess an email address. When no one is named, we say which ROLE to
look for and give a link to confirm it on the company's own site. Apollo is an optional add-in."""
from __future__ import annotations

import re
from urllib.parse import quote_plus

from . import config
from .extract import sentences
from .model import Contact, Opportunity

NAME = r"[A-Z][a-z]+(?:[-'][A-Z][a-z]+)?(?:\s[A-Z]\.)?\s[A-Z][a-z]+(?:[-'][A-Z][a-z]+)?"
ROLE = (r"(?i:chief\s[a-z]+(?:\s[a-z]+)?\sofficer|CEO|CMO|CFO|COO|CCO|president|general counsel|"
        r"head of\s[a-z]+(?:\s(?!at\b|of\b|for\b|and\b|in\b|with\b|said\b|will\b)[a-z&]+){0,2}|"
        r"(?:senior |executive )?vice president(?: of [a-z]+(?:\s(?!at\b|of\b|for\b|and\b|in\b|with\b|said\b|will\b)[a-z&]+){0,2})?|"
        r"VP(?: of)?\s[a-z]+(?:\s(?!at\b|of\b|for\b|and\b|in\b|with\b|said\b|will\b)[a-z&]+){0,2}|founder|co-founder)")
PATTERNS = [
    re.compile(rf"(?P<name>{NAME}),\s+(?:the\s+|its\s+|[A-Z][\w&]+(?:\s[A-Z][\w&]+)*(?:'s|’s)\s+)?(?:(?:new|incoming|current|global)\s+)?(?P<role>{ROLE})\b"),
    re.compile(rf"(?P<name>{NAME})\s+(?:was named|has been named|has joined|have joined|joins|joined|will join|was appointed|is appointed|was promoted|has been appointed)\s+(?:as\s+)?(?:the\s+|its\s+)?(?:(?:new|incoming)\s+)?(?P<role>{ROLE})\b"),
    re.compile(rf"(?:appoints|names|hires|promotes|welcomes)\s+(?P<name>{NAME})\s+as\s+(?:its\s+|the\s+)?(?:(?:new|incoming)\s+)?(?P<role>{ROLE})\b"),
    re.compile(rf"(?P<role>{ROLE})\s+(?P<name>{NAME})\b"),
]
BAD_NAME_TOKENS = {"wall", "street", "united", "states", "new", "york", "san", "francisco", "north", "south",
                   "chief", "officer", "vice", "president", "district", "court", "federal", "food", "drug",
                   "administration", "securities", "exchange", "commission", "global", "group", "company",
                   "board", "directors", "press", "release", "annual", "meeting", "phase", "trial"}
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
PRESS = re.compile(r"(?i)(?:media|press|investor)\s+(?:contact|inquiries|relations)s?[:\s]+([^.\n]{5,100})")

ROLE_RANK = [("marketing", 5), ("brand", 5), ("cmo", 5), ("chief executive", 4), ("ceo", 4), ("founder", 4),
             ("communic", 4), ("commercial", 4), ("product", 3), ("president", 3), ("strategy", 3), ("integration", 4),
             ("counsel", 2), ("financial", 1), ("cfo", 1), ("operating", 1), ("coo", 1)]


def _rank(role: str) -> int:
    r = role.lower()
    return max([v for k, v in ROLE_RANK if k in r] or [2])


def tidy_role(role: str) -> str:
    """'head of integration' -> 'Head of integration'; keep acronyms (CEO, CMO, VP)."""
    r = role.strip()
    if r.isupper() and len(r) <= 4:
        return r
    words = r.split()
    out = []
    for i, w in enumerate(words):
        if w.upper() in {"CEO", "CMO", "CFO", "COO", "CCO", "VP", "EVP", "SVP"}:
            out.append(w.upper())
        elif i == 0:
            out.append(w[0].upper() + w[1:].lower())
        else:
            out.append(w.lower() if w.islower() or w.istitle() else w)
    return " ".join(out)


def _plausible(name: str, company: str) -> bool:
    toks = [t.lower().strip(".'") for t in name.split()]
    if any(t in BAD_NAME_TOKENS for t in toks):
        return False
    comp = {t.lower() for t in re.findall(r"[A-Za-z]{3,}", company)}
    return not (set(toks) & comp and len(toks) <= 2 and toks[0] in comp)


def find_candidates(opp: Opportunity, texts: dict[str, str]) -> list[Contact]:
    cands: list[tuple[int, Contact]] = []
    seen = set()
    for url, text in texts.items():
        if not text:
            continue
        for sent in sentences(text):
            for rx in PATTERNS:
                for m in rx.finditer(sent):
                    name, role = m.group("name").strip(), m.group("role").strip()
                    if not _plausible(name, opp.company) or (name, role.lower()) in seen:
                        continue
                    seen.add((name, role.lower()))
                    em = EMAIL.search(sent)
                    c = Contact(name=name, role=tidy_role(role), source_url=url,
                                quote=sent[:300], kind="named_in_source",
                                email=em.group(0) if em else "", email_source=url if em else "",
                                note="Named in the cited source. Confirm the current role on the company website.")
                    cands.append((_rank(role), c))
    cands.sort(key=lambda x: -x[0])
    return [c for _, c in cands]


def press_contact(texts: dict[str, str]) -> str:
    for text in texts.values():
        m = PRESS.search(text or "")
        if m:
            return "Press contact printed in the release (not the decision-maker): " + m.group(1).strip()
    return ""


def confirm_link(company: str, role: str) -> str:
    first = re.split(r"\s[+/]\s", company)[0]
    return "https://www.google.com/search?q=" + quote_plus(f'"{first}" leadership team {role}')


def attach(opp: Opportunity, texts: dict[str, str]) -> Opportunity:
    mom = config.MOMENTS[opp.primary_moment]
    opp.backup_roles = list(mom["contact_roles"])
    cands = find_candidates(opp, texts)
    if cands:
        opp.contact = cands[0]
        if len(cands) > 1:
            opp.contact.note += " Other people named: " + "; ".join(f"{c.name} ({c.role})" for c in cands[1:4])
    else:
        pc = press_contact(texts)
        opp.contact = Contact(kind="none", role=mom["contact_roles"][0],
                              note=("No decision-maker named in the sources. Look for: " + "; ".join(mom["contact_roles"])
                                    + ". Check the company's leadership page, or the proxy statement (DEF 14A) if it is an SEC filer. "
                                    + pc).strip())
    return opp
