from datetime import datetime

from naming_radar import contacts, llm
from naming_radar.examples import Examples
from naming_radar.model import Opportunity
from naming_radar.signals import Signal
from conftest import EXAMPLES


def _opp():
    o = Opportunity(key="acme", company="Acme Corp", company_conf="high", domain="tech")
    o.primary_moment = "new_product_launch"
    o.signals = [Signal(moment="new_product_launch", kind="announcement", quote="q", url="u", publisher="p", tier="news",
                        published=datetime(2026, 11, 1), text_level="full", company="Acme Corp", company_conf="high")]
    return o


def test_contact_patterns():
    for txt, name, role in [
        ("Jane Roe, chief marketing officer of Acme, said the launch is on track.", "Jane Roe", "chief marketing officer"),
        ("Acme appoints Sam Lee as new chief executive officer.", "Sam Lee", "chief executive officer"),
        ("Pat Kim has joined as head of brand.", "Pat Kim", "head of brand"),
        ("Chief Marketing Officer Ana Cruz will present on Monday.", "Ana Cruz", "Chief Marketing Officer"),
    ]:
        c = contacts.find_candidates(_opp(), {"u": txt})
        assert c and c[0].name == name and c[0].role.lower() == role.lower(), txt


def test_contact_rejects_non_people():
    assert contacts.find_candidates(_opp(), {"u": "Wall Street, chief executive officer sentiment fell. New York, president of nothing."}) == []


def test_email_only_if_printed_next_to_name():
    c = contacts.find_candidates(_opp(), {"u": "Jane Roe, chief marketing officer, can be reached at jane.roe@acme.example."})
    assert c[0].email == "jane.roe@acme.example"
    c = contacts.find_candidates(_opp(), {"u": "Jane Roe, chief marketing officer of Acme, said hello."})
    assert c[0].email == ""   # never guessed from a name pattern


def test_ceo_ranks_below_marketing_for_launch():
    c = contacts.find_candidates(_opp(), {"u": "Sam Lee, chief financial officer, spoke. Jane Roe, chief marketing officer, agreed."})
    assert c[0].name == "Jane Roe"


def test_examples_similarity_rules():
    ex = Examples(EXAMPLES)
    assert ex.loaded and len(ex.rows) == 90
    assert ex.match("merger_acquisition", "automobile")["fit"] == "moderate"   # merger may borrow from another field
    assert ex.match("new_product_launch", "automobile")["name"] == "Escalade"
    assert ex.match("forced_rename", "medical") == {}                            # nothing similar: do not force one
    assert ex.match("drug_approval", "automobile") == {}
    for m in ("merger_acquisition", "drug_approval", "new_product_launch", "market_entry", "rebrand"):
        for d in ("pharma", "tech", "phones", "automobile", "medical"):
            r = ex.match(m, d)
            assert not r or r["level"] in ("A", "B")                              # level C never used


def test_examples_missing_file_is_safe():
    assert Examples("/nonexistent.xlsx").match("merger_acquisition", "tech") == {}


def test_llm_guard():
    orig = "Hello Dana,\n\nBrand Acumen created Acelity for KCI in 2014.\n\nBest regards,\nShubham"
    assert llm.guard(orig, orig.replace("created", "named"))
    assert not llm.guard(orig, orig.replace("Acelity", "something"))        # a fact was dropped
    assert not llm.guard(orig, orig + " This is a game-changing, unique opportunity.")
    assert llm.polish(orig, ask=lambda p: None) == orig                     # provider down -> plain template
    assert llm.polish(orig, ask=lambda p: (_ for _ in ()).throw(RuntimeError("x"))) == orig


def test_llm_off_by_default(monkeypatch):
    for k in ("OLLAMA_MODEL", "GEMINI_API_KEY", "APOLLO_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    from naming_radar import apollo
    assert not llm.enabled() and not apollo.enabled() and apollo.find_contacts("x", ["CMO"]) == []
