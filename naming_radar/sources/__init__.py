"""Source adapters. Each returns a list of Article objects and never raises:
a failing source is reported in the run log and the other sources carry on."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Article:
    title: str
    url: str
    published: datetime | None = None   # timezone-naive UTC
    publisher: str = ""                 # e.g. "Reuters" or "ClinicalTrials.gov"
    summary: str = ""
    source: str = ""                    # which adapter found it
    query: str = ""
    tier: str = "news"                  # primary | wire | trade | news | aggregator
    text: str = ""                      # full text if we could fetch it
    text_level: str = "none"            # full | summary | none
    extra: dict = field(default_factory=dict)

    @property
    def haystack(self) -> str:
        return " ".join(x for x in (self.title, self.summary, self.text) if x)


@dataclass
class SourceReport:
    name: str
    ok: bool
    count: int = 0
    note: str = ""
