"""The LIVE code path (feeds -> page fetch -> detect -> verify) exercised with a fake network.
This proves the plumbing and error handling; it does NOT prove the real servers answer this way.
Use `python -m naming_radar selftest --live` on your own computer for that."""
import base64
import json
from datetime import date

import requests

from naming_radar import http, pipeline
from conftest import EXAMPLES, TODAY

ART_URL = "https://pharma-wire.example.test/acme-beta"
HTML = """<html><body><nav>Home News</nav><article>
<p>Acme Pharma said on Monday it will acquire Beta Biosciences for $1.2 billion in cash.</p>
<p>The combined company will operate under a new name to be announced after closing, the companies said.</p>
<p>Lena Ortiz, chief marketing officer of Acme Pharma, will lead the brand work, according to the release.</p>
<p>Both companies develop prescription medicines for patients with rare diseases around the world. Acme Pharma sells treatments in more than forty countries, and Beta Biosciences runs late-stage clinical programs in oncology and immunology. The transaction is subject to regulatory approvals and shareholder votes, and is expected to close in the second half of next year.</p>
</article></body></html>"""
TOKEN = base64.urlsafe_b64encode(b"\x08\x13\x22\x40" + ART_URL.encode() + b"\xd2\x01\x00").decode().rstrip("=")
RSS = f"""<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Acme Pharma to acquire Beta Biosciences in $1.2 billion deal - Pharma Wire</title>
<link>https://news.google.com/rss/articles/{TOKEN}?oc=5</link><pubDate>Mon, 23 Nov 2026 14:00:00 GMT</pubDate>
<source url="https://pharma-wire.example.test">Pharma Wire</source></item>
<item><title>Gamma Pharma weighs spin-off of generics unit - Paywalled News</title>
<link>https://news.google.com/rss/articles/AU_yqLopaqueNewStyleToken</link><pubDate>Tue, 24 Nov 2026 14:00:00 GMT</pubDate>
<source url="https://paywalled.example.test">Paywalled News</source></item>
</channel></rss>"""


def resp(status, body, ctype="text/html"):
    r = requests.Response(); r.status_code = status; r._content = body.encode(); r.headers["Content-Type"] = ctype; r.encoding = "utf-8"
    return r


def fake_get(url, **kw):
    if http.is_blocked(url):
        raise http.Blocked(url)
    if "news.google.com/rss/search" in url:
        return resp(200, RSS, "application/rss+xml")
    if "gdeltproject" in url:
        return resp(429, "Please limit requests to one every 5 seconds")
    if url == ART_URL:
        return resp(200, HTML)
    if "clinicaltrials.gov" in url:
        raise requests.ConnectionError("network down")
    return resp(404, "")


def test_live_path_with_fake_network(monkeypatch, tmp_path):
    monkeypatch.setattr(http, "get", fake_get)
    monkeypatch.setattr(http, "robots_allows", lambda u: True)
    opps, log, _ = pipeline.run("pharma", days=14, today=TODAY, examples_path=str(EXAMPLES), use_gdelt=True,
                                keep_research_only=True)
    status = {s.name: s for s in log.sources}
    assert status["google_news"].ok and not status["gdelt"].ok and not status["clinicaltrials"].ok   # failures reported, run continued
    by = {o.company: o for o in opps}
    acme = next(o for k, o in by.items() if k.startswith("Acme Pharma"))
    # Google News link was decoded, the real page opened, and the quote verified against full text
    assert acme.checks["Evidence depth"][0] == "pass" and acme.checks["Quote found verbatim in source"][0] == "pass"
    assert {"announcement", "naming_cue"} <= acme.kinds
    assert acme.contact.name == "Lena Ortiz" and acme.contact.email == ""
    assert acme.total >= 20
    gamma = next(o for k, o in by.items() if k.startswith("Gamma"))
    assert gamma.checks["Evidence depth"][0] == "check" and gamma.call == "Research only"     # opaque link: headline only, one signal


def test_linkedin_is_never_requested(monkeypatch):
    seen = []
    monkeypatch.setattr(http, "_session", type("S", (), {"get": lambda self, url, **k: seen.append(url) or resp(200, "")})())
    for u in ("https://www.linkedin.com/in/x", "https://www.spokeo.com/x"):
        try:
            http.get(u)
        except http.Blocked:
            pass
    assert seen == []


def test_live_runs_move_one_signal_rows_to_screened_out_instead_of_flooding_the_review_sheet(monkeypatch):
    monkeypatch.setattr(http, "get", fake_get)
    monkeypatch.setattr(http, "robots_allows", lambda u: True)
    opps, log, _ = pipeline.run("pharma", days=14, today=TODAY, examples_path=str(EXAMPLES), use_gdelt=False)
    assert not any(o.company.startswith("Gamma") for o in opps)
    row = next(s for s in log.screened if s.company.startswith("Gamma"))
    assert row.reason.startswith("One kind of signal only") and row.newest == date(2026, 11, 24)
    assert log.searches and all(r.source in ("google_news", "bing_news", "gdelt") for r in log.searches)     # every search is logged
    assert "queries" in log.plan_topics
