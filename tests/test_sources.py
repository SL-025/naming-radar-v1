from datetime import date

import pytest

from naming_radar import http
from naming_radar.extract import decode_google_news_url, html_to_text, sentences
from naming_radar.sources import rss, trials

GN = """<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Acme to acquire Beta Corp - Example Times</title>
<link>https://news.google.com/rss/articles/CBMiXXX</link><pubDate>Mon, 23 Nov 2026 08:00:00 GMT</pubDate>
<description>&lt;a href="x"&gt;Acme to acquire Beta Corp&lt;/a&gt;</description>
<source url="https://example.test">Example Times</source></item></channel></rss>"""


def test_parse_google_news_rss():
    a = rss.parse_rss(GN, source="google_news")[0]
    assert a.title == "Acme to acquire Beta Corp" and a.publisher == "Example Times"
    assert a.published.year == 2026 and a.tier == "aggregator" and a.summary == ""


def test_parse_gdelt():
    arts = rss.parse_gdelt({"articles": [{"url": "https://www.prnewswire.com/x", "title": "T", "seendate": "20261123T080000Z", "domain": "prnewswire.com"}]})
    assert arts[0].published.day == 23 and arts[0].tier == "wire"


def test_blocked_hosts_never_fetched():
    for u in ["https://www.linkedin.com/in/someone", "https://www.spokeo.com/x", "https://uk.linkedin.com/company/x",
              "https://www.zoominfo.com/c/x"]:
        with pytest.raises(http.Blocked):
            http.get(u)


def test_decode_google_news_old_style_token():
    import base64
    raw = b"\x08\x13\x22\x1ahttps://example.test/story-1\xd2\x01\x00"
    tok = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    assert decode_google_news_url(f"https://news.google.com/rss/articles/{tok}?oc=5") == "https://example.test/story-1"
    assert decode_google_news_url("https://news.google.com/rss/articles/AU_yqLnotbase64!!") is None


def test_html_to_text_drops_boilerplate():
    html = "<html><body><nav>menu menu menu menu menu menu</nav><article><p>Acme said it will acquire Beta Corp this year.</p><script>x()</script></article></body></html>"
    t = html_to_text(html)
    assert "Acme said it will acquire Beta Corp" in t and "menu" not in t and "x()" not in t


def test_sentence_split():
    assert len(sentences("One thing happened. Then another thing happened! Done?")) == 3


STUDY = {"protocolSection": {
    "identificationModule": {"nctId": "NCT00000001", "briefTitle": "x"},
    "statusModule": {"primaryCompletionDateStruct": {"date": "2027-12"}},
    "sponsorCollaboratorsModule": {"leadSponsor": {"name": "Veltrax Therapeutics", "class": "INDUSTRY"}},
    "designModule": {"phases": ["PHASE3"]},
    "conditionsModule": {"conditions": ["Chronic kidney disease"]},
    "armsInterventionsModule": {"interventions": [{"name": "VLX-204", "type": "DRUG"}, {"name": "Placebo", "type": "DRUG"}]}}}


def test_trial_in_window_becomes_article():
    a = trials.study_to_article(STUDY, date(2026, 11, 30))
    assert a and a.tier == "primary" and a.extra["drug"] == "VLX-204" and "Phase 3" in a.text
    assert a.url == "https://clinicaltrials.gov/study/NCT00000001"


def test_trial_rejections():
    import copy
    t = date(2026, 11, 30)
    s = copy.deepcopy(STUDY); s["protocolSection"]["sponsorCollaboratorsModule"]["leadSponsor"]["class"] = "NIH"
    assert trials.study_to_article(s, t) is None                      # not industry
    s = copy.deepcopy(STUDY); s["protocolSection"]["designModule"]["phases"] = ["PHASE2"]
    assert trials.study_to_article(s, t) is None                      # not phase 3
    s = copy.deepcopy(STUDY); s["protocolSection"]["statusModule"]["primaryCompletionDateStruct"]["date"] = "2026-12-15"
    assert trials.study_to_article(s, t) is None                      # completes in <6 months
    s = copy.deepcopy(STUDY); s["protocolSection"]["statusModule"]["primaryCompletionDateStruct"]["date"] = "2030-01"
    assert trials.study_to_article(s, t) is None                      # >24 months
    s = copy.deepcopy(STUDY); s["protocolSection"]["armsInterventionsModule"]["interventions"] = [{"name": "Ozempic", "type": "DRUG"}]
    assert trials.study_to_article(s, t) is None                      # looks like an existing brand


def test_unbranded_detector():
    assert trials.looks_unbranded("VLX-204") and trials.looks_unbranded("ABC123") and trials.looks_unbranded("tirzepatidemab")
    assert not trials.looks_unbranded("Ozempic")
