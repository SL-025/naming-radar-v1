import re
import shutil
from datetime import date

import pytest
from docx import Document
from openpyxl import load_workbook

from naming_radar import approvals, config, drafts, emails, excel_out
from conftest import TODAY


@pytest.fixture()
def xlsx(run_pharma, tmp_path):
    opps, log, _ = run_pharma
    p = tmp_path / "radar.xlsx"
    excel_out.write(opps, log, p, banner="SYNTHETIC TEST DATA")
    return p


def email_boxes(doc):
    return [t.rows[0].cells[0].text for t in doc.tables if t.rows[0].cells[0].text.startswith("Subject:")]


def approve(p, ids, extra=None):
    wb = load_workbook(p)
    ws = wb["Opportunities"]
    for r in range(5, ws.max_row + 1):
        if ws.cell(row=r, column=1).value in ids:
            ws.cell(row=r, column=2, value="Yes")
            for col, v in (extra or {}).get(ws.cell(row=r, column=1).value, {}).items():
                ws.cell(row=r, column=col, value=v)
    wb.save(p)


def ids_for(p, company_part):
    ws = load_workbook(p)["Opportunities"]
    return [ws.cell(row=r, column=1).value for r in range(5, ws.max_row + 1) if company_part in str(ws.cell(row=r, column=6).value)]


def test_excel_has_required_columns_and_controls(xlsx):
    wb = load_workbook(xlsx)
    assert wb.sheetnames[:2] == ["Read Me", "Opportunities"] and "Evidence" in wb.sheetnames and "_data" in wb.sheetnames
    assert wb["_data"].sheet_state == "hidden"
    ws = wb["Opportunities"]
    hdr = [str(ws.cell(row=4, column=c).value) for c in range(1, 33)]
    joined = " | ".join(hdr).lower()
    for must in ["approve", "score", "why a name is needed", "when", "why reach out", "person to reach", "source link", "past example", "entry offer"]:
        assert must in joined, must
    assert ws.data_validations.dataValidation and "Yes,No,Hold" in ws.data_validations.dataValidation[0].formula1
    assert str(ws["AC5"].value).startswith("=SUM(") and str(ws["D5"].value) == "=AC5" and "flag" in str(ws["E5"].value)


def test_every_excel_row_has_a_clickable_source_and_verbatim_quote(xlsx, run_pharma):
    ws = load_workbook(xlsx)["Opportunities"]
    for r in range(5, ws.max_row + 1):
        if ws.cell(row=r, column=1).value:
            assert str(ws.cell(row=r, column=17).value).startswith("http")
            assert "“" in ws.cell(row=r, column=9).value


def test_stage2_only_drafts_approved_rows(xlsx):
    ap, meta, problems = approvals.read_approved(xlsx)
    assert ap == [] and problems
    approve(xlsx, ids_for(xlsx, "Veltrax"))
    ap, meta, problems = approvals.read_approved(xlsx)
    assert [a.opp.company for a in ap] == ["Veltrax Therapeutics"] and meta["synthetic"] is True


def test_human_edits_flow_into_drafts_and_bad_email_is_dropped(xlsx, tmp_path):
    vid = ids_for(xlsx, "Pelagic")[0]
    approve(xlsx, [vid], {vid: {13: "Alex Rivera", 14: "Chief Executive Officer", 15: "alex.rivera@gmail.com"}})
    ap, _, _ = approvals.read_approved(xlsx)
    a = ap[0]
    assert a.opp.contact.name == "Alex Rivera" and a.opp.contact.email == ""
    assert any("personal mailbox" in w for w in a.warnings)
    out = drafts.write(ap, tmp_path / "d.docx", sender="Test Sender", start=TODAY, domain="pharma", synthetic=True)
    d = Document(out)
    boxes = email_boxes(d)
    assert all("Hi Alex," in b for b in boxes) and not any("gmail.com" in b for b in boxes)
    contact_tbl = next(t for t in d.tables if t.rows[0].cells[0].text == "#" and "Business email" in [c.text for c in t.rows[0].cells])
    assert "gmail.com" not in "\n".join(c.text for r in contact_tbl.rows for c in r.cells)


def test_score_edit_updates_total_and_rejects_bad_values(xlsx):
    vid = ids_for(xlsx, "Halcyon")[0]
    approve(xlsx, [vid], {vid: {23: 5, 24: 9}})
    ap, _, _ = approvals.read_approved(xlsx)
    a = ap[0]
    assert a.opp.scores["Naming need"][0] == 5 and "edited" in a.opp.scores["Naming need"][1]
    assert a.opp.scores["Timing"][0] != 9 and any("Timing" in w for w in a.warnings)
    assert a.over_hold and any("Approved over a hold" in w for w in a.warnings)


