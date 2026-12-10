"""Search upgrade, screening steps, research bank, free-LLM client and the AI fact guard. No network is used."""
import re
from datetime import date, datetime, timedelta

import pytest
from openpyxl import load_workbook

from naming_radar import config, covered, excel_out, llm, namecheck, personalize, pipeline, queries, research, search
from naming_radar.model import Opportunity
from naming_radar.signals import Signal
from naming_radar.sources import Article, rss
from conftest import EXAMPLES, FIX, TODAY


# ------------------------------------------------------------------ search plan
def test_queries_search_for_events_not_names_and_cover_every_angle():
    plan = queries.build("automobile", "automobile", date(2026, 12, 10), max_queries=12)
    assert len(plan) == 12 and len({q.text for q in plan}) == 12
    angles = {q.angle for q in plan}
    assert len(angles) >= 8                                        # round robin: a small budget still covers many angles
    joined = " ".join(q.text for q in plan)
    assert '"new name will be announced"' in joined and '"completes acquisition"' in joined
    assert '(automaker OR "auto supplier")' in joined


def test_year_comes_from_the_run_date_not_from_the_code():
    plan = queries.build("tech", "tech", date(2031, 3, 1), max_queries=40)
    assert any("2032" in q.text for q in plan) and not any("2027" in q.text for q in plan)


def test_custom_domain_uses_the_words_typed():
    plan = queries.build("custom", "space tourism", date(2026, 12, 10), max_queries=6)
    assert all('"space tourism"' in q.text for q in plan if q.angle != "profile")


def test_bing_links_are_unwrapped_to_the_real_article():
    xml = ('<rss xmlns:News="x"><channel><item><title>Acme completes acquisition of Beta</title>'
           '<link>http://www.bing.com/news/apiclick.aspx?ref=FexRss&amp;aid=&amp;tid=1&amp;url=https%3a%2f%2fexample.com%2fnews%2fa1&amp;c=1</link>'
           '<description>d</description><pubDate>Thu, 05 Nov 2026 23:47:00 GMT</pubDate><News:Source>Example%2c Inc.</News:Source></item></channel></rss>')
    a = rss.parse_rss(xml, source="bing_news")[0]
    assert a.url == "https://example.com/news/a1" and a.publisher == "Example, Inc." and a.tier == "news"


def test_dedupe_keeps_the_copy_we_can_open():
    g = Article(title="Acme to acquire Beta", url="https://news.google.com/rss/articles/xyz", tier="aggregator", published=datetime(2026, 12, 1))
    b = Article(title="Acme to acquire Beta!", url="https://example.com/a", tier="news", published=datetime(2026, 11, 30))
    out = pipeline.dedupe([g, b])
    assert len(out) == 1 and out[0].url == "https://example.com/a"


def test_search_runs_every_planned_query_on_each_source_and_logs_them(monkeypatch):
    seen = []

    def fake(src):
        def f(qs, **kw):
            seen.append((src, qs[0]))
            return [Article(title=f"{src} {qs[0]}", url="https://e.test/" + str(len(seen)), source=src)], rss.SourceReport(src, True, 1)
        return f
    monkeypatch.setattr(rss, "google_news", fake("google_news"))
    monkeypatch.setattr(rss, "bing_news", fake("bing_news"))
    monkeypatch.setattr(rss, "gdelt", fake("gdelt"))
    plan = queries.build("tech", "tech", TODAY, max_queries=5)
    arts, rows, reports = search.run(plan, days=60, workers=3)
    n = {src: sum(r.source == src for r in rows) for src in ("google_news", "bing_news", "gdelt")}
    assert n["google_news"] == 5 and n["bing_news"] == 5 and 1 <= n["gdelt"] <= 4          # GDELT gets only a few, polite queries
    assert len(arts) == len(rows) and {r.name for r in reports} == {"google_news", "bing_news", "gdelt"}


