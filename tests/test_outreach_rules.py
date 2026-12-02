"""Rules from the two intern decks (2 Dec 2026): Bill's naming stories, and using case studies in emails."""
from datetime import date

import pytest

from naming_radar import config, emails, lint, stories
from naming_radar.model import Opportunity
from naming_radar.signals import Signal

TODAY = date(2026, 12, 3)


def sig(quote, moment="drug_approval", kind="regulatory"):
    return Signal(moment=moment, kind=kind, quote=quote, url="https://x.test/a", publisher="P", tier="news", published=None,
                  text_level="excerpt", company="Acme Bio", company_conf="high")


def opp(domain="pharma", moment="drug_approval", company="Acme Bio", product="AB-123", quote="Acme starts Phase 3 trial of AB-123", example=None, flags=()):
    o = Opportunity(key=company.lower(), company=company, company_conf="high", domain=domain, product=product)
    o.primary_moment = moment
    o.example = example or {}
    o.entry_offer = "rapid naming sprint"
    o.flags = set(flags)
    o.signals = [sig(quote, moment)]
    o.contact.name = "Dana Roe"
    return o


# ---------------------------------------------------------------- library
def test_library_has_all_nineteen_stories_and_valeant_is_blocked():
    assert len(stories.STORIES) == 19
    assert stories.STORIES["valeant"].intro_ok is False and stories.STORIES["valeant"].sentence == ""
    for k in ("humira", "symbravo", "librela", "versity", "igenity", "escalade", "venus", "baja_blast", "replexium", "remicade",
              "galaxy", "sapphire", "activia", "searam", "flipz", "celestiq", "blizzard_beach", "equate_kobalt"):
        assert stories.STORIES[k].sentence.startswith("Our team ")


def test_no_story_uses_first_person_or_a_known_wrong_fact():
    for st in stories.STORIES.values():
        text = st.sentence + " " + st.proof
        assert not lint.FIRST_PERSON_BILL.search(text), st.key
        assert not [m for lv, m in lint.lint(text) if lv == "fix"], (st.key, lint.lint(text))


def test_exact_figures():
    assert "91% of the time (EMA 89%)" in stories.STORIES["symbravo"].proof
    assert "2004" in stories.STORIES["baja_blast"].proof and "turns 20" not in stories.STORIES["baja_blast"].proof
    assert "1995" in stories.STORIES["blizzard_beach"].proof
    assert "Kobalt" in stories.STORIES["equate_kobalt"].sentence and "Cobalt" not in stories.STORIES["equate_kobalt"].sentence
    assert "2009" not in stories.STORIES["galaxy"].sentence                 # Galaxy: quote no year
    assert "11%" not in stories.STORIES["replexium"].sentence               # BASF's results stay out


# ---------------------------------------------------------------- choosing
def test_deck_tables_pick_the_right_story():
    assert stories.pick("pharma", "drug_approval", "fda").lead.key == "symbravo"
    assert stories.pick("pharma", "drug_approval", "fda").backup.key == "humira"       # Humira held back for the follow-up
    assert stories.pick("tech", "new_product_launch", "").lead.key == "galaxy"
    assert stories.pick("automobile", "new_product_launch", "").lead.key == "escalade"
    assert stories.pick("pharma", "spin_off", "").lead.key == "igenity"                # corporate rename or spin-out
    assert stories.pick("pharma", "spin_off", "").backup.key == "escalade"


def test_medical_devices_is_a_gap_and_never_gets_symbravo_rates():
    p = stories.pick("medical", "drug_approval", "tubeless pump")
    assert p.direct is False and p.lead.key != "symbravo"


def test_searam_only_for_defense():
    assert stories.pick("custom", "new_product_launch", "naval missile defense system").lead.key == "searam"
    p = stories.pick("custom", "new_product_launch", "hospital software")
    assert not p.lead or p.lead.key != "searam"


def test_keyword_rows_for_typed_domains():
    assert stories.pick("generic", "new_product_launch", "regional bank launches premium credit card").lead.key == "sapphire"
    assert stories.pick("generic", "new_product_launch", "restaurant chain exclusive beverage").lead.key == "baja_blast"
    assert stories.pick("generic", "new_product_launch", "retail private label").lead.key == "equate_kobalt"


def test_no_story_when_nothing_fits():
    assert stories.pick("generic", "line_extension", "industrial pumps").lead is None


def test_valeant_is_never_picked_and_remicade_not_paired_with_humira():
    for dom in ("pharma", "medical", "tech", "generic", "automobile"):
        for m in config.MOMENTS:
            p = stories.pick(dom, m, "pharma biologic")
            assert not p.lead or p.lead.key != "valeant"
            assert not p.backup or p.backup.key != "valeant"
    p = stories.pick("generic", "new_product_launch", "biologic autoimmune")
    assert not (p.lead and p.backup and {p.lead.key, p.backup.key} == {"humira", "remicade"})


def test_strong_same_field_workbook_example_beats_a_cross_field_deck_story():
    ex = {"name": "Acelity", "client": "KCI (after acquiring LifeCell and Systagenix)", "what": "New global corporate name", "fit": "strong", "level": "A"}
    sel = emails.choose(opp(domain="medical", moment="merger_acquisition", example=ex))
    assert sel["mode"] == "example" and sel["backup"].key == "igenity"                 # Day 5 uses the deck's corporate story


