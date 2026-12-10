"""Polite HTTP: declared User-Agent, per-host delay, disk cache, retries, robots.txt.

Rules from the Playbook and the Pharma guide that live here:
  * public information only; never scrape LinkedIn or people-search sites
  * respect rate limits (SEC: max 10 requests/second; we stay far below it)
  * identify ourselves with a real contact (NR_USER_AGENT)
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urlparse

import requests

from .config import USER_AGENT

# Never fetched, whatever the source list says (Playbook rule).
BLOCKED_HOSTS = (
    "linkedin.com", "facebook.com", "instagram.com", "x.com", "twitter.com",
    "spokeo.com", "whitepages.com", "beenverified.com", "peoplefinders.com",
    "radaris.com", "intelius.com", "truepeoplesearch.com", "zoominfo.com",
    "rocketreach.co", "signalhire.com", "contactout.com",
)

MIN_DELAY = {"default": 1.0, "sec.gov": 0.25, "clinicaltrials.gov": 0.5, "api.fda.gov": 0.5,
             "api.gdeltproject.org": 5.0, "news.google.com": 2.0}
CACHE_TTL_SECONDS = 6 * 3600

_last_hit: dict[str, float] = {}
_robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
_session = requests.Session()


class Blocked(Exception):
    pass


def host_of(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def is_blocked(url: str) -> bool:
    h = host_of(url)
    return any(h == b or h.endswith("." + b) for b in BLOCKED_HOSTS)


def cache_dir() -> Path:
    p = Path(os.environ.get("NR_CACHE_DIR", ".nr_cache"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def _delay_for(host: str) -> float:
    for k, v in MIN_DELAY.items():
        if k != "default" and (host == k or host.endswith("." + k)):
            return v
    return MIN_DELAY["default"]


_lock = threading.Lock()


def _wait(host: str) -> None:
    """Reserve the next free slot for this host. Safe to call from several threads: each caller gets its own
    slot at least `gap` seconds after the previous one, so parallel searches never hit one site faster than allowed."""
    gap = _delay_for(host)
    with _lock:
        now = time.monotonic()
        slot = max(now, _last_hit.get(host, 0.0) + gap)
        _last_hit[host] = slot
    if slot > now:
        time.sleep(slot - now)


def robots_allows(url: str) -> bool:
    """True if robots.txt allows our agent (or robots.txt cannot be read)."""
    u = urlparse(url)
    base = f"{u.scheme}://{u.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            _wait(host_of(url))
            r = _session.get(base + "/robots.txt", headers={"User-Agent": USER_AGENT}, timeout=10)
            if r.status_code == 200:
                rp.parse(r.text.splitlines())
                _robots[base] = rp
            else:
                _robots[base] = None
        except requests.RequestException:
            _robots[base] = None
    rp = _robots[base]
    return True if rp is None else rp.can_fetch(USER_AGENT, url)


def get(url: str, *, params: dict | None = None, headers: dict | None = None, timeout: int = 20,
        use_cache: bool = True, check_robots: bool = False, retries: int = 2) -> requests.Response:
    """GET with the rules above. Raises Blocked for forbidden hosts/robots."""
    if is_blocked(url):
        raise Blocked(f"Blocked by rule (no LinkedIn / people-search sites): {url}")
    if check_robots and not robots_allows(url):
        raise Blocked(f"robots.txt disallows: {url}")
    key = hashlib.sha256((url + json.dumps(params or {}, sort_keys=True)).encode()).hexdigest()[:40]
    cpath = cache_dir() / f"{key}.json"
    if use_cache and cpath.exists() and time.time() - cpath.stat().st_mtime < CACHE_TTL_SECONDS:
        d = json.loads(cpath.read_text(encoding="utf-8"))
        resp = requests.Response()
        resp.status_code = d["status"]
        resp._content = d["body"].encode("utf-8")
        resp.url = d["url"]
        resp.headers["Content-Type"] = d.get("ctype", "")
        resp.encoding = "utf-8"
        return resp
    h = {"User-Agent": USER_AGENT, "Accept": "*/*", "Accept-Encoding": "gzip, deflate"}
    h.update(headers or {})
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        _wait(host_of(url))
        try:
            resp = _session.get(url, params=params, headers=h, timeout=timeout)
            if resp.status_code in (429, 503) and attempt < retries:
                time.sleep(5 * (attempt + 1))
                continue
            if use_cache and resp.status_code == 200:
                cpath.write_text(json.dumps({"status": 200, "body": resp.text, "url": resp.url,
                                             "ctype": resp.headers.get("Content-Type", "")}),
                                 encoding="utf-8")
            return resp
        except requests.RequestException as e:  # network problems: retry then raise
            last_exc = e
            time.sleep(2 * (attempt + 1))
    raise last_exc or RuntimeError("request failed")