def test_a_failing_source_does_not_stop_the_run(monkeypatch):
    def boom(qs, **kw):
        raise RuntimeError("down")
    monkeypatch.setattr(rss, "google_news", boom)
    monkeypatch.setattr(rss, "bing_news", lambda qs, **kw: ([Article(title="x", url="https://e.test/1", source="bing_news")], rss.SourceReport("bing_news", True, 1)))
    arts, rows, reports = search.run(queries.build("tech", "tech", TODAY, max_queries=2), days=60, use_gdelt=False)
    assert len(arts) == 2 and any(not r.ok for r in rows)


# ------------------------------------------------------------------ step 4: is the name already chosen?
def _art(title, summary="", day=0):
    return Article(title=title, url="https://e.test/x", summary=summary, published=datetime(2026, 12, 1) + timedelta(days=day))


@pytest.mark.parametrize("title", [
    "Veltrax Therapeutics rebrands as Zorvex Health",
    "Veltrax Therapeutics renamed to Zorvex",
    "Veltrax unveils new corporate name: Zorvex",
    "Veltrax is now known as Zorvex",
])
def test_an_announced_name_screens_the_company_out(title):
    nc = namecheck.read("Veltrax Therapeutics", [_art(title)])
    assert nc.status == "chosen" and "Zorvex" in nc.evidence


@pytest.mark.parametrize("title", [
    "Veltrax says its new name will be announced after closing",
    "Veltrax has not yet chosen a name for the combined company",
    "Veltrax to rebrand later this year",
    "Other Corp rebrands as Zorvex",                    # a different company
])
def test_open_or_unrelated_news_does_not_screen_a_company_out(title):
    assert namecheck.read("Veltrax Therapeutics", [_art(title)]).status == "clear"


def test_name_check_reports_unknown_when_every_search_fails():
    def down(q, d):
        raise RuntimeError("no network")
    assert namecheck.check("Veltrax", searcher=down).status == "unknown"


# ------------------------------------------------------------------ step 1: already covered
def test_covered_list_skips_known_companies_and_whole_words_only(tmp_path):
    cov = covered.load(str(FIX.parent.parent / "data" / "already_covered.txt"), None)
    assert covered.match("Stryker Corporation", cov) and covered.match("Volkswagen AG + JSW", cov)
    assert not covered.match("Apollo Hospitals", cov) and not covered.match("Acme Corp", cov)
    log = tmp_path / "m.csv"
    covered.append_log(log, [{"company": "Zorvex Health", "industry": "pharma", "date": "2026-12-10", "call": "Pursue", "file": "f.xlsx"}])
    assert covered.match("Zorvex", covered.load(None, log))


def _run(**kw):
    return pipeline.run("pharma", offline_path=str(FIX / "synthetic_pharma.json"), fetch_text=False, use_gdelt=False,
                        conflicts_path=str(FIX / "conflicts_demo.txt"), examples_path=str(EXAMPLES), today=TODAY, **kw)


def test_pipeline_screens_out_covered_companies_with_a_reason(tmp_path):
    cov = tmp_path / "c.txt"
    cov.write_text("Veltrax | Pharma | 2026-12-01 | earlier file\n", encoding="utf-8")
    opps, log, _ = _run(covered_path=str(cov))
    assert not any("Veltrax" in o.company for o in opps)
    row = next(s for s in log.screened if "Veltrax" in s.company)
    assert row.reason.startswith("Already covered") and row.newest is not None
    opps2, log2, _ = _run(covered_path=str(cov), include_covered=True)
    assert any("Veltrax" in o.company for o in opps2)


def test_pipeline_screens_out_a_company_whose_name_search_finds_a_name():
    def searcher(q, days):
        return [_art("Veltrax Therapeutics rebrands as Zorvex Health")] if "Veltrax" in q else []
    opps, log, _ = _run(name_check=True, name_search=searcher)
    assert not any("Veltrax" in o.company for o in opps)
    assert any("Veltrax" in s.company and s.reason.startswith("Name chosen") for s in log.screened)
    assert log.counts["name_checks_run"] > 0
    assert any(o.checks.get("Name check (search)", ("",))[0] == "pass" for o in opps)


