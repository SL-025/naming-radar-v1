from datetime import date, datetime, timedelta

from naming_radar import config, score as sc, verify as vf
from naming_radar.model import Contact, Opportunity
from naming_radar.signals import Signal

TODAY = date(2026, 11, 30)


def sig(moment="merger_acquisition", kind="announcement", quote="Acme will acquire Beta Corp.", days_ago=10,
        flags=(), url="https://x.test/1", publisher="P1", tier="news", level="full"):
    return Signal(moment=moment, kind=kind, quote=quote, url=url, publisher=publisher, tier=tier,
                  published=datetime.combine(TODAY - timedelta(days=days_ago), datetime.min.time()), text_level=level,
                  company="Acme", company_conf="high", flags=set(flags))


def opp(*sigs, company="Acme"):
    o = Opportunity(key="acme", company=company, company_conf="high", domain="pharma")
    o.signals = list(sigs)
    return o


def run(o, hay=None, conflicts=frozenset(), loaded=True):
    hay = hay if hay is not None else {s.url: s.quote for s in o.signals}
    vf.verify(o, hay, TODAY, set(conflicts), loaded)
    o.primary_moment = sc.primary_moment(o)
    o.contact = Contact(name="Jo Doe", role="Chief Marketing Officer", kind="named_in_source")
    o.example = {"fit": "strong", "name": "X", "client": "Y"}
    o.scale_text = "$2 billion"
    sc.score(o, TODAY, conflicts_loaded=loaded)
    sc.decide(o, TODAY)
    return o


def test_two_signals_rule():
    one = run(opp(sig()))
    assert one.checks["Two signals (Playbook)"][0] == "fail" and one.call == "Research only"
    same_kind_twice = run(opp(sig(), sig(url="https://x.test/2", publisher="P2")))
    assert same_kind_twice.call == "Research only"  # two outlets repeating one announcement = one signal
    two = run(opp(sig(), sig(kind="naming_cue", moment="merger_acquisition", url="https://x.test/2", publisher="P2",
                             quote="The combined company will operate under a new name.")))
    assert two.checks["Two signals (Playbook)"][0] == "pass" and two.call.startswith("Pursue")


def test_thresholds_20_and_25():
    o = run(opp(sig(), sig(kind="naming_cue", url="https://x.test/2", quote="It will take a new name.")))
    o.total = 25; sc.decide(o, TODAY); assert o.call == "Pursue + flag to leadership"
    o.total = 24; sc.decide(o, TODAY); assert o.call == "Pursue"
    o.total = 20; sc.decide(o, TODAY); assert o.call == "Pursue"
    o.total = 19; sc.decide(o, TODAY); assert o.call == "Hold: below 20"


def test_new_leader_wait_4_to_6_weeks():
    lead = sig(moment="rebrand", kind="leadership", flags=("new_leader",), days_ago=10, quote="Acme appoints Jo Doe as new CMO.")
    cue = sig(moment="rebrand", kind="naming_cue", url="https://x.test/2", quote="Acme will refresh its brand identity.")
    o = run(opp(lead, cue))
    assert o.call == "Hold: wait" and o.earliest_outreach == TODAY - timedelta(days=10) + timedelta(weeks=4)
    lead2 = sig(moment="rebrand", kind="leadership", flags=("new_leader",), days_ago=30, quote="Acme appoints Jo Doe as new CMO.")
    o2 = run(opp(lead2, cue))
    assert o2.checks["New-leader wait"][0] == "pass" and o2.call.startswith("Pursue")


def test_dispute_never_auto_pursues():
    o = run(opp(sig(moment="forced_rename", kind="legal", flags=("dispute",), quote="Acme faces a trademark lawsuit."),
                sig(moment="new_product_launch", kind="announcement", url="https://x.test/2", quote="Acme will launch Zed in 2027.")))
    assert o.call == "Hold: ask Kim first" and "dispute" in o.flags


def test_conflict_list_blocks():
    o = run(opp(sig(), sig(kind="naming_cue", url="https://x.test/2", quote="It will take a new name.")), conflicts={"acme"})
    assert o.call == "Hold: conflict" and o.scores["Conflict-free"][0] == 1


def test_no_conflict_file_means_pending_not_pass():
    o = run(opp(sig(), sig(kind="naming_cue", url="https://x.test/2", quote="It will take a new name.")), loaded=False)
    assert o.checks["Conflict check"][0] == "check" and o.scores["Conflict-free"][0] == 3


def test_quote_must_be_in_source_text():
    o = run(opp(sig(), sig(kind="naming_cue", url="https://x.test/2", quote="It will take a new name.")),
            hay={"https://x.test/1": "Totally different text.", "https://x.test/2": "It will take a new name."})
    assert o.checks["Quote found verbatim in source"][0] == "fail" and o.call == "Research only"


def test_stale_signals_do_not_pursue():
    o = run(opp(sig(days_ago=400), sig(kind="naming_cue", url="https://x.test/2", days_ago=400, quote="It will take a new name.")))
    assert o.checks["Freshness"][0] == "fail" and o.call == "Research only"


def test_no_named_person_means_find_contact():
    o = opp(sig(), sig(kind="naming_cue", url="https://x.test/2", quote="It will take a new name."))
    hay = {s.url: s.quote for s in o.signals}
    vf.verify(o, hay, TODAY, set(), True)
    o.primary_moment = sc.primary_moment(o)
    o.contact = Contact(kind="none", role="CMO")
    o.example = {}
    o.scale_text = "$2 billion"
    sc.score(o, TODAY, conflicts_loaded=True)
    o.total = 26
    sc.decide(o, TODAY)
    assert o.call == "Find contact first" and o.scores["Decision-maker"][0] == 1 and o.scores["Credential fit"][0] == 2


def test_scores_are_1_to_5():
    o = run(opp(sig(), sig(kind="naming_cue", url="https://x.test/2", quote="It will take a new name.")))
    assert all(1 <= v[0] <= 5 for v in o.scores.values()) and 6 <= o.total <= 30
