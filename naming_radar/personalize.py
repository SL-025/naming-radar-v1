"""Company-specific outreach with a free LLM, under the outreach rules' "AI may rearrange facts, never add one".

What the model is given: the company name, the verified fact bank (research.py) and the approved story sentences.
What it is NOT given: the contact's name, e-mail or anything private. What it may write: the hook, one tie-in
sentence, one Day 12 observation, a backup hook and three subject-line options. What it may NOT write: the story
bridge, the proof or the ask (those are copied word for word by emails.py).

Every sentence it returns passes `check_text` before use: each number, year, proper noun and quoted phrase must already
exist in the fact bank or the story text, a report must not be written as a company statement, and the usual banned
words, dashes and first-person claims are refused. A sentence that fails is dropped and the plain template wording is
used instead; the reason is recorded so the reviewer can see it."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from . import config, lint, llm as llm_mod, research
from .model import Opportunity

MONTHS = {"January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Brand", "Acumen",
          "Congratulations", "Our", "Bill", "Smith", "FDA", "EMA", "Q1", "Q2", "Q3", "Q4"}
STATEMENT_WORDS = re.compile(r"\b(?:announced|announces|confirmed|confirms|stated|states|said|says|revealed|reveals|declared)\b", re.I)
QUOTED = re.compile(r"[“\"]([^”\"]{3,})[”\"]")

SYSTEM = (
    "You help a naming agency (Brand Acumen, New York) write short, honest outreach emails. "
    "Use ONLY the numbered facts and the story text you are given. Never add a fact, number, date, name, title or quote "
    "that is not in them. If something is not in the facts, write \"unknown\". Plain words, no flattery, no exclamation marks. "
    "No em dashes or en dashes anywhere. Never use these words: exciting, innovative, journey, delve, leverage, unlock, elevate, "
    "pivotal, white paper, dispute, transformative, world-class. Never point out a naming problem; raise the naming question "
    "gently through the company's own news. A news outlet REPORTS; only a company press release or filing STATES. "
    "US spelling. The agency's work is always \"our team\", never \"I named\".")


@dataclass
class Personal:
    ai: dict = field(default_factory=dict)        # overrides for emails.build
    summary: list[dict] = field(default_factory=list)     # up to 5 bullets: {"text", "fact"}
    subjects: list[str] = field(default_factory=list)     # up to 3 checked subject-line options
    critique: list[str] = field(default_factory=list)     # skeptical-reader problems (advisory)
    provider: str = ""
    notes: list[str] = field(default_factory=list)        # why a field fell back to the template


def _nums(s: str) -> set[str]:
    return {re.sub(r"[,.]+$", "", n).replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}


def check_text(text: str, corpus: str, *, facts_tier: set[str] | None = None, max_words: int = 45,
               company: str = "") -> str | None:
    """None if the sentence is safe to use; otherwise the reason it was refused."""
    t = (text or "").strip()
    if not t or t.lower() in ("unknown", "none", "n/a"):
        return "empty"
    if len(t.split()) > max_words:
        return f"longer than {max_words} words"
    if "—" in t or "–" in t:
        return "contains a dash"
    low = t.lower()
    for w in lint.BANNED_WORDS + llm_mod.FORBIDDEN:
        if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", low):
            return f"contains '{w}'"
    if re.search(r"\bI\s+(?:named|created|coined|built|designed)\b", t):
        return "first person for the agency's work"
    if "@" in t or "http" in low:
        return "contains an address or link"
    cl = (corpus + " " + company).lower()
    cnorm = re.sub(r"[“”]", '"', corpus.lower())
    for q in QUOTED.findall(t):
        if re.sub(r"\s+", " ", q.lower().strip(" .,")) not in re.sub(r"\s+", " ", cnorm):
            return f"quoted words not found in a source: “{q[:40]}”"
    cn = _nums(corpus + " " + company)
    for n in _nums(t):
        if n not in cn:
            return f"number or year not in the sources: {n}"
    outside = QUOTED.sub("", t)
    if facts_tier is not None and facts_tier and not (facts_tier & {"wire", "primary"}) and STATEMENT_WORDS.search(outside):
        return "writes a news report as a company statement"
    # proper nouns: capitalised words that do not start a sentence must already appear in the sources
    for m in re.finditer(r"(?<![.!?“\"]\s)(?<!^)\b([A-Z][\w&\-]{2,})\b", outside):
        w = m.group(1)
        if w in MONTHS or w.lower() in cl:
            continue
        return f"name not in the sources: {w}"
    return None


def _fact_lines(facts: list[research.Fact]) -> str:
    return "\n".join(f"F{f.id} [{f.publisher or 'source'}, {f.when()}, {'company statement' if f.statement else 'news report'}] {f.text}"
                     for f in facts)


def personalize(o: Opportunity, brief: research.Brief, sel: dict, client: llm_mod.LLM, today: date, *,
                backup: bool = False) -> Personal:
    out = Personal()
    facts = brief.facts[:8]
    if not facts:
        out.notes.append("No verified facts to work from: the plain template is used.")
        return out
    mom = config.MOMENTS[o.primary_moment]
    stories_txt = []
    for label, st in (("STORY A", sel.get("lead")), ("STORY B", sel.get("backup"))):
        if st is not None:
            stories_txt.append(f"{label} ({st.display}): {st.sentence} {st.proof}".strip())
    if not stories_txt and sel.get("example"):
        stories_txt.append(f"STORY A: {sel['example'].get('sentence', '')}")
    corpus = " ".join([brief.corpus(), " ".join(stories_txt), brief.company])
    user = (f"Company: {brief.company}\nNaming moment: {mom['label']}\nToday: {today.isoformat()}\n\nFACTS (the only things you may state about the company):\n"
            f"{_fact_lines(facts)}\n\n" + ("\n".join(stories_txt) + "\n\n" if stories_txt else "") +
            "Return JSON with these keys:\n"
            "  summary: up to 5 items {\"text\": what they are launching or changing, when, anything about names or brands, \"fact\": the F number, or \"unknown\"}\n"
            "  hook: one or two sentences, max 40 words, about THEM, built from one or two facts. You may quote a fact word for word in “curly quotes”. No story.\n"
            "  hook_fact: list of F numbers used\n"
            "  backup_hook: a DIFFERENT hook from a DIFFERENT fact, or \"\" if there is no second fact\n"
            "  tie: ONE sentence, max 25 words, linking STORY B to the company's news without adding facts (\"\" if there is no STORY B)\n"
            "  observation: ONE sentence, max 30 words, a checked observation about their news for a short last note, different from the hook\n"
            "  backup_observation: another one, different again, or \"\"\n"
            "  subjects: three subject lines, each starting \"How we named\" and naming a client brand from the stories (\"\" list if no story)")
    data = client.ask_json(user, system=SYSTEM, temperature=0.3, max_tokens=1100)
    out.provider = client.label()
    if not data:
        out.notes.append("The free model did not answer (" + "; ".join(client.notes[-2:]) + "): the plain template is used.")
        return out
    tiers = {f.tier for f in facts}

    def take(key: str, ai_key: str, max_words: int) -> None:
        v = data.get(key)
        if not isinstance(v, str) or not v.strip():
            return
        why = check_text(v, corpus, facts_tier=tiers, max_words=max_words, company=brief.company)
        if why:
            out.notes.append(f"{key} dropped ({why}): the template wording is used.")
        else:
            out.ai[ai_key] = v.strip()

    take("hook", "hook", 45)
    take("backup_hook", "backup_hook", 45)
    take("tie", "tie", 30)
    take("observation", "observation", 35)
    take("backup_observation", "backup_observation", 35)
    # the backup's second story gets its own tie only if the model wrote one; reuse the same checked sentence otherwise
    for b in (data.get("summary") or [])[:5]:
        if isinstance(b, dict) and isinstance(b.get("text"), str):
            why = check_text(b["text"], corpus, facts_tier=tiers, max_words=40, company=brief.company)
            if not why:
                out.summary.append({"text": b["text"].strip(), "fact": b.get("fact", "unknown")})
    allowed_subjects = []
    for sj in (data.get("subjects") or [])[:3]:
        if isinstance(sj, str) and sj.startswith("How we named ") and not check_text(sj, corpus, max_words=14, company=brief.company):
            allowed_subjects.append(sj.strip())
    out.subjects = allowed_subjects
    return out


def critique(body: str, client: llm_mod.LLM) -> list[str]:
    """Prompt 3 of the Outreach Guide: a skeptical, busy executive. Lists problems; never rewrites."""
    data = client.ask_json(
        "Act as a busy executive who gets 40 sales emails a day. Read the email below. Do not rewrite it. "
        "Return JSON: {\"stop_reading\": the sentence that would make you stop reading, \"generic\": [lines that could go to any company], "
        "\"unsupported\": [claims with no support], \"ask_small_and_clear\": true or false, \"note\": one sentence}.\n\n" + body,
        system="You are a skeptical reader. Be brief and specific.", temperature=0.2, max_tokens=500)
    if not data:
        return []
    out = []
    if data.get("stop_reading"):
        out.append(f"Would stop reading at: {str(data['stop_reading'])[:200]}")
    for g in (data.get("generic") or [])[:3]:
        out.append(f"Could go to any company: {str(g)[:160]}")
    for u in (data.get("unsupported") or [])[:3]:
        out.append(f"Unsupported: {str(u)[:160]}")
    if data.get("ask_small_and_clear") is False:
        out.append("The ask is not small and clear.")
    return out