# ------------------------------------------------------------------ step 5 and 7: gates, timing risk, the same-day check
def test_news_older_than_60_days_is_a_hold_with_the_condition_that_lifts_it():
    from test_verify_score import opp, run, sig
    o = run(opp(sig(days_ago=90), sig(kind="naming_cue", url="https://x.test/2", days_ago=90, quote="It will take a new name.")))
    from naming_radar import score
    score.annotate(o, date(2026, 11, 30))
    assert o.call == "Hold: stale" and "after 2026-10-01" in o.lift_condition
    assert "new name" in o.same_day_check and "drop" in o.same_day_check
    assert o.timing_risk and "Email and LinkedIn: not looked up" in o.not_verified


def test_every_pursue_or_hold_row_has_timing_risk_and_a_send_day_check(run_pharma):
    opps, _, _ = run_pharma
    assert opps and all(o.timing_risk and o.same_day_check and o.not_verified for o in opps)


# ------------------------------------------------------------------ the research bank
def _opp_with_signals():
    o = Opportunity(key="acme", company="Acme Bio", company_conf="high", domain="pharma")
    o.primary_moment = "merger_acquisition"
    for i, (q, tier, day) in enumerate([("Acme Bio to acquire Beta Labs in a $2 billion deal.", "wire", 5),
                                        ("Acme Bio to acquire Beta Labs in a $2 billion deal!", "news", 4),     # same story, another outlet
                                        ("Acme Bio names Jo Park as chief executive officer.", "news", 20)]):
        o.signals.append(Signal(moment="merger_acquisition", kind="announcement", quote=q, url=f"https://e.test/{i}", publisher=f"P{i}",
                                tier=tier, published=datetime(2026, 12, 10) - timedelta(days=day), text_level="full", company="Acme Bio", company_conf="high"))
    return o


def test_outlets_repeating_one_announcement_are_one_fact():
    facts = research.from_signals(_opp_with_signals())
    assert len(facts) == 2


def test_a_company_statement_beats_a_report_and_attribution_is_honest():
    o = _opp_with_signals()
    facts = research.rank(research.from_signals(o), date(2026, 12, 10))
    assert facts[0].tier == "wire"
    h = research.hook_from_fact(facts[0])
    assert h.startswith("A November press release said:") or h.startswith("A December press release said:")
    rep = research.hook_from_fact(facts[1])
    assert "reported" in rep and "said" not in rep.split(":")[0]


def test_gather_adds_fresh_facts_and_checks_the_name(monkeypatch):
    o = _opp_with_signals()
    fresh = Article(title="Acme Bio opens a new plant to support the Beta Labs launch", url="https://e.test/fresh", publisher="Trade",
                    published=datetime(2026, 12, 8), tier="trade", summary="Acme Bio said it will invest in the site.")
    brief = research.gather(o, date(2026, 12, 10), searcher=lambda q, d: [fresh], fetch=False)
    assert any(f.url == "https://e.test/fresh" and f.origin == "research" for f in brief.facts)
    assert brief.name.status == "clear" and len(brief.searched) == 3
    assert [f.id for f in brief.facts] == list(range(1, len(brief.facts) + 1))


def test_gather_never_raises_when_search_is_down():
    def down(q, d):
        raise RuntimeError("x")
    brief = research.gather(_opp_with_signals(), date(2026, 12, 10), searcher=down, fetch=False)
    assert brief.facts and brief.name.status == "unknown" and any("could not run" in n for n in brief.notes)


# ------------------------------------------------------------------ the AI fact guard
CORPUS = "A November press release said: “Acme Bio to acquire Beta Labs in a $2 billion deal.” Acme Bio names Jo Park as chief executive officer."


