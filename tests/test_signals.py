from datetime import datetime

from naming_radar.entities import company_key, guess_company
from naming_radar.signals import detect
from naming_radar.sources import Article


def art(title, text="", summary="", **kw):
    return Article(title=title, url="https://x.test/a", published=datetime(2026, 11, 20), publisher="P", summary=summary,
                   text=text, text_level="full" if text else "none", tier="news", **kw)


def moments(a):
    return {(s.moment, s.kind) for s in detect(a)}


def test_each_moment_detected():
    assert ("merger_acquisition", "announcement") in moments(art("Acme to acquire Beta Corp"))
    assert ("spin_off", "announcement") in moments(art("Acme plans spin-off of its unit"))
    assert ("drug_approval", "regulatory") in moments(art("Acme starts Phase 3 trial of AB-123"))
    assert ("forced_rename", "legal") in moments(art("Acme hit with trademark lawsuit over product name"))
    assert ("new_product_launch", "announcement") in moments(art("Acme will launch a new phone in 2027"))
    assert ("rebrand", "naming_cue") in moments(art("Acme to rebrand as Acme Health"))
    assert ("market_entry", "expansion") in moments(art("Acme enters the U.S. market with new line"))
    assert ("portfolio_cleanup", "announcement") in moments(art("Acme announces brand rationalization"))
    assert ("new_company", "announcement") in moments(art("Acme launches new company with Beta"))


def test_new_leader_flag_and_kind():
    sigs = detect(art("Acme appoints Jane Roe as new chief marketing officer"))
    lead = [s for s in sigs if s.kind == "leadership"]
    assert lead and "new_leader" in lead[0].flags


def test_dispute_flag():
    sigs = detect(art("Acme sued over trademark for its product name"))
    assert any("dispute" in s.flags for s in sigs)


def test_irrelevant_article_gives_nothing():
    assert detect(art("Local team wins the cup", text="A late goal decided the final.")) == []


def test_quote_is_verbatim_from_article():
    text = "Acme said it will acquire Beta Corp. The combined company will operate under a new name to be announced."
    for s in detect(art("Acme to acquire Beta Corp", text=text)):
        assert s.quote.rstrip("…") in (text + " Acme to acquire Beta Corp")


def test_company_guessing():
    assert guess_company("Norlen Pharma to acquire Cadmere Biosciences in $4.2 billion deal")[0] == "Norlen Pharma + Cadmere Biosciences"
    assert guess_company("Veltrax Therapeutics begins Phase 3 trial")[0] == "Veltrax Therapeutics"
    assert guess_company("FDA accepts application")[0] == ""  # a regulator is not the company
    assert company_key("Acme Corp.") == company_key("ACME")


# ---- regression tests from the medical-devices run (2 Dec 2026)
def test_voluntary_rename_is_not_a_naming_dispute():
    sigs = detect(art("Acme Health to change its name", text="Acme Health will change its name to Healthineers. The move is the next step."))
    assert not any("dispute" in s.flags for s in sigs)
    assert not any(s.moment == "forced_rename" for s in sigs)
    assert any("name_decided" in s.flags for s in sigs)


def test_forced_rename_still_detected_when_ordered():
    assert ("forced_rename", "legal") in moments(art("Beta ordered to change its name by court"))
    assert ("forced_rename", "legal") in moments(art("Beta must change its name after the ruling"))


def test_device_clearance_counts_as_approval_signal():
    assert ("drug_approval", "regulatory") in moments(art("Acme has secured FDA clearance for Acme Fit pump"))
    assert ("drug_approval", "regulatory") in moments(art("Acme wins FDA clearance for new stent"))
    assert ("drug_approval", "regulatory") in moments(art("The device was recently approved by the FDA", text="The device was recently approved by the FDA."))


def test_spin_out_and_separation_wording():
    assert ("spin_off", "announcement") in moments(art("Abbott to spin out nutrition business"))
    t = art("Solventum update", text="On August 5, 2026, the Company announced its intention to pursue a separation of its Health Information Systems business as part of its strategy.")
    assert ("spin_off", "announcement") in moments(t)


def test_expansion_beyond_and_rollout():
    t = art("Acme rebrands", text="The rebrand reflects the company’s expansion beyond aortic repair into percutaneous bypass.")
    assert ("line_extension", "expansion") in moments(t)
    t2 = art("Acme device cleared", text="Acme expects to begin a phased U.S. rollout of Fit in spring 2027.")
    assert ("new_product_launch", "announcement") in moments(t2)


def test_name_decided_caps_naming_need():
    from datetime import date
    from naming_radar import score as sc
    from naming_radar.model import Opportunity
    sigs = detect(art("Acme to rebrand as Beta", text="Acme will change its name to Beta. Acme will spin off its unit."))
    o = Opportunity(key="acme", company="Acme", company_conf="high", domain="medical", signals=sigs)
    o.flags.add("name_decided")
    sc.score(o, date(2026, 12, 2), conflicts_loaded=False)
    assert o.scores["Naming need"][0] <= 3


def test_comment_only_conflicts_file_counts_as_not_loaded(tmp_path):
    from naming_radar.verify import load_conflicts
    f = tmp_path / "c.txt"
    f.write_text("# template only\n# no names\n", encoding="utf-8")
    assert load_conflicts(f) == (set(), False)
    f.write_text("# x\nAcme Corp\n", encoding="utf-8")
    names, loaded = load_conflicts(f)
    assert loaded and len(names) == 1
