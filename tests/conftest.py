import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TODAY = date(2026, 11, 30)
FIX = ROOT / "tests" / "fixtures"
EXAMPLES = ROOT / "data" / "Brand_Acumen_Past_Naming_Examples.xlsx"


@pytest.fixture(scope="session")
def run_pharma():
    from naming_radar import pipeline
    opps, log, by_url = pipeline.run("pharma", offline_path=str(FIX / "synthetic_pharma.json"), fetch_text=False,
                                     use_gdelt=False, conflicts_path=str(FIX / "conflicts_demo.txt"),
                                     examples_path=str(EXAMPLES), today=TODAY)
    return opps, log, by_url


@pytest.fixture()
def by_company(run_pharma):
    return {o.company: o for o in run_pharma[0]}
