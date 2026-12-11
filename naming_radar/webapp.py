"""Tiny web wrapper (Flask) so anyone can use the two stages from a browser.

It is STATELESS on purpose, which is what free hosts need:
  stage 1  POST /find   (domain, days)   -> downloads the review workbook (.xlsx)
  stage 2  POST /draft  (edited .xlsx)   -> downloads the Word outreach drafts (.docx)
The human review happens in Excel between the two calls; nothing is stored on the server.

Hosting notes (see docs/WORKFLOW.md): Vercel Hobby functions stop after 300 s, so live runs are
capped (few queries, few pages). Longer runs belong on your computer or GitHub Actions."""
from __future__ import annotations

import os
import shutil
import tempfile
import threading
import time
import uuid
from datetime import date
from pathlib import Path

from flask import Flask, Response, abort, request, send_file

os.environ.setdefault("NR_CACHE_DIR", os.path.join(tempfile.gettempdir(), "nr_cache"))

from . import approvals, config, drafts, excel_out, llm, pipeline  # noqa: E402
from . import regions as rg  # noqa: E402
from .sources import rss  # noqa: E402
from .ui import PAGE  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
MAX_DRAFTS_ONLINE = 8

def _client_from(form):
    """The free-LLM handle for this request. A pasted key lives in memory for this request only: it is never stored, logged or put in a file."""
    keys = {}
    provider, key = (form.get("ai_provider") or "").strip(), (form.get("ai_key") or "").strip()[:300]
    if provider in llm.PROVIDERS and key:
        keys[provider] = key
    # a key the person pasted is theirs, so it is tried first; the server's own keys and the other providers follow
    order = ([provider] + [p for p in llm.DEFAULT_ORDER if p != provider]) if keys else None
    client = llm.LLM(keys=keys, order=order, timeout=45)
    return client if client.available() else None


def _client_from_form():
    return _client_from(request.form)


# On a server that keeps running (a laptop, Hugging Face, Render) long jobs run in the background and the page shows progress.
# Vercel freezes a function when the response is sent, so there the job runs inside the request instead.
ASYNC = not os.environ.get("VERCEL")
JOB_TTL = 3600                  # a finished file is kept for an hour, then deleted
MAX_RUNNING_JOBS = 3
JOBS: dict[str, dict] = {}
_jobs_lock = threading.Lock()


def _sweep_jobs() -> None:
    now = time.time()
    with _jobs_lock:
        for jid in [j for j, v in JOBS.items() if v["state"] != "running" and now - v["finished"] > JOB_TTL]:
            path = JOBS.pop(jid).get("path")
            if path:
                shutil.rmtree(Path(path).parent, ignore_errors=True)


def _start_job(build) -> str:
    """Run build(progress) -> (path, download_name) in a thread. Nothing but status text and the finished file is kept."""
    _sweep_jobs()
    with _jobs_lock:
        if sum(1 for v in JOBS.values() if v["state"] == "running") >= MAX_RUNNING_JOBS:
            abort(429, "The server is busy with other runs. Please try again in a few minutes.")
        jid = uuid.uuid4().hex[:16]
        JOBS[jid] = {"state": "running", "msg": "Starting", "done": 0, "total": 0, "started": time.time(), "finished": 0.0}
    job = JOBS[jid]

    def progress(msg: str, done: int = 0, total: int = 0) -> None:
        job.update(msg=msg, done=done, total=total)

    def work() -> None:
        try:
            path, name = build(progress)
            job.update(path=str(path), name=name, state="done")
        except Exception as e:  # noqa: BLE001
            job.update(state="error", error=str(e) if isinstance(e, ValueError) else f"Something went wrong ({type(e).__name__}). Please try again.")
        finally:
            job["finished"] = time.time()
    threading.Thread(target=work, daemon=True).start()
    return jid


@app.get("/config")
def config_info():
    return {"async": ASYNC}


@app.get("/job/<jid>")
def job_status(jid: str):
    job = JOBS.get(jid)
    if not job:
        abort(404, "That run is no longer available. Please start it again.")
    out = {k: job.get(k) for k in ("state", "msg", "done", "total", "error")}
    out["seconds"] = int((job["finished"] or time.time()) - job["started"])
    return out


@app.get("/job/<jid>/file")
def job_file(jid: str):
    job = JOBS.get(jid)
    if not job or job["state"] != "done":
        abort(404, "That file is not ready or is no longer available. Please start the run again.")
    return send_file(job["path"], as_attachment=True, download_name=job["name"])


