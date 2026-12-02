"""Fetch article text (best effort) and split into sentences.

Honest limits: paywalled pages, JavaScript pages and Google News redirect links often give no text.
Then the article keeps text_level "summary" or "none", and the verifier marks the evidence
"Headline/summary only: open the link and confirm" instead of "Full text".
"""
from __future__ import annotations

import base64
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from . import http
from .sources import Article

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'“(])")


def decode_google_news_url(url: str) -> str | None:
    """Older Google News links embed the real URL in base64. Newer ones do not; then return None."""
    m = re.search(r"/articles/([A-Za-z0-9_\-]+)", url)
    if not m:
        return None
    tok = m.group(1)
    try:
        raw = base64.urlsafe_b64decode(tok + "=" * (-len(tok) % 4))
    except Exception:  # noqa: BLE001
        return None
    mm = re.search(rb"https?://[\x21-\x7e]+", raw)
    if not mm:
        return None
    cand = mm.group(0).decode("ascii", "ignore")
    return cand if urlparse(cand).hostname else None


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript", "svg"]):
        tag.decompose()
    node = soup.find("article") or soup.find("main") or soup.body or soup
    paras = [p.get_text(" ", strip=True) for p in node.find_all(["p", "li", "h1", "h2"])]
    text = "\n".join(p for p in paras if len(p) > 25)
    return re.sub(r"[ \t]+", " ", text).strip()


def fetch_text(article: Article, *, max_chars: int = 40000) -> Article:
    """Fill article.text if possible. Never raises."""
    if article.text_level == "full":
        return article
    url = article.url
    if urlparse(url).hostname and urlparse(url).hostname.endswith("news.google.com"):
        real = decode_google_news_url(url)
        if not real:
            return article  # aggregator link we cannot open: keep headline and summary only
        url = real
        article.extra["resolved_url"] = real
        article.tier = "news"
    try:
        if http.is_blocked(url):
            return article
        r = http.get(url, check_robots=True, timeout=20)
        ctype = r.headers.get("Content-Type", "")
        if r.status_code == 200 and "html" in ctype.lower():
            txt = html_to_text(r.text)[:max_chars]
            if len(txt) > 400:
                article.text = txt
                article.text_level = "full"
                if "resolved_url" in article.extra:
                    article.url = url
                from .sources.rss import tier_for
                article.tier = tier_for(article.url, article.publisher)
    except Exception as e:  # noqa: BLE001
        article.extra["fetch_error"] = f"{type(e).__name__}"
    return article


def sentences(text: str) -> list[str]:
    out = []
    for block in re.split(r"\n+", text):
        block = block.strip()
        if not block:
            continue
        out.extend(s.strip() for s in SENT_SPLIT.split(block) if s.strip())
    return out


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("“", '"').replace("”", '"')).strip().lower()