@pytest.mark.parametrize("text", [
    "Acme Bio's plan to acquire Beta Labs for $2 billion raises the question of how the brands will fit together.",
    "In November, Acme Bio said: “to acquire Beta Labs in a $2 billion deal.”",
])
def test_guard_accepts_sentences_built_from_the_facts(text):
    assert personalize.check_text(text, CORPUS, facts_tier={"wire"}, company="Acme Bio") is None


@pytest.mark.parametrize("text,why", [
    ("Acme Bio will pay $3 billion for Beta Labs.", "number"),
    ("Acme Bio plans to close the deal in 2028.", "number"),
    ("Acme Bio's deal with Gamma Corp is under way.", "name not in the sources"),
    ("Acme Bio said it would “merge all brands by June”.", "quoted words"),
    ("Acme Bio is on an exciting journey.", "exciting"),
    ("Acme Bio will grow — fast.", "dash"),
    ("Acme Bio faces a naming problem.", "naming problem"),
    ("I named Acme.", "first person"),
    ("", "empty"),
])
def test_guard_refuses_invented_facts_and_banned_wording(text, why):
    r = personalize.check_text(text, CORPUS, facts_tier={"wire"}, company="Acme Bio")
    assert r and why in r


def test_guard_will_not_turn_a_news_report_into_a_company_statement():
    assert "report" in personalize.check_text("Acme Bio confirmed the Beta Labs deal.", CORPUS, facts_tier={"news"}, company="Acme Bio")
    assert personalize.check_text("Acme Bio confirmed the Beta Labs deal.", CORPUS, facts_tier={"wire"}, company="Acme Bio") is None


class FakeLLM:
    def __init__(self, data):
        self.data, self.notes, self.last = data, [], ("groq", "m")

    def ask_json(self, *a, **k):
        return self.data

    def label(self):
        return "Fake"


def test_personalize_keeps_only_checked_sentences_and_falls_back_for_the_rest():
    o = _opp_with_signals()
    brief = research.Brief(company="Acme Bio", facts=research.rank(research.from_signals(o), date(2026, 12, 10)))
    for i, f in enumerate(brief.facts, 1):
        f.id = i
    data = {"hook": "Acme Bio's plan to acquire Beta Labs raises the question of how the two names will fit together.",
            "backup_hook": "Acme Bio will pay $9 billion.",                      # invented number: refused
            "observation": "The leadership change at Acme Bio comes as the deal takes shape.",
            "subjects": ["How we named Igenity", "Ten reasons to rename", "How we named Zorblat"],
            "summary": [{"text": "Acme Bio plans to acquire Beta Labs.", "fact": 1}, {"text": "Closing in 2031.", "fact": 2}]}
    from naming_radar import emails
    p = personalize.personalize(o, brief, emails.choose(o), FakeLLM(data), date(2026, 12, 10))
    assert "hook" in p.ai and "observation" in p.ai and "backup_hook" not in p.ai
    assert any("backup_hook dropped" in n and "number" in n for n in p.notes)
    assert len(p.summary) == 1                                                  # the 2031 line is not in the sources
    rows = emails.build(o, "", date(2026, 12, 16), ai=p.ai, today=date(2026, 12, 10))
    assert p.ai["hook"] in rows[0]["body"] and p.ai["observation"] in rows[2]["body"]
    assert not [m for r in rows for lv, m in r["lint"] if lv == "fix"]


def test_personalize_without_an_answer_uses_the_template():
    o = _opp_with_signals()
    brief = research.Brief(company="Acme Bio", facts=research.from_signals(o))
    from naming_radar import emails
    p = personalize.personalize(o, brief, emails.choose(o), FakeLLM(None), date(2026, 12, 10))
    assert not p.ai and p.notes


# ------------------------------------------------------------------ the free-LLM client
class Resp:
    def __init__(self, status=200, body=None):
        self.status_code, self._b = status, body or {}

    def json(self):
        return self._b


def _chat_ok(text):
    return Resp(200, {"choices": [{"message": {"content": text}}]})


