"""SEC EDGAR full-text search (experimental). Needs NR_USER_AGENT with your name and email, and
stays under 10 requests/second (we do one every 0.25 s or slower).

The endpoint is undocumented-but-public (efts.sec.gov/LATEST/search-index) and may change, so this
source is optional and reports failure instead of raising. `selftest --live` shows whether it works."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from .. import http
from . import Article, SourceReport

TERMS_8K = ['"SpinCo"', '"new name"', '"rebrand"', '"trademark" "cease and desist"']


def fetch(terms: list[str] | None = None, *, days: int = 30, forms: str = "8-K") -> tuple[list[Article], SourceReport]:
    terms = terms or TERMS_8K
    arts, errors = [], []
    start = (date.today() - timedelta(days=days)).isoformat()
    end = date.today().isoformat()
    for term in terms:
        try:
            r = http.get("https://efts.sec.gov/LATEST/search-index",
                         params={"q": term, "forms": forms, "startdt": start, "enddt": end})
            if r.status_code != 200:
                errors.append(f"HTTP {r.status_code}")
                continue
            for h in (r.json().get("hits", {}).get("hits", []) or [])[:25]:
                s = h.get("_source", {})
                names = s.get("display_names") or []
                ciks = s.get("ciks") or []
                adsh = s.get("adsh", "")
                if not names or not adsh or not ciks:
                    continue
                cik = str(int(ciks[0]))
                url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{adsh}-index.htm"
                fd = s.get("file_date")
                pub = datetime.strptime(fd, "%Y-%m-%d") if fd else None
                name = names[0].split("  (")[0]
                arts.append(Article(title=f"{name}: {s.get('form', forms)} filing mentions {term}",
                                    url=url, published=pub, publisher="SEC EDGAR", source="edgar",
                                    query=term, tier="primary", text_level="none",
                                    extra={"company": name}))
        except Exception as e:  # noqa: BLE001
            errors.append(f"{type(e).__name__}: {str(e)[:80]}")
    return arts, SourceReport("sec_edgar", ok=bool(arts) or not errors, count=len(arts), note="; ".join(errors[:3]))
