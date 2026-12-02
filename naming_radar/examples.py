"""Pick a similar past naming from Brand_Acumen_Past_Naming_Examples.xlsx, ONLY IF similar and possible.

Standing rule: the example must relate to the reason for the prospect's naming moment and align
with the industry; a merger or split may borrow an example from another field. If nothing fits we
return nothing instead of forcing one. Level C (name only) is never used. Everything said about an
example comes from the workbook; the Playbook still requires client permission before use."""
from __future__ import annotations

import re
from pathlib import Path

import openpyxl

# moment -> ordered list of (name fragment, industry-keys it is "same field" for, allow_cross_industry)
PREFS: dict[str, list[tuple[str, tuple[str, ...], bool]]] = {
    "merger_acquisition": [("Acelity", ("medical", "pharma"), True)],
    "spin_off": [("Momentive", ("industrial", "tech", "medical"), True), ("Infineon", ("tech", "industrial"), True)],
    "drug_approval": [("EXONDYS", ("pharma",), False), ("Veozah", ("pharma",), False), ("Lantus", ("pharma",), False),
                      ("Xenical", ("pharma",), False), ("Xience", ("medical",), False), ("Venue", ("medical",), False)],
    "new_product_launch": [("Xbox", ("tech", "phones"), False), ("Escalade", ("automobile",), False),
                           ("Xience", ("medical",), False), ("Swash", ("consumer",), False)],
    "forced_rename": [("Outlook", ("tech", "phones"), False), ("EXONDYS", ("pharma",), False),
                      ("Escalade", ("automobile",), False)],
    "line_extension": [("LYRIQ", ("automobile",), False), ("Profile", ("consumer", "tech"), True)],
    "market_entry": [("PowerCheck", ("consumer",), True)],
    "rebrand": [("Acelity", ("medical",), False), ("Xbox", ("tech", "phones"), False),
                ("LYRIQ", ("automobile",), False), ("Lantus", ("pharma",), False)],
    "new_company": [("Xbox", ("tech", "phones"), False)],
    "portfolio_cleanup": [("Profile", ("consumer", "tech", "automobile", "medical", "pharma"), True)],
}

DOMAIN_ALIAS = {"pharma": "pharma", "medical": "medical", "tech": "tech", "phones": "phones",
                "automobile": "automobile", "custom": "consumer", "generic": "consumer"}


class Examples:
    def __init__(self, path: str | Path | None):
        self.rows: list[dict] = []
        self.blocked: set[str] = set()
        self.cases: list[dict] = []
        self.loaded = False
        if path and Path(path).exists():
            wb = openpyxl.load_workbook(path, data_only=True)
            ws = wb["All Examples"]
            for r in ws.iter_rows(min_row=2, values_only=True):
                if r[0] is None:
                    continue
                self.rows.append({"n": r[0], "level": r[1], "industry": r[2] or "", "client": r[3] or "",
                                  "name": r[4] or "", "what": r[5] or "", "source": r[6] or "",
                                  "where": r[7] or "", "note": r[8] or ""})
            if "Case Studies" in wb.sheetnames:
                for r in wb["Case Studies"].iter_rows(min_row=2, values_only=True):
                    if r[0]:
                        self.cases.append({"name": str(r[0]), "situation": r[3] or "", "result": r[6] or ""})
            if "Do Not Cite Yet" in wb.sheetnames:
                for r in wb["Do Not Cite Yet"].iter_rows(min_row=2, values_only=True):
                    if r[0]:
                        self.blocked.add(str(r[0]).lower())
            self.loaded = True

    def find(self, fragment: str) -> dict | None:
        for r in self.rows:
            if fragment.lower() in r["name"].lower() and r["level"] in ("A", "B"):
                # 'Do Not Cite Yet' lists unchosen finalists and unconfirmed credentials; block only an item
                # whose own name (first entry) is this example
                if any(b.split(",")[0].strip().lower().startswith(fragment.lower()) for b in self.blocked):
                    continue
                return r
        return None

    def match(self, moment: str, domain: str) -> dict:
        """Return {} when nothing similar fits."""
        if not self.loaded:
            return {}
        dkey = DOMAIN_ALIAS.get(domain, "consumer")
        best: dict = {}
        for frag, fields, cross in PREFS.get(moment, []):
            row = self.find(frag)
            if not row:
                continue
            same_field = dkey in fields
            if not (same_field or cross):
                continue
            fit = "strong" if same_field else "moderate"
            cand = {"name": row["name"].split(" (")[0], "client": row["client"], "industry": row["industry"],
                    "what": row["what"], "level": row["level"], "where": row["where"], "note": row["note"],
                    "fit": fit, "frag": frag}
            if not best or (fit == "strong" and best["fit"] != "strong"):
                best = cand
            if fit == "strong":
                break
        if best:
            case = next((c for c in self.cases if best["frag"].lower() in c["name"].lower()), None)
            first, sit = "", ""
            if case and case["situation"]:
                parts = re.split(r"(?<=[.!?])\s", case["situation"].strip())
                sit = parts[0]
                if len(parts) > 1 and len(sit) + len(parts[1]) < 300:
                    sit += " " + parts[1]
            best["situation"] = sit
            if case and case["result"]:
                first = re.split(r"(?<=[.!?])\s", case["result"].strip())[0][:260]
            best["detail"] = first
            best["sentence"] = (f"Brand Acumen created {best['name']} for {best['client']}: "
                                f"{best['what'][0].lower() + best['what'][1:] if best['what'] else 'a new name'}")
            best["caution"] = ("Confirm client permission before using this case (Playbook rule)."
                               + (" Client and name come from a credentials slide only." if best["level"] == "B" else ""))
        return best
