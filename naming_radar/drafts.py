"""Build the Word outreach file: tables at the top, outreach emails at the bottom of each company block."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Inches

from . import config, emails, lint, stories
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


def write(approved: list[Approved], path: str | Path, *, sender: str, start: date, domain: str,
          synthetic: bool = False, polish=None) -> Path:
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Inches(0.8)
    sec.top_margin = sec.bottom_margin = Inches(0.8)
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(10)

    _para(doc, f"Outreach drafts: {domain}", bold=True, size=18, after=2)
    _para(doc, f"Prepared {start.isoformat()} for {sender}, Brand Acumen. Built from rows you approved in the Naming Radar workbook.",
          italic=True, size=9.5, color="595959", after=4)
    if synthetic:
        _para(doc, "SYNTHETIC TEST DATA: the companies, people and events below are invented to test the tool. Do not send anything from this file.",
              bold=True, size=11, color="C00000", after=6)
    _para(doc, "Review every line before sending. The Playbook says never send openers unedited. Text in red brackets must be completed or removed.",
          size=9.5, after=3)
    _para(doc, f"Rules from the intern decks (2 Dec 2026): under {stories.MAX_WORDS} words, one story, third person for Bill's work (never \"I named\"), "
               f"open with their news, one small ask. Your first {stories.FIRST_SENDS_NEED_APPROVAL} sends go to {stories.APPROVERS}; after that, anything with a new claim does. "
               "Keep the send log below up to date.", size=9.5, after=6)

    # ---- table 1: at a glance
    _para(doc, "At a glance", bold=True, size=13, after=3)
    rows = []
    for i, a in enumerate(approved, 1):
        o = a.opp
        mom = config.MOMENTS[o.primary_moment]
        ex = o.example
        rows.append([str(i), emails.short_company(o), mom["label"], (o.contact.name or "[to confirm]") + (f"\n{o.contact.role}" if o.contact.role else ""),
                     f"{o.total}/30", o.call + ("\n(approved over hold)" if a.over_hold else ""),
                     (f"{ex['name']} ({ex['client'].split(' (')[0]})" if ex else "None similar"), o.entry_offer.capitalize()])
    _table(doc, ["#", "Company", "Naming moment", "Person to reach", "Score", "Call", "Past example", "Entry offer"], rows,
           [0.3, 1.2, 1.1, 1.3, 0.5, 0.9, 1.1, 0.9], size=8.5)
    _para(doc, "", after=4)

    # ---- table 2: send schedule
    _para(doc, "Send schedule (Day 0 introduction, Day 5 second story, Day 12 something useful; then stop)", bold=True, size=13, after=3)
    srows = []
    for i, a in enumerate(approved, 1):
        em = emails.build(a.opp, sender, start)
        if a.opp.earliest_outreach and a.opp.earliest_outreach > start:
            em = emails.build(a.opp, sender, a.opp.earliest_outreach)
        srows.append([str(i), emails.short_company(a.opp)] + [e["when"].strftime("%a %d %b %Y") for e in em] +
                     [("Wait: new-leader window opens " + a.opp.earliest_outreach.isoformat()) if a.opp.earliest_outreach and a.opp.earliest_outreach > start else "Ready after your review"])
    _table(doc, ["#", "Company", "Email 1 (Day 0)", "Email 2 (Day 5)", "Email 3 (Day 12)", "Status"], srows,
           [0.3, 1.6, 1.1, 1.1, 1.1, 1.6], size=8.5)
    _para(doc, "", after=2)

    # ---- table 3: contact roles
    _para(doc, "Who to reach and where to confirm", bold=True, size=13, after=3)
    crow = []
    for i, a in enumerate(approved, 1):
        o = a.opp
        c = o.contact
        crow.append([str(i), emails.short_company(o), c.name or "[to confirm]", c.role or "", c.email or "Not found: use the company website or your contact tool",
                     "Backups: " + "; ".join(o.backup_roles[1:3]) if len(o.backup_roles) > 1 else ""])
    _table(doc, ["#", "Company", "Person", "Role", "Business email", "Backup roles to try"], crow, [0.3, 1.3, 1.2, 1.3, 1.6, 1.3], size=8.5)
    _para(doc, "", after=4)

    # ---- table 4: send log (decks: prospect, date, story used, sources)
    _para(doc, "Send log (fill in as you send; it stops double emails)", bold=True, size=13, after=3)
    lrows = []
    for i, a in enumerate(approved, 1):
        em = emails.build(a.opp, sender, start)
        srcs = "\n".join(sorted({s.url for s in a.opp.signals})[:3])
        story = em[0]["story"] or "none"
        if em[1]["story"]:
            story += " (Day 5: " + em[1]["story"] + ")"
        lrows.append([str(i), emails.short_company(a.opp), story, srcs, "", "", "", ""])
    _table(doc, ["#", "Company", "Story used", "Sources", "Day 0 sent", "Day 5 sent", "Day 12 sent", "Approved by"], lrows,
           [0.3, 1.1, 1.0, 2.0, 0.6, 0.6, 0.6, 0.7], size=8)
    doc.add_page_break()

    # ---- per company
    for i, a in enumerate(approved, 1):
        o = a.opp
        mom = config.MOMENTS[o.primary_moment]
        h = doc.add_heading(f"{i}. {emails.short_company(o)}", level=1)
        for r in h.runs:
            r.font.name = FONT
            r.font.color.rgb = RGBColor(0x1F, 0x38, 0x64)
        main, seen_q = [], set()
        for s in o.signals:
            if (s.quote, s.url) not in seen_q:
                seen_q.add((s.quote, s.url))
                main.append(s)
        main = main[:4]
        proof = "\n".join(f"“{s.quote}”\n{s.publisher or 'Source'}, {s.published.date().isoformat() if s.published else 'no date'}: {s.url}" for s in main)
        ex = o.example
        ex_txt = (f"{ex['name']} for {ex['client']}: {ex['what']}\nFit: {ex['fit']}. Evidence level {ex['level']}. {ex.get('caution', '')}") if ex else "No similar past example in the workbook. Skip rather than force one."
        sel = emails.choose(o)
        if sel["lead"]:
            story_txt = f"{sel['lead'].display} ({sel['lead'].category}). Why: {sel['why']}."
        elif sel["mode"] == "example":
            nm = sel['example'].get('name', '').split(' (')[0]
            story_txt = (f"{nm}, from the examples workbook: the closest same-field example, so it leads. "
                         + (f"The decks' pick for this prospect ({sel['backup'].display}) is used on Day 5. " if sel["backup"] else "")
                         + "Confirm client permission with Kim first.")
        else:
            story_txt = "No story fits. The email stays on their news and the ask. Do not force one."
        day5_txt = (f"{sel['backup'].display} ({sel['backup'].category})" if sel["backup"] else "No second story: Day 5 adds one new fact instead.")
        watch = [w for st in (sel["lead"], sel["backup"]) if st for w in st.watch]
        if sel["mode"] == "example":
            if sel["example"].get("caution"):
                watch.append(sel["example"]["caution"])
            watch.append("The examples workbook has no 'how the name works' line for this example. The decks say the mechanism persuades: "
                         "add one sentence on it from the case study before sending (ask Bill or Kim if unsure).")
        if emails.already_cleared(o):
            watch.append("The product is already cleared. If a name is already on the market, keep the email to features, accessories and the family around it.")
        if "name_decided" in o.flags:
            watch.append("The company's new name is already chosen. The email is about the names beneath it, not the company name.")
        checks = "\n".join(f"{v[0].upper()}: {k}: {v[1]}" for k, v in o.checks.items() if v[0] != "pass")
        rows = [["Proof", proof], ["Why a name is needed", WHY_NAME_NEEDED[o.primary_moment]],
                ["Why reach out now", WHY_NOW[o.primary_moment]],
                ["Score", f"{o.total}/30. " + "; ".join(f"{k} {v[0]}" for k, v in o.scores.items())],
                ["Person", (o.contact.name or "[to confirm]") + (f", {o.contact.role}" if o.contact.role else "") + "\n" + (o.contact.note or "") + ("\nConfirm: " + confirm_link(o.company, mom["contact_roles"][0]))],
                ["Story for Email 1", story_txt], ["Story for Email 2", day5_txt],
                ["Watch before sending", "\n".join("• " + w for w in watch) if watch else "Nothing special"],
                ["Past example (workbook)", ex_txt], ["Still to check", checks or "Nothing outstanding"]]
        if a.warnings:
            rows.append(["Warnings", "\n".join(a.warnings)])
        if a.notes:
            rows.append(["Your notes", a.notes])
        t = doc.add_table(rows=0, cols=2)
        t.style = "Table Grid"
        for k, v in rows:
            cells = t.add_row().cells
            _cell_text(cells[0], k, bold=True, size=9)
            _shade(cells[0], "DDEBF7")
            _cell_text(cells[1], v, size=9, color="C00000" if k == "Warnings" else None)
            cells[0].width, cells[1].width = Inches(1.3), Inches(5.6)
        t.autofit = False
        t.columns[0].width, t.columns[1].width = Inches(1.3), Inches(5.6)
        _para(doc, "", after=4)
        start_i = max(start, o.earliest_outreach) if o.earliest_outreach else start
        for e, label in zip(emails.build(o, sender, start_i), ["Email 1: first email", "Email 2: follow-up (a second story)", "Email 3: last note (something useful, easy to decline)"]):
            body = e["body"]
            if polish:
                body = polish(body)
            _email_box(doc, f"{label}. Day {e['day']}, send {e['when'].strftime('%a %d %b %Y')}", e["subject"], body)
            probs = lint.lint(body, subject=e["subject"], day=e["day"]) if polish else e["lint"]
            _para(doc, f"{lint.words(body)} words. " + lint.summarize(probs), size=8.5, italic=True,
                  color=("C00000" if any(lv == "fix" for lv, _ in probs) else "595959"), after=6)
        _para(doc, "Before you send", bold=True, size=10.5, after=2)
        for item in CHECK_LIST_FOR_SEND:
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_after = Pt(1)
            _run(p, item, size=9)
        if i < len(approved):
            doc.add_page_break()
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out
