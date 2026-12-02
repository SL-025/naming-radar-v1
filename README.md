# Brand Acumen Naming Radar

Type a domain (pharma, medical, tech, new phones, automobile, or any word). The tool searches public sources,
finds naming opportunities the way the Playbook describes, verifies them, scores them, and writes an Excel for a
person to review. After you approve rows, it writes the outreach drafts (first email, Day 5 follow-up, Day 12
final note) as a Word file with the tables at the top.

**Free by design.** No paid API, no credits, no LLM needed. Apollo (contacts) and a local or free LLM (wording)
are optional add-ins that are OFF unless you switch them on.

## Two stages, one human in the middle

```
python -m naming_radar find  --domain "pharma"            ->  output/Naming_Opportunities_pharma_<date>.xlsx
   (you open the Excel, click every source link, fix anything, set Approve = Yes on rows you want)
python -m naming_radar draft --xlsx output/<that file>    ->  <that file>_Outreach_Drafts.docx
```

## Set up on your computer (about 5 minutes)

1. Install Python 3.10 or newer.
2. In this folder: `pip install -r requirements.txt`
3. Tell the tool who you are (the SEC and others ask scrapers to identify themselves):
   - Mac/Linux: `export NR_USER_AGENT="Your Name your.email@example.com"`
   - Windows (PowerShell): `$env:NR_USER_AGENT="Your Name your.email@example.com"`
4. Check the real sources answer from your network: `python -m naming_radar selftest --live`
   (OK / EMPTY / FAILED per source. Please send me any FAILED line: the source may have changed.)
5. Try it with no internet and fake data first: `python -m naming_radar demo`
6. Run for real: `python -m naming_radar find --domain "pharma" --days 14`

Useful options: `--extra-query '"naming" medtech'` (add your own search), `--sec` (also SEC EDGAR, experimental),
`--brand-check` (drug names vs openFDA), `--no-fetch` (headlines only, faster), `--apollo` (see below).

## What each run does

1. **Collect** from free no-key sources: Google News RSS, GDELT, press-release RSS feeds (data/feeds.txt),
   ClinicalTrials.gov API v2 (pharma: industry-sponsored Phase 3 or 2/3, primary completion 6 to 24 months out),
   optional SEC EDGAR full-text search.
2. **Open** the pages that look like a naming moment (obeys robots.txt, one request per second per site, never
   LinkedIn or people-search sites).
3. **Detect signals** with plain rules from the Playbook's ten naming moments (config.py). A signal is one
   *verbatim sentence* from one source.
4. **Verify**: quote must appear in the page text; two *different kinds* of signal before outreach (five outlets
   repeating one press release count once); freshness; source quality; company name confidence; conflicts list;
   new CEO/CMO wait of 4 to 6 weeks; naming or trademark disputes are held for Kim and never mentioned in outreach.
5. **Find the person**: only names printed in the sources (never guessed emails, never LinkedIn). If nobody is
   named the row says which role to look for and gives a link to confirm it on the company's own site.
6. **Past example**: picks one from `data/Brand_Acumen_Past_Naming_Examples.xlsx` only if similar and possible
   (merger/split may borrow from another field). Level C (name only) is never used. If nothing fits, none is used.
7. **Score** the six Playbook criteria (1 to 5, rule-based estimates with a reason each). 20+ pursue, 25+ flag.
8. **Write the Excel** (Opportunities, Evidence, Checks, Run log). Calls: Pursue, Pursue + flag, Find contact first,
   Hold (ask Kim / wait / below 20 / conflict), Research only.

## The Excel (what you review)

Columns include: Approve (Yes/No/Hold dropdown), Call, Score, Playbook threshold, Company, What needs a name,
Naming moment, **How** (verbatim quote), **Why** a name is needed, **When**, **Why reach out now**, **Person to reach**,
role, business email (only if printed in a source), where to confirm, source links and dates, checks, entry offer,
similar past example, the six scores (blue cells you can overwrite; total and threshold recalculate), score reasons.
Your edits to company, product, person, role, email and scores are what the drafts use.
A personal mailbox (gmail etc.) typed into the email column is dropped (business details only).

