import io
from datetime import date

from openpyxl import load_workbook

from naming_radar.webapp import app


def test_two_stage_flow_through_http():
    c = app.test_client()
    assert b"Naming Radar" in c.get("/").data
    r = c.post("/find", data={"domain": "pharma", "days": "14", "sample": "on"})
    assert r.status_code == 200 and r.data[:2] == b"PK"
    wb = load_workbook(io.BytesIO(r.data))
    ws = wb["Opportunities"]
    for row in range(5, ws.max_row + 1):
        if ws.cell(row=row, column=6).value == "Veltrax Therapeutics":
            ws.cell(row=row, column=2, value="Yes")
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    r2 = c.post("/draft", data={"xlsx": (buf, "radar.xlsx"), "sender": "Test Sender"}, content_type="multipart/form-data")
    assert r2.status_code == 200 and r2.data[:2] == b"PK"
    from docx import Document
    d = Document(io.BytesIO(r2.data))
    assert any("Veltrax" in p.text for p in d.paragraphs)


def test_draft_rejects_junk_and_no_approvals():
    c = app.test_client()
    assert c.post("/draft", data={"xlsx": (io.BytesIO(b"not excel"), "x.xlsx")}, content_type="multipart/form-data").status_code == 400
    r = c.post("/find", data={"domain": "pharma", "sample": "on"})
    r2 = c.post("/draft", data={"xlsx": (io.BytesIO(r.data), "x.xlsx")}, content_type="multipart/form-data")
    assert r2.status_code == 400 and b"No rows have Approve" in r2.data


def test_find_requires_domain():
    assert app.test_client().post("/find", data={"domain": " "}).status_code == 400
