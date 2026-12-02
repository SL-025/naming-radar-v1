"""Template-based outreach emails: Day 0 (the decks say "Day 1"), Day 5, Day 12. No LLM needed.

Rules baked in (Playbook plus the two intern decks of 2 Dec 2026):
  * Open with THEIR news, not with us. Plain words, no flattery, no brochure language.
  * Four moves: hook, bridge (one story; the client, then how the name works in one sentence), proof (one fact
    copied from the story), ask (small). Under 120 words. One story per email.
  * Third person for Bill's work: "Our team named ...", never "I named".
  * Subject line names the client brand: "How we named Librela for Zoetis".
  * Day 5 = a different story from the same row of the matching table (2 or 3 sentences).
  * Day 12 = something useful, no ask beyond "happy to talk", and an easy way to say no. Then stop.
  * Never point out a naming problem; Europe outreach stays individual and easy to decline.
Openers are the Playbook's sample lines, adapted, and are never sent unedited."""
from __future__ import annotations

import re
from datetime import date, timedelta

from . import config, lint, stories
from .model import Opportunity

TOPIC = {"forced_rename": "next steps", "spin_off": "separation", "merger_acquisition": "combination",
         "drug_approval": "launch preparation", "new_product_launch": "launch", "line_extension": "expansion",
         "new_company": "launch", "rebrand": "new direction", "market_entry": "market entry",
         "portfolio_cleanup": "portfolio work"}
PRODUCT_FALLBACK = {"drug_approval": "your lead candidate", "forced_rename": "your product",
                    "new_product_launch": "the new offering", "market_entry": "your brand"}

# "useful" = the decks' Day 12 (something useful, no ask). "entry_offer" = the earlier Playbook Day 12.
DAY12_MODE = "useful"
SEND_AFTER_DAYS = config.CADENCE_DAYS          # (0, 5, 12)


def short_company(o: Opportunity) -> str:
    return o.company.replace(" + ", " and ").replace(" / ", " and ")


def email_company(o: Opportunity) -> str:
    """Company as written inside an email: no parenthetical such as '(formerly Endologix)'."""
    return re.sub(r"\s*\([^)]*\)", "", short_company(o)).strip()


CLEARED = re.compile(r"\b(?:FDA|CE[- ]?mark)\s+(?:clearance|approval|approves|cleared|approved)\b|\b(?:cleared|approved) by the\b|\bwins?\b[^.]{0,30}\bclearance\b|\bclearance for\b", re.I)


def already_cleared(o: Opportunity) -> bool:
    return o.primary_moment == "drug_approval" and any(CLEARED.search(s.quote) for s in o.signals)


def first_name(o: Opportunity) -> str:
    n = o.contact.name.strip()
    return n.split()[0] if n else ""


def greeting(o: Opportunity) -> str:
    f = first_name(o)
    return f"Hi {f}," if f else "Hi [NAME TO CONFIRM],"


def leader_mode(o: Opportunity) -> bool:
    n = o.contact.name.strip().lower()
    return bool(n) and any("new_leader" in s.flags and n in s.quote.lower() for s in o.signals)


def opener(o: Opportunity) -> str:
    mom = config.MOMENTS[o.primary_moment]
    if leader_mode(o):
        return config.MOMENTS["rebrand"]["opener"].replace("Congratulations on the new direction. Strong new strategies often find the portfolio's names say less than they could.",
               "Congratulations on the new role. New leaders often find the portfolio's names say less than they could.")
    prod = o.product or PRODUCT_FALLBACK.get(o.primary_moment, "the new offering")
    if "name_decided" in o.flags:
        # the new company name is already chosen: do not suggest it is unsettled
        return ("Congratulations on the new name. The names beneath it (products, services and how they fit together) "
                "are usually the next decision.")
    if already_cleared(o):
        # the device is already cleared: the "moving into pivotal trials" line would be false
        return (f"Congratulations on the clearance of {o.product or 'the new product'}. The names around a cleared product "
                "(features, accessories, the family it joins) are easier to settle before the rollout.")
    return mom["opener"].format(company=email_company(o), product=prod, category="a new category", market="a new market")


