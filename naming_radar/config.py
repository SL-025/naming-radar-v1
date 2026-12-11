"""Rules, naming moments and domain profiles.

Everything that encodes the Brand Acumen New Business Playbook lives here so
that a person can read and change it without touching the pipeline code.
Nothing in this file needs a network, an API key or an LLM.
"""
from __future__ import annotations

import os
import re

USER_AGENT = os.environ.get(
    "NR_USER_AGENT",
    # SEC EDGAR requires a descriptive agent with a contact; set NR_USER_AGENT to
    # "Your Name your.email@example.com" before a live run.
    "naming-radar/0.1 (set NR_USER_AGENT to your name and email)",
)

# ---------------------------------------------------------------------------
# Playbook rules (Oct 6, 2026 version)
# ---------------------------------------------------------------------------
FRESH_DAYS = 60         # newest signal must be this many days old or less; older goes on hold (scraping guide, step 5)
SCREEN_NAME_CHOSEN = True  # a company whose new name is already announced is screened out (scraping guide, step 4)
PURSUE_AT = 20          # pursue scores of 20 or more out of 30
FLAG_LEADERSHIP_AT = 25  # flag 25 or more to leadership
NEW_LEADER_WAIT_WEEKS = (4, 6)  # new leaders: wait 4-6 weeks
MIN_SIGNAL_KINDS = 2    # one signal starts research; two justify outreach
CADENCE_DAYS = (0, 5, 12)

CRITERIA = [
    "Naming need",
    "Timing",
    "Budget and scale",
    "Decision-maker",
    "Credential fit",
    "Conflict-free",
]

# Signal kinds. Two signals must be two DIFFERENT kinds: five outlets repeating
# one press release are still one signal.
KINDS = {
    "announcement": "Company or deal announcement",
    "regulatory": "Regulatory or trial record",
    "legal": "Legal or trademark dispute",
    "leadership": "New leader appointed",
    "naming_cue": "Placeholder, code name or stated rename",
    "expansion": "New market or category move",
}

