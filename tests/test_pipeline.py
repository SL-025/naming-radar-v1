EXPECTED = {
    "Norlen Pharma + Cadmere Biosciences": "Pursue + flag to leadership",
    "Veltrax Therapeutics": "Pursue + flag to leadership",
    "Pelagic Therapeutics": "Find contact first",
    "Zephyr Biologics + Corvane Therapeutics": "Find contact first",
    "Quillon Bio": "Hold: ask Kim first",
    "Brindle Pharmacy Group": "Hold: wait",
    "Marrow Systems + Tidewater Pharma": "Hold: conflict",
    "Halcyon Medical": "Research only",
}


def test_expected_calls(by_company):
    got = {k: v.call for k, v in by_company.items()}
    assert got == EXPECTED


def test_stale_and_off_domain_dropped(by_company):
    assert not any("Oldwick" in k or "Riverton" in k for k in by_company)


def test_syndicated_copy_merged_into_one_opportunity(by_company):
    o = by_company["Norlen Pharma + Cadmere Biosciences"]
    assert len({s.url for s in o.signals}) == 2 and o.checks["Independent sources"][0] == "pass"


def test_headline_only_aggregator_is_flagged(by_company):
    o = by_company["Zephyr Biologics + Corvane Therapeutics"]
    assert o.checks["Evidence depth"][0] == "check" and o.checks["Best source"][0] == "check"


def test_contacts_come_only_from_sources(by_company):
    assert by_company["Veltrax Therapeutics"].contact.name == "Dana Whitfield"
    assert by_company["Brindle Pharmacy Group"].contact.name == "Marcus Lee"
    assert by_company["Norlen Pharma + Cadmere Biosciences"].contact.name == "Priya Anand"
    for n in ("Pelagic Therapeutics", "Quillon Bio", "Halcyon Medical"):
        assert by_company[n].contact.kind == "none" and not by_company[n].contact.name
        assert "Look for" in by_company[n].contact.note


def test_no_email_is_ever_invented(run_pharma):
    for o in run_pharma[0]:
        assert o.contact.email == ""


def test_every_row_is_marked_synthetic(run_pharma):
    assert all(o.synthetic and o.checks["Data origin"][0] == "fail" for o in run_pharma[0])


def test_past_examples_only_when_similar(by_company):
    assert by_company["Veltrax Therapeutics"].example["name"] == "EXONDYS 51"      # pharma launch -> pharma example
    assert by_company["Norlen Pharma + Cadmere Biosciences"].example["name"] == "Acelity"  # merger -> merger example
    for o in by_company.values():
        if o.example:
            assert o.example["level"] in ("A", "B")


def test_sorted_with_actionable_first(run_pharma):
    calls = [o.call for o in run_pharma[0]]
    assert calls[0].startswith("Pursue") and calls[-1] == "Research only"
