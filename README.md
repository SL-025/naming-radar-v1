---
title: Brand Acumen Naming Radar
emoji: 📡
colorFrom: blue
colorTo: indigo
sdk: gradio
python_version: "3.12"
app_file: app.py
pinned: false
---

# Brand Acumen Naming Radar

Type a domain (pharma, medical, tech, new phones, automobile, or any word). The tool searches public sources,
finds naming opportunities the way the Playbook describes, verifies them, scores them, and writes an Excel for a
person to review. After you approve rows, it writes the outreach drafts (first email, Day 5 follow-up, Day 12
final note) as a Word file with the tables at the top.

**Free by design.** No paid API, no credits, no LLM needed. Apollo (contacts) and a local or free LLM (wording)
are optional add-ins that are OFF unless you switch them on.

## Two stages, one human in the middle

```
python -m naming_radar find  --domain "pharma" --requested 5   ->  output/Naming_Opportunities_pharma_<date>.xlsx
   (you open the Excel, click every source link, fix anything, set Approve = Yes on rows you want)
python -m naming_radar draft --xlsx output/<that file> --ai    ->  <that file>_Outreach_Drafts.docx  (primary + backup emails, researched today)
python -m naming_radar recheck --xlsx <that file>              ->  same-day check: is any approved company's name now announced?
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
6. Run for real: `python -m naming_radar find --domain "pharma" --requested 5` (60-day freshness limit, about 2 minutes)
7. Optional, free AI wording: `python -m naming_radar llm-check`, then see "Free AI" below.

Useful options: `--extra-query '"naming" medtech'` (add your own search), `--max-queries 24` (how many event searches),
`--days 60` (freshness limit), `--requested N` (a target, never padded), `--include-covered`, `--no-name-check`, `--no-bing`,
`--keep-research-only`, `--ai` (free-LLM triage), `--sec` (SEC EDGAR, experimental), `--brand-check` (drug names vs openFDA),
`--no-fetch` (headlines only, faster), `--apollo` (see below).

## What changed in v2 (10 Dec 2026)

Built from `data/Opportunities_Scraping_on_Web.md` and `data/Outreach_Draft_Rules.md`.

**Search (stage 1)**
* Searches for EVENTS, not names: "completes carve-out", "new name will be announced", "to launch under a new corporate brand",
  "joint venture" "binding agreement", "first model" "new platform" ... joined to industry terms, round-robin over ten angles
  (`queries.py`). Years come from the run date. Your own `--extra-query` is added.
* Three free no-key sources in parallel: Google News, **Bing News** (new: its links carry the real article address, so the page can
  be opened and the quote checked; Google News links usually cannot be opened), and GDELT, plus wire feeds. Pages are fetched in
  parallel with a polite per-site delay. Duplicates keep the copy that can be opened.
* **Worldwide search** (`--scope`, default `world`; the web page has a "Where to look" box). What the live tests showed: switching the
  Google or Bing *edition* barely changes English results, so the tool widens coverage in other ways:
  * `us`: the event plan only (quick).
  * `english`: adds **trade and business press by name** (`publishers.py`, e.g. Fierce Pharma, Endpoints, BioPharma Dive, Reuters,
    Economic Times, Straits Times, SCMP, Nikkei Asia ... asked for with `site:` searches) and the same events aimed at ten regions with
    place words (UK and Ireland, Europe, India, Asia Pacific, East Asia, Middle East, Africa, Latin America, Canada). All of it is English, so
    the fact checker reads it exactly as before.
  * `world`: adds the events in **seven local languages** (German, French, Spanish, Portuguese, Italian, Japanese, Chinese). The fact
    checker only reads English, so these never become scored rows. They go to a **Worldwide leads** sheet, marked NOT VERIFIED, with a
    Google Translate link, for a person to read and add to the review by hand.
  * Searches are queued most valuable first, and `--budget SECONDS` (default 480; about 140 online on Vercel) stops starting new
    searches when time is up. The Run log says how many ran.
  * Wire and newsroom feeds in `data/feeds.txt` (`URL` for every domain, `[pharma] URL` for one) are read on every run, online too.
  * New Opportunities columns: *Found by searches aimed at* and *Independent publishers* (how many different outlets carry the signals).
* Step 4 of the guide: for each candidate it searches `"<company>" "new name"` and `rebrand`; an announced name screens the company out.
* Already-covered list (`data/already_covered.txt`, seeded from section 14 of the guide) plus `output/master_log.csv`, which every
  live run appends to and reads first.
* Gates: newest signal within 60 days or **Hold: stale** (with the exact condition that lifts it); two signal kinds; person;
  new-leader wait; conflict (pending = 3).
* Excel: **Summary, Scores (real formulas), Evidence, Opportunities, Screened out (days-old formula), Worldwide leads, Run log, Searches run**.
  Opportunities also carries Timing risk, the Same-day check, What lifts the hold and Not verified. One-signal rows are listed in
  Screened out (not in the review sheet) on live runs.
* `--ai`: a free LLM re-reads the quotes and may set a row aside, or tidy a company name, only by pointing to a phrase copied word
  for word from the sources. Everything it removes is in Screened out with its reason.

**Outreach (stage 2)**
* Each approved company is **researched again on the send day**: stage-1 facts plus fresh public news (outlets repeating one story
  count once), the name check again, and a ranked bank of verified facts (verbatim sentence, outlet, date, link).
* Emails follow the rules file: "Dear <First>,", hook (their news, a report is written as a report) / story bridge / proof / ask,
  under 120 words counted on the body only, "With kind regards, Brand Acumen". Day 5 = "A second short story, in case it is more
  useful." (a different story). Day 12 = "Re: ..." with "This is my last note for now. One thing I noticed: ..." and the easy "no".
  No hook, or a hook containing a banned word or a dispute: the email opens with the case study instead.
* **Backup sequence** per company: a different person (different function), a different lead story, a different hook, dated after the
  primary Day 12, never on a primary send day. Day 0 is always a Wed, Thu or Fri so Day 5 and Day 12 are weekdays (computed in code);
  last-week-of-December sends say "holiday week, confirm before sending".
* **End Of Year Outreach (EOY)** is off by default and there is no EOY column in the workbook. When you want it, add a column named
  `EOY` to the Opportunities sheet (header in row 4) and type `Yes` on each approved company that should get it. Those companies get a
  differently worded budget message in every email of the sequence, no 120-word limit, and backups sent in January talk about the new
  year's budgets. Rows without `Yes` get the normal emails. Nothing else needs to change.
* `--csv` writes a mail-merge file (no email addresses are looked up). `recheck` is the same-day name check.
* The Word file follows the layout in the rules: result in short, at a glance, per-company block, What I checked (with "Not verified"),
  primary emails with word counts, backup emails with "Why it differs", Not recommended, Before you send, send log.

## Free AI (optional, anyone can use it)

Wording help is OFF unless you pass `--ai` (or tick the box on the web page). The model is only allowed to reword the verified facts;
`personalize.py` checks every sentence it returns (numbers, years, names, quoted phrases, report-versus-statement, banned words,
dashes) and replaces anything that fails with the plain template. The contact's name and email are never sent to it. The Word file
says which model helped.

| Provider | Key | Notes |
|---|---|---|
| Google Gemini | free key from aistudio.google.com/apikey | `GEMINI_API_KEY`. Free-tier prompts may be used by Google. |
| Groq | free key from console.groq.com/keys | `GROQ_API_KEY`. Fast. |
| OpenRouter | free key from openrouter.ai/keys | `OPENROUTER_API_KEY`. Only `:free` models are used. |
| Mistral, Cerebras | free keys | `MISTRAL_API_KEY`, `CEREBRAS_API_KEY` |
| Ollama | none, runs on your PC | `OLLAMA_MODEL=llama3.1` (nothing leaves your computer) |
| Pollinations | none | public, best effort: on 10 Dec 2026 it answered HTTP 402/503 at times. Use a free key for dependable results. |

Run `python -m naming_radar llm-check` to see what is ready. Models are discovered from each provider's own list at run time (names
change often); override with `GROQ_MODEL` etc. On the web page you can paste a key for one request; it is held in memory only, never
saved or logged. `NR_LLM_KEYLESS=0` or `--no-keyless` turns the no-key public model off. Limits and terms of free tiers change:
check each provider's page.

## What each run does

1. **Collect** from free no-key sources: Google News RSS, Bing News RSS, GDELT, press-release RSS feeds (data/feeds.txt),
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
- **Wording polish**: replaced by the free-AI section above (`draft --ai`). `llm.polish()` and its guard remain for callers that want them.

## Put it online for others (free)

See docs/WORKFLOW.md. Short version: the Flask wrapper (`naming_radar/webapp.py`) is stateless (Excel out, Excel in,
Word out) so it fits free hosts. Vercel config is included (`vercel.json`, `api/index.py`) but UNTESTED on Vercel.
For long live runs use your computer or the included GitHub Actions workflow instead.

## What was tested, and what was not

Tested here (192 automated tests; the first 62 are from v1): rules and thresholds, signal detection for all ten moments, verbatim-quote check,
two-signal rule, new-leader wait dates, dispute and conflict holds, no guessed emails, personal-email removal, past-example
similarity, Excel round-trip (including a user inserting a column), Word layout and email rules, web wrapper flow,
graceful handling when every source fails, and the live code path against a *fake* network.
Worldwide search live check (10 Dec 2026, pharma, `--scope world`): about 2,000 articles collected against about 350 for the old plan,
16 opportunities of which 7 actionable, 200 local-language leads. Not covered: pages behind paywalls (headline only), languages other than the seven
above, and GDELT, which refuses more than one request per five seconds and often answers HTTP 429.
v2 live checks (10 Dec 2026): Google News and Bing News searches, page fetching, the name check, send-day research and the Word
build were run against the real web; the free public model answered at times and returned HTTP 402/503 at others. NOT tested with
a real key: Gemini, Groq, OpenRouter, Mistral, Cerebras and Ollama (no keys were available), nor Vercel, nor SEC EDGAR, ClinicalTrials.gov
and openFDA in v2. The Excel formulas were checked structurally and by re-computing the Call in Python; LibreOffice was not available
to recalculate them, so open the file once in Excel and confirm there are no #REF or #NAME errors. Run `selftest --live` first.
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
* (v2: the email wording, Day 5 and Day 12 text and sign-off now follow `data/Outreach_Draft_Rules.md`; where that file and this
  section differ, the rules file wins.)
* `naming_radar/lint.py` checks every email: length, banned words, "I named", and the decks' fact traps (Celestiq/Escalade are three
  syllables, Kobalt with a K, Baja Blast "launched in 2004", no Galaxy year, Valeant never in an introduction, BASF's 11%/23% attributed,
  only the 91% / 89% rates quoted, no pricing or safety comments). The Word file shows the result under each email.
* The Word file also carries a send log (prospect, date, story, sources) and reminds you that the first five sends go to Bill or Kim.
* Still needs Bill or Kim: which website to give prospects; Humira + Remicade in one email; Remicade's $100B; Activia's year;
  whether Brand Acumen may say "our team named" for names created earlier in Bill's career.


## Hosting on Hugging Face Spaces (free, Gradio SDK)

Hugging Face's free plan offers the Gradio SDK; the Docker SDK is paid. This repo works with Gradio: `app.py` starts the same Flask
page on port 7860, and the block at the very top of this file is what Hugging Face reads (GitHub shows it as a small table).

1. Create a free account and an access token with **Write** permission (Settings, Access Tokens).
2. **New Space**: SDK **Gradio**, template **Blank**, hardware **CPU basic (free)**, visibility **Private** (`data/` holds your client examples).
3. Push this repository to the Space. The Space starts with its own first commit, so the first push is forced:
   `git lfs install`, `git checkout --orphan hf-space`, `git lfs track "*.xlsx" "*.docx"`, `git add .gitattributes`, `git add -A`,
   `git commit -m "Naming Radar"`, `git remote add space https://huggingface.co/spaces/<user>/<space>`,
   `git push space hf-space:main --force` (username: your Hugging Face name, password: the token).
4. Watch **Logs** until it says Running, then open the **App** tab.
5. Optional, **Settings, Variables and secrets**: `NR_USER_AGENT` (a Variable with a work contact), `GEMINI_API_KEY` (a Secret),
   `NR_SEARCH_BUDGET` (seconds, default 420). Restart the Space after adding them.

Runs happen in the background and the page shows progress ("Searching the news, 41 of 120"). On Vercel the run stays inside one request,
so it keeps its shorter limits. Free Spaces go to sleep when idle. The `Dockerfile` is for any host that runs Docker for free
(your own computer, Google Cloud Run, Render): `docker build -t naming-radar .` then `docker run -p 7860:7860 naming-radar`.
