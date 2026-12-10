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
    r2 = c.post("/draft", data={"xlsx": (buf, "radar.xlsx")}, content_type="multipart/form-data")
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


def test_page_offers_free_ai_options_and_never_asks_for_a_sender_name():
    page = app.test_client().get("/").data.decode()
    for must in ('name="ai"', 'name="ai_key"', 'name="requested"', "never saved", "aistudio.google.com", 'max="60"'):
        assert must in page
    assert 'name="sender"' not in page


def test_llm_status_never_returns_a_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "SECRET-VALUE")
    r = app.test_client().get("/llm-status")
    assert r.status_code == 200 and b"SECRET-VALUE" not in r.data and b"groq" in r.data


def test_draft_with_ai_and_a_pasted_key_uses_it_for_the_request_only(monkeypatch):
    from naming_radar import llm
    seen = {}

    def fake_ask_json(self, prompt, **kw):
        seen["key"] = self.keys.get("groq")
        seen["prompt"] = prompt
        return None            # the model "fails": the template is used and the file still builds
    monkeypatch.setattr(llm.LLM, "ask_json", fake_ask_json)
    c = app.test_client()
    r = c.post("/find", data={"domain": "pharma", "sample": "on"})
    wb = load_workbook(io.BytesIO(r.data))
    ws = wb["Opportunities"]
    for row in range(5, ws.max_row + 1):
        if ws.cell(row=row, column=6).value == "Veltrax Therapeutics":
            ws.cell(row=row, column=2, value="Yes")
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    r2 = c.post("/draft", data={"xlsx": (buf, "r.xlsx"), "ai": "on", "ai_provider": "groq", "ai_key": "gsk_test"},
                content_type="multipart/form-data")
    assert r2.status_code == 200 and r2.data[:2] == b"PK"
    assert seen["key"] == "gsk_test" and "Dana" not in seen["prompt"]            # the contact's name is never sent
    from docx import Document
    d = Document(io.BytesIO(r2.data))
    assert not any("End of Year Outreach" in p.text for p in d.paragraphs)      # EOY only when the sheet has an EOY column with Yes
