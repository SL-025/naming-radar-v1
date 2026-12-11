from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _p(rel: str) -> str:
    return str(ROOT / rel)


def cmd_find(a) -> int:
    from . import excel_out, pipeline
    from .sources import rss
    feeds = [] if a.offline else (rss.read_feed_file(a.feeds or _p("data/feeds.txt")) or rss.DEFAULT_FEEDS)
    master = a.master_log or _p("output/master_log.csv")
    opps, log, _ = pipeline.run(
        a.domain, days=a.days, offline_path=a.offline, extra_queries=a.extra_query or [], use_gdelt=not a.no_gdelt,
        feeds=feeds, use_sec=a.sec, fetch_text=not a.no_fetch, conflicts_path=a.conflicts or _p("data/conflicts.txt"),
        examples_path=a.examples or _p("data/Brand_Acumen_Past_Naming_Examples.xlsx"), apollo=a.apollo,
        brand_check=a.brand_check, today=date.fromisoformat(a.today) if a.today else None,
        max_queries=a.max_queries, use_bing=not a.no_bing, covered_path=_p("data/already_covered.txt"), master_log=master,
        include_covered=a.include_covered, name_check=False if a.no_name_check else None, requested=a.requested or 0,
        keep_research_only=a.keep_research_only or None, triage_client=_client(a),
        scope=a.scope, budget_seconds=a.budget or None, strict_domain=not a.loose_domain)
    out = a.out or _p(f"output/Naming_Opportunities_{a.domain.replace(' ', '_')}_{log.today.isoformat()}.xlsx")
    banner = ("SYNTHETIC TEST DATA: companies and events are invented to test the tool." if any(o.synthetic for o in opps) else "")
    excel_out.write(opps, log, out, banner=banner)
    if not a.offline and not banner:   # the master log is what the next run reads first, so test data never goes in it
        from . import covered
        covered.append_log(master, [{"company": o.company, "industry": log.domain_input, "date": log.today.isoformat(),
                                     "call": o.call, "file": Path(out).name}
                                    for o in opps if o.call.startswith(("Pursue", "Hold")) or o.call == "Find contact first"])
    print(f"Domain: {log.domain_input} -> profile '{log.domain}'")
    for s in log.sources:
        print(f"  source {s.name}: {'OK' if s.ok else 'FAILED'} ({s.count}) {s.note}")
    print("  " + ", ".join(f"{k}={v}" for k, v in log.counts.items()))
    for n in log.notes:
        print("  note:", n)
    print(f"Wrote {out}")
    if not opps:
        print("No opportunities found. Check the Run log sheet, widen --days, or add --extra-query.")
    return 0


def _client(a):
    """The free-LLM handle for --ai, or None. Keys come from environment variables (see `llm-check`)."""
    from . import llm
    if not getattr(a, "ai", False):
        return None
    c = llm.LLM(allow_keyless=not a.no_keyless)
    if not c.available():
        print("! --ai needs a free key (GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, MISTRAL_API_KEY) or OLLAMA_MODEL. "
              "Run `python -m naming_radar llm-check`. Using plain templates.")
        return None
    if not c.keyed():
        print("  note: no key set, so the no-key public model (Pollinations) is used. Only public company facts are sent. "
              "Add a free key for better quality, or pass --no-keyless to stay offline.")
    return c


def cmd_draft(a) -> int:
    from . import approvals, drafts
    approved, meta, problems = approvals.read_approved(a.xlsx)
    for p in problems:
        print("!", p)
    if not approved:
        return 1
    sender = a.sender or os.environ.get("NR_SENDER", "")
    today = date.today()
    start = date.fromisoformat(a.start) if a.start else today
    client = _client(a)
    out = a.out or str(Path(a.xlsx).with_suffix("")) + ("_EOY" if any(x.eoy for x in approved) else "") + "_Outreach_Drafts.docx"
    nr = approvals.read_not_recommended(a.xlsx, today)
    drafts.write(approved, out, sender=sender, start=start, domain=meta.get("domain", ""), synthetic=bool(meta.get("synthetic")),
                 client=client, live=not a.no_research, requested=int(meta.get("requested") or 0), not_recommended=nr,
                 today=today, csv_path=(str(Path(out).with_suffix(".csv")) if a.csv else None))
    print(f"Wrote {out} ({len(approved)} compan{'y' if len(approved) == 1 else 'ies'})" + (f" and {Path(out).with_suffix('.csv').name}" if a.csv else ""))
    for ap in approved:
        for w in ap.warnings:
            print(f"  ! {ap.opp.company}: {w}")
    if client and client.last[0]:
        print("  wording model:", client.label())
    return 0


