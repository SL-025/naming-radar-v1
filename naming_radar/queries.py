"""Search for EVENTS that create a naming need, not for names (Opportunities_Scraping_on_Web, step 2 and section 5).

A query is an event phrase ("completes carve-out", "new name will be announced") joined to an industry
term. Phrases are grouped into angles (deals, a name that is promised but not given, joint ventures,
product launches, separations, leadership, market entry, funding, regulatory steps). The plan takes
queries round-robin across angles, so a small budget still covers every angle instead of ten variants
of one. Nothing here needs a network or a key."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

# angle -> event phrases. {year} and {next} are filled from the run date, never typed by hand.
EVENT_PHRASES: dict[str, list[str]] = {
    "name promised, not given": [
        '"new name will be announced"', '"name has not been announced"', '"name to be announced"',
        '"to launch under a new corporate brand"', '"will operate under a new name"',
        '"new brand identity" "{next}"', '"unified brand" "later this year"', '"final name" "not yet"',
    ],
    "deal": [
        '"completes acquisition"', '"signs definitive agreement"', '"agreed to acquire"',
        '"merger of equals"', '"combined company" "new name"',
    ],
    "carve-out or spin-off": [
        '"completes carve-out"', '"spin-off" "new name"', '"separation" "independent company" name',
        '"will operate as an independent company"',
    ],
    "joint venture": [
        '"joint venture" "binding agreement"', '"joint venture signed"', '"memorandum of understanding" "new company"',
    ],
    "product or platform without a name": [
        '"first model" "new platform"', '"name not yet announced"', '"final name" "not disclosed"',
        '"will launch" "new brand"', '"new sub-brand"',
    ],
    "rebrand": [
        '"rebrand" {year}', '"new corporate identity"', '"brand architecture"', '"to be renamed"',
    ],
    "leadership": [
        '"appoints" "chief marketing officer"', '"names new CEO"', '"new business unit"',
    ],
    "market entry": [
        '"enters" "U.S. market"', '"market entry" "brand"', '"expands into" "new brand"',
    ],
    "funding": [
        '"raises" "to launch" brand', '"private equity" "platform" "new brand"',
    ],
    "regulatory": [
        '"FDA clearance" "plans to launch"', '"receives approval" "brand name"',
    ],
}

# industry term groups, per domain profile key. Several words joined by OR keep the query short.
INDUSTRY_TERMS: dict[str, list[str]] = {
    "automobile": ["automaker OR \"auto supplier\"", "EV OR truck maker", "automotive joint venture"],
    "tech": ["software OR AI", "device maker OR \"consumer electronics\"", "semiconductor OR platform"],
    "phones": ["smartphone OR handset", "phone maker"],
    "medical": ["\"medical device\" OR medtech", "hospital OR \"health system\"", "\"private equity\" medical"],
    "pharma": ["pharmaceutical OR biotech", "drug OR therapeutics", "\"life sciences\""],
    "hospitality": ["hotel OR resort", "airline OR travel", "\"loyalty program\" OR cruise"],
    "industrial": ["industrial OR manufacturing", "chemicals OR materials", "\"building products\" OR equipment"],
}


@dataclass(frozen=True)
class Query:
    angle: str
    text: str


def _fill(phrase: str, today: date) -> str:
    return phrase.replace("{year}", str(today.year)).replace("{next}", str(today.year + 1))


def build(domain_key: str, domain_input: str, today: date, *, max_queries: int = 24,
          profile_queries: list[str] | None = None) -> list[Query]:
    """Return up to `max_queries` queries: the profile's own curated queries first (a few), then event phrases
    joined to industry terms, taken round-robin across angles."""
    plan: list[Query] = []
    seen: set[str] = set()

    def add(angle: str, text: str) -> None:
        t = " ".join(text.split())
        if t and t.lower() not in seen:
            seen.add(t.lower())
            plan.append(Query(angle, t))

    for q in (profile_queries or [])[:4]:
        add("profile", q)
    terms = INDUSTRY_TERMS.get(domain_key) or [f'"{domain_input.strip()}"']
    queues = {angle: [_fill(p, today) for p in phrases] for angle, phrases in EVENT_PHRASES.items()}
    i = 0
    while any(queues.values()) and len(plan) < max_queries:
        for angle, q in queues.items():
            if q and len(plan) < max_queries:
                phrase = q.pop(0)
                term = terms[i % len(terms)]
                add(angle, f"{phrase} ({term})" if " OR " in term else f"{phrase} {term}")   # parentheses: the OR must not swallow the phrase
                i += 1
    return plan[:max_queries]


def topics(plan: list[Query]) -> str:
    """One line for the Run log: how many searches and which angles."""
    angles: dict[str, int] = {}
    for q in plan:
        angles[q.angle] = angles.get(q.angle, 0) + 1
    return f"{len(plan)} queries: " + "; ".join(f"{a} ({n})" for a, n in angles.items())
