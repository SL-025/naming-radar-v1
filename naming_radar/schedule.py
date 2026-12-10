"""Send dates, computed in code (outreach rules, section 3 and 4).

Day 5 and Day 12 are calendar offsets from Day 0. All three must land on weekdays, which only happens when Day 0
is a Wednesday, Thursday or Friday (Wed: Mon, Mon; Thu: Tue, Tue; Fri: Wed, Wed). A backup sequence starts only
after the primary sequence ends, and never on a primary send day."""
from __future__ import annotations

from datetime import date, timedelta

OFFSETS = (0, 5, 12)
GOOD_DAY0_WEEKDAYS = (2, 3, 4)          # Wednesday, Thursday, Friday


def next_day0(start: date) -> date:
    d = start
    while d.weekday() not in GOOD_DAY0_WEEKDAYS:
        d += timedelta(days=1)
    return d


def sequence(day0: date) -> list[date]:
    return [day0 + timedelta(days=o) for o in OFFSETS]


def backup_day0(primary_day0: date) -> date:
    """First valid Day 0 that is after the primary Day 12 (two days of air so the sequences never touch)."""
    return next_day0(primary_day0 + timedelta(days=OFFSETS[-1] + 2))


def holiday_week(d: date) -> bool:
    """Last week of December: say 'holiday week, confirm before sending'."""
    return d.month == 12 and d.day >= 24


def fmt(d: date) -> str:
    return d.strftime("%a %d %b %Y")
