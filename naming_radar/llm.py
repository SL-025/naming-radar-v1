"""Free LLM access that anyone can use. OFF unless you ask for it (--ai); every draft also works without it.

Providers (all speak the same OpenAI-style chat API, so one small client covers them):
  gemini      Google AI Studio free key      https://aistudio.google.com/apikey      (free tier prompts may be used by Google)
  groq        Groq free key                  https://console.groq.com/keys           (very fast)
  openrouter  OpenRouter free key, ":free"   https://openrouter.ai/keys              (many free models)
  mistral     Mistral free "Experiment" key  https://console.mistral.ai/api-keys
  cerebras    Cerebras free key              https://cloud.cerebras.ai
  ollama      local, nothing leaves the PC   set OLLAMA_MODEL (for example llama3.1)
  pollinations  NO KEY at all                https://text.pollinations.ai  (public, best effort, quality varies)

Keys come from the user: environment variables (GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, MISTRAL_API_KEY,
CEREBRAS_API_KEY) or a key typed into the web page for one request. A key is held in memory only, is never written to
disk or to a log, and is never put in an error message. Model names change often, so the model is discovered from the
provider's own /models list at run time (override with GEMINI_MODEL, GROQ_MODEL, ...).

The client tries providers in order and moves on when one is rate-limited, down or rejects the key. It never sends
a contact's personal details: callers pass only public company facts (see personalize.py).

Also kept from the first version: `guard` and `polish`, a rewrite is accepted only if every number, URL and
capitalised name survives and no forbidden phrase was added."""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field

import requests

FORBIDDEN = ["naming problem", "bad name", "your name is", "guarantee", "unique opportunity", "act now",
             "revolutionary", "game-changing", "synergy"]


@dataclass(frozen=True)
class Provider:
    id: str
    label: str
    base: str
    env_keys: tuple[str, ...]
    model_env: str
    prefer: tuple[str, ...]            # regexes, best first, used to pick from the provider's own model list
    fallback: tuple[str, ...]          # used only when the model list cannot be read
    exclude: str = r"embed|whisper|tts|audio|image|vision|guard|moderation|rerank|live|robotics|imagen|veo"
    signup: str = ""
    needs_key: bool = True


PROVIDERS: dict[str, Provider] = {p.id: p for p in [
    Provider("gemini", "Google Gemini (free key)", "https://generativelanguage.googleapis.com/v1beta/openai",
             ("GEMINI_API_KEY", "GOOGLE_API_KEY"), "GEMINI_MODEL", (r"flash(?!.*lite)", r"flash", r"gemini"),
             ("gemini-2.5-flash",), signup="https://aistudio.google.com/apikey"),
    Provider("groq", "Groq (free key)", "https://api.groq.com/openai/v1", ("GROQ_API_KEY",), "GROQ_MODEL",
             (r"llama.*70b", r"gpt-oss.*120b", r"gpt-oss", r"qwen", r"llama"), ("llama-3.3-70b-versatile",),
             signup="https://console.groq.com/keys"),
    Provider("openrouter", "OpenRouter (free models)", "https://openrouter.ai/api/v1", ("OPENROUTER_API_KEY",),
             "OPENROUTER_MODEL", (r"llama.*70b", r"gpt-oss", r"qwen.*(?:72|235|32)b", r"gemma.*27b", r"deepseek", r"."),
             ("meta-llama/llama-3.3-70b-instruct:free",), signup="https://openrouter.ai/keys"),
    Provider("mistral", "Mistral (free key)", "https://api.mistral.ai/v1", ("MISTRAL_API_KEY",), "MISTRAL_MODEL",
             (r"mistral-small", r"mistral-medium", r"open-mistral"), ("mistral-small-latest",),
             signup="https://console.mistral.ai/api-keys"),
    Provider("cerebras", "Cerebras (free key)", "https://api.cerebras.ai/v1", ("CEREBRAS_API_KEY",), "CEREBRAS_MODEL",
             (r"llama.*70b", r"gpt-oss", r"llama"), ("llama-3.3-70b",), signup="https://cloud.cerebras.ai"),
    Provider("ollama", "Ollama on your own computer", os.environ.get("OLLAMA_BASE", "http://localhost:11434/v1"), (),
             "OLLAMA_MODEL", (r".",), (), needs_key=False),
    Provider("pollinations", "Pollinations (no key, public)", "https://text.pollinations.ai/openai", (),
             "POLLINATIONS_MODEL", (), ("openai",), needs_key=False),
]}
DEFAULT_ORDER = ["gemini", "groq", "openrouter", "mistral", "cerebras", "ollama", "pollinations"]
_model_cache: dict[str, list[str]] = {}
_cooldown: dict[str, float] = {}


