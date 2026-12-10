from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from .signals import Signal


@dataclass
class Contact:
    name: str = ""
    role: str = ""
    source_url: str = ""
    quote: str = ""
    email: str = ""          # only if printed verbatim in an official source; never guessed
    email_source: str = ""
    kind: str = "none"       # named_in_source | role_only | apollo
    note: str = ""


@dataclass
class Opportunity:
    key: str
    company: str
    company_conf: str
    domain: str
    signals: list[Signal] = field(default_factory=list)
    product: str = ""
    primary_moment: str = ""
    # filled by later stages
    checks: dict = field(default_factory=dict)         # name -> (status, detail)
    scores: dict = field(default_factory=dict)         # criterion -> (score, reason)
    total: int = 0
    call: str = ""
    why_hold: str = ""
    contact: Contact = field(default_factory=Contact)
    backup_roles: list[str] = field(default_factory=list)
    example: dict = field(default_factory=dict)
    earliest_outreach: date | None = None
    flags: set = field(default_factory=set)
    entry_offer: str = ""
    reach_out_when: str = ""
    window: str = ""
    synthetic: bool = False
    scale_text: str = ""
    analyst_note: str = ""   # human/analyst framing added to the "Why a name is needed" cell
    timing_risk: str = ""    # what could make the opportunity disappear (a reveal, an event) and when
    same_day_check: str = "" # the exact check to run on every send day
    lift_condition: str = "" # for a HOLD: the exact condition that lifts it, and who checks it
    not_verified: str = ""   # what could not be confirmed (titles, dates, quotes without a date)
    id: str = ""

    @property
    def kinds(self) -> set[str]:
        return {s.kind for s in self.signals}