def clean_client(client: str) -> str:
    """Client name safe for an external email. Internal notes and doubtful attributions are dropped."""
    c = (client or "").strip()
    if not c or c.lower().startswith(("not named", "not stated")):
        return ""
    base, _, paren = c.partition(" (")
    paren = paren.rstrip(")")
    if paren and re.search(r"\bsays?\b|not labelled|not named|logo", paren, re.I):
        return "" if re.search(r"\bsays?\b", paren, re.I) or re.search(r"not labelled|logo", paren, re.I) else base
    m = re.match(r"^(.+?) / (.+)$", base)
    if m and not paren:
        return f"{m.group(1)} ({m.group(2)})"
    if paren.lower().startswith("after "):
        return f"{base}, {paren}"
    return base if not paren else f"{base} ({paren})"


def credential(o: Opportunity) -> str:
    """Past example from the examples workbook (used when no deck story is the better fit)."""
    ex = o.example
    if not ex:
        return ""
    what = ex["what"][0].lower() + ex["what"][1:] if ex.get("what") else "a new name"
    what = re.sub(r"\s*\([^)]*\)", "", what).strip().rstrip(".")   # drop internal notes such as "(also a Playbook credential)"
    client = clean_client(ex["client"])
    return (f"Our team created {ex['name']}{' for ' + client if client else ''}: {what}. "
            f"That experience is relevant to the {TOPIC.get(o.primary_moment, 'moment')} ahead for {email_company(o)}.")


# ----------------------------------------------------------------------------- which story
def prospect_text(o: Opportunity) -> str:
    return " ".join([o.company, o.product, o.domain] + [s.quote for s in o.signals[:3]]).lower()


def choose(o: Opportunity) -> dict:
    """Decide what the first email leans on. Order of preference:
       1. a deck story from the prospect's own field,
       2. a STRONG same-field example from the examples workbook (e.g. Acelity for a medical-devices merger),
       3. a deck story from another field (the decks' corporate rule: Igenity, then Escalade),
       4. a moderate example from the workbook,
       5. nothing: say so rather than force one (standing rule)."""
    pk = stories.pick(o.domain, o.primary_moment, prospect_text(o))
    ex = o.example or {}
    strong_ex = bool(ex) and ex.get("fit") == "strong"
    if pk.lead and pk.direct:
        mode = "story"
    elif strong_ex:
        mode = "example"
    elif pk.lead:
        mode = "story"
    elif ex:
        mode = "example"
    else:
        mode = "none"
    backup = pk.backup
    if mode == "example":
        # the workbook example leads; the deck's lead story becomes the Day 5 story
        backup = pk.lead or pk.backup
    elif mode == "story" and pk.backup is None:
        backup = None
    lead = pk.lead if mode == "story" else None
    return {"mode": mode, "lead": lead, "backup": backup, "example": ex if mode == "example" else {},
            "why": pk.why, "workbook_example": ex}


def new_item_day5(o: Opportunity) -> tuple[str, str]:
    """Day 5 when no second deck story exists. Returns (text, kind)."""
    ex = o.example
    if ex and ex.get("situation"):
        sit = ex["situation"].strip()
        t = f"One short story from our work that may be useful: {sit[0].lower() + sit[1:] if not sit[:2].isupper() else sit}"
        return t.rstrip(".") + ".", "case"
    for s in o.signals[1:]:
        if s.published and len(s.quote) < 220 and "dispute" not in s.flags and "dispute" not in o.flags:
            return f"I also noticed this from {s.publisher or 'a public report'}: “{s.quote}”", "second_signal"
    return "[ADD ONE LINE: a competitor's recent name or a relevant trend, with its source]", "placeholder"


def sign(sender: str) -> str:
    return f"Best regards,\n{sender}\nBrand Acumen"


def _ask(o: Opportunity, sel: dict) -> str:
    story = sel["lead"]
    if story is not None and story.key == "equate_kobalt":
        return "May I send you the whitepaper?"
    cta = config.FIRST_CTA[o.primary_moment]
    if "name_decided" in o.flags and o.entry_offer in config.ENTRY_OFFERS:
        cta = f"Would a {o.entry_offer} be a useful first step?"
    if already_cleared(o):
        cta = "Would a short naming sprint for the features and accessories be useful?"
    if leader_mode(o):
        cta = "Would a name health check be a useful first step?"
    return cta + (" I can send the full case study first." if sel["mode"] != "none" else "")


