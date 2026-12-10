"""Worldwide search: scopes, regions, local languages, publishers, time budget, leads, feeds."""
import time
from datetime import date, datetime

from naming_radar import pipeline, queries as qlib, regions as rg, search as searcher
from naming_radar.sources import Article, SourceReport, rss

TODAY = date(2026, 12, 10)


def plan(scope, domain="pharma", **kw):
    return qlib.build_scope(domain, domain, TODAY, scope=scope, **kw)


def test_us_scope_is_the_old_event_plan():
    assert [q.text for q in plan("us")] == [q.text for q in qlib.build("pharma", "pharma", TODAY)]
    assert {q.region for q in plan("us")} == {"us"} and {q.lang for q in plan("us")} == {"en"}


def test_english_scope_adds_trade_press_business_press_and_every_region():
    p = plan("english")
    assert {q.channel for q in p} == {"news", "trade press", "business press"}
    regs = {q.region for q in p}
    assert set(rg.SCOPES["english"]) <= regs
    assert all(q.lang == "en" for q in p)
    trade = [q for q in p if q.channel == "trade press"]
    assert trade and all("site:" in q.text for q in trade) and any("fiercepharma.com" in q.text for q in trade)
    india = [q for q in p if q.region == "india"]
    assert india and all("India" in q.text or "Mumbai" in q.text for q in india)


def test_world_scope_adds_seven_local_languages_with_parenthesised_or_groups():
    p = plan("world")
    langs = {q.lang for q in p if q.lang != "en"}
    assert langs == set(rg.LANGUAGES)
    for q in p:
        if q.lang != "en":
            assert q.text.startswith("(") and ") (" in q.text      # an OR must never swallow the industry words
    assert len(p) == len({q.text.lower() for q in p})                 # no query twice


def test_priority_order_reaches_every_region_before_a_second_round():
    p = plan("english")
    first_round = [q.region for q in p if q.channel == "news" and q.region != "us"][:9]
    assert len(set(first_round)) == 9


def test_every_domain_has_local_industry_words_in_every_language():
    for dom in qlib.INDUSTRY_TERMS:
        assert set(rg.INDUSTRY_LOCAL[dom]) == set(rg.LANGUAGES), dom


def test_time_budget_skips_the_rest_and_says_so(monkeypatch):
    calls = []

    def fake(qs, **kw):
        calls.append(qs[0])
        time.sleep(0.12)
        return [Article(title=qs[0], url="https://x.test/" + str(len(calls)))], SourceReport("google_news", True, 1)
    monkeypatch.setattr(rss, "google_news", fake)
    p = plan("english")[:30]
    arts, rows, reports = searcher.run(p, days=30, use_bing=False, use_gdelt=False, workers=2, budget_seconds=0.5)
    assert 0 < len(calls) < 30
    assert any(r.note.startswith("not run") for r in rows) and len(rows) == 30
    tb = [r for r in reports if r.name == "time_budget"]
    assert tb and "were not run" in tb[0].note
    assert all(a.extra["region"] and a.extra["lang"] == "en" for a in arts)


def test_regional_and_language_editions_are_requested(monkeypatch):
    seen = []
    monkeypatch.setattr(rss, "google_news", lambda qs, **kw: (seen.append(("g", kw.get("lang"), kw.get("country"), kw.get("ceid"))) or [], SourceReport("g", True, 0)))
    monkeypatch.setattr(rss, "bing_news", lambda qs, **kw: (seen.append(("b", kw.get("market"))) or [], SourceReport("b", True, 0)))
    qs = [qlib.Query("a", "x", "india", "en"), qlib.Query("a", "y", "europe", "de"), qlib.Query("a", "z", "east_asia", "zh")]
    searcher.run(qs, days=30, use_gdelt=False, workers=1)
    assert ("g", "en-IN", "IN", "IN:en") in seen and ("b", "en-IN") in seen
    assert ("g", "de", "DE", "DE:de") in seen and ("b", "de-DE") in seen
    assert ("g", "zh-TW", "TW", "TW:zh-Hant") in seen


def art(title, lang="en", region="us", url=None, days_old=1):
    return Article(title=title, url=url or "https://e.test/" + title[:12].replace(" ", ""), source="google_news",
                   published=datetime(2026, 12, 10 - days_old), publisher="Pub", extra={"lang": lang, "region": region, "angle": "deal"})


def test_dedupe_remembers_every_region_that_returned_a_headline():
    a, b = art("Same story about a deal", region="us"), art("Same story about a deal", region="india", url="https://other.test/x")
    out = pipeline.dedupe([a, b])
    assert len(out) == 1 and set(out[0].extra["regions"]) == {"us", "india"}


def test_only_headlines_with_an_event_word_become_leads():
    assert pipeline.is_lead(art("Bayer: neuer Name für die Sparte", lang="de"))
    assert pipeline.is_lead(art("製薬大手が合弁会社を設立", lang="ja"))
    assert not pipeline.is_lead(art("Evotec Aktie holt den Tagesverlust auf", lang="de"))
    assert not pipeline.is_lead(art("anything", lang="en"))


def test_foreign_articles_never_reach_the_scored_pipeline(monkeypatch):
    lead = art("Roche annonce un nouveau nom pour la filiale", lang="fr", region="europe")
    eng = art("Veltrax completes carve-out and will operate under a new name", lang="en")
    from naming_radar import search
    monkeypatch.setattr(search, "run", lambda plan, **kw: ([lead, eng], [], []))
    opps, log, _ = pipeline.run("pharma", days=60, today=TODAY, fetch_text=False, name_check=False, scope="world",
                                covered_path=None, master_log=None)
    assert [a.title for a in log.leads] == [lead.title]
    assert all("nouveau nom" not in s.quote for o in opps for s in o.signals)
    assert log.scope == "world" and log.counts["worldwide_leads_other_languages"] == 1