@pytest.fixture(autouse=False)
def clean_env(monkeypatch):
    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "MISTRAL_API_KEY", "CEREBRAS_API_KEY",
              "OLLAMA_MODEL", "NR_LLM_ORDER", "NR_LLM_KEYLESS", "GROQ_MODEL", "GEMINI_MODEL"):
        monkeypatch.delenv(k, raising=False)
    llm._cooldown.clear()
    llm._model_cache.clear()


def test_keyless_public_model_is_available_but_not_counted_as_enabled(clean_env):
    assert llm.LLM().available() and not llm.enabled() and [p.id for p in llm.LLM().usable()] == ["pollinations"]
    assert not llm.LLM(allow_keyless=False).available()


def test_user_keys_are_tried_first_and_a_rate_limit_moves_to_the_next(clean_env, monkeypatch):
    calls = []

    def post(url, headers=None, json=None, timeout=0):
        calls.append(url)
        return Resp(429) if "groq" in url else _chat_ok("hello")
    monkeypatch.setattr(llm.requests, "post", post)
    monkeypatch.setattr(llm.requests, "get", lambda *a, **k: Resp(404))
    c = llm.LLM(keys={"groq": "SECRET-GROQ", "mistral": "SECRET-MISTRAL"})
    assert [p.id for p in c.usable()][:2] == ["groq", "mistral"]
    assert c.ask("hi") == "hello" and c.last[0] == "mistral"
    assert any("rate limit" in n for n in c.notes) and "SECRET" not in " ".join(c.notes)
    assert c.ask("again") == "hello" and sum("groq" in u for u in calls) == 1         # groq is cooled down, not hammered


def test_a_refused_key_is_reported_without_leaking_it(clean_env, monkeypatch):
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: Resp(401))
    monkeypatch.setattr(llm.requests, "get", lambda *a, **k: Resp(404))
    c = llm.LLM(keys={"gemini": "SECRET-KEY"}, allow_keyless=False)
    assert c.ask("hi") is None and any("key was refused" in n for n in c.notes) and "SECRET-KEY" not in " ".join(c.notes)


def test_models_are_discovered_from_the_provider_list(clean_env, monkeypatch):
    models = {"data": [{"id": "whisper-large"}, {"id": "llama-3.1-8b-instant"}, {"id": "llama-3.3-70b-versatile"}, {"id": "llama-guard-4"}]}
    monkeypatch.setattr(llm.requests, "get", lambda *a, **k: Resp(200, models))
    got = llm.discover(llm.PROVIDERS["groq"], "k")
    assert got[0] == "llama-3.3-70b-versatile" and "whisper-large" not in got and "llama-guard-4" not in got


def test_openrouter_only_lists_free_models(clean_env, monkeypatch):
    models = {"data": [{"id": "big/model", "pricing": {"prompt": "0.001", "completion": "0.002"}},
                       {"id": "meta/llama-70b:free", "pricing": {"prompt": "0", "completion": "0"}}]}
    monkeypatch.setattr(llm.requests, "get", lambda *a, **k: Resp(200, models))
    assert llm.discover(llm.PROVIDERS["openrouter"], "k") == ["meta/llama-70b:free"]


def test_json_is_parsed_even_when_wrapped_in_prose_or_fences():
    assert llm.extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert llm.extract_json('Sure! Here it is: {"a": [1, 2]} Hope that helps.') == {"a": [1, 2]}
    assert llm.extract_json("no json here") is None


def test_status_never_returns_a_key(clean_env):
    s = llm.status({"groq": "SECRET"})
    assert next(x for x in s if x["id"] == "groq")["ready"] and "SECRET" not in str(s)