def cmd_recheck(a) -> int:
    """Same-day check (scraping guide, step 7): for each approved row, search again for an announced name."""
    from . import approvals, namecheck
    approved, _, problems = approvals.read_approved(a.xlsx)
    for p in problems:
        print("!", p)
    results = namecheck.check_many([ap.opp.company for ap in approved], days=90)
    bad = 0
    for ap in approved:
        r = results[ap.opp.company]
        flag = {"chosen": "DROP", "clear": "ok", "unknown": "?"}[r.status]
        bad += r.status == "chosen"
        print(f"  [{flag}] {ap.opp.company}: {r.detail()[:200]}")
    print("Done." + (f" {bad} company/companies look named: drop them and tell the team." if bad else " No announced name found. Still read each company's news page."))
    return 0


def cmd_llm_check(a) -> int:
    from . import llm
    print("Free LLM providers (a key is only needed for the ones marked 'key'):")
    for s in llm.status():
        print(f"  [{'READY' if s['ready'] else '  -  '}] {s['id']:<13} {s['label']}" + (f"   get a free key: {s['signup']}" if s["signup"] and not s["ready"] else ""))
    c = llm.LLM(allow_keyless=not a.no_keyless)
    if not c.available():
        print("Nothing is ready. Set one key, for example:  $env:GROQ_API_KEY=\"...\"   (PowerShell)   or   export GROQ_API_KEY=...")
        return 1
    r = c.ask("Reply with exactly: OK")
    print(("Test call OK via " + c.label()) if r else "Test call FAILED: " + "; ".join(c.notes[-3:]))
    return 0 if r else 1


def cmd_demo(a) -> int:
    """Whole flow on SYNTHETIC fixtures: find -> approve every row -> draft."""
    from openpyxl import load_workbook
    ns = argparse.Namespace(domain="pharma", days=14, out=_p("output/DEMO_Naming_Opportunities.xlsx"),
                            offline=_p("tests/fixtures/synthetic_pharma.json"), extra_query=[], no_gdelt=True, sec=False,
                            no_fetch=True, conflicts=_p("tests/fixtures/conflicts_demo.txt"), examples=None, feeds=None,
                            apollo=False, brand_check=False, today="2026-11-30", max_queries=24, no_bing=False,
                            include_covered=False, no_name_check=True, requested=0, master_log=None, ai=False, no_keyless=False,
                            keep_research_only=True)
    cmd_find(ns)
    wb = load_workbook(ns.out)
    ws = wb["Opportunities"]
    for r in range(5, ws.max_row + 1):
        if ws.cell(row=r, column=1).value:
            ws.cell(row=r, column=2, value="Yes")
    wb.save(ns.out)
    return cmd_draft(argparse.Namespace(xlsx=ns.out, out=_p("output/DEMO_Outreach_Drafts.docx"), sender=None, start="2026-11-30",
                                        ai=False, no_keyless=False, no_research=True, csv=False))


