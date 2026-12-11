"""Orchestrates: collect -> filter -> fetch text -> detect -> group -> verify -> contact -> example -> score -> decide."""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from . import config, contacts, covered as coverage, extract, namecheck, queries as qlib, search as searcher
from . import score as scoring, triage as triager, verify as verifier
from .entities import company_key
from .examples import Examples
from .model import Opportunity
from .signals import Signal, detect
from .sources import Article, SourceReport, offline, rss, trials, edgar
from .texts import CALL_ORDER


@dataclass
class Screened:
    """A candidate that was looked at and set aside (scraping guide, step 9)."""
    company: str
    reason: str
    newest: date | None = None      # newest news date, if known (days old is a formula in the Excel)
    url: str = ""


@dataclass
class RunLog:
    domain_input: str
    domain: str
    started: datetime
    today: date
    sources: list[SourceReport] = field(default_factory=list)
    counts: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    screened: list = field(default_factory=list)       # [Screened]; research files may still give (company, why, url) tuples
    searches: list = field(default_factory=list)       # [search.SearchRow]: every search that ran
    plan_topics: str = ""
    dropped_examples: list = field(default_factory=list)   # a few off-domain headlines that were dropped, for the Run log
    scope: str = "us"                                   # us | english | world (regions.py)
    leads: list = field(default_factory=list)           # worldwide leads in other languages: unverified, for a person to read
    days: int = config.FRESH_DAYS
    requested: int = 0                                  # how many the user asked for (a target, not a promise)


def _tell(progress, msg: str, done: int, total: int) -> None:
    if progress:
        try:
            progress(msg, done, total)
        except Exception:  # noqa: BLE001 - reporting progress must never stop a run
            pass


def is_lead(a: Article) -> bool:
    """A native-language hit is kept as a lead only when its headline carries one of the event words that were searched for
    (the search engine matched the page text, which also catches share-price news and the like)."""
    from .regions import LANGUAGES
    lg = LANGUAGES.get(a.extra.get("lang", ""))
    if lg is None:
        return False
    title = a.title.lower()
    for group in lg.events.values():
        for term in group.split(" OR "):
            term = term.strip().strip('"').lower()
            if term and term in title:
                return True
    return False


def _domain_filter(a: Article, keywords: list[str]) -> bool:
    if not keywords:
        return True
    hay = a.haystack.lower()
    return any(re.search(rf"\b{re.escape(k)}", hay) for k in keywords)


def _load_hints(path):
    """Optional people and notes carried in a research JSON: contact hints (name, role, a verbatim line from an
    official page, and its URL), rows screened out, and coverage notes."""
    import json
    if not path:
        return [], {}
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return [], {}
    return d.get("contacts", []), {"notes": d.get("notes", []), "screened": d.get("screened", []),
                                    "analyst": d.get("analyst", [])}


def _apply_hint(o, hints):
    from .model import Contact
    key = company_key(o.company)
    for h in hints:
        hk = company_key(h["company"])
        if hk and (hk in key or key in hk):
            have = contacts._rank(o.contact.role) if o.contact.kind == "named_in_source" else -1
            if contacts._rank(h["role"]) >= have:
                o.contact = Contact(name=h["name"], role=h["role"], source_url=h["source_url"], quote=h["quote"],
                                    kind="named_in_source", note=h.get("note", "Named on an official company page. Confirm the current role before sending."))
            return


def _apply_analyst(o, analyst):
    """Analyst adjustments from a research file: a reviewer's reasoned override of a rule-based estimate.
    Each one is shown with its reason and the label 'Analyst', so nobody mistakes it for a rule result."""
    key = company_key(o.company)
    for a in analyst:
        ak = company_key(a["company"])
        if not (ak and (ak in key or key in ak)):
            continue
        if a.get("product"):
            o.product = a["product"]
        if a.get("entry_offer"):
            o.entry_offer = a["entry_offer"]
        if a.get("angle"):
            o.analyst_note = a["angle"]
        for crit, (val, why) in a.get("scores", {}).items():
            o.scores[crit] = (int(val), "Analyst: " + why)
        o.total = sum(v[0] for v in o.scores.values())
        return


