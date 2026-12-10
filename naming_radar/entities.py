"""Rule-based company/product guessing. No NLP library, no LLM.
It is deliberately conservative: when unsure it says so, and the Excel marks the row
"company name: confirm" so a human fixes it before approval."""
from __future__ import annotations

import re

TOKEN = r"[A-Z][\w&'\-\.]*"
CONNECT = r"(?:\s+(?:of|and|&|de|la|for)\s+|\s+)"
ORG = rf"{TOKEN}(?:{CONNECT}{TOKEN}){{0,4}}"
SUFFIX = r"(?:Inc\.?|Corp\.?|Corporation|Ltd\.?|LLC|PLC|plc|AG|SE|NV|N\.V\.|SA|GmbH|Co\.?|Company|Holdings|Group|Technologies|Therapeutics|Pharmaceuticals|Pharma|Biosciences|Health|Motors|Systems|Labs)"

STOP_ORGS = {
    "fda", "sec", "u.s.", "us", "uk", "eu", "ceo", "cfo", "cmo", "ai", "nasdaq", "nyse", "the", "reuters",
    "bloomberg", "report", "exclusive", "update", "breaking", "new", "why", "how", "what", "after",
    "usa", "europe", "asia", "china", "india", "japan", "wall street", "the new", "inc", "corp",
}

DEAL = re.compile(
    rf"^(?P<a>{ORG})\s+(?:to acquire|agrees? to acquire|will acquire|acquires|has acquired|to buy|buys|"
    rf"to merge with|merges with|completes? (?:its |the )?acquisition of|to combine with)\s+(?P<b>{ORG})")
SUBJ = re.compile(
    rf"^(?P<a>{ORG})\s+(?:announces?|unveils?|launches?|to launch|plans?|will|sets?|to unveil|to spin off|to separate|"
    rf"files?|sues?|sued|appoints?|names?|hires?|expands?|enters?|rebrands?|renames?|confirms?|reveals?|"
    rf"completes?|is|are|has|have|says?|gets?|wins?|receives?|accepts?|submits?|plans|begins?|starts?|initiates?|advances?|"
    rf"enrolls?|reports?|secures?|closes?|raises?|opens?|signs?|picks?|weighs?|explores?|eyes?|moves?|agrees?|forms?)\b")
OBJ_SUED = re.compile(rf"\b(?P<a>{ORG})\s+(?:sued|sues|files? (?:a )?(?:lawsuit|suit) against)\s+(?P<b>{ORG})")


TRAILING_VERBS = {"to", "sell", "sells", "buy", "buys", "acquire", "acquires", "launch", "launches", "names", "appoints", "raises", "plans",
                  "opens", "will", "set", "moves", "eyes", "weighs", "wins", "gets", "says", "unveils", "announces", "completes", "signs",
                  "expands", "enters", "cuts", "adds", "hires", "picks", "for", "of", "and", "in", "on", "at", "with", "a", "an", "the"}


HEADLINE_VERBS = {"to", "announces", "unveils", "launches", "plans", "sets", "files", "sues", "sued", "appoints", "names", "hires", "expands",
                  "enters", "rebrands", "renames", "confirms", "reveals", "completes", "says", "gets", "wins", "receives", "accepts",
                  "submits", "begins", "starts", "initiates", "advances", "enrolls", "reports", "secures", "closes", "raises", "opens",
                  "signs", "picks", "weighs", "explores", "eyes", "moves", "agrees", "forms", "sells", "buys", "acquires", "completes",
                  "introduces", "debuts", "adds", "cuts", "taps", "lands", "partners", "invests", "teams", "joins", "clears", "approves"}


def clean_org(s: str) -> str:
    """Tidy a company name taken from a headline. Headline case makes verbs look like names ("Chiron To Sell"), so trailing
    verbs and prepositions are dropped."""
    s = re.sub(r"\s+", " ", s).strip(" ,.;:-–—")
    s = re.sub(r"\b(?:'s|’s)$", "", s)
    words = s.split()
    for i in range(1, len(words)):                      # cut at the first verb: "Stryker Expands Into Robotics" -> "Stryker"
        if words[i].lower() in HEADLINE_VERBS:
            words = words[:i]
            break
    while len(words) > 1 and words[-1].lower().strip(".,") in TRAILING_VERBS:
        words.pop()
    return " ".join(words)


def valid_org(s: str) -> bool:
    s = clean_org(s)
    if not s or s.lower() in STOP_ORGS:
        return False
    return not all(w.lower() in STOP_ORGS for w in s.split())


def guess_company(title: str, sentence: str = "") -> tuple[str, str, str]:
    """Return (company_display, role_in_story, confidence).
    role_in_story is 'deal', 'subject' or 'fallback'. confidence is 'medium' or 'low'."""
    for text in (title, sentence):
        if not text:
            continue
        m = DEAL.match(text.strip())
        if m and valid_org(m.group("a")) and valid_org(m.group("b")):
            return f"{clean_org(m.group('a'))} + {clean_org(m.group('b'))}", "deal", "medium"
        m = SUBJ.match(text.strip())
        if m and valid_org(m.group("a")):
            return clean_org(m.group("a")), "subject", "medium"
        m = OBJ_SUED.search(text)
        if m and valid_org(m.group("a")) and valid_org(m.group("b")):
            return f"{clean_org(m.group('a'))} / {clean_org(m.group('b'))}", "deal", "low"
    # fallback: first ORG-like run that is not a stopword
    for m in re.finditer(ORG, title):
        if valid_org(m.group(0)) and len(m.group(0)) > 2:
            return clean_org(m.group(0)), "fallback", "low"
    return "", "fallback", "low"


def company_key(name: str) -> str:
    """Normalise for grouping: 'Acme Corp.' and 'ACME' are the same company."""
    s = name.lower()
    s = re.sub(rf"\b{SUFFIX.lower()}\b", " ", s)
    s = re.sub(r"[^a-z0-9 +/]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


PRODUCT_RE = [
    re.compile(r"\b([A-Z]{2,5}-\d{2,5}[A-Za-z]?)\b"),
    re.compile(r"[“\"]([A-Z][\w\- ]{2,40})[”\"]"),
    re.compile(rf"\b(?:called|named|dubbed|codenamed|code-named|code named)\s+([A-Z][\w\-]+(?:\s[A-Z][\w\-]+)?)"),
    re.compile(r"\b(?:new|upcoming)\s+(?:[a-z\-]+\s){0,2}((?:[A-Z][\w\-]+)(?:\s[A-Z0-9][\w\-]*){0,2})\s+(?:phone|model|platform|device|drug|therapy|line|app|service|SUV|sedan|EV)"),
]


def guess_product(sentence: str) -> str:
    for rx in PRODUCT_RE:
        m = rx.search(sentence)
        if m:
            return m.group(1).strip()
    return ""
