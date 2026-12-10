"""Outreach emails, built from the Outreach_Draft_Rules (File 2). No LLM is needed; `personalize.py` can supply
better-worded hooks and every one of them is fact-checked against the research bank before it is used.

The email, in four moves, under 120 words (body only, counted in code):
  1 Hook    one or two sentences about THEM from a verified source. No real hook: open with the case study.
  2 Bridge  one Brand Acumen story: the client, then how the name works, in one sentence (stories.py, word for word)
  3 Proof   one fact copied from the story
  4 Ask     one small ask, then stop
Sequence: Day 0, Day 5 (a DIFFERENT second story), Day 12 ("Re: ..." with an easy "no"). Then stop.
Backup: a different person, a different lead story and a different hook, sent only after the primary sequence ends.
EOY ("End Of Year Outreach"): every email carries a budget message and the 120-word limit does not apply."""
from __future__ import annotations

import re
from datetime import date, timedelta

from . import config, lint, research, schedule, stories
from .model import Opportunity

TOPIC = {"forced_rename": "next steps", "spin_off": "separation", "merger_acquisition": "combination",
         "drug_approval": "launch preparation", "new_product_launch": "launch", "line_extension": "expansion",
         "new_company": "launch", "rebrand": "new direction", "market_entry": "market entry",
         "portfolio_cleanup": "portfolio work"}

SIGN = "With kind regards,\nBrand Acumen"
SEND_AFTER_DAYS = config.CADENCE_DAYS          # (0, 5, 12)
ASK_DAY0_TAIL = "I can send the full case study first. If it is not relevant, a one-line reply is enough."
ASK_BACKUP_TAIL = "I can send the full case study first. If it is not relevant, or someone else owns this, a one-line reply is enough."
ASK_DAY5 = "I can send the one-page case study if useful."
NO_LINE = "If the timing is not right, just reply “no” and I will not follow up again."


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


def greeting(o: Opportunity, *, backup: bool = False) -> str:
    f = "" if backup else first_name(o)
    return f"Dear {f}," if f else "Dear [NAME TO CONFIRM],"


