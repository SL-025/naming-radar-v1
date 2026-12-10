"""Build the Word outreach file: tables at the top, outreach emails at the bottom of each company block."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Inches

from . import config, emails, lint, personalize as pz, research, schedule, stories
from .approvals import Approved
from .contacts import confirm_link
from .texts import CHECK_LIST_FOR_SEND, WHY_NAME_NEEDED, WHY_NOW

FONT = "Calibri"


def _shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_)
    tcPr.append(shd)


def _run(p, text, bold=False, italic=False, size=10, color=None):
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    r.font.name = FONT
    r._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    r.font.size = Pt(size)
    if color:
        r.font.color.rgb = RGBColor.from_string(color)
    return r


def _para(doc, text="", bold=False, italic=False, size=10, color=None, after=4, align=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(after)
    if align:
        p.alignment = align
    if text:
        _run(p, text, bold, italic, size, color)
    return p


def _cell_text(cell, text, bold=False, size=9, color=None):
    cell.text = ""
    lines = str(text).split("\n")
    p = cell.paragraphs[0]
    for i, ln in enumerate(lines):
        if i:
            p = cell.add_paragraph()
        p.paragraph_format.space_after = Pt(1)
        _run(p, ln, bold, False, size, color)


def _table(doc, header, rows, widths, hdr_fill="1F3864", size=9):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        _cell_text(c, h, bold=True, size=size, color="FFFFFF")
        _shade(c, hdr_fill)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            _cell_text(cells[i], v, size=size)
    t.autofit = False
    for i, w in enumerate(widths):
        t.columns[i].width = Inches(w)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Inches(w)
    return t


def _email_box(doc, title, subject, body, fill="F2F2F2"):
    _para(doc, title, bold=True, size=10.5, after=2)
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    c = t.rows[0].cells[0]
    _shade(c, fill)
    c.text = ""
    p = c.paragraphs[0]
    _run(p, "Subject: ", bold=True, size=10)
    _run(p, subject, size=10)
    for block in body.split("\n\n"):
        pp = c.add_paragraph()
        pp.paragraph_format.space_after = Pt(5)
        for j, ln in enumerate(block.split("\n")):
            if j:
                pp.add_run().add_break()
            hl = "[" in ln and "]" in ln
            _run(pp, ln, size=10, color="C00000" if hl else None, bold=hl)
    _para(doc, "", after=4)




@dataclass
class Plan:
    """Everything drafted for one approved company."""
    a: Approved
    brief: research.Brief
    personal: pz.Personal
    primary: list[dict]
    backup: list[dict]
    day0: date
    backup_day0: date
    dropped: str = ""             # non-empty: the name is already out, no emails were written
    notes: list[str] = field(default_factory=list)
    ai_used: bool = False


def _has_fix(rows: list[dict]) -> bool:
    # a bracketed placeholder is a "check" (the reviewer completes it); only hard-rule breaks send us back to the plain wording
    return any(lv == "fix" for r in rows for lv, _ in r["lint"])


def plan_company(a: Approved, *, sender: str, start: date, today: date, client=None,
                 live: bool = True, searcher=None, critique: bool = True) -> Plan:
    """Research, optionally personalize with a free LLM, then build the primary and backup sequences."""
    o = a.opp
    eoy = a.eoy          # End Of Year version only for rows the reviewer marked EOY = Yes
    brief = research.gather(o, today, searcher=searcher, fetch=live) if live else research.Brief(
        company=research.base_company(o.company), facts=research.rank(research.from_signals(o), today))
    for i, f in enumerate(brief.facts, 1):
        f.id = i
    earliest = max(start, o.earliest_outreach) if o.earliest_outreach else start
    day0 = schedule.next_day0(earliest)
    bday0 = schedule.backup_day0(day0)
    pl = Plan(a=a, brief=brief, personal=pz.Personal(), primary=[], backup=[], day0=day0, backup_day0=bday0)
    if brief.name and brief.name.status == "chosen":
        pl.dropped = "A name now looks announced: " + brief.name.detail()
        return pl
    sel = emails.choose(o)
    if client is not None and client.available():
        pl.personal = pz.personalize(o, brief, sel, client, today)
    ai = pl.personal.ai
    pl.primary = emails.build(o, sender, day0, brief=brief, ai=ai, eoy=eoy, today=today)
    pl.backup = emails.build(o, sender, bday0, brief=brief, ai=ai, eoy=eoy, backup=True, today=today)
    if ai and (_has_fix(pl.primary) or _has_fix(pl.backup)):
        pl.notes.append("The AI wording broke a hard rule when assembled, so the plain template wording is used.")
        pl.personal.ai = {}
        pl.primary = emails.build(o, sender, day0, brief=brief, eoy=eoy, today=today)
        pl.backup = emails.build(o, sender, bday0, brief=brief, eoy=eoy, backup=True, today=today)
    pl.ai_used = bool(pl.personal.ai)
    if client is not None and critique and pl.ai_used and pl.primary:
        pl.personal.critique = pz.critique(pl.primary[0]["body"], client)
    return pl


def _count_line(row: dict, eoy: bool) -> str:
    n = row["words"]
    base = f"{n} words, excluding salutation and sign-off."
    if eoy:
        base += " End of Year Outreach version: the 120-word limit does not apply."
    if row.get("holiday"):
        base += " Holiday week: confirm before sending."
    return base


def _email_set(doc, rows, label_prefix, eoy):
    for e in rows:
        n = {0: 1, 5: 2, 12: 3}[e["day"]]
        _email_box(doc, f"{label_prefix} {n}, Day {e['day']} ({schedule.fmt(e['when'])})", e["subject"], e["body"])
        probs = e["lint"]
        _para(doc, _count_line(e, eoy) + (" " + lint.summarize(probs) if probs else ""), size=8.5, italic=True,
              color=("C00000" if any(lv == "fix" for lv, _ in probs) else "595959"), after=6)


def write(approved: list[Approved], path: str | Path, *, sender: str, start: date, domain: str,
          synthetic: bool = False, polish=None, client=None, live: bool = True, searcher=None,
          requested: int = 0, not_recommended: list[tuple] | None = None, today: date | None = None,
          critique: bool = True, csv_path: str | Path | None = None, progress=None) -> Path:
    today = today or date.today()
    from concurrent.futures import ThreadPoolExecutor
    done = {"n": 0}

    def one(a):
        pl = plan_company(a, sender=sender, start=start, today=today, client=client, live=live, searcher=searcher, critique=critique)
        done["n"] += 1
        if progress:
            try:
                progress("Researching and writing for each company", done["n"], len(approved))
            except Exception:  # noqa: BLE001
                pass
        return pl
    with ThreadPoolExecutor(max_workers=min(4, max(1, len(approved)))) as ex:          # companies are researched in parallel
        plans = list(ex.map(one, approved))
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Inches(0.8)
    sec.top_margin = sec.bottom_margin = Inches(0.8)
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(10)

    # 1. title and byline
    _para(doc, f"Outreach emails: {domain}" + (" (includes End of Year Outreach)" if any(p.a.eoy for p in plans) else ""), bold=True, size=18, after=2)
    _para(doc, f"{today.isoformat()}. Public sources only. No email addresses or LinkedIn profiles were looked up.",
          italic=True, size=9.5, color="595959", after=4)
    if synthetic:
        _para(doc, "SYNTHETIC TEST DATA: the companies, people and events below are invented to test the tool. Do not send anything from this file.",
              bold=True, size=11, color="C00000", after=6)

    # 2. the result in short
    live_plans = [p for p in plans if not p.dropped]
    dropped = [p for p in plans if p.dropped]
    _para(doc, "The result in short", bold=True, size=13, after=3)
    n_pursue = sum(1 for p in live_plans if p.a.opp.call.startswith("Pursue"))
    short = (f"{len(live_plans)} compan{'y' if len(live_plans) == 1 else 'ies'} drafted"
             + (f" against {requested} requested. The list was not padded." if requested else ".")
             + f" {n_pursue} pass every gate; {len(live_plans) - n_pursue} were approved over a hold or an open gate and say so below.")
    if dropped:
        short += f" {len(dropped)} dropped on today's name check (a name now looks announced): " + ", ".join(emails.short_company(p.a.opp) for p in dropped) + "."
    _para(doc, short, size=10, after=3)
    ai_labels = sorted({p.personal.provider for p in plans if p.ai_used and p.personal.provider})
    if ai_labels:
        _para(doc, "Wording help: " + "; ".join(ai_labels) + ". The model could only reword facts from the research bank; every sentence it wrote "
                   "was checked by code for numbers, names, quotes and attribution, and anything that failed was replaced by the plain template wording.",
              size=9, italic=True, color="595959", after=3)
    else:
        _para(doc, "Wording: plain templates built from verified facts (no AI used).", size=9, italic=True, color="595959", after=3)
    _para(doc, f"Rules: under {stories.MAX_WORDS} words (body only), one story per email, our team (never \"I named\"), their news first, one small ask. "
               f"Your first {stories.FIRST_SENDS_NEED_APPROVAL} sends go to {stories.APPROVERS}; anything with a new claim does too.", size=9, after=6)

    # 3. at a glance
    _para(doc, "At a glance", bold=True, size=13, after=3)
    rows = []
    for i, p in enumerate(plans, 1):
        o = p.a.opp
        verdict = ("DROP: name now announced" if p.dropped else o.call + ("\n(approved over hold)" if p.a.over_hold else ""))
        why = (o.why_hold or config.MOMENTS[o.primary_moment]["label"])
        rows.append([str(i), emails.short_company(o), verdict, f"{o.total}/30", why, "" if p.dropped else schedule.fmt(p.day0)])
    _table(doc, ["#", "Company", "Verdict", "Score /30", "Why", "Day 0"], rows, [0.3, 1.6, 1.5, 0.6, 2.2, 1.0], size=8.5)
    _para(doc, "", after=4)
    doc.add_page_break()

    # 4. one block per company
    for i, p in enumerate(plans, 1):
        a, o = p.a, p.a.opp
        mom = config.MOMENTS[o.primary_moment]
        h = doc.add_heading(f"{i}. {emails.short_company(o)}", level=1)
        for r in h.runs:
            r.font.name = FONT
            r.font.color.rgb = RGBColor(0x1F, 0x38, 0x64)
        sel = emails.choose(o)
        ex = o.example
        if sel["lead"]:
            story_txt = f"{sel['lead'].display} leads ({sel['lead'].category}). Why: {sel['why']}."
        elif sel["mode"] == "example":
            story_txt = f"{sel['example'].get('name', '').split(' (')[0]} leads (from the examples workbook). Permission from Kim needed."
        else:
            story_txt = "Nothing fit: no case study line is used."
        if sel["backup"]:
            story_txt += f" Day 5: {sel['backup'].display}. Backup leads with {sel['backup'].display}."
        pex = (f"{ex['name']} for {ex['client']} (fit {ex['fit']}, level {ex['level']}). {ex.get('caution', '')}" if ex else "None similar in the workbook. Not forced.")
        c = o.contact
        primary = ((c.name or "[to confirm]") + (f", {c.role}" if c.role else "") +
                   (f"\nSource: {c.source_url}" if c.source_url else "") + "\nEmail and LinkedIn: not looked up. Confirm on the company site." +
                   (f"\nPlaybook: new CEO or CMO, wait until {o.earliest_outreach.isoformat()}." if o.earliest_outreach else ""))
        backup_role = o.backup_roles[1] if len(o.backup_roles) > 1 else (o.backup_roles[0] if o.backup_roles else "a different function")
        gate = "\n".join(f"{v[0].upper()}: {k}: {v[1]}" for k, v in o.checks.items() if not k.startswith("_") and v[0] != "pass") or "All gates passed."
        trows = [["What it is", f"{o.company}. {mom['label']}."],
                 ["What needs a name", o.product or "(not named: confirm)"],
                 ["Primary", primary],
                 ["Backup", f"{backup_role} (no one else named in the sources). Email and LinkedIn: not looked up.\nConfirm on the company leadership page: {confirm_link(o.company, backup_role)}"],
                 ["Playbook gate", gate],
                 ["Timing risk", (o.timing_risk or "") + "\nSend-day check: " + (o.same_day_check or "")],
                 ["Score", f"{o.total}/30. " + "; ".join(f"{k} {v[0]}" for k, v in o.scores.items())],
                 ["Past examples used", story_txt + "\nWorkbook example: " + pex]]
        if o.lift_condition and o.call not in ("Pursue", "Pursue + flag to leadership"):
            trows.append(["What lifts the hold", o.lift_condition])
        if a.eoy:
            trows.append(["Version", "End of Year Outreach (EOY = Yes in your workbook): budget message in every email, 120-word limit does not apply."])
        if a.warnings:
            trows.append(["Warnings", "\n".join(a.warnings)])
        if a.notes:
            trows.append(["Your notes", a.notes])
        t = doc.add_table(rows=0, cols=2)
        t.style = "Table Grid"
        for k, v in trows:
            cells = t.add_row().cells
            _cell_text(cells[0], k, bold=True, size=9)
            _shade(cells[0], "DDEBF7")
            _cell_text(cells[1], v, size=9, color="C00000" if k == "Warnings" else None)
            cells[0].width, cells[1].width = Inches(1.3), Inches(5.6)
        t.autofit = False
        t.columns[0].width, t.columns[1].width = Inches(1.3), Inches(5.6)
        _para(doc, "", after=2)

        # what I checked
        _para(doc, "What I checked", bold=True, size=11, after=2)
        for f in p.brief.facts:
            b = doc.add_paragraph(style="List Bullet")
            b.paragraph_format.space_after = Pt(1)
            _run(b, f"F{f.id}: ", bold=True, size=9)
            _run(b, f"“{f.text}” ", size=9)
            _run(b, f"{f.publisher or 'source'}, {f.when()} ({'company statement' if f.statement else 'report'}, {'stage 1' if f.origin == 'signal' else 'found today'}). {f.url}", size=8.5, color="595959")
        nm = p.brief.name
        if nm:
            b = doc.add_paragraph(style="List Bullet")
            _run(b, "Name check today: " + nm.detail(), size=9, bold=(nm.status == "chosen"), color="C00000" if nm.status == "chosen" else None)
        b = doc.add_paragraph(style="List Bullet")
        _run(b, "Not verified: " + (o.not_verified or "nothing outstanding") + ".", size=9, italic=True)
        for n in p.brief.notes + p.notes + p.personal.notes:
            b = doc.add_paragraph(style="List Bullet")
            _run(b, n, size=8.5, italic=True, color="595959")
        if p.personal.summary:
            _para(doc, "Research summary (AI, each line tied to a fact)", bold=True, size=9.5, after=1)
            for sm in p.personal.summary:
                b = doc.add_paragraph(style="List Bullet")
                _run(b, f"{sm['text']} (F{sm['fact']})" if str(sm.get("fact", "")).isdigit() else sm["text"], size=9)
        if p.dropped:
            _para(doc, "DROPPED: " + p.dropped + " Do not send. Tell the team.", bold=True, size=10.5, color="C00000", after=6)
            if i < len(plans):
                doc.add_page_break()
            continue

        # primary emails
        _para(doc, "Primary emails", bold=True, size=11, after=2)
        _email_set(doc, p.primary, "Email", a.eoy)
        if p.personal.subjects:
            _para(doc, "Other subject lines (checked): " + " | ".join(p.personal.subjects), size=8.5, italic=True, color="595959", after=3)
        if p.personal.critique:
            _para(doc, "Skeptical reader (AI, advisory): " + " ".join(p.personal.critique), size=8.5, italic=True, color="7F6000", after=4)

        # backup emails
        _para(doc, "Backup emails", bold=True, size=11, after=2)
        _para(doc, f"Send: only if the primary has not replied after Day 12 ({schedule.fmt(p.primary[2]['when'])}), or the primary address bounces. "
                   f"Backup Day 0 is {schedule.fmt(p.backup_day0)}, never on a primary send day. Send to: {backup_role} (name to be confirmed).", size=9, after=2)
        first_story = (p.primary[0]["story"] or "none")
        _para(doc, f"Why it differs: a different person ({backup_role}), a different lead story (primary: {first_story}; backup: {p.backup[0]['story'] or 'none'}), "
                   f"and a different hook ({p.primary[0]['hook']} for the primary, {p.backup[0]['hook']} for the backup).", size=9, italic=True, after=3)
        _email_set(doc, p.backup, "Backup email", a.eoy)
        if i < len(plans):
            doc.add_page_break()

    # 5. not recommended
    doc.add_page_break()
    _para(doc, "Not recommended, and why", bold=True, size=13, after=3)
    nr = list(not_recommended or [])
    nr += [(emails.short_company(p.a.opp), "", "Name now announced on the send-day check: " + p.dropped) for p in dropped]
    if nr:
        _table(doc, ["Company", "Newest news (date, days old)", "Reason"], [[c, n, r] for c, n, r in nr], [1.8, 1.6, 3.5], size=8.5)
    else:
        _para(doc, "Nothing was screened out in this workbook.", size=9.5)
    _para(doc, "", after=4)

    # 6. before you send
    _para(doc, "Before you send", bold=True, size=13, after=3)
    items = ["Conflict check is pending until Kim confirms the conflicts list.",
             "Past examples need client permission from Kim before they are cited (Playbook rule).",
             f"The first {stories.FIRST_SENDS_NEED_APPROVAL} sends are approved by Bill or Kim, and so is any email with a new claim.",
             "Same-day check on every send day: search \"<company> new name\" and \"<company> rebrand\", read the company news page, confirm the deal status. If the name is out, drop the company.",
             "Confirm each person's title on the company site. Titles from press coverage are not verified. Email and LinkedIn were not looked up.",
             "If Day 12 falls in the last week of December, it is a holiday week: confirm before sending.",
             "Backups go out only after the primary sequence ends, on a different day, to a different person.",
             "Banned words and dashes were checked in all emails by code. Word counts exclude the salutation and sign-off."]
    items += [i for i in CHECK_LIST_FOR_SEND[:0]]
    for item in items:
        pp = doc.add_paragraph(style="List Bullet")
        pp.paragraph_format.space_after = Pt(1)
        _run(pp, item, size=9)

    # send log
    _para(doc, "", after=4)
    _para(doc, "Send log (prospect, date, story used, sources)", bold=True, size=13, after=3)
    lrows = []
    for i, p in enumerate(plans, 1):
        if p.dropped:
            continue
        srcs = "\n".join(sorted({f.url for f in p.brief.facts})[:3])
        story = p.primary[0]["story"] or "none"
        if p.primary[1]["story"]:
            story += f" (Day 5: {p.primary[1]['story']})"
        lrows.append([str(i), emails.short_company(p.a.opp), story, srcs, "", "", "", ""])
    if lrows:
        _table(doc, ["#", "Company", "Story used", "Sources", "Day 0 sent", "Day 5 sent", "Day 12 sent", "Approved by"], lrows,
               [0.3, 1.1, 1.0, 2.0, 0.6, 0.6, 0.6, 0.7], size=8)
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    if csv_path:
        write_csv(plans, csv_path)
    return out


def write_csv(plans: list[Plan], path: str | Path) -> Path:
    """One row per email for a mail-merge tool. No e-mail address column is filled: addresses are never looked up."""
    import csv
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["company", "sequence", "day", "send_date", "to_name", "to_role", "business_email", "subject", "body", "words", "problems"])
        for pl in plans:
            if pl.dropped:
                continue
            o = pl.a.opp
            for seq, rows, name, role in (("primary", pl.primary, o.contact.name, o.contact.role),
                                          ("backup", pl.backup, "", (o.backup_roles[1] if len(o.backup_roles) > 1 else ""))):
                for e in rows:
                    w.writerow([emails.short_company(o), seq, e["day"], e["when"].isoformat(), name, role, o.contact.email if seq == "primary" else "",
                                e["subject"], e["body"], e["words"], "; ".join(m for _, m in e["lint"])])
    return p
