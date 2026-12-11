"""AI triage of surviving candidates (optional, `--ai`). A free LLM re-reads the verbatim quotes the rules found and answers
three narrow questions: is this company in the industry asked for, is the name already chosen, and what is the company called.

The model can only DEMOTE or TIDY, never promote or invent:
  * a candidate is set aside only if the model points to a phrase that appears WORD FOR WORD in the quotes. A reason with no
    matching phrase is ignored, so a model that guesses cannot remove a real lead;
  * a suggested company name is used only if it appears in the quotes;
  * everything it removes goes to the Screened out sheet with its reason, so a person can overrule it."""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import llm as llm_mod
from .extract import norm
from .model import Opportunity

SYSTEM = ("You screen news items for a naming agency. Use ONLY the quotes given. Never add facts. Answer in the JSON format requested. "
          "If the quotes do not settle a question, answer \"unclear\".")


@dataclass
class Triage:
    industry_fit: str = "unclear"       # yes | no | unclear
    name_status: str = "unclear"        # open | chosen | unclear
    company: str = ""
    reason: str = ""
    evidence: str = ""                  # phrase copied from the quotes
    valid: bool = False                 # the evidence was found word for word in the quotes
    drop: bool = False

    def line(self) -> str:
        return f"industry fit {self.industry_fit}, name {self.name_status}. {self.reason}" + (f" Evidence: “{self.evidence}”" if self.evidence else "")


def _corpus(o: Opportunity) -> str:
    return " ".join(s.quote for s in o.signals)


def judge(o: Opportunity, industry: str, client) -> Triage | None:
    quotes = "\n".join(f"- “{s.quote}” ({s.publisher or 'source'}, {s.published.date().isoformat() if s.published else 'no date'})" for s in o.signals[:5])
    data = client.ask_json(
        f"Industry asked for: {industry}\nCompany as guessed from a headline: {o.company}\nQuotes:\n{quotes}\n\n"
        "Return JSON: {\"industry_fit\": \"yes\"|\"no\"|\"unclear\" (is the company that would need a name in this industry?), "
        "\"name_status\": \"open\"|\"chosen\"|\"unclear\" (is the new name already announced or launched?), "
        "\"company\": the company's name exactly as written in the quotes (\"\" if unclear), "
        "\"reason\": one short sentence, \"evidence\": a phrase of at most 12 words copied exactly from the quotes that supports your answer}",
        system=SYSTEM, temperature=0.1, max_tokens=300)
    if not data:
        return None
    t = Triage(reason=str(data.get("reason", ""))[:240])
    for key, ok in (("industry_fit", ("yes", "no", "unclear")), ("name_status", ("open", "chosen", "unclear"))):
        v = str(data.get(key, "unclear")).strip().lower()
        setattr(t, key, v if v in ok else "unclear")
    corp = norm(_corpus(o))
    ev = str(data.get("evidence", "")).strip().strip("“”\"")
    t.valid = bool(ev) and len(ev.split()) <= 20 and norm(ev) in corp
    t.evidence = ev if t.valid else ""
    co = str(data.get("company", "")).strip().strip("“”\"")
    if 2 <= len(co) <= 60 and norm(co) in corp and not re.search(r"\b(?:to|will|new|says)\b$", co, re.I):
        t.company = co
    t.drop = t.valid and (t.industry_fit == "no" or t.name_status == "chosen")
    return t


def apply(o: Opportunity, t: Triage, provider: str) -> str | None:
    """Record the verdict on the row. Returns a screen-out reason when the candidate should be set aside, else None."""
    if t.company and o.company_conf != "high" and norm(t.company) != norm(o.company):
        o.checks["Company name (AI)"] = ("check", f"Guessed “{o.company}” from a headline; the quotes name “{t.company}”. Confirm on the company site.")
        o.company, o.company_conf = t.company, "medium"
    if t.drop:
        why = "Name chosen" if t.name_status == "chosen" else "Not in this industry"
        return f"{why} (AI triage, {provider}): {t.reason} Evidence: “{t.evidence}”"
    st = "pass" if (t.valid and t.industry_fit == "yes" and t.name_status == "open") else "check"
    o.checks["AI triage"] = (st, t.line() + " (a free model's reading: confirm in the source)")
    return None


def run(opps: list[Opportunity], industry: str, client, *, max_rows: int = 30) -> tuple[list[Opportunity], list[tuple[Opportunity, str]], list[str]]:
    """Triage the strongest rows. Returns (kept, [(set-aside row, reason)], notes)."""
    kept, out, notes = [], [], []
    done = misses = 0
    for o in opps:
        if o.call == "Research only" or done >= max_rows:
            kept.append(o)
            continue
        if misses >= 3:            # the model keeps failing: stop waiting on it (each try can take a minute) and keep the rest as they are
            kept.append(o)
            continue
        done += 1
        t = judge(o, industry, client)
        if t is None:
            misses += 1
            notes.append(f"AI triage skipped for {o.company}: the model did not answer ({'; '.join(getattr(client, 'notes', [])[-1:]) or 'no reason given'})")
            if misses >= 3:
                notes.append("AI triage stopped after 3 failed tries in a row; the remaining rows were not triaged (nothing was set aside).")
            kept.append(o)
            continue
        misses = 0
        why = apply(o, t, client.label())
        if why:
            out.append((o, why))
        else:
            kept.append(o)
    return kept, out, notes