def test_feed_file_lines_are_chosen_by_domain():
    lines = ["# c", "https://a.test/feed", "[pharma] https://p.test/feed", "[tech] https://t.test/feed", "", "garbage"]
    assert rss.select_feeds(lines, "pharma") == ["https://a.test/feed", "https://p.test/feed"]
    assert rss.select_feeds(lines, "tech") == ["https://a.test/feed", "https://t.test/feed"]
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    assert len(rss.select_feeds(rss.read_feed_file(root / "data" / "feeds.txt"), "pharma")) >= 9
    assert len(rss.select_feeds(rss.read_feed_file(root / "data" / "feeds.txt"), "hospitality")) >= 6


def test_excel_has_leads_sheet_region_and_publisher_columns(tmp_path, run_pharma):
    from openpyxl import load_workbook
    from naming_radar import excel_out
    opps, log, _ = run_pharma
    log.leads = [art("Roche annonce un nouveau nom pour la filiale", lang="fr", region="europe")]
    log.scope = "world"
    p = excel_out.write(opps, log, tmp_path / "w.xlsx")
    wb = load_workbook(p)
    assert wb.sheetnames.index("Worldwide leads") == wb.sheetnames.index("Screened out") + 1
    wl = wb["Worldwide leads"]
    assert wl["B2"].value == "French" and "translate.google.com" in wl["H2"].value and "NOT VERIFIED" in wl["I2"].value
    ws = wb["Opportunities"]
    assert "Found by searches" in ws.cell(4, 37).value and "Independent publishers" in ws.cell(4, 38).value
    assert str(ws.cell(5, 38).value).split(":")[0].isdigit()
    runlog = {wb["Run log"].cell(r, 1).value: wb["Run log"].cell(r, 2).value for r in range(1, 40)}
    assert "local-language" in runlog["Search area"]


def test_web_find_accepts_a_scope_and_online_limits_apply(monkeypatch):
    from naming_radar import webapp
    got = {}

    def fake_run(domain, **kw):
        got.update(kw)
        raise RuntimeError("stop")
    monkeypatch.setattr(webapp.pipeline, "run", fake_run)
    monkeypatch.setenv("VERCEL", "1")
    c = webapp.app.test_client()
    try:
        c.post("/find", data={"domain": "pharma", "days": "30", "scope": "english"})
    except RuntimeError:
        pass
    assert got["scope"] == "english" and got["budget_seconds"] <= 200 and got["feeds"]
    monkeypatch.delenv("VERCEL")
    got.clear()
    try:
        c.post("/find", data={"domain": "pharma", "scope": "bogus"})
    except RuntimeError:
        pass
    assert got["scope"] == "world" and got["max_queries"] == 24


def _wait_job(c, jid, tries=200):
    for _ in range(tries):
        j = c.get(f"/job/{jid}").get_json()
        if j["state"] != "running":
            return j
        time.sleep(0.05)
    raise AssertionError("job never finished")


def test_background_job_reports_progress_and_serves_the_file(monkeypatch):
    from naming_radar import webapp
    monkeypatch.setattr(webapp, "ASYNC", True)
    c = webapp.app.test_client()
    assert c.get("/config").get_json() == {"async": True}
    r = c.post("/find/start", data={"domain": "pharma", "sample": "on"})
    assert r.status_code == 200
    jid = r.get_json()["id"]
    j = _wait_job(c, jid)
    assert j["state"] == "done" and j["seconds"] >= 0
    f = c.get(f"/job/{jid}/file")
    assert f.status_code == 200 and f.data[:2] == b"PK" and "xlsx" in f.headers["Content-Disposition"]


def test_background_job_errors_are_short_and_do_not_leak(monkeypatch):
    from naming_radar import webapp
    monkeypatch.setattr(webapp.pipeline, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("secret detail /path/x")))
    c = webapp.app.test_client()
    jid = c.post("/find/start", data={"domain": "pharma", "sample": "on"}).get_json()["id"]
    j = _wait_job(c, jid)
    assert j["state"] == "error" and "secret" not in j["error"] and "RuntimeError" in j["error"]
    assert c.get(f"/job/{jid}/file").status_code == 404
    assert c.get("/job/nope").status_code == 404


def test_bad_input_is_refused_before_a_job_starts():
    from naming_radar import webapp
    c = webapp.app.test_client()
    assert c.post("/find/start", data={"domain": ""}).status_code == 400
    assert c.post("/draft/start", data={}).status_code == 400


def test_progress_is_reported_from_search_and_drafts(monkeypatch):
    seen = []
    monkeypatch.setattr(rss, "google_news", lambda qs, **kw: ([], SourceReport("g", True, 0)))
    searcher.run(plan("us")[:3], days=30, use_bing=False, use_gdelt=False, workers=1, progress=lambda m, d, t: seen.append((m, d, t)))
    assert seen[-1] == ("Searching the news", 3, 3)


def test_finished_jobs_are_swept_after_the_ttl(monkeypatch):
    from naming_radar import webapp
    c = webapp.app.test_client()
    jid = c.post("/find/start", data={"domain": "pharma", "sample": "on"}).get_json()["id"]
    _wait_job(c, jid)
    path = webapp.JOBS[jid]["path"]
    webapp.JOBS[jid]["finished"] -= webapp.JOB_TTL + 5
    webapp._sweep_jobs()
    assert jid not in webapp.JOBS
    from pathlib import Path
    assert not Path(path).exists()
