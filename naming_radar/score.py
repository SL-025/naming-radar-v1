"""Playbook scoring: six criteria, 1 to 5 each, pursue at 20+, flag to leadership at 25+.
Scores are rule-based ESTIMATES with a stated reason per criterion; a person should overwrite
any score in the Excel (the total recalculates)."""
from __future__ import annotations

import re
from datetime import date, timedelta

from . import config
from .model import Opportunity

MONEY = re.compile(r"\$\s?([\d][\d,]*(?:\.\d+)?)\s?(billion|bn|b|million|mn|m)\b", re.I)


def _money_musd(text: str) -> float:
    best = 0.0
    for m in MONEY.finditer(text or ""):
        v = float(m.group(1).replace(",", ""))
        unit = m.group(2).lower()
        v = v * 1000 if unit in ("billion", "bn", "b") else v
        best = max(best, v)
    return best


def primary_moment(opp: Opportunity) -> str:
    order = list(config.MOMENTS)
    moments = {s.moment for s in opp.signals}
    for m in order:
        if m in moments:
            return m
    return "rebrand"


def score(opp: Opportunity, today: date, *, conflicts_loaded: bool) -> Opportunity:
    mk = primary_moment(opp)
    opp.primary_moment = mk
    mom = config.MOMENTS[mk]
    s: dict[str, tuple[int, str]] = {}

    # Naming need
    kinds = opp.kinds
    if ("naming_cue" in kinds or mk in ("forced_rename",)) and len(kinds) >= 2:
        s["Naming need"] = (5, "A specific need is stated (placeholder, dispute or stated rename) and a second signal confirms it")
    elif mk in ("drug_approval",) and "regulatory" in kinds:
        s["Naming need"] = (4, "Registered pivotal-stage trial: a brand name will be needed before approval")
    elif len(kinds) >= 2:
        s["Naming need"] = (4, "Two kinds of signal point to a naming moment")
    else:
        s["Naming need"] = (2 if opp.signals else 1, "One signal only: the need is not confirmed")

    if "name_decided" in opp.flags and s["Naming need"][0] > 3:
        s["Naming need"] = (3, "The new name is already chosen: the open need is names under it (products, sub-brands, architecture)")

    # Timing
    lo, hi = mom["months"]
    newest = opp.checks.get("_newest")
    age_days = (today - newest).days if newest else 90
    pcd = next((x.extra.get("primary_completion") for x in opp.signals if x.extra.get("primary_completion")), "")
    if pcd:
        try:
            months = (date.fromisoformat(pcd) - today).days / 30.4
            t = 5 if 6 <= months <= 18 else 4 if 18 < months <= 24 else 2
            s["Timing"] = (t, f"Primary completion {pcd} is about {months:.0f} months away; the naming window is 6 to 24 months")
        except ValueError:
            s["Timing"] = (3, "Primary completion date could not be read")
    else:
        t = 5 if hi <= 12 else 4 if hi <= 18 else 3
        if age_days > 365:
            t -= 2
        elif age_days > 120:
            t -= 1
        why = f"{mom['label']}: typical lead time {mom['lead']}; newest signal is {age_days} days old"
        yrs = [int(y) for y in re.findall(r"\b(20[2-3]\d)\b", " ".join(x.quote for x in opp.signals) + " " + opp.scale_text) if int(y) >= today.year]
        if yrs and min(yrs) - today.year <= 2 and t < 5:
            t += 1
            why += f"; a source mentions {min(yrs)}"
        s["Timing"] = (max(1, t), why)

    # Budget and scale
    musd = _money_musd(opp.scale_text)
    if musd >= 1000:
        s["Budget and scale"] = (5, f"Source mentions about ${musd/1000:.1f} billion: can fund a professional project")
    elif musd >= 100:
        s["Budget and scale"] = (4, f"Source mentions about ${musd:,.0f} million")
    elif musd >= 10:
        s["Budget and scale"] = (3, f"Source mentions about ${musd:,.0f} million")
    elif any(x.extra.get("nct") for x in opp.signals):
        s["Budget and scale"] = (3, "Industry-sponsored Phase 3 trial: sponsor is funded, size not checked (estimate)")
    else:
        s["Budget and scale"] = (3, "No amount in the sources: default 3 (estimate). Check revenue or funding")

    # Decision-maker
    c = opp.contact
    if c.kind == "named_in_source" and c.role and _role_fits(c.role, mom["contact_roles"]):
        s["Decision-maker"] = (5, f"{c.name}, {c.role}: named in a source and the role owns this decision")
    elif c.kind in ("named_in_source", "apollo") and c.name:
        s["Decision-maker"] = (3, f"{c.name} is named, but the role may not own naming. Confirm the right owner")
    else:
        s["Decision-maker"] = (1, "No named person yet. Find a verified business contact first")

    # Credential fit
    ex = opp.example or {}
    if ex.get("fit") == "strong":
        s["Credential fit"] = (5, f"{ex['name']} ({ex['client']}) closely matches the trigger and industry")
    elif ex.get("fit") == "moderate":
        s["Credential fit"] = (4, f"{ex['name']} ({ex['client']}) matches the trigger; industry differs")
    else:
        s["Credential fit"] = (2, "No similar past example in the workbook: ask Kim for a credential")

    # Conflict-free
    ck = opp.checks.get("Conflict check", ("check", ""))
    if ck[0] == "fail":
        s["Conflict-free"] = (1, "Matches the conflicts list")
    elif ck[0] == "pass":
        s["Conflict-free"] = (5, "Not on the conflicts list you loaded")
    else:
        s["Conflict-free"] = (3, "Conflicts list not loaded: unknown until leadership confirms")

    opp.scores = s
    opp.total = sum(v[0] for v in s.values())
    return opp