# ---------------------------------------------------------------------------
# Naming moments: id -> (label, lead time, regexes, signal kind, entry offer,
# opener, past-example tags). Openers are the Playbook's sample lines; the
# drafts must adapt them and never send them unedited.
# ---------------------------------------------------------------------------
MOMENTS = {
    "forced_rename": {
        "label": "Forced rename",
        "lead": "Immediate",
        "months": (0, 3),
        "kind": "legal",
        "patterns": [
            r"trademark (?:lawsuit|infringement|dispute|opposition|suit)",
            r"cease[- ]and[- ]desist",
            r"\b(?:sued|sues|files? (?:a )?(?:lawsuit|suit))\b[^.]{0,120}\b(?:name|trademark|brand)\b",
            r"(?:must|forced to|required to|ordered to) (?:change|drop) (?:its|the) (?:product )?name",
            r"(?:trademark|name) (?:was )?(?:refused|rejected|denied)",
        ],
        "offer": "name risk audit",
        "opener": ("As you prepare for what comes next with {product}, we help teams "
                   "find names that clear trademark review in crowded categories."),
        "tags": ["trademark"],
        "contact_roles": ["Chief Marketing Officer", "General Counsel", "Head of Brand"],
    },
    "spin_off": {
        "label": "Spin-off or carve-out",
        "lead": "6 to 12 months",
        "months": (6, 12),
        "kind": "announcement",
        "patterns": [
            r"\bspin[- ]?off\b", r"\bcarve[- ]?out\b", r"\bSpinCo\b",
            r"separat(?:e|ion)[^.]{0,60}into (?:two|2|three|3)[^.]{0,40}(?:independent|separate|publicly)",
            r"plans? to separate\b",
            r"\bspin(?:s|ning)?[- ]out\b",
            r"\b(?:intent|intention|plans?) to (?:pursue a )?separat(?:e|ion)\b",
            r"\bseparation of (?:its|the)\b[^.]{0,80}\bbusiness\b",
        ],
        "offer": "rapid naming sprint",
        "opener": ("As {company} moves toward independence, its name will be the first "
                   "thing investors, customers, and employees see."),
        "tags": ["spin-off"],
        "contact_roles": ["Chief Executive Officer of the new company", "Chief Communications Officer",
                          "Head of Separation or Integration Office"],
    },
    "merger_acquisition": {
        "label": "Merger or acquisition",
        "lead": "3 to 12 months after signing",
        "months": (3, 12),
        "kind": "announcement",
        "patterns": [
            r"\b(?:to acquire|agreed to acquire|will acquire|has acquired|completes? (?:its |the )?acquisition|"
            r"definitive agreement to (?:acquire|merge)|to merge with|merger (?:of|between)|combin(?:e|ing) with|to be acquired|"
            r"to buy|will buy|agreed to buy|plans to buy)\b",
        ],
        "offer": "portfolio architecture review",
        "opener": ("Combining two strong names raises a question every merger faces: "
                   "one brand, two, or something new?"),
        "tags": ["merger"],
        "contact_roles": ["Integration leader", "Chief Marketing Officer", "Chief Communications Officer"],
    },
    "drug_approval": {
        "label": "New drug or device approval",
        "lead": "2 to 3 years",
        "months": (6, 36),
        "kind": "regulatory",
        "patterns": [
            r"\bphase\s*(?:3|III|2/3|II/III|2b/3)\b", r"pivotal (?:trial|study)", r"\bPDUFA\b",
            r"(?:NDA|BLA|MAA) (?:submission|submitted|accepted|filing)",
            r"FDA (?:approval|approves|clears|cleared|clearance|accepts|grants|granted)",
            r"(?:approved|cleared) by the (?:U\.?S\.? )?(?:FDA|Food and Drug Administration)", r"\bFDA[- ]approved\b",
            r"\b(?:secured|receives?|received|wins|won|earns?|earned|gets|got)\b[^.]{0,30}\b(?:FDA|CE[- ]?mark)[^.]{0,20}\b(?:clearance|approval|certification)\b",
            r"\b510\(k\)\b", r"\bPMA approval\b", r"\bpremarket approval\b", r"\bDe Novo\b", r"\bBreakthrough Device\b",
        ],
        "offer": "backup name bank",
        "opener": ("With {product} moving into pivotal trials, the brand name that reaches "
                   "regulators in the next year will need to clear demanding safety reviews."),
        "tags": ["pharma"],
        "contact_roles": ["Head of Commercial Strategy / Brand Planning", "Chief Commercial Officer",
                          "VP Marketing (launch)"],
    },
    "new_product_launch": {
        "label": "New product or service launch",
        "lead": "12 to 24 months",
        "months": (3, 24),
        "kind": "announcement",
        "patterns": [
            r"\b(?:will|plans? to|set to|expected to|aims? to) (?:launch|unveil|introduce|debut|release)\b",
            r"\bupcoming (?:product|model|device|phone|platform|service|line)\b",
            r"\bnext[- ]generation (?:platform|model|device|phone)\b",
            r"\b(?:code[- ]?named|codename)\b",
            r"\b(?:expects?|plans?|intends?) to begin (?:a )?(?:phased )?(?:U\.?S\.? )?(?:rollout|launch)\b",
        ],
        "offer": "name risk audit",
        "opener": ("As you prepare to launch {product}, we help teams find names that clear "
                   "trademark review in crowded categories."),
        "tags": ["launch"],
        "contact_roles": ["Chief Marketing Officer", "VP Product Marketing", "Head of Brand"],
    },
    "line_extension": {
        "label": "Line or brand extension",
        "lead": "6 to 18 months",
        "months": (6, 18),
        "kind": "expansion",
        "patterns": [
            r"expand(?:s|ing)? (?:its )?(?:product|brand|model) (?:line|lineup|portfolio|range)",
            r"new (?:product )?categor(?:y|ies)\b", r"enter(?:s|ing)? (?:the )?[\w\- ]{3,40} category",
            r"line extension", r"brand extension",
            r"\bexpansion (?:beyond|into)\b", r"\bexpand(?:s|ed|ing)? beyond\b",
        ],
        "offer": "name health check",
        "opener": ("{company}'s name was built for its original category; your move into "
                   "{category} may call for a name that can travel further."),
        "tags": ["category"],
        "contact_roles": ["Chief Marketing Officer", "Head of Brand", "Head of Strategy"],
    },
    "new_company": {
        "label": "New company formation",
        "lead": "Weeks to months",
        "months": (0, 6),
        "kind": "announcement",
        "patterns": [
            r"\b(?:launches?|forms?|establish(?:es)?|creates?|spins up) (?:a )?new (?:company|venture|startup|subsidiary|joint venture)\b",
            r"\bjoint venture\b", r"venture studio", r"\bnewly[- ]formed\b",
            r"\bemerges? from stealth\b",
        ],
        "offer": "rapid naming sprint",
        "opener": "Congratulations on the launch of {company}. A new company's first name is the one everyone remembers.",
        "tags": ["new company"],
        "contact_roles": ["Founder or CEO", "Chief Marketing Officer"],
    },
    "rebrand": {
        "label": "Rebrand",
        "lead": "6 to 18 months",
        "months": (0, 18),
        "kind": "naming_cue",
        "patterns": [
            r"\brebrand(?:s|ed|ing)?\b", r"\bnew (?:brand )?identity\b",
            r"\b(?:change|changes|changing|changed) (?:its|their|the company'?s) name\b",
            r"\brefresh(?:es|ed|ing)? (?:its |the )?(?:brand|identity|name)", r"\bnew name\b",
            r"\brenam(?:e|es|ed|ing)\b", r"\brepositioning\b",
            r"\bbrand (?:transition|migration)\b",
        ],
        "offer": "name health check",
        "opener": ("Congratulations on the new direction. Strong new strategies often find the "
                   "portfolio's names say less than they could."),
        "tags": ["rebrand"],
        "contact_roles": ["Chief Marketing Officer", "Chief Executive Officer", "Head of Brand"],
    },
    "market_entry": {
        "label": "Market entry",
        "lead": "6 to 18 months",
        "months": (6, 18),
        "kind": "expansion",
        "patterns": [
            r"enter(?:s|ing)? the (?:U\.?S\.?|US|American|European|Asian|Indian|Chinese|Japanese|Latin American|Middle East(?:ern)?) market",
            r"expand(?:s|ing)? (?:in)?to (?:the )?(?:U\.?S\.?|North America|Europe|Asia|India|China|Japan|Latin America)",
            r"(?:U\.?S\.?|US|European|Asian|Indian) (?:launch|debut|market entry)",
        ],
        "offer": "name risk audit",
        "opener": ("Bringing {product} to {market} means checking that its name works in a "
                   "new language and clears local trademarks."),
        "tags": ["market entry"],
        "contact_roles": ["Head of International Expansion", "Chief Marketing Officer", "Country Manager"],
    },
    "portfolio_cleanup": {
        "label": "Portfolio clean-up",
        "lead": "6 to 12 months",
        "months": (6, 12),
        "kind": "announcement",
        "patterns": [
            r"brand rationali[sz]ation", r"streamlin(?:e|es|ing) (?:its )?(?:brand )?portfolio",
            r"consolidat(?:e|es|ing) (?:its )?brands?", r"discontinu(?:e|es|ing) [\w\- ]{0,30}brands?",
            r"\bSKU rationali[sz]ation\b",
        ],
        "offer": "portfolio architecture review",
        "opener": ("As {company} simplifies its portfolio, the names that remain carry more "
                   "weight, and the structure around them matters."),
        "tags": ["portfolio"],
        "contact_roles": ["Chief Marketing Officer", "Head of Portfolio Strategy"],
    },
}