## Conflicts list

Current clients are not public. Put company names (one per line) in `data/conflicts.txt` (ask Kim). Matches are
held. With no list, every row says "conflict check pending" rather than passing.

## Optional add-ins (all OFF by default)

- **Apollo** (`--apollo`): set `APOLLO_API_KEY`. Used only when no person was found in the sources. UNTESTED here:
  check parameter names in docs.apollo.io. People API Search uses no credits and needs a master key but returns no
  emails; enrichment uses credits. A person still approves every contact.
- **Wording polish** (`draft --polish`): set `OLLAMA_MODEL` (local, free) or `GEMINI_API_KEY` (free tier). UNTESTED
  against a real model. A rewrite is accepted only if every number, name and link survives and no forbidden phrase
  appears; otherwise the plain template is used (this guard is tested).

## Put it online for others (free)

See docs/WORKFLOW.md. Short version: the Flask wrapper (`naming_radar/webapp.py`) is stateless (Excel out, Excel in,
Word out) so it fits free hosts. Vercel config is included (`vercel.json`, `api/index.py`) but UNTESTED on Vercel.
For long live runs use your computer or the included GitHub Actions workflow instead.

## What was tested, and what was not

Tested here (62 automated tests): rules and thresholds, signal detection for all ten moments, verbatim-quote check,
two-signal rule, new-leader wait dates, dispute and conflict holds, no guessed emails, personal-email removal, past-example
similarity, Excel round-trip (including a user inserting a column), Word layout and email rules, web wrapper flow,
graceful handling when every source fails, and the live code path against a *fake* network.
NOT tested: the real servers. My build sandbox blocks Google News, GDELT, SEC, ClinicalTrials.gov and openFDA, so
field names and query syntax for those come from public documentation. Run `selftest --live` on your computer first.
The sample files in `samples/` use SYNTHETIC companies and must never be sent.

## Rules baked in (Playbook, 6 Oct 2026)

Public information only; never scrape LinkedIn or people-search sites; business contact details only; check conflicts;
never point out a naming problem bluntly; describe past projects as approved and confirm client permission; Europe
outreach individual, relevant and easy to decline; protect Harrison Hayes clients; one signal = research, two = outreach;
Day 0 / Day 5 (a second story) / Day 12 (something useful, easy to decline). Entry-offer choices per moment are my reading of
the Playbook table: confirm them with Kim. Prices are never quoted.


## Outreach rules from the two intern decks (added 2 Dec 2026)

Source: "Using Case Studies to Gain Traction in our Emails" and "AI Outreach Guide: Bill's Naming Stories" (vol. 2). They add to
the Playbook rules above; they do not replace them.

* `naming_radar/stories.py` holds the 19 stories from the decks (only facts the decks state), the "which story for which
  prospect" tables, and the decks' figures. `pick()` chooses a lead and a back-up story. Medical devices is a known gap in the decks.
* Email 1 = hook (their news), bridge (one story: client, then how the name works), proof (one exact fact), ask (small), under 120 words,
  third person ("Our team named", never "I named"), subject names the client brand. Email 2 = a different story. Email 3 = something
  useful with no ask, and an easy way to say no. Then stop. (`emails.DAY12_MODE = "entry_offer"` restores the earlier Playbook Day 12.)
* A strong same-field example from the examples workbook (e.g. Acelity for a medical-devices merger) leads Email 1 when no deck story is
  from the prospect's own field; the deck's story is then used on Day 5.
* `naming_radar/lint.py` checks every email: length, banned words, "I named", and the decks' fact traps (Celestiq/Escalade are three
  syllables, Kobalt with a K, Baja Blast "launched in 2004", no Galaxy year, Valeant never in an introduction, BASF's 11%/23% attributed,
  only the 91% / 89% rates quoted, no pricing or safety comments). The Word file shows the result under each email.
* The Word file also carries a send log (prospect, date, story, sources) and reminds you that the first five sends go to Bill or Kim.
* Still needs Bill or Kim: which website to give prospects; Humira + Remicade in one email; Remicade's $100B; Activia's year;
  whether Brand Acumen may say "our team named" for names created earlier in Bill's career.