def _role_fits(role: str, wanted: list[str]) -> bool:
    r = role.lower()
    keys = {"chief marketing": ["marketing", "cmo"], "chief executive": ["chief executive", "ceo"],
            "brand": ["brand"], "commun": ["communic"], "commercial": ["commercial"],
            "product marketing": ["product marketing"], "integration": ["integration"],
            "strategy": ["strategy"], "founder": ["founder"], "general counsel": ["counsel", "legal"],
            "international": ["international"], "country": ["country"], "portfolio": ["portfolio"],
            "separation": ["separation"], "vp marketing": ["marketing"]}
    for w in wanted:
        wl = w.lower()
        for k, toks in keys.items():
            if k in wl and any(t in r for t in toks):
                return True
    return False


def decide(opp: Opportunity, today: date) -> Opportunity:
    """Turn checks and score into a call. Order matters: the most serious hold wins."""
    ck = opp.checks
    reasons = []
    if ck.get("Conflict check", ("", ""))[0] == "fail":
        call = "Hold: conflict"
        reasons.append("matches the conflicts list")
    elif "dispute" in opp.flags:
        call = "Hold: ask Kim first"
        reasons.append("naming or trademark dispute: permission needed; never mention it")
    elif ck.get("New-leader wait", ("pass", ""))[0] == "fail":
        call = "Hold: wait"
        reasons.append(ck["New-leader wait"][1])
    elif ck.get("Two signals (Playbook)", ("pass", ""))[0] == "fail":
        call = "Research only"
        reasons.append("one kind of signal; find a confirming one")
    elif ck.get("Quote found verbatim in source", ("pass", ""))[0] == "fail":
        call = "Research only"
        reasons.append("quote could not be matched to the source text")
    elif ck.get("Freshness", ("pass", ""))[0] == "fail":
        call = "Research only"
        reasons.append("signals are stale")
    elif _age(opp, today) is not None and _age(opp, today) > config.FRESH_DAYS:
        call = "Hold: stale"
        reasons.append(f"newest signal is {_age(opp, today)} days old (limit {config.FRESH_DAYS})")
    elif opp.total < config.PURSUE_AT:
        call = "Hold: below 20"
        reasons.append(f"score {opp.total}/30 is below the pursue threshold")
    elif opp.contact.kind == "none" or not opp.contact.name:
        call = "Find contact first"
        reasons.append("no named, verified recipient yet")
    elif opp.total >= config.FLAG_LEADERSHIP_AT:
        call = "Pursue + flag to leadership"
    else:
        call = "Pursue"
    if call in ("Pursue", "Pursue + flag to leadership") and ck.get("Conflict check", ("", ""))[0] == "check":
        reasons.append("conflict check still pending")
    opp.call = call
    opp.why_hold = "; ".join(reasons)
    return opp


