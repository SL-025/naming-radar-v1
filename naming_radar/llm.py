"""OPTIONAL wording helper. Off by default; the drafts work without it.

Providers (both free): a local Ollama server (http://localhost:11434) or a free Gemini key
(GEMINI_API_KEY). UNTESTED in this build. The guard below is tested: a rewritten email is accepted
only if every number, URL, capitalised name and the past-example name from the template survive,
and no forbidden phrase was added. Otherwise the plain template is used."""
from __future__ import annotations

import os
import re

import requests

FORBIDDEN = ["naming problem", "bad name", "your name is", "guarantee", "unique opportunity", "act now",
             "revolutionary", "game-changing", "synergy"]


def facts(text: str) -> set[str]:
    nums = set(re.findall(r"\b\d[\d,.]*\b", text))
    urls = set(re.findall(r"https?://\S+", text))
    caps = set(re.findall(r"\b[A-Z][a-zA-Z0-9]{2,}\b", text))
    return nums | urls | caps


def guard(original: str, rewritten: str) -> bool:
    if any(f in rewritten.lower() for f in FORBIDDEN):
        return False
    missing = facts(original) - facts(rewritten)
    # ignore sentence-initial common words: only demand names/numbers that are not plain words
    common = {"Hello", "Dear", "Thank", "Best", "Kind", "Regards", "Would", "Could", "Please", "The", "This", "That",
              "With", "Our", "Your", "When", "Over", "Here", "Not", "Both", "Many", "One", "Two", "Day"}
    missing = {m for m in missing if m not in common}
    return not missing and len(rewritten) < 1.6 * len(original) + 80


def _ask(prompt: str) -> str | None:
    if os.environ.get("OLLAMA_MODEL"):
        r = requests.post(os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate"),
                          json={"model": os.environ["OLLAMA_MODEL"], "prompt": prompt, "stream": False}, timeout=120)
        return r.json().get("response") if r.ok else None
    if os.environ.get("GEMINI_API_KEY"):
        model = os.environ.get("GEMINI_MODEL", "gemini-1.5-flash")
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                          params={"key": os.environ["GEMINI_API_KEY"]},
                          json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=60)
        if r.ok:
            try:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            except (KeyError, IndexError):
                return None
    return None


def enabled() -> bool:
    return bool(os.environ.get("OLLAMA_MODEL") or os.environ.get("GEMINI_API_KEY"))


def polish(email_body: str, ask=_ask) -> str:
    """Return a lightly smoothed email, or the original if anything looks off."""
    prompt = ("Smooth the wording of this outreach email so it reads naturally. Keep every fact, name, number and "
              "link exactly. Do not add claims, do not point out any naming problem, keep it about the same length. "
              "Return only the email text.\n\n" + email_body)
    try:
        out = ask(prompt)
    except Exception:  # noqa: BLE001
        return email_body
    return out.strip() if out and guard(email_body, out) else email_body
