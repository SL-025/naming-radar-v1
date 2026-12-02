"""Brand Acumen story library, taken ONLY from the two intern decks (2 Dec 2026):
  - "Brand Acumen. Using Case Studies to Gain Traction in our Emails" (8 case studies)
  - "AI Outreach Guide: Bill's Brand Acumen Naming Stories", volume 2 (11 stories)

Nothing here is added from outside the decks. Every sentence is third person ("Our team named ...").
Never "I named". Facts are copied as the decks give them. Items the decks say to confirm with Bill are
listed in `watch` and are shown to the reviewer; they are not put in an email.

A story can be used in an introduction email only if `intro_ok` is True (Valeant is not).
`sector_only` restricts a story to prospects whose text contains one of those words (SeaRAM: defense).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Numbers the decks say to quote exactly as written (never round, combine or add figures).
FIRM_FACTS = {
    "identities": "400+ pharmaceutical and corporate identities created",
    "years": "30+ years naming from our New York headquarters",
    "acceptance": "first-submission name acceptance of 91% (FDA) and 89% (EMA) over the last five years",
}
ALLOWED_PERCENTS = {"91%", "89%"}          # 11% / 23% (Replexium) are BASF's and must be attributed to BASF

MAX_WORDS = 120                           # decks: every email under 120 words
FIRST_SENDS_NEED_APPROVAL = 5             # decks: first five sends go to Bill or Kim, then anything with a new claim
APPROVERS = "William Smith (Bill) or Kim Miller"


@dataclass(frozen=True)
class Story:
    key: str
    display: str                  # name as written in a subject line, e.g. "Humira"
    client: str                   # client label for the log and subject, as the decks give it
    category: str
    sentence: str                 # the bridge: client, then how the name works, in one sentence
    proof: str = ""               # optional second sentence: one fact copied from the deck
    subject: str = ""             # custom subject; default is "How we named <display> for <client>"
    keywords: tuple = ()          # words in the prospect's text that make this story a direct match
    intro_ok: bool = True
    sector_only: tuple = ()
    watch: tuple = ()             # things the sender must check (shown in the Word file, not in the email)
    volume: int = 1


STORIES: dict[str, Story] = {s.key: s for s in [
    # ----------------------------------------------------------------- volume 1: case studies deck
    Story("humira", "Humira", "Abbott (now AbbVie)", "Human pharma, biologic",
          "Our team named Humira for Abbott (now AbbVie), where “Hum-” told prescribers it was a fully human antibody before they read the label.",
          "It was FDA approved on Dec 31, 2002.",
          keywords=("biologic", "antibody", "big pharma", "pharma"),
          watch=("Talk about the name, not sales or drug pricing. Stay off pricing and biosimilar competition.",
                 "Use one name per email. The case study also lists Keytruda, Synribo and Zynlonta; do not stack them.")),
    Story("symbravo", "SYMBRAVO", "Axsome", "Human pharma, combination",
          "Our team created SYMBRAVO for Axsome's migraine combination: “Sym-” for two drugs working together, “Bravo” for getting the day back.",
          "Over the last five years our names have cleared FDA on first submission 91% of the time (EMA 89%).",
          keywords=("fda", "nda", "phase 3", "combination", "biotech"),
          watch=("Quote 91% FDA and 89% EMA exactly as written, over the last five years. Do not round, combine or add figures.",
                 "These rates come from drug-name submissions. Do not use them in a medical-device email unless Bill confirms they cover devices.")),
    Story("librela", "Librela", "Zoetis", "Animal health, biologic",
          "Our team named Librela for Zoetis. “Lib-” comes from the Latin liber, free, which is exactly what an arthritic dog gets back, and the name works across Zoetis' international markets.",
          keywords=("animal", "veterinary", "vet ", "pet ", "dog", "cat "),
          watch=("Search recent news on Librela before sending. Post-launch safety reports have had press coverage.",
                 "If there is fresh negative coverage, use Versity instead or ask William first. Never comment on safety, pricing or lawsuits.")),
    Story("versity", "Versity", "ADM Animal Nutrition", "Pet nutrition, B2B ingredient",
          "Our team created Versity for ADM's alternative pet protein, a name that tells formulators it works across recipes.",
          keywords=("ingredient", "feed", "food", "protein", "nutrition", "formulat"),
          watch=("It is an ingredient brand: pitch it as B2B, not consumer.",)),
    Story("igenity", "Igenity", "", "Ag genomics, platform",
          "Our team named Igenity, a DNA-testing platform that had to make sense to scientists and cattle ranchers at the same time.",
          keywords=("genom", "agtech", "diagnostic", "data platform", "platform"),
          watch=("The case study does not name the client. Do not add one.",)),
    Story("valeant", "Valeant", "", "Corporate name",
          "", intro_ok=False,
          watch=("NEVER use Valeant in an introduction email or lead with it. Use it only if William or Kim asks, and only as a linguistics example.",)),
    Story("escalade", "Escalade", "Cadillac", "Automotive, luxury",
          "Our team named Escalade for Cadillac, from the French escalader, to climb or scale a wall, and in 2023 came back to name Escalade IQ for the electric era.",
          keywords=("auto", "luxury", "ev ", "electric", "suv", "vehicle", "brand family"),
          watch=("Escalade is three syllables (Es-ca-lade). The case study says four; do not repeat it.",
                 "'500+ songs' is Brand Acumen's own figure; quote it only as 'more than 500 songs'.")),
    Story("venus", "Gillette Venus", "Gillette", "Consumer, personal care",
          "Our team named Gillette Venus, which our ad calls the first razor created just for women: one word, two syllables, and strong enough to carry a whole family of products.",
          keywords=("personal care", "beauty", "women", "consumer", "razor", "cpg"),
          watch=("Quote the 'first' claim as the ad words it. Copy Kim Miller (kim.miller@brandacumenstudios.com) on Venus follow-ups.",)),
    # ----------------------------------------------------------------- volume 2: Bill's stories deck
    Story("baja_blast", "Baja Blast", "Mountain Dew, for Taco Bell", "Beverage, sub-brand",
          "Our team named Baja Blast, the Mountain Dew flavor made for Taco Bell: “Baja” brings coastline, “Blast” brings speed, and two B's make it easy to order out loud.",
          "It launched in 2004 as a Taco Bell exclusive.",
          keywords=("restaurant", "beverage", "drink", "soda", "exclusive", "co-brand", "sub-brand", "fast food", "qsr"),
          volume=2, watch=("Say 'launched in 2004'. The post says 'turns 20 this year', which was true in 2024 only.",)),
    Story("replexium", "Replexium", "BASF", "Beauty, B2B ingredient",
          "Our team named Replexium for BASF: “Re-” for replenish, “-plex-” for the peptide complex, “-ium” so it reads like the real compound it is.",
          "It launched at NYSCC Suppliers' Day in 2018.",
          keywords=("skincare", "cosmetic", "personal care", "ingredient", "chemical", "peptide"),
          volume=2, watch=("The 11% and 23% results are BASF's. Leave them out of emails, or write 'BASF reported'.",
                           "Say 'appearance of fine lines and wrinkles'. Do not describe it as a drug.")),
    Story("remicade", "Remicade", "Centocor", "Pharma, biologic",
          "Our team named Remicade for Centocor from three words hidden inside one name: remedy, blockade and aid.",
          keywords=("biologic", "autoimmune", "tnf", "mechanism"),
          volume=2, watch=("Confirm the '$100 billion' sales figure with Bill before quoting it. It is not used in the email.",
                           "Ask Bill before using Remicade and Humira in one email to a company that competes with either brand.")),
    Story("galaxy", "Galaxy", "Samsung", "Consumer tech",
          "Our team named Galaxy for Samsung: the biggest word in everyday language, with no ceiling and no border, built to carry a whole family of devices.",
          keywords=("smartphone", "phone", "consumer electronics", "platform", "device family", "global launch"),
          volume=2, watch=("Quote no year. The post says 'early 2000s' but Galaxy phones launched in 2009.",
                           "Use sparingly: it can sound like name-dropping. Best when the prospect is tempted by model numbers.")),
    Story("sapphire", "Chase Sapphire", "JPMorgan Chase", "Financial services, credit card",
          "Our team named Chase Sapphire for JPMorgan Chase: a stone, not a metal, so it sits outside the tier system that gold and platinum cards share.",
          "It now spans Sapphire Preferred and Sapphire Reserve.",
          keywords=("bank", "fintech", "insurance", "credit card", "financial"),
          volume=2, watch=("The post gives no launch year. Do not add one.",
                           "Bill's kicker ('still standing in the hallway holding their metals') only for an informal prospect.")),
    Story("activia", "Activia", "Danone", "Food, functional CPG",
          "Our team named Activia for Danone: “active” carries the benefit, and “-ia” makes it warm and personal.",
          "It is sold in more than 70 countries.",
          keywords=("food", "yogurt", "functional", "wellness", "supplement", "otc", "consumer health", "packaged"),
          volume=2, watch=("The post says 'mid-1990s'. Confirm the year with Bill before quoting one.",)),
    Story("searam", "SeaRAM", "Raytheon (now RTX)", "Defense, naval systems",
          "Our team named SeaRAM for Raytheon: “Sea” needs no explanation, and RAM is the Rolling Airframe Missile, a word that means what it does.",
          "It is in service with the U.S. Navy.",
          keywords=("defense", "defence", "aerospace", "navy", "naval", "missile", "government contractor", "security technology"),
          sector_only=("defense", "defence", "aerospace", "navy", "naval", "missile", "contractor", "security technology"),
          volume=2, watch=("Defense prospects only; keep the tone sober. Never use with consumer or healthcare prospects.",)),
    Story("flipz", "Flipz", "Nestlé", "Snacks, confectionery",
          "Our team named Flipz for Nestlé: “Flip” for the salty-sweet reversal, and a z that adds attitude and makes the name ownable and registrable.",
          keywords=("snack", "confection", "playful", "trademark", "spelling"),
          volume=2, watch=("Say 'named for Nestlé'. Ownership has changed, so check before naming a current owner.",)),
    Story("celestiq", "Celestiq", "Cadillac", "Automotive, ultra-luxury EV",
          "Our team named Celestiq for Cadillac: “celestial” for elevation without arrogance, and “-iq” to tie it to Lyriq, Optiq, Vistiq and Escalade IQ.",
          "It is Cadillac's hand-built electric flagship.",
          keywords=("luxury", "ultra-premium", "ev ", "electric", "premium hospitality"),
          volume=2, watch=("Celestiq is three syllables (Ce-les-tiq). The post says four; do not repeat it.",)),
    Story("blizzard_beach", "Blizzard Beach", "Disney", "Entertainment, theme park",
          "Our team named Blizzard Beach for Disney's water park: “Blizzard” is completely wrong for Florida, “Beach” tells you where you will end up, and the wrongness is the invitation.",
          "It opened in 1995 and has never been renamed.",
          keywords=("entertainment", "hospitality", "travel", "theme park", "retail concept", "resort"),
          volume=2, watch=("Say 'opened in 1995', not 'thirty years ago'.",)),
    Story("equate_kobalt", "Equate and Kobalt", "Walmart and Lowe's", "Retail, private label",
          "Our team named the store brands Equate for Walmart and Kobalt for Lowe's.",
          "Bill Smith's whitepaper, Branding the Unbranded, covers why store brand names are now a battleground for trust.",
          subject="How we named Equate and Kobalt",
          keywords=("retail", "private label", "store brand", "distributor"),
          volume=2, watch=("Lowe's spells it Kobalt, with a K (the post says Cobalt).",
                           "Offer the whitepaper instead of asking for a call. Link the full Substack article, not the shortened LinkedIn link.",
                           "The 'how the name works' points are our reading of the names; keep them to conversation.")),
]}

# ------------------------------------------------------------------ which story for which prospect
# Both decks' "match the prospect to the story" tables, merged. (lead, back-up). `direct` means the story is from the
# prospect's own field. Medical devices: both decks say there is no device story yet (a gap).
PRODUCT_MOMENTS = {"drug_approval", "new_product_launch", "line_extension", "market_entry", "forced_rename"}
CORPORATE_MOMENTS = {"spin_off", "merger_acquisition", "new_company", "rebrand", "portfolio_cleanup"}

BY_DOMAIN_PRODUCT = {          # profile key -> (lead, backup, direct)
    "pharma": ("symbravo", "humira", True),
    "tech": ("galaxy", "escalade", True),
    "phones": ("galaxy", "escalade", True),
    "automobile": ("escalade", "celestiq", True),
}
BY_DOMAIN_CORPORATE = {
    "automobile": ("escalade", "igenity", True),
}
CORPORATE_DEFAULT = ("igenity", "escalade", False)     # deck: "Corporate rename or spin-out: Igenity, back-up Escalade; Valeant only with senior sign-off"
MEDICAL_PRODUCT = ("escalade", "venus", False)         # no device story: borrow a "family of products" story from another field

# keyword table for domains the user typed in (anything the agent has no profile for)
KEYWORD_ROWS = [      # (words in the prospect text, lead, backup)
    (("bank", "fintech", "insurance", "credit card"), "sapphire", None),
    (("defense", "defence", "aerospace", "navy", "naval"), "searam", None),
    (("restaurant", "beverage", "drink", "fast food"), "baja_blast", None),
    (("retail", "private label", "store brand"), "equate_kobalt", None),
    (("entertainment", "travel", "hospitality", "theme park", "resort"), "blizzard_beach", None),
    (("skincare", "cosmetic", "beauty", "chemical", "ingredient"), "replexium", "versity"),
    (("animal", "veterinary", "pet food"), "librela", "versity"),
    (("agtech", "genomic", "diagnostic"), "igenity", "versity"),
    (("snack", "confection"), "flipz", "activia"),
    (("food", "functional", "wellness", "supplement", "consumer health", "packaged"), "activia", "flipz"),
    (("personal care", "women", "consumer"), "venus", "escalade"),
    (("luxury", "ev", "electric"), "celestiq", "escalade"),
]


@dataclass
class Pick:
    lead: Story | None = None
    backup: Story | None = None
    direct: bool = False          # lead comes from the prospect's own field
    why: str = ""


def _usable(key: str | None, text: str) -> Story | None:
    if not key:
        return None
    s = STORIES[key]
    if not s.intro_ok or not s.sentence:
        return None
    if s.sector_only and not any(w in text for w in s.sector_only):
        return None
    return s


def pick(domain: str, moment: str, text: str = "") -> Pick:
    """Choose a lead and a back-up story. `text` is the company, product and signal text (lower-cased inside)."""
    t = (text or "").lower()
    corp = moment in CORPORATE_MOMENTS
    row = None
    why = ""
    if corp and domain in BY_DOMAIN_CORPORATE:
        row, why = BY_DOMAIN_CORPORATE[domain], "corporate moment in this field"
    elif corp:
        row, why = CORPORATE_DEFAULT, "deck rule: corporate rename or spin-out leads with Igenity, then Escalade"
    elif domain in BY_DOMAIN_PRODUCT:
        row, why = BY_DOMAIN_PRODUCT[domain], "deck table for this field"
    elif domain == "medical":
        row, why = MEDICAL_PRODUCT, "no device story in either deck (a gap): a 'family of products' story from another field"
    else:
        for words, lead, back in KEYWORD_ROWS:
            if any(w in t for w in words):
                row, why = (lead, back, True), "matched on words in the prospect's text"
                break
    if not row:
        return Pick(why="no story in the decks fits this prospect")
    lead_k, back_k, direct = row
    lead, back = _usable(lead_k, t), _usable(back_k, t)
    if lead is None and back is not None:
        lead, back = back, None
    if lead is None:
        return Pick(why="the matching story is not allowed for this prospect")
    if back is not None and back.key == lead.key:
        back = None
    # Remicade and Humira are never put in front of the same prospect without Bill's say-so
    if {lead.key, back.key if back else ""} == {"humira", "remicade"}:
        back = None
    return Pick(lead=lead, backup=back, direct=direct, why=why)


def story_subject(s: Story) -> str:
    if s.subject:
        return s.subject
    return f"How we named {s.display} for {s.client}" if s.client else f"How we named {s.display}"


def all_watch_items(s: Story) -> list[str]:
    return list(s.watch)


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()