def _day0(o: Opportunity, sender: str, sel: dict) -> str:
    """Hook, bridge, proof, ask. Trimmed in a fixed order until it is under the word limit."""
    story = sel["lead"]
    bridge = story.sentence if story else (credential(o) if sel["mode"] == "example" else "")
    proof = story.proof if story else ""
    ask = _ask(o, sel)

    def assemble(use_proof: bool, use_send: bool) -> str:
        a = ask if use_send else ask.replace(" I can send the full case study first.", "")
        parts = [greeting(o), opener(o), bridge, proof if use_proof else "", a, sign(sender)]
        # bridge and proof read as one paragraph
        if bridge and use_proof and proof:
            parts[2:4] = [bridge + " " + proof]
        return "\n\n".join(p for p in parts if p)

    for use_proof, use_send in ((True, True), (False, True), (False, False)):
        body = assemble(use_proof, use_send)
        if lint.words(body) <= stories.MAX_WORDS:
            return body
    return body


def _day5(o: Opportunity, sender: str, sel: dict) -> tuple[str, str, str]:
    co = email_company(o)
    back = sel["backup"]
    if back is not None:
        item = back.sentence + (" " + back.proof if back.proof else "")
        lead_in = f"Following up on my note about {co}. Another one you might find relevant:"
        kind, used = "story", back.key
    else:
        item, kind = new_item_day5(o)
        lead_in = f"Following up on my note about {co}. I wanted to add one thing."
        used = ""
    body = "\n\n".join([greeting(o), lead_in, item, "If it is useful, I can share more. If not, no problem at all.", sign(sender)])
    return body, kind, used


def _day12(o: Opportunity, sender: str, sel: dict) -> str:
    keys = {s.key for s in (sel["lead"], sel["backup"]) if s}
    if "equate_kobalt" in keys:
        useful = ("This is my last note for now. In case it helps, here is Bill Smith's whitepaper, Branding the Unbranded: "
                  "[LINK the full Substack article, not the shortened LinkedIn link]. Happy to talk whenever it is useful.")
    else:
        useful = (f"This is my last note for now. In case it helps: [ADD ONE USEFUL ITEM: a relevant post by Bill Smith, or one observation "
                  f"about their category, with its source]. Happy to talk whenever it is useful.")
    parts = [greeting(o), useful]
    if DAY12_MODE == "entry_offer":
        offer = o.entry_offer if o.entry_offer in config.ENTRY_OFFERS else "name health check"
        parts.append(f"If you would like to start small, we could begin with a {offer}: {config.ENTRY_OFFERS[offer]}.")
    parts += ["If the timing is not right, just reply “no” and I will not follow up again.", sign(sender)]
    return "\n\n".join(parts)


def subject_for(o: Opportunity, sel: dict) -> str:
    if sel["lead"] is not None:
        return stories.story_subject(sel["lead"])
    if sel["mode"] == "example" and sel["example"]:
        ex = sel["example"]
        client = clean_client(ex.get("client", "")).split(" (")[0]
        return f"How we named {ex['name'].split(' (')[0]}" + (f" for {client}" if client else "")
    return f"{short_company(o)}: a note on naming"


def build(o: Opportunity, sender: str, start: date) -> list[dict]:
    sel = choose(o)
    sub = subject_for(o, sel)
    body0 = _day0(o, sender, sel)
    body5, kind5, used5 = _day5(o, sender, sel)
    body12 = _day12(o, sender, sel)
    lead_label = (sel["lead"].key if sel["lead"] else (sel["example"].get("name", "").split(" (")[0] if sel["example"] else ""))
    rows = [
        {"day": 0, "when": start, "subject": sub, "body": body0, "new_item": "", "story": lead_label},
        {"day": 5, "when": start + timedelta(days=5), "subject": "Re: " + sub, "body": body5, "new_item": kind5, "story": used5},
        {"day": 12, "when": start + timedelta(days=12), "subject": "Last note: " + sub, "body": body12, "new_item": "", "story": ""},
    ]
    for r in rows:
        r["lint"] = lint.lint(r["body"], subject=r["subject"], day=r["day"])
    return rows
