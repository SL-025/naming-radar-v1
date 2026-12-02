from naming_radar import config


def test_playbook_constants():
    assert config.PURSUE_AT == 20 and config.FLAG_LEADERSHIP_AT == 25
    assert config.NEW_LEADER_WAIT_WEEKS == (4, 6)
    assert config.MIN_SIGNAL_KINDS == 2
    assert config.CADENCE_DAYS == (0, 5, 12)
    assert len(config.CRITERIA) == 6


def test_ten_playbook_moments_present():
    for k in ["new_product_launch", "drug_approval", "line_extension", "spin_off", "merger_acquisition",
              "new_company", "forced_rename", "rebrand", "market_entry", "portfolio_cleanup"]:
        assert k in config.MOMENTS


def test_domain_aliases():
    assert config.resolve_domain("pharmacy")[0] == "pharma"
    assert config.resolve_domain("medical")[0] == "medical"
    assert config.resolve_domain("new phones")[0] == "phones"
    assert config.resolve_domain("Tech")[0] == "tech"
    key, prof = config.resolve_domain("space tourism")
    assert key == "custom" and prof["queries"] and "space tourism" in prof["queries"][0]


def test_every_moment_has_offer_and_cta():
    for k, m in config.MOMENTS.items():
        assert m["offer"] in config.ENTRY_OFFERS, k
        assert k in config.FIRST_CTA, k
