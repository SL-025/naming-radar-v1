"""Named publishers to ask for directly, so trade and business press is not missed behind a general search.

A Google News query of the form (site:a.com OR site:b.com) (event words) returns only those publishers. The lists below are
starting points, not a promise of coverage: edit them freely. A host that stops working shows up as 0 items in the
"Searches run" sheet."""
from __future__ import annotations

# trade press per domain profile
TRADE: dict[str, list[str]] = {
    "pharma": ["fiercepharma.com", "fiercebiotech.com", "endpts.com", "biopharmadive.com", "pharmaceutical-technology.com",
               "europeanpharmaceuticalreview.com", "pharmatimes.com", "biospace.com", "pharmaphorum.com", "pmlive.com",
               "pharmabiz.com", "expresspharma.in", "pharmaceutical-business-review.com", "labiotech.eu"],
    "medical": ["medtechdive.com", "massdevice.com", "medicaldevice-network.com", "fiercehealthcare.com", "healthcaredive.com",
                "modernhealthcare.com", "beckershospitalreview.com", "medicalbuyer.co.in", "medgadget.com"],
    "tech": ["techcrunch.com", "venturebeat.com", "siliconangle.com", "theregister.com", "zdnet.com", "techinasia.com",
             "yourstory.com", "sifted.eu", "thenextweb.com", "tech.eu"],
    "phones": ["gsmarena.com", "androidauthority.com", "9to5google.com", "gizmochina.com", "counterpointresearch.com",
               "telecomlead.com", "mobileworldlive.com", "androidcentral.com"],
    "automobile": ["autonews.com", "electrek.co", "just-auto.com", "autocar.co.uk", "autocarindia.com", "motor1.com",
                   "automotivelogistics.media", "reuters.com/business/autos-transportation"],
    "hospitality": ["skift.com", "hospitalitynet.org", "hotelmanagement.net", "travelweekly.com", "phocuswire.com",
                    "hotelnewsresource.com", "hospitalitydesign.com", "tnooz.com"],
    "industrial": ["industryweek.com", "chemicalweek.com", "chemanager-online.com", "plasticstoday.com", "constructiondive.com",
                   "manufacturingdive.com", "process-worldwide.com", "chemistryworld.com"],
}

# general business press, searched together with the domain words
BUSINESS: list[str] = [
    "reuters.com", "bloomberg.com", "ft.com", "wsj.com", "economictimes.indiatimes.com", "livemint.com", "business-standard.com",
    "straitstimes.com", "scmp.com", "asia.nikkei.com", "afr.com", "theglobeandmail.com", "thetimes.co.uk", "handelsblatt.com",
    "lesechos.fr", "arabianbusiness.com", "businessday.ng", "bizcommunity.com", "valor.globo.com", "expansion.com",
]


def chunks(hosts: list[str], n: int = 4) -> list[list[str]]:
    return [hosts[i:i + n] for i in range(0, len(hosts), n)]


def site_group(hosts: list[str]) -> str:
    return "(" + " OR ".join(f"site:{h}" for h in hosts) + ")"