def test_direct_deck_story_beats_the_workbook():
    ex = {"name": "EXONDYS 51", "client": "Sarepta", "what": "Name", "fit": "strong", "level": "A"}
    sel = emails.choose(opp(domain="pharma", moment="drug_approval", example=ex))
    assert sel["mode"] == "story" and sel["lead"].key == "symbravo"


# ---------------------------------------------------------------- the emails
def test_email_one_follows_the_four_moves_and_the_rules():
    o = opp()
    d0, d5, d12 = emails.build(o, "Test Sender", TODAY)
    assert d0["subject"] == "How we named SYMBRAVO for Axsome"                          # subject names the client brand
    b = d0["body"]
    assert b.startswith("Hi Dana,")
    assert "Our team created SYMBRAVO" in b and "91% of the time (EMA 89%)" in b          # bridge + exact proof
    assert "I can send the full case study first" in b and "?" in b
    assert lint.words(b) <= 120
    assert not [m for lv, m in d0["lint"] if lv == "fix"]
    assert d5["subject"].startswith("Re: ") and "Humira" in d5["body"] and "Hum-" in d5["body"]   # a different story on Day 5
    assert "SYMBRAVO" not in d5["body"]
    assert "reply “no”" in d12["body"] and "not follow up again" in d12["body"]
    assert "?" not in d12["body"].split("[ADD")[0]                                      # Day 12: no ask
    assert (d5["when"] - d0["when"]).days == 5 and (d12["when"] - d0["when"]).days == 12


def test_every_moment_and_domain_stays_under_120_words_and_has_no_hard_fixes():
    for dom in ("pharma", "medical", "tech", "phones", "automobile", "generic"):
        for m in config.MOMENTS:
            o = opp(domain=dom, moment=m, quote="Acme announces plan")
            d0 = emails.build(o, "Test Sender", TODAY)[0]
            assert lint.words(d0["body"]) <= 120, (dom, m, lint.words(d0["body"]))
            bad = [x for x in d0["lint"] if x[0] == "fix"]
            assert not bad, (dom, m, bad)


def test_no_story_means_no_credential_and_a_plain_subject():
    o = opp(domain="generic", moment="line_extension", company="Pump Co", product="X1", quote="Pump Co adds a new line")
    d0 = emails.build(o, "T", TODAY)[0]
    assert "Our team" not in d0["body"] and d0["subject"] == "Pump Co: a note on naming"


def test_cleared_device_opener_does_not_say_pivotal_trials():
    o = opp(domain="medical", moment="drug_approval", company="MiniMed", product="Fit tubeless pump",
            quote="MiniMed Wins FDA Clearance for Fit, Its First Tubeless Insulin Pump")
    d0 = emails.build(o, "T", TODAY)[0]
    assert "pivotal trials" not in d0["body"] and "Congratulations on the clearance" in d0["body"]


def test_name_decided_opener_is_about_the_names_beneath():
    o = opp(domain="medical", moment="spin_off", company="Siemens Healthineers (new name chosen)", flags=("name_decided",))
    b = emails.build(o, "T", TODAY)[0]["body"]
    assert "Congratulations on the new name" in b and "(new name chosen)" not in b
    assert "will be the first thing" not in b


def test_company_parenthetical_is_dropped_inside_emails():
    o = opp(company="Rhevera Medical (formerly Endologix)", moment="line_extension")
    assert "formerly" not in emails.build(o, "T", TODAY)[0]["body"]


def test_retail_gets_the_whitepaper_offer():
    o = opp(domain="generic", moment="new_product_launch", company="Shopmart", product="its store brand", quote="Shopmart retail private label launch")
    d0, d5, d12 = emails.build(o, "T", TODAY)
    assert "May I send you the whitepaper?" in d0["body"] and "Branding the Unbranded" in d12["body"]


# ---------------------------------------------------------------- lint
@pytest.mark.parametrize("text,needle", [
    ("I named Galaxy for Samsung.", "never 'I named'"),
    ("Hope this finds you well. We love your innovative journey.", "Cut"),
    ("Escalade, a four syllable name.", "three syllables"),
    ("Lowe's Cobalt line.", "Kobalt"),
    ("Baja Blast turns 20 this year.", "launched in 2004"),
    ("Galaxy launched in the early 2000s.", "2009"),
    ("We named Valeant.", "Valeant"),
    ("Replexium cut wrinkles by 23%.", "BASF"),
    ("Our names clear 95% of the time.", "not a Brand Acumen figure"),
    ("Humira pricing is in the news.", "pricing"),
])
def test_lint_catches_each_known_trap(text, needle):
    probs = lint.lint(text, day=5)
    assert any(needle in m for _, m in probs), probs


def test_lint_flags_long_first_email_and_leaves_clean_text_alone():
    assert any("under 120" in m for _, m in lint.lint("word " * 130, day=0))
    assert lint.lint("Hi Dana,\n\nOur team named Humira for Abbott.\n\nWould 15 minutes be useful?", day=0) == []


def test_firm_facts_are_exact():
    assert "91% (FDA) and 89% (EMA)" in stories.FIRM_FACTS["acceptance"]
    assert stories.FIRST_SENDS_NEED_APPROVAL == 5 and stories.MAX_WORDS == 120