def cmd_selftest(a) -> int:
    from . import config
    ok = True
    if a.live:
        from . import http
        from .sources import edgar, rss, trials
        print("LIVE source check (run this on your own computer). Needs internet.")
        if "set NR_USER_AGENT" in config.USER_AGENT:
            print("  ! NR_USER_AGENT is not set. SEC EDGAR may reject you. Example:\n"
                  '      export NR_USER_AGENT="Your Name your.email@example.com"')
        checks = [
            ("Google News RSS", lambda: rss.google_news(['merger "to acquire"'], days=7)),
            ("GDELT DOC API", lambda: rss.gdelt(['"to acquire"'], days=3, limit_per_query=5)),
            ("ClinicalTrials.gov v2", lambda: trials.fetch(max_pages=1, page_size=100)),
            ("SEC EDGAR full-text", lambda: edgar.fetch(['"SpinCo"'], days=60)),
            ("Press-release feed", lambda: rss.feeds(rss.DEFAULT_FEEDS[:1])),
        ]
        for name, fn in checks:
            try:
                items, rep = fn()
            except Exception as e:  # noqa: BLE001
                ok = False
                print(f"  FAILED {name}: {type(e).__name__}: {str(e)[:100]}")
                continue
            if not rep.ok:
                ok = False
                print(f"  FAILED {name}: {rep.note[:160]}")
            elif not items:
                print(f"  EMPTY  {name}: reachable but 0 matching items (can be normal for a narrow query, e.g. ClinicalTrials with no trial in the 6-24 month window)")
            else:
                print(f"  OK     {name}: {len(items)} item(s), e.g. {items[0].title[:70]!r}")
        return 0 if ok else 1
    import pytest
    return pytest.main(["-q", _p("tests")])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="naming_radar", description="Find, verify and score naming opportunities; draft outreach.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("find", help="Stage 1: search, verify, score -> Excel for human review")
    f.add_argument("--domain", required=True, help='e.g. pharma, medical, tech, "new phones", automobile, or any word')
    f.add_argument("--days", type=int, default=60, help="look-back and freshness limit in days (default 60)")
    f.add_argument("--requested", type=int, help="how many opportunities you want (a target; the list is never padded)")
    f.add_argument("--max-queries", type=int, default=24, help="how many event searches to run (default 24)")
    f.add_argument("--ai", action="store_true", help="free-LLM triage of each candidate (can only set a row aside on a quoted phrase)")
    f.add_argument("--no-keyless", action="store_true", help="with --ai, never use the no-key public model")
    f.add_argument("--keep-research-only", action="store_true", help="keep one-signal rows in the Opportunities sheet (default: list them in Screened out)")
    f.add_argument("--scope", choices=["us", "english", "world"], default="world",
                   help="where to look: us (event searches only), english (+ trade and business press by name, + place words for every region), "
                        "world (+ local-language searches, listed as unverified leads). Default world")
    f.add_argument("--budget", type=int, default=480, metavar="SECONDS",
                   help="stop starting new searches after this many seconds (0 = no limit). The most valuable searches run first. Default 480")
    f.add_argument("--loose-domain", action="store_true",
                   help="keep search results that never mention the domain (default: they are dropped as off-domain)")
    f.add_argument("--no-bing", action="store_true", help="skip Bing News")
    f.add_argument("--include-covered", action="store_true", help="do not skip companies already covered")
    f.add_argument("--no-name-check", action="store_true", help="skip the '<company> new name' search")
    f.add_argument("--master-log", help="CSV of companies already reported (default output/master_log.csv)")
    f.add_argument("--out")
    f.add_argument("--offline", help="JSON fixture instead of live sources")
    f.add_argument("--extra-query", action="append")
    f.add_argument("--no-gdelt", action="store_true")
    f.add_argument("--sec", action="store_true", help="also search SEC EDGAR (experimental)")
    f.add_argument("--no-fetch", action="store_true", help="do not open article pages")
    f.add_argument("--conflicts")
    f.add_argument("--examples")
    f.add_argument("--feeds")
    f.add_argument("--apollo", action="store_true", help="use Apollo for missing contacts (needs APOLLO_API_KEY)")
    f.add_argument("--brand-check", action="store_true", help="check drug names against openFDA")
    f.add_argument("--today", help=argparse.SUPPRESS)
    f.set_defaults(fn=cmd_find)
    d = sub.add_parser("draft", help="Stage 2: approved rows -> Word outreach drafts")
    d.add_argument("--xlsx", required=True)
    d.add_argument("--out")
    d.add_argument("--sender")
    d.add_argument("--start", help="Day 0 date, YYYY-MM-DD (default today)")
    d.add_argument("--ai", action="store_true", help="company-specific wording from a free LLM (see llm-check)")
    d.add_argument("--no-keyless", action="store_true", help="with --ai, never use the no-key public model")
    d.add_argument("--no-research", action="store_true", help="do not search the news again; use only the workbook's facts")
    d.add_argument("--csv", action="store_true", help="also write a mail-merge CSV (no email addresses are looked up)")
    d.set_defaults(fn=cmd_draft)
    rc = sub.add_parser("recheck", help="Same-day check: search again for an announced name on every approved row")
    rc.add_argument("--xlsx", required=True)
    rc.set_defaults(fn=cmd_recheck)
    lc = sub.add_parser("llm-check", help="Show which free LLM providers are set up and test one")
    lc.add_argument("--no-keyless", action="store_true")
    lc.set_defaults(fn=cmd_llm_check)
    m = sub.add_parser("demo", help="Run the whole flow on synthetic test data")
    m.set_defaults(fn=cmd_demo)
    t = sub.add_parser("selftest", help="Run tests; add --live to probe the real sources from your computer")
    t.add_argument("--live", action="store_true")
    t.set_defaults(fn=cmd_selftest)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