# A new leader is a signal of kind "leadership": it supports rebrand outreach
# but triggers the 4-6 week wait.
NEW_LEADER_PATTERNS = [
    r"\b(?:appoints?|names?|hires?|promotes?|welcomes?|announces? (?:the )?(?:appointment|arrival) of)\b[^.]{0,120}\b"
    r"(?:as|to) (?:its |the company'?s |our )?(?:new |incoming )?"
    r"(?:chief executive officer|chief executive|CEO|chief marketing officer|CMO|chief brand officer|president)\b",
    r"\bnew (?:CEO|CMO|chief marketing officer|chief executive)\b",
]

# Placeholder/code-name cues that turn an announcement into a naming need.
NAMING_CUE_PATTERNS = [
    r"\bSpinCo\b", r"\bNewCo\b", r"\bcode[- ]?named\b", r"\bworking (?:title|name)\b",
    r"\bname (?:will be|to be) (?:announced|revealed|determined)\b",
    r"\bnew name (?:will|to) be\b", r"\bwill operate under a new name\b",
]

# A new name that is ALREADY chosen. The need is then names under it (products, sub-brands, architecture),
# not the company name itself, so Naming need is capped in score.py.
NAME_DECIDED_PATTERNS = [
    r"\b(?:rebrand(?:s|ed)?|renam(?:e|es|ed)|changed?)\b[^.]{0,60}\b(?:as|to|into)\s+[\"“]?[A-Z][\w\-]+",
    r"\bwill (?:change|rename) (?:its|their) name to\s+[\"“]?[A-Z]",
    r"\bnew (?:corporate )?brand is\s+[A-Z]", r"\bunder (?:the|a) new name[:,]?\s+[A-Z]",
    r"\bnew name:\s*[A-Z]", r"\bwill (?:be called|be named|operate under the name)\s+[A-Z]",
]

