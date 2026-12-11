"""Write the review workbook. The human edits this file, sets Approve = Yes, and stage 2 reads it back."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from . import config, schedule
from .contacts import confirm_link
from .model import Opportunity
from .pipeline import RunLog
from .serialize import to_dict
from .texts import WHY_NAME_NEEDED, WHY_NOW

FONT = "Arial"
HDR_FILL = PatternFill("solid", start_color="1F3864")
FILL = {"Pursue + flag to leadership": "C6E0B4", "Pursue": "E2EFDA", "Find contact first": "FFF2CC",
        "Hold: ask Kim first": "F8CBAD", "Hold: wait": "FCE4D6", "Hold: stale": "FCE4D6", "Hold: below 20": "EDEDED",
        "Hold: conflict": "F4B084", "Research only": "EDEDED", "TEST DATA": "D9D2E9"}
thin = Side(style="thin", color="BFBFBF")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)

COLS = [  # (header, width)
    ("#", 8), ("Approve\n(Yes / No / Hold)", 12), ("Call", 20), ("Score\n(/30)", 8), ("Playbook\nthreshold", 16),
    ("Company / target", 26), ("What needs a name", 22), ("Naming moment", 22),
    ("How: what happened (verbatim from source)", 60), ("Why a name is needed", 40), ("When: window and timing", 34),
    ("Why reach out now", 40), ("Person to reach", 22), ("Role", 24), ("Business email\n(only if printed in source)", 26),
    ("Contact notes and where to confirm", 44), ("Source link(s)", 44), ("Source date(s)", 16),
    ("Checks (summary)", 44), ("Entry offer", 26), ("Similar past example", 40), ("Before using the example", 30),
    ("Naming need", 9), ("Timing", 9), ("Budget and scale", 9), ("Decision-maker", 9), ("Credential fit", 9),
    ("Conflict-free", 9), ("Total (formula)", 9), ("Score reasons", 60), ("Why held", 34), ("Your notes", 30),
    ("Timing risk", 40), ("Same-day check (every send day)", 44), ("What lifts the hold", 40), ("Not verified", 44),
    ("Found by searches aimed at", 26), ("Independent publishers (count: names)", 40),
]
SCORE_COLS = list(range(23, 29))  # W..AB (1-based)


def _style_header(ws, row, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF", size=10)
        cell.fill = HDR_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        cell.border = BORDER


def _fmt_checks(o: Opportunity) -> str:
    sym = {"pass": "OK", "check": "CHECK", "fail": "FAIL"}
    return "\n".join(f"[{sym.get(v[0], v[0])}] {k}: {v[1]}" for k, v in o.checks.items() if not k.startswith("_"))


def _dates(o: Opportunity) -> str:
    ds = sorted({s.published.date().isoformat() for s in o.signals if s.published})
    return ", ".join(ds)



def _region_label(rid: str) -> str:
    from .regions import REGIONS
    return REGIONS[rid].label if rid in REGIONS else (rid or "")


def _where_found(o) -> str:
    ids = []
    for s in o.signals:
        for r in (s.extra or {}).get("regions") or ["us"]:
            if r not in ids:
                ids.append(r)
    return ", ".join(_region_label(r) for r in ids)


def _publishers(o) -> str:
    """How many different publishers carry the signals (a second independent outlet makes a signal better verified)."""
    from urllib.parse import urlparse
    names: dict[str, str] = {}
    for s in o.signals:
        host = (urlparse(s.url).hostname or "").lower().removeprefix("www.")
        key = (s.publisher or host).strip().lower()
        if key:
            names.setdefault(key, s.publisher or host)
    return f"{len(names)}: " + ", ".join(sorted(names.values()))[:200] if names else ""

def write(opps: list[Opportunity], log: RunLog, path: str | Path, *, banner: str = "") -> Path:
    wb = Workbook()
    # ---------------- Read Me
    rm = wb.active
    rm.title = "Read Me"
    lines = [
        (f"Naming Radar: {log.domain_input} (checked {log.today.isoformat()})", True),
        (banner, bool(banner)),
        ("How to use this file", True),
        ("1. Open the Opportunities sheet. Rows are sorted: pursue first, then holds, then research-only.", False),
        ("2. Open each Source link. Confirm the quote is really there and still current. Confirm the person on the company website.", False),
        ("3. Fix anything wrong directly in the sheet (company, product, person, role, email, scores). Your edits are what the drafts use.", False),
        ("4. Set Approve to Yes for rows you want drafts for. Leave blank or No for the rest. Hold keeps the row for later.", False),
        ("5. Run: python -m naming_radar draft --xlsx <this file>   (creates the Word outreach file: first email, Day 5 follow-up, Day 12 final note).", False),
        ("Rules built in (Playbook, 6 Oct 2026)", True),
        ("Score each opportunity 1 to 5 on six criteria. Pursue at 20 or more out of 30. Flag 25 or more to leadership.", False),
        ("One signal starts research; two different kinds of signal justify outreach.", False),
        ("New CEO or CMO: wait 4 to 6 weeks after they start.", False),
        ("Public information only. Never scrape LinkedIn or people-search sites. Business contact details only. Emails are never guessed.", False),
        ("Check conflicts first. Never point out a naming problem bluntly. Describe past projects as approved and confirm client permission.", False),
        ("Scores are rule-based ESTIMATES. Overwrite any score; the total and threshold recalculate.", False),
        ("What this file is NOT", True),
        ("It is not a verdict. A person must open the sources and approve each row before any email is drafted or sent.", False),
        ("Colour key for Call", True),
    ]
    for i, (t, b) in enumerate(lines, 1):
        c = rm.cell(row=i, column=1, value=t)
        c.font = Font(name=FONT, bold=b, size=12 if i == 1 else 10, color="C00000" if (t == banner and banner) else "000000")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    r = len(lines) + 1
    for call, colr in FILL.items():
        c = rm.cell(row=r, column=1, value=call)
        c.fill = PatternFill("solid", start_color=colr)
        c.font = Font(name=FONT, size=10)
        r += 1
    rm.column_dimensions["A"].width = 130

    # ---------------- Opportunities
    ws = wb.create_sheet("Opportunities")
    ws.cell(row=1, column=1, value=f"Naming opportunities: {log.domain_input}, worldwide (checked {log.today.isoformat()})").font = Font(name=FONT, bold=True, size=12)
    ws.cell(row=2, column=1, value=(banner or "Scores are my estimates against the six Playbook criteria (1 to 5 each). Pursue 20+, flag 25+. Open every source before approving.")).font = Font(name=FONT, italic=True, size=9, color="C00000" if banner else "595959")
    hdr_row = 4
    for i, (h, w) in enumerate(COLS, 1):
        ws.cell(row=hdr_row, column=i, value=h)
        ws.column_dimensions[get_column_letter(i)].width = w
    _style_header(ws, hdr_row, len(COLS))
    ws.row_dimensions[hdr_row].height = 42
    ws.freeze_panes = ws.cell(row=hdr_row + 1, column=7)

    for n, o in enumerate(opps, 1):
        r = hdr_row + n
        mom = config.MOMENTS[o.primary_moment]
        main = next((s for s in o.signals if s.moment == o.primary_moment and s.kind not in ("leadership", "naming_cue")), o.signals[0])
        uniq, seen_q = [], set()
        for s in o.signals:
            if (s.quote, s.url) not in seen_q:
                seen_q.add((s.quote, s.url))
                uniq.append(s)
        how = "\n\n".join(f"“{s.quote}” ({s.publisher or 'source'}, {s.published.date().isoformat() if s.published else 'no date'})"
                          for s in uniq[:4])
        when = f"{mom['label']}: typical lead time {mom['lead']}."
        if o.earliest_outreach:
            when += f" Earliest outreach after the new-leader wait: {o.earliest_outreach.isoformat()}."
        pcd = next((s.extra.get("primary_completion") for s in o.signals if s.extra.get("primary_completion")), "")
        if pcd:
            when += f" Trial primary completion {pcd}."
        c = o.contact
        notes = c.note
        if c.kind != "named_in_source" or not c.name:
            notes += f"  Find: {confirm_link(o.company, mom['contact_roles'][0])}"
        ex = o.example
        ex_txt = f"{ex['name']} for {ex['client']}: {ex['what']}  [fit: {ex['fit']}, evidence level {ex['level']}]" if ex else "None similar enough in the workbook"
        row = [
            o.id, None, o.call, None, None, o.company, o.product or "(not named: confirm)", mom["label"], how,
            (WHY_NAME_NEEDED[o.primary_moment] + (("\n\nAnalyst note: " + o.analyst_note) if o.analyst_note else "")), when, WHY_NOW[o.primary_moment], c.name, c.role, c.email, notes,
            "\n".join(dict.fromkeys(s.url for s in o.signals)), _dates(o), _fmt_checks(o), o.entry_offer.capitalize(), ex_txt,
            ex.get("caution", "") if ex else "",
        ]
        for j, v in enumerate(row, 1):
            ws.cell(row=r, column=j, value=v)
        names = config.CRITERIA
        for k, nm in enumerate(names):
            sc = o.scores.get(nm, (0, ""))
            cell = ws.cell(row=r, column=SCORE_COLS[0] + k, value=sc[0])
            cell.font = Font(name=FONT, color="0000FF", size=10)  # blue = editable input
        ws.cell(row=r, column=29, value=f"=SUM({get_column_letter(23)}{r}:{get_column_letter(28)}{r})")
        ws.cell(row=r, column=4, value=f"=AC{r}")
        ws.cell(row=r, column=5, value=f'=IF(C{r}="Research only","one signal kind: research only",IF(D{r}>=25,"25+ flag to leadership",IF(D{r}>=20,"20+ pursue","below 20: hold")))')
        ws.cell(row=r, column=30, value="\n".join(f"{nm}: {o.scores[nm][0]}: {o.scores[nm][1]}" for nm in names if nm in o.scores))
        ws.cell(row=r, column=31, value=o.why_hold)
        ws.cell(row=r, column=32, value="")
        ws.cell(row=r, column=33, value=o.timing_risk)
        ws.cell(row=r, column=34, value=o.same_day_check)
        ws.cell(row=r, column=35, value=o.lift_condition)
        ws.cell(row=r, column=36, value=o.not_verified)
        ws.cell(row=r, column=37, value=_where_found(o))
        ws.cell(row=r, column=38, value=_publishers(o))
        for j in range(1, len(COLS) + 1):
            cell = ws.cell(row=r, column=j)
            if not (SCORE_COLS[0] <= j <= SCORE_COLS[-1]):
                cell.font = Font(name=FONT, size=10)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            cell.border = BORDER
        ws.cell(row=r, column=3).fill = PatternFill("solid", start_color=FILL.get(o.call, "FFFFFF"))
        ws.cell(row=r, column=2).fill = PatternFill("solid", start_color="FFFFCC")  # input cell
        # size the row to its longest wrapped cell so no text is hidden (about 1.15 characters per width unit)
        import math
        need = 1
        for j, (_, w) in enumerate(COLS, 1):
            v = ws.cell(row=r, column=j).value
            if isinstance(v, str) and not v.startswith("="):
                need = max(need, sum(max(1, math.ceil(len(part) / max(1.0, w * 1.15))) for part in v.split("\n")))
        ws.row_dimensions[r].height = min(400, max(60, 13 * need))
    last = hdr_row + max(len(opps), 1)
    dv = DataValidation(type="list", formula1='"Yes,No,Hold"', allow_blank=True, showErrorMessage=True,
                        errorTitle="Approve", error="Choose Yes, No or Hold")
    ws.add_data_validation(dv)
    dv.add(f"B{hdr_row + 1}:B{last + 50}")
    ws.auto_filter.ref = f"A{hdr_row}:{get_column_letter(len(COLS))}{last}"

    # ---------------- Scores (one column per company, real formulas) and Summary (linked to Scores)
    sco = wb.create_sheet("Scores")
    labels = [("Naming need", None), ("Timing", None), ("Budget and scale", None), ("Decision-maker", None),
              ("Credential fit", None), ("Conflict-free", None), ("Total /30", None), ("Pursue threshold", None),
              ("Flag threshold", None), ("Meets pursue score?", None), ("Flag to leadership?", None), ("Run date", None),
              ("Newest signal date", None), ("Days since newest signal", None), ("Freshness limit (days)", None),
              ("Meets freshness?", None), ("Two different signal kinds? (Yes/No)", None),
              ("Name still unannounced and no hold gate open? (Yes/No)", None), ("Call", None)]
    sco.cell(row=1, column=1, value="Scores: one column per company. Blue = input you can change. Black = formula. Scores are edited on the Opportunities sheet and flow here.").font = Font(name=FONT, italic=True, size=9)
    sco.cell(row=3, column=1, value="Company")
    for i, (lab, _) in enumerate(labels):
        c = sco.cell(row=4 + i, column=1, value=lab)
        c.font = Font(name=FONT, bold=True, size=10)
        c.border = BORDER
    nrow = {lab: 4 + i for i, (lab, _) in enumerate(labels)}      # row number of each label
    crit_letters = [get_column_letter(SCORE_COLS[0] + k) for k in range(6)]
    for n, o in enumerate(opps):
        col = 2 + n
        L = get_column_letter(col)
        orow = hdr_row + 1 + n
        sco.cell(row=3, column=col, value=o.company)
        for k, nm in enumerate(config.CRITERIA):
            sco.cell(row=nrow[nm], column=col, value=f"=Opportunities!{crit_letters[k]}{orow}")
        R = nrow
        sco.cell(row=R["Total /30"], column=col, value=f"=SUM({L}{R['Naming need']}:{L}{R['Conflict-free']})")
        sco.cell(row=R["Pursue threshold"], column=col, value=config.PURSUE_AT)
        sco.cell(row=R["Flag threshold"], column=col, value=config.FLAG_LEADERSHIP_AT)
        sco.cell(row=R["Meets pursue score?"], column=col, value=f'=IF({L}{R["Total /30"]}>={L}{R["Pursue threshold"]},"Yes","No")')
        sco.cell(row=R["Flag to leadership?"], column=col, value=f'=IF({L}{R["Total /30"]}>={L}{R["Flag threshold"]},"Yes","No")')
        sco.cell(row=R["Run date"], column=col, value=log.today)
        newest = o.checks.get("_newest")
        sco.cell(row=R["Newest signal date"], column=col, value=newest)
        sco.cell(row=R["Days since newest signal"], column=col, value=f'=IF({L}{R["Newest signal date"]}="","not shown",{L}{R["Run date"]}-{L}{R["Newest signal date"]})')
        sco.cell(row=R["Freshness limit (days)"], column=col, value=config.FRESH_DAYS)
        sco.cell(row=R["Meets freshness?"], column=col, value=f'=IF({L}{R["Newest signal date"]}="","No",IF({L}{R["Days since newest signal"]}<={L}{R["Freshness limit (days)"]},"Yes","No"))')
        kinds_ok = o.checks.get("Two signals (Playbook)", ("fail", ""))[0] == "pass"
        gates_ok = (o.call.startswith("Pursue") and "name_decided" not in o.flags)
        sco.cell(row=R["Two different signal kinds? (Yes/No)"], column=col, value="Yes" if kinds_ok else "No")
        sco.cell(row=R["Name still unannounced and no hold gate open? (Yes/No)"], column=col, value="Yes" if gates_ok else "No")
        sco.cell(row=R["Call"], column=col, value=(
            f'=IF(AND({L}{R["Meets pursue score?"]}="Yes",{L}{R["Meets freshness?"]}="Yes",{L}{R["Two different signal kinds? (Yes/No)"]}="Yes",'
            f'{L}{R["Name still unannounced and no hold gate open? (Yes/No)"]}="Yes"),"Pursue, after a same-day name check"'
            f'&IF({L}{R["Flag to leadership?"]}="Yes"," + flag to leadership",""),"HOLD")'))
        inputs = ("Pursue threshold", "Flag threshold", "Run date", "Newest signal date", "Freshness limit (days)",
                  "Two different signal kinds? (Yes/No)", "Name still unannounced and no hold gate open? (Yes/No)")
        for lab, rr in R.items():
            cell = sco.cell(row=rr, column=col)
            cell.font = Font(name=FONT, size=10, bold=(lab in ("Total /30", "Call")), color=("0000FF" if lab in inputs else "000000"))
            cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal="center")
            cell.border = BORDER
            if lab in ("Run date", "Newest signal date"):
                cell.number_format = "yyyy-mm-dd"
        sco.column_dimensions[L].width = 26
    ncols = 1 + max(len(opps), 1)
    _style_header(sco, 3, ncols)
    sco.column_dimensions["A"].width = 50
    sco.freeze_panes = "B4"
    leg = nrow["Call"] + 2
    for i, t in enumerate(["Legend: blue cells are inputs; black cells are formulas.",
                           "Call rule: Pursue only if the score meets the threshold, the newest signal is within the freshness limit, there are two different signal kinds, and the name is unannounced with no hold gate open. Otherwise HOLD (see the Opportunities sheet for the exact condition that lifts it)."]):
        c = sco.cell(row=leg + i, column=1, value=t)
        c.font = Font(name=FONT, italic=True, size=9)

    sm = wb.create_sheet("Summary")
    shown = [(n, o) for n, o in enumerate(opps) if o.call.startswith("Pursue") or o.call.startswith("Hold") or o.call == "Find contact first"]
    sm.cell(row=1, column=1, value=f"Summary: {log.domain_input}, run {log.today.isoformat()}").font = Font(name=FONT, bold=True, size=12)
    hdr = ["Company", "Call", "Score /30", "Newest signal", "Days old", "Primary contact", "Backup contact",
           "What needs a name", "Primary dates (proposed)", "Backup dates (proposed)"]
    for j, h in enumerate(hdr, 1):
        sm.cell(row=3, column=j, value=h)
    _style_header(sm, 3, len(hdr))
    for i, (n, o) in enumerate(shown):
        r = 4 + i
        L = get_column_letter(2 + n)
        orow = hdr_row + 1 + n
        start = max(schedule.next_day0(log.today + timedelta(days=1)), schedule.next_day0(o.earliest_outreach) if o.earliest_outreach else log.today)
        seq = schedule.sequence(start)
        bseq = schedule.sequence(schedule.backup_day0(start))
        backup_txt = "; ".join(o.backup_roles[1:3]) if len(o.backup_roles) > 1 else "none named in sources: find on the company site"
        vals = [f"=Scores!{L}{nrow['Call'] - 19 + 0}" if False else f"=Scores!{L}3", f"=Scores!{L}{nrow['Call']}", f"=Scores!{L}{nrow['Total /30']}",
                f"=Scores!{L}{nrow['Newest signal date']}", f"=Scores!{L}{nrow['Days since newest signal']}",
                f'=IF(Opportunities!M{orow}="","none named",Opportunities!M{orow}&", "&Opportunities!N{orow})',
                backup_txt, f"=Opportunities!G{orow}",
                " / ".join(schedule.fmt(d) for d in seq), " / ".join(schedule.fmt(d) for d in bseq)]
        for j, v in enumerate(vals, 1):
            c = sm.cell(row=r, column=j, value=v)
            c.font = Font(name=FONT, size=10)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = BORDER
        sm.cell(row=r, column=4).number_format = "yyyy-mm-dd"
        sm.row_dimensions[r].height = 48
    nr = 4 + len(shown) + 1
    pursue_n = sum(1 for _, o in shown if o.call.startswith("Pursue"))
    sm.cell(row=nr, column=1, value=(
        f"Requested: {log.requested if log.requested else 'not stated'}. Found: {pursue_n} pursue and {len(shown) - pursue_n} hold or find-contact. "
        "The list was not padded with weak candidates. Dates are proposals: Day 0 is a Wed, Thu or Fri so Day 5 and Day 12 also fall on weekdays; "
        "a backup starts only after the primary sequence ends.")).font = Font(name=FONT, italic=True, size=9)
    for j, w in enumerate([30, 30, 10, 14, 10, 34, 34, 28, 52, 52], 1):
        sm.column_dimensions[get_column_letter(j)].width = w
    sm.freeze_panes = "A4"

    # ---------------- Evidence (one row per signal)
    ev = wb.create_sheet("Evidence")
    eh = ["#", "Company", "Signal kind", "Naming moment", "Verbatim quote", "Source link", "Publisher", "Source type", "Date", "Text read", "Where in source"]
    for i, h in enumerate(eh, 1):
        ev.cell(row=1, column=i, value=h)
    _style_header(ev, 1, len(eh))
    r = 2
    tl = {"full": "Full text / record", "excerpt": "Excerpt (search/fetch tool)", "summary": "Summary only", "none": "Headline only"}
    for o in opps:
        for s in o.signals:
            vals = [o.id, o.company, config.KINDS[s.kind], config.MOMENTS[s.moment]["label"], s.quote, s.url, s.publisher,
                    s.tier, s.published.date().isoformat() if s.published else "", tl.get(s.text_level, s.text_level), s.where]
            for j, v in enumerate(vals, 1):
                c = ev.cell(row=r, column=j, value=v)
                c.font = Font(name=FONT, size=10)
                c.alignment = Alignment(wrap_text=True, vertical="top")
                c.border = BORDER
            r += 1
    for i, w in enumerate([8, 24, 24, 22, 70, 50, 20, 12, 12, 18, 12], 1):
        ev.column_dimensions[get_column_letter(i)].width = w
    ev.freeze_panes = "A2"

    # ---------------- Checks
    ck = wb.create_sheet("Checks")
    names = []
    for o in opps:
        for k in o.checks:
            if not k.startswith("_") and k not in names:
                names.append(k)
    for i, h in enumerate(["#", "Company"] + names, 1):
        ck.cell(row=1, column=i, value=h)
    _style_header(ck, 1, 2 + len(names))
    fills = {"pass": "C6E0B4", "check": "FFE699", "fail": "F4B084"}
    for r, o in enumerate(opps, 2):
        ck.cell(row=r, column=1, value=o.id)
        ck.cell(row=r, column=2, value=o.company)
        for j, nm in enumerate(names, 3):
            if nm in o.checks:
                st, det = o.checks[nm]
                c = ck.cell(row=r, column=j, value=f"{st.upper()}: {det}")
                c.fill = PatternFill("solid", start_color=fills.get(st, "FFFFFF"))
            for cc in (ck.cell(row=r, column=j),):
                cc.font = Font(name=FONT, size=9)
                cc.alignment = Alignment(wrap_text=True, vertical="top")
                cc.border = BORDER
        ck.row_dimensions[r].height = 80
    for i in range(1, 3 + len(names)):
        ck.column_dimensions[get_column_letter(i)].width = 30 if i > 2 else (8 if i == 1 else 24)
    ck.freeze_panes = "C2"

    # ---------------- Run log
    lg = wb.create_sheet("Run log")
    npass = sum(1 for o in opps if o.call.startswith("Pursue"))
    nhold = sum(1 for o in opps if o.call.startswith("Hold") or o.call == "Find contact first")
    rows = [("Run date", log.today), ("Run started", log.started.strftime("%Y-%m-%d %H:%M")),
            ("Domain typed", log.domain_input), ("Domain profile", log.domain),
            ("Freshness cutoff", f"{(log.today - timedelta(days=log.days)).isoformat()} (run date minus {log.days} days, computed in code)"),
            ("Requested", (str(log.requested) if log.requested else "not stated") + " (a target, not a promise)"),
            ("Method", "Event-based searches (not name searches) on Google News, Bing News and GDELT; pages opened and the verbatim quote checked; "
                       "same-name check by search; two signal kinds, freshness, person, new-leader wait and conflict gates; six-criterion score."),
            ("Search area", {"us": "United States and global English news", "english": "English-language news in every region, plus trade and business press by name",
                             "world": "English news in every region, trade and business press by name, and local-language searches (unverified leads)"}.get(log.scope, log.scope)),
            ("Search plan", log.plan_topics or "offline data (no live searches)"),
            ("Result", f"{npass} pursue, {nhold} hold or find-contact, {len(opps) - npass - nhold} research only, {len(log.screened)} screened out"),
            ("", "")]
    for k, v in log.counts.items():
        rows.append((k.replace("_", " "), v))
    rows.append(("", ""))
    rows.append(("SOURCES", "status"))
    for sr in log.sources:
        rows.append((sr.name, f"{'OK' if sr.ok else 'FAILED'}: {sr.count} item(s). {sr.note}"))
    rows.append(("", ""))
    if log.dropped_examples:
        rows.append(("Off-domain examples dropped", "; ".join(log.dropped_examples)))
    for n in log.notes:
        rows.append(("Note", n))
    for i, (k, v) in enumerate(rows, 1):
        lg.cell(row=i, column=1, value=k).font = Font(name=FONT, bold=True, size=10)
        c = lg.cell(row=i, column=2, value=v)
        c.font = Font(name=FONT, size=10)
        c.alignment = Alignment(wrap_text=True, vertical="top", horizontal="left")
    lg.cell(row=1, column=2).number_format = "yyyy-mm-dd"
    lg.column_dimensions["A"].width = 34
    lg.column_dimensions["B"].width = 110
    if log.searches:
        sl = wb.create_sheet("Searches run")
        for j, h in enumerate(["Source", "Angle", "Query", "Items found", "Status", "Region", "Language", "Kind of search"], 1):
            sl.cell(row=1, column=j, value=h)
        _style_header(sl, 1, 8)
        for r, sr in enumerate(log.searches, 2):
            for j, v in enumerate([sr.source, sr.angle, sr.query, sr.found, ("OK" if sr.ok else f"FAILED {sr.note}") if not sr.note.startswith("not run") else sr.note,
                                   _region_label(sr.region), sr.lang, sr.channel], 1):
                c = sl.cell(row=r, column=j, value=v)
                c.font = Font(name=FONT, size=10)
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for j, w in enumerate([14, 30, 80, 12, 30, 22, 10, 16], 1):
            sl.column_dimensions[get_column_letter(j)].width = w
        sl.freeze_panes = "A2"

    # ---------------- worldwide leads: other-language hits the fact checker cannot read
    if log.leads:
        wl = wb.create_sheet("Worldwide leads")
        hdr = ["Published", "Language", "Region", "Headline (original language)", "Publisher", "Event searched for", "Link", "Read in English (translate)", "Status"]
        for j, h in enumerate(hdr, 1):
            wl.cell(row=1, column=j, value=h)
        _style_header(wl, 1, len(hdr))
        from urllib.parse import quote
        from .regions import LANGUAGES
        for r, a in enumerate(log.leads, 2):
            lang = a.extra.get("lang", "")
            vals = [a.published.date() if a.published else None, LANGUAGES[lang].label if lang in LANGUAGES else lang,
                    _region_label(a.extra.get("region", "")), a.title, a.publisher, a.extra.get("angle", ""), a.url,
                    "https://translate.google.com/translate?sl=auto&tl=en&u=" + quote(a.url, safe=""),
                    "NOT VERIFIED. Read it (translate link), confirm the facts and the name status, then add it to the review by hand if it qualifies."]
            for j, v in enumerate(vals, 1):
                c = wl.cell(row=r, column=j, value=v)
                c.font = Font(name=FONT, size=10)
                c.alignment = Alignment(wrap_text=True, vertical="top")
            wl.cell(row=r, column=1).number_format = "yyyy-mm-dd"
        for j, w in enumerate([12, 12, 22, 60, 24, 26, 50, 50, 50], 1):
            wl.column_dimensions[get_column_letter(j)].width = w
        wl.freeze_panes = "A2"
        wl.auto_filter.ref = f"A1:{get_column_letter(len(hdr))}{len(log.leads) + 1}"

    # ---------------- screened out (every candidate that was set aside, with the reason)
    sc = wb.create_sheet("Screened out")
    for j, h in enumerate(["Company", "Newest news date", "Days old", "Reason", "Source"], 1):
        sc.cell(row=1, column=j, value=h)
    _style_header(sc, 1, 5)
    for r, sg in enumerate(log.screened, 2):
        vals = [sg.company, sg.newest, None, sg.reason, sg.url]
        for j, v in enumerate(vals, 1):
            c = sc.cell(row=r, column=j, value=v)
            c.font = Font(name=FONT, size=10, color=("0000FF" if j == 2 else "000000"))
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = BORDER
        sc.cell(row=r, column=2).number_format = "yyyy-mm-dd"
        sc.cell(row=r, column=3, value=f'=IF(B{r}="","date not shown",\'Run log\'!$B$1-B{r})')
        sc.row_dimensions[r].height = 48
    for j, w in enumerate([30, 16, 12, 90, 60], 1):
        sc.column_dimensions[get_column_letter(j)].width = w
    sc.freeze_panes = "A2"

    # ---------------- hidden data for stage 2
    dt = wb.create_sheet("_data")
    dt.cell(row=1, column=1, value="id")
    dt.cell(row=1, column=2, value="json")
    for r, o in enumerate(opps, 2):
        dt.cell(row=r, column=1, value=o.id)
        js = json.dumps(to_dict(o), ensure_ascii=False)
        dt.cell(row=r, column=2, value=js)
    dt.cell(row=1, column=4, value="meta")
    dt.cell(row=1, column=5, value=json.dumps({"domain": log.domain_input, "today": log.today.isoformat(),
                                                "synthetic": any(o.synthetic for o in opps), "requested": log.requested, "scope": log.scope}))
    dt.sheet_state = "hidden"

    want = ["Read Me", "Summary", "Scores", "Evidence", "Opportunities", "Screened out", "Worldwide leads", "Run log", "Checks", "Searches run", "_data"]
    wb._sheets = [wb[n] for n in want if n in wb.sheetnames] + [w for w in wb._sheets if w.title not in want]
    wb.active = wb.sheetnames.index("Opportunities")
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out
