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
    assert wb.sheetnames[:7] == ["Read Me", "Summary", "Scores", "Evidence", "Opportunities", "Screened out", "Run log"] and "_data" in wb.sheetnames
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
    out = drafts.write(ap, tmp_path / "d.docx", sender="Test Sender", start=TODAY, domain="pharma", synthetic=True, live=False, today=TODAY)
    d = Document(out)
    boxes = email_boxes(d)
    primary = boxes[:3]
    assert all("Dear Alex," in b for b in primary) and all("Dear [NAME TO CONFIRM]," in b for b in boxes[3:])
    assert not any("gmail.com" in b for b in boxes)       # the rejected personal address never reaches an email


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
    out = drafts.write(ap, tmp_path / "all.docx", sender="Test Sender", start=TODAY, domain="pharma", synthetic=True, live=False, today=TODAY)
    return Document(out), ap


def test_word_layout_is_lean_companies_table_then_facts_and_emails(docx_all):
    doc, ap = docx_all
    heads = [p.text for p in doc.paragraphs]
    order = ["Companies", "Facts checked", "Primary emails", "Backup emails"]
    pos = [heads.index(h) for h in order]
    assert pos == sorted(pos)
    first_table = doc.tables[0]
    assert [c.text for c in first_table.rows[0].cells] == ["#", "Company", "Person to contact", "Day 0", "Emails", "Note"]
    assert len(first_table.rows) == len(ap) + 1
    assert "SYNTHETIC TEST DATA" in doc.paragraphs[2].text and "no email addresses or LinkedIn pages were looked up" in doc.paragraphs[1].text
    assert any(h.startswith("Email 1, Day 0 (") for h in heads) and any(h.startswith("Backup email 3, Day 12 (") for h in heads)
    assert any(h.startswith("Send only if the primary has not replied") for h in heads)
    # everything the reviewer called unneeded is gone
    for gone in ("The result in short", "At a glance", "What I checked", "Not recommended, and why", "Before you send",
                 "Send log (prospect, date, story used, sources)", "Wording:", "Rules:"):
        assert not any(h.startswith(gone) for h in heads), gone
    assert not any("words, excluding salutation and sign-off" in h for h in heads)
    assert not any("Not verified:" in h for h in heads)
    assert len(doc.tables) == 1 + 6 * (len(ap))          # the companies table plus one box per email, nothing else


def test_three_emails_per_company_with_cadence(docx_all):
    doc, ap = docx_all
    heads = [p.text for p in doc.paragraphs if p.text.startswith("Email ") or p.text.startswith("Backup email ")]
    assert len(heads) == 6 * len(ap)
    assert any("Day 0" in h for h in heads) and any("Day 5" in h for h in heads) and any("Day 12" in h for h in heads)
    assert all(re.search(r"\((Wed|Thu|Fri) \d\d \w{3} 20\d\d\)", h) for h in heads if "Day 0" in h)     # Day 0 only on Wed, Thu or Fri


def email_boxes(doc):
    return [t.rows[0].cells[0].text for t in doc.tables if t.rows[0].cells[0].text.startswith("Subject:")]


def test_email_rules(docx_all):
    doc, ap = docx_all
    boxes = email_boxes(doc)
    assert len(boxes) == 6 * len(ap)
    banned = ["naming problem", "bad name", "your name is", "guarantee", "unique opportunity", "act now", "lawsuit", "sued", "trademark dispute",
              "—", "–", "white paper", "per the deck", "source document", "evidence level", "playbook", "(also", "pivotal", "dispute"]
    for b in boxes:
        low = b.lower()
        assert not any(x in low for x in banned), b[:200]
        assert "@" not in b          # never an invented address inside an email body
        assert b.rstrip().endswith("With kind regards,\nBrand Acumen") and "\nDear " in b
    for i in range(0, len(boxes), 3):
        d0, d5, d12 = boxes[i:i + 3]
        assert d5 != d0 and d12 != d0 and d12.split("\n")[0].startswith("Subject: Re:") and not d5.split("\n")[0].startswith("Subject: Re:")
        assert "reply “no”" in d12 and "not follow up again" in d12.lower()       # easy way to decline
        assert "Brand Acumen" in d0 and "?" in d0                                  # one small, specific next step
    assert not any("Zentara" in b for b in boxes)      # the disputed name never appears in outreach