def _age(opp: Opportunity, today: date) -> int | None:
    newest = opp.checks.get("_newest")
    return (today - newest).days if newest else None


EVENT_WORDS = re.compile(r"\b(?:investor day|capital markets day|analyst day|launch event|reveal|unveil(?:ing)?|"
                         r"auto show|motor show|keynote|press conference|annual meeting|earnings call)\b", re.I)
MOMENT_RISK = {
    "forced_rename": "A replacement name can be chosen within days of a dispute becoming public.",
    "spin_off": "The new company name is often revealed at a filing, a capital markets day or the day the separation closes.",
    "merger_acquisition": "The combined name is often revealed when the deal closes or at an integration or investor day.",
    "drug_approval": "A brand name may be submitted to regulators well before approval; check the company's news page.",
    "new_product_launch": "The product name may be revealed at a launch event, trade show or press release.",
    "line_extension": "The new line's name may appear with the next product announcement.",
    "new_company": "A new company usually names itself within weeks, often at its public launch.",
    "rebrand": "The new identity may launch on a date set by the company; check its news page.",
    "market_entry": "A local name or launch brand may be announced with the market-entry press release.",
    "portfolio_cleanup": "The remaining brand names may be announced with the next portfolio update.",
}


def annotate(opp: Opportunity, today: date) -> Opportunity:
    """Fill the fields a reviewer needs next to the score: timing risk, the exact same-day check, the condition
    that lifts a hold, and what could not be verified (scraping guide, steps 5, 7 and 10)."""
    co = opp.company.split("+")[0].split("/")[0].strip()
    risk = MOMENT_RISK.get(opp.primary_moment, "The name could be announced at any time.")
    for sg in opp.signals:
        m = EVENT_WORDS.search(sg.quote)
        if m:
            risk += f" The source mentions “{m.group(0)}”: if that event is imminent, HOLD until after it and re-check."
            break
    opp.timing_risk = risk
    opp.same_day_check = (f"On each send day search “{co} new name” and “{co} rebrand”, read the company's own news page, and confirm "
                          f"the status has not changed (for example a deal that was pending has now closed). If the name is out, drop {co} and tell the user.")
    nv = []
    if opp.company_conf != "high":
        nv.append("company name guessed from a headline: confirm on the company site")
    if not any(sg.published for sg in opp.signals):
        nv.append("date not shown for any signal")
    elif any(not sg.published for sg in opp.signals):
        nv.append("one signal has no date shown: not used for the freshness test")
    if any(sg.text_level != "full" for sg in opp.signals):
        nv.append("at least one quote comes from a headline, summary or excerpt, not the full page")
    c = opp.contact
    if c.kind == "named_in_source" and c.name:
        nv.append(f"title of {c.name} comes from the source it was found in: confirm on the company site")
    else:
        nv.append("no decision-maker named in the sources")
    nv.append("Email and LinkedIn: not looked up. Confirm on the company site.")
    if opp.checks.get("Conflict check", ("", ""))[0] == "check":
        nv.append("conflict check pending (Kim)")
    opp.not_verified = "; ".join(nv)
    cond = {
        "Hold: conflict": "Kim confirms in writing that no current client conflicts.",
        "Hold: ask Kim first": "Kim approves any contact. Never mention the dispute.",
        "Hold: wait": (f"Wait until {opp.earliest_outreach.isoformat()} (4 to 6 weeks after the new-leader appointment), or use another named contact."
                       if opp.earliest_outreach else "Wait 4 to 6 weeks after the new-leader appointment, or use another named contact."),
        "Hold: stale": f"A new signal dated {config.FRESH_DAYS} days or less before the send day (after {(today - timedelta(days=config.FRESH_DAYS)).isoformat()}); otherwise drop.",
        "Hold: below 20": "The score reaches 20 after review (for example a named decision-maker or a closer credential).",
        "Research only": f"A second, different kind of signal (deal plus leadership change, for example) dated within {config.FRESH_DAYS} days.",
        "Find contact first": "A named decision-maker from the company's own public pages (do not look up email or LinkedIn).",
    }.get(opp.call, "")
    opp.lift_condition = cond
    return opp