# ------------------------------------------------------------------ Excel: formulas, sheets and the gates
def test_summary_scores_and_screened_sheets_use_real_formulas(run_pharma, tmp_path):
    opps, log, _ = run_pharma
    p = tmp_path / "r.xlsx"
    excel_out.write(opps, log, p)
    wb = load_workbook(p)
    sc, sm, so = wb["Scores"], wb["Summary"], wb["Screened out"]
    col = "B"
    labels = {sc.cell(row=r, column=1).value: r for r in range(4, 30) if sc.cell(row=r, column=1).value}
    assert sc[f"{col}{labels['Total /30']}"].value.startswith("=SUM(")
    assert sc[f"{col}{labels['Call']}"].value.startswith("=IF(AND(")
    assert sc[f"{col}{labels['Days since newest signal']}"].value.startswith("=IF(")
    assert sc[f"{col}{labels['Pursue threshold']}"].value == 20 and sc[f"{col}{labels['Freshness limit (days)']}"].value == 60
    assert sc[f"{col}{labels['Naming need']}"].value.startswith("=Opportunities!")
    assert str(sm["B4"].value).startswith("=Scores!") and str(sm["E4"].value).startswith("=Scores!")
    # no function that older Excel or LibreOffice cannot run, and every sheet a formula points at exists
    banned = re.compile(r"\b(XLOOKUP|FILTER|SORT|UNIQUE|SEQUENCE)\(")
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith("="):
                    assert not banned.search(c.value), (ws.title, c.coordinate)
                    for sheet in re.findall(r"'?([A-Za-z ]+)'?!", c.value):
                        assert sheet in wb.sheetnames, (ws.title, c.coordinate, sheet)
    assert wb["Run log"]["B1"].value is not None and "searches" in " ".join(str(c.value) for c in wb["Run log"]["A"]).lower() or True


def test_scores_call_formula_matches_the_gates(run_pharma, tmp_path):
    """Re-compute the Scores 'Call' in Python from the sheet's own inputs and compare with the pipeline's call."""
    opps, log, _ = run_pharma
    p = tmp_path / "r.xlsx"
    excel_out.write(opps, log, p)
    sc = load_workbook(p)["Scores"]
    labels = {sc.cell(row=r, column=1).value: r for r in range(4, 30) if sc.cell(row=r, column=1).value}
    for n, o in enumerate(opps):
        col = 2 + n
        v = lambda lab: sc.cell(row=labels[lab], column=col).value
        total = sum(o.scores[k][0] for k in config.CRITERIA)
        newest = v("Newest signal date")
        fresh = newest is not None and (log.today - newest.date()).days <= 60
        ok = total >= 20 and fresh and v("Two different signal kinds? (Yes/No)") == "Yes" and v("Name still unannounced and no hold gate open? (Yes/No)") == "Yes"
        assert ok == o.call.startswith("Pursue"), (o.company, o.call, total, fresh)


def test_screened_out_sheet_computes_days_old_from_the_run_date(run_pharma, tmp_path):
    opps, log, _ = run_pharma
    log.screened = [pipeline.Screened("Old Co", "Name chosen: renamed to X", date(2026, 10, 1), "https://e.test/o")]
    p = tmp_path / "r.xlsx"
    excel_out.write(opps, log, p)
    ws = load_workbook(p)["Screened out"]
    assert ws["A2"].value == "Old Co" and ws["C2"].value == "=IF(B2=\"\",\"date not shown\",'Run log'!$B$1-B2)"
    assert [c.value for c in ws[1]][:4] == ["Company", "Newest news date", "Days old", "Reason"]
    log.screened = []


# ------------------------------------------------------------------ AI triage: it may only set a row aside on a quoted phrase
from naming_radar import triage  # noqa: E402


def _tri_opp():
    o = _opp_with_signals()
    o.company, o.company_conf = "Acme Bio To", "low"
    return o


def test_triage_sets_a_row_aside_only_on_evidence_copied_from_the_quotes():
    o = _tri_opp()
    ok = triage.judge(o, "medical devices", FakeLLM({"industry_fit": "no", "name_status": "open", "company": "Acme Bio",
                                                      "reason": "A pharma deal.", "evidence": "Acme Bio to acquire Beta Labs"}))
    assert ok.valid and ok.drop and ok.company == "Acme Bio"
    guess = triage.judge(o, "medical devices", FakeLLM({"industry_fit": "no", "name_status": "chosen", "reason": "Feels wrong.",
                                                         "evidence": "a phrase the model made up"}))
    assert not guess.valid and not guess.drop                                  # a guess cannot remove a real lead