def test_past_example_present_only_when_similar(docx_all):
    doc, ap = docx_all
    boxes = email_boxes(doc)
    for i, a in enumerate(ap):
        d0 = boxes[6 * i]
        sel = emails.choose(a.opp)
        if sel["lead"]:
            assert sel["lead"].display in d0                      # a deck story from the prospect's field
        elif sel["mode"] == "example":
            assert sel["example"]["name"].split(" (")[0] in d0     # a similar example from the workbook
        else:
            assert "Our team created" not in d0 and "Our team named" not in d0


def test_new_leader_row_shows_wait_in_the_companies_table(docx_all):
    doc, _ = docx_all
    row = next(r for r in doc.tables[0].rows if "Brindle" in r.cells[1].text)
    assert "Wed 23 Dec 2026" in row.cells[3].text              # Day 0 moved to the end of the 4-week wait, on a Wednesday
    assert "Hold: wait" in row.cells[5].text
    assert any(p.text.startswith("New leader: wait until 2026-12-23") for p in doc.paragraphs)


def test_not_recommended_lists_unapproved_rows(xlsx):
    approve(xlsx, ids_for(xlsx, "Veltrax"))
    rows = approvals.read_not_recommended(xlsx, TODAY)
    assert any("Halcyon" in c for c, _, _ in rows) and not any("Veltrax" in c for c, _, _ in rows)
    assert all("days old" in n or n == "date not shown" for _, n, _ in rows)


def test_csv_for_mail_merge_has_no_looked_up_addresses(xlsx, tmp_path):
    approve(xlsx, ids_for(xlsx, "Veltrax"))
    ap, _, _ = approvals.read_approved(xlsx)
    drafts.write(ap, tmp_path / "d.docx", sender="", start=TODAY, domain="pharma", live=False, today=TODAY, csv_path=tmp_path / "d.csv")
    rows = (tmp_path / "d.csv").read_text(encoding="utf-8-sig").splitlines()
    assert rows[0].startswith("company,sequence,day,send_date") and len(rows) > 6
    assert "@" not in "\n".join(rows[1:])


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


def _add_eoy_column(p, values, header="EOY"):
    wb = load_workbook(p)
    ws = wb["Opportunities"]
    col = ws.max_column + 1
    ws.cell(row=4, column=col, value=header)
    for r in range(5, ws.max_row + 1):
        oid = ws.cell(row=r, column=1).value
        if oid in values:
            ws.cell(row=r, column=col, value=values[oid])
    wb.save(p)


def test_eoy_is_off_unless_the_reviewer_adds_an_eoy_column(xlsx, tmp_path):
    assert "eoy" not in " | ".join(str(c.value).lower() for c in load_workbook(xlsx)["Opportunities"][4])   # never added by the tool
    v, p_ = ids_for(xlsx, "Veltrax")[0], ids_for(xlsx, "Pelagic")[0]
    approve(xlsx, [v, p_])
    ap, _, _ = approvals.read_approved(xlsx)
    assert not any(a.eoy for a in ap)
    out = drafts.write(ap, tmp_path / "n.docx", sender="T", start=TODAY, domain="pharma", synthetic=True, live=False, today=TODAY)
    text = "\n".join(p.text for p in Document(out).paragraphs)
    assert "End of Year" not in text and "[End of Year version]" not in text