def _version_key(name: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", name)[:4])


def discover(p: Provider, key: str, *, timeout: int = 15) -> list[str]:
    """Models this provider offers right now, best first (cached for the process)."""
    ck = p.id + ":" + ("k" if key else "")
    if ck in _model_cache:
        return _model_cache[ck]
    ids: list[str] = []
    try:
        h = {"Authorization": f"Bearer {key}"} if key else {}
        r = requests.get(p.base.rstrip("/") + "/models", headers=h, timeout=timeout)
        if r.status_code == 200:
            for m in r.json().get("data", []):
                mid = (m.get("id") or "").replace("models/", "")
                if not mid or re.search(p.exclude, mid, re.I):
                    continue
                if p.id == "openrouter":
                    pr = m.get("pricing") or {}
                    if not (mid.endswith(":free") or (str(pr.get("prompt")) == "0" and str(pr.get("completion")) == "0")):
                        continue
                ids.append(mid)
    except (requests.RequestException, ValueError):
        pass
    ranked: list[str] = []
    for rx in p.prefer:
        hits = sorted((i for i in ids if re.search(rx, i, re.I) and i not in ranked), key=_version_key, reverse=True)
        ranked += hits
    ranked += [i for i in ids if i not in ranked]
    _model_cache[ck] = ranked
    return ranked


@dataclass
class LLM:
    """One handle for 'ask a free model'. Create with the user's own keys (or none) and call .chat()."""
    keys: dict[str, str] = field(default_factory=dict)       # provider id -> key typed by the user (memory only)
    order: list[str] | None = None
    allow_keyless: bool = True
    timeout: int = 60
    last: tuple[str, str] = ("", "")                           # (provider id, model) of the last good answer
    notes: list[str] = field(default_factory=list)             # why a provider was skipped (never contains a key)

    def key_for(self, p: Provider) -> str:
        if self.keys.get(p.id):
            return self.keys[p.id].strip()
        for e in p.env_keys:
            if os.environ.get(e):
                return os.environ[e].strip()
        return ""

    def usable(self) -> list[Provider]:
        order = self.order or [x for x in os.environ.get("NR_LLM_ORDER", "").replace(" ", "").split(",") if x] or DEFAULT_ORDER
        out = []
        for pid in order:
            p = PROVIDERS.get(pid)
            if not p:
                continue
            if p.id == "ollama":
                if os.environ.get("OLLAMA_MODEL"):
                    out.append(p)
            elif p.id == "pollinations":
                if self.allow_keyless and os.environ.get("NR_LLM_KEYLESS", "1") != "0":
                    out.append(p)
            elif self.key_for(p):
                out.append(p)
        return out

    def available(self) -> bool:
        return bool(self.usable())

    def keyed(self) -> bool:
        return any(p.id != "pollinations" for p in self.usable())

    def _models(self, p: Provider) -> list[str]:
        forced = os.environ.get(p.model_env, "").strip()
        if forced:
            return [forced]
        if p.id == "pollinations":
            return list(p.fallback)
        found = discover(p, self.key_for(p))
        return (found[:2] if found else list(p.fallback))

    def chat(self, messages: list[dict], *, temperature: float = 0.4, max_tokens: int = 1200) -> str | None:
        for p in self.usable():
            if _cooldown.get(p.id, 0) > time.time():
                continue
            key = self.key_for(p)
            for model in self._models(p):
                try:
                    r = requests.post(p.base.rstrip("/") + "/chat/completions",
                                      headers=({"Authorization": f"Bearer {key}"} if key else {}),
                                      json={"model": model, "messages": messages, "temperature": temperature,
                                            "max_tokens": max_tokens}, timeout=self.timeout)
                except requests.RequestException as e:
                    self.notes.append(f"{p.id}: {type(e).__name__}")
                    break
                if r.status_code == 200:
                    try:
                        txt = r.json()["choices"][0]["message"]["content"]
                    except (KeyError, IndexError, ValueError, TypeError):
                        txt = None
                    if txt and txt.strip():
                        self.last = (p.id, model)
                        return txt.strip()
                    self.notes.append(f"{p.id}: empty answer from {model}")
                    continue
                if r.status_code in (401, 403):
                    self.notes.append(f"{p.id}: the key was refused (HTTP {r.status_code})")
                    _cooldown[p.id] = time.time() + 600
                    break
                if r.status_code in (402, 429):
                    self.notes.append(f"{p.id}: " + ("free quota used up" if r.status_code == 402 else "rate limit reached") + ", trying the next provider")
                    _cooldown[p.id] = time.time() + (300 if r.status_code == 402 else 60)
                    break
                self.notes.append(f"{p.id}: HTTP {r.status_code} for {model}")
        return None

    def ask(self, prompt: str, *, system: str = "", **kw) -> str | None:
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        return self.chat(msgs, **kw)

    def ask_json(self, prompt: str, *, system: str = "", **kw) -> dict | None:
        """Ask for a JSON object and parse it leniently (models wrap it in prose or code fences)."""
        txt = self.ask(prompt + "\n\nReply with one JSON object and nothing else.", system=system, **kw)
        return extract_json(txt) if txt else None

    def label(self) -> str:
        pid, model = self.last
        return f"{PROVIDERS[pid].label} ({model})" if pid in PROVIDERS else "none"


def extract_json(text: str) -> dict | None:
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip(), flags=re.M)
    for cand in (t, t[t.find("{"): t.rfind("}") + 1] if "{" in t else ""):
        try:
            v = json.loads(cand)
            if isinstance(v, dict):
                return v
        except ValueError:
            continue
    return None