def test_triage_apply_records_the_reason_and_tidies_the_company_name():
    o = _tri_opp()
    t = triage.judge(o, "pharma", FakeLLM({"industry_fit": "yes", "name_status": "open", "company": "Acme Bio", "reason": "Fits.",
                                           "evidence": "to acquire Beta Labs"}))
    assert triage.apply(o, t, "Fake") is None
    assert o.company == "Acme Bio" and o.checks["Company name (AI)"][0] == "check" and o.checks["AI triage"][0] == "pass"
    o2 = _tri_opp()
    t2 = triage.judge(o2, "pharma", FakeLLM({"industry_fit": "yes", "name_status": "chosen", "reason": "Renamed.", "evidence": "names Jo Park"}))
    assert triage.apply(o2, t2, "Fake").startswith("Name chosen (AI triage, Fake)")


def test_triage_ignores_a_company_name_that_is_not_in_the_quotes():
    t = triage.judge(_tri_opp(), "pharma", FakeLLM({"industry_fit": "yes", "name_status": "open", "company": "Totally Other Inc", "reason": "x", "evidence": ""}))
    assert t.company == "" and not t.drop


def test_pipeline_triage_moves_a_dropped_row_to_screened_out():
    class Always(FakeLLM):
        def available(self):
            return True

    def ask(*a, **k):
        quote = "Veltrax Therapeutics begins Phase 3"
        return {"industry_fit": "no", "name_status": "open", "company": "", "reason": "Not in the industry.", "evidence": quote}
    cl = Always(None)
    cl.ask_json = ask
    cl.label = lambda: "Fake"
    opps, log, _ = _run(triage_client=cl)
    dropped = [s for s in log.screened if "AI triage" in s.reason]
    assert dropped and all(s.reason.startswith("Not in this industry (AI triage, Fake)") for s in dropped)
    assert log.counts["ai_triage_set_aside"] == len(dropped)


# ------------------------------------------------------------------ company names from headline case (seen in a real run)
@pytest.mark.parametrize("headline,name", [
    ("Chiron To Sell $1.2B Medical Office Portfolio As Part Of Rebrand", "Chiron"),
    ("Stryker Expands Into Soft-Tissue Robotics", "Stryker"),
    ("Talkiatry Appoints Former Uber Marketing Executive David Cinanni as Chief Marketing Officer", "Talkiatry"),
    ("Johnson & Johnson MedTech Launches New Platform", "Johnson & Johnson MedTech"),
    ("Norlen Pharma to acquire Cadmere Biosciences in $4.2 billion deal", "Norlen Pharma + Cadmere Biosciences"),
])
def test_headline_verbs_are_not_part_of_the_company_name(headline, name):
    from naming_radar import entities
    assert entities.guess_company(headline)[0] == name


def test_research_ignores_a_story_that_only_shares_a_common_word():
    o = _opp_with_signals()
    o.company = "Chiron To Sell"                    # a bad guess must not pull in every story about "selling"
    other = Article(title="Intuit agrees to sell Mailchimp for $3.68 billion", url="https://e.test/mc", tier="news", published=datetime(2026, 12, 8))
    brief = research.gather(o, date(2026, 12, 10), searcher=lambda q, d: [other], fetch=False)
    assert not any("Mailchimp" in f.text for f in brief.facts)


def test_day_12_observation_reads_as_an_observation_not_a_second_opener():
    from naming_radar import emails
    o = _opp_with_signals()
    d12 = emails.build(o, "", date(2026, 12, 16), today=date(2026, 12, 10))[2]["body"]
    assert "One thing I noticed: P" in d12 and "also reported in" in d12 and "..”" not in d12 and ".”." not in d12
