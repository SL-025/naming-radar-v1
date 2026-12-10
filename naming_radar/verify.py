"""Verification and the hold logic. Every check returns (status, detail), status in pass | check | fail.

The checks are the same ones I run by hand: the claim must be a verbatim sentence in a source we
opened, the date must be fresh, two *kinds* of signal are needed before outreach, new leaders wait
4-6 weeks, and naming disputes are never mentioned in outreach."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

from . import config
from .extract import norm
from .model import Opportunity

TIER_LABEL = {"primary": "Primary (regulator, registry or filing)", "wire": "Company wire or IR page",
              "trade": "Trade press", "news": "News outlet", "aggregator": "Aggregator link (not opened)"}


def load_conflicts(path: str | Path | None) -> tuple[set[str], bool]:
    """Conflicts file: one company name per line. Current clients are not public, so the file is
    something Brand Acumen leadership supplies. Returns (names, file_was_loaded)."""
    if not path or not Path(path).exists():
        return set(), False
    names = {norm(l.strip().lstrip("-• ")) for l in Path(path).read_text(encoding="utf-8").splitlines()
             if l.strip() and not l.strip().startswith("#")}
    return names, bool(names)   # a file with only comments is still "no list supplied"


def verify(opp: Opportunity, haystacks: dict[str, str], today: date, conflicts: set[str],
           conflicts_loaded: bool, *, max_age_days: int = 180) -> Opportunity:
    c: dict[str, tuple[str, str]] = {}

    # 1. quote is a verbatim sentence in the page text we actually obtained
    bad = []
    for s in opp.signals:
        hay = norm(haystacks.get(s.url, ""))
        q = norm(s.quote.rstrip("…"))
        if not q or q not in hay:
            bad.append(s.url)
    c["Quote found verbatim in source"] = (
        ("fail", f"{len(bad)} quote(s) not found in the fetched text") if bad else ("pass", "All quotes match the fetched text"))

    # 2. evidence depth
    levels = {s.text_level for s in opp.signals}
    if "full" in levels:
        c["Evidence depth"] = ("pass", "Quote taken from full article text or a structured record")
    elif "excerpt" in levels:
        c["Evidence depth"] = ("check", "Quote copied from a search-result excerpt or page fetch, not a full download. Open the link and confirm the sentence before approving")
    else:
        c["Evidence depth"] = ("check", "Headline or summary only. Open the link and confirm before approving")

    # 3. best source tier
    order = ["primary", "wire", "trade", "news", "aggregator"]
    best = min((s.tier for s in opp.signals), key=lambda t: order.index(t) if t in order else 9)
    c["Best source"] = (("pass" if best in ("primary", "wire") else "check"), TIER_LABEL.get(best, best))

    # 4. two signals of different kinds
    k = opp.kinds
    names = ", ".join(sorted(config.KINDS[x] for x in k))
    if len(k) >= config.MIN_SIGNAL_KINDS:
        c["Two signals (Playbook)"] = ("pass", f"{len(k)} kinds: {names}")
    else:
        c["Two signals (Playbook)"] = ("fail", f"Only 1 kind ({names}). One signal = research only; find a confirming signal")

    # 5. independent publishers
    pubs = {s.publisher or s.url for s in opp.signals}
    c["Independent sources"] = (("pass" if len(pubs) >= 2 else "check"),
                                f"{len(pubs)} publisher(s): " + ", ".join(sorted(p for p in pubs if p))[:120])

    # 6. freshness
    dates = [s.published.date() for s in opp.signals if s.published]
    if dates:
        newest = max(dates)
        age = (today - newest).days
        c["Freshness"] = (("pass" if age <= config.FRESH_DAYS else "check" if age <= max_age_days else "fail"),
                          f"Newest signal {newest.isoformat()} ({age} days old)"
                          + ("" if age <= config.FRESH_DAYS else f": older than {config.FRESH_DAYS} days, so it is a HOLD until a newer signal appears"))
        newest_kept = newest
    else:
        newest_kept = None
        c["Freshness"] = ("check", "No publication date found")

    # 7. company name
    conf = opp.company_conf
    c["Company name"] = (("pass" if conf == "high" else "check"),
                         "From a structured record" if conf == "high" else f"Guessed from the headline ({conf} confidence): confirm on the company website")

    # 8. conflicts (current clients are not public)
    ck = norm(opp.company)
    parts = [norm(p) for p in opp.company.replace("/", "+").split("+")]
    hit = any(p and (p in conflicts or any(p in cf or cf in p for cf in conflicts)) for p in parts)
    if hit:
        c["Conflict check"] = ("fail", "Matches the conflicts list: do not pursue without leadership approval")
    elif conflicts_loaded:
        c["Conflict check"] = ("pass", "Not on the conflicts list you loaded (leadership still has the final word)")
    else:
        c["Conflict check"] = ("check", "No conflicts list loaded: ask Kim to confirm no current client competes in this category")

    # 9. new leader wait
    opp.earliest_outreach = None
    leader = [s for s in opp.signals if "new_leader" in s.flags and s.published]
    if leader:
        d0 = max(s.published.date() for s in leader)
        lo = d0 + timedelta(weeks=config.NEW_LEADER_WAIT_WEEKS[0])
        hi = d0 + timedelta(weeks=config.NEW_LEADER_WAIT_WEEKS[1])
        opp.earliest_outreach = lo
        if today < lo:
            c["New-leader wait"] = ("fail", f"Appointment reported {d0.isoformat()}: wait until {lo.isoformat()} (4 to 6 weeks: {lo.isoformat()} to {hi.isoformat()})")
        else:
            c["New-leader wait"] = ("pass", f"Appointment {d0.isoformat()}; the 4 to 6 week window is {lo.isoformat()} to {hi.isoformat()}")
    else:
        c["New-leader wait"] = ("pass", "No new-leader signal")

    # 10. dispute: never mention it in outreach
    if any("dispute" in s.flags for s in opp.signals):
        c["Naming dispute"] = ("check", "Trademark or naming dispute in the news. Ask Kim before any contact. Never mention the dispute in outreach")
        opp.flags.add("dispute")

    # 10b. name already chosen
    if any("name_decided" in s.flags for s in opp.signals):
        opp.flags.add("name_decided")
        c["Name status"] = ("check", "A new name is already announced. The open need is names under it (products, sub-brands, architecture), not the company name")
    else:
        c["Name status"] = ("pass", "No new name announced in the sources")

    # 11. synthetic marker
    if any(s.extra.get("synthetic") for s in opp.signals):
        opp.synthetic = True
        c["Data origin"] = ("fail", "SYNTHETIC test data: not a real company or event")

    opp.checks = c
    if newest_kept:
        opp.checks["_newest"] = newest_kept  # type: ignore[assignment]  (internal; hidden from outputs)
    return opp