# Signals that mean "do not mention a naming problem; hold / leadership call".
DISPUTE_PATTERNS = [
    r"\b(?:sued|lawsuit|opposition|cease[- ]and[- ]desist)\b[^.]{0,120}\b(?:trademark|name)\b",
    r"trademark (?:lawsuit|infringement|dispute|opposition)",
]

# ---------------------------------------------------------------------------
# Domain profiles. A domain is just a bundle of news queries plus words that
# decide whether an article belongs to the domain. Add your own in domains.yaml
# (or --extra-query on the command line); no code change needed.
# ---------------------------------------------------------------------------
DOMAINS = {
    "pharma": {
        "aliases": ["pharmacy", "pharmaceutical", "biotech", "drug", "medicine"],
        "queries": [
            '"phase 3" trial pivotal naming OR brand',
            '"to acquire" pharmaceutical OR biotech',
            'biotech spin-off OR spinoff OR "separate into"',
            'FDA "accepts" OR "approves" new drug application',
            'pharmaceutical rebrand OR "new name"',
            'trademark lawsuit pharmaceutical OR drug name',
            'pharmacy chain OR "pharmacy benefit" merger OR rebrand OR "new brand"',
        ],
        "keywords": ["pharma", "drug", "biotech", "fda", "clinical", "therapeutic", "medicine",
                     "pharmacy", "trial", "patients", "oncology", "vaccine"],
        "use_clinicaltrials": True,
        "use_sec": True,
        "industry": "Pharma and biotech",
        "example_industries": ["Pharma", "Pharma / rare disease", "Pharma / diabetes", "Pharma and biotech"],
    },
    "medical": {
        "aliases": ["medical devices", "medtech", "healthcare", "hospital", "health"],
        "queries": [
            'medical device "to acquire" OR merger',
            'medtech spin-off OR "separate into" OR carve-out',
            'health system merger OR "new name" OR rebrand',
            'FDA clears OR "510(k)" new device platform',
            'hospital OR "health system" rebrand OR "new brand"',
            'medical device trademark lawsuit OR "cease and desist"',
        ],
        "keywords": ["medical", "device", "hospital", "health", "patients", "clinic", "surgical", "fda"],
        "use_clinicaltrials": False,
        "use_sec": True,
        "industry": "Medical devices",
        "example_industries": ["Medical devices / wound care", "Medical devices"],
    },
    "tech": {
        "aliases": ["technology", "software", "ai", "saas"],
        "queries": [
            'AI startup OR company "new name" OR rebrand',
            'software company "to acquire" OR merger OR "spin-off"',
            'technology company "will launch" new platform OR product AI',
            'tech trademark lawsuit "product name"',
            'tech company "new CEO" OR "new chief marketing officer"',
        ],
        "keywords": ["software", "ai", "platform", "cloud", "saas", "app", "chip", "semiconductor", "startup"],
        "use_clinicaltrials": False,
        "use_sec": True,
        "industry": "Technology",
        "example_industries": ["Technology", "Technology / gaming", "Industrial equipment"],
    },
    "phones": {
        "aliases": ["new phones", "smartphone", "smartphones", "phone launches", "mobile"],
        "queries": [
            'smartphone brand "will launch" OR "set to launch" new phone line',
            'phone maker enter U.S. market OR "enters" market smartphone',
            'smartphone brand rebrand OR "new brand" OR "sub-brand"',
            'smartphone trademark lawsuit "name"',
            'phone maker "to acquire" OR merger OR "spin-off"',
            'smartphone "new brand" OR "new series" OR "new line" name "will be called" OR "to be named" OR "name not yet announced"',
            'smartphone OR handset brand "joint venture" OR "enters India" OR "enters the U.S." OR "global launch"',
        ],
        "keywords": ["phone", "smartphone", "handset", "mobile", "android", "foldable", "device"],
        "use_clinicaltrials": False,
        "use_sec": False,
        "industry": "Technology",
        "example_industries": ["Technology", "Technology / gaming"],
    },
    "automobile": {
        "aliases": ["auto", "automotive", "cars", "ev", "vehicles"],
        "queries": [
            'automaker "new brand" OR "sub-brand" OR rebrand electric',
            'automaker "to acquire" OR merger OR "spin-off" OR "joint venture"',
            'car maker enter U.S. market OR "enters" market electric vehicle',
            'automaker "new model" "will launch" EV platform name',
            'automotive trademark lawsuit "model name"',
        ],
        "keywords": ["auto", "car", "vehicle", "ev", "electric", "automaker", "suv", "truck"],
        "use_clinicaltrials": False,
        "use_sec": True,
        "industry": "Automobile",
        "example_industries": ["Automotive", "Automotive (electric)"],
    },
    "hospitality": {
        "aliases": ["hotel", "hotels", "travel", "leisure", "airline", "airlines", "resort", "resorts"],
        "queries": [
            'hotel group OR airline "new brand" OR rebrand OR "unified brand"',
            'hospitality OR travel merger OR "loyalty program" combine brands',
            'resort OR "theme park" OR cruise "new brand" OR "to be named"',
        ],
        "keywords": ["hotel", "resort", "airline", "travel", "cruise", "loyalty", "hospitality", "park"],
        "use_clinicaltrials": False,
        "use_sec": True,
        "industry": "Hospitality, travel and leisure",
        "example_industries": ["Entertainment", "Hospitality", "Travel"],
    },
    "industrial": {
        "aliases": ["chemicals", "chemical", "equipment", "manufacturing", "materials", "industrial equipment"],
        "queries": [
            'industrial OR chemicals "spin-off" OR "separation" "new name"',
            'manufacturer merger "new corporate name" OR "combined company"',
            'building products OR materials OR equipment "new brand" OR rebrand',
        ],
        "keywords": ["industrial", "chemical", "manufactur", "equipment", "materials", "plant", "machinery"],
        "use_clinicaltrials": False,
        "use_sec": True,
        "industry": "Industrial equipment and chemicals",
        "example_industries": ["Industrial equipment", "Chemicals"],
    },
    "generic": {
        "aliases": [],
        "queries": [],
        "keywords": [],
        "use_clinicaltrials": False,
        "use_sec": True,
        "industry": "Other",
        "example_industries": [],
    },
}


