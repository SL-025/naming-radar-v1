"""ClinicalTrials.gov API v2 (no key). Implements the Pharma guide: industry-sponsored Phase 3
(or 2/3) trials whose primary completion falls 6 to 24 months from today are in the naming window.

Field names (from the public API field reference):
  protocolSection.identificationModule.nctId / briefTitle
  protocolSection.statusModule.primaryCompletionDateStruct.date
  protocolSection.sponsorCollaboratorsModule.leadSponsor.name / .class
  protocolSection.designModule.phases   (list, e.g. ["PHASE3"])
  protocolSection.armsInterventionsModule.interventions[].name / .type
  protocolSection.conditionsModule.conditions
Pagination is cursor based: pass nextPageToken back as pageToken.
All filtering is done here in Python so a change to the server-side query syntax cannot
silently hide results.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from .. import http
from . import Article, SourceReport

BASE = "https://clinicaltrials.gov/api/v2/studies"
FIELDS = ("NCTId,BriefTitle,OverallStatus,Phase,LeadSponsorName,LeadSponsorClass,"
          "PrimaryCompletionDate,StartDate,InterventionName,InterventionType,Condition")

# WHO INN stems and common code-name shapes: a candidate that looks like a code or INN and
# is not a brand. Real brand check still needs releases, Drugs@FDA and USPTO Class 5.
INN_STEMS = ("mab", "nib", "tide", "gliptin", "gliflozin", "vir", "stat", "pril", "sartan", "cept",
             "zumab", "ximab", "umab", "tinib", "ciclib", "parib", "lisib", "rafenib", "degib")
CODE_SHAPE = re.compile(r"^[A-Z]{2,6}[- ]?\d{2,6}[A-Za-z]?$")


def looks_unbranded(name: str) -> bool:
    n = name.strip()
    if CODE_SHAPE.match(n):
        return True
    low = n.lower()
    return any(low.endswith(s) for s in INN_STEMS)


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m"):
        try:
            d = datetime.strptime(s, fmt).date()
            return d
        except ValueError:
            continue
    return None


def study_to_article(study: dict, today: date, lo_months: int = 6, hi_months: int = 24) -> Article | None:
    p = study.get("protocolSection", {})
    ident = p.get("identificationModule", {})
    status = p.get("statusModule", {})
    spons = p.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {}) or {}
    phases = p.get("designModule", {}).get("phases", []) or []
    if spons.get("class") != "INDUSTRY":
        return None
    if not any(x in ("PHASE3", "PHASE2/PHASE3") for x in phases) and not (
            "PHASE2" in phases and "PHASE3" in phases):
        return None
    pcd = _parse_date((status.get("primaryCompletionDateStruct") or {}).get("date"))
    if not pcd:
        return None
    # primary completion must be 6 to 24 months from today
    lo = today + timedelta(days=int(lo_months * 30.4))
    hi = today + timedelta(days=int(hi_months * 30.4))
    if not (lo <= pcd <= hi):
        return None
    interventions = [i for i in (p.get("armsInterventionsModule", {}).get("interventions") or [])
                     if i.get("type") in ("DRUG", "BIOLOGICAL", "COMBINATION_PRODUCT")]
    candidates = [i["name"] for i in interventions if i.get("name") and looks_unbranded(i["name"])
                  and "placebo" not in i["name"].lower()]
    if not candidates:
        return None
    nct = ident.get("nctId", "")
    cond = ", ".join((p.get("conditionsModule", {}).get("conditions") or [])[:2])
    sponsor = spons.get("name", "")
    drug = candidates[0]
    phase_txt = "Phase 2/3" if "PHASE2" in phases else "Phase 3"
    text = (f"{sponsor} is running a {phase_txt} pivotal trial of {drug}"
            f"{' in ' + cond if cond else ''}. Primary completion is expected {pcd.isoformat()}. "
            f"The registry lists {sponsor} as an industry sponsor ({nct}).")
    return Article(title=f"{sponsor}: {phase_txt} trial of {drug} ({nct})",
                   url=f"https://clinicaltrials.gov/study/{nct}", published=datetime.combine(today, datetime.min.time()),
                   publisher="ClinicalTrials.gov", summary=text, text=text, text_level="full",
                   source="clinicaltrials", tier="primary",
                   extra={"drug": drug, "sponsor": sponsor, "nct": nct, "primary_completion": pcd.isoformat(),
                          "condition": cond, "phase": phase_txt, "brand_check": "pending"})


def fetch(*, today: date | None = None, condition: str = "", max_pages: int = 3, page_size: int = 200
          ) -> tuple[list[Article], SourceReport]:
    today = today or date.today()
    arts: list[Article] = []
    token = None
    pages = 0
    try:
        while pages < max_pages:
            params = {"format": "json", "pageSize": str(page_size), "fields": FIELDS,
                      "filter.overallStatus": "NOT_YET_RECRUITING|RECRUITING|ACTIVE_NOT_RECRUITING|ENROLLING_BY_INVITATION",
                      "query.term": "AREA[Phase]PHASE3", "sort": "PrimaryCompletionDate"}
            if condition:
                params["query.cond"] = condition
            if token:
                params["pageToken"] = token
            r = http.get(BASE, params=params)
            if r.status_code == 400 and "|" in params["filter.overallStatus"]:
                # the status list delimiter differs between API versions: retry with commas, then without
                params["filter.overallStatus"] = params["filter.overallStatus"].replace("|", ",")
                r = http.get(BASE, params=params)
                if r.status_code == 400:
                    params.pop("filter.overallStatus")
                    r = http.get(BASE, params=params)
            if r.status_code != 200:
                return arts, SourceReport("clinicaltrials", ok=False, count=len(arts),
                                          note=f"HTTP {r.status_code}: {r.text[:80]!r}")
            data = r.json()
            for s in data.get("studies", []):
                a = study_to_article(s, today)
                if a:
                    arts.append(a)
            token = data.get("nextPageToken")
            pages += 1
            if not token:
                break
    except Exception as e:  # noqa: BLE001
        return arts, SourceReport("clinicaltrials", ok=False, count=len(arts), note=f"{type(e).__name__}: {str(e)[:100]}")
    return arts, SourceReport("clinicaltrials", ok=True, count=len(arts))


def openfda_brand_check(drug: str) -> str:
    """Return 'found: <brand>' if openFDA lists the name, else 'not found (still check USPTO class 5)'.
    openFDA allows 240 requests/minute and 1,000/day per IP without a key."""
    try:
        r = http.get("https://api.fda.gov/drug/drugsfda.json",
                     params={"search": f'openfda.generic_name:"{drug}"', "limit": "1"})
        if r.status_code == 200:
            res = r.json().get("results", [])
            if res:
                brands = (res[0].get("openfda", {}) or {}).get("brand_name") or []
                return "found: " + (brands[0] if brands else "approved product exists")
            return "not found in Drugs@FDA (still check releases and USPTO Class 5)"
        if r.status_code == 404:
            return "not found in Drugs@FDA (still check releases and USPTO Class 5)"
    except Exception:  # noqa: BLE001
        pass
    return "could not check (do it by hand)"