@pytest.fixture()
def docx_all(xlsx, tmp_path):
    ws = load_workbook(xlsx)["Opportunities"]
    approve(xlsx, [ws.cell(row=r, column=1).value for r in range(5, ws.max_row + 1) if ws.cell(row=r, column=1).value])
    ap, meta, _ = approvals.read_approved(xlsx)
    out = drafts.write(ap, tmp_path / "all.docx", sender="Test Sender", start=TODAY, domain="pharma", synthetic=True)
    return Document(out), ap


def test_word_layout_tables_on_top_emails_below(docx_all):
    doc, ap = docx_all
    body = [c.tag.split("}")[1] for c in doc.element.body]
    assert body.index("tbl") < next(i for i, c in enumerate(doc.element.body) if c.tag.endswith("}p") and "Email 1" in "".join(c.itertext()))
    assert [p.text for p in doc.paragraphs if p.text.startswith("At a glance")]
    first_table = doc.tables[0]
    assert [c.text for c in first_table.rows[0].cells][:3] == ["#", "Company", "Naming moment"]
    assert len(first_table.rows) == len(ap) + 1
    assert "SYNTHETIC TEST DATA" in doc.paragraphs[2].text


def test_three_emails_per_company_with_cadence(docx_all):
    doc, ap = docx_all
    heads = [p.text for p in doc.paragraphs if p.text.startswith("Email ")]
    assert len(heads) == 3 * len(ap)
    assert any("Day 0" in h for h in heads) and any("Day 5" in h for h in heads) and any("Day 12" in h for h in heads)


def email_boxes(doc):
    return [t.rows[0].cells[0].text for t in doc.tables if t.rows[0].cells[0].text.startswith("Subject:")]


def test_email_rules(docx_all):
    doc, _ = docx_all
    boxes = email_boxes(doc)
    assert len(boxes) == 24
    banned = ["naming problem", "bad name", "your name is", "guarantee", "unique opportunity", "act now", "lawsuit", "sued", "trademark dispute", "—", "white paper", "per the deck", "source document", "evidence level", "playbook", "(also"]
    for b in boxes:
        low = b.lower()
        assert not any(x in low for x in banned), b[:200]
        assert "@" not in b          # never an invented address inside an email body
    for i in range(0, 24, 3):
        d0, d5, d12 = boxes[i:i + 3]
        assert d5 != d0 and d12 != d0 and d5.split("\n")[0].startswith("Subject: Re:")
        assert "reply “no”" in d12 and "not follow up again" in d12.lower()       # easy way to decline
        assert "Brand Acumen" in d0 and "?" in d0                                  # one small, specific next step
    assert not any("Zentara" in b for b in boxes)      # the disputed name never appears in outreach


def test_past_example_present_only_when_similar(docx_all):
    doc, ap = docx_all
    boxes = email_boxes(doc)
    for i, a in enumerate(ap):
        d0 = boxes[3 * i]
        sel = emails.choose(a.opp)
        if sel["lead"]:
            assert sel["lead"].display in d0                      # a deck story from the prospect's field
        elif sel["mode"] == "example":
            assert sel["example"]["name"].split(" (")[0] in d0     # a similar example from the workbook
        else:
            assert "Our team created" not in d0 and "Our team named" not in d0


def test_new_leader_row_shows_wait_in_schedule(docx_all):
    doc, _ = docx_all
    sched = [t for t in doc.tables if len(t.rows[0].cells) > 2 and t.rows[0].cells[2].text.startswith("Email 1")][0]
    row = next(r for r in sched.rows if "Brindle" in r.cells[1].text)
    assert "Wait" in row.cells[5].text and "2026-12-23" in row.cells[5].text
    assert "23 Dec 2026" in row.cells[2].text      # Day 0 moved to the end of the 4-week wait


def test_inserting_a_column_does_not_break_stage_2(xlsx):
    approve(xlsx, ids_for(xlsx, "Veltrax"))
    wb = load_workbook(xlsx)
    ws = wb["Opportunities"]
    ws.insert_cols(3)                     # a user adds a column of their own
    ws.cell(row=4, column=3, value="My column")
    wb.save(xlsx)
    ap, _, _ = approvals.read_approved(xlsx)
    assert [a.opp.company for a in ap] == ["Veltrax Therapeutics"] and ap[0].opp.contact.name == "Dana Whitfield"
    assert ap[0].opp.total == 27 and not any("not a whole number" in w for w in ap[0].warnings)