@app.get("/")
def index():
    return Response(PAGE, mimetype="text/html")


def _find_prepare(form):
    domain = (form.get("domain") or "").strip()[:60]
    if not domain:
        abort(400, "Type a domain")
    days = max(7, min(60, int(form.get("days") or config.FRESH_DAYS)))
    requested = max(0, min(50, int(form.get("requested") or 0)))
    sample = bool(form.get("sample"))
    kwargs = dict(days=days, conflicts_path=str(ROOT / "data" / "conflicts.txt"), requested=requested,
                  examples_path=str(ROOT / "data" / "Brand_Acumen_Past_Naming_Examples.xlsx"),
                  covered_path=str(ROOT / "data" / "already_covered.txt"))
    if sample:
        kwargs.update(offline_path=str(ROOT / "tests" / "fixtures" / "synthetic_pharma.json"), fetch_text=False,
                      use_gdelt=False, today=date(2026, 11, 30), name_check=False)
    else:
        scope = (form.get("scope") or "world").strip()
        scope = scope if scope in rg.SCOPES else "world"
        feeds = rss.read_feed_file(ROOT / "data" / "feeds.txt") or rss.DEFAULT_FEEDS
        if os.environ.get("VERCEL"):
            # Vercel stops a request after 300 seconds: a time budget for the searches, fewer pages and name checks
            kwargs.update(max_fetch=20, use_gdelt=True, feeds=feeds, max_queries=8, max_name_checks=10,
                          scope=scope, budget_seconds=int(os.environ.get("NR_SEARCH_BUDGET", "140")))
        else:
            # your own server (a laptop, Hugging Face, Render ...): the same limits as the command line
            kwargs.update(max_fetch=60, use_gdelt=True, feeds=feeds, max_queries=24, max_name_checks=40,
                          scope=scope, budget_seconds=int(os.environ.get("NR_SEARCH_BUDGET", "420")))
    if form.get("keep_ro"):
        kwargs["keep_research_only"] = True
    client = _client_from(form) if form.get("ai") and not sample else None
    if client:
        kwargs["triage_client"] = client
    return domain, kwargs, sample


def _find_build(domain, kwargs, sample, progress=None):
    opps, log, _ = pipeline.run(domain, progress=progress, **kwargs)
    if progress:
        progress("Building your Excel", 0, 0)
    out = Path(tempfile.mkdtemp()) / f"Naming_Opportunities_{domain.replace(' ', '_')}_{log.today.isoformat()}.xlsx"
    banner = "SYNTHETIC TEST DATA: companies and events are invented to test the tool." if sample else ""
    excel_out.write(opps, log, out, banner=banner)
    return out, out.name


@app.post("/find")
def find():
    domain, kwargs, sample = _find_prepare(request.form)
    out, name = _find_build(domain, kwargs, sample)
    return send_file(out, as_attachment=True, download_name=name)


@app.post("/find/start")
def find_start():
    domain, kwargs, sample = _find_prepare(request.form)
    return {"id": _start_job(lambda progress: _find_build(domain, kwargs, sample, progress))}


def _draft_prepare(form, files):
    f = files.get("xlsx")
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
    if len(approved) > MAX_DRAFTS_ONLINE:
        abort(400, f"The online version drafts at most {MAX_DRAFTS_ONLINE} companies at a time. Set Approve = Yes on fewer rows, or run it on your computer.")
    client = _client_from(form) if form.get("ai") else None
    return approved, meta, src, client


def _draft_build(approved, meta, src, client, progress=None):
    out = src.parent / "Outreach_Drafts.docx"
    synthetic = bool(meta.get("synthetic"))
    today = date.today()
    nr = approvals.read_not_recommended(src, today)
    drafts.write(approved, out, sender="", start=today, domain=meta.get("domain", ""), synthetic=synthetic,
                 client=client, live=not synthetic, requested=int(meta.get("requested") or 0),
                 not_recommended=nr, today=today, progress=progress)
    return out, "Outreach_Drafts.docx"


@app.post("/draft")
def draft():
    approved, meta, src, client = _draft_prepare(request.form, request.files)
    out, name = _draft_build(approved, meta, src, client)
    return send_file(out, as_attachment=True, download_name=name)


@app.post("/draft/start")
def draft_start():
    approved, meta, src, client = _draft_prepare(request.form, request.files)
    return {"id": _start_job(lambda progress: _draft_build(approved, meta, src, client, progress))}


@app.get("/llm-status")
def llm_status():
    """Which free AI options the server itself has set up (never a key)."""
    return {"providers": llm.status()}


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