def leader_mode(o: Opportunity) -> bool:
    n = o.contact.name.strip().lower()
    return bool(n) and any("new_leader" in s.flags and n in s.quote.lower() for s in o.signals)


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
    what = re.sub(r"\s*\([^)]*\)", "", what).strip().rstrip(".")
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
       5. nothing: say so rather than force one (standing rule: "nothing fit")."""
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
        backup = pk.lead or pk.backup
    elif mode == "story" and pk.backup is None:
        backup = None
    lead = pk.lead if mode == "story" else None
    return {"mode": mode, "lead": lead, "backup": backup, "example": ex if mode == "example" else {},
            "why": pk.why, "workbook_example": ex}


def new_item_day5(o: Opportunity, hooks: list) -> tuple[str, str]:
    """Day 5 when no second deck story exists. Returns (text, kind)."""
    ex = o.example
    if ex and ex.get("situation"):
        sit = ex["situation"].strip()
        t = f"One short story from our work that may be useful: {sit[0].lower() + sit[1:] if not sit[:2].isupper() else sit}"
        return t.rstrip(".") + ".", "case"
    if len(hooks) > 1:
        return "One more thing I noticed: " + (research.observation_from_fact(hooks[1][0]) or hooks[1][1]), "second_fact"
    return "[ADD ONE LINE: a competitor's recent name or a relevant trend, with its source]", "placeholder"


# ----------------------------------------------------------------------------- hooks
def hooks_for(o: Opportunity, brief: research.Brief | None, today: date) -> list[tuple[research.Fact, str]]:
    """[(fact, hook sentence)], best first. Only facts that fit in one short sentence become hooks."""
    facts = brief.facts if brief and brief.facts else research.from_signals(o)
    out = []
    for f in research.rank(facts, today):
        h = research.hook_from_fact(f)
        if not h or "dispute" in o.flags or lint.banned_in(h):
            continue            # a quote with a banned word ("pivotal", "dispute", ...) is never used in an email
        out.append((f, h))
    return out


# ----------------------------------------------------------------------------- End Of Year messages
def eoy_lines(day: int, *, today: date, when: date, tailor: str = "") -> str:
    """Budget message for one email of the sequence, worded differently each time (outreach rules, section 10)."""
    yr, nxt = today.year, today.year + 1
    new_year = when.year > yr
    if day == 0:
        t = (f"With {nxt} budgets taking shape, Brand Acumen can start projects immediately and deliver within accelerated timelines, "
             f"backed by over 35 years of experience. A brief conversation in January, no hard sell, is all I would suggest."
             if new_year else
             f"As {yr} draws to a close, there is still time to put remaining marketing and branding budget toward work that will drive value in {nxt}. "
             f"Brand Acumen can start projects immediately and deliver within accelerated timelines, backed by over 35 years of experience. "
             f"A brief conversation before year-end, no hard sell, is all I would suggest.")
    elif day == 5:
        t = ("Here is what can be done quickly: distinctive product, service and corporate names, brand positioning and portfolio architecture, "
             "and market research that informs the decision. The team can mobilize fast, so you could enter Q1 with meaningful work already underway.")
    else:
        t = (f"If any {nxt} budget is still open, a short conversation is all it takes. No hard sell."
             if new_year else f"If any {yr} budget is still open, a short conversation is all it takes. No hard sell.")
    return (t + (" " + tailor if tailor else "")).strip()


def eoy_tailor(brief: research.Brief | None, co: str) -> str:
    """One tailoring line, only from a verified fact that names a date or event (never an invented budget figure)."""
    if not brief:
        return ""
    rx = re.compile(r"\b(?:investor day|capital markets day|fiscal year|expected to close|first quarter|second quarter|third quarter|fourth quarter|Q[1-4])\b", re.I)
    for f in brief.facts:
        m = rx.search(f.text)
        if m:
            return f"I noticed the news mentions {m.group(0).lower() if m.group(0)[0].isupper() and len(m.group(0)) > 2 else m.group(0)}, so the timing may already be on your calendar."
    return ""


# ----------------------------------------------------------------------------- the asks
def _ask(o: Opportunity, sel: dict, *, backup: bool = False, short: bool = False) -> str:
    story = sel["lead"]
    if story is not None and story.key == "equate_kobalt":
        return "May I send you the whitepaper?"
    offer = o.entry_offer if o.entry_offer in config.ENTRY_OFFERS else "name health check"
    if already_cleared(o):
        q = "Would a short naming sprint for the features and accessories be useful?"
    elif leader_mode(o):
        q = "Would a name health check be a useful first step?"
    else:
        q = f"Would a {offer} be a useful first step?"
    if sel["mode"] == "none":
        return q + " If it is not relevant, a one-line reply is enough."
    tail = ASK_BACKUP_TAIL if backup else ASK_DAY0_TAIL
    if short:
        tail = "I can send the full case study first."
    return f"{q} {tail}"


def _join(*paras: str) -> str:
    return "\n\n".join(p for p in paras if p)


def _day0(o: Opportunity, sel: dict, hooks: list, *, hook_idx: int, override: str | None, backup: bool,
          story=None, eoy: str = "") -> tuple[str, str]:
    """Returns (body, hook_label). Trimmed in a fixed order until the body is under the word limit."""
    story = story if story is not None else sel["lead"]
    bridge = story.sentence if story else (credential(o) if sel["mode"] == "example" else "")
    proof = story.proof if story else ""
    hook = override or (hooks[hook_idx][1] if len(hooks) > hook_idx else "")
    label = f"F{hooks[hook_idx][0].id}" if (not override and len(hooks) > hook_idx) else ("AI" if override else "none")
    greet = greeting(o, backup=backup)

    def assemble(h: str, use_proof: bool, ask: str) -> str:
        story_p = (bridge + (" " + proof if (use_proof and proof) else "")).strip()
        return _join(greet, h, story_p, eoy, ask, SIGN)

    if eoy:   # EOY: the 120-word limit does not apply
        return assemble(hook, True, _ask(o, sel, backup=backup)), label
    tries = [(hook, True, _ask(o, sel, backup=backup)), (hook, False, _ask(o, sel, backup=backup)),
             (hook, False, _ask(o, sel, backup=backup, short=True)), ("", True, _ask(o, sel, backup=backup, short=True)),
             ("", False, _ask(o, sel, backup=backup, short=True))]
    body = ""
    for h, use_proof, ask in tries:
        body = assemble(h, use_proof, ask)
        if lint.body_words(body) <= stories.MAX_WORDS:
            return body, (label if h else "none")
    return body, ("none" if not tries[-1][0] else label)


def _day5(o: Opportunity, sel: dict, hooks: list, *, story2, tie: str | None, backup: bool, eoy: str = "") -> tuple[str, str, str, str]:
    """(body, new_item_kind, story key used, subject)."""
    co = email_company(o)
    greet = greeting(o, backup=backup)
    if story2 is not None:
        item = story2.sentence + (" " + story2.proof if story2.proof else "")
        tie = tie or f"It may bear on the {TOPIC.get(o.primary_moment, 'moment')} ahead for {co}."
        body = _join(greet, "A second short story, in case it is more useful.", item, tie, eoy, ASK_DAY5, SIGN)
        return body, "story", story2.key, stories.story_subject(story2)
    item, kind = new_item_day5(o, hooks)
    lead_in = "A second short story, in case it is more useful." if kind == "case" else "A second short note, in case it is more useful."
    body = _join(greet, lead_in, item.replace("One short story from our work that may be useful: ", "") if kind == "case" else item, eoy,
                 ASK_DAY5 if kind == "case" else "I can send more if useful.", SIGN)
    return body, kind, "", ""


def _day12(o: Opportunity, sel: dict, hooks: list, *, observation: str | None, backup: bool, hook_idx: int, eoy: str = "") -> str:
    obs = observation
    if not obs and len(hooks) > hook_idx:
        obs = research.observation_from_fact(hooks[hook_idx][0]) or hooks[hook_idx][1]
    if not obs:
        obs = "[ADD ONE CHECKED OBSERVATION about their category or news, with its source]"
    obs = obs if obs[-1] in '.!?”"' else obs + "."
    keys = {s.key for s in (sel["lead"], sel["backup"]) if s}
    if "equate_kobalt" in keys:
        useful = ("This is my last note for now. In case it helps, here is Bill Smith's whitepaper, Branding the Unbranded: "
                  "[LINK the full Substack article, not the shortened LinkedIn link]. Happy to talk whenever it is useful.")
    else:
        useful = f"This is my last note for now. One thing I noticed: {obs} Happy to talk whenever it is useful."
    return _join(greeting(o, backup=backup), useful, eoy, NO_LINE, SIGN)


def subject_for(o: Opportunity, sel: dict) -> str:
    if sel["lead"] is not None:
        return stories.story_subject(sel["lead"])
    if sel["mode"] == "example" and sel["example"]:
        ex = sel["example"]
        client = clean_client(ex.get("client", "")).split(" (")[0]
        return f"How we named {ex['name'].split(' (')[0]}" + (f" for {client}" if client else "")
    return f"{short_company(o)}: a note on naming"


def build(o: Opportunity, sender: str, start: date, *, brief: research.Brief | None = None, ai: dict | None = None,
          eoy: bool = False, backup: bool = False, today: date | None = None) -> list[dict]:
    """Three emails: Day 0, Day 5, Day 12. `sender` is accepted for compatibility: emails are signed 'Brand Acumen'
    (the sender adds their own name when sending). `ai` carries optional fact-checked wording from personalize.py."""
    today = today or date.today()
    ai = ai or {}
    sel = choose(o)
    hooks = hooks_for(o, brief, today)
    hook_idx = 1 if backup else 0
    # a different story from the primary: the backup leads with the primary's second story and uses the primary's lead on Day 5
    if backup:
        lead = sel["backup"]
        second = sel["lead"] if lead is not None else None
    else:
        lead, second = sel["lead"], sel["backup"]
    sel2 = dict(sel)
    sel2["lead"] = lead
    if backup:
        if lead is not None:
            sel2["mode"], sel2["example"] = "story", {}
        elif sel["workbook_example"] and sel["mode"] != "example":
            sel2["mode"], sel2["example"] = "example", sel["workbook_example"]
        else:
            sel2["mode"], sel2["example"] = "none", {}
    d0 = start
    dates = [d0 + timedelta(days=n) for n in SEND_AFTER_DAYS]
    tailor = eoy_tailor(brief, email_company(o)) if eoy else ""
    e0 = eoy_lines(0, today=today, when=dates[0], tailor=tailor) if eoy else ""
    e5 = eoy_lines(5, today=today, when=dates[1]) if eoy else ""
    e12 = eoy_lines(12, today=today, when=dates[2]) if eoy else ""
    key_h = "backup_hook" if backup else "hook"
    key_o = "backup_observation" if backup else "observation"
    body0, hook_label = _day0(o, sel2, hooks, hook_idx=hook_idx, override=ai.get(key_h), backup=backup, story=lead, eoy=e0)
    body5, kind5, used5, subj5 = _day5(o, sel2, hooks, story2=second, tie=ai.get("tie_backup" if backup else "tie"), backup=backup, eoy=e5)
    body12 = _day12(o, sel2, hooks, observation=ai.get(key_o), backup=backup, hook_idx=hook_idx + 1, eoy=e12)
    sub = ai.get("subject_backup" if backup else "subject") or subject_for(o, sel2)
    lead_label = (lead.key if lead else (sel2["example"].get("name", "").split(" (")[0] if sel2["example"] else ""))
    rows = [
        {"day": 0, "when": dates[0], "subject": sub, "body": body0, "new_item": "", "story": lead_label, "hook": hook_label},
        {"day": 5, "when": dates[1], "subject": subj5 or sub, "body": body5, "new_item": kind5, "story": used5, "hook": ""},
        {"day": 12, "when": dates[2], "subject": "Re: " + sub, "body": body12, "new_item": "", "story": "", "hook": ""},
    ]
    for r in rows:
        r["words"] = lint.body_words(r["body"])
        r["lint"] = lint.lint(r["body"], subject=r["subject"], day=r["day"], eoy=eoy)
        r["holiday"] = schedule.holiday_week(r["when"])
    return rows
