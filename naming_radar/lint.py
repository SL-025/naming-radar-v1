"""Automatic checks for an outreach email, from the two intern decks (2 Dec 2026) plus the Playbook.

These catch what a tired sender misses. They do not replace the human check: every name, number and date
still has to match the story slide or a source you opened. Each problem is (level, message):
  "fix"   = breaks a hard rule, change it before sending
  "check" = may be fine, look at it
"""
from __future__ import annotations

import re

from .stories import ALLOWED_PERCENTS, MAX_WORDS

# Words and phrases the decks tell you to cut (brochure and AI words), plus the Playbook's no-pressure rule.
BANNED_WORDS = [
    "hope this finds you well", "exciting", "innovative", "journey", "delve", "leverage", "unlock", "elevate",
    "transformative", "cutting-edge", "rapidly evolving", "full potential", "world-class", "game-changing",
    "revolutionary", "synergy", "act now", "unique opportunity", "guarantee",
    "pivotal", "white paper", "dispute", "use it or lose it",       # outreach rules, section 5 and the EOY no-pressure rule
]

FIRST_PERSON_BILL = re.compile(r"\bI\s+(?:named|created|coined|invented|built|designed|developed|came up with)\b", re.I)

# (pattern, level, message). The facts come from the "Check these before you quote them" slide.
FACT_TRAPS = [
    (re.compile(r"four[- ]syllable", re.I), "fix", "Escalade and Celestiq are three syllables. Do not repeat 'four syllables'."),
    (re.compile(r"\bCobalt\b"), "fix", "Lowe's brand is spelled Kobalt, with a K."),
    (re.compile(r"turns? 20|thirty years ago|30 years ago", re.I), "fix", "Say 'launched in 2004' (Baja Blast) or 'opened in 1995' (Blizzard Beach), not an age."),
    (re.compile(r"early 2000s|two decades", re.I), "fix", "Galaxy phones launched in 2009. Quote no year."),
    (re.compile(r"mid-1990s|mid 1990s", re.I), "check", "Activia: confirm the year with Bill before quoting one."),
    (re.compile(r"\$\s?100\s?billion|100 billion", re.I), "check", "Remicade: confirm the sales figure with Bill before quoting it."),
    (re.compile(r"\bValeant\b", re.I), "fix", "Never use Valeant in an introduction email. Only if William or Kim asks."),
    (re.compile(r"\b(?:pricing|price hike|biosimilar|lawsuit|recall|safety (?:issue|report|concern)s?)\b", re.I), "check",
     "Do not comment on a client's pricing, safety issues or lawsuits."),
    (re.compile(r"Galaxy[^.\n]{0,80}\b(?:19|20)\d\d\b"), "fix", "Galaxy: quote no year."),
    (re.compile(r"Sapphire[^.\n]{0,80}\b(?:19|20)\d\d\b"), "fix", "Sapphire: the post gives no launch year. Do not add one."),
    (re.compile(r"Flipz[^.\n]{0,60}\b(?:owned by|now (?:part|owned))", re.I), "check", "Flipz: check the current owner before naming one."),
]

CLAIM_WORDS = re.compile(r"\b(?:best(?! regards)|largest|leading|number one|first[- ]ever|first[- ]in[- ]class|the first (?!step|email|note|submission))\b|#1", re.I)


def words(text: str) -> int:
    return len(re.findall(r"\S+", text or ""))


def banned_in(text: str) -> list[str]:
    low = (text or "").lower()
    return [w for w in BANNED_WORDS if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", low)] + (["dash"] if re.search("[—–]", text or "") else [])


SIGNOFF = re.compile(r"\n\s*(?:With kind regards|Best regards|Kind regards|Regards),?\s*\n.*$", re.S)


def body_words(text: str) -> int:
    """Words in the body only: the 'Dear ...,' line and the sign-off are not counted (outreach rules, section 2)."""
    t = re.sub(r"^\s*(?:Dear|Hi|Hello)\b[^\n]*\n+", "", text or "")
    t = SIGNOFF.sub("", "\n" + t)
    return words(t)


def lint(body: str, *, subject: str = "", day: int = 0, eoy: bool = False) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    low = body.lower()
    n = body_words(body)
    if not eoy and n > MAX_WORDS:
        out.append(("fix", f"{n} words (body only). The rules say under {MAX_WORDS}. If you need more, it is a follow-up."))
    if not body.lstrip().startswith("Dear "):
        out.append(("fix", "Salutation must be 'Dear <First name>,'."))
    if not body.rstrip().endswith("With kind regards,\nBrand Acumen"):
        out.append(("fix", "Sign-off must be 'With kind regards,' then 'Brand Acumen'."))
    if day == 12:
        if not subject.startswith("Re: "):
            out.append(("fix", "The Day 12 subject starts with 'Re: '."))
        if "just reply “no”" not in body:
            out.append(("fix", "Day 12 needs the easy 'no' line as the last line."))
        if "This is my last note for now." not in body:
            out.append(("check", "Day 12 starts: 'This is my last note for now. One thing I noticed: ...'"))
    elif subject.startswith("Re: "):
        out.append(("fix", "'Re: ' belongs only on email 3 (Day 12)."))
    if day == 5 and "A second short" not in body:
        out.append(("check", "Day 5 starts 'A second short story, in case it is more useful.'"))
    for w in BANNED_WORDS:
        if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", low):
            out.append(("fix", f"Cut '{w}'. The decks say plain words, no flattery, no brochure language."))
    if FIRST_PERSON_BILL.search(body):
        out.append(("fix", "First person for Bill's work. Write 'our team named' or 'Bill Smith, who led the work', never 'I named'."))
    for pat, level, msg in FACT_TRAPS:
        if pat.search(body) or pat.search(subject or ""):
            out.append((level, msg))
    # numbers: only the firm's own figures may appear as percentages; BASF's are BASF's
    for pct in set(re.findall(r"\d+(?:\.\d+)?%", body)):
        if pct in ("11%", "23%"):
            if "BASF reported" not in body:
                out.append(("fix", f"{pct} is BASF's result. Write 'BASF reported', or leave it out."))
        elif pct not in ALLOWED_PERCENTS:
            out.append(("check", f"{pct}: not a Brand Acumen figure from the decks. Confirm it comes from a source you opened."))
    if "91%" in body and "89%" not in body:
        out.append(("check", "Quote the acceptance rates together, exactly as written: FDA 91%, EMA 89%, over the last five years."))
    if CLAIM_WORDS.search(body) and "our ad calls" not in low and "first submission" not in low:
        out.append(("check", "A 'first' or 'best' claim: quote it exactly as the source or case study words it, or take it out."))
    if "—" in body or "–" in body:
        out.append(("fix", "Remove dashes used as punctuation; write plain sentences."))
    if "@" in body:
        out.append(("fix", "No email address belongs in the body of the email."))
    if re.search(r"\[[^\]]+\]", body):
        out.append(("check", "Complete or remove every [bracketed placeholder] with something you have verified."))
    return out


def summarize(problems: list[tuple[str, str]]) -> str:
    if not problems:
        return "Automatic checks: all passed."
    return "Automatic checks:\n" + "\n".join(f"{lv.upper()}: {m}" for lv, m in problems)