def collect(domain_key: str, prof: dict, *, days: int, offline_path: str | None, extra_queries: list[str],
            use_gdelt: bool, feeds: list[str], use_sec: bool, log: RunLog, max_queries: int = 24,
            use_bing: bool = True, scope: str = "us", budget_seconds: float | None = None, progress=None) -> list[Article]:
    arts: list[Article] = []
    if offline_path:
        a, rep = offline.load(offline_path)
        arts += a
        log.sources.append(rep)
        return arts
    plan = qlib.build_scope(domain_key, log.domain_input, log.today, scope=scope, max_queries=max_queries, profile_queries=prof["queries"])
    plan += [qlib.Query("your extra query", q) for q in extra_queries]
    log.plan_topics = qlib.topics(plan)
    a, rows, reports = searcher.run(plan, days=days, use_bing=use_bing, use_gdelt=use_gdelt, budget_seconds=budget_seconds, progress=progress)
    arts += a
    log.searches += rows
    log.sources += reports
    chosen = rss.select_feeds(feeds, domain_key)
    if chosen:
        a, rep = rss.feeds(chosen)
        arts += a
        log.sources.append(rep)
    if prof.get("use_clinicaltrials"):
        a, rep = trials.fetch()
        arts += a
        log.sources.append(rep)
    if use_sec and prof.get("use_sec"):
        a, rep = edgar.fetch(days=days)
        arts += a
        log.sources.append(rep)
    return arts


def dedupe(arts: list[Article]) -> list[Article]:
    """One headline once. When the same headline came from several searches, keep the copy we can actually open
    (a direct link beats an aggregator redirect), then the newest."""
    def better(a: Article, b: Article) -> bool:
        ra, rb = (a.tier != "aggregator"), (b.tier != "aggregator")
        if ra != rb:
            return ra
        return (a.published or datetime.min) > (b.published or datetime.min)

    best: dict[str, Article] = {}
    order: list[str] = []
    seen_in: dict[str, list[str]] = {}
    for a in arts:
        k = re.sub(r"\W+", "", a.title.lower())[:80]
        reg = a.extra.get("region")
        if reg and reg not in seen_in.setdefault(k, []):
            seen_in[k].append(reg)          # every region whose search returned this headline
        if k not in best:
            best[k] = a
            order.append(k)
        elif better(a, best[k]):
            best[k] = a
    for k, a in best.items():
        if seen_in.get(k):
            a.extra["regions"] = seen_in[k]
    return [best[k] for k in order]


