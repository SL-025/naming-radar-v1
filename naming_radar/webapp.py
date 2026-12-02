"""Tiny web wrapper (Flask) so anyone can use the two stages from a browser.

It is STATELESS on purpose, which is what free hosts need:
  stage 1  POST /find   (domain, days)   -> downloads the review workbook (.xlsx)
  stage 2  POST /draft  (edited .xlsx)   -> downloads the Word outreach drafts (.docx)
The human review happens in Excel between the two calls; nothing is stored on the server.

Hosting notes (see docs/WORKFLOW.md): Vercel Hobby functions stop after 300 s, so live runs are
capped (few queries, few pages). Longer runs belong on your computer or GitHub Actions."""
from __future__ import annotations

import os
import tempfile
from datetime import date
from pathlib import Path

from flask import Flask, Response, abort, request, send_file

os.environ.setdefault("NR_CACHE_DIR", os.path.join(tempfile.gettempdir(), "nr_cache"))

from . import approvals, config, drafts, excel_out, pipeline  # noqa: E402
from .ui import PAGE  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

@app.get("/")
def index():
    return Response(PAGE, mimetype="text/html")


@app.post("/find")
def find():
    domain = (request.form.get("domain") or "").strip()[:60]
    if not domain:
        abort(400, "Type a domain")
    days = max(3, min(30, int(request.form.get("days") or 14)))
    sample = bool(request.form.get("sample"))
    kwargs = dict(days=days, conflicts_path=str(ROOT / "data" / "conflicts.txt"),
                  examples_path=str(ROOT / "data" / "Brand_Acumen_Past_Naming_Examples.xlsx"))
    if sample:
        kwargs.update(offline_path=str(ROOT / "tests" / "fixtures" / "synthetic_pharma.json"), fetch_text=False,
                      use_gdelt=False, today=date(2026, 11, 30))
    else:
        kwargs.update(max_fetch=20, use_gdelt=True, feeds=[])
    opps, log, _ = pipeline.run(domain, **kwargs)
    out = Path(tempfile.mkdtemp()) / f"Naming_Opportunities_{domain.replace(' ', '_')}_{log.today.isoformat()}.xlsx"
    banner = "SYNTHETIC TEST DATA: companies and events are invented to test the tool." if sample else ""
    excel_out.write(opps, log, out, banner=banner)
    return send_file(out, as_attachment=True, download_name=out.name)


@app.post("/draft")
def draft():
    f = request.files.get("xlsx")
    if not f or not f.filename.lower().endswith(".xlsx"):
        abort(400, "Upload the .xlsx you got from step 1")
    tmp = Path(tempfile.mkdtemp())
    src = tmp / "in.xlsx"
    f.save(src)
    try:
        approved, meta, problems = approvals.read_approved(src)
    except Exception:  # noqa: BLE001
        abort(400, "That file is not a Naming Radar workbook")
    if not approved:
        abort(400, "; ".join(problems) or "No approved rows")
    out = tmp / "Outreach_Drafts.docx"
    drafts.write(approved, out, sender=(request.form.get("sender") or "Shubham Limbachiya")[:60], start=date.today(),
                 domain=meta.get("domain", ""), synthetic=bool(meta.get("synthetic")))
    return send_file(out, as_attachment=True, download_name="Outreach_Drafts.docx")


# Vercel rewrites every URL to /api/index and Flask can see that path instead of the one the browser used.
# These two routes make the app work either way: GET shows the page, POST picks the step from what was sent.
@app.get("/api/index")
@app.get("/api/index/")
def index_on_vercel():
    return index()


@app.post("/api/index")
@app.post("/api/index/")
def post_on_vercel():
    return draft() if request.files.get("xlsx") else find()


if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", 5000)))
