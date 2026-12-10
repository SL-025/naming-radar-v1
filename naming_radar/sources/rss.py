"""News sources that need no key: Google News RSS, GDELT DOC API, any RSS/Atom feed.

Verified from public documentation (not from this build sandbox, which blocks them):
  * Google News search feed: https://news.google.com/rss/search?q=...&hl=en-US&gl=US&ceid=US:en
    ("when:7d" in q limits age; about 100 items max; items carry title, link, pubDate, source)
  * GDELT DOC 2.0: https://api.gdeltproject.org/api/v2/doc/doc?query=...&mode=artlist&format=json
    (no key; ask politely, roughly one request per five seconds)
Run `python -m naming_radar selftest --live` on your own computer to confirm.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

from .. import http
from . import Article, SourceReport

WIRE_HOSTS = ("prnewswire.com", "businesswire.com", "globenewswire.com", "newswire.ca", "accesswire.com")
PRIMARY_HOSTS = ("sec.gov", "clinicaltrials.gov", "fda.gov", "uspto.gov", "euipo.europa.eu", "wipo.int")


def tier_for(url: str, publisher: str = "") -> str:
    h = http.host_of(url)
    if h.endswith("news.google.com"):
        return "aggregator"
    if any(h == p or h.endswith("." + p) for p in PRIMARY_HOSTS):
        return "primary"
    if any(h == p or h.endswith("." + p) for p in WIRE_HOSTS) or h.startswith(("ir.", "investor", "investors.", "news.", "newsroom.", "press.")):
        return "wire"
    return "news"


def unwrap_link(link: str) -> str:
    """Bing News links are redirects that carry the real article address in a `url=` parameter. Returning the real
    address means the page can be opened and the quote checked against the full text (Google News links cannot)."""
    u = urlparse(link)
    if (u.hostname or "").endswith("bing.com") and "apiclick" in u.path:
        real = parse_qs(u.query).get("url", [""])[0]
        if real.startswith("http"):
            return real
    return link


def _utc_naive(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _strip_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = re.sub(r"&nbsp;|&#160;", " ", s)
    s = re.sub(r"&amp;", "&", s)
    s = re.sub(r"&quot;|&#34;", '"', s)
    s = re.sub(r"&#39;|&apos;", "'", s)
    return re.sub(r"\s+", " ", s).strip()


def parse_rss(xml_text: str, *, source: str, query: str = "") -> list[Article]:
    """Parse RSS 2.0 or Atom with the standard library only."""
    out: list[Article] = []
    try:
        root = ET.fromstring(xml_text.encode("utf-8") if isinstance(xml_text, str) else xml_text)
    except ET.ParseError:
        return out
    ns_atom = "{http://www.w3.org/2005/Atom}"
    items = root.findall(".//item") or root.findall(f".//{ns_atom}entry")
    for it in items:
        def t(tag):
            e = it.find(tag)
            return (e.text or "").strip() if e is not None and e.text else ""
        title = _strip_html(t("title") or t(f"{ns_atom}title"))
        link = t("link")
        if not link:
            le = it.find(f"{ns_atom}link")
            link = le.get("href", "") if le is not None else ""
        link = unwrap_link(link)
        desc = _strip_html(t("description") or t(f"{ns_atom}summary") or t(f"{ns_atom}content"))
        pub_raw = t("pubDate") or t(f"{ns_atom}updated") or t(f"{ns_atom}published")
        pub = None
        if pub_raw:
            try:
                pub = _utc_naive(parsedate_to_datetime(pub_raw))
            except (TypeError, ValueError):
                try:
                    pub = _utc_naive(datetime.fromisoformat(pub_raw.replace("Z", "+00:00")))
                except ValueError:
                    pub = None
        publisher = ""
        se = it.find("source")
        if se is not None and se.text:
            publisher = se.text.strip()
        else:  # Bing: <News:Source>Publisher</News:Source>
            for child in it:
                if child.tag.endswith("}Source") and child.text:
                    publisher = unquote(child.text.strip())
                    break
        # Google News titles end with " - Publisher"
        if not publisher and " - " in title:
            publisher = title.rsplit(" - ", 1)[1].strip()
        if publisher and title.endswith(" - " + publisher):
            title = title[: -len(publisher) - 3].strip()
        if not title or not link:
            continue
        # Google News descriptions repeat the headline; keep them out of the "summary"
        if desc.lower().startswith(title.lower()[:40]):
            desc = ""
        out.append(Article(title=title, url=link, published=pub, publisher=publisher, summary=desc,
                           source=source, query=query, tier=tier_for(link, publisher),
                           text_level="summary" if desc else "none"))
    return out


def google_news(queries: list[str], *, days: int = 14, lang: str = "en-US", country: str = "US",
                limit_per_query: int = 40, ceid: str | None = None) -> tuple[list[Article], SourceReport]:
    arts: list[Article] = []
    errors = []
    for q in queries:
        full_q = f"{q} when:{days}d"
        url = (f"https://news.google.com/rss/search?q={quote_plus(full_q)}"
               f"&hl={lang}&gl={country}&ceid={ceid or country + ':' + lang.split('-')[0]}")
        try:
            r = http.get(url)
            if r.status_code != 200:
                errors.append(f"HTTP {r.status_code} for '{q[:30]}'")
                continue
            arts.extend(parse_rss(r.text, source="google_news", query=q)[:limit_per_query])
        except Exception as e:  # noqa: BLE001 - a source must never crash the run
            errors.append(f"{type(e).__name__}: {str(e)[:80]}")
    return arts, SourceReport("google_news", ok=bool(arts) or not errors, count=len(arts),
                              note="; ".join(errors[:3]))


def bing_news(queries: list[str], *, days: int = 60, limit_per_query: int = 30, market: str = "en-US") -> tuple[list[Article], SourceReport]:
    """Bing News RSS (no key). Links are unwrapped to the real article address. Bing's feed has no reliable age
    filter, so items older than `days` are dropped here."""
    from datetime import timedelta
    arts: list[Article] = []
    errors = []
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    for q in queries:
        # sortbydate gives newest first (about 4x more, and fresher, items than the default relevance order)
        url = f"https://www.bing.com/news/search?q={quote_plus(q)}&format=rss&mkt={market}&setlang={market.split('-')[0]}&qft=sortbydate%3d%221%22"
        try:
            r = http.get(url)
            if r.status_code != 200:
                errors.append(f"HTTP {r.status_code} for '{q[:30]}'")
                continue
            got = parse_rss(r.text, source="bing_news", query=q)
            arts.extend([a for a in got if not a.published or a.published >= cutoff][:limit_per_query])
        except Exception as e:  # noqa: BLE001
            errors.append(f"{type(e).__name__}: {str(e)[:80]}")
    return arts, SourceReport("bing_news", ok=bool(arts) or not errors, count=len(arts), note="; ".join(errors[:3]))


def parse_gdelt(payload: dict, *, query: str = "") -> list[Article]:
    out = []
    for a in payload.get("articles", []) or []:
        pub = None
        sd = a.get("seendate", "")
        if sd:
            try:
                pub = datetime.strptime(sd, "%Y%m%dT%H%M%SZ")
            except ValueError:
                pub = None
        url = a.get("url", "")
        out.append(Article(title=a.get("title", "").strip(), url=url, published=pub,
                           publisher=a.get("domain", ""), source="gdelt", query=query,
                           tier=tier_for(url), extra={"language": a.get("language", "")}))
    return [a for a in out if a.title and a.url]


def gdelt(queries: list[str], *, days: int = 14, limit_per_query: int = 50) -> tuple[list[Article], SourceReport]:
    arts, errors = [], []
    for q in queries:
        # GDELT wants short quoted phrases; long boolean strings are rejected as "too long".
        params = {"query": f"{q} sourcelang:english", "mode": "artlist", "format": "json",
                  "maxrecords": str(limit_per_query), "timespan": f"{days}d", "sort": "datedesc"}
        try:
            r = http.get("https://api.gdeltproject.org/api/v2/doc/doc", params=params)
            if r.status_code != 200 or not r.text.strip().startswith("{"):
                errors.append(f"HTTP {r.status_code}: {r.text[:60]!r}")
                continue
            arts.extend(parse_gdelt(r.json(), query=q))
        except Exception as e:  # noqa: BLE001
            errors.append(f"{type(e).__name__}: {str(e)[:80]}")
    return arts, SourceReport("gdelt", ok=bool(arts) or not errors, count=len(arts), note="; ".join(errors[:3]))


# Press-release wires publish RSS by subject. URLs change; keep them in data/feeds.txt so you
# can fix one without touching code. One URL per line, '#' for comments.
DEFAULT_FEEDS = [
    "https://www.prnewswire.com/rss/news-releases-list.rss",
    "https://www.newswire.ca/rss/news-releases-list.rss",
    "https://feeds.bbci.co.uk/news/business/rss.xml",
]


def select_feeds(lines: list[str], domain_key: str) -> list[str]:
    """Lines of data/feeds.txt: `URL` is used for every domain, `[pharma] URL` only for that domain."""
    out = []
    for l in lines:
        l = l.strip()
        if not l or l.startswith("#"):
            continue
        if l.startswith("["):
            tag, _, url = l.partition("]")
            if tag[1:].strip().lower() != domain_key.lower():
                continue
            l = url.strip()
        if l.startswith("http"):
            out.append(l)
    return out


def read_feed_file(path) -> list[str]:
    from pathlib import Path as _P
    p = _P(path)
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def feeds(urls: list[str]) -> tuple[list[Article], SourceReport]:
    """Wire and newsroom feeds, fetched in parallel (each is a different host, so this stays polite)."""
    from concurrent.futures import ThreadPoolExecutor
    arts, errors = [], []

    def one(u: str):
        try:
            r = http.get(u)
            if r.status_code == 200:
                return parse_rss(r.text, source="feed:" + urlparse(u).hostname), ""
            return [], f"HTTP {r.status_code} {u[:50]}"
        except Exception as e:  # noqa: BLE001
            return [], f"{type(e).__name__}: {u[:40]}"

    with ThreadPoolExecutor(max_workers=min(6, max(1, len(urls)))) as ex:
        for got, err in ex.map(one, urls):
            arts.extend(got)
            if err:
                errors.append(err)
    return arts, SourceReport("press_feeds", ok=bool(arts) or not errors, count=len(arts), note="; ".join(errors[:3]))