def test_eoy_column_marks_only_the_rows_with_yes(xlsx, tmp_path):
    v, p_ = ids_for(xlsx, "Veltrax")[0], ids_for(xlsx, "Pelagic")[0]
    approve(xlsx, [v, p_])
    _add_eoy_column(xlsx, {v: "Yes", p_: "maybe"})
    ap, _, _ = approvals.read_approved(xlsx)
    by = {a.opp.company.split()[0]: a for a in ap}
    assert by["Veltrax"].eoy is True and by["Pelagic"].eoy is False
    assert any("EOY value 'maybe'" in w for w in by["Pelagic"].warnings)
    out = drafts.write(ap, tmp_path / "e.docx", sender="T", start=TODAY, domain="pharma", synthetic=True, live=False, today=TODAY)
    d = Document(out)
    tagged = [t.text for t in d.paragraphs if t.text.endswith("[End of Year version]")]
    assert len(tagged) == 6                      # 3 primary + 3 backup emails, for Veltrax only
    table = d.tables[0]
    modes = {r.cells[1].text.split()[0]: r.cells[4].text for r in table.rows[1:]}
    assert modes["Veltrax"] == "End of Year" and modes["Pelagic"] == "Standard"


def test_eoy_column_alone_does_not_approve_or_change_other_rows(xlsx):
    v = ids_for(xlsx, "Veltrax")[0]
    approve(xlsx, [v])
    _add_eoy_column(xlsx, {ids_for(xlsx, "Pelagic")[0]: "Yes"})      # EOY=Yes on a row that is not approved
    ap, _, _ = approvals.read_approved(xlsx)
    assert [a.opp.company for a in ap] == ["Veltrax Therapeutics"] and ap[0].eoy is False


def _rewrite_ids(p, fn):
    wb = load_workbook(p)
    ws = wb["Opportunities"]
    rows = [r for r in range(5, ws.max_row + 1) if ws.cell(r, 1).value]
    for k, r in enumerate(rows, 1):
        ws.cell(r, 1).value = fn(k, ws.cell(r, 1).value)
    wb.save(p)


def test_approvals_survive_a_renumbered_hash_column(xlsx):
    approve(xlsx, ids_for(xlsx, "Veltrax") + ids_for(xlsx, "Pelagic"))
    _rewrite_ids(xlsx, lambda k, old: k)                                   # PHO-001 became 1, 2, 3 ...
    ap, _, problems = approvals.read_approved(xlsx)
    assert sorted(a.opp.company.split()[0] for a in ap) == ["Pelagic", "Veltrax"] and not problems
    assert all(any("# cell was changed" in w for w in a.warnings) for a in ap)


def test_approvals_survive_blank_or_retyped_ids_and_sorted_rows(xlsx):
    approve(xlsx, ids_for(xlsx, "Veltrax"))
    _rewrite_ids(xlsx, lambda k, old: None if k % 2 else "x")             # lost or retyped
    ap, _, problems = approvals.read_approved(xlsx)
    assert [a.opp.company for a in ap] == ["Veltrax Therapeutics"]
    # rows sorted in Excel: the company name still finds the record
    wb = load_workbook(xlsx)
    ws = wb["Opportunities"]
    rows = [r for r in range(5, ws.max_row + 1) if ws.cell(r, 1).value or ws.cell(r, 6).value]
    vals = [[ws.cell(r, c).value for c in range(1, 7)] for r in rows][::-1]
    for r, v in zip(rows, vals):
        for c, x in enumerate(v, 1):
            ws.cell(r, c).value = x
    wb.save(xlsx)
    ap, _, _ = approvals.read_approved(xlsx)
    assert [a.opp.company for a in ap] == ["Veltrax Therapeutics"]


def test_unmatchable_yes_rows_get_a_clear_message_not_nothing_to_draft(xlsx):
    approve(xlsx, ids_for(xlsx, "Veltrax"))
    wb = load_workbook(xlsx)
    ws = wb["Opportunities"]
    for r in range(5, ws.max_row + 1):
        if ws.cell(r, 1).value:
            ws.cell(r, 1).value = "zz"
            ws.cell(r, 6).value = "Something else entirely"
    wb.save(xlsx)
    ap, _, problems = approvals.read_approved(xlsx)
    assert ap == [] and len(problems) == 1 and "could not be matched" in problems[0] and "Nothing to draft" not in problems[0]