# What makes a headline "about" a domain. The search engines already get domain words, but they match loosely
# (a trademark query returned Taylor Swift and Tiger Woods for phones), so every search result must also carry one of
# these words in its title or summary. Whole words or word starts, never short fragments ("ev" must not match "event").
RELEVANCE = {
    "pharma": r"pharma\w*|drugs?|drugmaker\w*|biotech\w*|biopharma\w*|fda|clinical|therapeutic\w*|therapies|medicines?|vaccines?|oncolog\w*|"
              r"patients?|life sciences|genomic\w*|cdmo|biolog\w*|phase [123i]+\b|trials?\b|api maker",
    "medical": r"medical|medtech|hospitals?|health ?care|health systems?|clinics?|clinical|surgical|diagnostic\w*|patients?|fda|"
               r"nursing|telehealth|biomedical|orthop\w*|implants?",
    "tech": r"software|saas|cloud|artificial intelligence|\bai\b|machine learning|chips?\b|semiconductor\w*|platforms?|start-?ups?|"
            r"cyber\w*|data cent\w*|\bapps?\b|technolog\w*|digital|fintech|robot\w*|quantum|\btech\b|gadgets?|computing",
    "phones": r"phones?\b|smartphones?|handsets?|mobile (?:phones?|devices?|brand|maker)|iphone|galaxy|pixel|android|\bios\b|foldables?|"
              r"flip ?phones?|wearables?|smart ?watch\w*|smart rings?|earbuds|tablets?|\b5g\b|snapdragon|dimensity|chipsets?|oneplus|xiaomi|"
              r"redmi|poco\b|oppo|vivo\b|realme|honor\b|huawei|motorola|\bmoto\b|nokia|\bhmd\b|nothing (?:phone|ear|os)|fairphone|samsung|"
              r"apple|xperia|tecno|infinix|itel\b|transsion|\bzte\b|blackberry|qualcomm|mediatek|\boem\b|handset maker|telecom\w*|carriers?|"
              r"\bmwc\b|\bces\b|\bifa\b|device maker|consumer electronics",
    "automobile": r"auto\w*|car ?makers?|cars?\b|vehicles?|\bevs?\b|electric|\bsuvs?\b|trucks?|\boems?\b|mobility|dealers?\b|motors?\b|"
                  r"batter\w+|sedan|pickup|fleet|ride-?hailing",
    "hospitality": r"hotels?|resorts?|airlines?|travel\w*|cruises?|loyalty|hospitality|theme parks?|restaurants?|touris\w*|lodging|"
                   r"airports?|booking|vacations?|hostel\w*|casino\w*",
    "industrial": r"industr\w*|chemicals?|manufactur\w*|equipment|materials?|plants?\b|machinery|steel|mining|packaging|construction|"
                  r"aerospace|engineering|building products|factory|factories|coatings?|plastics?|metals?\b",
}