def status(keys: dict[str, str] | None = None) -> list[dict]:
    """What is set up, for `llm-check` and the web page. Never returns a key."""
    c = LLM(keys=keys or {})
    out = []
    for pid in DEFAULT_ORDER:
        p = PROVIDERS[pid]
        if pid == "ollama":
            ready = bool(os.environ.get("OLLAMA_MODEL"))
        elif pid == "pollinations":
            ready = os.environ.get("NR_LLM_KEYLESS", "1") != "0"
        else:
            ready = bool(c.key_for(p))
        out.append({"id": pid, "label": p.label, "ready": ready, "needs_key": p.needs_key, "signup": p.signup})
    return out


# --------------------------------------------------------------------------- first-version helpers, kept
def facts(text: str) -> set[str]:
    nums = set(re.findall(r"\b\d[\d,.]*\b", text))
    urls = set(re.findall(r"https?://\S+", text))
    caps = set(re.findall(r"\b[A-Z][a-zA-Z0-9]{2,}\b", text))
    return nums | urls | caps


def guard(original: str, rewritten: str) -> bool:
    if any(f in rewritten.lower() for f in FORBIDDEN):
        return False
    missing = facts(original) - facts(rewritten)
    common = {"Hello", "Dear", "Thank", "Best", "Kind", "Regards", "Would", "Could", "Please", "The", "This", "That",
              "With", "Our", "Your", "When", "Over", "Here", "Not", "Both", "Many", "One", "Two", "Day"}
    missing = {m for m in missing if m not in common}
    return not missing and len(rewritten) < 1.6 * len(original) + 80


def _ask(prompt: str) -> str | None:
    return LLM().ask(prompt)


def enabled() -> bool:
    """True when a key or a local model is set up. (The no-key public endpoint is not counted here.)"""
    return LLM(allow_keyless=False).available()


def available() -> bool:
    return LLM().available()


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