def run(domain: str, *, days: int = config.FRESH_DAYS, today: date | None = None, offline_path: str | None = None,
        extra_queries: list[str] | None = None, use_gdelt: bool = True, feeds: list[str] | None = None,
        use_sec: bool = False, fetch_text: bool = True, max_fetch: int = 60, conflicts_path: str | None = None,
        examples_path: str | None = None, apollo: bool = False, brand_check: bool = False,
        max_queries: int = 24, use_bing: bool = True, covered_path: str | None = None, master_log: str | None = None,
        include_covered: bool = False, name_check: bool | None = None, max_name_checks: int = 20, requested: int = 0,
        fetch_workers: int = 6, name_search=None, keep_research_only: bool | None = None, triage_client=None,
        scope: str = "us", budget_seconds: float | None = None, progress=None, strict_domain: bool = True
        ) -> tuple[list[Opportunity], RunLog, dict[str, Article]]:
    today = today or date.today()
    dkey, prof = config.resolve_domain(domain)
    log = RunLog(domain_input=domain, domain=dkey, started=datetime.now(), today=today, days=days, requested=requested, scope=scope)
    arts = collect(dkey, prof, days=days, offline_path=offline_path, extra_queries=extra_queries or [],
                   use_gdelt=use_gdelt, feeds=feeds or [], use_sec=use_sec, log=log, max_queries=max_queries,
                   use_bing=use_bing, scope=scope, budget_seconds=budget_seconds, progress=progress)
    log.counts["collected"] = len(arts)
    arts = dedupe(arts)
    log.counts["after_dedupe"] = len(arts)
    # native-language hits cannot be read by the fact checker: they become leads to read, never scored rows
    lead_cut = datetime.combine(today - timedelta(days=days), datetime.min.time())
    foreign = [a for a in arts if a.extra.get("lang", "en") != "en"]
    arts = [a for a in arts if a.extra.get("lang", "en") == "en"]
    log.leads = sorted((a for a in foreign if (not a.published or a.published >= lead_cut) and is_lead(a)),
                       key=lambda a: -(a.published.timestamp() if a.published else 0))[:200]
    log.counts["worldwide_leads_other_languages"] = len(log.leads)
    cutoff = datetime.combine(today - timedelta(days=min(days * 4, 180)), datetime.min.time())
    arts = [a for a in arts if not a.published or a.published >= cutoff]
    # domain filter on headline and summary only (cheap, before any page is opened)
    kw = prof["keywords"]
    # Google News / GDELT results already come from domain-specific queries, so they are trusted here
    # (headlines rarely contain the domain word) and re-checked against the full text after fetching.
    # Search engines match loosely, so a headline must also be about the domain (config.RELEVANCE). Results asked for from the
    # domain's own trade publishers pass; other sources (wire feeds, filings) keep the keyword test.
    rx = config.relevance_re(dkey, prof) if strict_domain else None
    searched = ("google_news", "bing_news", "gdelt", "web_research")
    off, kept = [], []
    for a in arts:
        if a.source in searched:
            ok = rx is None or a.extra.get("channel") == "trade press" or bool(rx.search(a.haystack)) or not strict_domain
        else:
            ok = _domain_filter(a, kw) if rx is None else (bool(rx.search(a.haystack)) or _domain_filter(a, kw) and a.tier in ("primary", "wire"))
        (kept if ok else off).append(a)
    arts = kept
    log.counts["off_domain_headlines_dropped"] = len(off)
    log.dropped_examples = [a.title[:90] for a in off[:8]]
    log.counts["in_domain"] = len(arts)

    # open the pages that look like a naming moment (title/summary pre-screen) up to max_fetch
    def prescreen(a: Article) -> bool:
        return bool(detect(a)) or a.tier in ("wire", "primary")

    cand = [a for a in arts if prescreen(a)]
    log.counts["pre_screen_hits"] = len(cand)
    tier_rank = {"primary": 0, "wire": 1, "trade": 2, "news": 3, "aggregator": 4}
    cand.sort(key=lambda a: (tier_rank.get(a.tier, 5), -(a.published.timestamp() if a.published else 0)))
    if fetch_text:
        # pages are opened in parallel; http.py still gives every site its own polite time slots
        batch = cand[:max_fetch]
        with ThreadPoolExecutor(max_workers=max(1, fetch_workers)) as ex:
            for i, _ in enumerate(ex.map(extract.fetch_text, batch), 1):
                _tell(progress, "Reading the pages that look like a naming moment", i, len(batch))
    # drift check: a trusted-by-query article whose full text never mentions the domain is dropped
    before = len(cand)
    cand = [a for a in cand if a.text_level != "full" or a.source not in ("google_news", "bing_news", "gdelt")
            or (rx.search(a.haystack) if rx is not None else (_domain_filter(a, kw) or not kw))]
    log.counts["dropped_off_domain_after_fetch"] = before - len(cand)
    log.counts["full_text"] = sum(1 for a in cand if a.text_level == "full")

    _tell(progress, "Checking every quote against its source", 0, 0)
    by_url: dict[str, Article] = {a.url: a for a in arts}
    groups: dict[str, Opportunity] = {}
    unlinked = 0
    for a in cand:
        for s in detect(a):
            if not s.company:
                unlinked += 1
                continue
            k = company_key(s.company)
            if k not in groups:
                groups[k] = Opportunity(key=k, company=s.company, company_conf=s.company_conf, domain=dkey)
            o = groups[k]
            if s.company_conf == "high":
                o.company, o.company_conf = s.company, "high"
            if not any(x.url == s.url and x.moment == s.moment and x.kind == s.kind for x in o.signals):
                s.extra = dict(s.extra, regions=a.extra.get("regions") or [a.extra.get("region", "us")], channel=a.extra.get("channel", "news"))
                o.signals.append(s)
            if s.product and not o.product:
                o.product = s.product
    log.counts["signals_unlinked_to_company"] = unlinked

    hints, meta_notes = _load_hints(offline_path)
    log.notes += meta_notes.get("notes", [])
    log.screened = [Screened(c, why, None, url) for c, why, url in (tuple(x) + ("",) * (3 - len(x)) for x in meta_notes.get("screened", []))]
    analyst = meta_notes.get("analyst", [])
    ex = Examples(examples_path)
    conflicts, loaded = verifier.load_conflicts(conflicts_path)
    opps = list(groups.values())

    def newest_of(o: Opportunity) -> date | None:
        ds = [s.published.date() for s in o.signals if s.published]
        return max(ds) if ds else None

    # step 1 of the guide: skip companies already covered in earlier files
    if not include_covered:
        cov = coverage.load(covered_path, master_log)
        kept = []
        for o in opps:
            hit = coverage.match(o.company, cov) if cov else None
            if hit:
                log.screened.append(Screened(o.company, f"Already covered: {hit.label}" + (f", {hit.when}" if hit.when else ""),
                                             newest_of(o), o.signals[0].url))
            else:
                kept.append(o)
        log.counts["skipped_already_covered"] = len(opps) - len(kept)
        opps = kept

    for i, o in enumerate(opps, 1):
        hay = {u: by_url[u].haystack for u in {s.url for s in o.signals} if u in by_url}
        o.scale_text = " ".join(hay.values())[:30000]
        verifier.verify(o, hay, today, conflicts, loaded)
        o.primary_moment = scoring.primary_moment(o)
        mom = config.MOMENTS[o.primary_moment]
        texts = {u: (by_url[u].text or by_url[u].summary or by_url[u].title) for u in hay}
        contacts.attach(o, texts)
        _apply_hint(o, hints)
        if apollo:
            from . import apollo as ap
            if ap.enabled() and o.contact.kind == "none":
                try:
                    found = ap.find_contacts(o.company.split("+")[0].strip(), mom["contact_roles"])
                    if found:
                        o.contact = found[0]
                except Exception as e:  # noqa: BLE001
                    log.notes.append(f"Apollo lookup failed for {o.company}: {type(e).__name__}")
        o.example = ex.match(o.primary_moment, dkey)
        if brand_check and o.primary_moment == "drug_approval":
            for s in o.signals:
                drug = by_url.get(s.url).extra.get("drug") if s.url in by_url else None
                if drug:
                    o.checks["Brand name check"] = ("check", trials.openfda_brand_check(drug))
        o.entry_offer = mom["offer"]
        scoring.score(o, today, conflicts_loaded=loaded)
        _apply_analyst(o, analyst)
        scoring.decide(o, today)

    # optional AI triage: a free model re-reads the quotes; it can only set a row aside on a phrase copied word for word
    if triage_client is not None and triage_client.available():
        opps, dropped, tnotes = triager.run(opps, log.domain_input, triage_client)
        for o, why in dropped:
            log.screened.append(Screened(o.company, why, newest_of(o), o.signals[0].url))
        log.notes += tnotes
        log.counts["ai_triage_set_aside"] = len(dropped)

    # step 5: one kind of signal is not enough. Live runs list those rows in "Screened out" instead of flooding the review sheet.
    keep_ro = (offline_path is not None) if keep_research_only is None else keep_research_only
    if not keep_ro:
        kept = []
        for o in opps:
            if o.call == "Research only":
                kinds = ", ".join(sorted(config.KINDS[k] for k in o.kinds)) or "none"
                log.screened.append(Screened(o.company, f"One kind of signal only ({kinds}): needs a second, different kind within {config.FRESH_DAYS} days. "
                                                        + (o.why_hold or ""), newest_of(o), o.signals[0].url))
            else:
                kept.append(o)
        log.counts["one_signal_kind_screened"] = len(opps) - len(kept)
        opps = kept

    # step 4 of the guide: is the name already chosen? A name found in the sources themselves screens the company out.
    if config.SCREEN_NAME_CHOSEN:
        kept = []
        for o in opps:
            if "name_decided" in o.flags:
                log.screened.append(Screened(o.company, "Name chosen: the sources already give the new name", newest_of(o),
                                             next((s.url for s in o.signals if "name_decided" in s.flags), o.signals[0].url)))
            else:
                kept.append(o)
        opps = kept

    # ... and a search for "<company> new name" / "<company> rebrand" on the strongest candidates.
    do_check = (not offline_path) if name_check is None else name_check
    if do_check:
        _tell(progress, "Checking that no name is already chosen", 0, 0)
        ranked = sorted((o for o in opps if o.call != "Research only"), key=lambda o: -o.total)
        cands = ranked[:max_name_checks]
        for o in ranked[max_name_checks:]:        # never leave a row silently unchecked
            o.checks["Name check (search)"] = ("check", f"Not run: only the top {max_name_checks} rows are checked in this run. "
                                                        "Search \"<company> new name\" yourself before approving, or run again with a higher limit.")
        results = namecheck.check_many([o.company for o in cands], days=max(days, 90), searcher=name_search)
        log.counts["name_checks_run"] = len(cands)
        drop = set()
        for o in cands:
            nc = results[o.company]
            if nc.status == "chosen":
                log.screened.append(Screened(o.company, "Name chosen: " + nc.detail(), newest_of(o), nc.url or o.signals[0].url))
                drop.add(o.key)
            else:
                o.checks["Name check (search)"] = ("pass" if nc.status == "clear" else "check", nc.detail())
        opps = [o for o in opps if o.key not in drop]

    for o in opps:
        scoring.annotate(o, today)
    order = {c: i for i, c in enumerate(CALL_ORDER)}
    opps.sort(key=lambda o: (order.get(o.call, 99), -o.total))
    for i, o in enumerate(opps, 1):
        o.id = f"{dkey[:3].upper()}-{i:03d}"
    log.counts["opportunities"] = len(opps)
    log.counts["actionable"] = sum(1 for o in opps if o.call.startswith("Pursue") or o.call == "Find contact first")
    log.counts["screened_out"] = len(log.screened)
    if not ex.loaded:
        log.notes.append("Past-examples workbook not found: no past examples attached.")
    if not loaded:
        log.notes.append("No conflicts list loaded (data/conflicts.txt): every row shows 'conflict check pending'.")
    if requested and log.counts["actionable"] < requested:
        log.notes.append(f"{requested} requested, {log.counts['actionable']} qualify. The list was not padded.")
    return opps, log, by_url
