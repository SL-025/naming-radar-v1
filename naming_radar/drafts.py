"""Build the Word outreach file: a companies table at the top, then for each company a few checked facts and every email."""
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


def _problems(row: dict) -> list[tuple[str, str]]:
    """Automatic-check results worth showing. The bracketed-placeholder reminder is said once at the top of the file."""
    return [(lv, m) for lv, m in row["lint"] if not (lv == "check" and "bracketed placeholder" in m)]


def _email_set(doc, rows, label_prefix, eoy):
    for e in rows:
        n = {0: 1, 5: 2, 12: 3}[e["day"]]
        _email_box(doc, f"{label_prefix} {n}, Day {e['day']} ({schedule.fmt(e['when'])})" + ("  [End of Year version]" if eoy else ""),
                   e["subject"], e["body"])
        notes = [m for _, m in _problems(e)]
        if e.get("holiday"):
            notes.append("holiday week: confirm before sending")
        if notes:
            _para(doc, "Check: " + "; ".join(notes), size=8.5, italic=True,
                  color=("C00000" if any(lv == "fix" for lv, _ in _problems(e)) else "595959"), after=4)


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

    # 1. title
    _para(doc, f"Outreach emails: {domain}", bold=True, size=18, after=2)
    _para(doc, f"{today.isoformat()}. Public sources only; no email addresses or LinkedIn pages were looked up. Before sending: confirm each "
               "person's title on the company site and complete every [bracketed] placeholder.", italic=True, size=9.5, color="595959", after=4)
    if synthetic:
        _para(doc, "SYNTHETIC TEST DATA: the companies, people and events below are invented to test the tool. Do not send anything from this file.",
              bold=True, size=11, color="C00000", after=6)

    # 2. the companies, one row each
    _para(doc, "Companies", bold=True, size=13, after=3)
    rows = []
    for i, p in enumerate(plans, 1):
        o, c = p.a.opp, p.a.opp.contact
        person = ((c.name or "[to confirm]") + (f", {c.role}" if c.role else ""))
        if p.dropped:
            nm = p.brief.name
            note = "No email: a name looks announced. " + (f"“{nm.evidence[:110]}” {nm.url}" if nm and nm.evidence else p.dropped[:160])
            rows.append([str(i), emails.short_company(o), person, "-", "none", note])
            continue
        note = "Passed every check" if o.call.startswith("Pursue") else (o.call + (": " + o.why_hold[:120] if o.why_hold else "") + " (approved by you)")
        rows.append([str(i), emails.short_company(o), person, schedule.fmt(p.day0), "End of Year" if p.a.eoy else "Standard", note])
    _table(doc, ["#", "Company", "Person to contact", "Day 0", "Emails", "Note"], rows, [0.3, 1.4, 1.6, 0.9, 0.8, 1.9], size=8.5)
    _para(doc, "", after=2)
    live_plans = [p for p in plans if not p.dropped]
    if not live_plans:
        _para(doc, "No emails were written: every approved company failed today's name check.", bold=True, size=10.5, color="C00000")

    # 3. one block per company: a few checked facts, then every email
    for i, p in enumerate(plans, 1):
        if p.dropped:
            continue
        a, o, c = p.a, p.a.opp, p.a.opp.contact
        doc.add_page_break()
        h = doc.add_heading(f"{i}. {emails.short_company(o)}", level=1)
        for r in h.runs:
            r.font.name = FONT
            r.font.color.rgb = RGBColor(0x1F, 0x38, 0x64)
        backup_role = o.backup_roles[1] if len(o.backup_roles) > 1 else (o.backup_roles[0] if o.backup_roles else "a different function")
        _para(doc, f"Reach: {c.name or '[to confirm]'}" + (f", {c.role}" if c.role else "") +
                   f". Backup contact (only after Day 12 with no reply): {backup_role}." +
                   (" End of Year version: a budget message in every email, no 120-word limit." if a.eoy else ""), size=9.5, after=3)
        if o.earliest_outreach:
            _para(doc, f"New leader: wait until {o.earliest_outreach.isoformat()} before the first email.", size=9.5, bold=True, color="C00000", after=3)
        for w in a.warnings:
            if "No named person" not in w:
                _para(doc, w, size=9, italic=True, color="C00000", after=2)

        # the facts the emails stand on (verified quotes, with their sources)
        _para(doc, "Facts checked", bold=True, size=11, after=2)
        for f in p.brief.facts[:3]:
            b = doc.add_paragraph(style="List Bullet")
            b.paragraph_format.space_after = Pt(1)
            _run(b, f"“{f.text}” ", size=9)
            _run(b, f"{f.publisher or 'source'}, {f.when()} ({'company statement' if f.statement else 'report'}). {f.url}", size=8.5, color="595959")
        nm = p.brief.name
        if nm:
            b = doc.add_paragraph(style="List Bullet")
            _run(b, "Name check today: " + ("no announced name found." if nm.status == "clear" else
                                            "the search could not run, so check the company news page by hand."), size=9)
        if p.personal.summary:
            for sm in p.personal.summary[:2]:
                b = doc.add_paragraph(style="List Bullet")
                _run(b, sm["text"], size=9)

        _para(doc, "Primary emails", bold=True, size=11, after=2)
        _email_set(doc, p.primary, "Email", a.eoy)
        if p.personal.subjects:
            _para(doc, "Other subject lines: " + " | ".join(p.personal.subjects), size=8.5, italic=True, color="595959", after=3)
        if p.personal.critique:
            _para(doc, "Skeptical reader (AI, advisory): " + " ".join(p.personal.critique), size=8.5, italic=True, color="7F6000", after=4)

        _para(doc, "Backup emails", bold=True, size=11, after=2)
        _para(doc, f"Send only if the primary has not replied after Day 12 ({schedule.fmt(p.primary[2]['when'])}). To: {backup_role} "
                   f"(name to be confirmed). Starts {schedule.fmt(p.backup_day0)}.", size=9, after=2)
        _email_set(doc, p.backup, "Backup email", a.eoy)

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
