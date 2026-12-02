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
    feeds = []
    fp = Path(a.feeds or _p("data/feeds.txt"))
    if fp.exists():
        feeds = [l.strip() for l in fp.read_text().splitlines() if l.strip() and not l.startswith("#")]
    elif not a.offline:
        feeds = rss.DEFAULT_FEEDS
    opps, log, _ = pipeline.run(
        a.domain, days=a.days, offline_path=a.offline, extra_queries=a.extra_query or [], use_gdelt=not a.no_gdelt,
        feeds=feeds, use_sec=a.sec, fetch_text=not a.no_fetch, conflicts_path=a.conflicts or _p("data/conflicts.txt"),
        examples_path=a.examples or _p("data/Brand_Acumen_Past_Naming_Examples.xlsx"), apollo=a.apollo,
        brand_check=a.brand_check, today=date.fromisoformat(a.today) if a.today else None)
    out = a.out or _p(f"output/Naming_Opportunities_{a.domain.replace(' ', '_')}_{log.today.isoformat()}.xlsx")
    banner = ("SYNTHETIC TEST DATA: companies and events are invented to test the tool." if any(o.synthetic for o in opps) else "")
    excel_out.write(opps, log, out, banner=banner)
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


def cmd_draft(a) -> int:
    from . import approvals, drafts, llm
    approved, meta, problems = approvals.read_approved(a.xlsx)
    for p in problems:
        print("!", p)
    if not approved:
        return 1
    sender = a.sender or os.environ.get("NR_SENDER", "Shubham Limbachiya")
    today = date.fromisoformat(a.start) if a.start else date.today()
    polish = llm.polish if (a.polish and llm.enabled()) else None
    if a.polish and not llm.enabled():
        print("! --polish needs OLLAMA_MODEL or GEMINI_API_KEY. Using plain templates.")
    out = a.out or str(Path(a.xlsx).with_suffix("")) + "_Outreach_Drafts.docx"
    drafts.write(approved, out, sender=sender, start=today, domain=meta.get("domain", ""),
                 synthetic=bool(meta.get("synthetic")), polish=polish)
    print(f"Wrote {out} ({len(approved)} compan{'y' if len(approved) == 1 else 'ies'})")
    for ap in approved:
        for w in ap.warnings:
            print(f"  ! {ap.opp.company}: {w}")
    return 0


def cmd_demo(a) -> int:
    """Whole flow on SYNTHETIC fixtures: find -> approve every row -> draft."""
    from openpyxl import load_workbook
    ns = argparse.Namespace(domain="pharma", days=14, out=_p("output/DEMO_Naming_Opportunities.xlsx"),
                            offline=_p("tests/fixtures/synthetic_pharma.json"), extra_query=[], no_gdelt=True, sec=False,
                            no_fetch=True, conflicts=_p("tests/fixtures/conflicts_demo.txt"), examples=None, feeds=None,
                            apollo=False, brand_check=False, today="2026-11-30")
    cmd_find(ns)
    wb = load_workbook(ns.out)
    ws = wb["Opportunities"]
    for r in range(5, ws.max_row + 1):
        if ws.cell(row=r, column=1).value:
            ws.cell(row=r, column=2, value="Yes")
    wb.save(ns.out)
    return cmd_draft(argparse.Namespace(xlsx=ns.out, out=_p("output/DEMO_Outreach_Drafts.docx"), sender=None, start="2026-11-30", polish=False))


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
    f.add_argument("--days", type=int, default=14)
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
    d.add_argument("--polish", action="store_true", help="optional wording polish via Ollama or Gemini")
    d.set_defaults(fn=cmd_draft)
    m = sub.add_parser("demo", help="Run the whole flow on synthetic test data")
    m.set_defaults(fn=cmd_demo)
    t = sub.add_parser("selftest", help="Run tests; add --live to probe the real sources from your computer")
    t.add_argument("--live", action="store_true")
    t.set_defaults(fn=cmd_selftest)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