def relevance_re(domain_key: str, prof: dict):
    """Compiled pattern a search result must match to count as being about this domain, or None for no gate
    (an unknown domain with no usable words)."""
    if domain_key in RELEVANCE:
        pat = RELEVANCE[domain_key]
    else:
        words = [w for w in prof.get("keywords", []) if len(w) >= 3]
        if not words:
            return None
        pat = "|".join(re.escape(w) + r"\w*" for w in words)
    return re.compile(rf"(?<![A-Za-z])(?:{pat})", re.I)


def resolve_domain(name: str) -> tuple[str, dict]:
    """Map what the user typed ("pharmacy", "new phones") to a profile."""
    key = re.sub(r"\s+", " ", (name or "").strip().lower())
    if key in DOMAINS:
        return key, DOMAINS[key]
    for k, prof in DOMAINS.items():       # exact alias first: "hospitality" must not match the medical alias "hospital"
        if key in prof["aliases"]:
            return k, prof
    for k, prof in DOMAINS.items():
        if key in prof["aliases"] or any(a in key for a in prof["aliases"]) or k in key:
            return k, prof
    # unknown domain: build a generic profile from the words typed
    prof = dict(DOMAINS["generic"])
    prof["queries"] = [
        f'{name} "to acquire" OR merger OR "spin-off"',
        f'{name} rebrand OR "new name" OR "new brand"',
        f'{name} "will launch" new product OR platform',
        f'{name} trademark lawsuit OR "cease and desist"',
        f'{name} "new CEO" OR "chief marketing officer" appointed',
    ]
    prof["keywords"] = [w for w in re.findall(r"[a-z]{3,}", key)]
    prof["industry"] = name.title()
    return "custom", prof


# Conflict list: current clients are NOT public. Put names (one per line) in
# data/conflicts.txt and the tool will hold those companies for leadership.
HARRISON_HAYES_NOTE = ("Never use information from a Harrison Hayes engagement without the "
                       "client's consent.")


# Entry offers (Playbook Strategy 11). Pricing and scope are agreed with leadership, so drafts never quote a price.
ENTRY_OFFERS = {
    "name risk audit": "a check of trademark crowding, language checks in key markets, and a risk rating for a name that is already chosen",
    "portfolio architecture review": "a map of the current names with recommendations on structure and gaps",
    "rapid naming sprint": "a short, fixed-fee naming project for a single product or feature",
    "backup name bank": "a set of pre-screened alternative names ready if a name meets regulatory or legal trouble",
    "name health check": "a brief assessment of whether a name still fits the strategy",
}

# Call to action in the first email, per trigger (Playbook Part 5).
FIRST_CTA = {
    "forced_rename": "Would a name risk audit be a useful first step?",
    "spin_off": "Would a 20-minute call on naming at separation be useful?",
    "merger_acquisition": "Would a portfolio architecture review be a useful first step?",
    "drug_approval": "Would a backup name bank, or a conversation about a full naming project, be useful?",
    "new_product_launch": "Would a short platform naming conversation be useful?",
    "line_extension": "Would a short strategy session be useful?",
    "new_company": "Would a 20-minute call about naming the new company be useful?",
    "rebrand": "Would a name health check be a useful first step?",
    "market_entry": "Would linguistic and trademark screening for the new market be useful?",
    "portfolio_cleanup": "Would a portfolio architecture review be useful?",
}
